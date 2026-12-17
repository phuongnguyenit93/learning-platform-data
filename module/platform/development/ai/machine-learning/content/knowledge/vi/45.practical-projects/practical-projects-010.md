# Dự báo chuỗi thời gian bằng baseline, mô hình thống kê và học máy

Dự báo chuỗi thời gian xuất hiện trong nhiều bài toán thực tế: dự báo nhu cầu hàng hóa, lượng truy cập, doanh thu, tải điện, số cuộc gọi đến tổng đài hoặc số ca cần nhân lực. Điểm khó không chỉ là chọn thuật toán. Người làm dự báo phải xác định đúng thời điểm cần dự báo, bảo đảm feature thực sự có sẵn tại thời điểm đó, chia dữ liệu theo thứ tự thời gian và so sánh mô hình với một baseline có ý nghĩa.

Một mô hình phức tạp không mặc nhiên tốt hơn dự báo ngây thơ theo ngày trước hoặc theo tuần trước. Nếu mô hình học máy chỉ cải thiện một metric nhỏ nhưng tạo sai số lớn ở các ngày cao điểm, nó có thể không hữu ích cho quyết định tồn kho. Ngược lại, một mô hình thống kê đơn giản có thể là lựa chọn phù hợp nếu ổn định, dễ giải thích và đáp ứng được yêu cầu vận hành.

Bài thực hành này xây dựng một dự án dự báo nhu cầu theo ngày với ba nhóm phương pháp:

- **Baseline:** naive forecast và seasonal naive.
- **Mô hình thống kê:** Exponential Smoothing có xu hướng và mùa vụ tuần.
- **Học máy:** mô hình supervised learning sử dụng lag features, rolling statistics và thông tin lịch.

Ta đánh giá bằng rolling-origin backtesting, so sánh sai số theo horizon và phân tích các giai đoạn mô hình thất bại. Ví dụ dùng chuỗi nhu cầu của một sản phẩm tại một cửa hàng để giữ cho quy trình dễ theo dõi; khi mở rộng sang nhiều cửa hàng hoặc sản phẩm, cần bổ sung cấu trúc group và kiểm tra khả năng tổng quát hóa sang series mới.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Chuyển yêu cầu kinh doanh thành bài toán dự báo có target, tần suất và horizon rõ ràng.
2. Xác định dữ liệu nào được phép sử dụng tại forecast origin.
3. Xây dựng naive và seasonal-naive baselines.
4. Huấn luyện một mô hình thống kê có trend và seasonality.
5. Tạo lag features, rolling features và calendar features mà không rò rỉ tương lai.
6. Dùng rolling-origin backtesting thay cho random train/test split.
7. So sánh MAE, RMSE, WAPE, bias và MASE theo horizon.
8. Phân tích sai số ở ngày cao điểm, ngày khuyến mãi và giai đoạn thay đổi xu hướng.
9. Đánh giá độ bất định và giới hạn tổng quát hóa của dự báo.
10. Đề xuất một quy trình triển khai, giám sát và cập nhật mô hình.

## 1. Chuyển bài toán thực tế thành bài toán dự báo

### 1.1. Tình huống dự án

Một cửa hàng muốn dự báo số lượng bán ra của một sản phẩm mỗi ngày trong 14 ngày tiếp theo để lập kế hoạch bổ sung hàng. Nhóm dữ liệu có lịch sử giao dịch trong khoảng hai năm.

Ta định nghĩa:

| Thành phần | Quy ước của dự án |
| --- | --- |
| Đơn vị quan sát | Một sản phẩm tại một cửa hàng trong một ngày |
| Target | Số đơn vị bán trong ngày |
| Tần suất | Hàng ngày |
| Forecast origin | Cuối ngày đã có dữ liệu bán được xác nhận |
| Horizon | 1 đến 14 ngày tiếp theo |
| Mục tiêu đánh giá | Sai số dự báo trên các ngày tương lai chưa dùng để fit |
| Quyết định hỗ trợ | Lập kế hoạch bổ sung hàng |

Horizon phải gắn với quyết định. Nếu nhà cung cấp cần 10 ngày để giao hàng, dự báo 14 ngày có thể hữu ích hơn dự báo ngày kế tiếp. Nếu cửa hàng chỉ thay đổi kế hoạch mỗi tuần, cần đánh giá cả tổng nhu cầu tuần, không chỉ sai số từng ngày.

### 1.2. Phân biệt forecast origin và target time

Forecast origin là thời điểm hệ thống phát hành dự báo. Target time là thời điểm mà dự báo hướng tới.

Ví dụ, tại cuối ngày 30/09:

- Dự báo horizon 1 hướng tới 01/10.
- Dự báo horizon 7 hướng tới 07/10.
- Dự báo horizon 14 hướng tới 14/10.

Một feature chỉ hợp lệ nếu giá trị của nó đã biết tại forecast origin. Ngày trong tuần của ngày mục tiêu đã biết trước; doanh số thực tế ngày mục tiêu thì chưa. Lịch khuyến mãi đã được phê duyệt có thể biết trước; chương trình khuyến mãi thực tế phát sinh sau origin thì không.

### 1.3. Chọn target đúng với nhu cầu nghiệp vụ

Doanh số quan sát được không phải lúc nào cũng bằng nhu cầu thực:

- Nếu cửa hàng hết hàng, số bán có thể thấp hơn nhu cầu.
- Nếu cửa hàng đóng cửa, doanh số bằng 0 không có nghĩa nhu cầu bằng 0.
- Nếu dữ liệu giao dịch bị trễ, ngày gần nhất có thể chưa đầy đủ.
- Nếu thay đổi mã sản phẩm, chuỗi lịch sử có thể bị đứt.

Trước khi huấn luyện, phải xác định zero sales là một quan sát hợp lệ hay là ngày không có dữ liệu. Không tự động điền mọi ngày thiếu thành 0. Nếu stockout làm target bị censor, cần ghi nhận availability và cân nhắc mô hình hóa nhu cầu tiềm ẩn hoặc giới hạn phạm vi dự báo thành doanh số có thể quan sát.

### 1.4. Xác định tiêu chí thành công

Không chọn metric chỉ vì nó quen thuộc. Ví dụ:

- MAE dễ diễn giải theo số đơn vị bán sai trung bình.
- RMSE phạt mạnh những ngày sai số rất lớn.
- WAPE cho biết tổng độ lớn sai số so với tổng nhu cầu.
- Bias cho biết mô hình thường dự báo thiếu hay thừa.
- MASE cho phép so sánh với một naive baseline theo thang tương đối.

Nếu thiếu hàng gây thiệt hại lớn hơn dư hàng, loss nghiệp vụ có thể bất đối xứng. Khi đó cần thêm cost-weighted evaluation hoặc quantile forecast thay vì chỉ tối ưu MAE.

## 2. Kiểm tra và chuẩn bị dữ liệu

### 2.1. Cấu trúc dữ liệu đầu vào

Ví dụ dữ liệu đã được tổng hợp theo ngày:

| date | units_sold | price | promotion | stock_available |
| --- | ---: | ---: | --- | ---: |
| 2025-01-01 | 18 | 25.0 | 0 | 42 |
| 2025-01-02 | 21 | 25.0 | 0 | 38 |
| 2025-01-03 | 34 | 22.5 | 1 | 51 |
| 2025-01-04 | 29 | 25.0 | 0 | 47 |

Trong bài thực hành cơ bản, mô hình sử dụng units_sold và thông tin lịch. Các cột price, promotion hoặc stock_available chỉ được thêm khi có thể tạo giá trị tương ứng trước từng forecast origin.

### 2.2. Đọc dữ liệu và tạo chuỗi thời gian

~~~python
import pandas as pd

raw = pd.read_csv("daily_sales.csv")
raw["date"] = pd.to_datetime(raw["date"])

daily = (
    raw.groupby("date", as_index=True)["units_sold"]
    .sum()
    .sort_index()
)

if daily.index.has_duplicates:
    raise ValueError("Dates must be unique after aggregation")

y = daily.asfreq("D")
~~~

Đoạn mã giả định file đã được lọc về một sản phẩm và một cửa hàng. Nếu dữ liệu chứa nhiều series, cần group theo product_id và store_id trước khi tạo chuỗi riêng cho từng cặp.

### 2.3. Phân biệt ngày thiếu và ngày không bán

Sau asfreq("D"), ngày không xuất hiện trong dữ liệu sẽ trở thành NaN. Hãy điều tra nguyên nhân trước khi xử lý:

- Nếu cửa hàng mở cửa, có hàng và không có giao dịch, zero có thể là giá trị đúng.
- Nếu cửa hàng đóng cửa, đó có thể là trạng thái không hoạt động, không phải zero demand.
- Nếu thiếu do lỗi ETL hoặc giao dịch đến trễ, cần sửa dữ liệu hoặc đánh dấu missing.
- Nếu stockout, sales quan sát được có thể thấp hơn demand thật.

Không dùng y.fillna(0) như một quy tắc mặc định. Trong ví dụ, yêu cầu chuỗi đã được kiểm tra và không còn missing target:

~~~python
if y.isna().any():
    missing_dates = y.index[y.isna()]
    raise ValueError(
        f"Resolve missing target observations first: {list(missing_dates[:5])}"
    )

if (y < 0).any():
    raise ValueError("Observed demand cannot be negative")
~~~

Nếu có ngày thiếu hợp lệ, quy tắc xử lý phải dựa trên lịch hoạt động và nguồn dữ liệu. Có thể loại bỏ các ngày không thuộc phạm vi hoạt động, nhưng không được làm mất nhịp thời gian mà không ghi nhận.

### 2.4. Kiểm tra chất lượng và tính liên tục

Các kiểm tra nên thực hiện:

- Ngày đầu và ngày cuối có đúng kỳ dữ liệu không?
- Có duplicate transaction hoặc duplicate daily aggregate không?
- Có giá trị âm hoặc spike bất thường không?
- Có ngày cửa hàng đóng cửa hoặc hết hàng không?
- Có thay đổi đơn vị, giá hoặc mã sản phẩm không?
- Target của các ngày gần nhất đã đủ trưởng thành chưa?

Spike không tự động là lỗi. Ngày lễ hoặc khuyến mãi có thể tạo peak thật. Chỉ loại hoặc điều chỉnh quan sát khi có bằng chứng dữ liệu sai và quy tắc được áp dụng nhất quán.

### 2.5. Khám phá seasonality và trend

Vẽ chuỗi theo thời gian để tìm:

- Trend tăng hoặc giảm.
- Seasonality theo ngày trong tuần.
- Mùa vụ theo tháng hoặc năm.
- Các đợt khuyến mãi, lễ hoặc sự kiện.
- Thay đổi cấu trúc (structural break).

Có thể xem trung bình theo thứ trong tuần:

~~~python
weekday_profile = y.groupby(y.index.dayofweek).mean()
print(weekday_profile)
~~~

Nếu thứ Bảy và Chủ nhật có nhu cầu khác rõ rệt, seasonal period 7 là baseline hợp lý để thử. Nếu chuỗi có seasonality theo năm, hai năm dữ liệu có thể vẫn quá ít để ước lượng ổn định một chu kỳ dài.

## 3. Baseline: mốc so sánh bắt buộc

### 3.1. Naive forecast

Naive forecast giả định giá trị tương lai bằng quan sát gần nhất:

\[
\hat y_{t+h|t}=y_t.
\]

Đây là baseline hữu ích khi chuỗi không có trend hoặc seasonality mạnh trong horizon ngắn.

### 3.2. Seasonal naive

Với seasonality tuần m=7:

\[
\hat y_{t+h|t}=\hat y_{t+h-7|t}.
\]

Nếu chỉ có dự báo một tuần, lấy giá trị cùng thứ của tuần trước. Với horizon dài hơn một tuần, lặp lại mẫu dự báo tuần gần nhất.

Seasonal naive rất quan trọng trong dữ liệu bán lẻ hàng ngày. Một mô hình phức tạp chỉ có giá trị nếu cải thiện được baseline này trên các giai đoạn chưa thấy.

### 3.3. Moving average baseline

Moving average dự báo bằng trung bình của k quan sát gần nhất:

\[
\hat y_{t+h|t}=
\frac{1}{k}\sum_{j=0}^{k-1}y_{t-j}.
\]

Baseline này làm mượt nhiễu ngắn hạn nhưng không tự mô hình hóa xu hướng hay mùa vụ. Không tính rolling mean bằng cách bao gồm các quan sát sau forecast origin.

### 3.4. Tạo baseline cho một forecast origin

~~~python
import numpy as np

def naive_forecast(history, horizon):
    return np.repeat(float(history.iloc[-1]), horizon)


def seasonal_naive_from_origin(history, horizon, season_length=7):
    if len(history) < season_length:
        raise ValueError("Not enough history for seasonal naive")

    last_season = history.iloc[-season_length:].to_numpy(dtype=float)
    return np.resize(last_season, horizon)


def moving_average_forecast(history, horizon, window=7):
    if len(history) < window:
        raise ValueError("Not enough history for moving average")

    value = float(history.iloc[-window:].mean())
    return np.repeat(value, horizon)
~~~

np.resize lặp lại mẫu tuần cuối theo thứ tự. Ví dụ horizon 14 sẽ lặp mẫu tuần đó hai lần. Đây là cách seasonal naive đa bước, không phải dự báo tuần mới được cập nhật bằng actuals trong tương lai.

## 4. Thiết kế backtesting theo thời gian

### 4.1. Vì sao random split không phù hợp?

Random train/test split trộn lẫn ngày cũ và ngày mới. Mô hình có thể được huấn luyện trên dữ liệu tương lai rồi đánh giá trên dữ liệu quá khứ, làm kết quả lạc quan và không phản ánh triển khai.

Với dự báo, train phải đứng trước validation/test theo thời gian. Mọi feature tại origin t chỉ được sử dụng dữ liệu đã biết đến t.

### 4.2. Rolling-origin evaluation

Tại mỗi forecast origin:

1. Fit mô hình trên dữ liệu có target time không vượt quá origin.
2. Tạo dự báo cho H ngày tiếp theo.
3. So sánh với actual khi các ngày đó đã quan sát.
4. Dịch origin về phía trước và lặp lại.

Có hai cách cập nhật:

- **Fixed-origin:** phát hành một dự báo H bước và không cập nhật trong horizon.
- **Rolling reforecast:** mỗi ngày nhận actual mới rồi phát hành lại dự báo cho H ngày tiếp theo.

Bài này dùng fixed-origin cho từng cửa sổ backtest, các origin cách nhau H ngày để tránh các cửa sổ test chồng lấn. Trong vận hành hàng ngày, rolling reforecast cũng có thể phù hợp; cần đánh giá đúng chế độ sẽ dùng.

### 4.3. Sơ đồ chia thời gian

~~~text
Thời gian -------------------------------------------------------->

Fold 1: [----------- Train -----------] [-- Forecast H --]
Fold 2: [---------------- Train ----------------] [-- Forecast H --]
Fold 3: [---------------------- Train ----------------------] [-- Forecast H --]

Mỗi fold chỉ dùng dữ liệu trước origin để fit.
~~~

Expanding window giữ toàn bộ lịch sử từ đầu đến origin. Sliding window chỉ giữ một khoảng lịch sử gần nhất. Sliding window có thể phù hợp khi quan hệ thay đổi theo thời gian, nhưng window length phải được chọn trên validation, không chọn bằng test.

### 4.4. Chọn các cutoff backtest

Giả sử horizon 14 ngày. Chọn một số cutoff nằm ở phần cuối chuỗi, mỗi cutoff cách nhau 14 ngày và còn đủ 14 ngày actual để đánh giá.

~~~python
horizon = 14
n_origins = 3

minimum_required = 29 + horizon * (n_origins + 1)
if len(y) < minimum_required:
    raise ValueError(
        f"Need at least {minimum_required} daily observations"
    )

first_cutoff_position = len(y) - n_origins * horizon - 1
cutoffs = [
    y.index[first_cutoff_position + i * horizon]
    for i in range(n_origins)
]
~~~

Cần bảo đảm dữ liệu đủ dài để có ít nhất 28 ngày lịch sử, nhiều chu kỳ mùa vụ và đủ các cửa sổ test. Trong dự án thật, số cutoff nên lớn hơn nếu dữ liệu cho phép; ba cutoff trong ví dụ chỉ để minh họa.

## 5. Mô hình thống kê: Exponential Smoothing

### 5.1. Ý tưởng

Exponential Smoothing gán trọng số lớn hơn cho quan sát gần đây. Các biến thể có thể mô hình hóa:

- Level: mức nền của chuỗi.
- Trend: xu hướng tăng/giảm.
- Seasonality: mẫu lặp theo chu kỳ.

Holt-Winters additive model phù hợp khi biên độ mùa vụ tương đối ổn định theo mức chuỗi. Multiplicative seasonality phù hợp khi biên độ mùa vụ tăng theo level, nhưng yêu cầu dữ liệu dương và cần cân nhắc khi có zero.

### 5.2. Công thức trực giác

Một dạng cập nhật level và trend:

\[
\ell_t=\alpha(y_t-s_{t-m})+(1-\alpha)(\ell_{t-1}+b_{t-1}),
\]

\[
b_t=\beta(\ell_t-\ell_{t-1})+(1-\beta)b_{t-1}.
\]

Với seasonal component additive:

\[
s_t=\gamma(y_t-\ell_t)+(1-\gamma)s_{t-m}.
\]

Trong đó:

- \(\ell_t\) là level.
- \(b_t\) là trend.
- \(s_t\) là seasonal component.
- \(m\) là seasonal period.
- \(\alpha,\beta,\gamma\) là smoothing parameters.

Đây là mô tả một dạng Holt-Winters additive; cách khởi tạo và cập nhật cụ thể phụ thuộc implementation.

### 5.3. Huấn luyện và dự báo

~~~python
from statsmodels.tsa.holtwinters import ExponentialSmoothing


def ets_forecast(history, horizon, season_length=7):
    model = ExponentialSmoothing(
        history.astype(float),
        trend="add",
        seasonal="add",
        seasonal_periods=season_length,
        initialization_method="estimated",
    )
    fitted = model.fit(optimized=True)
    forecast = fitted.forecast(horizon)
    return forecast.to_numpy(dtype=float)
~~~

Mô hình cần đủ dữ liệu để ước lượng level, trend và nhiều chu kỳ seasonality. Nếu chuỗi ngắn, seasonal initialization có thể không ổn định. Hãy so sánh với seasonal naive và kiểm tra residuals trước khi tin kết quả.

### 5.4. Khi nào thử ARIMA hoặc SARIMA?

ARIMA mô hình hóa tự tương quan sau khi xử lý sai phân phù hợp; SARIMA bổ sung cấu trúc mùa vụ. Đây là lựa chọn đáng thử khi ACF/PACF và cấu trúc chuỗi gợi ý quan hệ tuyến tính theo độ trễ.

Không chọn bậc p, d, q chỉ dựa trên một đồ thị. Có thể dùng AIC/BIC để sàng lọc trong development data, nhưng quyết định cuối vẫn phải dựa trên backtesting ngoài mẫu. Nếu thử nhiều cấu hình, cần tính đến model selection và giữ test độc lập.

## 6. Học máy: biến chuỗi thời gian thành supervised learning

### 6.1. Tạo lag features

Với forecast origin t, các feature lịch sử có thể gồm:

- y_t: quan sát mới nhất đã có.
- y_{t-7}, y_{t-14}, y_{t-28}: các mốc trễ theo tuần.
- Trung bình và độ lệch chuẩn của 7 hoặc 28 ngày gần nhất.
- Ngày trong tuần, tháng hoặc ngày trong năm của target time.
- Horizon h.

Mọi rolling statistic phải kết thúc tại origin t. Nếu tính rolling mean trên toàn bộ chuỗi rồi dùng làm feature cho ngày t, có nguy cơ đưa target tương lai vào feature.

### 6.2. Direct multi-horizon forecasting

Trong direct strategy, mỗi cặp (origin, horizon) là một dòng supervised learning:

\[
X_{t,h}\rightarrow y_{t+h}.
\]

Horizon được đưa vào làm feature. Mô hình học một hàm chung cho nhiều bước dự báo. Cách này tránh phải dùng dự báo của bước trước làm lag cho bước sau, nhưng cần đủ dữ liệu ở nhiều horizon.

Recursive strategy huấn luyện one-step model rồi lặp dự báo để đi xa hơn. Nó dễ xây dựng nhưng sai số có thể tích lũy qua từng bước. Direct và recursive nên được so sánh bằng cùng backtest.

### 6.3. Calendar features và known-future covariates

Thông tin lịch thường biết trước:

- Day of week.
- Month.
- Day of year.
- Public holiday calendar.

Các covariates như promotion plan hoặc price plan chỉ hợp lệ nếu đã được chốt tại forecast origin. Nếu dùng giá khuyến mãi thực tế được ghi sau khi phát hành dự báo, mô hình sẽ có leakage.

Không đưa actual target của tương lai vào feature. Cần lưu snapshot hoặc timestamp của các known-future covariates để có thể tái tạo chính xác điều kiện dự báo lịch sử.

### 6.4. Tạo supervised dataset cho direct forecasting

Ví dụ sau giả định y là một chuỗi daily không thiếu ngày, không có duplicate index và target đã được kiểm tra. Tạo feature chỉ từ lịch sử đến origin, còn target nằm ở ngày tương lai.

~~~python
import numpy as np
import pandas as pd


def make_direct_dataset(series, horizon=14):
    if not isinstance(series.index, pd.DatetimeIndex):
        raise TypeError("Series index must be a DatetimeIndex")
    if series.index.has_duplicates:
        raise ValueError("Series index must be unique")
    if series.isna().any():
        raise ValueError("Resolve missing target values first")
    if not series.index.equals(
        pd.date_range(series.index.min(), series.index.max(), freq="D")
    ):
        raise ValueError("Series must have a complete daily index")

    values = series.astype(float).to_numpy()
    dates = series.index
    rows = []
    min_history = 29

    for origin_pos in range(min_history - 1, len(series) - horizon):
        origin_date = dates[origin_pos]
        history = values[:origin_pos + 1]

        for step in range(1, horizon + 1):
            target_pos = origin_pos + step
            target_date = dates[target_pos]
            day_of_year = target_date.dayofyear

            rows.append({
                "origin_date": origin_date,
                "target_date": target_date,
                "horizon": step,
                "lag_1": history[-1],
                "lag_7": history[-8],
                "lag_14": history[-15],
                "lag_28": history[-29],
                "mean_7": history[-7:].mean(),
                "mean_28": history[-28:].mean(),
                "std_28": history[-28:].std(ddof=1),
                "target_dow": target_date.dayofweek,
                "target_month": target_date.month,
                "target_doy_sin": np.sin(
                    2 * np.pi * day_of_year / 365.25
                ),
                "target_doy_cos": np.cos(
                    2 * np.pi * day_of_year / 365.25
                ),
                "target": values[target_pos],
            })

    return pd.DataFrame(rows)


~~~

Trong ví dụ, lag_1 là giá trị mới nhất tại origin; lag_7 là giá trị đúng bảy ngày trước origin. Các rolling means chỉ dùng dữ liệu đến origin. Nếu chuỗi có nhiều series, phải group theo series_id và tạo lag bên trong từng group; tuyệt đối không để lag của sản phẩm này chảy sang sản phẩm khác.

### 6.5. Huấn luyện mô hình học máy

Ta dùng HistGradientBoostingRegressor như một mô hình phi tuyến cho dữ liệu bảng đã tạo feature. Nó không hiểu thứ tự thời gian tự thân; thứ tự được thể hiện qua lag, rolling và calendar features.

~~~python
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline

FEATURES = [
    "horizon",
    "lag_1",
    "lag_7",
    "lag_14",
    "lag_28",
    "mean_7",
    "mean_28",
    "std_28",
    "target_dow",
    "target_month",
    "target_doy_sin",
    "target_doy_cos",
]


def make_ml_model():
    return make_pipeline(
        SimpleImputer(strategy="median"),
        HistGradientBoostingRegressor(
            max_iter=250,
            learning_rate=0.05,
            l2_regularization=1.0,
            random_state=42,
        ),
    )
~~~

Các giá trị siêu tham số là cấu hình khởi đầu để minh họa, không phải lựa chọn tối ưu cho mọi chuỗi. Nếu cần tuning, dùng TimeSeriesSplit hoặc rolling-origin CV trên phần development trước cutoff cuối; không dùng các cửa sổ test cuối để lựa chọn.

## 7. Backtest các mô hình trên cùng forecast origins

### 7.1. Quy tắc chia dữ liệu tại mỗi cutoff

Ta tạo samples một lần. Với mỗi cutoff:

- Training rows chỉ chứa target_date không vượt quá cutoff.
- Test rows chỉ chứa origin_date bằng cutoff.
- Feature của test rows chỉ được tính từ lịch sử đến cutoff.
- Actual target ở test rows chỉ dùng để chấm điểm sau khi dự báo.

Điều này mô phỏng fixed-origin forecast cho 14 ngày tiếp theo.

### 7.2. Tạo supervised samples

Hàm make_direct_dataset đã được định nghĩa ở phần 6.4. Tạo tập mẫu một lần trước vòng backtest; mỗi cutoff chỉ lọc các hàng có target time đã quan sát.

### 7.3. Vòng lặp backtest

~~~python
import numpy as np
import pandas as pd

samples = make_direct_dataset(y, horizon=horizon)
records = []

for cutoff in cutoffs:
    history = y.loc[:cutoff]
    train_rows = samples.loc[samples["target_date"] <= cutoff]
    test_rows = (
        samples.loc[samples["origin_date"] == cutoff]
        .sort_values("horizon")
    )

    if len(test_rows) != horizon:
        raise ValueError(f"Incomplete test horizon at {cutoff}")
    if train_rows.empty:
        raise ValueError(f"No training rows available at {cutoff}")

    X_train = train_rows[FEATURES]
    y_train = train_rows["target"]
    X_test = test_rows[FEATURES]
    y_test_origin = test_rows["target"].to_numpy(dtype=float)

    naive_pred = naive_forecast(history, horizon)
    seasonal_pred = seasonal_naive_from_origin(history, horizon)
    moving_pred = moving_average_forecast(history, horizon, window=7)

    ets_pred = ets_forecast(history, horizon, season_length=7)
    ets_pred = np.maximum(ets_pred, 0.0)

    ml_model = make_ml_model()
    ml_model.fit(X_train, y_train)
    ml_pred = np.maximum(ml_model.predict(X_test), 0.0)

    for row_pos, row in enumerate(test_rows.itertuples(index=False)):
        records.append({
            "cutoff": cutoff,
            "target_date": row.target_date,
            "horizon": row.horizon,
            "actual": y_test_origin[row_pos],
            "naive": naive_pred[row_pos],
            "seasonal_naive": seasonal_pred[row_pos],
            "moving_average": moving_pred[row_pos],
            "ets": ets_pred[row_pos],
            "ml": ml_pred[row_pos],
        })

backtest = pd.DataFrame(records)
~~~

Các mô hình được chấm trên cùng target dates trong mỗi cutoff. ETS và ML được fit lại tại từng origin. Seasonal naive và naive chỉ dùng lịch sử tại origin. Việc clip dự báo ETS/ML về 0 là phù hợp khi target là số lượng không âm; nếu target có thể âm, không dùng quy tắc này.

Đoạn mã huấn luyện ML trên các supervised rows có target_date trước hoặc bằng cutoff. Mỗi target có thể xuất hiện ở nhiều cặp origin/horizon; đây là cấu trúc của direct multi-horizon training. Khi tính uncertainty của metric, phải giữ cấu trúc các dự báo theo cutoff và thời gian thay vì coi mọi dòng backtest là độc lập.

## 8. Chọn metric và so sánh kết quả

### 8.1. MAE

\[
MAE=\frac{1}{n}\sum_{i=1}^{n}|y_i-\hat y_i|.
\]

MAE có cùng đơn vị với target và ít nhạy với outlier hơn RMSE. Nếu MAE là 4, mô hình sai trung bình khoảng 4 đơn vị bán trên mỗi điểm dự báo.

### 8.2. RMSE

\[
RMSE=
\sqrt{\frac{1}{n}\sum_{i=1}^{n}(y_i-\hat y_i)^2}.
\]

RMSE phạt mạnh sai số lớn. Nó hữu ích nếu những ngày dự báo sai rất nhiều gây chi phí lớn, nhưng có thể bị chi phối bởi một vài peak.

### 8.3. WAPE

\[
WAPE=
\frac{\sum_i|y_i-\hat y_i|}
{\sum_i|y_i|}.
\]

WAPE cho biết tổng sai số tuyệt đối so với tổng độ lớn target. Nếu tổng target bằng 0, WAPE không xác định. WAPE có thể bị chi phối bởi series hoặc nhóm có volume lớn khi gộp nhiều sản phẩm.

### 8.4. Bias

\[
Bias=\frac{1}{n}\sum_i(\hat y_i-y_i).
\]

Bias dương nghĩa là mô hình dự báo cao hơn actual trung bình; bias âm nghĩa là dự báo thấp hơn. MAE thấp nhưng bias âm trong các giai đoạn cao điểm vẫn có thể tạo thiếu hàng có hệ thống.

### 8.5. MASE

Với seasonal period m:

\[
MASE=
\frac{\frac{1}{n}\sum_i|y_i-\hat y_i|}
{\frac{1}{T-m}\sum_{t=m+1}^{T}|y_t-y_{t-m}|}.
\]

Mẫu số là MAE của seasonal naive trên training history. MASE nhỏ hơn 1 nghĩa là MAE dự báo thấp hơn seasonal-naive scale trong training reference. Phải tính denominator từ training history của từng fold, không dùng test để chuẩn hóa. Nếu chuỗi training hoàn toàn lặp đúng theo chu kỳ và mẫu số bằng 0, MASE không xác định; khi đó báo MAE cùng baseline score thay vì chia cho 0.

### 8.6. Vì sao MAPE có thể gây vấn đề?

MAPE chia sai số cho actual. Khi actual bằng 0, metric không xác định; khi actual gần 0, phần trăm sai số có thể rất lớn và không ổn định. Với nhu cầu gián đoạn, ưu tiên MAE, RMSE, WAPE khi denominator hợp lệ, MASE hoặc metric theo cost.

### 8.7. Tính metric theo horizon

~~~python
import numpy as np

MODEL_COLUMNS = [
    "naive",
    "seasonal_naive",
    "moving_average",
    "ets",
    "ml",
]


def summarize_forecasts(frame):
    rows = []

    for horizon_value, group in frame.groupby("horizon"):
        actual = group["actual"].to_numpy(dtype=float)

        for model_name in MODEL_COLUMNS:
            predicted = group[model_name].to_numpy(dtype=float)
            error = predicted - actual
            denominator = np.abs(actual).sum()

            rows.append({
                "horizon": int(horizon_value),
                "model": model_name,
                "mae": np.abs(error).mean(),
                "rmse": np.sqrt(np.mean(error ** 2)),
                "wape": (
                    np.abs(error).sum() / denominator
                    if denominator > 0 else np.nan
                ),
                "bias": error.mean(),
            })

    return pd.DataFrame(rows)


metric_by_horizon = summarize_forecasts(backtest)
print(metric_by_horizon)
~~~

Nên báo thêm metric pooled qua toàn bộ horizon, nhưng không chỉ báo pooled score. Một mô hình có thể tốt ở horizon 1-3 và suy giảm mạnh ở horizon 10-14. Với quyết định đặt hàng, hiệu quả ở lead time thực tế có thể quan trọng nhất.

## 9. Phân tích sai số

### 9.1. Residual theo thời gian

Định nghĩa residual:

\[
e_t=y_t-\hat y_t.
\]

Residual dương nghĩa actual cao hơn forecast, tức mô hình dự báo thiếu. Residual âm nghĩa mô hình dự báo thừa.

Vẽ residual theo target date để tìm:

- Sai số tăng dần theo thời gian.
- Bias ở cuối tuần.
- Peak ngày lễ hoặc khuyến mãi.
- Một giai đoạn thay đổi hành vi.
- Các cụm sai số kéo dài nhiều ngày.

### 9.2. Sai số theo horizon

Sai số thường tăng khi horizon xa hơn vì:

- Tín hiệu gần đây kém liên quan hơn.
- Nhiều yếu tố bất định tích lũy.
- Future covariates chưa biết.
- Mô hình hồi quy về trung bình và bỏ lỡ peak.

So sánh MAE/RMSE theo từng horizon. Không giả định horizon 14 có thể dùng cùng ngưỡng sai số với horizon 1.

### 9.3. Sai số theo weekday và sự kiện

Tạo slice:

- Weekday.
- Weekend.
- Holiday.
- Promotion.
- Ngày có stockout.
- Nhóm demand thấp, trung bình và cao.

Nếu seasonal naive tốt ở ngày thường nhưng kém ở lễ, mô hình có thể cần calendar features hoặc event data. Tuy nhiên, chỉ thêm biến nếu biến đó được biết tại forecast origin.

### 9.4. Phân tích bias và peak

Tính bias riêng cho:

- Top 10% ngày có demand cao.
- Các ngày demand thấp.
- Các tuần có promotion.
- Các tháng có thay đổi giá.

Mô hình có thể đạt MAE thấp nhờ dự báo tốt ngày thường nhưng dự báo thiếu ở những ngày peak. Nếu peak quyết định tồn kho an toàn, metric có trọng số hoặc quantile forecast có thể phù hợp hơn.

### 9.5. So sánh paired errors

Với hai mô hình A và B trên cùng forecast origins, so sánh loss từng điểm:

\[
d_i=|y_i-\hat y_{A,i}|-|y_i-\hat y_{B,i}|.
\]

Mean d dương nghĩa B có absolute error thấp hơn trung bình trên các điểm so sánh. Có thể bootstrap theo cutoff hoặc block thời gian để ước lượng độ bất định của chênh lệch. Không bootstrap từng hàng độc lập nếu các horizon hoặc target dates có phụ thuộc.

## 10. Độ bất định và khoảng dự báo

### 10.1. Điểm dự báo không cho biết độ bất định

Hai ngày cùng có forecast 30 đơn vị nhưng độ bất định khác nhau:

- Ngày thường có lịch sử ổn định.
- Ngày có chương trình khuyến mãi lớn hoặc nguồn cung chưa chắc chắn.

Chỉ báo point forecast có thể che giấu rủi ro này. Hệ thống có thể cung cấp quantiles hoặc prediction intervals để lập kế hoạch tồn kho.

### 10.2. Residual-based intervals

Một cách đơn giản là lấy residual ngoài mẫu từ validation/backtesting:

\[
e_i=y_i-\hat y_i.
\]

Tại mỗi horizon h, lấy quantiles residual \(q_{\alpha/2,h}\) và \(q_{1-\alpha/2,h}\), rồi tạo:

\[
L_{t,h}=\hat y_{t,h}+q_{\alpha/2,h},
\quad
U_{t,h}=\hat y_{t,h}+q_{1-\alpha/2,h}.
\]

Phải ước lượng quantiles từ validation residuals, không dùng test actual để tạo khoảng rồi đánh giá chính khoảng đó. Kiểm tra empirical coverage và width trên test độc lập.

### 10.3. Giới hạn của residual intervals

Residual quantiles giả định sai số validation đại diện cho sai số tương lai. Khi có concept drift, thay đổi chính sách hoặc seasonality mới, coverage có thể giảm. Nếu dữ liệu có nhóm, có thể cần intervals theo group; nếu demand không âm, cần xử lý giới hạn dưới 0 và đánh giá lại coverage sau clipping.

Conformal prediction có thể tạo prediction intervals với bảo đảm marginal coverage dưới giả định exchangeability và thiết kế calibration phù hợp. Với chuỗi thời gian có phụ thuộc, không được áp dụng công thức exchangeable đơn giản rồi mặc định coverage được bảo đảm; cần phương pháp và giả định dành cho time series.

## 11. Diễn giải và chọn mô hình

### 11.1. Bảng quyết định

| Kết quả thực nghiệm | Diễn giải có thể | Hành động tiếp theo |
| --- | --- | --- |
| Naive tốt nhất | Chuỗi ít cải thiện được từ feature hiện có | Giữ baseline, kiểm tra dữ liệu và horizon |
| Seasonal naive tốt hơn naive | Có seasonality ổn định | Dùng làm mốc tối thiểu |
| ETS tốt ở horizon ngắn | Level/trend/seasonality hữu ích | Kiểm tra residual và ổn định theo fold |
| ML tốt ở peak nhưng kém ngày thường | Feature sự kiện có thể hữu ích nhưng chưa ổn định | Phân tích slice và kiểm tra event availability |
| ML tốt pooled nhưng kém horizon dài | Lợi ích tập trung ở dự báo gần | Chọn mô hình theo lead time nghiệp vụ |
| Mọi mô hình đều kém ở một giai đoạn | Có thể có data issue hoặc structural break | Điều tra dữ liệu và thay đổi hệ thống |

Không chọn mô hình chỉ dựa trên một score trung bình. Cân nhắc:

- Metric chính theo cost.
- Hiệu quả theo horizon.
- Bias ở peak.
- Độ ổn định giữa các cutoff.
- Chi phí fit và serving.
- Khả năng giải thích và bảo trì.

### 11.2. Khi nào mô hình học máy không đáng dùng?

Nếu ML chỉ cải thiện rất nhỏ so với seasonal naive, nhưng cần nhiều feature khó duy trì, cần pipeline phức tạp và có nguy cơ leakage cao, lợi ích vận hành có thể không bù chi phí.

Một baseline đơn giản nhưng ổn định có thể là lựa chọn tốt hơn. Mục tiêu của thực nghiệm là tìm mô hình phù hợp quyết định, không phải chứng minh mô hình phức tạp luôn thắng.

### 11.3. Tổng quát hóa sang sản phẩm hoặc cửa hàng mới

Ví dụ hiện tại chỉ dùng một chuỗi. Nếu triển khai cho nhiều sản phẩm:

- Split theo thời gian để đánh giá dự báo tương lai cho sản phẩm đã biết.
- Hold out toàn bộ product/store groups để đánh giá series mới.
- Tính metric macro theo series để mỗi series có trọng số ngang nhau.
- Tính metric micro theo tổng volume để phản ánh quy mô vận hành.
- Báo tỷ lệ series mà ML thắng seasonal naive.

Một global model có thể học từ nhiều series, nhưng phải có series identifier hoặc metadata hợp lệ và kiểm tra cold-start cho series chưa thấy. Không dùng ID để ghi nhớ nếu mục tiêu là tổng quát hóa sang ID mới.

## 12. Triển khai và giám sát

### 12.1. Hợp đồng dự báo

Một forecast record nên lưu:

- series_id.
- forecast_origin.
- target_date.
- horizon.
- point_forecast.
- lower/upper interval nếu có.
- model_version.
- data_snapshot/version.
- feature_version.

Lưu forecast origin và target date để có thể ghép dự báo với actual sau này. Không ghi đè dự báo cũ bằng dự báo mới; cần giữ lịch sử forecast vintages để đánh giá đúng những gì hệ thống đã biết ở từng thời điểm.

### 12.2. Monitoring

Theo dõi:

- Missingness và độ trễ dữ liệu.
- Thay đổi phân phối target.
- Bias và MAE theo horizon.
- Sai số trong ngày peak.
- Tần suất stockout.
- Coverage của prediction intervals.
- Tỷ lệ model fallback.

Metric chỉ tính khi actual đã đủ trưởng thành. Với dữ liệu đến trễ, dùng cohort có đủ thời gian hoàn tất thay vì xem nhãn chưa đến là zero.

### 12.3. Retraining policy

Không retrain chỉ vì một ngày có sai số lớn. Xây dựng quy tắc dựa trên:

- Số ngày hoặc số tuần liên tục metric vượt ngưỡng.
- Drift có ý nghĩa vận hành.
- Thay đổi sản phẩm, giá, lịch hoặc nguồn cung.
- Lịch retraining định kỳ.

Mọi model mới phải qua cùng backtesting protocol và được so sánh với baseline hiện hành trước khi phát hành.

### 12.4. Fallback

Nếu pipeline ML lỗi hoặc feature không hợp lệ:

- Có thể fallback về seasonal naive đã kiểm thử.
- Ghi rõ model version và lý do fallback.
- Không âm thầm thay dự báo bằng 0.
- Theo dõi tỷ lệ fallback và điều tra nguyên nhân.

## 13. Báo cáo dự án

Một báo cáo thực nghiệm ngắn nên gồm:

1. Câu hỏi kinh doanh, target, tần suất và horizon.
2. Nguồn dữ liệu, thời gian, cách xử lý missingness và stockout.
3. Forecast origin và quy tắc feature availability.
4. Baselines được so sánh.
5. Cấu hình mô hình thống kê và học máy.
6. Rolling-origin backtesting protocol.
7. Metric tổng thể và theo horizon.
8. Phân tích bias, peak, weekday và giai đoạn lỗi.
9. Khoảng dự báo và coverage nếu có.
10. Lựa chọn mô hình, giới hạn và kế hoạch monitoring.

Không chỉ ghi mô hình thắng. Cần giải thích nó thắng ở đâu, thua ở đâu, có ổn định qua các cutoff không và giả định nào cần đúng để kết quả còn giá trị.

## 14. Bài tập tự luyện

Hãy tự giải trước khi xem phần gợi ý tự đối chiếu.

### Bài 1 — Xác định forecast contract

Một nhà bán lẻ cần dự báo nhu cầu 21 ngày để đặt hàng từ nhà cung cấp. Lead time trung bình là 12 ngày.

a. Xác định forecast horizon và forecast origin phù hợp.

b. Nêu ba feature có thể biết trước origin và hai feature không được dùng nếu chỉ biết sau origin.

c. Vì sao cần lưu forecast vintages?

### Bài 2 — Chọn baseline

Doanh số một sản phẩm có mẫu lặp rõ theo thứ trong tuần. Naive forecast có MAE 12; seasonal naive có MAE 7; moving average 7 ngày có MAE 10.

a. Baseline nào phù hợp nhất để làm mốc?

b. Một mô hình ML có MAE 6,8 trên cùng test có đủ để kết luận nên triển khai không?

c. Cần xem thêm những chỉ số nào?

### Bài 3 — Phát hiện leakage

Nhóm tạo feature rolling_mean_7 bằng cách gọi rolling(7).mean() trên toàn bộ chuỗi rồi dùng feature đó dự đoán target cùng ngày.

a. Vì sao đây có thể là leakage?

b. Viết cách tạo rolling feature chỉ dùng lịch sử đã quan sát.

c. Nếu dự báo ngày tiếp theo từ origin t, rolling window phải kết thúc ở thời điểm nào?

### Bài 4 — Đánh giá theo horizon

Mô hình A có MAE 4 ở horizon 1 và 13 ở horizon 14. Mô hình B có MAE 6 ở horizon 1 và 9 ở horizon 14.

a. Mô hình nào tốt hơn cho dự báo ngày kế tiếp?

b. Mô hình nào tốt hơn cho horizon 14?

c. Nếu cần lập kế hoạch tồn kho cho toàn bộ 14 ngày, nên so sánh thêm gì?

### Bài 5 — Diễn giải bias

Một mô hình có MAE thấp nhất nhưng bias trung bình ở top 10% ngày nhu cầu cao là -8.

a. Bias âm có nghĩa gì theo định nghĩa trong bài?

b. Vì sao kết quả này có thể nguy hiểm cho tồn kho?

c. Nêu hai hướng cải thiện có thể thử.

### Bài 6 — Tổng quát hóa

Một global ML model tốt trên random split các dòng từ 50 cửa hàng nhưng kém khi giữ riêng 10 cửa hàng làm test.

a. Random split đã đánh giá loại tổng quát hóa nào?

b. Holdout theo cửa hàng đánh giá điều gì?

c. Nêu hai nguyên nhân có thể khiến hiệu quả giảm.

### Gợi ý tự đối chiếu

**Bài 1.** a. Horizon ít nhất bao phủ lead time 12 ngày và có thể dùng 21 ngày theo yêu cầu kế hoạch; origin là thời điểm dữ liệu bán đã được xác nhận trước khi phát hành đơn. b. Day of week, holiday calendar đã biết, promotion plan đã phê duyệt; không dùng actual demand tương lai hoặc giá thực tế chỉ được ghi sau origin. c. Vintages cho biết tại mỗi thời điểm hệ thống đã dự báo gì với thông tin nào, tránh đánh giá lại bằng dữ liệu đã biết sau đó.

**Bài 2.** a. Seasonal naive có MAE 7 là baseline tốt nhất trong các lựa chọn đã cho. b. Chưa; cải thiện 0,2 có thể nhỏ hơn biến động giữa cutoff hoặc không có ý nghĩa nghiệp vụ. c. RMSE, WAPE, bias, metric theo horizon/peak và độ ổn định qua rolling origins.

**Bài 3.** a. Rolling mean ở ngày t có thể chứa y_t, tức target cùng ngày; nếu dự báo y_t trước khi quan sát nó thì thông tin bị rò rỉ. b. Dùng shift(1).rolling(7).mean() cho dự báo target tại t từ các ngày trước t. c. Nếu origin là cuối ngày t, feature lịch sử có thể kết thúc ở y_t; không được dùng y_{t+1}.

**Bài 4.** a. A tốt hơn ở horizon 1. b. B tốt hơn ở horizon 14. c. So sánh metric pooled, tổng nhu cầu 14 ngày, bias và cost-weighted loss theo quyết định đặt hàng.

**Bài 5.** a. Dự báo thấp hơn actual trung bình 8 đơn vị trong nhóm peak. b. Có thể đặt thiếu hàng đúng vào ngày nhu cầu cao, gây mất doanh thu hoặc dịch vụ. c. Thêm feature sự kiện đã biết trước origin; thử quantile forecast hoặc loss bất đối xứng; kiểm tra dữ liệu stockout và peak labels.

**Bài 6.** a. Random split chủ yếu đánh giá các dòng mới từ cửa hàng đã xuất hiện trong train. b. Holdout theo cửa hàng đánh giá chuyển sang cửa hàng chưa thấy. c. Cửa hàng mới có phân phối nhu cầu khác; model dựa vào store ID hoặc đặc điểm riêng của các cửa hàng train; metadata cho cửa hàng mới thiếu.

## Tổng kết

Dự báo chuỗi thời gian cần bắt đầu từ forecast contract: target, tần suất, origin và horizon. Baseline naive và seasonal naive tạo mốc tối thiểu; Exponential Smoothing mô hình hóa level, trend và seasonality; học máy khai thác lag, rolling và calendar features nhưng chỉ khi feature được biết tại origin. Rolling-origin backtesting giữ đúng trật tự thời gian và mô phỏng quy trình phát hành dự báo. So sánh MAE, RMSE, WAPE, bias và MASE theo horizon, đồng thời phân tích peak, weekday, stockout và structural breaks. Chỉ chọn mô hình khi lợi ích ổn định, có ý nghĩa vận hành và vượt baseline trên dữ liệu tương lai chưa dùng để fit. Sau triển khai, lưu forecast vintages, theo dõi sai số và coverage, rồi retrain hoặc fallback theo quy tắc đã xác định.
