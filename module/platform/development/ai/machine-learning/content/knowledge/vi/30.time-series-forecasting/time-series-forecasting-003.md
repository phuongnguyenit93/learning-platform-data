# Giới thiệu exponential smoothing, ARIMA và biến ngoại sinh

## Mục tiêu bài học

Trong **AI_MACHINE_LEARNING**, ta chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển; sau đó phân tích sai số và khả năng khái quát hóa. Với dự báo chuỗi thời gian, hai nhóm mô hình nền tảng thường gặp là **exponential smoothing** và **ARIMA**. Khi kết quả còn chịu ảnh hưởng của thông tin bên ngoài như khuyến mãi, thời tiết hoặc lịch nghỉ, ta có thể đưa các biến đó vào mô hình dưới dạng biến ngoại sinh.

Bài học trình bày cách chọn mô hình theo cấu trúc dữ liệu: exponential smoothing biểu diễn mức, xu hướng và mùa vụ; ARIMA mô tả tự tương quan sau khi xử lý tính không dừng; ARIMAX/SARIMAX kết hợp các thành phần chuỗi với biến giải thích bên ngoài. Ta cũng thực hành dự báo, kiểm tra phần dư và đánh giá trên giai đoạn tương lai.

Sau bài học, bạn có thể:

1. Phân biệt Simple Exponential Smoothing, Holt và Holt-Winters.
2. Giải thích các thành phần p, d, q của ARIMA và các thành phần mùa vụ của SARIMA.
3. Nhận diện khi nào nên dùng exponential smoothing, ARIMA hoặc SARIMAX.
4. Hiểu vai trò và giới hạn của biến ngoại sinh trong dự báo.
5. Huấn luyện mô hình bằng statsmodels với dữ liệu được chia theo thời gian.
6. Kiểm tra phần dư, so sánh baseline và phân tích sai số theo horizon.

## 1. Chuẩn bị bài toán dự báo chuỗi thời gian

### 1.1. Xác định biến mục tiêu và thời điểm dự báo

Trước khi chọn mô hình, cần xác định:

- **Target:** đại lượng cần dự báo, ví dụ doanh thu, nhu cầu, nhiệt độ hoặc số lượt truy cập.
- **Frequency:** nhịp dữ liệu, ví dụ giờ, ngày, tuần hoặc tháng.
- **Forecast origin:** thời điểm phát hành dự báo.
- **Horizon:** cần dự báo trước bao nhiêu bước.
- **Entity:** chuỗi thuộc cửa hàng, thiết bị, khu vực hay sản phẩm nào.

Ví dụ, dự báo doanh thu tháng tới tại cuối tháng hiện tại là bài toán một bước với dữ liệu tháng. Dự báo 12 tháng tiếp theo là bài toán nhiều bước; sai số thường tăng theo horizon và cần được báo cáo riêng.

### 1.2. Kiểm tra timestamp và tần suất

Trước khi fit mô hình, hãy sắp xếp theo thời gian, xử lý timestamp trùng, xác định múi giờ và kiểm tra khoảng trống. Nếu dữ liệu được kỳ vọng theo tháng nhưng thiếu một tháng, lag và seasonal period có thể bị hiểu sai.

Với chuỗi không đều nhịp, cần quyết định có tổng hợp về lưới thời gian đều hay không. Ví dụ, giao dịch có thể được cộng theo ngày; nhiệt độ có thể lấy trung bình theo giờ. Phép tổng hợp phải phù hợp ý nghĩa biến.

### 1.3. Quan sát cấu trúc chuỗi

Vẽ chuỗi theo thời gian và xem:

- Mức trung bình có thay đổi không?
- Có xu hướng tăng hoặc giảm không?
- Có mẫu lặp lại theo ngày, tuần hoặc năm không?
- Biên độ mùa vụ có tăng theo mức chuỗi không?
- Có điểm bất thường hoặc thời điểm thay đổi quy trình không?
- Sai số và phương sai có ổn định theo thời gian không?

Đồ thị, seasonal plots, rolling mean và rolling standard deviation giúp hình thành giả thuyết về cấu trúc. Không nên chọn mô hình chỉ dựa trên một đồ thị; cần xác nhận bằng validation theo thời gian.

## 2. Exponential smoothing

### 2.1. Ý tưởng trọng số giảm dần

Exponential smoothing dự báo bằng cách kết hợp quan sát mới với trạng thái ước lượng từ quá khứ. Quan sát gần hiện tại thường có trọng số lớn hơn, còn ảnh hưởng của quan sát cũ giảm theo cấp số nhân.

Với Simple Exponential Smoothing (SES), trạng thái mức được cập nhật:

\[
\ell_t=\alpha y_t+(1-\alpha)\ell_{t-1},
\qquad 0<\alpha\le1.
\]

Trong đó:

- \(y_t\): giá trị quan sát tại t.
- \(\ell_t\): mức (level) ước lượng sau khi quan sát t.
- \(\alpha\): hệ số làm mượt.

Dự báo mọi horizon từ SES là:

\[
\hat y_{t+h|t}=\ell_t.
\]

SES phù hợp khi chuỗi dao động quanh một mức tương đối ổn định, không có xu hướng hoặc mùa vụ rõ rệt.

### 2.2. Ảnh hưởng của alpha

- Alpha lớn: trạng thái phản ứng nhanh với quan sát mới, nhưng có thể nhạy với nhiễu.
- Alpha nhỏ: trạng thái thay đổi chậm, làm mượt mạnh hơn, nhưng có thể phản ứng chậm khi mức chuỗi đổi.

Alpha thường được ước lượng bằng cách tối thiểu hóa sai số trên tập huấn luyện. Không nên chọn alpha chỉ bằng cảm giác; cần đánh giá dự báo trên giai đoạn chưa dùng để fit.

### 2.3. Holt: thêm xu hướng

Khi chuỗi có xu hướng, Holt's linear trend method theo dõi cả mức và xu hướng:

\[
\ell_t=\alpha y_t+(1-\alpha)(\ell_{t-1}+b_{t-1}),
\]

\[
b_t=\beta(\ell_t-\ell_{t-1})+(1-\beta)b_{t-1}.
\]

Trong đó \(b_t\) là ước lượng độ dốc. Dự báo h bước:

\[
\hat y_{t+h|t}=\ell_t+h b_t.
\]

Holt có thể dự báo xu hướng tuyến tính tiếp tục trong tương lai. Nếu xu hướng không thể kéo dài mãi, dự báo xa có thể trở nên quá lớn hoặc quá nhỏ.

### 2.4. Damped trend

Damped trend làm giảm dần ảnh hưởng của xu hướng theo horizon. Với hệ số damping \(\phi\), \(0<\phi<1\):

\[
\hat y_{t+h|t}
=\ell_t+(\phi+\phi^2+\cdots+\phi^h)b_t.
\]

Khi h tăng, tổng đóng góp xu hướng tiến tới một giới hạn thay vì tăng tuyến tính mãi. Cách này thường hữu ích khi có xu hướng ngắn hạn nhưng không muốn ngoại suy quá mạnh.

### 2.5. Holt-Winters: thêm mùa vụ

Holt-Winters theo dõi mức, xu hướng và thành phần mùa vụ. Gọi m là số bước trong một chu kỳ:

- Dữ liệu theo tháng có mùa vụ năm: m=12.
- Dữ liệu theo giờ có mùa vụ ngày: m=24.
- Dữ liệu theo ngày có mùa vụ tuần: m=7.

**Mùa vụ cộng (additive)** phù hợp khi biên độ mùa vụ tương đối ổn định theo mức chuỗi. Mô hình cộng một thành phần mùa vụ vào mức và xu hướng:

\[
\hat y_{t+h|t}=\ell_t+h b_t+s_{t+h-m\lceil h/m\rceil},
\]

trong đó \(\lceil h/m\rceil\) chọn chu kỳ đã học tương ứng để lặp lại thành phần mùa vụ cho horizon h.

**Mùa vụ nhân (multiplicative)** phù hợp khi biên độ mùa vụ tăng/giảm theo mức chuỗi:

\[
\hat y_{t+h|t}=(\ell_t+h b_t)\,s_{t+h-m\lceil h/m\rceil}.
\]

Mùa vụ nhân thường yêu cầu dữ liệu dương và không phù hợp khi chuỗi có giá trị âm hoặc bằng 0. Nếu biên độ mùa vụ gần như không đổi theo mức, additive thường dễ diễn giải hơn.

### 2.6. Chọn dạng exponential smoothing

| Cấu trúc quan sát | Mô hình khởi đầu |
|---|---|
| Mức tương đối ổn định, không xu hướng/mùa vụ | Simple Exponential Smoothing |
| Có xu hướng, không mùa vụ | Holt |
| Có xu hướng nhưng muốn làm dịu ngoại suy xa | Holt damped trend |
| Có mùa vụ với biên độ ổn định | Holt-Winters additive |
| Mùa vụ thay đổi tỷ lệ theo mức chuỗi | Holt-Winters multiplicative |

Đây là gợi ý ban đầu. Có thể so sánh nhiều cấu hình bằng validation theo thời gian và kiểm tra phần dư.

### 2.7. ETS notation

Một số mô hình exponential smoothing được ký hiệu theo ba thành phần:

\[
ETS(Error,\ Trend,\ Seasonality).
\]

Ví dụ ETS(A,A,A) biểu thị sai số additive, xu hướng additive và mùa vụ additive. Ký hiệu giúp mô tả cấu trúc mô hình; không phải mọi tổ hợp đều phù hợp với mọi dữ liệu.

Trong thực hành, statsmodels cung cấp lớp `ExponentialSmoothing` với các lựa chọn trend, seasonal, seasonal_periods và damped_trend. Việc ước lượng có thể dùng các phương pháp khởi tạo và tối ưu khác nhau; cần kiểm tra cảnh báo hội tụ và cấu hình đã fit.

## 3. ARIMA

### 3.1. Ba thành phần p, d và q

ARIMA(p,d,q) gồm:

- **p (autoregressive order):** số độ trễ của chuỗi được dùng trong phần tự hồi quy.
- **d (integration/differencing order):** số lần sai phân để xử lý xu hướng hoặc tính không dừng.
- **q (moving-average order):** số độ trễ của sai số dự báo được đưa vào phần moving average.

ARIMA kết hợp mô hình tự hồi quy với sai phân và trung bình trượt của sai số. Moving average ở đây nói về các sai số quá khứ, không đơn giản là trung bình trượt của các giá trị y.

### 3.2. AR(p)

Một mô hình autoregressive bậc p:

\[
y_t=c+\phi_1y_{t-1}+\cdots+\phi_py_{t-p}+\varepsilon_t.
\]

Giá trị hiện tại phụ thuộc tuyến tính vào p giá trị trước đó và nhiễu mới. AR phù hợp khi cấu trúc tự tương quan có thể được mô tả bằng các độ trễ của chuỗi.

### 3.3. MA(q)

Mô hình moving average bậc q:

\[
y_t=\mu+\varepsilon_t+\theta_1\varepsilon_{t-1}
+\cdots+\theta_q\varepsilon_{t-q}.
\]

Giá trị hiện tại phụ thuộc nhiễu hiện tại và q nhiễu trước đó. Các \(\varepsilon_t\) là thành phần ngẫu nhiên chưa được mô hình giải thích.

### 3.4. Sai phân và thành phần d

Sai phân bậc một:

\[
\Delta y_t=y_t-y_{t-1}.
\]

Sai phân bậc hai là sai phân của sai phân:

\[
\Delta^2 y_t=\Delta y_t-\Delta y_{t-1}.
\]

ARIMA áp dụng ARMA lên chuỗi sau khi sai phân d lần. Mục tiêu thường là làm chuỗi ổn định hơn về mức và cấu trúc tự tương quan.

Không phải mọi chuỗi đều cần sai phân. Nếu d quá lớn, có thể làm mất cấu trúc dài hạn và tăng nhiễu; sai phân quá ít có thể để lại xu hướng khiến phần dư không ổn định. Thường bắt đầu với d nhỏ, xem đồ thị và kiểm tra tính dừng, sau đó đánh giá trên validation.

### 3.5. Dạng toán tử trễ

Đặt B là toán tử trễ, \(By_t=y_{t-1}\). ARIMA có thể viết:

\[
\phi(B)(1-B)^d y_t=c+\theta(B)\varepsilon_t,
\]

với \(\phi(B)\) là đa thức AR và \(\theta(B)\) là đa thức MA. Khi d lớn hơn 0, cách tham số hóa hằng số có thể tương ứng với drift trên chuỗi đã sai phân; cần xem quy ước của thư viện đang dùng. Quy ước dấu của hệ số MA cũng có thể khác giữa tài liệu/phần mềm.

### 3.6. Tính dừng

Một chuỗi dừng yếu thường có:

- Kỳ vọng không đổi theo thời gian.
- Phương sai hữu hạn và không đổi.
- Hiệp phương sai chỉ phụ thuộc khoảng cách trễ, không phụ thuộc thời điểm tuyệt đối.

ARMA được xây dựng cho chuỗi có cấu trúc dừng. ARIMA dùng sai phân để xử lý một số dạng không dừng, đặc biệt xu hướng đơn vị. Mùa vụ, thay đổi phương sai, điểm gãy cấu trúc và biến đổi phi tuyến có thể cần cách xử lý riêng.

ADF và KPSS là hai kiểm định thường dùng với giả thuyết gốc khác nhau. Không nên dựa vào một p-value duy nhất để quyết định d; cần kết hợp đồ thị, hiểu biết miền và kiểm tra dự báo.

## 4. Mùa vụ: SARIMA

### 4.1. Vì sao ARIMA thường cần phần mùa vụ?

Nếu dữ liệu theo tháng có mẫu lặp lại hàng năm, các lag 12, 24, 36 có thể mang thông tin quan trọng. ARIMA không mùa vụ có thể phải dùng nhiều lag để mô tả chu kỳ.

SARIMA mở rộng ARIMA bằng các thành phần mùa vụ:

\[
SARIMA(p,d,q)(P,D,Q)_m,
\]

trong đó:

- P: bậc AR mùa vụ.
- D: bậc sai phân mùa vụ.
- Q: bậc MA mùa vụ.
- m: số bước trong một chu kỳ.

### 4.2. Sai phân mùa vụ

Sai phân mùa vụ:

\[
\Delta_m y_t=y_t-y_{t-m}.
\]

Với dữ liệu tháng có mùa vụ năm, m=12. Sai phân mùa vụ so sánh giá trị với cùng mùa ở chu kỳ trước. Có thể kết hợp sai phân thường và sai phân mùa vụ, nhưng không nên áp dụng máy móc cả hai nếu không cần.

### 4.3. Chọn chu kỳ m

m phụ thuộc tần suất và chu kỳ nghiệp vụ:

| Tần suất | Chu kỳ thường gặp |
|---|---:|
| Theo giờ, mùa vụ ngày | 24 |
| Theo ngày, mùa vụ tuần | 7 |
| Theo tháng, mùa vụ năm | 12 |
| Theo quý, mùa vụ năm | 4 |

Nếu có nhiều mùa vụ cùng lúc, ví dụ dữ liệu theo giờ vừa có chu kỳ ngày vừa có chu kỳ tuần, SARIMA một mùa vụ đơn giản có thể chưa đủ. Có thể cân nhắc mô hình nhiều mùa vụ hoặc đặc trưng Fourier/lịch.

## 5. Biến ngoại sinh và ARIMAX/SARIMAX

### 5.1. Biến ngoại sinh là gì?

Biến ngoại sinh (exogenous variable) là biến giải thích nằm ngoài chuỗi mục tiêu, có thể giúp giải thích hoặc dự báo giá trị tương lai. Ví dụ:

- Lịch khuyến mãi, giá bán hoặc ngân sách quảng cáo.
- Ngày lễ, ngày nghỉ và sự kiện đã biết trước.
- Nhiệt độ dự báo, lượng mưa dự báo.
- Số ngày mở cửa, giờ hoạt động.
- Chỉ số kinh tế hoặc biến vận hành khác.

Một biến có tương quan với target chưa chắc là biến ngoại sinh hữu ích. Cần xác định nó có sẵn tại thời điểm dự báo hay không và có ổn định qua thời gian không.

### 5.2. ARIMAX

ARIMAX mở rộng ARIMA bằng các biến giải thích:

\[
y_t=\beta_0+\boldsymbol{\beta}^{\mathsf T}\mathbf{x}_t+n_t,
\]

trong đó \(n_t\) là thành phần sai số có cấu trúc ARIMA. Các biến \(\mathbf{x}_t\) có thể giải thích biến động của y, còn ARIMA mô tả tự tương quan còn lại.

Nếu \(\mathbf{x}_t\) là biến giả khuyến mãi, hệ số tương ứng mô tả mối liên hệ có điều kiện giữa khuyến mãi và target theo mô hình. Không tự động diễn giải đó là tác động nhân quả; chương trình khuyến mãi có thể được triển khai đúng lúc nhu cầu vốn đã tăng.

### 5.3. SARIMAX

SARIMAX kết hợp biến ngoại sinh với phần ARIMA có thể có mùa vụ. Trong statsmodels, lớp `SARIMAX` nhận `exog` khi fit và cần các giá trị exog tương ứng với từng bước dự báo khi tạo forecast.

Điểm quan trọng: để dự báo target trong tương lai, ta cũng cần biết hoặc dự báo các biến ngoại sinh tương lai. Lịch khuyến mãi đã lên kế hoạch có thể biết trước; thời tiết tương lai chỉ là dự báo và có sai số; giá đối thủ hoặc chỉ số kinh tế có thể chưa có.

Nếu không có giá trị exog tương lai, không thể yêu cầu SARIMAX tự biết chúng. Có thể:

1. Dự báo exog bằng một mô hình riêng.
2. Dùng kịch bản thấp/cơ sở/cao.
3. Chỉ dùng biến đã biết trước theo lịch.
4. Dự báo target không có exog làm baseline để so sánh.

### 5.4. Biến ngoại sinh đồng thời và leakage

Một biến đo cùng thời điểm với target chỉ dùng được nếu nó thực sự có sẵn khi phát hành dự báo. Ví dụ doanh thu thực tế của ngày mai không thể dùng để dự báo doanh thu ngày mai, dù nó xuất hiện trong bảng dữ liệu lịch sử.

Cần phân biệt:

- **Known future covariate:** đã biết trước, như thứ trong tuần hoặc lịch chiến dịch đã chốt.
- **Forecasted covariate:** cần dự báo riêng, như nhiệt độ hoặc nhu cầu thị trường.
- **Unknown future covariate:** không thể biết ở forecast origin; không được dùng trực tiếp nếu chưa có kịch bản hoặc dự báo.

Tạo exog tương lai bằng dữ liệu thực tế sau forecast origin sẽ làm đánh giá bị rò rỉ và hiệu năng trông tốt giả tạo.

### 5.5. Hệ số exog và diễn giải

Trong mô hình tuyến tính có sai số ARIMA, hệ số \(\beta_j\) mô tả quan hệ có điều kiện khi giữ các biến khác cố định theo đặc tả mô hình. Độ lớn hệ số phụ thuộc đơn vị đo; nếu cần so sánh, cân nhắc scale biến liên tục bằng thống kê fit trên train.

Biến giả 0/1 có hệ số thể hiện chênh lệch mô hình giữa trạng thái 1 và 0 trong điều kiện các biến khác không đổi. Hệ số không phải lúc nào cũng là tác động nhân quả. Muốn ước lượng tác động nhân quả, cần thiết kế và giả định nhận diện phù hợp.

## 6. Chọn giữa exponential smoothing, ARIMA và SARIMAX

| Đặc điểm bài toán | Mô hình nên thử |
|---|---|
| Mức ổn định, không xu hướng/mùa vụ | SES |
| Có xu hướng rõ | Holt hoặc damped Holt |
| Có mùa vụ ổn định | Holt-Winters |
| Tự tương quan sau sai phân | ARIMA |
| Có tự tương quan mùa vụ | SARIMA |
| Có biến giải thích tương lai đã biết/dự báo được | ARIMAX hoặc SARIMAX |
| Có mùa vụ và biến ngoại sinh | SARIMAX hoặc mô hình có regressors phù hợp |

Không có mô hình tốt nhất cho mọi chuỗi. Exponential smoothing thường diễn tả trực tiếp level/trend/seasonality; ARIMA tập trung vào cấu trúc tự tương quan sau sai phân; SARIMAX bổ sung biến giải thích. Cần so sánh trên cùng forecast origin, cùng horizon và cùng tập kiểm tra.

## 7. Quy trình xây dựng mô hình

### 7.1. Tạo baseline

Luôn tạo ít nhất một baseline đơn giản:

- Naive: dự báo bước tới bằng giá trị hiện tại.
- Seasonal naive: dự báo bằng giá trị cùng mùa ở chu kỳ trước.
- Trung bình hoặc median lịch sử nếu phù hợp với bài toán.

Nếu mô hình phức tạp không cải thiện baseline trên dữ liệu giữ lại, cần xem lại dữ liệu, đặc trưng hoặc cách chọn mô hình.

### 7.2. Chia dữ liệu theo thời gian

Không xáo trộn ngẫu nhiên các quan sát của một chuỗi khi mục tiêu là dự báo tương lai. Chia theo thứ tự:

\[
Train \prec Validation \prec Test.
\]

Train dùng để ước lượng tham số; validation dùng để chọn cấu hình và ngưỡng; test chỉ dùng để đánh giá cuối cùng sau khi quyết định mô hình.

Có thể dùng rolling-origin validation: fit trên một giai đoạn quá khứ, dự báo giai đoạn tiếp theo, sau đó mở rộng tập train và lặp lại. Cách này mô phỏng việc mô hình được cập nhật theo thời gian.

### 7.3. Chọn bậc ARIMA/SARIMA

Một quy trình có thể gồm:

1. Xem đồ thị chuỗi, xu hướng và mùa vụ.
2. Xem xét sai phân thường d và sai phân mùa vụ D ở mức cần thiết.
3. Dùng ACF/PACF như gợi ý cho p, q, P, Q.
4. Fit một số cấu hình hợp lý.
5. So sánh AIC/BIC trên cùng tập train và cùng cách xử lý dữ liệu.
6. Kiểm tra phần dư và dự báo trên validation.

AIC/BIC không thay thế đánh giá ngoài mẫu. Hai mô hình có thể khác độ phức tạp nhưng AIC thấp hơn không bảo đảm forecast error thấp hơn trên giai đoạn tương lai.

### 7.4. Kiểm tra phần dư

Phần dư:

\[
e_t=y_t-\hat y_t.
\]

Một mô hình phù hợp nên để lại phần dư không có cấu trúc dễ dự đoán:

- Trung bình gần 0.
- Không còn tự tương quan mạnh.
- Không còn mùa vụ rõ.
- Phương sai không thay đổi quá nghiêm trọng theo thời gian.

Có thể xem residual plot, ACF phần dư và Ljung-Box test. Nếu phần dư còn tự tương quan, mô hình có thể chưa nắm bắt hết cấu trúc. Nếu phần dư có điểm gãy hoặc phương sai thay đổi, cần xem xét biến đổi hoặc mô hình khác.

Phần dư gần chuẩn có ích cho một số suy luận và khoảng dự báo, nhưng dự báo điểm không nhất thiết cần phần dư chuẩn hoàn hảo. Không chỉ dùng p-value để tuyên bố mô hình tốt.

## 8. Thực hành Python với statsmodels

### 8.1. Tạo chuỗi tháng có mùa vụ và lịch khuyến mãi

Ta mô phỏng doanh thu tháng với xu hướng, mùa vụ năm, nhiễu và biến khuyến mãi. Lịch khuyến mãi trong ví dụ được giả định đã biết trước cho cả giai đoạn test.

```python
import numpy as np
import pandas as pd

rng = np.random.default_rng(42)
n_months = 120
dates = pd.date_range("2016-01-01", periods=n_months, freq="MS")
t = np.arange(n_months)

promotion = (
    (dates.month.isin([11, 12])) | ((t % 18) == 0)
).astype(int)
annual_seasonality = 8 * np.sin(
    2 * np.pi * (dates.month - 1) / 12
)
trend = 0.25 * t
noise = rng.normal(0, 2.0, size=n_months)

sales = (
    50 + trend + annual_seasonality
    + 6 * promotion + noise
)

data = pd.DataFrame(
    {"sales": sales, "promotion": promotion},
    index=dates,
)
```

### 8.2. Chia train/test và tạo seasonal naive

Giữ 12 tháng cuối làm test. Tất cả mô hình được fit trên cùng train và dự báo cùng 12 tháng:

```python
from sklearn.metrics import mean_absolute_error, mean_squared_error

test_size = 12
train = data.iloc[:-test_size]
test = data.iloc[-test_size:]

y_train = train["sales"]
y_test = test["sales"]

seasonal_naive = pd.Series(
    np.tile(
        y_train.iloc[-12:].to_numpy(),
        int(np.ceil(len(y_test) / 12)),
    )[:len(y_test)],
    index=y_test.index,
)

def forecast_metrics(actual, predicted, seasonal_period=12):
    mae = mean_absolute_error(actual, predicted)
    rmse = mean_squared_error(actual, predicted) ** 0.5
    seasonal_differences = y_train.diff(seasonal_period).dropna()
    mase_denominator = seasonal_differences.abs().mean()
    mase = mae / mase_denominator if mase_denominator > 0 else np.nan
    return {
        "MAE": mae,
        "RMSE": rmse,
        "MASE": mase,
    }

results = {
    "Seasonal naive": forecast_metrics(y_test, seasonal_naive),
}
```

MASE chuẩn hóa MAE theo sai số tuyệt đối trung bình của seasonal naive trên train. Giá trị nhỏ hơn 1 thường cho thấy mô hình tốt hơn baseline mùa vụ theo thước đo này. Mẫu số phải được tính từ train, không lấy thông tin test.

### 8.3. Fit Holt-Winters

Với chuỗi có xu hướng và mùa vụ năm, thử exponential smoothing với trend và seasonal additive:

```python
from statsmodels.tsa.holtwinters import ExponentialSmoothing

ets_model = ExponentialSmoothing(
    y_train,
    trend="add",
    damped_trend=True,
    seasonal="add",
    seasonal_periods=12,
    initialization_method="estimated",
)
ets_result = ets_model.fit(optimized=True)
ets_forecast = ets_result.forecast(len(y_test))

results["ETS damped additive"] = forecast_metrics(
    y_test, ets_forecast
)
```

Nếu biên độ mùa vụ tăng tỷ lệ theo mức chuỗi và target luôn dương, có thể thử seasonal multiplicative. Không nên chọn multiplicative chỉ vì metric train thấp hơn; hãy kiểm tra tính phù hợp và validation.

### 8.4. Fit SARIMAX với biến khuyến mãi

Dùng lịch khuyến mãi làm biến ngoại sinh. Khi dự báo 12 tháng test, ta truyền đúng lịch khuyến mãi tương ứng; giả định lịch này đã được chốt tại thời điểm phát hành dự báo.

```python
from statsmodels.tsa.statespace.sarimax import SARIMAX

exog_train = train[["promotion"]]
exog_test = test[["promotion"]]

sarimax_model = SARIMAX(
    y_train,
    exog=exog_train,
    order=(1, 1, 1),
    seasonal_order=(1, 1, 1, 12),
    enforce_stationarity=False,
    enforce_invertibility=False,
)
sarimax_result = sarimax_model.fit(disp=False)

sarimax_prediction = sarimax_result.get_forecast(
    steps=len(y_test),
    exog=exog_test,
)
sarimax_forecast = sarimax_prediction.predicted_mean
sarimax_interval = sarimax_prediction.conf_int()

results["SARIMAX + promotion"] = forecast_metrics(
    y_test, sarimax_forecast
)

comparison = pd.DataFrame(results).T.sort_values("MAE")
print(comparison.round(3))
print(sarimax_interval.head())
```

Trong ví dụ, biến khuyến mãi là biến đã biết trước. Nếu dùng thời tiết thực tế của 12 tháng test thay cho dự báo thời tiết được phát hành tại forecast origin, kết quả sẽ bị leakage. Trong ứng dụng, hãy dùng forecast của biến ngoại sinh hoặc kịch bản có thể biết tại thời điểm ra quyết định.

### 8.5. Kiểm tra phần dư SARIMAX

```python
from statsmodels.stats.diagnostic import acorr_ljungbox

residuals = sarimax_result.resid.dropna()
ljung_box = acorr_ljungbox(
    residuals,
    lags=[12],
    return_df=True,
)

print("Residual mean:", residuals.mean())
print("Residual standard deviation:", residuals.std())
print(ljung_box)
```

Ljung-Box kiểm tra giả thuyết không có tự tương quan đến các lag được xét. Nếu p-value nhỏ, có bằng chứng phần dư còn tự tương quan; hãy xem ACF phần dư và cấu trúc dữ liệu để điều chỉnh mô hình. Không nên chỉ tăng p hoặc q cho đến khi p-value lớn mà bỏ qua hiệu năng validation.

## 9. Diễn giải và giới hạn của biến ngoại sinh

### 9.1. Biến đã biết trước và biến phải dự báo

Lịch ngày lễ, thứ trong tuần và chiến dịch đã được phê duyệt thường có thể biết trước. Thời tiết tương lai, giá đối thủ và chỉ số kinh tế cần được dự báo hoặc xây dựng kịch bản.

Chất lượng dự báo target phụ thuộc cả mô hình target lẫn chất lượng dự báo exog. Nếu biến ngoại sinh có sai số lớn, lợi ích khi dùng nó có thể giảm.

### 9.2. Tương quan không đồng nghĩa nhân quả

Nếu hệ số khuyến mãi dương, điều đó không đủ chứng minh khuyến mãi làm doanh thu tăng đúng bằng hệ số đó. Khuyến mãi có thể được lên lịch vào mùa cao điểm hoặc khi dự báo nhu cầu đã tăng.

Để ước lượng tác động nhân quả, cần thiết kế phù hợp như thử nghiệm ngẫu nhiên hoặc phương pháp quan sát với giả định nhận diện rõ. SARIMAX chủ yếu là công cụ dự báo có điều kiện trên các biến đã cung cấp.

### 9.3. Đa cộng tuyến và biến trùng thông tin

Các biến ngoại sinh có thể tương quan mạnh với nhau, ví dụ ngân sách quảng cáo và số chiến dịch. Khi đó hệ số riêng lẻ có thể không ổn định dù dự báo tổng thể vẫn tốt.

Kiểm tra tương quan, ý nghĩa đo lường và độ ổn định hệ số. Không thêm thật nhiều biến chỉ vì chúng có sẵn; mỗi biến cần có lý do và phải có dữ liệu tương lai hợp lệ.

### 9.4. Thay đổi quan hệ theo thời gian

Tác động của khuyến mãi có thể thay đổi do khách hàng quen chương trình, đối thủ thay đổi hoặc chính sách giá đổi. Hãy kiểm tra hiệu năng theo từng giai đoạn và cập nhật mô hình khi có drift.

## 10. Đánh giá và chọn mô hình

### 10.1. MAE, RMSE và MASE

- MAE: trung bình độ lớn sai số, cùng đơn vị với target.
- RMSE: phạt sai số lớn mạnh hơn MAE.
- MASE: so sánh MAE với một baseline naive hoặc seasonal naive được tính trên train.

MAPE không phù hợp khi target bằng hoặc gần 0; với target có thể âm, cần xem xét cẩn thận định nghĩa phần trăm sai số.

### 10.2. Đánh giá theo horizon

Nếu dự báo nhiều bước, báo cáo MAE/RMSE riêng cho từng horizon. Mô hình có thể tốt ở tháng đầu nhưng kém ở tháng thứ 12. Không gộp tất cả bước nếu điều đó che giấu lỗi xa hạn.

### 10.3. Khoảng dự báo

ETS và SARIMAX có thể cung cấp khoảng dự báo. Kiểm tra:

- Coverage: tỷ lệ quan sát thực tế nằm trong khoảng.
- Width: độ rộng trung bình của khoảng.
- Coverage theo horizon và phân khúc.

Khoảng rất rộng có thể bao phủ phần lớn quan sát nhưng không hữu ích cho quyết định. Khoảng quá hẹp có thể bỏ sót nhiều biến động.

### 10.4. So sánh công bằng

Khi so sánh ETS và SARIMAX:

1. Dùng cùng forecast origin và cùng horizon.
2. Dùng cùng tập train/validation/test.
3. Chỉ cung cấp exog mà mô hình có thể biết tại thời điểm dự báo.
4. Chọn cấu hình trên validation, không tối ưu theo test.
5. So sánh với baseline đơn giản.
6. Kiểm tra phần dư và hiệu năng theo từng giai đoạn.

## 11. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Dùng SES cho chuỗi có xu hướng mạnh | Dự báo phẳng, trễ theo xu hướng | Thử Holt hoặc damped trend |
| Chọn mùa vụ nhân khi target có số 0/âm | Mô hình không phù hợp | Xem additive hoặc biến đổi có ý nghĩa |
| Sai seasonal period | Không bắt được chu kỳ | Chọn m theo tần suất và nghiệp vụ |
| Sai phân quá nhiều | Mất cấu trúc, tăng nhiễu | Chọn d/D tối thiểu cần thiết |
| Nghĩ MA(q) là rolling mean của y | Hiểu sai thành phần ARIMA | MA dùng các sai số quá khứ |
| Chọn p,d,q chỉ theo AIC | Có thể kém trên tương lai | Kiểm tra residual và validation |
| Dùng exog tương lai chưa biết | Dự báo không thể triển khai | Dự báo exog hoặc dùng kịch bản |
| Dùng giá trị thực tế của exog trong test | Leakage, metric lạc quan | Dùng phiên bản exog có sẵn tại forecast origin |
| Diễn giải hệ số exog là nhân quả | Kết luận quá mức | Dùng thiết kế/phương pháp nhân quả |
| Chỉ đánh giá một mốc | Không biết độ ổn định | Rolling-origin evaluation |

## 12. Bài tập tự luyện

**Bài 1 — Chọn exponential smoothing.** Một chuỗi doanh thu ổn định quanh mức trung bình, không có xu hướng và mùa vụ rõ. Nên thử mô hình nào? Vì sao?

**Bài 2 — Holt.** Một chuỗi có xu hướng tăng đều nhưng không có mùa vụ. Thành phần nào được thêm vào SES?

**Bài 3 — Damped trend.** Vì sao damped trend có thể hợp lý hơn Holt tuyến tính khi dự báo rất xa?

**Bài 4 — Holt-Winters.** Dữ liệu tháng có mùa vụ năm với biên độ gần như cố định. Nên thử seasonal additive hay multiplicative?

**Bài 5 — ARIMA.** Giải thích ý nghĩa p=2, d=1, q=1 trong ARIMA(2,1,1).

**Bài 6 — Sai phân mùa vụ.** Với dữ liệu tháng có chu kỳ năm, viết công thức sai phân mùa vụ và cho biết m.

**Bài 7 — Biến ngoại sinh.** Lịch khuyến mãi đã được phê duyệt cho ba tháng tới. Vì sao có thể dùng lịch này làm exog khi dự báo?

**Bài 8 — Leakage.** Một mô hình SARIMAX dùng nhiệt độ thực tế của ngày mai để dự báo doanh thu ngày mai. Vấn đề là gì? Nên thay bằng gì?

**Bài 9 — Residual.** Phần dư SARIMAX còn tự tương quan rõ ở lag 12. Điều này gợi ý điều gì?

**Bài 10 — So sánh mô hình.** SARIMAX có MAE test thấp hơn ETS nhưng dùng biến thời tiết chỉ có dự báo kém tin cậy. Bạn sẽ đánh giá khả năng triển khai ra sao?

<details>
<summary>Gợi ý đáp án — mở sau khi tự giải</summary>

1. Simple Exponential Smoothing vì chuỗi chủ yếu dao động quanh một mức, không cần thành phần trend hoặc seasonality.
2. Thêm thành phần trend với level và slope, dùng Holt.
3. Damped trend làm ảnh hưởng xu hướng giảm dần theo horizon, tránh ngoại suy tuyến tính quá xa.
4. Seasonal additive vì biên độ mùa vụ gần như không đổi theo mức chuỗi.
5. p=2 dùng hai lag của chuỗi đã sai phân; d=1 sai phân một lần; q=1 dùng một lag của sai số.
6. \(\Delta_{12}y_t=y_t-y_{t-12}\), m=12.
7. Lịch đã biết tại forecast origin nên có thể cung cấp giá trị exog tương lai đúng thời điểm.
8. Nhiệt độ thực tế ngày mai chưa có khi dự báo được phát hành, nên gây leakage. Dùng dự báo thời tiết có sẵn tại thời điểm đó hoặc kịch bản.
9. Có thể còn cấu trúc mùa vụ năm chưa được mô hình hóa đầy đủ; xem ACF residual, seasonal order và validation.
10. Đánh giá sai số của chính pipeline dự báo thời tiết + SARIMAX, hoặc chạy kịch bản độ lệch exog; so sánh với ETS và baseline không exog. Không giả định exog tương lai sẽ chính xác như dữ liệu thực tế.

</details>

## 13. Tổng kết

Exponential smoothing mô hình hóa trực tiếp level, trend và seasonality bằng các trạng thái được cập nhật theo trọng số giảm dần. SES phù hợp với mức ổn định; Holt thêm xu hướng; damped trend làm dịu ngoại suy; Holt-Winters thêm mùa vụ cộng hoặc nhân.

ARIMA(p,d,q) mô tả tự tương quan thông qua phần AR, sai phân và MA của sai số. SARIMA bổ sung cấu trúc mùa vụ. Việc chọn bậc cần kết hợp hiểu biết chuỗi, ACF/PACF, AIC/BIC, kiểm tra phần dư và validation theo thời gian.

Biến ngoại sinh giúp mô hình sử dụng thông tin bên ngoài, nhưng giá trị của chúng phải có sẵn hoặc được dự báo tại forecast origin. SARIMAX cần exog tương lai khi dự báo; dùng giá trị thực tế chưa biết sẽ gây leakage. Hệ số exog thể hiện quan hệ có điều kiện, không tự chứng minh nhân quả.

Hãy so sánh ETS, ARIMA/SARIMAX với baseline trên cùng giai đoạn và horizon, kiểm tra phần dư, đánh giá khoảng dự báo và phân tích sai số theo thời gian. Mô hình tốt là mô hình vừa dự báo ổn định trên dữ liệu tương lai vừa có đầu vào thực sự sẵn có khi triển khai.
