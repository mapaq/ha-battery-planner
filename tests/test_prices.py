"""Price helper tests module"""

from custom_components.battery_planner.prices import to_hourly_prices


class TestToHourlyPrices:
    def test_empty_or_none_returns_empty_list(self):
        assert to_hourly_prices([]) == []
        assert to_hourly_prices(None) == []

    def test_hourly_prices_are_unchanged(self):
        prices = [float(i) for i in range(24)]
        assert to_hourly_prices(prices) == prices

    def test_quarter_hour_prices_are_averaged_per_hour(self):
        prices = [1.0, 2.0, 3.0, 4.0] * 24
        assert to_hourly_prices(prices) == [2.5] * 24

    def test_dst_day_with_quarter_hour_prices(self):
        assert len(to_hourly_prices([1.0] * 92)) == 23
        assert len(to_hourly_prices([1.0] * 100)) == 25

    def test_strings_are_converted_to_floats(self):
        assert to_hourly_prices(["1", "2", "3", "4"]) == [1.0, 2.0, 3.0, 4.0]
