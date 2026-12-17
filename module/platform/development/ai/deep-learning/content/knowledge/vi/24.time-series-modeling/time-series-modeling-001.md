# Xác định tần suất, mùa vụ, xu hướng và cấu trúc phụ thuộc thời gian

Trong **AI_DEEP_LEARNING**, chúng ta thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu qua thực nghiệm. Với dữ liệu chuỗi thời gian, thứ tự quan sát và khoảng cách giữa các mốc thời gian đều mang ý nghĩa. Một chuỗi doanh thu theo ngày, cảm biến đo mỗi giây và tải điện theo giờ có cấu trúc thời gian khác nhau, dù tất cả đều có thể được biểu diễn thành một dãy số.

Trước khi chọn ARIMA, LSTM, TCN, Transformer hay một mô hình dự báo khác, cần hiểu dữ liệu được lấy mẫu theo nhịp nào, có xu hướng dài hạn hay không, có mẫu lặp theo mùa vụ nào, và các quan sát phụ thuộc vào quá khứ ra sao. Những đặc điểm này quyết định cách trực quan hóa, chia tập, tạo đặc trưng, chọn baseline và diễn giải sai số.

Trong bài này, **tần suất dữ liệu** (*sampling frequency*) là nhịp lấy mẫu, chẳng hạn mỗi 15 phút hoặc mỗi ngày. **Chu kỳ mùa vụ** (*seasonal period*) là số bước hoặc khoảng thời gian sau đó một mẫu lặp lại, chẳng hạn dữ liệu theo giờ có chu kỳ ngày 24 bước và chu kỳ tuần 168 bước. Hai khái niệm liên quan nhưng không đồng nghĩa.

**Nguyên tắc:** Hãy xác định time index và sampling cadence trước; sau đó mới tìm trend, seasonal periods và temporal dependencies. Không suy ra mùa vụ chỉ từ một vài đỉnh trên biểu đồ, và không chia train/test ngẫu nhiên như dữ liệu độc lập.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt dữ liệu chuỗi thời gian đều và không đều, sampling frequency và seasonal period.
2. Xác định timestamp lỗi, quan sát trùng, khoảng trống và thay đổi nhịp lấy mẫu.
3. Phân biệt level, trend, seasonality, cycle và irregular component.
4. Nhận biết cấu trúc additive và multiplicative, chọn phép biến đổi phù hợp.
5. Dùng đồ thị, rolling statistics, ACF/PACF và phổ tần để tìm cấu trúc lặp.
6. Giải thích stationarity, autocorrelation và seasonal dependence.
7. Dùng decomposition để tách trend, seasonal và residual components.
8. Xử lý missing values, outliers, scaling và calendar features mà không rò rỉ tương lai.
9. Thiết kế validation theo thời gian phù hợp với forecasting horizon.
10. Xây dựng quy trình chẩn đoán có thể tái lập trước khi huấn luyện mô hình.

## 1. Chuỗi thời gian và trục thời gian

Một chuỗi thời gian đơn biến có thể viết:

\[
\{y_t\}_{t=1}^{T}
=y_1,y_2,\ldots,y_T,
\]

trong đó \(y_t\) là giá trị quan sát tại thời điểm \(t\). Nếu có nhiều biến, ta có vector:

\[
\mathbf{x}_t=[x_{t,1},x_{t,2},\ldots,x_{t,F}],
\]

với \(F\) feature tại mỗi mốc thời gian.

Khác với dữ liệu tabular thông thường, thứ tự và khoảng cách thời gian là một phần của dữ liệu. Hai quan sát liền nhau trong bảng chưa chắc cách nhau một đơn vị thời gian nếu có ngày nghỉ, mất tín hiệu hoặc bản ghi bị thiếu.

### 1.1. Timestamp và time index

Một time index đáng tin cậy cần:

- Có kiểu dữ liệu ngày giờ rõ ràng, không chỉ là chuỗi ký tự.
- Sắp xếp theo thời gian tăng dần.
- Xác định timezone khi nguồn dữ liệu có múi giờ.
- Xử lý daylight saving time nếu hệ thống nguồn có thay đổi giờ mùa hè.
- Xác định quy tắc cho timestamp trùng nhau.
- Ghi rõ thời điểm đại diện cho quan sát: đầu khoảng, cuối khoảng hay thời điểm đo.

Ví dụ, doanh thu ghi lúc 10:00 có thể là tổng từ 09:00 đến 10:00, còn cảm biến ghi lúc 10:00 có thể là phép đo tức thời. Hai ý nghĩa này ảnh hưởng cách căn chỉnh với biến ngoại sinh và target.

### 1.2. Chuỗi đều và chuỗi không đều

**Chuỗi đều** (*regular time series*) có khoảng cách giữa các timestamp liên tiếp gần như cố định theo quy ước lấy mẫu. Ví dụ: mỗi 5 phút, mỗi giờ, mỗi ngày.

**Chuỗi không đều** (*irregular time series*) có khoảng cách thời gian thay đổi. Ví dụ: thời điểm bệnh nhân đến khám, giao dịch phát sinh theo sự kiện, log hệ thống hoặc phép đo cảm biến bị gián đoạn.

Chuỗi không đều không nên bị xem là đều chỉ vì dữ liệu được lưu thành các hàng liên tiếp. Nếu khoảng cách thời gian mang thông tin, cần giữ delta-time hoặc đưa dữ liệu về lưới thời gian có quy tắc tổng hợp phù hợp.

### 1.3. Sampling frequency và seasonal period

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Sampling frequency | Nhịp lấy mẫu | Một điểm mỗi giờ |
| Sampling interval | Khoảng cách giữa hai lần lấy mẫu | 1 giờ |
| Seasonal period | Khoảng cách lặp của một pattern | 24 bước với dữ liệu theo giờ |
| Seasonal frequency | Số lần lặp trong một đơn vị lịch | Một chu kỳ mỗi ngày |
| Forecast horizon | Số bước hoặc thời gian cần dự báo | 24 giờ tiếp theo |

Với dữ liệu theo giờ, có thể có chu kỳ ngày 24 bước, chu kỳ tuần 168 bước và chu kỳ năm xấp xỉ 8.760 bước nếu dùng lịch 365 ngày. Nếu dữ liệu theo ngày, chu kỳ tuần thường là 7 bước; chu kỳ năm không luôn bằng 365 vì có năm nhuận và lịch có thể có hiệu ứng ngày làm việc/ngày lễ.

Không dùng một con số seasonal period cố định cho mọi dataset chỉ vì nhãn dữ liệu giống nhau. Hãy dựa trên timestamp, lịch hoạt động và mục tiêu dự báo.

## 2. Kiểm tra chất lượng time index và sampling cadence

Trước khi phân tích trend hoặc seasonality, hãy kiểm tra:

1. Timestamp có parse được không?
2. Có bản ghi ngoài thứ tự không?
3. Có timestamp trùng không?
4. Delta giữa các timestamp có ổn định không?
5. Có khoảng trống bất thường hoặc đổi sampling cadence không?
6. Có ngày nghỉ, cuối tuần hoặc lịch đóng cửa không?

### 2.1. Đếm timestamp trùng

Nếu nhiều bản ghi có cùng timestamp, phải xác định ý nghĩa:

- Các phép đo lặp trong cùng thời điểm: có thể lấy mean/median hoặc giữ các replicate nếu chúng mang ý nghĩa.
- Nhiều giao dịch trong cùng phút: có thể aggregate thành count, sum hoặc statistic theo nghiệp vụ.
- Bản ghi trùng do lỗi pipeline: cần deduplicate theo event ID hoặc quy tắc nguồn.

Không xóa trùng một cách máy móc; aggregation sai có thể làm mất tín hiệu.

### 2.2. Tìm khoảng trống và thay đổi nhịp lấy mẫu

Với chuỗi được kỳ vọng lấy mẫu mỗi 15 phút, một delta 30 phút có thể là một điểm bị thiếu; một delta 3 giờ có thể là gián đoạn thiết bị hoặc thay đổi chế độ thu thập. Cần phân biệt missing observation với khoảng thời gian hệ thống không hoạt động theo lịch.

### 2.3. Ví dụ kiểm tra bằng pandas

```python
import pandas as pd

df = pd.read_csv("sensor_readings.csv")
df["timestamp"] = pd.to_datetime(
    df["timestamp"],
    utc=True,
    errors="coerce",
)

# Loại timestamp không parse được và sắp xếp thời gian.
df = df.dropna(subset=["timestamp"])
df = df.sort_values("timestamp")

# Kiểm tra timestamp trùng.
duplicate_count = df["timestamp"].duplicated().sum()

# Xem phân phối khoảng cách giữa các lần đo.
deltas = df["timestamp"].diff().dropna()
delta_counts = deltas.value_counts().head(10)

print("Duplicate timestamps:", duplicate_count)
print(delta_counts)
```

Đặt `utc=True` chỉ phù hợp nếu timestamp nguồn có thể được diễn giải đúng theo UTC hoặc đã có offset. Nếu chuỗi thời gian không có timezone nhưng mang giờ địa phương, cần localization theo timezone nguồn trước khi convert sang UTC. Không gán UTC tùy tiện cho timestamp local.

### 2.4. Đưa chuỗi về lưới đều

Với dữ liệu không đều, có thể resample sang tần suất mục tiêu:

```python
hourly = (
    df.set_index("timestamp")["value"]
      .resample("1h")
      .mean()
)

missing_hours = hourly.isna()
```

`mean()` chỉ là ví dụ. Với dòng điện hoặc nhiệt độ tức thời, mean theo giờ có thể hợp lý; với lượng mưa, giao dịch hoặc số lỗi, sum/count có thể phù hợp hơn. Với giá trị tồn kho cuối kỳ, có thể cần last observation. Hãy chọn aggregation theo ý nghĩa đo lường.

Resampling tạo lưới đều nhưng không tự khôi phục thông tin bị thiếu. Những ô NaN vẫn cần được phân tích và xử lý riêng.

## 3. Các thành phần chính của chuỗi thời gian

Một cách phân rã additive thường dùng là:

\[
y_t=T_t+S_t+R_t,
\]

Trong đó \(T_t\) biểu diễn thành phần trend-cycle (bao gồm mức nền và chuyển động dài hạn), \(S_t\) là seasonality và \(R_t\) là phần còn lại. Đây là khung khái niệm; trong thực tế các thành phần có thể tương tác và không nhất thiết cộng tuyến tính.

### 3.1. Level — mức nền

Level là mức điển hình quanh đó chuỗi dao động tại một giai đoạn. Level có thể thay đổi đột ngột khi xảy ra sự kiện, thay đổi chính sách, lỗi đo hoặc dịch chuyển chế độ vận hành.

Ví dụ: lưu lượng truy cập trung bình của một website tăng sau khi sản phẩm ra mắt. Đây có thể là một thay đổi level, không phải mùa vụ.

### 3.2. Trend — xu hướng

Trend là chuyển động dài hạn của chuỗi, chẳng hạn tăng, giảm hoặc thay đổi tốc độ tăng theo thời gian.

Ví dụ:

- Số người dùng hoạt động tăng dần qua nhiều quý.
- Năng suất thiết bị giảm do hao mòn.
- Nhu cầu điện tăng theo quy mô đô thị.

Trend có thể tuyến tính, phi tuyến, phân đoạn hoặc thay đổi theo chế độ. Một đường thẳng fit qua toàn bộ chuỗi không nhất thiết mô tả tốt xu hướng nếu có điểm gãy.

### 3.3. Seasonality — mùa vụ

Seasonality là pattern lặp lại với chu kỳ tương đối ổn định và thường gắn với lịch hoặc cơ chế định kỳ.

Ví dụ:

- Lưu lượng web tăng vào giờ làm việc và giảm ban đêm.
- Bán lẻ tăng vào cuối tuần hoặc dịp lễ.
- Tiêu thụ điện có pattern theo ngày và theo mùa trong năm.
- Số cuộc gọi hỗ trợ tăng vào đầu tuần.

Seasonality có thể có nhiều chu kỳ đồng thời. Dữ liệu theo giờ có thể có chu kỳ trong ngày và trong tuần; dữ liệu theo ngày có thể có chu kỳ tuần và năm.

### 3.4. Cycle — chu kỳ kinh tế hoặc vận hành

Cycle là dao động kéo dài nhưng độ dài không nhất thiết cố định. Ví dụ chu kỳ kinh tế, chu kỳ tồn kho hoặc chu kỳ bảo trì. Khác với seasonality, cycle không nhất thiết lặp lại đúng sau một số bước cố định.

### 3.5. Irregular component — thành phần bất quy tắc

Irregular component gồm biến động ngẫu nhiên, nhiễu đo, sự kiện hiếm và những yếu tố chưa được mô hình hóa. Một outlier có thể do lỗi đo, nhưng cũng có thể là một sự kiện thực sự có ý nghĩa.

Không nên mặc định mọi spike đều là noise cần xóa. Cần kiểm tra log sự kiện, điều kiện vận hành và dữ liệu nguồn.

## 4. Additive và multiplicative seasonality

### 4.1. Additive decomposition

Mô hình additive:

\[
y_t=T_t+S_t+R_t,
\]

trong đó \(T_t\) là trend-cycle, \(S_t\) là seasonal component và \(R_t\) là remainder/residual.

Additive phù hợp khi biên độ mùa vụ gần như ổn định theo mức chuỗi. Ví dụ, lượng truy cập tăng thêm khoảng 1.000 lượt mỗi ngày cuối tuần dù mức nền tăng dần.

### 4.2. Multiplicative decomposition

Mô hình multiplicative:

\[
y_t=T_t\times S_t\times R_t.
\]

Multiplicative phù hợp khi biên độ mùa vụ tăng theo mức chuỗi. Ví dụ, doanh thu cuối tuần cao hơn ngày thường khoảng 20%; khi quy mô doanh thu tăng, chênh lệch tuyệt đối cũng tăng.

### 4.3. Log transform

Nếu \(y_t>0\), lấy log có thể chuyển cấu trúc multiplicative thành gần additive:

\[
\log y_t = \log T_t+\log S_t+\log R_t.
\]

Log cũng giúp giảm độ lệch phải và ổn định phương sai khi biến động tăng theo mức. Không áp dụng log trực tiếp cho giá trị bằng 0 hoặc âm; có thể cần biến đổi khác, nhưng phải giải thích cách diễn giải và xử lý giá trị biên.

### 4.4. Chọn dạng phân rã

| Quan sát | Mô hình gợi ý | Kiểm tra thêm |
|---|---|---|
| Seasonal amplitude gần cố định | Additive | So biên độ theo từng năm/tháng |
| Seasonal amplitude tăng theo level | Multiplicative hoặc log-additive | Plot theo level, residual variance |
| Nhiều giá trị 0/âm | Additive hoặc biến đổi phù hợp | Không dùng log trực tiếp |
| Mùa vụ thay đổi theo thời gian | STL/MSTL hoặc model seasonal động | Kiểm tra stability qua các giai đoạn |

## 5. Trực quan hóa để nhận diện cấu trúc

Một biểu đồ chuỗi theo thời gian là bước đầu tiên, nhưng cần nhiều góc nhìn:

1. **Time plot:** giá trị theo timestamp để xem trend, break và outlier.
2. **Rolling mean/standard deviation:** xem level và biến động thay đổi theo thời gian.
3. **Seasonal plot:** chồng các ngày/tuần/tháng tương ứng để xem pattern lặp.
4. **Seasonal subseries plot:** so sánh từng vị trí trong chu kỳ.
5. **Lag plot:** vẽ \(y_t\) theo \(y_{t-k}\) để xem phụ thuộc ở lag \(k\).
6. **ACF/PACF:** xem tương quan ở nhiều độ trễ.
7. **Periodogram:** xem năng lượng theo tần số để gợi ý chu kỳ.

### 5.1. Time plot và rolling statistics

Rolling mean:

\[
\bar y_t^{(w)}
=\frac{1}{w}\sum_{j=0}^{w-1}y_{t-j}.
\]

Rolling standard deviation đo mức biến động trong cửa sổ gần nhất. Cửa sổ \(w\) nên phù hợp sampling cadence và mục tiêu quan sát; cửa sổ quá ngắn nhiễu, quá dài làm mờ thay đổi nhanh.

Rolling statistics là công cụ khám phá, không phải decomposition chính xác. Ở đầu chuỗi, cửa sổ chưa đủ điểm nên có thể sinh NaN.

### 5.2. Seasonal plot

Với dữ liệu theo giờ, có thể nhóm theo giờ trong ngày và so nhiều ngày. Với dữ liệu theo ngày, có thể nhóm theo thứ trong tuần. Với dữ liệu theo tháng, có thể so tháng 1 đến tháng 12 qua nhiều năm.

Nếu pattern thay đổi rõ theo năm, mùa vụ có thể không ổn định hoặc có tương tác với trend. Khi đó, một seasonal template cố định có thể không đủ.

### 5.3. Ví dụ trực quan hóa

```python
import matplotlib.pyplot as plt

series = (
    df.set_index("timestamp")["value"]
      .sort_index()
)

fig, ax = plt.subplots(figsize=(12, 4))
ax.plot(series.index, series.values, linewidth=0.8)
ax.set_title("Observed time series")
ax.set_xlabel("Time")
ax.set_ylabel("Value")
fig.tight_layout()
plt.show()

rolling_mean = series.rolling("7D").mean()
rolling_std = series.rolling("7D").std()

fig, axes = plt.subplots(2, 1, figsize=(12, 7), sharex=True)
axes[0].plot(rolling_mean.index, rolling_mean)
axes[0].set_title("7-day rolling mean")
axes[1].plot(rolling_std.index, rolling_std)
axes[1].set_title("7-day rolling standard deviation")
fig.tight_layout()
plt.show()
```

Ví dụ dùng time-based window `7D`; với index không đều, cửa sổ sẽ chứa mọi quan sát trong bảy ngày gần nhất, không nhất thiết là đúng 7 hàng. Nếu cần rolling theo số quan sát, dùng integer window và ghi rõ ý nghĩa.

## 6. Nhận diện mùa vụ và chu kỳ lặp

Không có một phương pháp duy nhất luôn xác định đúng seasonal period. Nên kết hợp kiến thức domain, lịch hoạt động, đồ thị, ACF và phân tích phổ.

### 6.1. Bắt đầu từ cơ chế tạo dữ liệu

Hãy hỏi:

- Hệ thống vận hành 24/7 hay chỉ trong giờ làm việc?
- Có lịch theo ngày trong tuần, cuối tuần, ngày lễ hoặc kỳ thanh toán không?
- Chu kỳ vật lý nào có thể tác động đến tín hiệu: ngày/đêm, thủy triều, nhiệt độ, vòng quay máy?
- Có thay đổi lịch hoặc chính sách trong giai đoạn quan sát không?

Kiến thức domain giúp hình thành giả thuyết, nhưng cần kiểm tra trên dữ liệu. Ví dụ, chu kỳ 7 ngày có thể rõ ở lượng truy cập web nhưng yếu ở một thiết bị chạy liên tục.

### 6.2. ACF và seasonal peaks

Autocorrelation function (ACF) đo tương quan giữa chuỗi và phiên bản trễ của nó. Nếu pattern lặp lại sau \(s\) bước, ACF có thể xuất hiện đỉnh tại lag \(s,2s,3s,\ldots\).

Ví dụ:

- Dữ liệu theo giờ có pattern ngày: kiểm tra lag 24, 48, 72.
- Dữ liệu theo giờ có pattern tuần: kiểm tra lag 168 và bội số.
- Dữ liệu theo ngày có pattern tuần: kiểm tra lag 7, 14, 21.

Đỉnh ACF không tự chứng minh mùa vụ. Trend mạnh cũng có thể làm ACF cao ở nhiều lag; cần loại hoặc mô hình hóa trend trước khi kết luận.

### 6.3. Periodogram và Fourier transform

Phân tích phổ biểu diễn mức năng lượng của chuỗi theo tần số. Với dữ liệu lấy mẫu đều, nếu một thành phần lặp mỗi \(s\) bước, tần số tương ứng xấp xỉ:

\[
f=\frac{1}{s}
\quad\text{(cycles per sample)}.
\]

Ngược lại, chu kỳ:

\[
s=\frac{1}{f}.
\]

Nếu sampling interval là \(\Delta t\), tần số theo đơn vị thời gian là:

\[
f_{\text{time}}=\frac{1}{s\Delta t}.
\]

Periodogram giúp phát hiện thành phần tuần hoàn nhưng không nói rõ nguyên nhân. Trend, outlier, windowing và các chu kỳ gần nhau có thể làm phổ khó đọc.

### 6.4. Nyquist và aliasing

Với sampling frequency \(f_s\), tần số lớn nhất có thể phân biệt theo lý thuyết trong lấy mẫu đều là tần số Nyquist:

\[
f_N=\frac{f_s}{2}.
\]

Thành phần nhanh hơn giới hạn này có thể bị alias thành tần số thấp hơn và tạo cảm giác có chu kỳ khác. Nếu muốn phát hiện dao động nhanh, phải lấy mẫu đủ dày ngay từ đầu; không thể khôi phục thông tin đã mất bằng cách tăng tần suất resample sau này.

### 6.5. Chuỗi không đều

FFT/periodogram thông thường giả định sampling đều. Với timestamp không đều, không nên bỏ qua khoảng cách thời gian rồi chạy FFT trên thứ tự hàng. Có thể:

- Resample về lưới đều nếu quy tắc nội suy/aggregation có ý nghĩa.
- Dùng phương pháp phổ hỗ trợ sampling không đều, chẳng hạn Lomb–Scargle, khi giả định của phương pháp phù hợp.
- Giữ timestamp và dùng mô hình có delta-time/event-time.

### 6.6. Ví dụ ACF và periodogram

```python
import matplotlib.pyplot as plt
from statsmodels.graphics.tsaplots import plot_acf
from scipy.signal import periodogram, detrend

# Chỉ dùng chuỗi đã được đưa về lưới đều.
y = series.dropna().to_numpy()
if len(y) < 4:
    raise ValueError("Cần đủ quan sát để tính ACF và periodogram")

# Loại trend tuyến tính trước khi kiểm tra seasonal autocorrelation.
y_detrended = detrend(y)

fig, ax = plt.subplots(figsize=(10, 4))
acf_lags = min(200, len(y) // 2 - 1)
plot_acf(y_detrended, lags=acf_lags, ax=ax)
ax.set_title("Autocorrelation")
fig.tight_layout()
plt.show()

# Xem các peak phổ trên chuỗi đã detrend.
frequencies, power = periodogram(y_detrended, fs=1.0)

fig, ax = plt.subplots(figsize=(10, 4))
ax.plot(frequencies[1:], power[1:])
ax.set_xlabel("Frequency (cycles per sample)")
ax.set_ylabel("Power")
ax.set_title("Periodogram after linear detrending")
fig.tight_layout()
plt.show()
```

Trong ví dụ, `fs=1.0` nghĩa là một mẫu trên mỗi đơn vị sample index. Nếu muốn biểu diễn cycles per hour hoặc cycles per day, cần dùng sampling frequency theo đơn vị thời gian thật. Detrend tuyến tính chỉ là một lựa chọn; nếu trend phi tuyến hoặc có điểm gãy, cần xử lý phù hợp và chỉ dùng dữ liệu train khi xây dựng pipeline dự báo.

## 7. Cấu trúc phụ thuộc theo thời gian: autocorrelation

Autocorrelation cho biết giá trị hiện tại có liên hệ tuyến tính với giá trị quá khứ ở độ trễ cụ thể hay không.

### 7.1. Autocovariance

Với chuỗi có trung bình \(\mu\), autocovariance ở lag \(k\) được định nghĩa:

\[
\gamma(k)=\operatorname{Cov}(y_t,y_{t-k}).
\]

Trong thực hành, ta ước lượng bằng trung bình tích các độ lệch so với mean. Với chuỗi không stationary, giá trị này có thể phụ thuộc cả vị trí \(t\), không chỉ lag.

### 7.2. Autocorrelation function (ACF)

ACF chuẩn hóa autocovariance:

\[
\rho(k)=\frac{\gamma(k)}{\gamma(0)},
\]

trong đó \(\gamma(0)\) là variance. ACF nằm trong khoảng \([-1,1]\).

Diễn giải:

- ACF dương ở lag \(k\): giá trị cách \(k\) bước thường biến động cùng chiều.
- ACF âm: chúng có xu hướng biến động ngược chiều.
- ACF gần 0: ít bằng chứng về tương quan tuyến tính ở lag đó; vẫn có thể tồn tại phụ thuộc phi tuyến.

### 7.3. Partial autocorrelation (PACF)

PACF tại lag \(k\) đo liên hệ giữa \(y_t\) và \(y_{t-k}\) sau khi kiểm soát các lag trung gian 1 đến \(k-1\). PACF hữu ích để xem một lag có đóng góp trực tiếp thêm sau khi xét các lag gần hơn hay không.

Trong nhận diện AR/MA cổ điển, ACF/PACF có một số pattern lý thuyết:

- AR(p): PACF thường cắt sau lag \(p\), ACF giảm dần.
- MA(q): ACF thường cắt sau lag \(q\), PACF giảm dần.
- ARMA: cả hai thường giảm dần.

Đây là hướng dẫn lý tưởng dưới các giả định nhất định, không phải quy tắc chắc chắn cho dữ liệu thực có trend, seasonality, outliers hoặc sample ngắn.

### 7.4. White noise

Một chuỗi white noise có mean không đổi (thường bằng 0), variance hữu hạn và autocorrelation bằng 0 ở mọi lag khác 0. White noise không có cấu trúc tuyến tính có thể khai thác bằng các lag quá khứ.

Nếu residual sau khi fit model vẫn có ACF đáng kể, có thể mô hình chưa nắm được temporal structure. Nếu residual gần white noise, đó là một tín hiệu tốt nhưng chưa đủ chứng minh mô hình dự báo tốt; vẫn cần đánh giá out-of-sample.

### 7.5. Giới hạn của confidence bands trên ACF

Một biểu đồ ACF thường hiển thị dải tham chiếu xấp xỉ \(\pm1.96/\sqrt{N}\) dưới giả định white noise và điều kiện lấy mẫu thích hợp. Đây chỉ là hướng dẫn gần đúng. Khi xem nhiều lag, một vài spike có thể vượt dải do ngẫu nhiên; autocorrelation giữa các lag và quá trình chọn lag sau khi nhìn biểu đồ cũng ảnh hưởng diễn giải.

## 8. Stationarity — tính dừng

Stationarity là tính chất quan trọng trong nhiều phương pháp thống kê chuỗi thời gian. Một chuỗi **strictly stationary** có phân phối chung bất biến khi dịch thời gian. Trong thực hành, thường xét **weak/covariance stationarity**:

1. Mean không đổi theo thời gian.
2. Variance hữu hạn và không đổi.
3. Covariance giữa hai thời điểm chỉ phụ thuộc vào khoảng cách lag, không phụ thuộc vị trí tuyệt đối.

Trend, seasonality hoặc variance thay đổi theo thời gian có thể khiến chuỗi không stationary.

### 8.1. Vì sao stationarity hữu ích?

Với chuỗi stationary, quan hệ thống kê theo lag có thể được xem là ổn định hơn qua thời gian. Điều này hỗ trợ mô hình ARMA/ARIMA và diễn giải ACF/PACF. Tuy nhiên, không phải mọi mô hình học sâu đều yêu cầu input phải stationary; nhiều mô hình có thể học trend/seasonality trực tiếp nếu dữ liệu và đánh giá đủ tốt.

### 8.2. Differencing

Sai phân bậc một:

\[
\Delta y_t=y_t-y_{t-1}.
\]

Sai phân mùa vụ với period \(s\):

\[
\Delta_s y_t=y_t-y_{t-s}.
\]

Nếu có trend và seasonality, có thể cần kết hợp hai phép sai phân, nhưng không nên sai phân nhiều hơn cần thiết. Over-differencing có thể làm tăng noise, tạo autocorrelation nhân tạo và làm mất thông tin level dài hạn.

### 8.3. Trend, seasonal difference và log

| Vấn đề quan sát | Biến đổi có thể thử | Kiểm tra sau biến đổi |
|---|---|---|
| Trend tuyến tính/stochastic | First difference | Mean/ACF có ổn định hơn không? |
| Pattern lặp theo period s | Seasonal difference | Seasonal ACF peaks có giảm không? |
| Variance tăng theo level | Log/Box-Cox khi hợp lệ | Biên độ residual có ổn định hơn không? |
| Trend và seasonal cùng tồn tại | Kết hợp biến đổi hoặc decomposition | Có giữ được cấu trúc có ý nghĩa không? |

### 8.4. ADF và KPSS

Augmented Dickey–Fuller (ADF) và KPSS là hai kiểm định thường dùng nhưng có giả thuyết gốc khác nhau:

- ADF: giả thuyết gốc thường là có unit root (không stationary theo dạng kiểm định).
- KPSS: giả thuyết gốc là stationary quanh level hoặc trend tùy cấu hình.

Đọc hai kiểm định cùng nhau có thể hữu ích, nhưng p-value không phải phán quyết tuyệt đối. Kết quả phụ thuộc lựa chọn intercept/trend, lag, sample size, structural breaks và dạng dữ liệu. Một chuỗi có điểm gãy có thể khiến kiểm định cổ điển gây hiểu nhầm.

### 8.5. Ví dụ kiểm tra ADF và KPSS

```python
from statsmodels.tsa.stattools import adfuller, kpss

y_train = series.dropna()

adf_result = adfuller(y_train, regression="c", autolag="AIC")
kpss_result = kpss(y_train, regression="c", nlags="auto")

print("ADF statistic, p-value:", adf_result[0], adf_result[1])
print("KPSS statistic, p-value:", kpss_result[0], kpss_result[1])
```

Ở đây dùng regression theo constant (level stationarity). Nếu có trend xác định, cần cân nhắc cấu hình trend phù hợp. Chỉ fit/ước lượng các biến đổi và kiểm định trên giai đoạn train khi mục tiêu là xây dựng pipeline forecasting.

## 9. Decomposition — phân rã chuỗi thời gian

Decomposition tách chuỗi quan sát thành những thành phần dễ kiểm tra hơn. Với additive decomposition:

\[
y_t=T_t+S_t+R_t,
\]

trong đó:

- \(T_t\): trend-cycle component.
- \(S_t\): seasonal component.
- \(R_t\): remainder/residual sau khi bỏ trend và seasonality.

Với multiplicative decomposition, các thành phần được nhân với nhau; thường có thể làm việc trên log scale khi dữ liệu dương.

### 9.1. Classical decomposition

Classical decomposition thường ước lượng trend bằng moving average, sau đó tính seasonal component theo vị trí trong chu kỳ và phần dư.

Ưu điểm:

- Dễ hiểu và giải thích.
- Hữu ích khi seasonal pattern ổn định.
- Cho phép nhìn riêng trend, seasonal và residual.

Hạn chế:

- Moving average có thể làm mất điểm ở biên chuỗi.
- Seasonal component thường bị giả định cố định qua các chu kỳ.
- Outlier có thể ảnh hưởng ước lượng.
- Không xử lý linh hoạt nhiều mùa vụ phức tạp.

### 9.2. STL decomposition

STL (*Seasonal and Trend decomposition using Loess*) dùng hồi quy cục bộ để ước lượng trend và seasonal component. Các tham số smoothing quyết định mức độ linh hoạt của hai thành phần.

STL có thể:

- Theo dõi seasonal pattern thay đổi chậm theo thời gian.
- Dùng robust fitting để giảm ảnh hưởng của outlier.
- Tách trend và seasonal một cách trực quan.

STL cơ bản xử lý một seasonal period trong một lần fit. Với nhiều mùa vụ, có thể dùng MSTL hoặc các phương pháp đa mùa vụ khác nếu thư viện và phiên bản hỗ trợ.

### 9.3. Ví dụ STL

```python
import matplotlib.pyplot as plt
from statsmodels.tsa.seasonal import STL

# Ví dụ: chuỗi theo giờ, giả thuyết mùa vụ ngày là 24 bước.
y_train = series.loc[:"2025-12-31"].dropna()

stl = STL(y_train, period=24, robust=True)
result = stl.fit()

fig = result.plot()
fig.set_size_inches(12, 8)
plt.tight_layout()
plt.show()
```

Tham số period bằng 24 chỉ phù hợp nếu dữ liệu thực sự có một quan sát mỗi giờ và giả thuyết seasonal period là một ngày. Với dữ liệu theo 30 phút, chu kỳ ngày là 48 bước. Chỉ dùng giai đoạn train trong ví dụ forecasting; không fit decomposition trên cả train và test rồi dùng trend/seasonal đã nhìn thấy tương lai để tạo đặc trưng cho train.

### 9.4. Multiple seasonality

Một chuỗi có thể chứa nhiều chu kỳ:

- Dữ liệu theo giờ: ngày (24), tuần (168), có thể thêm năm.
- Dữ liệu theo 15 phút: ngày (96), tuần (672).
- Dữ liệu theo ngày: tuần (7), năm theo lịch.

Một seasonal period duy nhất có thể không giải thích được tất cả. MSTL có thể phân rã nhiều seasonal components; Fourier features hoặc mô hình có nhiều seasonal terms cũng là lựa chọn.

Khi nhiều chu kỳ gần bội số nhau, cần kiểm tra khả năng một seasonal component đang hấp thụ pattern của component khác. Hãy dựa trên domain và validation thay vì tăng số chu kỳ chỉ để làm residual nhỏ hơn trên train.

### 9.5. Đánh giá residual sau decomposition

Sau khi phân rã, kiểm tra:

- Residual còn trend rõ không?
- ACF residual còn seasonal peaks không?
- Variance residual có thay đổi theo thời gian không?
- Outlier có tập trung ở sự kiện hoặc giai đoạn cụ thể không?
- Seasonal component có ổn định qua các fold thời gian không?

Residual không cần hoàn toàn bằng 0; mục tiêu là hiểu phần cấu trúc nào còn chưa được giải thích và tránh diễn giải decomposition như chân lý duy nhất.

## 10. Xử lý dữ liệu trước khi mô hình hóa

### 10.1. Missing observations

Trước khi impute, phân biệt:

- **Missing ngẫu nhiên:** lỗi truyền dữ liệu hoặc mất gói.
- **Missing có cấu trúc:** hệ thống đóng cửa, ngày nghỉ, thiết bị không hoạt động.
- **Missing do điều kiện đo:** cảm biến không đọc được khi vượt ngưỡng.
- **Không có sự kiện:** không có giao dịch hoặc cuộc gọi trong khoảng thời gian đó; giá trị có thể là 0 nếu định nghĩa biến là count.

Không phải mọi khoảng trống đều nên điền bằng 0. Zero có thể là giá trị thật, còn NaN biểu thị không biết.

### 10.2. Các cách xử lý missing

| Cách xử lý | Phù hợp khi | Rủi ro |
|---|---|---|
| Forward fill | Giá trị gần nhất còn có ý nghĩa trong thời gian ngắn | Mang giá trị cũ quá xa qua gap dài |
| Linear interpolation | Nội suy giữa hai quan sát hợp lý trong phân tích offline | Dùng điểm tương lai; không phù hợp pipeline online nếu chưa có điểm sau |
| Seasonal interpolation | Pattern mùa vụ ổn định và có đủ chu kỳ | Sai khi mùa vụ thay đổi |
| Model-based imputation | Quan hệ với biến khác hoặc lịch sử đủ mạnh | Có thể tạo bias; phải fit trong train |
| Giữ NaN + mask | Mô hình hỗ trợ missingness rõ ràng | Cần thiết kế mask và loss đúng |

Nếu đánh giá dự báo tại thời điểm \(t\), không được dùng quan sát ở \(t+1\) để nội suy giá trị bị thiếu tại \(t\). Với phân tích mô tả offline, interpolation hai phía có thể chấp nhận nếu ghi rõ mục tiêu và không dùng nó làm feature trong một bài toán dự báo causal.

### 10.3. Outliers và structural breaks

Outlier là điểm khác biệt mạnh so với vùng lân cận; structural break là thay đổi có hệ thống trong level, trend, variance hoặc quan hệ động lực.

Ví dụ:

- Một spike cảm biến do lỗi thiết bị có thể là measurement error.
- Spike do sự cố điện thực tế có thể là tín hiệu cần dự báo.
- Mức tiêu thụ đổi sau khi thay máy là structural break.
- Pattern đổi sau chính sách mới là regime change.

Trước khi winsorize hoặc xóa outlier, hãy xác minh với nguồn dữ liệu và log sự kiện. Có thể thêm event indicator, dùng robust loss hoặc đánh giá riêng giai đoạn trước/sau break.

### 10.4. Scaling và transformation

Nếu dùng StandardScaler:

\[
z_t=\frac{y_t-\mu_{\text{train}}}{\sigma_{\text{train}}}.
\]

Mean và standard deviation phải được ước lượng trên train rồi áp dụng cho validation/test. Nếu fit scaler trên toàn bộ chuỗi, thông tin phân phối tương lai đã rò rỉ vào train.

Với min-max scaling cũng vậy: min/max chỉ lấy từ train. Với forecasting, cần xác định cách xử lý giá trị tương lai vượt khỏi range train; không clip tùy tiện nếu điều đó làm mất spike có ý nghĩa.

### 10.5. Calendar features và cyclical encoding

Các biến lịch có thể mô tả mùa vụ: giờ trong ngày, thứ trong tuần, ngày trong tháng, tháng, ngày lễ, ngày làm việc. Một biến giờ dạng số nguyên có tính tuần hoàn: 23 giờ gần 0 giờ hơn 12 giờ.

Có thể mã hóa chu kỳ \(s\) bằng sin/cos:

\[
\operatorname{sin}_t=\sin\left(\frac{2\pi t}{s}\right),
\qquad
\operatorname{cos}_t=\cos\left(\frac{2\pi t}{s}\right).
\]

Ví dụ, giờ trong ngày dùng \(s=24\), thứ trong tuần dùng \(s=7\). Cặp sin/cos giúp mô hình nhận ra điểm đầu và cuối chu kỳ gần nhau.

Calendar features tương lai như thứ trong tuần hoặc ngày lễ đã biết trước có thể dùng khi dự báo. Feature tương lai chưa biết như nhiệt độ thực tế hoặc giá thị trường chỉ được dùng nếu có forecast/plan sẵn tại thời điểm dự báo; không dùng giá trị thực tế tương lai làm input.

## 11. Phụ thuộc thời gian và biến ngoại sinh

Một chuỗi có thể phụ thuộc vào:

- **Lags của chính nó:** \(y_{t-1},y_{t-2},\ldots\).
- **Seasonal lags:** \(y_{t-s},y_{t-2s},\ldots\).
- **Biến ngoại sinh:** thời tiết, giá, lịch khuyến mãi, số ca làm.
- **Event indicators:** ngày lễ, bảo trì, chiến dịch, thay đổi chính sách.
- **Delta-time:** khoảng cách kể từ sự kiện/quan sát trước đó trong dữ liệu không đều.

Biến ngoại sinh cần có sẵn hoặc có thể dự báo tại thời điểm tạo forecast. Nếu một biến được đo cùng lúc với target nhưng chỉ biết sau khi target xảy ra, đưa nó vào input sẽ tạo leakage.

### 11.1. Lag features

Với dự báo một bước:

\[
\hat y_{t+1}=f(y_t,y_{t-1},\ldots,x_t).
\]

Với dự báo nhiều bước, phải xác định cách tạo lags ở các horizon xa hơn. Recursive forecasting dùng dự báo trước đó để tạo lag tiếp theo; direct forecasting học riêng từng horizon hoặc output vector. Hai chiến lược có lỗi tích lũy và chi phí khác nhau.

### 11.2. Calendar feature không thay thế seasonal validation

Mã hóa giờ/thứ giúp mô hình nhận lịch nhưng không bảo đảm pattern thực sự ổn định. Cần kiểm tra hiệu ứng lịch qua nhiều tuần/tháng và qua các chế độ vận hành khác nhau. Một sự kiện đặc biệt chỉ xảy ra một lần không thể suy ra seasonal pattern lặp lại.

## 12. Phân tích trend, thay đổi level và điểm gãy

Trend không nhất thiết là một đường thẳng. Có thể có tăng trưởng gần tuyến tính, tăng trưởng theo cấp số nhân, xu hướng bão hòa, xu hướng phân đoạn hoặc nhiều chế độ vận hành.

### 12.1. Ước lượng trend bằng smoothing

Moving average hoặc LOESS/LOWESS có thể làm rõ chuyển động chậm bằng cách giảm biến động ngắn hạn. Tuy nhiên, smoothing có thể làm trễ điểm ngoặt và làm mất tín hiệu gần biên chuỗi.

Khi dùng smoothing trong pipeline forecasting, cần xem cách tính có dùng dữ liệu tương lai hay không. Moving average centered thường dùng cả điểm trước và sau quanh vị trí trung tâm; điều đó phù hợp để mô tả offline nhưng không phải feature causal tại thời điểm dự báo.

### 12.2. Trend tuyến tính

Một mô hình trend tuyến tính đơn giản:

\[
y_t=\beta_0+\beta_1 t+\varepsilon_t.
\]

\(\beta_1>0\) biểu thị xu hướng tăng trung bình theo đơn vị thời gian, \(\beta_1<0\) biểu thị xu hướng giảm. Hệ số này chỉ tóm tắt xu hướng tuyến tính trong khoảng fit; không khẳng định xu hướng sẽ tiếp tục vô hạn.

### 12.3. Structural breaks và regime changes

Một điểm gãy có thể xuất hiện khi:

- Quy trình vận hành hoặc thiết bị thay đổi.
- Chính sách giá hoặc chương trình khuyến mãi đổi.
- Dữ liệu nguồn chuyển hệ thống đo.
- Có cú sốc thị trường hoặc sự kiện lớn.

Nếu fit một trend duy nhất qua cả hai regime, mô hình có thể tạo dự báo sai cho cả hai giai đoạn. Hãy so sánh biểu đồ trước/sau sự kiện, kiểm tra metadata và đánh giá riêng các cửa sổ thời gian.

### 12.4. Trend không đồng nghĩa với mùa vụ

Một chuỗi tăng mạnh trong 12 tháng có thể có ACF cao ở nhiều lag dù không có chu kỳ 12 tháng. Một spike lặp trong vài năm cũng chưa đủ để khẳng định seasonality nếu pattern thay đổi mạnh. Cần tách trend trước khi đọc seasonal ACF hoặc periodogram.

## 13. Chia tập và đánh giá forecasting theo thời gian

Chuỗi thời gian có thứ tự thời gian và phụ thuộc giữa các quan sát. Chia ngẫu nhiên từng hàng thường làm train chứa thông tin tương lai so với test, khiến metric quá lạc quan.

### 13.1. Chronological split

Một cách đơn giản là chia theo thời gian:

- Train: giai đoạn sớm nhất.
- Validation: giai đoạn kế tiếp để chọn model/hyperparameters.
- Test: giai đoạn cuối, chỉ dùng sau khi đã khóa quy trình.

Ví dụ, dữ liệu từ 2020 đến 2024 có thể dùng 2020–2022 cho train, 2023 cho validation và 2024 cho test. Tỷ lệ và mốc chia phải dựa vào lượng dữ liệu, mùa vụ cần quan sát và mục tiêu triển khai.

### 13.2. Rolling-origin evaluation

Rolling-origin hoặc walk-forward validation đánh giá mô hình tại nhiều thời điểm dự báo:

1. Fit trên một cửa sổ lịch sử.
2. Dự báo horizon kế tiếp.
3. Dịch origin về phía trước.
4. Mở rộng hoặc trượt cửa sổ train theo protocol.
5. Tổng hợp metric qua các origin.

**Expanding window** giữ toàn bộ lịch sử đã có và tăng dần train set. **Rolling window** giữ độ dài train cố định và bỏ phần lịch sử quá xa. Chọn theo bối cảnh: nếu dữ liệu có drift, cửa sổ trượt có thể phản ánh chế độ gần đây; nếu lịch sử dài vẫn có giá trị, expanding window có thể phù hợp hơn.

### 13.3. Forecast horizon và gap

Phải xác định rõ dự báo:

- Một bước tiếp theo hay nhiều bước?
- 24 giờ tới, 7 ngày tới hay 12 tháng tới?
- Dự báo từng điểm hay cả vector horizon?
- Tại forecast origin, feature nào thực sự đã có?

Nếu nhãn/horizon chồng lấn hoặc feature được tạo từ cửa sổ nhìn sang validation/test, có thể cần gap hoặc purge giữa train và validation. Mục tiêu là đảm bảo thông tin dùng để fit đã tồn tại tại thời điểm dự báo mô phỏng.

### 13.4. Leakage trong feature engineering

Các lỗi thường gặp:

- Tính rolling mean centered có dùng giá trị tương lai.
- Fit scaler/imputer/decomposition trên toàn bộ chuỗi trước khi split.
- Dùng giá trị thời tiết thực tế tương lai thay cho forecast thời tiết sẵn có tại origin.
- Tạo lag sau khi shuffle dữ liệu.
- Dùng target của một horizon tương lai để tính feature ở origin.

Pipeline đúng cần split theo thời gian trước, fit mọi bước học tham số trên train, rồi transform validation/test bằng tham số đã fit. Feature phải được tái tạo theo đúng thông tin khả dụng tại từng forecast origin.

### 13.5. Baseline forecasting

Trước khi dùng mô hình phức tạp, hãy so với baseline:

- **Last value / naïve:** dự báo bước tới bằng giá trị gần nhất.
- **Seasonal naïve:** dự báo bằng giá trị ở cùng vị trí chu kỳ trước.
- **Historical mean/median:** dùng mức trung bình lịch sử trong những trường hợp phù hợp.
- **Drift:** ngoại suy thay đổi trung bình giữa đầu và cuối train.

Với mùa vụ period \(s\), seasonal naïve dự báo chu kỳ đầu tiên bằng cách lặp lại chu kỳ cuối đã quan sát:

\[
\hat y_{T+h\mid T}=y_{T+h-s},
\qquad 1\le h\le s.
\]

Với horizon dài hơn một chu kỳ, dùng dự báo đã tạo ở cùng vị trí chu kỳ:

\[
\hat y_{T+h\mid T}=\hat y_{T+h-s\mid T},
\qquad h>s.
\]

Baseline cho biết mô hình phức tạp có thực sự khai thác thêm cấu trúc hay không.

### 13.6. Metric dự báo

| Metric | Công thức/ý nghĩa | Khi dùng và giới hạn |
|---|---|---|
| MAE | Trung bình \(|y_t-\hat y_t|\) | Dễ diễn giải theo đơn vị gốc, ít nhạy outlier hơn RMSE |
| RMSE | Căn bậc hai của mean squared error | Phạt lỗi lớn mạnh hơn; nhạy outlier |
| MAPE | Mean absolute percentage error | Không ổn định khi actual bằng 0 hoặc gần 0 |
| sMAPE | Sai số phần trăm đối xứng theo định nghĩa được chọn | Có nhiều biến thể; cần ghi công thức |
| MASE | MAE chia cho MAE của baseline naïve trên train | Hữu ích so giữa chuỗi có scale khác nhau; phải ghi seasonal/nonseasonal scaling |

Với seasonal period \(s\), mẫu số seasonal MASE thường là:

\[
\frac{1}{T-s}\sum_{t=s+1}^{T}|y_t-y_{t-s}|.
\]

Với chuỗi không mùa vụ, dùng \(s=1\). Mẫu số được tính trên train; nếu mẫu số bằng 0, MASE không xác định và cần báo rõ cách xử lý.

Không có metric duy nhất phù hợp mọi mục tiêu. Với dự báo tồn kho, thiếu hàng có thể tốn kém hơn dư hàng; với tải điện, sai số cực đại có thể quan trọng hơn MAE trung bình. Nên báo metric tổng và phân tích theo horizon/nhóm.

### 13.7. Ví dụ chronological split và seasonal-naïve baseline

```python
import numpy as np

# series phải được sắp xếp theo thời gian, có cadence đều và không còn missing.
values = series
if values.isna().any():
    raise ValueError("Hãy xử lý missing values trước khi tạo seasonal-naive baseline")
if values.index.has_duplicates:
    raise ValueError("Cần xử lý timestamp trùng trước khi tạo baseline")
intervals = values.index.to_series().diff().dropna()
if len(intervals) and intervals.nunique() != 1:
    raise ValueError("Ví dụ này yêu cầu cadence cố định; hãy resample có quy tắc trước")
split_at = int(len(values) * 0.8)
train = values.iloc[:split_at]
test = values.iloc[split_at:]
if len(test) == 0:
    raise ValueError("Test split không có quan sát")

seasonal_period = 24  # ví dụ chuỗi theo giờ có mùa vụ ngày
horizon = len(test)

if len(train) < seasonal_period:
    raise ValueError("Train chưa đủ một chu kỳ seasonal baseline")

history = train.to_numpy()
forecast = np.empty(horizon, dtype=float)
for i in range(horizon):
    if i < seasonal_period:
        forecast[i] = history[-seasonal_period + i]
    else:
        forecast[i] = forecast[i - seasonal_period]

mae = np.mean(np.abs(test.to_numpy() - forecast))
rmse = np.sqrt(np.mean((test.to_numpy() - forecast) ** 2))
print("Seasonal-naive MAE:", mae)
print("Seasonal-naive RMSE:", rmse)
```

Ví dụ này giả định seasonal pattern lặp lại đúng theo số bước và test liên tục sau train. Với dữ liệu có nhiều chu kỳ, ngày lễ hoặc thiếu timestamp, cần baseline theo lịch và xử lý index tương ứng thay vì chỉ lặp một vector cố định.

## 14. Quy trình chẩn đoán một chuỗi thời gian

Một quy trình thực tế có thể triển khai theo thứ tự:

1. **Xác định mục tiêu:** mô tả, phát hiện bất thường, phân loại chuỗi hay dự báo? Chốt forecast origin và horizon nếu có.
2. **Kiểm tra timestamp:** timezone, thứ tự, duplicate, sampling interval, missing gaps và thay đổi cadence.
3. **Hiểu phép đo:** mỗi giá trị là instant, sum, mean, last hay event count trong một khoảng?
4. **Vẽ raw series:** nhận diện level, trend, break, outlier và giai đoạn dữ liệu lỗi.
5. **Đề xuất seasonal periods:** dựa trên lịch và domain, sau đó kiểm tra bằng seasonal plots, ACF và periodogram.
6. **Kiểm tra temporal dependence:** ACF/PACF, lag plots và residual nếu đã có baseline.
7. **Đánh giá stationarity:** rolling statistics và ADF/KPSS khi phù hợp; không biến đổi chỉ để đạt một p-value.
8. **Decompose:** thử additive/multiplicative, STL/MSTL; kiểm tra residual và tính ổn định theo thời gian.
9. **Tiền xử lý:** xử lý missing/outliers, scaling và calendar features bằng thông tin chỉ có tại origin.
10. **Tạo baseline:** naïve, seasonal naïve hoặc drift trước khi chọn mô hình phức tạp.
11. **Backtest theo thời gian:** rolling-origin, horizon phù hợp và metric gắn với chi phí nghiệp vụ.
12. **Báo cáo:** mô tả assumptions, sampling cadence, seasonal periods, split, metric, runtime và giới hạn.

### 14.1. Bảng chẩn đoán nhanh

| Dấu hiệu | Giả thuyết cần kiểm tra | Bước tiếp theo |
|---|---|---|
| Delta timestamp không ổn định | Sampling không đều hoặc dữ liệu bị mất | Kiểm tra event time, resample có quy tắc |
| Rolling mean thay đổi chậm | Trend hoặc level shift | Decompose, kiểm tra structural break |
| Pattern lặp theo giờ/ngày | Seasonality theo lịch | Seasonal plot, ACF tại seasonal lags |
| ACF giảm rất chậm | Trend/unit root hoặc phụ thuộc dài | Kiểm tra stationarity, thử difference nếu hợp lý |
| ACF có đỉnh ở bội số của s | Seasonal dependence | Xác minh period s bằng domain và nhiều giai đoạn |
| Biên độ tăng cùng level | Multiplicative variation | Log/Box-Cox khi hợp lệ, kiểm tra residual |
| Residual có pattern rõ | Model/decomposition còn thiếu cấu trúc | Xem lag, mùa vụ khác hoặc biến ngoại sinh |
| Metric tốt trên random split nhưng kém theo thời gian | Leakage hoặc drift | Chronological split và rolling-origin backtest |

## 15. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Nhầm sampling frequency với seasonal period | Chọn sai số bước mùa vụ | Ghi rõ cadence và chu kỳ theo cả đơn vị thời gian lẫn số bước |
| Coi các hàng liên tiếp là cách đều | Sai lag, sai rolling window và sai forecast horizon | Kiểm tra timestamp deltas |
| Dùng FFT cho chuỗi không đều mà không xử lý | Peak phổ không có diễn giải đúng | Resample có cơ sở hoặc dùng phương pháp cho irregular sampling |
| Nhầm trend với seasonality | Chọn nhầm seasonal period | Detrend và so pattern qua nhiều chu kỳ |
| Coi mọi spike là noise | Xóa mất sự kiện thật | Đối chiếu log vận hành và metadata |
| Chọn period chỉ vì ACF có một spike | Overfit vào nhiễu | Kết hợp domain, plot, phổ và validation |
| Over-differencing | Mất level, tăng noise | Dùng mức sai phân tối thiểu cần thiết |
| Fit scaler/decomposition trên toàn bộ dữ liệu | Leakage từ tương lai | Fit trên train, transform phần sau |
| Nội suy hai phía trong bài toán online | Dùng dữ liệu tương lai | Dùng phương pháp causal hoặc chỉ dùng interpolation cho mô tả offline |
| Split ngẫu nhiên theo hàng | Test không còn độc lập theo thời gian | Chronological split/rolling-origin |
| Bỏ qua baseline naïve | Không biết mô hình mới có tiến bộ thật | Báo seasonal-naïve hoặc baseline phù hợp |
| Chỉ báo một metric | Che khuất loại lỗi quan trọng | Báo nhiều metric và phân tích theo horizon/nhóm |

## 16. Bài tập tự luyện

**Câu 1 — Sampling và seasonality.** Một cảm biến ghi một điểm mỗi 30 phút. Nếu tín hiệu có pattern lặp lại hằng ngày, seasonal period tính theo số bước là bao nhiêu? Nếu pattern lặp lại hằng tuần thì sao?

**Câu 2 — Regular hay irregular?** Một chuỗi sự kiện có timestamp lúc 08:03, 08:05, 08:19 và 09:02. Có thể coi các hàng là cách đều không? Nêu hai cách xử lý phù hợp.

**Câu 3 — Thành phần.** Phân biệt trend, seasonality và cycle bằng một ví dụ vận hành. Một pattern cuối tuần lặp đều thuộc thành phần nào?

**Câu 4 — Additive hay multiplicative?** Doanh thu cuối tuần cao hơn ngày thường khoảng 20% dù tổng doanh thu tăng qua các năm. Dạng seasonal decomposition nào có thể phù hợp hơn? Vì sao?

**Câu 5 — ACF.** Dữ liệu theo giờ có ACF peaks ở lag 24, 48 và 72. Giả thuyết nào hợp lý? Cần kiểm tra gì trước khi kết luận?

**Câu 6 — Stationarity.** Nêu ba điều kiện của weak stationarity. ADF và KPSS có giả thuyết gốc giống nhau hay khác nhau?

**Câu 7 — Differencing.** Viết công thức first difference và seasonal difference với period s. Nêu một rủi ro của over-differencing.

**Câu 8 — Decomposition.** STL có thể theo dõi seasonal pattern thay đổi chậm không? STL cơ bản xử lý nhiều seasonal periods trong một lần fit hay không?

**Câu 9 — Leakage.** Vì sao centered rolling mean và scaler fit trên toàn bộ chuỗi có thể làm kết quả forecasting quá lạc quan?

**Câu 10 — Backtesting.** Phân biệt expanding window và rolling window. Khi dữ liệu có concept drift, lựa chọn nào có thể phản ánh chế độ gần đây tốt hơn?

### Đáp án tự đối chiếu

1. Mỗi ngày có 24 giờ và 48 khoảng 30 phút, nên seasonal period ngày là 48 bước; chu kỳ tuần là \(7\times48=336\) bước.
2. Không. Khoảng cách giữa timestamp lần lượt là 2, 14 và 43 phút. Có thể giữ event-time/delta-time hoặc resample sang lưới đều bằng aggregation phù hợp với ý nghĩa sự kiện.
3. Trend là chuyển động dài hạn; seasonality là pattern lặp với chu kỳ tương đối ổn định; cycle là dao động dài hạn không có độ dài cố định. Pattern cuối tuần lặp đều là seasonality theo tuần.
4. Multiplicative hoặc log-additive có thể phù hợp vì chênh lệch cuối tuần tăng theo level nhưng tỷ lệ cao hơn gần ổn định.
5. Có thể có seasonal period 24 giờ. Cần kiểm tra cadence thực sự theo giờ, loại trend, seasonal plots và tính ổn định của pattern qua nhiều giai đoạn; ACF peaks đơn lẻ chưa đủ.
6. Mean không đổi, variance hữu hạn/không đổi và covariance chỉ phụ thuộc lag. ADF thường có null unit root; KPSS có null stationarity.
7. First difference là \(\Delta y_t=y_t-y_{t-1}\); seasonal difference là \(\Delta_s y_t=y_t-y_{t-s}\). Over-differencing có thể khuếch đại noise và làm mất thông tin level.
8. Có. STL dùng local smoothing nên có thể cho seasonal component biến đổi chậm. STL cơ bản xử lý một seasonal period mỗi lần fit; nhiều chu kỳ cần MSTL hoặc cách tiếp cận khác.
9. Centered rolling mean dùng điểm ở phía sau thời điểm đang tạo feature; scaler fit toàn bộ chuỗi dùng thống kê của validation/test. Cả hai đưa thông tin tương lai vào pipeline.
10. Expanding window giữ toàn bộ lịch sử và tăng dần train set; rolling window giữ độ dài train cố định và bỏ phần cũ. Rolling window thường phản ánh chế độ gần đây tốt hơn khi có drift, nhưng cần kiểm chứng bằng backtest.

## Ghi nhớ

- Sampling frequency là nhịp lấy mẫu; seasonal period là số bước hoặc khoảng thời gian giữa các lần lặp.
- Kiểm tra timestamp, timezone, duplicate, missing gaps và cadence trước khi phân tích.
- Trend là chuyển động dài hạn; seasonality lặp theo lịch; cycle có độ dài không cố định; irregular component chứa phần chưa giải thích.
- Additive phù hợp khi seasonal amplitude gần cố định; multiplicative/log-additive phù hợp khi biên độ tăng theo level và dữ liệu dương.
- Dùng time plot, seasonal plot, ACF/PACF và periodogram kết hợp domain knowledge để tìm chu kỳ.
- ACF/PACF mô tả phụ thuộc tuyến tính theo lag; stationarity giúp quan hệ thống kê ổn định hơn nhưng không phải yêu cầu của mọi mô hình học sâu.
- STL phân rã trend/seasonal linh hoạt; nhiều seasonal periods có thể cần MSTL hoặc mô hình đa mùa vụ.
- Imputation, scaling, decomposition và feature engineering phải tuân thủ thông tin có sẵn tại forecast origin.
- Chia tập theo thời gian, backtest rolling-origin và so với naïve/seasonal-naïve baseline.
- Báo metric phù hợp nghiệp vụ, theo horizon và nhóm dữ liệu; không kết luận từ một con số trung bình.

Xác định đúng tần suất, mùa vụ, xu hướng và phụ thuộc thời gian giúp ta hiểu dữ liệu trước khi chọn kiến trúc mô hình. Khi kết hợp kiểm tra time index, decomposition, autocorrelation, stationarity và backtesting theo thời gian, quy trình xây dựng mô hình trong **AI_DEEP_LEARNING** sẽ có cơ sở rõ ràng hơn và tránh được nhiều nguồn leakage hoặc diễn giải sai.
