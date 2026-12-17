# Thiết kế baseline naive, seasonal naive và mô hình truyền thống

Một mô hình dự báo chuỗi thời gian chỉ có ý nghĩa khi được so sánh với một mốc đơn giản, minh bạch và khó đánh bại một cách hợp lý. Nếu mô hình học sâu phức tạp không tốt hơn dự báo “giữ nguyên giá trị gần nhất” hoặc “lặp lại giá trị cùng mùa trước”, chi phí và độ phức tạp của nó có thể chưa được biện minh.

Bài học này xây dựng quy trình từ **baseline naive và seasonal naive** đến **moving average, exponential smoothing, AR, MA, ARMA, ARIMA và SARIMA**. Trọng tâm không chỉ là công thức mô hình, mà còn là cách chọn horizon, chia tập theo thời gian, backtesting, đo sai số và kiểm tra phần dư để so sánh công bằng.

Nội dung thuộc chương **Chuỗi thời gian** của mô-đun **AI_DEEP_LEARNING**. Các nguyên tắc này giúp đánh giá mạng nơ-ron cho dự báo nhu cầu, lưu lượng, cảm biến, năng lượng, tài chính và những dữ liệu thay đổi theo thời gian.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Xác định thời điểm dự báo, horizon, tần suất và thông tin có sẵn tại thời điểm dự báo.
2. Xây dựng baseline mean, naive, seasonal naive và drift.
3. Phân biệt moving average dùng để làm trơn với moving average dùng làm dự báo.
4. Giải thích simple exponential smoothing, Holt và Holt-Winters.
5. Mô tả AR, MA, ARMA, ARIMA và SARIMA.
6. Nhận biết stationarity, differencing, ACF và PACF trong lựa chọn mô hình.
7. Tính MAE, RMSE, MAPE, sMAPE, MASE và RMSSE; hiểu giới hạn của từng metric.
8. Thiết kế expanding-window hoặc rolling-window backtesting.
9. So sánh mô hình trên cùng forecast origins, horizon và dữ liệu.
10. Huấn luyện mô hình truyền thống bằng Python và kiểm tra phần dư.
11. Phát hiện leakage do split, preprocessing hoặc sử dụng feature tương lai.
12. Báo cáo baseline và mô hình phức tạp theo cách có thể tái lập.

## 2. Định nghĩa bài toán dự báo

### 2.1. Chuỗi quan sát và thời điểm dự báo

Một chuỗi thời gian có thể viết:

\[
y_1,y_2,\ldots,y_T
\]

trong đó \(y_t\) là giá trị quan sát tại thời điểm \(t\). Tại forecast origin \(T\), ta dùng dữ liệu đã biết đến \(T\) để dự báo các thời điểm tương lai:

\[
\hat y_{T+1|T},\hat y_{T+2|T},\ldots,\hat y_{T+H|T}.
\]

\(H\) là forecast horizon. Ký hiệu \(\hat y_{T+h|T}\) nhấn mạnh dự báo cho thời điểm \(T+h\), được tạo tại thời điểm \(T\).

Ví dụ:

- Dự báo doanh số ngày mai: horizon 1 ngày.
- Dự báo nhu cầu 7 ngày tiếp theo: horizon 7 bước ngày.
- Dự báo tải điện 24 giờ tới với dữ liệu theo giờ: horizon 24 bước.
- Dự báo nhiệt độ 12 tháng tới với dữ liệu theo tháng: horizon 12 bước.

Horizon phải được biểu diễn theo đơn vị bước của chuỗi, đồng thời ghi rõ tần suất thời gian. Horizon 24 có nghĩa khác nhau với chuỗi theo phút, giờ hoặc ngày.

### 2.2. Tập thông tin được phép sử dụng

Tại thời điểm dự báo \(T\), mô hình chỉ được sử dụng thông tin đã biết hoặc thực sự có sẵn tại \(T\). Tập thông tin này thường ký hiệu \(\mathcal F_T\).

Ví dụ, khi dự báo doanh số tuần tới:

- Doanh số đã ghi nhận đến hôm nay: có thể dùng.
- Lịch ngày lễ đã công bố: có thể dùng.
- Kế hoạch khuyến mãi đã chốt trước hôm nay: có thể dùng.
- Doanh số thực tế của ngày mai: không thể dùng.
- Giá trị feature được cập nhật sau thời điểm dự báo: không thể dùng.

Feature tương lai được phép nếu biết trước tại forecast origin, chẳng hạn lịch, ngày trong tuần hoặc kế hoạch giá đã công bố. Cần phân biệt giá trị tương lai đã biết với giá trị tương lai chỉ được đo sau này.

### 2.3. Một bước và nhiều bước

**One-step-ahead forecasting** dự báo một bước tiếp theo. Khi đánh giá nhiều thời điểm, mỗi lần dự báo có thể được cập nhật bằng quan sát mới nhất.

**Multi-step forecasting** dự báo nhiều bước trong cùng một lần tại forecast origin. Cách tạo dự báo có thể là:

- Recursive: dự báo bước kế tiếp rồi dùng dự báo đó làm đầu vào cho bước sau.
- Direct: huấn luyện hoặc ước lượng một bộ dự báo riêng cho từng horizon.
- Multi-output: dự báo cả vector nhiều bước cùng lúc.

Một baseline cần tuân theo cùng giao thức với mô hình đem so sánh. Không so sánh dự báo 7 bước được tạo một lần với dự báo 7 bước được cập nhật bằng 6 quan sát thực tế mới mà không nêu khác biệt.

### 2.4. Baseline là gì?

Baseline là mô hình tham chiếu đơn giản để xác định mức hiệu năng tối thiểu hợp lý. Baseline tốt thường:

- Dễ hiểu và dễ tái lập.
- Không cần nhiều hyperparameter.
- Dùng đúng thông tin có sẵn tại forecast origin.
- Có thể chạy trên cùng các forecast origins với mô hình chính.
- Phản ánh cấu trúc cơ bản như mức, xu hướng hoặc mùa vụ.

Nên bắt đầu bằng nhiều baseline phù hợp, không chọn một baseline yếu để làm cho mô hình phức tạp trông tốt hơn.

## 3. Baseline đơn giản

### 3.1. Mean forecast

Mean forecast dự báo mọi bước tương lai bằng trung bình của dữ liệu lịch sử:

\[
\hat y_{T+h|T}=\bar y_T
=\frac{1}{T}\sum_{t=1}^{T}y_t.
\]

Mô hình giả định mức trung bình lịch sử là dự báo hợp lý cho tương lai. Nó hữu ích làm mốc cho chuỗi dao động quanh một mức ổn định, nhưng không mô tả xu hướng hoặc mùa vụ.

Nếu chuỗi có xu hướng tăng đều, mean forecast thường bị trễ so với mức hiện tại.

### 3.2. Naive forecast

Naive forecast dự báo mọi horizon bằng giá trị quan sát gần nhất:

\[
\boxed{\hat y_{T+h|T}=y_T,\quad h=1,\ldots,H}
\]

Đây là baseline tự nhiên cho chuỗi có tính bền vững cao hoặc gần random walk. Ví dụ, giá trị cảm biến ở thời điểm kế tiếp có thể gần với giá trị vừa đo.

Naive forecast có ưu điểm:

- Không cần fit tham số.
- Không cần giả định phân phối.
- Rất dễ triển khai và giải thích.
- Khó bị đánh bại nếu chuỗi thay đổi chậm ở horizon ngắn.

Hạn chế là dự báo phẳng, không mô tả xu hướng hoặc mùa vụ.

### 3.3. Seasonal naive forecast

Nếu chuỗi có chu kỳ mùa vụ \(m\), seasonal naive dự báo bằng giá trị ở cùng vị trí trong chu kỳ gần nhất:

\[
\boxed{
\hat y_{T+h|T}
=
y_{T+h-m\lceil h/m\rceil}
}
\]

với \(h=1,\ldots,H\), giả sử có đủ lịch sử để truy cập chỉ số nguồn. Cách viết tương đương về trực giác là lặp lại chu kỳ \(m\) quan sát cuối cùng.

Ví dụ với dữ liệu theo giờ và mùa vụ ngày, \(m=24\). Dự báo 10 giờ sáng ngày mai bằng giá trị 10 giờ sáng hôm nay; dự báo 10 giờ sáng ngày kia cũng lặp lại giá trị ở cùng pha mùa vụ gần nhất theo quy tắc lặp chu kỳ.

Với dữ liệu theo tháng có mùa vụ năm, \(m=12\). Seasonal naive cho tháng 3 năm sau bằng giá trị tháng 3 gần nhất đã quan sát.

~~~text
Quan sát theo tháng:

Năm 1:  Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec
Năm 2:  Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec
                                      ▲
                                      │ forecast origin

Dự báo các tháng tiếp theo bằng các tháng cùng vị trí
trong chu kỳ gần nhất đã quan sát.
~~~

Seasonal naive là baseline quan trọng khi mùa vụ mạnh. Một mô hình phức tạp chỉ thắng naive nhưng thua seasonal naive có thể chưa học được cấu trúc mùa vụ đủ tốt.

### 3.4. Drift forecast

Drift forecast giả định chuỗi tiếp tục tăng hoặc giảm với tốc độ trung bình quan sát được giữa điểm đầu và cuối:

\[
\hat y_{T+h|T}
=
y_T+h\frac{y_T-y_1}{T-1}.
\]

Độ dốc được ước lượng bằng thay đổi trung bình trên mỗi bước trong toàn bộ lịch sử. Drift phù hợp làm baseline khi chuỗi có xu hướng gần tuyến tính, nhưng nhạy với điểm đầu/cuối bất thường và không mô tả mùa vụ.

### 3.5. So sánh các baseline

| Baseline | Công thức/ý tưởng | Phù hợp khi | Điểm yếu |
|---|---|---|---|
| Mean | Trung bình lịch sử | Mức ổn định | Không theo xu hướng |
| Naive | Lặp giá trị cuối | Chuỗi bền vững, horizon ngắn | Không theo mùa vụ/xu hướng |
| Seasonal naive | Lặp chu kỳ gần nhất | Mùa vụ lặp rõ | Không thích nghi với thay đổi mùa vụ |
| Drift | Tiếp tục độ dốc trung bình | Xu hướng gần tuyến tính | Dễ bị ảnh hưởng bởi đầu/cuối bất thường |

Nên báo cáo ít nhất naive và seasonal naive khi dữ liệu có khả năng chứa mùa vụ. Mean và drift bổ sung góc nhìn về mức và xu hướng.

## 4. Moving average

### 4.1. Moving average làm trơn

Moving average làm trơn lấy trung bình của một cửa sổ quan sát gần nhất:

\[
MA_t=\frac{1}{k}\sum_{i=0}^{k-1}y_{t-i}
\]

với \(k\) là cửa sổ. Giá trị này giảm dao động ngắn hạn nhưng có thể tạo độ trễ khi chuỗi có xu hướng.

Moving average thường được dùng để:

- Làm trơn tín hiệu.
- Quan sát xu hướng cục bộ.
- Khử nhiễu trước một số phân tích.
- Tạo feature trễ cho mô hình khác.

Cần phân biệt centered moving average và trailing moving average. Centered moving average dùng cả điểm ở hai phía của \(t\), nên có thể chứa tương lai và chỉ phù hợp cho phân tích hồi cứu hoặc decomposition, không được dùng trực tiếp như feature online tại \(t\).

### 4.2. Moving average forecast

Một baseline dự báo đơn giản có thể dùng trung bình \(k\) quan sát gần nhất:

\[
\hat y_{T+h|T}
=
\frac{1}{k}\sum_{i=0}^{k-1}y_{T-i},
\quad h=1,\ldots,H.
\]

Công thức này giữ cùng giá trị dự báo cho mọi horizon. Nó không giống mô hình MA(q) trong ARMA/ARIMA. Moving average forecast là phép lấy trung bình trượt của dữ liệu; MA(q) là mô hình tuyến tính trên các nhiễu trắng hiện tại và quá khứ.

### 4.3. Weighted moving average

Có thể gán trọng số lớn hơn cho quan sát gần nhất:

\[
\hat y_{T+h|T}
=
\sum_{i=0}^{k-1}w_i y_{T-i},
\qquad
\sum_{i=0}^{k-1}w_i=1.
\]

Trọng số \(w_i\) phải được chọn bằng kiến thức trước hoặc tuning trên validation. Không được tối ưu trọng số bằng test set.

### 4.4. Chọn cửa sổ

Cửa sổ ngắn phản ứng nhanh nhưng nhạy với nhiễu. Cửa sổ dài ổn định hơn nhưng có thể làm dự báo trễ. Chọn \(k\) dựa trên backtesting theo thời gian, cùng horizon và forecast origins với các mô hình khác.

## 5. Exponential smoothing

Exponential smoothing gán trọng số giảm theo cấp số nhân cho các quan sát cũ. Quan sát gần đây có ảnh hưởng lớn hơn, nhưng toàn bộ lịch sử vẫn có thể tác động đến mức ước lượng.

### 5.1. Simple Exponential Smoothing (SES)

SES phù hợp với chuỗi có mức tương đối ổn định, không có xu hướng hoặc mùa vụ rõ rệt.

Cập nhật level:

\[
\ell_t=\alpha y_t+(1-\alpha)\ell_{t-1},
\qquad 0\le\alpha\le1.
\]

Dự báo:

\[
\hat y_{T+h|T}=\ell_T.
\]

\(\alpha\) lớn khiến level phản ứng nhanh với quan sát mới; \(\alpha\) nhỏ làm level mượt hơn. Tham số thường được ước lượng bằng tối ưu hóa trên training data.

### 5.2. Holt's linear trend method

Holt mở rộng SES bằng thành phần xu hướng:

\[
\ell_t=\alpha y_t+(1-\alpha)(\ell_{t-1}+b_{t-1}),
\]

\[
b_t=\beta(\ell_t-\ell_{t-1})+(1-\beta)b_{t-1}.
\]

Dự báo:

\[
\hat y_{T+h|T}=\ell_T+h b_T.
\]

Trong đó \(\ell_t\) là level, \(b_t\) là trend, \(\alpha\) và \(\beta\) là smoothing parameters. Holt phù hợp với xu hướng gần tuyến tính trong ngắn hạn; dự báo có thể tăng/giảm không giới hạn nếu xu hướng được ngoại suy dài.

### 5.3. Damped trend

Damped trend giảm dần ảnh hưởng của xu hướng ở các horizon xa:

\[
\hat y_{T+h|T}
=
\ell_T+
(\phi+\phi^2+\cdots+\phi^h)b_T,
\quad 0<\phi<1.
\]

Tham số damping \(\phi\) giúp dự báo dài hạn không ngoại suy xu hướng tuyến tính mãi mãi. Cần ước lượng hoặc chọn damping trên training/validation theo protocol.

### 5.4. Holt-Winters: level, trend và seasonality

Holt-Winters mở rộng exponential smoothing để mô hình hóa cả level, trend và mùa vụ.

- **Additive seasonality:** biên độ mùa vụ gần như không đổi theo mức chuỗi.
- **Multiplicative seasonality:** biên độ mùa vụ tăng/giảm theo mức chuỗi.

Ví dụ, nếu doanh số dịp lễ tăng thêm khoảng 100 đơn vị mỗi năm, additive seasonality có thể hợp lý. Nếu doanh số dịp lễ thường gấp 1,5 lần tháng bình thường, multiplicative seasonality có thể phù hợp hơn.

Multiplicative seasonality yêu cầu dữ liệu dương và không phù hợp trực tiếp với giá trị bằng 0 hoặc âm. Khi chuỗi có zero/negative values, hãy cân nhắc additive seasonality hoặc biến đổi phù hợp.

### 5.5. Chọn exponential smoothing

| Mô hình | Thành phần | Khi nên thử |
|---|---|---|
| SES | Level | Không có trend/seasonality rõ |
| Holt | Level + trend | Có trend |
| Damped Holt | Level + trend giảm dần | Trend có thể yếu đi ở horizon xa |
| Holt-Winters additive | Level + trend + mùa vụ biên độ cố định | Seasonal amplitude gần cố định |
| Holt-Winters multiplicative | Level + trend + mùa vụ tỷ lệ | Seasonal amplitude tăng theo level |

Không nên quyết định mô hình chỉ từ đồ thị một lần. Hãy so sánh bằng backtesting và kiểm tra phần dư.

## 6. Các mô hình AR, MA và ARMA

### 6.1. Autoregressive model AR(p)

AR(p) mô tả giá trị hiện tại bằng tổ hợp tuyến tính của \(p\) giá trị quá khứ:

\[
y_t=c+\phi_1y_{t-1}+\cdots+\phi_py_{t-p}+\varepsilon_t.
\]

Trong đó \(\varepsilon_t\) là nhiễu. AR(p) giả định mối quan hệ tuyến tính giữa hiện tại và các độ trễ quá khứ.

AR(1):

\[
y_t=c+\phi y_{t-1}+\varepsilon_t.
\]

Nếu \(|\phi|<1\), AR(1) với hằng số có nghiệm dừng trong trường hợp thông thường. Nếu \(\phi\) gần 1, chuỗi có tính bền vững cao.

### 6.2. Moving Average model MA(q)

MA(q) trong lý thuyết chuỗi thời gian mô tả giá trị hiện tại bằng nhiễu hiện tại và \(q\) nhiễu quá khứ:

\[
y_t=\mu+\varepsilon_t+
\theta_1\varepsilon_{t-1}
+\cdots+\theta_q\varepsilon_{t-q}.
\]

Đây không phải moving average forecast ở phần trước. Trong MA(q), các thành phần là innovation/residual, không phải trung bình trực tiếp của các giá trị quan sát gần nhất.

### 6.3. ARMA(p,q)

ARMA kết hợp AR và MA:

\[
y_t=c+
\sum_{i=1}^{p}\phi_i y_{t-i}
+\varepsilon_t+
\sum_{j=1}^{q}\theta_j\varepsilon_{t-j}.
\]

ARMA phù hợp với chuỗi dừng có phụ thuộc tuyến tính theo độ trễ. Nếu chuỗi có xu hướng hoặc mùa vụ chưa được xử lý, ARMA trên mức gốc có thể không phù hợp.

## 7. ARIMA và SARIMA

### 7.1. Stationarity

Một chuỗi dừng yếu có kỳ vọng, phương sai và hiệp phương sai chỉ phụ thuộc vào độ trễ, không phụ thuộc tuyệt đối vào thời điểm. ARMA thường được xây dựng trên chuỗi dừng.

Chuỗi có trend, mùa vụ hoặc thay đổi level có thể không dừng. Differencing là một cách biến đổi phổ biến để loại bỏ một số dạng không dừng.

### 7.2. Differencing

Sai phân bậc một:

\[
\Delta y_t=y_t-y_{t-1}.
\]

Sai phân mùa vụ với chu kỳ \(m\):

\[
\Delta_m y_t=y_t-y_{t-m}.
\]

Có thể áp dụng sai phân nhiều lần, nhưng sai phân quá mức có thể làm mất thông tin và tạo cấu trúc không cần thiết. Không nên chọn bậc differencing chỉ để làm đồ thị trông phẳng; cần kiểm tra đặc tính chuỗi, kiến thức miền và hiệu năng backtesting.

### 7.3. ARIMA(p,d,q)

ARIMA kết hợp AR, differencing và MA:

\[
\operatorname{ARIMA}(p,d,q)
\]

trong đó:

- \(p\): bậc AR.
- \(d\): số lần sai phân thường.
- \(q\): bậc MA.

Có thể viết khái quát:

\[
\phi(B)(1-B)^d y_t
=
c+\theta(B)\varepsilon_t
\]

với \(B\) là backshift operator, \(By_t=y_{t-1}\).

ARIMA phù hợp với chuỗi có thể trở nên dừng sau differencing. Nếu chuỗi có mùa vụ rõ, cần xét seasonal differencing và các thành phần mùa vụ.

### 7.4. SARIMA(p,d,q)(P,D,Q,m)

SARIMA bổ sung các thành phần AR, differencing và MA theo mùa vụ:

\[
\operatorname{SARIMA}(p,d,q)(P,D,Q,m).
\]

Trong đó:

- \(P\): bậc seasonal AR.
- \(D\): bậc seasonal differencing.
- \(Q\): bậc seasonal MA.
- \(m\): độ dài chu kỳ mùa vụ.

Một ví dụ với dữ liệu theo tháng có mùa vụ năm dùng \(m=12\). Với dữ liệu theo giờ có mùa vụ ngày, có thể thử \(m=24\). Chuỗi có nhiều mùa vụ (ví dụ theo giờ có cả chu kỳ ngày và tuần) có thể cần mô hình khác hoặc feature mùa vụ bổ sung; SARIMA đơn mùa vụ không tự mô hình hóa mọi chu kỳ.

### 7.5. ACF và PACF

- **ACF (Autocorrelation Function):** đo tương quan giữa chuỗi và các độ trễ.
- **PACF (Partial Autocorrelation Function):** đo tương quan riêng phần ở độ trễ \(k\) sau khi kiểm soát các độ trễ trung gian.

ACF/PACF có thể gợi ý bậc AR/MA trong một số trường hợp lý tưởng, nhưng không phải quy tắc máy móc. Sau differencing, cấu trúc có thể thay đổi; dữ liệu ngắn, mùa vụ, outlier và nhiễu làm biểu đồ khó diễn giải.

Nên dùng ACF/PACF để tạo tập ứng viên, sau đó chọn qua backtesting và kiểm tra residuals.

### 7.6. Chọn mô hình bằng AIC/BIC và validation

AIC/BIC cân bằng độ phù hợp likelihood với số tham số trong mô hình. Chúng hữu ích để so sánh các mô hình được fit trên cùng dữ liệu và likelihood có thể so sánh. Tuy nhiên:

- AIC/BIC không thay thế đánh giá dự báo ngoài mẫu.
- Không nên so AIC/BIC giữa các mô hình dùng tập quan sát khác nhau mà không xem xét điều kiện.
- Khi chọn mô hình phục vụ forecast, rolling-origin validation và metric theo horizon thường quan trọng hơn.
- Tìm kiếm quá nhiều cấu hình trên một validation nhỏ có thể overfit validation.

## 8. Thiết kế backtesting cho chuỗi thời gian

### 8.1. Vì sao không dùng random split?

Random split có thể đưa quan sát tương lai vào train và quan sát quá khứ vào test. Điều đó không mô phỏng tình huống triển khai, nơi mô hình chỉ biết dữ liệu đã xảy ra.

Ví dụ, dự báo doanh số tháng 1 đến tháng 3 năm sau không được dùng doanh số tháng 2 làm dữ liệu train nếu forecast origin nằm ở tháng 12 năm trước.

### 8.2. Expanding-window evaluation

Ở mỗi fold, training set mở rộng theo thời gian:

~~~text
Fold 1: [------ train ------] [test]
Fold 2: [---------- train ----------] [test]
Fold 3: [---------------- train ----------------] [test]
                                     └ dữ liệu mới được thêm vào train
~~~

Ưu điểm là dùng toàn bộ lịch sử đã có. Phù hợp khi dữ liệu cũ vẫn hữu ích và quá trình triển khai liên tục tích lũy dữ liệu.

### 8.3. Rolling-window evaluation

Training window có độ dài cố định và trượt theo thời gian:

~~~text
Fold 1: [---- train ----] [test]
Fold 2:      [---- train ----] [test]
Fold 3:           [---- train ----] [test]
~~~

Phù hợp khi dữ liệu xa trong quá khứ ít liên quan hoặc quá trình sinh dữ liệu thay đổi theo thời gian. Cần chọn chiều dài window bằng validation và kiến thức miền.

### 8.4. Rolling-origin multi-step

Với mỗi forecast origin \(T_i\), fit hoặc cập nhật model chỉ bằng dữ liệu đến \(T_i\), sau đó dự báo cùng horizon \(H\):

\[
\hat y_{T_i+h|T_i},\quad h=1,\ldots,H.
\]

Lặp lại tại nhiều origin để có ước lượng ổn định hơn. Nếu ứng dụng chỉ dự báo mỗi tuần một lần, origin nên phản ánh nhịp vận hành đó.

### 8.5. Gap và embargo

Nếu feature có cửa sổ thời gian, nhãn có horizon dài hoặc các mẫu chồng lấp, có thể cần gap giữa train và validation/test. Gap giúp tránh mẫu train chứa thông tin trùng lặp hoặc gần với target của test.

Ví dụ, nếu nhãn cho một mẫu tại \(t\) là tổng doanh số trong 7 ngày tiếp theo, các mẫu ở cuối train có thể dùng target kéo dài sang thời gian validation. Cần loại hoặc xử lý những mẫu này để target train không chồng lên vùng test.

### 8.6. Cùng origins, cùng horizon

Khi so sánh mô hình, tất cả phải được đánh giá trên:

- Cùng forecast origins.
- Cùng horizon.
- Cùng tập test.
- Cùng quy tắc xử lý missing values.
- Cùng cách tổng hợp multi-step errors.

Nếu một mô hình không tạo được dự báo cho một origin, cần báo rõ hoặc áp dụng quy tắc xử lý đã định trước.

## 9. Metrics cho dự báo chuỗi thời gian

Gọi sai số tại thời điểm \(t\):

\[
e_t=y_t-\hat y_t.
\]

### 9.1. MAE

\[
MAE=\frac{1}{n}\sum_{t=1}^{n}|e_t|.
\]

MAE dễ diễn giải theo đơn vị gốc và ít nhạy với outlier hơn RMSE. Đây là metric hữu ích khi sai số tuyệt đối có chi phí gần tuyến tính.

### 9.2. RMSE

\[
RMSE=\sqrt{\frac{1}{n}\sum_{t=1}^{n}e_t^2}.
\]

RMSE phạt sai số lớn mạnh hơn MAE. Phù hợp khi dự báo lệch rất xa gây tổn thất lớn.

### 9.3. MAPE

\[
MAPE=\frac{100\%}{n}
\sum_{t=1}^{n}
\left|\frac{y_t-\hat y_t}{y_t}\right|.
\]

MAPE không xác định khi \(y_t=0\), và có thể cực lớn khi giá trị thật gần 0. Nó cũng bất đối xứng trong nhiều tình huống. Không nên dùng MAPE như metric duy nhất khi chuỗi có zero hoặc giá trị rất nhỏ.

### 9.4. sMAPE

Một biến thể thường gặp:

\[
sMAPE=\frac{100\%}{n}
\sum_{t=1}^{n}
\frac{2|y_t-\hat y_t|}
{|y_t|+|\hat y_t|}.
\]

Công thức có thể được định nghĩa khác nhau giữa tài liệu/benchmark; một số cách dùng hệ số hoặc mẫu số khác. Khi báo cáo phải ghi chính xác implementation. Trường hợp cả hai bằng 0 cần quy ước riêng.

### 9.5. MASE

Mean Absolute Scaled Error so MAE dự báo với sai số của một naive benchmark trên training set.

Với non-seasonal scaling:

\[
MASE=
\frac{
\operatorname{mean}(|e_t|)
}{
\frac{1}{T-1}\sum_{t=2}^{T}|y_t-y_{t-1}|
}.
\]

Với mùa vụ chu kỳ \(m\):

\[
MASE_{\mathrm{seasonal}}=
\frac{
\operatorname{mean}(|e_t|)
}{
\frac{1}{T-m}\sum_{t=m+1}^{T}|y_t-y_{t-m}|
}.
\]

MASE nhỏ hơn 1 nghĩa là MAE forecast nhỏ hơn sai số naive tương ứng trên training scale. Mẫu số phải tính từ training data của từng fold, không dùng test để scale.

### 9.6. RMSSE

RMSSE là phiên bản scaled của RMSE, dùng mean squared naive errors trong mẫu training làm mẫu số trước khi lấy căn. Nó nhấn mạnh sai số lớn hơn MASE.

### 9.7. WAPE và metric theo giá trị tổng

Weighted Absolute Percentage Error thường được viết:

\[
WAPE=
\frac{\sum_t|y_t-\hat y_t|}
{\sum_t|y_t|}.
\]

WAPE hữu ích khi muốn đo tổng sai số tuyệt đối tương đối với tổng khối lượng. Nếu tổng giá trị thật bằng 0, metric không xác định. Với nhiều series có scale khác nhau, cần phân biệt WAPE gộp toàn bộ điểm với trung bình WAPE theo series.

### 9.8. Metric theo horizon và theo series

Không nên chỉ báo một MAE gộp cho mọi bước dự báo. Sai số thường tăng theo horizon. Hãy báo:

- MAE/RMSE theo từng horizon \(h\).
- Trung bình trên toàn horizon.
- Metric theo từng series hoặc nhóm series.
- Macro average giữa series nếu mỗi series cần trọng số như nhau.
- Weighted/pooled metric nếu mục tiêu ưu tiên tổng khối lượng.

Với dự báo xác suất hoặc prediction intervals, có thể dùng pinball loss, coverage và interval width. Point forecast metrics không đánh giá độ hiệu chỉnh của khoảng dự báo.

## 10. Cài đặt baseline bằng Python

### 10.1. Các hàm baseline

~~~python
import numpy as np


def mean_forecast(history, horizon):
    history = np.asarray(history, dtype=float)
    return np.full(horizon, np.mean(history))


def naive_forecast(history, horizon):
    history = np.asarray(history, dtype=float)
    return np.full(horizon, history[-1])


def seasonal_naive_forecast(history, horizon, season_length):
    history = np.asarray(history, dtype=float)

    if season_length <= 0:
        raise ValueError("season_length phải lớn hơn 0")
    if len(history) < season_length:
        raise ValueError("Không đủ lịch sử cho một chu kỳ")

    last_season = history[-season_length:]
    return np.resize(last_season, horizon)


def drift_forecast(history, horizon):
    history = np.asarray(history, dtype=float)

    if len(history) < 2:
        raise ValueError("Drift cần ít nhất hai quan sát")

    slope = (history[-1] - history[0]) / (len(history) - 1)
    steps = np.arange(1, horizon + 1)
    return history[-1] + slope * steps


def moving_average_forecast(history, horizon, window):
    history = np.asarray(history, dtype=float)

    if window <= 0 or len(history) < window:
        raise ValueError("window không hợp lệ hoặc thiếu lịch sử")

    value = np.mean(history[-window:])
    return np.full(horizon, value)


history = np.array([10, 12, 11, 14, 15, 13, 16, 18], dtype=float)

print("mean:", mean_forecast(history, 3))
print("naive:", naive_forecast(history, 3))
print("seasonal naive:", seasonal_naive_forecast(history, 6, 4))
print("drift:", drift_forecast(history, 3))
print("moving average:", moving_average_forecast(history, 3, 3))
~~~

Seasonal naive dùng chu kỳ cuối cùng và lặp lại nếu horizon dài hơn một chu kỳ. Với chuỗi có missing timestamps hoặc mùa vụ không đều, cần tạo index thời gian đúng và xử lý missing trước khi dùng cách lặp mảng đơn giản này.

### 10.2. Hàm metric

~~~python
import numpy as np


def forecast_metrics(y_true, y_pred):
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)

    if y_true.shape != y_pred.shape:
        raise ValueError("y_true và y_pred phải cùng shape")

    error = y_true - y_pred
    mae = np.mean(np.abs(error))
    rmse = np.sqrt(np.mean(error ** 2))

    nonzero = np.abs(y_true) > 1e-8
    mape = (
        np.mean(np.abs(error[nonzero] / y_true[nonzero])) * 100
        if np.any(nonzero) else np.nan
    )

    denominator = np.sum(np.abs(y_true))
    wape = (
        np.sum(np.abs(error)) / denominator * 100
        if denominator > 1e-8 else np.nan
    )

    return {
        "MAE": mae,
        "RMSE": rmse,
        "MAPE_nonzero_only": mape,
        "WAPE": wape,
    }
~~~

Hàm trên bỏ qua các điểm có giá trị thật bằng 0 khi tính MAPE và đặt tên rõ là MAPE_nonzero_only. Đây là một quy ước, không phải MAPE chuẩn áp dụng được cho mọi dữ liệu. Khi so sánh mô hình, mọi mô hình phải dùng cùng mask và cùng quy tắc.

### 10.3. MASE

~~~python
import numpy as np


def mase(y_true, y_pred, train_history, season_length=1):
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)
    train_history = np.asarray(train_history, dtype=float)

    m = season_length
    if m <= 0 or len(train_history) <= m:
        raise ValueError("Training history không đủ cho season_length")

    scale = np.mean(
        np.abs(train_history[m:] - train_history[:-m])
    )

    if scale == 0:
        return np.nan

    return np.mean(np.abs(y_true - y_pred)) / scale
~~~

Với `season_length=1`, mẫu số là sai số naive một bước trên training history. Với mùa vụ, dùng chu kỳ \(m\). Nếu chuỗi training không thay đổi, mẫu số có thể bằng 0 và MASE không xác định; cần báo trường hợp này thay vì tự ý cộng hằng số không được công bố.

### 10.4. Backtesting expanding-window tối giản

~~~python
import numpy as np


def expanding_window_backtest(
    values,
    initial_train_size,
    horizon,
    step,
    forecast_function,
):
    """
    forecast_function(history, horizon) -> vector forecast
    Mỗi origin dùng dữ liệu đã quan sát trước origin.
    """
    values = np.asarray(values, dtype=float)
    records = []

    origin = initial_train_size

    while origin + horizon <= len(values):
        history = values[:origin]
        actual = values[origin:origin + horizon]
        predicted = forecast_function(history, horizon)

        records.append({
            "origin": origin,
            "actual": actual,
            "predicted": np.asarray(predicted),
        })

        origin += step

    return records


# Ví dụ: đánh giá naive forecast tại nhiều forecast origins.
values = np.array(
    [10, 11, 12, 12, 13, 14, 15, 14, 16, 17, 18, 19, 20],
    dtype=float,
)

folds = expanding_window_backtest(
    values=values,
    initial_train_size=6,
    horizon=2,
    step=1,
    forecast_function=naive_forecast,
)

for fold in folds:
    print(fold["origin"], fold["actual"], fold["predicted"])
~~~

Đây là ví dụ một chuỗi và point forecast. Với dữ liệu có timestamp, nên dùng pandas index và lưu forecast origin cùng timestamp thật. Khi so sánh nhiều mô hình, chạy trên cùng folds và cùng horizon.

## 11. Mô hình truyền thống bằng statsmodels

### 11.1. Simple Exponential Smoothing

~~~python
from statsmodels.tsa.holtwinters import SimpleExpSmoothing

ses_model = SimpleExpSmoothing(
    train_series,
    initialization_method="estimated",
).fit(optimized=True)

ses_forecast = ses_model.forecast(steps=len(test_series))
~~~

SES phù hợp với chuỗi không có trend/seasonality rõ. `train_series` phải chỉ chứa dữ liệu đến forecast origin. Không fit mô hình trên toàn bộ chuỗi rồi cắt phần forecast để đánh giá test.

### 11.2. Holt và Holt-Winters

~~~python
from statsmodels.tsa.holtwinters import ExponentialSmoothing

holt_model = ExponentialSmoothing(
    train_series,
    trend="add",
    damped_trend=True,
    initialization_method="estimated",
).fit(optimized=True)

holt_forecast = holt_model.forecast(steps=len(test_series))
~~~

~~~python
hw_model = ExponentialSmoothing(
    train_series,
    trend="add",
    seasonal="add",
    seasonal_periods=12,
    initialization_method="estimated",
).fit(optimized=True)

hw_forecast = hw_model.forecast(steps=len(test_series))
~~~

Trong ví dụ thứ hai, chu kỳ 12 phù hợp với dữ liệu theo tháng có mùa vụ năm. Hãy thay seasonal_periods theo tần suất thực tế. Với multiplicative seasonality, cần kiểm tra dữ liệu có giá trị dương.

### 11.3. ARIMA

~~~python
from statsmodels.tsa.arima.model import ARIMA

arima_model = ARIMA(
    train_series,
    order=(2, 1, 1),
).fit()

arima_forecast = arima_model.forecast(steps=len(test_series))
~~~

order=(p,d,q) là cấu hình minh họa, không phải lựa chọn mặc định tối ưu. Cần lựa chọn ứng viên bằng hiểu biết về chuỗi, ACF/PACF và backtesting.

### 11.4. SARIMA qua SARIMAX

~~~python
from statsmodels.tsa.statespace.sarimax import SARIMAX

sarima_model = SARIMAX(
    train_series,
    order=(1, 1, 1),
    seasonal_order=(1, 1, 1, 12),
    enforce_stationarity=False,
    enforce_invertibility=False,
).fit(disp=False)

sarima_forecast = sarima_model.forecast(steps=len(test_series))
~~~

seasonal_order=(P,D,Q,m) mô tả thành phần mùa vụ. Ví dụ \(m=12\) cho dữ liệu tháng. Các cờ enforce_stationarity và enforce_invertibility ảnh hưởng ràng buộc ước lượng; cần ghi lại cấu hình khi tái lập.

### 11.5. Dự báo với biến ngoại sinh

SARIMAX có thể nhận biến ngoại sinh qua exog, nhưng các giá trị exogenous cho horizon tương lai phải thực sự có sẵn tại forecast origin.

~~~python
model = SARIMAX(
    train_series,
    exog=train_exog,
    order=(1, 1, 1),
    seasonal_order=(1, 1, 1, 12),
).fit(disp=False)

forecast = model.forecast(
    steps=len(test_series),
    exog=future_exog,
)
~~~

`future_exog` phải là thông tin đã biết hoặc được dự báo riêng bằng một quy trình hợp lệ. Nếu dùng giá trị ngoại sinh thực tế chỉ biết sau này, kết quả backtest bị leakage.

## 12. So sánh mô hình trong rolling-origin evaluation

Một bảng so sánh nên ghi rõ protocol:

| Model | Horizon | MAE | RMSE | MASE | Fit time |
|---|---:|---:|---:|---:|---:|
| Mean | 1 | ... | ... | ... | ... |
| Naive | 1 | ... | ... | ... | ... |
| Seasonal naive | 1 | ... | ... | ... | ... |
| Drift | 1 | ... | ... | ... | ... |
| SES | 1 | ... | ... | ... | ... |
| Holt-Winters | 1 | ... | ... | ... | ... |
| ARIMA | 1 | ... | ... | ... | ... |
| SARIMA | 1 | ... | ... | ... | ... |

Nên bổ sung kết quả theo horizon, chẳng hạn \(h=1,7,14\), vì một mô hình có thể tốt ở horizon ngắn nhưng yếu ở horizon dài.

### 12.1. Tổng hợp qua nhiều folds

Với mỗi fold, tính metric riêng. Sau đó có thể:

- Lấy trung bình metric qua folds.
- Báo median và độ phân tán nếu kết quả lệch.
- Gộp mọi lỗi theo point nếu mục tiêu cần pooled metric.
- Tính metric riêng theo series trước khi macro average.

Không nên trộn hai cách tổng hợp mà không giải thích. Mean của fold MAE không luôn bằng MAE tính trên toàn bộ forecast points, đặc biệt khi số điểm mỗi fold khác nhau.

### 12.2. Baseline thắng có ý nghĩa gì?

Nếu seasonal naive tốt hơn ARIMA, điều đó có thể cho thấy:

- Mùa vụ lặp lại rất mạnh.
- Dữ liệu không đủ dài để ước lượng nhiều tham số.
- Mô hình truyền thống được chọn chưa phù hợp.
- Horizon hoặc cách đánh giá làm lợi thế của baseline rõ hơn.

Nếu neural model thắng một chút nhưng tốn nhiều tài nguyên, cần xem mức cải thiện có ổn định qua folds và có ý nghĩa vận hành không. Nên báo sai số và chi phí cùng nhau.

## 13. Residual diagnostics

Sau khi fit mô hình, residual:

\[
e_t=y_t-\hat y_t
\]

cần được kiểm tra để xem mô hình còn bỏ sót cấu trúc nào.

### 13.1. Residual có trung bình gần 0 không?

Residual có trung bình lệch đáng kể có thể cho thấy bias. Tuy nhiên, residual in-sample và forecast errors ngoài mẫu là hai đại lượng khác nhau; nên kiểm tra cả dự báo ngoài mẫu.

### 13.2. Autocorrelation còn lại

Nếu residual có autocorrelation mạnh, mô hình có thể chưa khai thác hết cấu trúc thời gian. ACF residual có thể giúp nhận biết pattern còn sót.

Ljung-Box test kiểm tra một nhóm autocorrelation đến một số lag. Kết quả p-value nhỏ gợi ý residual không phải white noise theo các lag được kiểm tra; không có nghĩa mô hình chắc chắn vô dụng, nhưng cần xem lại cấu trúc.

### 13.3. Phương sai thay đổi và outlier

Residual có phương sai tăng theo mức chuỗi hoặc theo thời gian có thể gợi ý heteroscedasticity, thay đổi chế độ hoặc outlier. Cần kiểm tra đồ thị residual theo thời gian, fitted value và bối cảnh miền dữ liệu.

### 13.4. Normality có bắt buộc không?

Residual không nhất thiết phải phân phối chuẩn để point forecast có MAE tốt. Giả định phân phối ảnh hưởng nhiều hơn đến suy luận thống kê và prediction intervals. Không nên loại mô hình chỉ vì residual không chuẩn nếu mục tiêu là point forecasting và metric ngoài mẫu phù hợp.

### 13.5. Prediction intervals

Một mô hình có thể tạo point forecast tốt nhưng khoảng dự báo không được hiệu chỉnh. Khi ứng dụng cần định lượng bất định, hãy đánh giá:

- Coverage: tỷ lệ actual nằm trong prediction interval.
- Interval width: độ rộng trung bình của khoảng.
- Pinball loss hoặc interval score.
- Coverage theo horizon và theo nhóm series.

Khoảng dự báo rộng hơn thường dễ đạt coverage cao; vì vậy phải xem coverage cùng độ rộng.

## 14. Nhiều chuỗi và dữ liệu thiếu

### 14.1. Local model và global model

- **Local model:** mỗi series có mô hình riêng, tham số được fit trên lịch sử của series đó.
- **Global model:** một mô hình được học từ nhiều series, có thể chia sẻ cấu trúc giữa chúng.

Naive và seasonal naive có thể chạy riêng cho từng series. Khi so sánh nhiều series, cần quyết định metric macro hay pooled để series có scale lớn không lấn át series nhỏ.

### 14.2. Chuỗi có độ dài khác nhau

Một số series có lịch sử ngắn hơn. Seasonal naive cần ít nhất một chu kỳ; SARIMA và Holt-Winters cũng cần đủ dữ liệu để ước lượng thành phần mùa vụ.

Nếu không đủ lịch sử, có thể dùng naive, mean theo nhóm hoặc baseline fallback. Cần công bố quy tắc fallback và số series sử dụng nó.

### 14.3. Missing timestamps và missing values

Phân biệt:

- Timestamp không có bản ghi.
- Bản ghi có timestamp nhưng giá trị bị thiếu.
- Giá trị bằng 0 thật.
- Sensor downtime hoặc lỗi đo.

Không tự động thay mọi missing bằng 0. Có thể cần resample về lưới thời gian đều, nhưng cách impute phải dựa trên thông tin có sẵn tại forecast origin. Fit imputer trên toàn bộ chuỗi có thể gây leakage.

### 14.4. Outlier và thay đổi chế độ

Outlier có thể là lỗi đo hoặc sự kiện thật. Không nên xóa outlier chỉ vì làm metric xấu. Hãy phân loại nguyên nhân, xác định quy tắc xử lý trước khi đánh giá và báo kết quả trên dữ liệu phù hợp với vận hành.

Nếu chuỗi đổi chế độ, mô hình dùng toàn bộ lịch sử có thể chậm thích nghi. Rolling window, damping, retraining schedule hoặc feature theo chế độ có thể cần được thử nghiệm.

## 15. Các lỗi thường gặp

**Chỉ so sánh với một baseline yếu.** Hãy thử naive và seasonal naive, thêm drift/mean khi phù hợp.

**Dùng random train/test split.** Split phải tôn trọng thứ tự thời gian và forecast origin.

**Dùng seasonal naive với sai chu kỳ.** Chu kỳ 24 chỉ phù hợp nếu dữ liệu theo giờ và mùa vụ ngày; phải xác định tần suất thực.

**Dùng centered moving average làm feature online.** Nó có thể dùng quan sát tương lai; dùng trailing window hoặc tính toán chỉ từ lịch sử.

**Nhầm moving average forecast với MA(q).** Một bên là trung bình các giá trị quan sát; bên kia là mô hình trên innovation/residual.

**Chọn threshold, window hoặc bậc ARIMA bằng test.** Chọn trên validation/backtesting và giữ test cuối.

**Tính MASE scale bằng test data.** Mẫu số phải lấy từ training history của fold tương ứng.

**Dùng MAPE khi actual bằng 0 hoặc gần 0.** Metric có thể không xác định hoặc rất lớn; xem MAE, RMSE, MASE hoặc WAPE phù hợp hơn.

**Fit preprocessing trên toàn bộ chuỗi.** Scaling, imputation, feature selection và decomposition phải chỉ dùng dữ liệu được phép tại forecast origin.

**Dùng future exogenous values không có sẵn.** Chỉ dùng lịch hoặc feature tương lai đã biết; các giá trị chưa xảy ra cần được dự báo riêng.

**So sánh mô hình ở horizon khác nhau.** Cùng forecast origins, horizon, target và quy tắc cập nhật.

**Chọn ARIMA chỉ bằng AIC.** AIC/BIC không thay thế forecast validation ngoài mẫu.

**Bỏ qua residual diagnostics.** Residual còn autocorrelation có thể chỉ ra cấu trúc chưa được mô hình hóa.

**Báo một metric gộp cho nhiều series.** Cần xem per-series và cách macro/pooled aggregation.

## 16. Bài tập thực hành

### Bài 1. Chọn baseline phù hợp

Một chuỗi doanh số theo ngày có mùa vụ theo tuần rõ rệt. Dự báo 14 ngày tiếp theo. Hãy chọn ít nhất ba baseline để so sánh và giải thích vì sao naive một mình chưa đủ.

### Bài 2. Tính seasonal naive

Dữ liệu theo tháng có chu kỳ năm \(m=12\). Giá trị 12 tháng cuối cùng lần lượt là:

~~~text
[80, 82, 85, 90, 95, 110, 120, 118, 105, 98, 92, 88]
~~~

Hãy dự báo 4 tháng tiếp theo bằng seasonal naive. Giải thích giá trị dự báo tháng thứ 13 đến tháng thứ 16 lấy từ vị trí nào.

### Bài 3. Tính drift forecast

Một chuỗi có \(y_1=10\), \(y_T=22\), \(T=7\). Tính slope trung bình và dự báo 3 bước tiếp theo bằng drift.

### Bài 4. Chọn exponential smoothing

Một chuỗi có mức tăng dần và mùa vụ theo quý với biên độ mùa vụ tăng theo mức chuỗi. Hãy đề xuất loại exponential smoothing cần thử và nêu điều kiện dữ liệu cần kiểm tra.

### Bài 5. Chọn ARIMA hay SARIMA

Dữ liệu theo tháng có trend và mùa vụ năm. Giải thích vai trò của \(d\), \(D\), \(m\) trong SARIMA(p,d,q)(P,D,Q,m). Vì sao không nên chọn các bậc chỉ dựa trên ACF/PACF?

### Bài 6. Thiết kế backtesting

Bạn có 5 năm dữ liệu theo ngày và muốn dự báo 7 ngày tiếp theo mỗi tuần. Đề xuất forecast origins, train window, validation và test. Giải thích cách tránh leakage từ rolling features.

### Bài 7. Chọn metric

Một chuỗi nhu cầu có nhiều ngày giá trị bằng 0 và một số ngày có spike lớn. Hãy chọn metric chính và metric bổ sung để đánh giá. Giải thích vì sao MAPE có thể không phù hợp.

### Gợi ý tự đối chiếu

**Bài 1.**

Có thể dùng naive, seasonal naive với \(m=7\), và moving average hoặc Holt-Winters. Seasonal naive lặp lại giá trị cùng thứ trong tuần gần nhất; naive chỉ lặp giá trị ngày cuối nên bỏ qua pattern theo thứ.

**Bài 2.**

Dự báo 4 tháng tiếp theo là bốn giá trị đầu chu kỳ cuối: 80, 82, 85, 90. Seasonal naive lấy tháng cùng vị trí của năm gần nhất đã quan sát. Nếu horizon dài hơn 12 tháng, chu kỳ cuối tiếp tục được lặp lại.

**Bài 3.**

\[
b=\frac{22-10}{7-1}=2.
\]

Ba bước tiếp theo lần lượt là:

\[
22+2=24,\quad 22+4=26,\quad 22+6=28.
\]

**Bài 4.**

Thử Holt-Winters multiplicative vì chuỗi có trend và seasonal amplitude tăng theo level. Kiểm tra giá trị dương, tần suất đều, số chu kỳ lịch sử và các outlier. Nếu có zero/negative values, cân nhắc additive hoặc biến đổi phù hợp.

**Bài 5.**

\(d\) là sai phân thường để xử lý xu hướng không dừng; \(D\) là sai phân mùa vụ; \(m\) là số bước trong một chu kỳ, ví dụ 12 với dữ liệu tháng có mùa vụ năm. ACF/PACF chỉ gợi ý ứng viên; cần backtesting, residual diagnostics và kiểm tra tính ổn định.

**Bài 6.**

Có thể dùng expanding window với forecast origin mỗi 7 ngày, dự báo 7 ngày tiếp theo. Tạo validation ở giai đoạn thời gian trước test để chọn mô hình và hyperparameter; khóa pipeline rồi đánh giá test ở giai đoạn cuối. Rolling features tại origin chỉ được tính từ dữ liệu đến origin, và các nhãn train có horizon chồng vào validation/test phải được xử lý bằng gap phù hợp.

**Bài 7.**

MAE là metric chính dễ diễn giải và không chia cho actual nên xử lý được zero. RMSE bổ sung để phản ánh spike lớn; MASE hoặc RMSSE có thể so với baseline trên training scale. WAPE có thể hữu ích nếu tổng nhu cầu dương. MAPE không phù hợp vì chia cho actual bằng 0 hoặc gần 0.

## 17. Checklist thiết kế baseline và mô hình truyền thống

- **Xác định tần suất:** bước thời gian, timezone, lịch và mùa vụ.
- **Chốt forecast origin:** thời điểm mô hình được phép biết dữ liệu.
- **Chọn horizon:** cùng số bước và cùng quy tắc multi-step cho mọi mô hình.
- **Tạo baseline:** mean, naive, seasonal naive, drift và moving average khi phù hợp.
- **Xem trend/seasonality:** chọn SES, Holt, Holt-Winters, ARIMA hoặc SARIMA làm ứng viên.
- **Chọn chu kỳ đúng:** \(m\) phải khớp tần suất dữ liệu và mùa vụ thực tế.
- **Backtest theo thời gian:** expanding hoặc rolling window; không random split.
- **Ngăn leakage:** preprocessing, rolling features và exogenous values chỉ dùng thông tin có sẵn.
- **Chọn metric:** MAE/RMSE, MASE/RMSSE, WAPE hoặc metric xác suất theo mục tiêu.
- **Báo theo horizon:** không chỉ đưa một điểm tổng hợp.
- **Kiểm tra residual:** bias, autocorrelation, variance và outlier.
- **Đánh giá bất định:** coverage và interval width nếu cần prediction intervals.
- **So sánh công bằng:** cùng folds, origins, horizon, dữ liệu và quy tắc tổng hợp.
- **Tái lập:** lưu cấu hình, seed, thư viện, preprocessing, model order và checkpoint.

**Ghi nhớ:** Naive dự báo bằng giá trị cuối; seasonal naive lặp lại chu kỳ gần nhất; drift tiếp tục độ dốc trung bình. Moving average forecast không giống MA(q), còn SES/Holt/Holt-Winters lần lượt mô hình hóa level, trend và seasonality. ARIMA xử lý cấu trúc AR/MA sau differencing; SARIMA bổ sung thành phần mùa vụ. Mọi mô hình phải được đánh giá bằng backtesting theo thời gian, trên cùng forecast origins và horizon, với metric phù hợp và residual diagnostics. Một baseline đơn giản nhưng đúng giao thức là mốc quan trọng để xác định mô hình phức tạp có thực sự tạo thêm giá trị hay không.

