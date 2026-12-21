"""Electricity price helpers"""

QUARTERS_PER_HOUR = 4


def to_hourly_prices(prices: list[float] | None) -> list[float]:
    """Convert one day of prices to one price per hour.

    Nord Pool publishes 15 minute prices since October 2025, giving 96 prices
    per day (92 or 100 on DST change days). The planner and the inverter
    schedule work per hour, so quarter-hour prices are averaged per hour.
    Lists that already hold one price per hour (23-25 items) are returned as is.
    """
    if not prices:
        return []
    prices = [float(price) for price in prices]
    if len(prices) <= 25:
        return prices
    if len(prices) not in (92, 96, 100):
        return prices
    return [
        sum(prices[i : i + QUARTERS_PER_HOUR]) / QUARTERS_PER_HOUR
        for i in range(0, len(prices), QUARTERS_PER_HOUR)
    ]
