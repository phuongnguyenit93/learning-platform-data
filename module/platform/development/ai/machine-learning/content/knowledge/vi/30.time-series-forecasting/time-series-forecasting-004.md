# Chuyển dự báo thành bài toán hồi quy với lag và rolling feature

## 1. Từ chuỗi thời gian sang bài toán học có giám sát

Một chuỗi thời gian là tập các quan sát được ghi nhận theo thứ tự thời gian. Ví dụ:

- Doanh thu theo ngày của một cửa hàng.
- Số lượt truy cập website theo giờ.
- Nhu cầu điện theo từng khoảng 15 phút.
- Nhiệt độ và độ rung của máy theo thời gian.
- Số đơn hàng đang chờ xử lý vào cuối mỗi ngày.

Mục tiêu dự báo là dùng thông tin đã có tại một thời điểm để ước lượng giá trị ở thời điểm tương lai. Ta có thể chuyển bài toán này thành hồi quy bằng cách tạo các cặp đặc trưng và mục tiêu từ chuỗi:

\[
X_t \longrightarrow y_{t+h}
\]

Trong đó:

- \(t\) là thời điểm ra dự báo (*forecast origin*).
- \(h\) là khoảng dự báo (*forecast horizon*).
- \(X_t\) là tập đặc trưng chỉ sử dụng thông tin có sẵn tại hoặc trước \(t\).
- \(y_{t+h}\) là giá trị cần dự báo sau \(h\) bước.

Các giá trị quá khứ của biến mục tiêu được đưa vào đặc trưng dưới dạng **lag features**. Thống kê của một cửa sổ quá khứ được đưa vào dưới dạng **rolling features**. Ta cũng có thể bổ sung đặc trưng lịch, xu hướng và biến ngoại sinh nếu chúng thực sự có sẵn tại thời điểm dự báo.

Khi đã tạo bảng dữ liệu supervised, nhiều mô hình hồi quy quen thuộc như Linear Regression, Ridge, Random Forest, Gradient Boosting hoặc các mô hình khác có thể được dùng để học quan hệ giữa đặc trưng và giá trị tương lai.

Trong mô-đun **AI_MACHINE_LEARNING**, việc chuyển dự báo thành hồi quy là một ví dụ về cách biến bài toán thực tế thành bài toán học máy: xác định mục tiêu, chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình, rồi phân tích sai số và khả năng khái quát hóa. Với chuỗi thời gian, thứ tự thời gian và thời điểm thông tin sẵn có phải được giữ đúng trong toàn bộ quy trình.

Sau bài học, bạn có thể:

- Xác định forecast origin, horizon và target của một bài toán dự báo.
- Chuyển một chuỗi thành bảng supervised learning.
- Tạo lag features, rolling statistics, expanding features và sai phân.
- Bổ sung đặc trưng lịch và biến ngoại sinh đúng thời điểm.
- Xử lý riêng từng chuỗi khi dữ liệu có nhiều đối tượng.
- Nhận diện target leakage do shift, rolling window hoặc chia dữ liệu sai.
- Chia train/validation/test theo thời gian và purge các nhãn vượt qua ranh giới.
- Xây dựng baseline và đánh giá mô hình bằng MAE, RMSE, MASE hoặc các metric phù hợp.
- Dùng pandas và scikit-learn để tạo pipeline dự báo có thể tái lập.

## 2. Xác định forecast origin, horizon và target

### 2.1. Forecast origin

Forecast origin là thời điểm mà hệ thống thực sự phải đưa ra dự báo. Ký hiệu \(t\).

Tại thời điểm này, ta chỉ được sử dụng dữ liệu đã biết. Ví dụ, nếu dự báo nhu cầu ngày mai vào cuối ngày hôm nay, các đơn hàng đã ghi nhận đến hôm nay có thể được dùng; số đơn thực tế của ngày mai chưa thể dùng.

### 2.2. Forecast horizon

Horizon \(h\) xác định dự báo đi xa bao nhiêu bước:

- \(h=1\): dự báo bước tiếp theo.
- \(h=7\): dự báo sau 7 bước nếu dữ liệu có tần suất ngày.
- \(h=24\): dự báo sau 24 bước nếu dữ liệu có tần suất giờ.

Horizon được tính theo số bước của chuỗi đã chuẩn hóa, không mặc định là số ngày. Nếu dữ liệu thiếu thời điểm hoặc không đều, cần xác định lại lưới thời gian trước khi dùng shift(h).

### 2.3. Target tương lai

Với chuỗi \(y_t\), target cho horizon \(h\) là:

\[
\boxed{target_t=y_{t+h}}
\]

Trong pandas, nếu mỗi hàng là một thời điểm và dữ liệu đã được sắp xếp đúng:

~~~python
horizon = 1
df["target"] = df["y"].shift(-horizon)
~~~

shift(-horizon) đưa giá trị tương lai lên cùng hàng với forecast origin hiện tại. Đây là cột nhãn, không phải đặc trưng.

Ví dụ:

| Thời điểm gốc \(t\) | \(y_t\) | Target \(y_{t+1}\) |
| --- | ---: | ---: |
| Ngày 1 | 10 | 12 |
| Ngày 2 | 12 | 11 |
| Ngày 3 | 11 | 15 |
| Ngày 4 | 15 | 14 |
| Ngày 5 | 14 |  |

Hàng ngày 1 dùng thông tin ngày 1 để dự báo target ngày 2. Hàng cuối không có target tương lai trong dữ liệu nên sẽ bị loại khỏi tập supervised.

### 2.4. Một hàng là một lần ra quyết định

Khi thiết kế bảng supervised, cần thống nhất rằng hàng tại \(t\) biểu diễn thông tin có thể truy cập tại forecast origin \(t\). Mọi đặc trưng trên hàng đó phải được tính từ dữ liệu sẵn có tại thời điểm này.

Cách định nghĩa này giúp kiểm tra từng cột:

- Giá trị có được biết tại \(t\) không?
- Cột có vô tình chứa thông tin từ \(t+1\) hoặc xa hơn không?
- Cửa sổ rolling có kết thúc tại \(t\) hay vượt qua \(t\)?
- Biến ngoại sinh tương lai có thật sự được biết trước hay chỉ được quan sát sau khi sự kiện xảy ra?

## 3. Lag features: đưa lịch sử vào đặc trưng

### 3.1. Lag là gì?

Lag feature là giá trị của chuỗi tại một số bước trước forecast origin:

\[
\boxed{lag_k(t)=y_{t-k}}
\]

Ví dụ:

- **lag_0**: giá trị hiện tại \(y_t\), nếu giá trị này đã được quan sát tại forecast origin.
- **lag_1**: giá trị ở bước trước \(y_{t-1}\).
- **lag_7**: giá trị cách hiện tại 7 bước.
- **lag_24**: giá trị cách hiện tại 24 bước.

Với dữ liệu ngày, lag_7 thường biểu diễn cùng thứ trong tuần trước. Với dữ liệu giờ, lag_24 có thể biểu diễn cùng giờ ngày trước, nếu chuỗi có tần suất giờ đều.

Tên lag phải được hiểu theo forecast origin. Một số tài liệu định nghĩa lag_1 là một bước trước target; khi đó cách đặt tên có thể lệch một bước so với ví dụ này. Hãy ghi rõ quy ước để tránh nhầm lẫn.

### 3.2. Tạo lag bằng pandas

~~~python
for lag in [0, 1, 2, 7, 14]:
    df[f"lag_{lag}"] = df["y"].shift(lag)
~~~

shift(0) là giá trị tại thời điểm hiện tại. Chỉ dùng nó nếu hệ thống có giá trị \(y_t\) tại forecast origin. Nếu dự báo được tạo trước khi \(y_t\) được quan sát, không được dùng lag_0.

Các lag xa hơn có thể mô tả chu kỳ hoặc ảnh hưởng kéo dài. Tuy nhiên, thêm quá nhiều lag có thể làm tăng số chiều, gây tương quan mạnh giữa đặc trưng và cần nhiều dữ liệu hơn để học ổn định.

### 3.3. Chọn lag theo tần suất và kiến thức miền

Một số lựa chọn thường gặp:

| Dữ liệu | Lag có thể thử | Ý nghĩa |
| --- | --- | --- |
| Nhu cầu theo ngày | 1, 7, 14, 28 | Hôm qua, tuần trước, hai tuần trước, bốn tuần trước |
| Nhu cầu theo giờ | 1, 24, 48, 168 | Giờ trước, ngày trước, hai ngày trước, tuần trước |
| Dữ liệu theo tháng | 1, 12, 24 | Tháng trước, cùng tháng năm trước, hai năm trước |
| Dữ liệu theo quý | 1, 4, 8 | Quý trước, cùng quý năm trước, hai năm trước |

Đây là các lag khởi đầu để thử nghiệm, không phải quy tắc bắt buộc. Nếu chu kỳ thực tế không khớp lịch, cần dùng phân tích dữ liệu và validation để lựa chọn.

### 3.4. Seasonal lag

Nếu chuỗi có chu kỳ \(s\), seasonal lag thường là:

\[
y_{t-s},y_{t-2s},\ldots
\]

Ví dụ chu kỳ tuần của dữ liệu ngày có \(s=7\). Seasonal lag giúp mô hình so sánh với cùng vị trí trong chu kỳ trước đó.

Seasonal lag khác với đặc trưng lịch:

- Seasonal lag lấy giá trị lịch sử của target.
- Đặc trưng lịch mô tả ngày trong tuần, tháng, ngày lễ hoặc vị trí mùa vụ đã biết.

Có thể dùng cả hai nếu chúng mang thông tin bổ sung.

## 4. Rolling features: tóm tắt một cửa sổ lịch sử

### 4.1. Rolling window là gì?

Rolling feature tính thống kê trên một cửa sổ gồm các quan sát liên tiếp. Ví dụ với cửa sổ 7 bước:

\[
\operatorname{rollingMean}_7(t)
=
\frac{1}{7}\sum_{i=0}^{6}y_{t-i}.
\]

Vì cửa sổ kết thúc tại \(t\), công thức này dùng \(y_t\) và sáu giá trị trước đó. Nó hợp lệ nếu \(y_t\) đã có tại forecast origin.

Các thống kê phổ biến:

- Trung bình (mean).
- Độ lệch chuẩn (std).
- Min và max.
- Median.
- Sum.
- Quantile.
- Số lượng quan sát hợp lệ.

### 4.2. Tạo rolling feature

~~~python
windows = [7, 14, 28]

for window in windows:
    rolling = df["y"].rolling(
        window=window,
        min_periods=window,
    )

    df[f"rolling_mean_{window}"] = rolling.mean()
    df[f"rolling_std_{window}"] = rolling.std()
    df[f"rolling_min_{window}"] = rolling.min()
    df[f"rolling_max_{window}"] = rolling.max()
~~~

min_periods=window yêu cầu đủ số quan sát trong cửa sổ. Những hàng đầu chuỗi chưa đủ lịch sử sẽ có giá trị thiếu và cần được xử lý trước khi huấn luyện.

Nếu cho phép min_periods nhỏ hơn window, các hàng đầu có thể được tính từ ít quan sát hơn. Khi đó mô hình cần biết số lượng quan sát thực sự trong cửa sổ, hoặc cần thêm đặc trưng đếm để phân biệt.

### 4.3. Rolling và leakage: phải xét forecast origin

Có hai cách căn chỉnh thường gặp:

**Cách A — Hàng là forecast origin \(t\), target là \(y_{t+h}\):**

\[
target_t=y_{t+h}
\]

Rolling window kết thúc tại \(t\) có thể dùng \(y_t\), vì giá trị hiện tại đã biết tại thời điểm dự báo.

**Cách B — Hàng là thời điểm target \(t\), target là \(y_t\):**

Nếu dự báo \(y_t\) bằng dữ liệu trước \(t\), rolling phải kết thúc ở \(t-1\). Có thể viết:

~~~python
df["rolling_mean_7"] = (
    df["y"]
    .shift(1)
    .rolling(window=7, min_periods=7)
    .mean()
)
~~~

Đây là lỗi phổ biến: tính rolling trên y rồi dùng nó để dự báo chính y ở cùng hàng. Khi đó target đã tham gia vào feature.

Không có công thức shift duy nhất đúng cho mọi bảng. Cần xác định hàng đại diện cho forecast origin hay target time rồi căn chỉnh nhất quán.

### 4.4. Rolling standard deviation và độ biến động

Độ lệch chuẩn trong cửa sổ có thể biểu diễn mức biến động gần đây:

\[
rollingStd_w(t)
=
\sqrt{
\frac{1}{w-1}
\sum_{i=0}^{w-1}
(y_{t-i}-\bar y_t)^2
}.
\]

Một giai đoạn có trung bình ổn định nhưng biến động tăng có thể cần dự báo khác với giai đoạn ít biến động. Rolling standard deviation cung cấp thông tin này.

### 4.5. Rolling sum và dữ liệu đếm

Với số đơn hàng, số lỗi hoặc lượt truy cập, rolling sum có thể mô tả tổng hoạt động trong cửa sổ. Tuy nhiên, rolling sum và rolling mean có ý nghĩa khác nhau:

- Mean phản ánh mức trung bình mỗi bước.
- Sum phản ánh tổng lượng trong cả cửa sổ.
- Nếu cửa sổ có độ dài khác nhau do thiếu dữ liệu, cần kiểm tra số quan sát hợp lệ.

### 4.6. Expanding features

Expanding window dùng toàn bộ lịch sử từ đầu chuỗi đến forecast origin:

\[
expandingMean(t)=
\frac{1}{t+1}\sum_{i=0}^{t}y_i.
\]

Ví dụ:

~~~python
df["expanding_mean"] = df["y"].expanding(
    min_periods=5
).mean()
~~~

Expanding mean có thể mô tả mức nền dài hạn. Nhưng nó phản ứng chậm khi chuỗi có thay đổi chế độ. Rolling window nhạy hơn với biến động gần đây; expanding window ổn định hơn nhưng có thể giữ quá nhiều ảnh hưởng từ quá khứ xa.

## 5. Sai phân và đặc trưng thay đổi

### 5.1. First difference

Sai phân bậc một:

\[
\Delta y_t=y_t-y_{t-1}.
\]

Nó mô tả mức thay đổi giữa hai bước liên tiếp. Có thể dùng sai phân làm feature:

~~~python
df["diff_1"] = df["y"].diff(1)
~~~

Với hàng là forecast origin \(t\), diff_1 chỉ dùng \(y_t\) và \(y_{t-1}\), hợp lệ nếu cả hai đã quan sát.

### 5.2. Seasonal difference

Với chu kỳ \(s\):

\[
\Delta_s y_t=y_t-y_{t-s}.
\]

Ví dụ, với dữ liệu ngày có chu kỳ tuần, chênh lệch giữa hôm nay và cùng thứ tuần trước có thể phản ánh thay đổi so với mùa vụ gần nhất.

~~~python
df["seasonal_diff_7"] = df["y"] - df["y"].shift(7)
~~~

### 5.3. Tỷ lệ thay đổi

Tỷ lệ thay đổi:

\[
r_t=\frac{y_t-y_{t-1}}{y_{t-1}}
\]

có thể hữu ích khi mức thay đổi tương đối quan trọng hơn thay đổi tuyệt đối. Cần xử lý trường hợp mẫu số bằng 0 và chuỗi có giá trị âm.

### 5.4. Khi nào không nên dùng sai phân?

Sai phân có thể làm mất thông tin về mức tuyệt đối. Nếu mục tiêu là dự báo doanh thu, mô hình cần biết cả mức doanh thu hiện tại lẫn tốc độ thay đổi. Vì vậy, thường nên giữ cả level và difference nếu chúng bổ sung thông tin và validation xác nhận lợi ích.

## 6. Đặc trưng lịch và mùa vụ

### 6.1. Calendar features

Các đặc trưng lịch thường được biết trước:

- Giờ trong ngày.
- Ngày trong tuần.
- Ngày trong tháng.
- Tháng.
- Quý.
- Cuối tuần.
- Ngày lễ đã lên lịch.
- Ngày đầu hoặc cuối kỳ thanh toán.

Ví dụ:

~~~python
df["day_of_week"] = df["target_time"].dt.dayofweek
df["month"] = df["target_time"].dt.month
df["is_weekend"] = (
    df["day_of_week"] >= 5
).astype(int)
~~~

Ở đây target_time là timestamp của thời điểm cần dự báo. Nếu ngày tương lai đã được biết theo lịch, calendar features của target time có thể được dùng tại forecast origin.

Cần tránh dùng một cột sự kiện chỉ được xác nhận sau khi target xảy ra. Ví dụ, trạng thái "ngày có khuyến mãi thực tế" chỉ hợp lệ nếu lịch khuyến mãi đã được biết trước lúc ra dự báo.

### 6.2. Mã hóa chu kỳ bằng sin/cos

Giờ trong ngày hoặc tháng trong năm có tính tuần hoàn. Nếu mã hóa trực tiếp bằng số nguyên, giờ 23 và giờ 0 có vẻ cách nhau 23 đơn vị dù thực tế liền kề.

Với chu kỳ \(s\), có thể tạo:

\[
x_{\sin}=\sin\left(\frac{2\pi t}{s}\right),
\qquad
x_{\cos}=\cos\left(\frac{2\pi t}{s}\right).
\]

Ví dụ chu kỳ 24 giờ:

~~~python
import numpy as np

hour = df["target_time"].dt.hour

df["hour_sin"] = np.sin(2 * np.pi * hour / 24)
df["hour_cos"] = np.cos(2 * np.pi * hour / 24)
~~~

Cặp sin/cos giữ quan hệ tuần hoàn giữa cuối và đầu chu kỳ. Với tháng hoặc ngày trong năm, cần chọn chu kỳ phù hợp với lịch sử dụng; năm nhuận và độ dài tháng có thể cần xử lý riêng.

### 6.3. Xu hướng

Có thể tạo biến thời gian tăng dần:

\[
trend_t=t.
\]

Trend giúp mô hình tuyến tính học xu hướng dài hạn. Tuy nhiên, xu hướng có thể thay đổi hoặc đảo chiều; ngoại suy một đường thẳng xa tương lai có thể sai. Cần kiểm tra bằng validation theo thời gian và cân nhắc cửa sổ huấn luyện gần đây.

## 7. Biến ngoại sinh và dữ liệu tương lai đã biết

### 7.1. Exogenous features

Biến ngoại sinh là biến có liên quan đến target nhưng không phải giá trị trễ của chính target. Ví dụ:

- Giá bán hoặc mức giảm giá.
- Lịch khuyến mãi.
- Nhiệt độ dự báo thời tiết.
- Số ngày nghỉ lễ.
- Lịch sự kiện.
- Kế hoạch vận hành.

Biến này có thể cải thiện dự báo nếu có sẵn tại forecast origin.

### 7.2. Phân biệt biến tương lai đã biết và chưa biết

Ví dụ, khi dự báo doanh số tuần sau:

- Lịch khuyến mãi đã được chốt: có thể dùng.
- Ngày trong tuần: có thể dùng.
- Nhiệt độ thực tế tuần sau: chưa biết.
- Dự báo thời tiết được phát hành trước thời điểm dự báo: có thể dùng bản dự báo đó.
- Số lượng khách thực tế tuần sau: chưa biết.

Nếu dùng giá trị thực tế tương lai thay cho giá trị dự báo có sẵn tại thời điểm ra quyết định, mô hình bị leakage và kết quả backtest sẽ lạc quan giả tạo.

### 7.3. Lưu vintage của dữ liệu dự báo

Với biến ngoại sinh có dự báo, cần lưu phiên bản thông tin đã biết tại forecast origin (*data vintage*). Ví dụ, dự báo thời tiết phát hành 7 ngày trước có thể khác dữ liệu thời tiết được cập nhật vào ngày xảy ra sự kiện.

Backtest đúng phải dùng đúng bản dự báo mà hệ thống có thể truy cập tại thời điểm ra quyết định, không dùng dữ liệu đã được hiệu chỉnh sau đó.

## 8. Nhiều chuỗi thời gian

### 8.1. Dữ liệu panel

Một hệ thống có thể theo dõi nhiều cửa hàng, sản phẩm hoặc thiết bị. Khi đó dữ liệu có dạng:

| series_id | time | y |
| --- | --- | ---: |
| Store A | Ngày 1 | 10 |
| Store A | Ngày 2 | 12 |
| Store B | Ngày 1 | 7 |
| Store B | Ngày 2 | 8 |

Lag và rolling phải được tính riêng trong từng chuỗi. Nếu không, giá trị cuối của Store A có thể bị dùng làm lag của Store B.

### 8.2. Tạo lag theo nhóm

~~~python
df = df.sort_values(["series_id", "time"]).copy()

for lag in [1, 7, 14]:
    df[f"lag_{lag}"] = (
        df.groupby("series_id")["y"]
        .shift(lag)
    )
~~~

### 8.3. Tạo rolling theo nhóm

Có thể dùng rolling trong từng nhóm, bảo đảm cửa sổ không vượt qua ranh giới series:

~~~python
df["rolling_mean_7"] = (
    df.groupby("series_id")["y"]
    .transform(
        lambda values: values.rolling(
            window=7,
            min_periods=7,
        ).mean()
    )
)
~~~

Trong cách căn chỉnh forecast origin \(t\), cửa sổ kết thúc tại giá trị hiện tại \(y_t\). Nếu target là giá trị ở cùng hàng, cần shift trước khi rolling.

### 8.4. Thêm đặc trưng định danh chuỗi

series_id có thể được mã hóa thành category hoặc embedding tùy mô hình. Nó giúp mô hình học khác biệt mức nền giữa các đối tượng.

Tuy nhiên, nếu mục tiêu là dự báo cho cửa hàng mới chưa từng thấy, dùng ID như feature có thể không khái quát hóa. Cần xác định đánh giá là:

- Dự báo tương lai cho các series đã biết.
- Dự báo cho series hoàn toàn mới.
- Dự báo cho cả series cũ và mới.

Cách chia dữ liệu và lựa chọn đặc trưng phải phản ánh mục tiêu này.

## 9. Tạo bảng supervised và kiểm soát leakage

### 9.1. Quy tắc căn chỉnh

Với forecast origin \(t\) và horizon \(h\), một hàng hợp lệ có dạng:

| Cột | Giá trị | Có sẵn tại \(t\)? |
| --- | --- | --- |
| lag_0 | \(y_t\) | Có, nếu đo xong tại origin |
| lag_1 | \(y_{t-1}\) | Có |
| lag_7 | \(y_{t-7}\) | Có |
| rolling_mean_7 | Trung bình từ \(t-6\) đến \(t\) | Có |
| diff_1 | \(y_t-y_{t-1}\) | Có |
| target_calendar | Lịch của \(t+h\) | Có nếu lịch đã biết |
| target | \(y_{t+h}\) | Không; chỉ dùng làm nhãn |

Nếu lag_0 không có sẵn tại thời điểm phát dự báo, phải bỏ cột đó và dịch các lag còn lại theo đúng quy ước.

### 9.2. Các dạng leakage thường gặp

- Dùng target tương lai trong feature.
- Rolling window vô tình bao gồm target cần dự báo.
- Tính trung bình hoặc scaler trên toàn bộ train và test trước khi chia.
- Dùng dữ liệu ngoại sinh thực tế tương lai thay cho vintage có sẵn.
- Dùng dữ liệu được cập nhật hồi tố mà hệ thống lúc đó chưa biết.
- Tính lag không phân nhóm cho dữ liệu nhiều series.
- Chia ngẫu nhiên các hàng khiến cùng một giai đoạn hoặc nhãn tương lai xuất hiện ở cả train và test.
- Dùng target của các origin train vượt qua thời điểm bắt đầu test.

### 9.3. Purge theo horizon

Nếu hàng \(t\) có nhãn \(y_{t+h}\), những hàng train gần ranh giới có thể có target nằm sau thời điểm bắt đầu test. Khi đó, cần loại một khoảng (*gap* hoặc *purge*) giữa train và test.

Với một chuỗi đều, mỗi hàng tương ứng một bước và target được dịch đúng \(h\) bước, có thể loại ít nhất \(h\) forecast origin cuối của train trước khi bắt đầu test liên tục.

Nếu dữ liệu không đều, có nhiều series, horizon theo thời gian thực hoặc nhãn được tạo theo cửa sổ chồng lấn, nên purge theo timestamp của target thay vì chỉ dựa vào số hàng.

### 9.4. Split theo thời gian

Một cách đơn giản:

- Train: giai đoạn đầu.
- Validation: giai đoạn kế tiếp.
- Test: giai đoạn cuối cùng.

Không xáo trộn ngẫu nhiên như bài toán IID thông thường. Mục tiêu là mô phỏng việc học từ quá khứ rồi dự báo tương lai.

Với dữ liệu nhiều series, có thể cần giữ tất cả series trong cùng mốc thời gian để đánh giá dự báo tương lai, hoặc chia theo series nếu muốn đánh giá khả năng áp dụng cho đối tượng mới.

## 10. Huấn luyện mô hình hồi quy

### 10.1. Baseline trước mô hình phức tạp

Trước khi dùng mô hình học máy, nên có baseline:

**Naive forecast:**

\[
\hat y_{t+h}=y_t.
\]

Dùng giá trị hiện tại làm dự báo cho tương lai.

**Seasonal naive:**

\[
\hat y_{t+h}=y_{t+h-s}
\]

nếu giá trị tại cùng vị trí chu kỳ trước đã có tại forecast origin. Ví dụ, dự báo cùng thứ tuần sau bằng giá trị cùng thứ tuần này.

**Moving average baseline:**

Dùng trung bình một cửa sổ gần nhất để dự báo.

Mô hình phức tạp chỉ đáng giữ nếu cải thiện baseline trên dữ liệu validation/test và có chi phí triển khai chấp nhận được.

### 10.2. Mô hình tuyến tính

Linear Regression học:

\[
\hat y_{t+h}=\beta_0+\sum_{j=1}^{p}\beta_jx_{t,j}.
\]

Ưu điểm:

- Dễ diễn giải.
- Huấn luyện nhanh.
- Là baseline tốt để hiểu quan hệ tuyến tính.
- Có thể dùng Ridge hoặc Lasso để regularization/chọn đặc trưng.

Nhược điểm:

- Không tự mô hình hóa quan hệ phi tuyến phức tạp.
- Các lag thường tương quan mạnh, có thể làm hệ số bất ổn nếu không regularize.
- Cần thiết kế feature phù hợp.

### 10.3. Tree-based regression

Random Forest và Gradient Boosting có thể học tương tác phi tuyến giữa lag, rolling và calendar features.

Ưu điểm:

- Không yêu cầu chuẩn hóa thang đo như nhiều mô hình tuyến tính dựa trên khoảng cách.
- Có thể học ngưỡng và tương tác.
- Phù hợp với bảng đặc trưng có nhiều kiểu dữ liệu số.

Hạn chế:

- Không tự hiểu thứ tự thời gian nếu ta không đưa thông tin thời gian vào feature.
- Không tự ngoại suy xu hướng xa ngoài miền train tốt như một số mô hình có cấu trúc xu hướng.
- Có thể overfit nếu feature quá nhiều hoặc validation sai.

### 10.4. Một mô hình cho nhiều horizon hay một mô hình mỗi horizon?

Có ba cách phổ biến:

- **Direct:** huấn luyện một mô hình riêng cho từng horizon \(h\).
- **Recursive:** dự báo bước 1, dùng dự báo đó làm đầu vào để dự báo bước 2, tiếp tục đến horizon cần thiết.
- **Multi-output:** một mô hình dự báo nhiều horizon cùng lúc nếu estimator hỗ trợ.

Direct tránh tích lũy sai số do dùng dự báo trước làm đầu vào nhưng cần nhiều mô hình. Recursive dùng một mô hình nhưng sai số có thể lan truyền. Multi-output chia sẻ thông tin giữa các horizon nhưng cần thiết kế target và estimator phù hợp.

## 11. Đánh giá mô hình dự báo

### 11.1. MAE

\[
MAE=\frac{1}{n}\sum_{i=1}^{n}|y_i-\hat y_i|.
\]

MAE biểu diễn sai số tuyệt đối trung bình theo đơn vị của target. Nó dễ diễn giải và ít nhạy với lỗi rất lớn hơn RMSE.

### 11.2. RMSE

\[
RMSE=
\sqrt{
\frac{1}{n}\sum_{i=1}^{n}(y_i-\hat y_i)^2
}.
\]

RMSE phạt mạnh các sai số lớn. Nếu các lỗi đột biến gây chi phí cao, RMSE có thể phản ánh mục tiêu tốt hơn MAE.

### 11.3. MAPE và sMAPE

MAPE:

\[
MAPE=\frac{100}{n}
\sum_i\left|\frac{y_i-\hat y_i}{y_i}\right|.
\]

MAPE không ổn định khi \(y_i=0\) hoặc gần 0. Không nên dùng nó một cách máy móc cho dữ liệu có giá trị bằng 0 hoặc rất nhỏ.

sMAPE có nhiều biến thể định nghĩa; cần ghi rõ công thức dùng. Nó không giải quyết mọi vấn đề của MAPE và vẫn có thể khó diễn giải khi cả actual và prediction gần 0.

### 11.4. MASE

Mean Absolute Scaled Error so sánh MAE của mô hình với sai số của một baseline naive hoặc seasonal naive trên tập train:

\[
MASE=
\frac{
\operatorname{mean}(|y_t-\hat y_t|)
}{
\operatorname{mean}(|y_t-y_{t-s}|)
}
\]

với \(s=1\) cho naive hoặc \(s\) là chu kỳ mùa vụ tùy baseline.

MASE nhỏ hơn 1 cho biết sai số trung bình nhỏ hơn baseline được dùng để scale. Cần xác định đúng mẫu số trên training data và xử lý trường hợp mẫu số bằng 0.

### 11.5. Đánh giá theo horizon và nhóm

Một mô hình có thể tốt ở horizon ngắn nhưng kém ở horizon dài. Nên báo cáo riêng:

- MAE/RMSE theo từng horizon.
- Sai số theo mùa hoặc ngày trong tuần.
- Sai số theo series, cửa hàng hoặc nhóm sản phẩm.
- Sai số trong giai đoạn đột biến.
- Tỷ lệ dự báo vượt ngưỡng sai số nghiệp vụ.

Không chỉ báo cáo một metric trung bình nếu nó che giấu nhóm có sai số nghiêm trọng.

## 12. Ví dụ Python: tạo lag, rolling và huấn luyện hồi quy

Ví dụ dưới đây giả định dữ liệu một chuỗi có tần suất ngày đều, gồm hai cột date và y. Mỗi hàng là forecast origin \(t\), target là \(y_{t+h}\), và lag_0/rolling window chỉ dùng đến \(y_t\).

Ví dụ dùng horizon một ngày. Khi thay đổi horizon, cần giữ nguyên nguyên tắc căn chỉnh và purge tương ứng.

~~~python
import numpy as np
import pandas as pd

from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error

# df có hai cột: date, y.
df = df.sort_values("date").copy()
df["date"] = pd.to_datetime(df["date"])

horizon = 1

# Mỗi hàng là forecast origin t; target nằm ở t + horizon.
df["target"] = df["y"].shift(-horizon)
df["target_time"] = df["date"].shift(-horizon)

# Lag tại forecast origin.
for lag in [0, 1, 2, 7, 14]:
    df[f"lag_{lag}"] = df["y"].shift(lag)

# Rolling kết thúc tại forecast origin, bao gồm y_t.
for window in [7, 14, 28]:
    history = df["y"].rolling(
        window=window,
        min_periods=window,
    )
    df[f"rolling_mean_{window}"] = history.mean()
    df[f"rolling_std_{window}"] = history.std()

# Calendar features của thời điểm target đã biết trước.
df["target_day_of_week"] = df["target_time"].dt.dayofweek
df["target_month"] = df["target_time"].dt.month

feature_cols = [
    "lag_0",
    "lag_1",
    "lag_2",
    "lag_7",
    "lag_14",
    "rolling_mean_7",
    "rolling_std_7",
    "rolling_mean_14",
    "rolling_std_14",
    "rolling_mean_28",
    "rolling_std_28",
    "target_day_of_week",
    "target_month",
]

data = df.dropna(
    subset=feature_cols + ["target", "target_time"]
).copy()

# Chia theo thời gian. Purge h origin trước ranh giới để mọi
# nhãn train đều đã có trước forecast origin đầu tiên của test.
split_at = int(len(data) * 0.8)
train_end = split_at - horizon

if train_end <= 0 or split_at >= len(data):
    raise ValueError("Not enough rows for the selected horizon and split.")

train = data.iloc[:train_end].copy()
test = data.iloc[split_at:].copy()

X_train = train[feature_cols]
y_train = train["target"]

X_test = test[feature_cols]
y_test = test["target"]

model = HistGradientBoostingRegressor(
    max_iter=200,
    learning_rate=0.05,
    max_leaf_nodes=15,
    random_state=42,
)

model.fit(X_train, y_train)
prediction = model.predict(X_test)

# Baseline naive: dùng giá trị tại forecast origin y_t.
naive_prediction = test["lag_0"].to_numpy()

mae_model = mean_absolute_error(y_test, prediction)
rmse_model = np.sqrt(mean_squared_error(y_test, prediction))

mae_naive = mean_absolute_error(y_test, naive_prediction)
rmse_naive = np.sqrt(
    mean_squared_error(y_test, naive_prediction)
)

print("Model MAE:", mae_model)
print("Model RMSE:", rmse_model)
print("Naive MAE:", mae_naive)
print("Naive RMSE:", rmse_naive)
~~~

### 12.1. Diễn giải ví dụ

- target là giá trị tương lai \(y_{t+h}\).
- lag_0 là giá trị hiện tại \(y_t\), chỉ hợp lệ khi đã có tại forecast origin.
- lag_7 là giá trị 7 bước trước forecast origin.
- Rolling window kết thúc tại \(t\), không chứa target \(y_{t+h}\).
- Calendar features được tạo từ target_time, là thời điểm tương lai đã biết theo lịch.
- Các hàng đầu thiếu lịch sử cho rolling window bị loại.
- Các hàng cuối không có target tương lai bị loại.
- Train được purge horizon hàng trước test để nhãn train không vượt qua mốc dự báo đầu tiên trong test.
- Baseline naive dùng lag_0, phù hợp với cách định nghĩa forecast origin trong ví dụ.

### 12.2. Giới hạn của ví dụ

- Ví dụ giả định chuỗi ngày đều và không có khoảng trống thời gian.
- Horizon được tính theo số hàng, không phải thời lượng lịch tùy ý.
- Ví dụ chỉ minh họa một chuỗi; dữ liệu nhiều series phải group lag/rolling.
- Các tham số mô hình chưa được tuning bằng validation.
- Không có biến ngoại sinh; nếu thêm, cần bảo đảm giá trị đó được biết tại forecast origin.
- Chưa có prediction interval; mô hình chỉ trả về dự báo điểm.

## 13. Mở rộng cho nhiều horizon và backtesting

### 13.1. Direct forecasting

Với nhiều horizon, có thể tạo một target riêng cho từng \(h\):

~~~python
for horizon in [1, 7, 14]:
    df[f"target_h{horizon}"] = df["y"].shift(-horizon)
~~~

Sau đó huấn luyện một estimator cho mỗi target. Cần tạo split và purge tương ứng với từng horizon.

### 13.2. Rolling-origin evaluation

Một lần chia train/test có thể không đại diện cho mọi giai đoạn. Rolling-origin evaluation tạo nhiều lần đánh giá:

1. Fit trên một khoảng lịch sử.
2. Dự báo giai đoạn tiếp theo.
3. Mở rộng hoặc trượt cửa sổ train.
4. Lặp lại ở nhiều mốc thời gian.
5. Tổng hợp metric qua các fold.

Với horizon \(h\), mỗi fold phải bảo đảm nhãn train đã được quan sát trước forecast origin của validation. Dùng TimeSeriesSplit có gap phù hợp có thể hỗ trợ, nhưng cần kiểm tra cách index và horizon thực tế.

### 13.3. Expanding window và sliding window

- **Expanding window:** mỗi lần đánh giá bổ sung dữ liệu mới vào train, giữ toàn bộ lịch sử trước đó.
- **Sliding window:** chỉ dùng một khoảng lịch sử gần nhất có độ dài cố định.

Expanding window phù hợp khi dữ liệu cũ vẫn có ích. Sliding window hữu ích khi hệ thống thay đổi chế độ và dữ liệu xa quá khứ có thể không còn đại diện.

Chọn cách nào cần dựa trên validation theo thời gian và bản chất drift của chuỗi.

## 14. Những lỗi thường gặp

| Sai lầm | Vì sao sai | Cách khắc phục |
| --- | --- | --- |
| Dùng target tương lai làm feature | Mô hình nhìn thấy điều chưa xảy ra | Chốt forecast origin và kiểm tra thời điểm sẵn có của từng cột |
| Rolling chứa target cần dự báo | Tạo leakage trực tiếp | Shift trước rolling nếu hàng đại diện target time; hoặc rolling kết thúc đúng forecast origin |
| Dùng lag_0 khi chưa quan sát \(y_t\) | Feature không sẵn có khi ra quyết định | Dịch lag và định nghĩa origin đúng thực tế |
| Dùng shift(-h) cho feature | Đưa dữ liệu tương lai vào hàng hiện tại | Chỉ dùng shift dương cho lag; shift âm cho target |
| Tính lag trên toàn bảng nhiều series | Tạo chuyển tiếp giữa hai đối tượng | Group theo series trước khi shift |
| Rolling qua ranh giới series | Cửa sổ chứa dữ liệu của đối tượng khác | Rolling trong từng group |
| Chia ngẫu nhiên train/test | Trộn tương lai vào quá khứ | Chia theo thời gian hoặc rolling-origin |
| Không purge theo horizon | Nhãn train có thể nằm sau mốc test | Gap/purge theo timestamp target |
| Dùng dữ liệu ngoại sinh thực tế tương lai | Backtest dùng thông tin không có tại forecast origin | Dùng dữ liệu vintage đã có lúc dự báo |
| Chỉ dùng mô hình phức tạp | Không biết mô hình có tốt hơn baseline hay không | So sánh naive và seasonal naive |
| Chỉ báo cáo một metric | Có thể che giấu lỗi lớn hoặc nhóm yếu | Báo cáo MAE, RMSE và metric theo horizon/series |
| Dùng MAPE khi target bằng 0 | Chia cho 0 hoặc tạo metric mất ổn định | Cân nhắc MAE, RMSE, MASE hoặc metric phù hợp |
| Tuning trên test | Làm test không còn độc lập | Dùng validation để chọn mô hình, giữ test cuối cùng |
| Không kiểm tra drift | Quan hệ quá khứ có thể thay đổi | Backtest nhiều giai đoạn và giám sát sau triển khai |

## 15. Quy trình thực hành đề xuất

1. **Định nghĩa target:** biến cần dự báo, đơn vị đo và tần suất.
2. **Định nghĩa forecast origin:** thời điểm hệ thống thực sự ra dự báo.
3. **Chọn horizon:** một bước, nhiều bước hoặc khoảng thời gian cụ thể.
4. **Chuẩn hóa chuỗi:** sắp xếp thời gian, xử lý duplicate, missing timestamp và tần suất.
5. **Tạo target tương lai:** dùng shift(-h) sau khi bảo đảm thứ tự thời gian.
6. **Tạo lag features:** chọn lag theo tần suất, chu kỳ và kiến thức miền.
7. **Tạo rolling/expanding features:** tính trên lịch sử có sẵn, ghi rõ cửa sổ có bao gồm origin hay không.
8. **Tạo feature bổ sung:** sai phân, calendar, trend và exogenous vintage.
9. **Tách theo series:** không để lag/rolling đi qua ranh giới đối tượng.
10. **Chia dữ liệu theo thời gian:** purge theo horizon và cửa sổ nhãn.
11. **Xây baseline:** naive, seasonal naive hoặc moving average.
12. **Huấn luyện hồi quy:** bắt đầu đơn giản rồi thử mô hình phi tuyến.
13. **Validation và tuning:** dùng rolling-origin hoặc TimeSeriesSplit có gap phù hợp.
14. **Đánh giá:** MAE, RMSE, MASE và sai số theo horizon/nhóm.
15. **Triển khai và giám sát:** lưu quy tắc tạo feature, kiểm tra feature availability và drift.

## 16. Bài tập tự luyện

### Bài 1 — Căn chỉnh target

Một chuỗi doanh thu ngày có các giá trị:

| Ngày | Doanh thu |
| --- | ---: |
| 1 | 100 |
| 2 | 120 |
| 3 | 90 |
| 4 | 150 |
| 5 | 130 |
| 6 | 160 |

Tại forecast origin ngày 3, cần dự báo doanh thu ngày 5.

1. Horizon \(h\) là bao nhiêu bước?
2. Target ở hàng ngày 3 là bao nhiêu?
3. lag_0 và lag_1 tại origin ngày 3 là bao nhiêu?

### Bài 2 — Nhận diện rolling leakage

Một nhóm tạo:

~~~python
df["target"] = df["y"]
df["rolling_mean_7"] = df["y"].rolling(7).mean()
~~~

1. Vì sao feature này có leakage nếu mục tiêu là dự báo \(y_t\) từ dữ liệu trước \(t\)?
2. Viết lại feature đúng.
3. Nếu hàng là forecast origin \(t\) và target là \(y_{t+1}\), rolling kết thúc tại \(t\) có hợp lệ không?

### Bài 3 — Chọn lag theo mùa vụ

Một cửa hàng có dữ liệu bán hàng theo giờ và chu kỳ tuần.

1. Những lag nào có thể thử cho ngày trước và tuần trước?
2. Vì sao cần kiểm tra dữ liệu có đủ đều theo giờ không?
3. Nêu một calendar feature có thể bổ sung.

### Bài 4 — Chia train/test theo horizon

Một bảng supervised có một hàng mỗi ngày, target là \(y_{t+7}\). Test bắt đầu tại forecast origin ngày T.

1. Vì sao không nên dùng hàng train có origin sát ngày T?
2. Với chuỗi đều, cần purge tối thiểu bao nhiêu origin cuối train theo quy ước hàng cách nhau một bước?
3. Nếu timestamp bị thiếu, nên purge theo số hàng hay timestamp target?

### Bài 5 — Đánh giá mô hình

Một mô hình Gradient Boosting có MAE thấp hơn naive baseline trên test, nhưng RMSE cao hơn.

1. Điều này gợi ý loại sai số nào?
2. Vì sao cần xem phân phối residual và các giai đoạn đột biến?
3. Nêu hai metric hoặc cách phân tích bổ sung.

### Đáp án tự đối chiếu

**Bài 1:** Từ ngày 3 đến ngày 5 là \(h=2\). Target tại hàng ngày 3 bằng 130. lag_0 bằng 90 và lag_1 bằng 120.

**Bài 2:** Rolling ở hàng \(t\) chứa chính \(y_t\), là target cần dự báo nên bị leakage. Có thể viết:

~~~python
df["rolling_mean_7"] = (
    df["y"].shift(1).rolling(7, min_periods=7).mean()
)
~~~

Nếu hàng là forecast origin \(t\), target \(y_{t+1}\), rolling kết thúc tại \(t\) chỉ dùng dữ liệu đã biết nên hợp lệ.

**Bài 3:** Có thể thử lag 1, 24, 48, 168 và các bội của 168 nếu dữ liệu hỗ trợ. Cần kiểm tra tần suất đều để shift 168 thực sự tương ứng một tuần trước. Calendar feature có thể là giờ trong ngày, thứ trong tuần hoặc cặp sin/cos của giờ.

**Bài 4:** Nhãn của origin gần ngày T có thể nằm sau thời điểm bắt đầu test, khiến train sử dụng thông tin tương lai. Với dữ liệu đều và horizon 7 bước, purge tối thiểu 7 origin cuối train theo cách đánh chỉ số đã nêu. Nếu timestamp không đều, purge theo timestamp của target để bảo đảm nhãn train đã quan sát trước forecast origin test.

**Bài 5:** MAE thấp hơn nhưng RMSE cao hơn có thể cho thấy phần lớn dự báo gần đúng nhưng vẫn có một số sai số rất lớn. Cần xem residual theo thời gian, nhóm và giai đoạn đột biến. Có thể bổ sung phân vị sai số, MASE, MAE/RMSE theo horizon hoặc phân tích các trường hợp lỗi lớn.

## 17. Bảng ghi nhớ

| Khái niệm | Ý chính |
| --- | --- |
| **Forecast origin** | Thời điểm ra dự báo; xác định thông tin nào đã sẵn có. |
| **Horizon** | Số bước hoặc khoảng thời gian từ origin đến target. |
| **Target** | Giá trị tương lai cần dự báo, thường là \(y_{t+h}\). |
| **Lag feature** | Giá trị quá khứ của chuỗi tại một độ trễ xác định. |
| **Rolling feature** | Thống kê trên cửa sổ lịch sử có độ dài cố định. |
| **Expanding feature** | Thống kê tích lũy từ đầu chuỗi đến origin. |
| **Difference** | Chênh lệch giữa các giá trị ở những thời điểm khác nhau. |
| **Seasonal lag** | Giá trị ở cùng vị trí của chu kỳ trước. |
| **Calendar feature** | Đặc trưng lịch như giờ, thứ, tháng hoặc ngày lễ đã biết. |
| **Exogenous feature** | Biến ngoài target; chỉ hợp lệ nếu có sẵn tại forecast origin. |
| **Target leakage** | Dùng thông tin target hoặc tương lai trong feature/training. |
| **Purging / gap** | Loại các origin gần ranh giới để nhãn train không vượt vào giai đoạn validation/test. |
| **Naive baseline** | Dự báo bằng giá trị hiện tại hoặc giá trị mùa vụ trước. |
| **Rolling-origin evaluation** | Đánh giá qua nhiều mốc dự báo theo thứ tự thời gian. |
| **MAE / RMSE** | Đo sai số tuyệt đối trung bình và phạt mạnh lỗi lớn tương ứng. |
| **MASE** | Sai số được scale theo baseline naive hoặc seasonal naive. |

**Kết luận:** Chuyển dự báo thành hồi quy là tạo một bảng supervised trong đó mỗi hàng đại diện cho forecast origin, các lag và rolling feature chỉ dùng thông tin có sẵn tại thời điểm đó, còn target là giá trị ở horizon tương lai. Chất lượng mô hình phụ thuộc mạnh vào cách căn chỉnh thời gian, cách tạo feature theo từng series, lựa chọn baseline và chia dữ liệu theo thời gian. Hãy kiểm tra leakage ở mọi cột, purge theo horizon, so sánh với naive/seasonal naive và đánh giá qua nhiều giai đoạn trước khi đưa mô hình vào vận hành.
