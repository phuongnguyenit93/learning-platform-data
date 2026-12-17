# Hồi quy với biến lịch, lag và yếu tố ngoại sinh đã biết

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Diễn đạt bài toán **dự báo có giám sát** dưới dạng hồi quy, phân biệt **đại lượng cần dự báo**, **thời điểm phát hành dự báo (forecast origin)**, **horizon**, **tần suất dữ liệu** và **cửa sổ dữ liệu thật sự khả dụng**.
2. Tạo biến **lịch** (thứ, cuối tuần, ngày nghỉ, mùa vụ, kỳ tài chính), **lag** của mục tiêu và **yếu tố ngoại sinh được biết trước**; xác định biến nào có thể dùng cho dự báo tương lai mà không rò rỉ thông tin.
3. Xây ma trận thiết kế hồi quy, hiểu ý nghĩa hệ số, xu hướng, seasonal effects, tác động của độ trễ, tương tác và khả năng đa cộng tuyến.
4. Phân biệt **dự báo một bước dùng giá trị thực quá khứ đã biết** với **dự báo nhiều bước bằng đệ quy hoặc mô hình direct**, tránh dùng doanh số thực trong khoảng cần dự báo.
5. Thiết kế **train/validation/test theo thời gian**, rolling-origin backtesting và so sánh với **seasonal naïve baseline** thay vì chia train/test ngẫu nhiên.
6. Đánh giá MAE, RMSE, WAPE, bias, chất lượng theo weekday/horizon, đồng thời hiểu giới hạn của prediction intervals và point forecasts.
7. Viết mã **Python/pandas/scikit-learn** hoặc **base R** để tái tạo dữ liệu giả định, tạo calendar/lag features, dự báo đệ quy và kiểm tra bằng assertions.
8. Đề xuất phương án đưa kết quả vào vận hành: lịch khuyến mại versioned, dữ liệu đến muộn, scenario planning, thay đổi chế độ nhu cầu và cảnh báo khi ngoại sinh tương lai **không thực sự được biết**.

Đây là bài thuộc chương **Dự báo** của dịch vụ **DATA_ANALYTICS**. Phạm vi dịch vụ là chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. Ở bài này, trọng tâm là **dự báo bằng hồi quy với thông tin có thể biết hợp lệ tại thời điểm ra quyết định**, không phải chỉ đạt sai số nhỏ trên dữ liệu lịch sử.

> **Câu hỏi kinh doanh:** “Tuần tới cần chuẩn bị bao nhiêu nhân lực/công suất cho đơn hàng mỗi ngày? Chúng ta đã biết thứ trong tuần và lịch khuyến mại đã phê duyệt; doanh số gần đây có ảnh hưởng. Làm sao xây forecast mà không dùng thông tin tương lai chưa xảy ra?”

**Lưu ý:** Tất cả mã cửa hàng, lịch chiến dịch và số lượng đơn trong bài là **dữ liệu mô phỏng phục vụ học tập**, không phải số liệu doanh nghiệp thật hoặc ngày nghỉ lễ chính thức. Không có bộ dữ liệu thực hành bắt buộc khác được cung cấp. Mọi **tình huống độc lập** sẽ được ghi rõ để không cộng nhầm vào bộ số chính.

## 1. Hồi quy chuỗi thời gian dự báo điều gì?

### 1.1. Hồi quy dự báo, không chỉ tìm tương quan

Trong hồi quy thông thường, ta có thể viết:

\[
y_t=\beta_0+\beta^\top x_t+\varepsilon_t.
\]

Với forecasting, chỉ số \(t\) và **thời điểm được phép biết \(x_t\)** là yếu tố bắt buộc. Ví dụ hồi quy cho số đơn hoàn tất mỗi ngày:

\[
\begin{aligned}
y_t={}&\beta_0+\beta_1 y_{t-1}
+\beta_7 y_{t-7}
+\gamma^\top C_t\\
&+\theta P_t+\eta E_t+\delta t+\varepsilon_t,
\end{aligned}
\]

trong đó:

- \(y_t\): số đơn hợp lệ ngày \(t\), **chưa biết trước khi ngày đó kết thúc**.
- \(y_{t-1}\): số đơn ngày trước, dùng được **nếu dữ liệu đã chốt khi phát hành dự báo**.
- \(y_{t-7}\): số đơn cùng thứ tuần trước.
- \(C_t\): biến lịch biết trước như thứ trong tuần.
- \(P_t\): khuyến mại **đã lên lịch và được biết tại forecast origin**.
- \(E_t\): sự kiện vận hành có lịch được xác nhận trước.
- \(t\): thứ tự ngày từ một mốc cố định, phản ánh khuynh hướng tuyến tính nếu mô hình thật sự phù hợp.
- \(\varepsilon_t\): phần sai lệch không giải thích được.

Đây là **hồi quy có biến trễ và biến ngoại sinh**, có thể được gọi là một mô hình hồi quy động. Nó không tự là mô hình nhân quả: hệ số \(\theta\) của khuyến mại **không chứng minh** khuyến mại gây tăng đơn khi lịch khuyến mại có thể được chọn đúng những ngày vốn đã có nhu cầu cao.

### 1.2. Forecast origin quan trọng hơn tên thuật toán

Giả sử ngày **Chủ nhật 26/04/2026**, sau khi dữ liệu ngày đã chốt, nhóm Operations cần dự báo cho **thứ Hai 27/04 đến Chủ nhật 03/05/2026**:

| Thuộc tính | Quy ước ví dụ |
| --- | --- |
| **Target** | Số đơn hoàn tất trong một local calendar day |
| **Đơn vị** | Đơn/ngày, count không âm |
| **Store** | STORE-FORECAST-01 (giả định) |
| **Timezone** | Asia/Ho_Chi_Minh, trong kỳ không có DST |
| **Cadence** | Mỗi ngày lịch liên tiếp, gồm cả thứ Bảy/Chủ nhật |
| **Forecast origin** | Hết ngày 26/04/2026, data watermark đã qua ngày đó |
| **Horizon** | 7 ngày, 27/04–03/05/2026 |
| **Target availability** | Có dữ liệu thực đến hết 26/04, không có actual sau origin |
| **Future exog available** | Calendar, promo plan, event schedule đã phê duyệt **as-of origin** |
| **Unknown future inputs** | Doanh số/nhu cầu thực sắp tới, thời tiết thực sau origin, chi phí quảng cáo thực nếu chưa khóa |

Nếu forecast phát hành **lúc 08:00 ngày 26/04** trước khi ngày 26/04 kết thúc, \(y_{26/04}\) **chưa có đầy đủ**: không được gọi 26/04 là lag1 hợp lệ khi dự báo 27/04, trừ khi mô hình dùng **nowcast có xác nhận và cảnh báo riêng**.

### 1.3. Một ngày lịch là một đơn vị quan sát, không phải một giao dịch

| Grain | Ví dụ | Cần làm trước khi dự báo |
| --- | --- | --- |
| One order event | Một order_id và timestamp | Dedupe, chọn event status, gắn local date |
| Store × day | Tổng completed orders theo một ngày | Expected daily grid, completeness, count |
| Store × day × channel | Website vs cửa hàng vật lý | Lịch mở cửa, product scope theo channel |
| Store × week | Tổng orders theo tuần | Weekly calendar version và số ngày đủ dữ liệu |

Trong bài, mô hình chạy trên **một store × một ngày lịch**. Nếu có nguồn event chỉ ghi dòng khi phát sinh đơn, **không có row vào ngày \(t\)** chưa chắc là zero; phải xác nhận nguồn đã đầy đủ và có bảng lịch gốc.

## 2. Ba họ biến đầu vào và điều kiện sử dụng

### 2.1. Biến lịch — có thể dựng cho tương lai

| Feature | Giá trị ví dụ | Có biết trước 7 ngày? | Điều kiện |
| --- | --- | --- | --- |
| **day_of_week** | 0=Thứ Hai, ..., 6=Chủ nhật | **Có** | Tính từ ngày đúng timezone |
| **is_weekend** | 0/1 | **Có** | Chốt định nghĩa cuối tuần thị trường |
| **month / quarter** | 4 hoặc Q2 | **Có** | Calendar vs fiscal |
| **day_of_month** | 27–3 | **Có** | Cân nhắc seasonality/payday |
| **day_of_year / sin-cos cycle** | Biến chu kỳ | **Có** | Không suy mùa vụ khi chưa đủ lịch sử |
| **holiday_flag** | Theo lịch đã xác nhận | **Có điều kiện** | Site/market calendar version, sự kiện nghỉ không đột xuất |
| **planned_open_hours** | 8h/ngày | **Có điều kiện** | Lịch dự kiến đã khóa, không phải actual hours |
| **special_event_plan** | 0/1 | **Có nếu lịch đã duyệt** | Chụp snapshot theo origin |

Không dùng mù quáng **date.is_weekend** để biểu diễn mọi hoạt động. Một website bán 24/7 và một warehouse nghỉ Chủ nhật có calendars khác nhau. Nếu dùng fiscal 4-4-5, tuần cuối năm hoặc tháng 5 tuần phải theo **fiscal calendar chính thức**.

### 2.2. Lag features — chỉ hợp lệ khi actual ở thời điểm đó đã có

\[
\mathrm{lag}_k(t)=y_{t-k}.
\]

Ví dụ dự báo 27/04:

- **lag1:** actual 26/04, nếu đã chốt.
- **lag7:** actual 20/04, nếu đã chốt.

Nhưng khi **cùng lúc phát hành forecast 7 ngày**, dự báo 28/04 cần \(y_{27/04}\) cho lag1, mà actual 27/04 **chưa xảy ra**. Phải dùng **prediction của 27/04**, hoặc chọn thiết kế **direct multi-horizon** không cần giá trị tương lai chưa biết.

Các biến khác:

- **lag2, lag14, lag28** nếu có dữ liệu đủ dài và câu hỏi phù hợp.
- **Trailing mean 7 ngày:** \((y_{t-1}+\dots+y_{t-7})/7\), tuyệt đối **không dùng \(y_t\)**.
- **Trailing std/median:** độ biến động nhu cầu đã biết, cảnh báo thiếu data.
- **Lag theo business day** khác **lag 7 calendar days**: cần ghi rõ “cách một ngày vận hành” hay “cùng thứ tuần trước”.

Lag dài hơn làm mất nhiều hàng đầu do không có quá khứ; **không tự fill lag đầu chuỗi bằng 0** nếu đó không phải zero thật.

### 2.3. Yếu tố ngoại sinh “đã biết” là biết tại forecast origin

**Future-known exogenous covariate** là biến có giá trị tương lai đã được xác nhận **trước khi phát hành dự báo**, không phải giá trị mà ta đọc được trong database **sau khi tương lai đã diễn ra**.

| Biến | Có thể future-known? | Cảnh báo |
| --- | --- | --- |
| **Ngày trong tuần/holiday theo lịch công bố** | Có | Lịch có thể đổi; phải dùng version as-of |
| **Promo đã phê duyệt, lịch chạy cố định** | Có điều kiện | Kế hoạch thay đổi sát giờ cần scenario/reforecast |
| **Giá hợp đồng được khóa trước** | Có điều kiện | Giá thực, coupon ad hoc có thể khác |
| **Giờ mở dự kiến** | Có điều kiện | Outage gây actual open hours khác |
| **Marketing budget đã cam kết** | Có điều kiện | Budget plan khác **spend thực tế** |
| **Weather forecast tại origin** | Là **dự báo của exog**, không phải actual | Cần lưu weather forecast vintage; uncertainty chồng lên nhau |
| **Nhiệt độ thực ngày mai** | **Không** | Sử dụng realized weather tương lai là leakage |
| **Doanh số/traffic thực ngày mai** | **Không** | Nếu lấy trực tiếp là dùng chính outcome tương lai |
| **Đơn bị hủy sau ngày mai** | **Không** | Biến hậu nghiệm/post-outcome |
| **Campaign performance thực (clicks/conversions)** | **Không** | Chỉ biết sau campaign hoặc trong ngày |

Một trường có tên **planned_promo** vẫn có thể bị rò rỉ nếu trong warehouse nó được backfill theo **lịch thực tế sau khi chiến dịch đổi**. Cần **snapshot lịch được biết tại từng forecast origin**, không chỉ cột final plan.

### 2.4. Feature availability matrix

Đối với forecast phát hành cuối 26/04:

| Feature for day t | Dự báo 27/04 | Dự báo 28/04 | Dự báo 03/05 |
| --- | --- | --- | --- |
| Weekday của \(t\) | Có | Có | Có |
| Promo plan được duyệt cho \(t\) | Có nếu plan frozen | Có | Có |
| Special-event plan cho \(t\) | Có nếu frozen | Có | Có |
| \(y_{t-1}\) actual | **26/04 có** | **27/04 chưa có** | **02/05 chưa có** |
| \(y_{t-7}\) actual | **20/04 có** | **21/04 có** | **26/04 có** |
| Actual thời tiết ngày \(t\) | Chưa | Chưa | Chưa |

Điểm khác biệt: với horizon 7, **lag7 vẫn là actual cho cả tuần dự báo đầu tiên** (vì t−7 nằm trong lịch sử), nhưng **lag1 từ ngày thứ hai trở đi phải dùng giá trị dự báo**. Đến horizon 8, cả lag7 cũng có thể trở thành prediction.

## 3. Hồi quy động: công thức, hệ số và diễn giải

### 3.1. Ma trận thiết kế với weekday dummies

Chọn **Thứ Hai làm mức tham chiếu**:

\[
C_t=(I_{Tue},I_{Wed},I_{Thu},I_{Fri},I_{Sat},I_{Sun}).
\]

Mô hình tuyến tính:

\[
\begin{aligned}
\widehat y_t={}&\widehat\beta_0
+\widehat\phi_1 y_{t-1}
+\widehat\phi_7 y_{t-7}\\
&+\sum_{d=Tue}^{Sun}
\widehat\gamma_d I(d_t=d)
+\widehat\theta P_t
+\widehat\eta E_t
+\widehat\delta t.
\end{aligned}
\]

Nếu có intercept, chỉ dùng **6 weekday dummies** (một baseline) hoặc dùng 7 dummies **không intercept**. Đưa cả intercept và 7 dummies vào OLS làm **perfect multicollinearity** (dummy-variable trap).

Mỗi \(\gamma_d\) mô tả **chênh lệch có điều kiện** so với thứ Hai, giữ nguyên các biến khác. Nhưng weekday seasonality có thể **phi tuyến hoặc thay đổi theo mùa**; dummies là một lựa chọn cơ bản, không là chân lý.

### 3.2. Lags không giống external exog

Lag \(y_{t-1}\) là **biến nội sinh trễ của chính target**, không phải nguyên nhân ngoại sinh độc lập. Hệ số lớn không chứng minh “hôm qua tạo ra hôm nay”: nó có thể phản ánh autocorrelation, xu hướng, tâm lý mua hàng hoặc các nguyên nhân chưa đo được.

**Điểm kỹ thuật:** OLS với lagged dependent variable có thể gặp sai lệch do errors serially correlated, measurement error hoặc các đặc điểm mô hình; inference thông thường theo iid errors không tự hợp lệ. Trong bài, mục tiêu là **dự báo ngoài mẫu**, ưu tiên backtesting hơn việc đọc p-value như bằng chứng nhân quả.

### 3.3. Trend và tính ổn định

Biến \(t=0,1,2,\ldots\) có thể đại diện xu hướng dài hạn nhưng **ngoại suy tuyến tính vô hạn thường không thực tế**. Nếu nhu cầu đã bão hòa, có capacity ceiling hoặc thay đổi chế độ, trend OLS có thể dự báo vượt giới hạn.

Một số lựa chọn khi dữ liệu đủ:

- Trend **piecewise**, splines hoặc regime indicators với thời điểm break đã biết.
- Log link/Poisson/negative binomial cho counts nếu phù hợp; đánh giá overdispersion.
- Ridge/regularization khi lags/calendar/features tương quan cao.
- Interactions promo × weekend, holiday × store nếu có đủ quan sát.
- Model riêng từng channel/store hoặc hierarchical pooling.

Không tự tăng độ phức tạp vì RMSE trên train giảm; chỉ chọn bằng **time-aware validation**.

### 3.4. Hệ số promo không tự là incremental lift

Trong dữ liệu quan sát, promotions thường được chọn cho ngày nhu cầu dự kiến cao, hoặc Sales tăng ưu đãi khi nhu cầu yếu. Vì vậy \(\widehat\theta\) của promo trong hồi quy có thể chứa **selection bias** và ảnh hưởng của yếu tố chưa quan sát.

Nếu cần biết **promotion gây tăng bao nhiêu đơn**, thiết kế thử nghiệm randomization/holdout hoặc causal design thích hợp. Nếu chỉ cần **forecast có điều kiện theo lịch promo đã phê duyệt**, hệ số tương quan có thể vẫn hữu ích nếu mối liên hệ ổn định và không leakage.

## 4. Tính tay một ví dụ đệ quy trước khi lập trình

### 4.1. Mô hình minh họa có hệ số cố định

**Tình huống độc lập để tập tính tay, không phải hệ số ước lượng từ fixture Python/R bên dưới.**

Giả sử mô hình đã được chốt:

\[
\widehat y_t=12+0{,}6\,y_{t-1}
+0{,}2\,y_{t-7}
+5I_{\mathrm{Sat},t}
-6I_{\mathrm{Sun},t}
+4P_t.
\]

Cần dự báo đồng thời hai ngày **thứ Hai và thứ Ba**. Cuối Chủ nhật trước forecast origin:

- Số đơn Chủ nhật vừa chốt: **60**.
- Số đơn thứ Hai tuần trước: **50**.
- Số đơn thứ Ba tuần trước: **48**.
- Thứ Hai tới có promo đã duyệt: \(P_{\mathrm{Mon}}=1\).
- Thứ Ba tới không promo: \(P_{\mathrm{Tue}}=0\).
- Cả hai ngày không phải thứ Bảy/Chủ nhật.

### 4.2. Dự báo thứ Hai — tất cả lags là actual đã biết

\[
\widehat y_{\mathrm{Mon}}
=12+0{,}6(60)+0{,}2(50)+4(1)
=\boxed{62\text{ đơn}}.
\]

### 4.3. Dự báo thứ Ba — lag1 phải là dự báo thứ Hai

\[
\begin{aligned}
\widehat y_{\mathrm{Tue}}
&=12+0{,}6\,\widehat y_{\mathrm{Mon}}
+0{,}2\,y_{\mathrm{Tue,lastweek}}\\
&=12+0{,}6(62)+0{,}2(48)\\
&=\boxed{58{,}8\text{ đơn kỳ vọng}}.
\end{aligned}
\]

**Không nhập actual thứ Hai sắp tới cho bước thứ Ba**, vì vào Chủ nhật actual đó chưa có. Nếu sau khi thứ Hai kết thúc hệ thống phát hành **forecast mới cho thứ Ba**, khi đó **actual thứ Hai đã chốt** có thể thay \(\widehat y_{\mathrm{Mon}}\); đó là **một forecast origin khác**.

Số 58,8 là **point prediction trên count scale**, chưa phải đơn hàng thực. Có thể làm tròn **khi trình bày hoặc lập kế hoạch nhân sự** theo rule nghiệp vụ; giữ giá trị liên tục trong các bước recursive giúp tránh tích lũy lỗi làm tròn sớm.

### 4.4. Kịch bản không khuyến mại

Giữ nguyên các biến khác nhưng giả định **thứ Hai không có promo**:

\[
\widehat y_{\mathrm{Mon,no\ promo}}
=12+0{,}6(60)+0{,}2(50)
=\boxed{58}.
\]

Thứ Ba khi không promo cả hai ngày:

\[
\widehat y_{\mathrm{Tue,no\ promo}}
=12+0{,}6(58)+0{,}2(48)
=\boxed{56{,}4}.
\]

Chênh forecast ở thứ Hai là **+4 đơn**, ở thứ Ba là **+2,4 đơn** do lag carryover trong mô hình. **Đây là chênh lệch kịch bản có điều kiện theo mô hình**, không phải A/B test, không được gọi là causal incremental sales. Nếu lịch promo thay đổi, forecast cần ghi **scenario/vintage** tương ứng.

## 5. Một bước, nhiều bước đệ quy và direct forecasting

### 5.1. One-step-ahead conditional forecast

Nếu mỗi sáng sau khi dữ liệu ngày trước đã chốt, ta dự báo ngày kế tiếp:

\[
\widehat y_{t|t-1}
=f(y_{t-1},y_{t-7},C_t,P_t,E_t).
\]

Trong đánh giá lịch sử, dùng \(y_{t-1}\) **thực** ở mỗi ngày là hợp lệ **nếu giả lập đúng việc nó đã được biết trước lúc dự báo ngày \(t\)**. Đây là **one-step rolling forecast**, không phải forecast đồng thời cả tuần.

### 5.2. Recursive forecast cho H ngày từ cùng một origin

Nếu phát hành ngày \(T\) forecast cho \(T+1,\ldots,T+H\):

\[
\widehat y_{T+h\mid T}
=f(\widetilde y_{T+h-1},\widetilde y_{T+h-7},
 C_{T+h},P_{T+h},E_{T+h}),
\]

với:

\[
\widetilde y_s=
\begin{cases}
y_s,&s\le T\text{ và đã chốt tại origin},\\
\widehat y_{s\mid T},&s>T.
\end{cases}
\]

Từ ngày 2 của horizon, **lag1** thường phải dùng prediction. Nếu horizon vượt 7 ngày, **lag7** cũng có thể phải dùng prediction. Điểm yếu là **error propagation**: một sai số ngày đầu có thể lan sang các ngày sau.

### 5.3. Direct multi-horizon regression

Một cách khác là huấn luyện **một mô hình cho mỗi horizon**:

\[
\widehat y_{T+h\mid T}
=f_h(y_T,y_{T-6},C_{T+h},P_{T+h},E_{T+h}).
\]

Ở đây mọi lags đều phải tính **tương đối với forecast origin \(T\)**, không tự dùng \(y_{T+h-1}\) chưa có. Có thể thêm trailing window kết thúc tại \(T\), day-of-week của target \(T+h\) và lịch campaign future.

| Khía cạnh | Recursive | Direct horizon-specific |
| --- | --- | --- |
| Số mô hình | Thường 1 | Thường H mô hình hoặc mô hình có horizon feature |
| Training target | \(y_t\) một bước | \(y_{T+h}\) cho từng origin/h |
| Future lags | Dùng dự báo trước đó | Chỉ dùng history tính tại origin |
| Error propagation | Có | Không qua recursive lags, nhưng mỗi model có lỗi riêng |
| Nhu cầu dữ liệu | Thường ít hơn | Nhiều hơn theo horizon |
| Rủi ro leakage | Dùng actual trong horizon | Dùng nhầm lags tương đối với target thay vì origin |

**Không có lựa chọn luôn tốt nhất**. Chọn qua backtesting ở **đúng horizon và đúng lịch phát hành**.

### 5.4. Một sai lầm backtest đặc biệt phổ biến

Giả sử cuối ngày Chủ nhật phát hành forecast **7 ngày tiếp theo** nhưng khi đánh giá, lập bảng lịch sử có cột lag1 = actual ngày trước cho **mọi ngày trong tuần tương lai**. Khi tính prediction cho thứ Sáu, mô hình đang dùng **actual thứ Năm** (chưa có tại origin), khiến score quá tốt.

Đó là **teacher forcing/oracle future-lag leakage** nếu đánh giá như forecast 7 ngày phát hành cùng lúc. Kết quả này có thể hợp lệ cho **daily one-step reforecast** nhưng **không hợp lệ** cho kế hoạch staffing 7 ngày được chốt từ Chủ nhật.

## 6. Thiết kế bộ dữ liệu giả định có thể tái tạo

### 6.1. Thời gian và chính sách giả định

Ta tạo một chuỗi **119 ngày lịch liên tiếp**, gồm:

- **112 ngày có target thực giả định** từ **thứ Hai 05/01/2026** đến **Chủ nhật 26/04/2026** (ngày index \(t=0,\ldots,111\)).
- **7 ngày tương lai** từ **thứ Hai 27/04/2026** đến **Chủ nhật 03/05/2026** (\(t=112,\ldots,118\)): **không có actual y**.
- Cửa hàng giả định nhận đơn **7 ngày/tuần**, bao gồm thứ Bảy/Chủ nhật; các ngày đó có hệ số nhu cầu thấp hơn, **không phải ngày đóng cửa**.
- Dữ liệu được tạo trong ngày địa phương **Asia/Ho_Chi_Minh**; ở ví dụ không dùng ngày nghỉ lễ chính thức.
- **Promo plan**: trong 112 ngày lịch sử, chiến dịch diễn ra hai ngày liên tiếp ở các index \(t\equiv14,15\pmod{28}\). **Bổ sung một đợt promo ngoại lệ tại t=112 và t=113** (27–28/04), được giả định **đã phê duyệt trước origin t=112**; đợt này không thuộc chu kỳ 28 ngày. Mọi lịch cần phiên bản được biết **trước origin tương ứng**.
- **Special event plan**: ngày \(t\in\{25,53,81,109,115\}\), lịch giả định đã được biết trước. Đây là **sự kiện kinh doanh nội bộ**, không phải tuyên bố có kỳ nghỉ chính thức vào những ngày đó.
- **Deterministic noise** để mã Python/R dựng ra cùng count, không phụ thuộc seed hay nguồn ngoài.

| Phân đoạn | Index t | Ngày | Dùng cho |
| --- | --- | --- | --- |
| **Training ban đầu** | 0–69, lags hợp lệ từ t=7 | 05/01–15/03 | Huấn luyện model đầu |
| **Validation** | 70–90 | 16/03–05/04 | Ba đợt backtest 7 ngày |
| **Holdout test** | 91–111 | 06/04–26/04 | Ba đợt backtest 7 ngày |
| **Future operational** | 112–118 | 27/04–03/05 | Forecast 7 ngày chưa có actual |

**Lịch chia được xác định trước khi nhìn kết quả mô hình**, không điều chỉnh để score đẹp. Validation/test không bị xáo trộn.

### 6.2. Công thức tạo ground truth mô phỏng

Trong fixture này, dùng một công thức nhân tạo để tạo **observed y** (không coi là mô tả thực tế):

\[
\begin{aligned}
z_t={}&18+0{,}42\,y_{t-1}
+0{,}18\,y_{t-7}
+1{,}5 I_{\mathrm{Fri},t}\\
&-7I_{\mathrm{Sat},t}
-10I_{\mathrm{Sun},t}
+9P_t+4E_t+0{,}03t+u_t,
\end{aligned}
\]

\[
u_t=((11t)\bmod9)-4,\qquad
y_t=\max(0,\lfloor z_t+0{,}5\rfloor).
\]

Tại những ngày đầu chưa có lag, đặt **giá trị khởi tạo \(45\)** cho lag1/lag7 chưa tồn tại. Trong code, điều kiện khởi tạo chỉ để dựng **dữ liệu mô phỏng**, **không** là chiến lược điền lags trong training model.

Vì quy tắc noise và rounding được ghi rõ, **Python và R có thể dựng cùng 112 counts**. Model fit sẽ không biết hệ số thật; nó chỉ thấy lịch sử y và các features, phải ước lượng bằng train window.

### 6.3. Kiểm tra vài ngày đầu bằng tay

Với \(t=0\), thứ Hai, promo=0, special=0, hai lags tạm khởi tạo bằng 45, \(u_0=-4\):

\[
z_0=18+0{,}42(45)+0{,}18(45)-4=41,
\quad \boxed{y_0=41}.
\]

Từ quy tắc trên, 8 counts đầu tiên dự kiến:

| t | Thứ | Giả định y |
| ---: | --- | ---: |
| 0 | Hai | **41** |
| 1 | Ba | **41** |
| 2 | Tư | **43** |
| 3 | Năm | **46** |
| 4 | Sáu | **51** |
| 5 | Bảy | **38** |
| 6 | Chủ nhật | **31** |
| 7 | Hai | **40** |

Ở \(t=7\), lag1 là \(y_6=31\), lag7 là \(y_0=41\), minh họa lý do phải **shift theo thời gian đúng**. Không dùng lags giả tạo 45 của bảy ngày đầu làm feature để fit hồi quy; sau khi shift sẽ loại các hàng thiếu lag7 ở \(t<7\).

### 6.4. Những gì được biết ở origin 112

Vào hết ngày \(t=111\), cả **119 ngày lịch và kế hoạch promo/special** được giả định là biết trong bảng calendar versioned. Nhưng chỉ **112 ngày y**, từ \(t=0\) đến \(t=111\), được phép dùng làm **actual history**.

Trong tương lai:

- Promo tại **t=112 và 113**.
- Sự kiện đã lên lịch tại **t=115**.
- Weekday của từng ngày đều tính được.
- y của 112–118 **không có trong nguồn**, không được xem khi lập recursive features.

Không tuyên bố fixture phản ánh kết quả kinh tế thật. Mục đích là **thực hành logic forecast-vintage và kỹ thuật đánh giá tránh leakage**.

## 7. Thực hành Python: tạo dữ liệu, calendar và lag

Đoạn mã dùng **Python 3, pandas, NumPy và scikit-learn**. Cần cài đặt các thư viện này trong môi trường học tập trước khi chạy; bài không thực hiện cài đặt hoặc truy cập nguồn bên ngoài. **Chạy các code blocks theo thứ tự trong cùng một Python session**. Kết quả mô phỏng là deterministic theo công thức, không lấy dữ liệu kinh doanh thật.

### 7.1. Sinh lịch 119 ngày — tương lai chưa có target

~~~python
import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression

N_HISTORY = 112
HORIZON = 7
N_CALENDAR = N_HISTORY + HORIZON
STORE_ID = "STORE-FORECAST-01"
BUSINESS_TZ = "Asia/Ho_Chi_Minh"
CALENDAR_VERSION = "DEMO-CALENDAR-v1"
PROMO_PLAN_VERSION = "DEMO-PROMO-PLAN-v1"

# Local calendar dates. UTC event timestamps would be
# converted to this business timezone BEFORE grouping.
calendar = pd.DataFrame({
    "date": pd.date_range(
        "2026-01-05", periods=N_CALENDAR, freq="D"
    ),
    "t": np.arange(N_CALENDAR, dtype=int),
})
calendar["store_id"] = STORE_ID
calendar["dow_mon0"] = calendar["date"].dt.dayofweek
calendar["promo_plan"] = (
    (
        calendar["t"].mod(28).isin([14, 15])
        | calendar["t"].isin([112, 113])
    ).astype(int)
)
calendar["special_event_plan"] = (
    calendar["t"].isin([25, 53, 81, 109, 115]).astype(int)
)

# Reference category is Monday (dow_mon0 = 0).
# Six weekday dummy columns + intercept, not seven.
for d in range(1, 7):
    calendar[f"dow_{d}"] = (
        calendar["dow_mon0"].eq(d).astype(int)
    )

assert len(calendar) == 119
assert calendar["t"].is_unique
assert calendar["date"].is_unique
assert calendar["date"].min() == pd.Timestamp("2026-01-05")
assert calendar["date"].max() == pd.Timestamp("2026-05-03")
assert calendar.loc[111, "date"] == pd.Timestamp("2026-04-26")
assert calendar.loc[112, "date"] == pd.Timestamp("2026-04-27")
assert calendar.loc[118, "date"] == pd.Timestamp("2026-05-03")
assert calendar.loc[112:118, "promo_plan"].tolist() == [
    1, 1, 0, 0, 0, 0, 0
]
assert calendar.loc[115, "special_event_plan"] == 1
print(calendar[[
    "date", "t", "dow_mon0",
    "promo_plan", "special_event_plan"
]].tail(12).to_string(index=False))
~~~

**Vì sao có thể tạo calendar cho tương lai?** Ngày và thứ là yếu tố lịch có thể tính toán. Trong fixture, promo và special events là **kế hoạch đã phê duyệt trước origin**, nên được phép dùng. Trong production, phải lưu **phiên bản plan tồn tại tại từng origin**, không lấy kế hoạch đã được chỉnh sửa sau đó.

### 7.2. Tạo 112 giá trị y mô phỏng

~~~python
observed_y = []
for t in range(N_HISTORY):
    prev1 = 45 if t == 0 else observed_y[t - 1]
    prev7 = 45 if t < 7 else observed_y[t - 7]
    row = calendar.iloc[t]
    dow = int(row["dow_mon0"])

    deterministic_noise = (11 * t) % 9 - 4
    raw = (
        18
        + 0.42 * prev1
        + 0.18 * prev7
        + 1.5 * (dow == 4)
        - 7.0 * (dow == 5)
        - 10.0 * (dow == 6)
        + 9.0 * int(row["promo_plan"])
        + 4.0 * int(row["special_event_plan"])
        + 0.03 * t
        + deterministic_noise
    )
    actual = int(max(0, np.floor(raw + 0.5)))
    observed_y.append(actual)

observed_y = np.asarray(observed_y, dtype=int)
assert len(observed_y) == 112
assert observed_y[:8].tolist() == [
    41, 41, 43, 46, 51, 38, 31, 40
]
assert (observed_y >= 0).all()
print("8 ngày đầu:", observed_y[:8].tolist())
print("Tổng 112 ngày lịch sử:", int(observed_y.sum()))
~~~

**Không sinh y cho t=112–118.** Tại forecast origin, các ngày đó không có actual. Chúng ta chỉ tạo calendar/plan cho tương lai.

### 7.3. Shift target một chiều về quá khứ

~~~python
hist = calendar.iloc[:N_HISTORY].copy()
hist["y"] = observed_y
hist["lag1"] = hist["y"].shift(1)
hist["lag7"] = hist["y"].shift(7)

FEATURES = [
    "lag1", "lag7",
    "promo_plan", "special_event_plan", "t",
] + [f"dow_{d}" for d in range(1, 7)]

assert hist.loc[7, "lag1"] == hist.loc[6, "y"] == 31
assert hist.loc[7, "lag7"] == hist.loc[0, "y"] == 41
assert hist.loc[:6, "lag7"].isna().all()
assert hist.loc[7:, FEATURES].notna().all().all()

# Never train using fabricated lag values for t<7.
train_rows = hist.loc[
    (hist["t"] >= 7) & (hist["t"] < 70)
].copy()
val_rows = hist.loc[
    (hist["t"] >= 70) & (hist["t"] < 91)
].copy()
test_rows = hist.loc[
    (hist["t"] >= 91) & (hist["t"] < 112)
].copy()

assert len(train_rows) == 63
assert len(val_rows) == 21
assert len(test_rows) == 21
assert train_rows["t"].min() == 7
assert train_rows["t"].max() == 69
assert val_rows["t"].tolist() == list(range(70, 91))
assert test_rows["t"].tolist() == list(range(91, 112))
assert set(train_rows["t"]).isdisjoint(val_rows["t"])
assert set(val_rows["t"]).isdisjoint(test_rows["t"])

print(hist[[
    "date", "y", "lag1", "lag7",
    "promo_plan", "special_event_plan"
]].head(10).to_string(index=False))
~~~

**Khi nào shift là hợp lệ?** Việc tính cột lag1/lag7 từ actual toàn bộ **112 ngày lịch sử** không phải leakage nếu chỉ dùng các giá trị \(y_{t-k}\) **đã có tại origin tương ứng** cho từng dự báo **một bước**. Nhưng khi đánh giá forecast **7 ngày một lần**, cần xây feature đệ quy riêng, không dự đoán cả 7 ngày bằng các lag có actual của chính 7 ngày tương lai.

### 7.4. Tập train/validation/test cho 7-day horizon

Ta quy định:

| Phần | Origins (index t) | Target windows | Vai trò |
| --- | --- | --- | --- |
| **Initial train** | dùng dữ liệu \(t<70\) | Hàng có lags: 7–69 | Fit model |
| **Validation** | **70, 77, 84** | 70–76, 77–83, 84–90 | Chọn model/features trên ba forecast 7 ngày |
| **Pre-test refit** | dùng dữ liệu \(t<91\) | Hàng 7–90 | Refit sau khi chốt lựa chọn |
| **Test** | **91, 98, 105** | 91–97, 98–104, 105–111 | Holdout đánh giá mô hình |
| **Operational refit** | dùng dữ liệu \(t<112\) | Hàng 7–111 | Forecast 112–118 |

Tại origin 77, dữ liệu actual đến hết \(t=76\) đã sẵn có **nếu** báo cáo phát hành hằng tuần sau khi nguồn đủ. Model validation ban đầu vẫn giữ coefficients train \(t<70\); chỉ **cập nhật lags có thật trước origin**, không sử dụng actual trong cửa sổ forecast tiếp theo.

Nếu hệ thống dữ liệu có lag 2 ngày, origin phải lùi về **latest complete date** hoặc chuyển sang **lagged data/nowcasting** thích hợp; không được dùng actual chưa chốt.

## 8. Thực hành Python: hồi quy và forecast đệ quy

### 8.1. Fit một LinearRegression làm mô hình khởi đầu

~~~python
def fit_model_before(cutoff_t):
    """Fit on historical rows t < cutoff_t, with valid lags."""
    if not 8 <= cutoff_t <= N_HISTORY:
        raise ValueError("Unexpected model cutoff")
    rows = hist.loc[
        (hist["t"] >= 7) & (hist["t"] < cutoff_t)
    ]
    model = LinearRegression()
    model.fit(rows[FEATURES], rows["y"])
    return model

model_initial = fit_model_before(70)
coef_table = pd.Series(
    model_initial.coef_, index=FEATURES,
    name="estimated_coefficient"
)
print("intercept:", model_initial.intercept_)
print(coef_table.round(4).to_string())
~~~

Điều quan trọng không phải là coefficient **trông giống hệ số tạo dữ liệu bao nhiêu**. Với số mẫu tương đối ít và lag features tương quan, hệ số có thể kém ổn định. Mô hình cần được đánh giá bằng **forecast ngoài mẫu theo đúng horizon**, không dựa vào training R² đơn thuần.

### 8.2. Xây dòng feature cho một ngày tương lai

~~~python
def make_forecast_row(calendar_frame, t, state):
    """Use only known-future exog and lagged observed/predicted y."""
    if not (7 <= t < len(calendar_frame)):
        raise ValueError("Target index outside supported calendar")
    if len(state) != t:
        raise ValueError("State must contain exactly y[0:t]")

    known = calendar_frame.iloc[t]
    row = {
        "lag1": float(state[t - 1]),
        "lag7": float(state[t - 7]),
        "promo_plan": int(known["promo_plan"]),
        "special_event_plan": int(known["special_event_plan"]),
        "t": int(known["t"]),
    }
    for d in range(1, 7):
        row[f"dow_{d}"] = int(known[f"dow_{d}"])
    return pd.DataFrame([row], columns=FEATURES)

def recursive_forecast(model, origin_t, horizon,
                       actual_history, calendar_frame):
    """Forecast all H days from a SINGLE origin.

    Actual history is strictly sliced at origin_t.
    y[origin_t:] is never consulted to build lag features.
    """
    if horizon < 1 or origin_t < 7:
        raise ValueError("Invalid origin/horizon")
    if origin_t > len(actual_history):
        raise ValueError("Actual history ends before origin")
    if origin_t + horizon > len(calendar_frame):
        raise ValueError("Future calendar is too short")

    state = [
        float(v) for v in actual_history[:origin_t]
    ]
    predictions = []
    for t in range(origin_t, origin_t + horizon):
        x = make_forecast_row(calendar_frame, t, state)
        yhat = float(model.predict(x)[0])
        # Counts cannot be negative; clip for operational use.
        yhat = max(0.0, yhat)
        state.append(yhat)
        predictions.append(yhat)
    return np.asarray(predictions, dtype=float)

validation_origin = 70
preview = recursive_forecast(
    model_initial, validation_origin, HORIZON,
    observed_y, calendar
)
assert len(preview) == HORIZON
assert np.isfinite(preview).all()
assert (preview >= 0).all()

# The first two steps use different origins of lag1:
# t=70 -> observed y[69]; t=71 -> predicted y[70].
state_example = [float(v) for v in observed_y[:70]]
first_row = make_forecast_row(calendar, 70, state_example)
assert first_row.loc[0, "lag1"] == observed_y[69]
state_example.append(float(preview[0]))
second_row = make_forecast_row(calendar, 71, state_example)
assert np.isclose(
    second_row.loc[0, "lag1"], preview[0]
)
assert second_row.loc[0, "lag7"] == observed_y[64]
print("Dự báo validation 7 ngày:", np.round(preview, 2))
~~~

**Nguồn tránh leakage chính là state:** hàm chỉ khởi tạo bằng actual **trước origin**, rồi tự nối những giá trị dự báo vào state cho các bước kế tiếp. Nếu ai đó thay dòng state.append(yhat) bằng state.append(actual_history[t]), bài toán biến thành **oracle-assisted backtest**.

### 8.3. Seasonal naïve là baseline cần có

Một baseline dễ giải thích cho chuỗi daily có weekly seasonality:

\[
\widehat y_{t}=y_{t-7}
\]

ở ngày đầu forecast. Khi forecast vượt hết một tuần, baseline có thể tự lặp lại dự báo tuần trước.

~~~python
def seasonal_naive_recursive(origin_t, horizon,
                             actual_history, season=7):
    if origin_t < season:
        raise ValueError("Not enough seasonal history")
    state = [
        float(v) for v in actual_history[:origin_t]
    ]
    result = []
    for t in range(origin_t, origin_t + horizon):
        val = float(state[t - season])
        state.append(val)
        result.append(val)
    return np.asarray(result)

baseline_preview = seasonal_naive_recursive(
    validation_origin, HORIZON, observed_y, season=7
)
assert len(baseline_preview) == 7
assert np.allclose(
    baseline_preview, observed_y[63:70]
)
print("Seasonal naïve 7 ngày:", baseline_preview.tolist())
~~~

**Baseline đơn giản nhưng mạnh** nếu patterns theo thứ ổn định. Không dùng một mô hình nhiều features thay seasonal naïve chỉ vì nó phức tạp hơn hoặc fit train đẹp hơn. Cần chứng minh cải thiện ngoài mẫu theo cùng nguồn thông tin và cùng horizon.

## 9. Thực hành Python: rolling-origin backtest đúng horizon

### 9.1. Vì sao không random split?

Nếu xáo trộn các ngày rồi chia train/test, model có thể học từ các ngày **tương lai hơn ngày validation**. Lag features làm quan hệ thời gian giữa các hàng càng dễ bị hiểu sai. Với forecasting, luôn giữ:

\[
\max(t_{\mathrm{train}})<\min(t_{\mathrm{validation}})
<\min(t_{\mathrm{test}})
\]

trong các lần fit chính, hoặc dùng **expanding/rolling-origin** đúng thứ tự thời gian. **Rolling-origin** có thể dùng actual của những tuần trước khi origin mới đến, vì tại origin đó chúng đã trở thành lịch sử.

### 9.2. Backtest ba tuần validation với model cố định

~~~python
def rolling_origin_predictions(model, origins,
                               actual_history, calendar_frame):
    """Each origin issues a fresh 7-day forecast with no future actual lags."""
    rows = []
    for origin in origins:
        model_pred = recursive_forecast(
            model, origin, HORIZON, actual_history, calendar_frame
        )
        baseline_pred = seasonal_naive_recursive(
            origin, HORIZON, actual_history, season=7
        )
        for k in range(HORIZON):
            target_t = origin + k
            rows.append({
                "origin_t": origin,
                "h": k + 1,
                "target_t": target_t,
                "target_date": calendar_frame.loc[target_t, "date"],
                "actual": float(actual_history[target_t]),
                "prediction_model": float(model_pred[k]),
                "prediction_baseline": float(baseline_pred[k]),
            })
    return pd.DataFrame(rows)

VAL_ORIGINS = [70, 77, 84]
TEST_ORIGINS = [91, 98, 105]

validation_pred = rolling_origin_predictions(
    model_initial, VAL_ORIGINS, observed_y, calendar
)
assert len(validation_pred) == 21
assert validation_pred["target_t"].tolist() == list(
    range(70, 91)
)
assert validation_pred.groupby("origin_t").size().tolist() == [
    7, 7, 7
]
assert validation_pred["h"].between(1, 7).all()
assert validation_pred[[
    "actual", "prediction_model", "prediction_baseline"
]].notna().all().all()
print(validation_pred.head(10).round(2).to_string(index=False))
~~~

Trong mỗi block 7 ngày, **không có actual của chính block** được dùng làm lag. Khi sang origin của tuần kế tiếp, actual tuần trước có thể được dùng vì thời gian đã trôi qua. Đây là **giả lập đúng cadence phát hành forecast vào cuối mỗi Chủ nhật** và horizon 7 ngày.

### 9.3. Định nghĩa metrics có đơn vị rõ ràng

Với lỗi \(e_t=\widehat y_t-y_t\):

\[
\mathrm{MAE}=\frac{1}{n}\sum_t |e_t|
\quad\text{(đơn/ngày)},
\]

\[
\mathrm{RMSE}=\sqrt{\frac{1}{n}\sum_t e_t^2}
\quad\text{(đơn/ngày)},
\]

\[
\mathrm{Bias}=\frac{1}{n}\sum_t e_t
\quad\text{(dương = dự báo cao hơn actual)},
\]

\[
\mathrm{WAPE}
=\frac{\sum_t |e_t|}{\sum_t |y_t|}
\quad\text{nếu mẫu số }>0.
\]

**WAPE** là tỷ lệ tổng sai số tuyệt đối so với tổng actual; không phải accuracy của từng ngày. WAPE có thể bất ổn ở volume thấp và không phù hợp nếu toàn bộ actual bằng 0. **MAPE** chia cho actual từng ngày nên không xác định khi actual=0, không dùng vô điều kiện cho count series.

~~~python
def score_forecasts(table, prediction_col):
    actual = table["actual"].to_numpy(dtype=float)
    pred = table[prediction_col].to_numpy(dtype=float)
    if len(actual) == 0 or not np.isfinite(actual).all():
        raise ValueError("Invalid actual vector")
    if not np.isfinite(pred).all():
        raise ValueError("Invalid forecast vector")
    residual = pred - actual
    denom = np.abs(actual).sum()
    return {
        "n": int(len(actual)),
        "MAE_orders": float(np.abs(residual).mean()),
        "RMSE_orders": float(np.sqrt(np.mean(residual**2))),
        "Bias_orders": float(residual.mean()),
        "WAPE": (
            float(np.abs(residual).sum() / denom)
            if denom > 0 else np.nan
        ),
    }

validation_model_score = score_forecasts(
    validation_pred, "prediction_model"
)
validation_baseline_score = score_forecasts(
    validation_pred, "prediction_baseline"
)
print("Validation regression:", validation_model_score)
print("Validation seasonal naïve:", validation_baseline_score)
assert validation_model_score["n"] == 21
assert validation_baseline_score["n"] == 21
~~~

Không hard-code “mô hình hồi quy tốt hơn”: hãy **đọc giá trị thật mà code in ra**. Với dữ liệu thực, cần xem cả RMSE, bias, WAPE, nhóm dị thường và chi phí vận hành của sai số; mô hình có MAE thấp hơn một chút nhưng bias overforecast lớn có thể không hữu ích cho staffing.

### 9.4. Chọn rule bằng validation trước khi nhìn test

Để ví dụ có quy tắc định sẵn, chỉ chọn giữa **hai candidates** bằng validation MAE:

~~~python
if (
    validation_model_score["MAE_orders"] <
    validation_baseline_score["MAE_orders"]
):
    selected_name = "regression"
    selected_column = "prediction_model"
else:
    selected_name = "seasonal_naive"
    selected_column = "prediction_baseline"

print("Selected by validation MAE:", selected_name)
~~~

Đây là một **policy lựa chọn đơn giản**, không phải chứng minh model được chọn luôn tốt nhất. Trong project thực, nên chốt trước **objective/loss** phù hợp với chi phí thiếu công suất, tránh hàng trăm lần thử specifications rồi chỉ báo model tốt nhất trên validation nhỏ. Khi test đã được mở xem, **không đổi lựa chọn dựa trên test** rồi gọi test là holdout độc lập.

### 9.5. Refit trước test và đánh giá ba cửa sổ mới

Tại hết ngày \(t=90\), tất cả actual validation đã trở thành dữ liệu lịch sử, nên có thể **refit với t<91**. Nhưng cách chọn regression/naïve đã được khóa từ validation.

~~~python
model_pretest = fit_model_before(91)
test_pred = rolling_origin_predictions(
    model_pretest, TEST_ORIGINS, observed_y, calendar
)
test_regression_score = score_forecasts(
    test_pred, "prediction_model"
)
test_naive_score = score_forecasts(
    test_pred, "prediction_baseline"
)
test_selected_score = score_forecasts(
    test_pred, selected_column
)

assert len(test_pred) == 21
assert test_pred["target_t"].tolist() == list(range(91, 112))
assert min(TEST_ORIGINS) > max(VAL_ORIGINS)
assert test_selected_score["n"] == 21

print("Test regression (diagnostic):", test_regression_score)
print("Test seasonal naïve (diagnostic):", test_naive_score)
print("Locked selected model test:", test_selected_score)
~~~

**Điều kiện quan trọng:** Việc dùng actual của test tuần 1 tại origin test tuần 2 hợp lệ vì tại **origin mới**, tuần 1 đã hoàn thành và được chốt. Nhưng trong cùng một block test 7 ngày, không dùng actual future của block làm feature. Đây là **weekly rolling operational backtest**, không phải “21-day fixed-origin forecast từ t=91”.

### 9.6. Sai số theo horizon và theo ngày trong tuần

~~~python
test_pred["absolute_error_selected"] = np.abs(
    test_pred[selected_column] - test_pred["actual"]
)
test_pred["signed_error_selected"] = (
    test_pred[selected_column] - test_pred["actual"]
)
test_pred["weekday"] = (
    test_pred["target_date"].dt.day_name()
)

horizon_quality = (
    test_pred.groupby("h", as_index=False)
    .agg(
        n=("absolute_error_selected", "size"),
        MAE_orders=("absolute_error_selected", "mean"),
        Bias_orders=("signed_error_selected", "mean"),
    )
)
weekday_quality = (
    test_pred.groupby("weekday", as_index=False)
    .agg(
        n=("absolute_error_selected", "size"),
        MAE_orders=("absolute_error_selected", "mean"),
        Bias_orders=("signed_error_selected", "mean"),
    )
)

assert horizon_quality["n"].tolist() == [3]*7
assert weekday_quality["n"].sum() == 21
print(horizon_quality.round(3).to_string(index=False))
print(weekday_quality.round(3).to_string(index=False))
~~~

Với **mỗi horizon chỉ có ba mẫu** từ ba origins, bảng slice này chủ yếu **minh họa cách audit**, chưa đủ để kết luận chắc chắn rằng thứ Sáu hoặc horizon 7 luôn sai hơn. Trên sản phẩm thật, cần nhiều origins và qua nhiều mùa.

### 9.7. Những kiểm tra không thể bỏ qua

- **Data maturity:** actual của origin có thật sự sẵn vào thời điểm forecast phát hành?
- **Promotion plan vintage:** lịch plan ở validation/test phải là snapshot **đã biết tại origin**, không phải final plan sửa sau.
- **Calendar completeness:** phải có mọi future weekday và event flags cần thiết, không null.
- **Horizon match:** đánh giá 7-day forecast theo từng block 7, không dùng one-step lags.
- **Metric contract:** order status, timezone, canceled/refunded, store scope nhất quán.
- **No target scaling leakage:** nếu chuẩn hóa features, scaler phải fit chỉ train tương ứng.
- **Rolling interval choice:** nếu origins chồng nhau, cùng target có thể được score nhiều lần; phải định nghĩa sample weighting/horizon.

Ở fixture, các biến kế hoạch được **định nghĩa giả định là đã biết trước** để tập trung vào kỹ thuật. Trong môi trường thật, lịch sửa sau origin là nguồn leakage rất tinh vi.

## 10. Thực hành Python: forecast tương lai và kịch bản ngoại sinh

### 10.1. Refit bằng toàn bộ lịch sử khi chọn model đã khóa

Đến hết ngày **26/04/2026 (t=111)**, dữ liệu quá khứ đã có 112 ngày. Dùng cả 112 ngày để refit **sau khi đã chốt thiết kế model**, rồi phát hành forecast bảy ngày tiếp theo:

~~~python
final_model = fit_model_before(N_HISTORY)

future_regression = recursive_forecast(
    final_model, origin_t=112, horizon=7,
    actual_history=observed_y,
    calendar_frame=calendar
)
future_naive = seasonal_naive_recursive(
    origin_t=112, horizon=7,
    actual_history=observed_y,
    season=7
)
future_selected = (
    future_regression
    if selected_name == "regression"
    else future_naive
)

forecast = calendar.iloc[112:119][[
    "date", "t", "dow_mon0",
    "promo_plan", "special_event_plan"
]].copy()
forecast["regression_forecast"] = future_regression
forecast["seasonal_naive_forecast"] = future_naive
forecast["selected_forecast"] = future_selected
forecast["selected_method"] = selected_name
forecast["issued_after_date"] = "2026-04-26"
forecast["calendar_version"] = CALENDAR_VERSION
forecast["promo_plan_version"] = PROMO_PLAN_VERSION

assert len(forecast) == 7
assert forecast["date"].min() == pd.Timestamp("2026-04-27")
assert forecast["date"].max() == pd.Timestamp("2026-05-03")
assert np.isfinite(forecast["selected_forecast"]).all()
assert forecast["selected_forecast"].ge(0).all()
assert not forecast.columns.isin(["y", "actual_future"]).any()
print(forecast.round(2).to_string(index=False))
~~~

**Không ghi số dự báo giả định thành “actual orders”**. Bảng này chứa **point forecast** được tính khi thực thi code trên bộ dữ liệu mô phỏng. Nếu chưa chạy, không thể khẳng định một số cụ thể cho ngày 29/04 hoặc tổng cả tuần. Nếu cần kế hoạch capacity, có thể dùng **sum(future_selected)** nhưng phải hiểu mô hình đưa ra kỳ vọng không chắc chắn, không phải số đơn chắc chắn xảy ra.

### 10.2. Tổng kỳ vọng tuần và quyết định công suất

Một quy tắc capacity **chỉ để minh họa độc lập trong cùng forecast**: mỗi nhân viên-day có thể phục vụ **tối đa 12 đơn/ngày** (giả định không có giờ cao điểm/nhóm đơn khác nhau). Số nhân viên tối thiểu đơn giản hóa:

\[
\mathrm{Staff}_t=\left\lceil\frac{\max(0,\widehat y_t)}{12}\right\rceil.
\]

~~~python
ORDERS_PER_STAFF_DAY = 12.0
forecast["illustrative_staff_days"] = np.ceil(
    forecast["selected_forecast"] /
    ORDERS_PER_STAFF_DAY
).astype(int)
expected_week_orders = float(
    forecast["selected_forecast"].sum()
)

assert expected_week_orders >= 0
assert forecast["illustrative_staff_days"].ge(0).all()
print("Forecast total 7 days:", round(expected_week_orders, 2))
print(forecast[[
    "date", "selected_forecast",
    "illustrative_staff_days"
]].round(2).to_string(index=False))
~~~

**Cảnh báo sử dụng thật:** Công suất nhân viên phụ thuộc ca, giờ cao điểm, biến động nhu cầu, thời gian xử lý, tối thiểu staffing, lịch nghỉ, độ linh hoạt và mức service level. Công thức ceil ở đây **chỉ là ví dụ về chuyển forecast thành hành động**, không phải quy tắc phân ca được khuyến nghị cho doanh nghiệp.

### 10.3. Chuyển lịch khuyến mại thành kịch bản, không sửa actual

Kịch bản đã biết tại origin:

- **Scenario A — planned promo:** Giữ kế hoạch promo ở t112–113.
- **Scenario B — no promo:** Giả định hủy hai ngày promo đó, mọi điều kiện calendar/special-event khác giữ nguyên.

~~~python
no_promo_calendar = calendar.copy()
no_promo_calendar.loc[
    no_promo_calendar["t"].isin([112, 113]),
    "promo_plan"
] = 0

regression_no_promo = recursive_forecast(
    final_model, origin_t=112, horizon=7,
    actual_history=observed_y,
    calendar_frame=no_promo_calendar
)

scenario_result = pd.DataFrame({
    "date": calendar.loc[112:118, "date"].to_numpy(),
    "regression_planned_promo": future_regression,
    "regression_no_promo": regression_no_promo,
})
scenario_result["model_conditional_difference"] = (
    scenario_result["regression_planned_promo"] -
    scenario_result["regression_no_promo"]
)
print(scenario_result.round(3).to_string(index=False))
print("Total model-conditional difference:",
      round(
          scenario_result["model_conditional_difference"].sum(),
          3
      ))
~~~

**Cách đọc:** Chênh dự báo giữa hai lịch là **scenario sensitivity** có điều kiện theo coefficients và phép recursion. Nếu model đã học coefficient promo không ổn định hoặc negative, scenario có thể cho kết quả trái kỳ vọng. **Không tự coi chênh này là causal incremental uplift, cũng không coi no-promo là lịch thật sẽ xảy ra**. Một mô hình được chọn là seasonal naïve sẽ không phản ứng với promo plan; không vì vậy ép dùng regression nếu validation không cho thấy giá trị dự báo.

### 10.4. Forecast vintage — lưu kế hoạch nào đã biết tại thời điểm nào

Một bản ghi forecast production nên có ít nhất:

| Field | Ví dụ |
| --- | --- |
| **forecast_id** | DEMO-20260426-weekly |
| **model_version** | linear-regression-v1 hoặc seasonal-naive-v1 |
| **target_metric_version** | completed-orders-store-local-day-v1 |
| **store_id / timezone** | STORE-FORECAST-01 / Asia/Ho_Chi_Minh |
| **origin_time / last_complete_target_day** | Sau 26/04/2026 |
| **target_date / horizon** | 27/04/2026, h=1; ...; 03/05/2026, h=7 |
| **calendar_version** | DEMO-CALENDAR-v1 |
| **promo_plan_version** | DEMO-PROMO-PLAN-v1 |
| **scenario_id** | planned, no_promo |
| **prediction_value, unit** | Đơn/ngày (không âm) |
| **training_cutoff / feature_version** | Historical t<112; lag1/lag7 + dummies |
| **data_watermark / published_at** | Đã chốt đến origin; giờ phát hành |

Nếu sau 27/04 lịch khuyến mại 28/04 bị hủy, cần tạo **forecast vintage mới**. Không sửa dự báo vintage cũ và xóa dấu vết rồi so model “hồi đó đã biết” với thực tế; như vậy phá hỏng khả năng audit.

## 11. Rò rỉ dữ liệu và availability: năm bẫy khó phát hiện

### 11.1. Sai: tạo rolling mean bao gồm hôm nay

Với target y là flow counts, đúng cho dự báo ngày \(t\) tại origin \(t-1\):

\[
\mathrm{trailing7}_t
=\frac{1}{7}\sum_{j=1}^{7} y_{t-j}.
\]

Sai nếu dùng rolling mean trên chuỗi y gốc tại dòng t:

\[
\frac{y_t+y_{t-1}+\cdots+y_{t-6}}{7},
\]

vì chứa **target y_t** mà ta đang dự báo.

~~~python
# Correct history-only rolling feature for ONE-STEP model:
hist["trailing7_correct"] = (
    hist["y"].shift(1)
    .rolling(window=7, min_periods=7)
    .mean()
)

# Deliberate leakage demonstration: do NOT use as model feature.
hist["trailing7_leaky_demo"] = (
    hist["y"].rolling(window=7, min_periods=7).mean()
)

assert np.isclose(
    hist.loc[7, "trailing7_correct"],
    np.mean(observed_y[0:7])
)
assert np.isclose(
    hist.loc[7, "trailing7_leaky_demo"],
    np.mean(observed_y[1:8])
)
assert not np.isclose(
    hist.loc[7, "trailing7_correct"],
    hist.loc[7, "trailing7_leaky_demo"]
)
~~~

**Lưu ý:** Nếu bổ sung trailing7_correct vào model 7-day recursive, cũng cần **cập nhật trailing window bằng predicted y** ở bước 2–7. Trong mã chính ta chỉ dùng lag1/lag7 để giữ recursion và kiểm soát leakage rõ ràng.

### 11.2. Sai: random train/test hoặc scaler fit toàn bộ history

Nếu dùng **StandardScaler, imputation, feature selection, target transformation** hay hyperparameter tuning, fit các tham số này **chỉ trên training fold** tương ứng. Sau validation có thể refit theo cutoff được phép, nhưng không dùng toàn bộ test để chọn hyperparameters rồi báo test metric như độc lập.

Với các features có xu hướng theo thời gian, random shuffle dễ làm model biết trước **regime tương lai** và đo sai khả năng ngoại suy.

### 11.3. Sai: lấy planned spend từ final ledger

Một chiến dịch có **budget plan 100 triệu** được duyệt trước origin, nhưng thực chi sau chiến dịch **80 triệu** do thiếu inventory. Nếu model backtest dùng **actual spend 80 triệu** cho ngày tương lai, nó đang biết điều chỉ xuất hiện về sau.

Phải:

- Dùng **approved planned spend** (100 triệu) nếu thực sự có snapshot tại origin.
- Hoặc dự báo actual spend bằng model/scenario riêng.
- Hoặc bỏ biến khỏi forecast nếu không có giá trị tương lai hợp lệ.

Không khẳng định chi tiêu marketing **“đã biết”** chỉ vì cột dữ liệu đã được lấp sau khi tháng kết thúc.

### 11.4. Sai: dùng promotion outcome làm promotion plan

**Plan** là “chiến dịch sẽ bật vào thứ Hai”. **Outcome** là “bao nhiêu người đã xem/click/đổi đơn do chiến dịch” — dữ liệu outcome nằm trong tương lai.

Không dùng clicks, impressions thực, redemptions thực hoặc conversion thực của ngày cần dự báo làm exog **known future**. Nếu cần những biến này, hãy dự báo chúng từ thông tin hợp lệ hoặc xây scenario với độ bất định rõ ràng.

### 11.5. Sai: sử dụng calendar holidays do biết sau sự kiện

Ngày nghỉ theo quyết định được công bố trước có thể là future-known. Nhưng **đóng cửa đột xuất do outage, bão hoặc đình công** thường không biết tại origin. Nếu tạo cột **actual_closed_day** từ bảng đã xảy ra rồi dùng cho backtest forecast trước biến cố, score sẽ lạc quan giả.

Lưu **planned_open** và **actual_open** riêng, có version/calendar cutoff. Một planned closure có thể là feature known; unexpected closure là **exogenous shock** cần scenario hoặc risk overlay, không được lén thay bằng actual sau sự kiện.

## 12. Khoảng bất định và chất lượng quyết định

### 12.1. Point forecast không phải khoảng tin cậy

Hồi quy dự đoán \(\widehat y_{t+h|T}\) là một **ước lượng trung tâm** theo hàm loss/model. Nó không nói rõ tail risk, ví dụ công suất cần thiết khi số đơn cao hơn dự kiến.

Một **prediction interval** cho quan sát tương lai phải bao gồm:

- **Residual noise / uncertainty** của biến mục tiêu.
- Sai lệch model và thay đổi distribution.
- **Error propagation** theo recursive horizon.
- Uncertainty của **future exogenous variables** nếu chỉ là forecast hoặc scenario, không thực sự được biết.

**Confidence interval cho mean regression không phải prediction interval** cho count trong ngày tương lai. Chỉ dùng standard error OLS iid nếu assumptions thực sự phù hợp; residuals theo thời gian thường có autocorrelation và heteroskedasticity.

### 12.2. Một uncertainty band minh họa, không bảo đảm coverage

Sau khi đánh giá test và khóa model, ta có thể lấy **quantile 90% của absolute errors** đã quan sát trong 21 điểm test làm **độ rộng band thô**:

~~~python
selected_abs_errors = np.abs(
    test_pred[selected_column].to_numpy() -
    test_pred["actual"].to_numpy()
)
q90_abs_error = float(np.quantile(
    selected_abs_errors, 0.90
))

forecast["heuristic_lower"] = np.maximum(
    0, forecast["selected_forecast"] - q90_abs_error
)
forecast["heuristic_upper"] = (
    forecast["selected_forecast"] + q90_abs_error
)
assert forecast["heuristic_lower"].ge(0).all()
assert (
    forecast["heuristic_upper"] >=
    forecast["selected_forecast"]
).all()
print(forecast[[
    "date", "selected_forecast",
    "heuristic_lower", "heuristic_upper"
]].round(2).to_string(index=False))
~~~

**KHÔNG** gọi đây là “90% prediction interval đã được hiệu chỉnh”. Chỉ **21 test forecasts** và ba origins, còn horizons có độ khó khác nhau; dùng test errors để hiệu chỉnh band cũng làm mất tính độc lập nếu tiếp tục đánh giá band trên chính test đó. Đây chỉ là **heuristic planning range**. Interval đúng chuẩn cần quy trình calibration/backtesting nhiều origins, tính dependence/coverage theo horizon và dữ liệu mới tách biệt; có thể cân nhắc conformal/block-aware methods với assumptions rõ ràng.

### 12.3. Chi phí thiếu công suất khác chi phí dư công suất

Nếu thiếu nhân viên gây mất đơn và SLA vi phạm, còn dư nhân viên gây idle cost, **MAE đối xứng không nhất thiết phù hợp**. Có thể chọn **quantile forecast** với mức phục vụ mong muốn, hoặc tối ưu loss bất đối xứng:

\[
L_q(y,\widehat y)
=
\begin{cases}
q(y-\widehat y),&y\ge\widehat y,\\
(1-q)(\widehat y-y),&y<\widehat y.
\end{cases}
\]

Ví dụ \(q=0{,}9\) phạt underforecast mạnh hơn overforecast. **Không chọn q=0,9 theo cảm tính**; cần định lượng chi phí thiếu/dư công suất và kiểm tra thực tế. Nhất là forecast theo ngày có thể giấu giờ cao điểm, nên có thể cần horizon theo giờ hoặc interval-level staffing.

## 13. Thực hành R: tạo cùng bộ số và mô hình hồi quy

Các đoạn sau dùng **base R và stats** (thường có sẵn trong R). Chúng **độc lập hoàn toàn với Python**, tạo lại 112 daily counts theo cùng công thức deterministic. Chạy các khối R **theo thứ tự trong một R session**.

### 13.1. Calendar 119 ngày, promo và special events

~~~r
N_HISTORY <- 112L
HORIZON <- 7L
N_CALENDAR <- N_HISTORY + HORIZON
STORE_ID <- "STORE-FORECAST-01"
BUSINESS_TZ <- "Asia/Ho_Chi_Minh"
CALENDAR_VERSION <- "DEMO-CALENDAR-v1"
PROMO_PLAN_VERSION <- "DEMO-PROMO-PLAN-v1"

calendar <- data.frame(
  date = seq.Date(
    from = as.Date("2026-01-05"),
    by = "day",
    length.out = N_CALENDAR
  ),
  t = 0:(N_CALENDAR-1L),
  store_id = rep(STORE_ID, N_CALENDAR),
  stringsAsFactors = FALSE
)

# Base R POSIXlt weekday: Sunday=0, Monday=1, ...
# Convert to Monday=0, Tuesday=1, ..., Sunday=6.
calendar$dow_mon0 <- (
  (as.POSIXlt(calendar$date)$wday + 6L) %% 7L
)
calendar$promo_plan <- as.integer(
  ((calendar$t %% 28L) %in% c(14L, 15L)) |
  (calendar$t %in% c(112L, 113L))
)
calendar$special_event_plan <- as.integer(
  calendar$t %in% c(25L, 53L, 81L, 109L, 115L)
)

for (d in 1:6) {
  calendar[[paste0("dow_", d)]] <- as.integer(
    calendar$dow_mon0 == d
  )
}

stopifnot(
  nrow(calendar) == 119L,
  !anyDuplicated(calendar$date),
  !anyDuplicated(calendar$t),
  identical(calendar$date[1], as.Date("2026-01-05")),
  identical(calendar$date[112], as.Date("2026-04-26")),
  identical(calendar$date[113], as.Date("2026-04-27")),
  identical(calendar$date[119], as.Date("2026-05-03")),
  all(calendar$promo_plan[113:119] ==
        c(1L, 1L, 0L, 0L, 0L, 0L, 0L)),
  calendar$special_event_plan[116] == 1L
)
print(tail(calendar[, c(
  "date", "t", "dow_mon0",
  "promo_plan", "special_event_plan"
)], 12))
~~~

**Khóa lịch sử:** R đánh số hàng **bắt đầu từ 1**, trong khi ngày \(t\) của bài bắt đầu từ **0**. Vì vậy **calendar row = t+1**; nhầm chỉ số này sẽ làm lag1/lag7 và ngày promo bị lệch, nhưng không nhất thiết gây lỗi chương trình.

### 13.2. Sinh y deterministic và xác nhận tám ngày đầu

~~~r
observed_y <- integer(N_HISTORY)

for (t in 0:(N_HISTORY-1L)) {
  prev1 <- if (t == 0L) 45 else observed_y[t]
  prev7 <- if (t < 7L) 45 else observed_y[t-6L]
  row <- calendar[t+1L, ]
  dow <- row$dow_mon0

  deterministic_noise <- (11L*t) %% 9L - 4L
  raw <- (
    18 +
    0.42*prev1 +
    0.18*prev7 +
    1.5*(dow == 4L) -
    7.0*(dow == 5L) -
    10.0*(dow == 6L) +
    9.0*row$promo_plan +
    4.0*row$special_event_plan +
    0.03*t +
    deterministic_noise
  )
  observed_y[t+1L] <- as.integer(
    max(0, floor(raw+0.5))
  )
}

stopifnot(
  length(observed_y) == 112L,
  identical(
    observed_y[1:8],
    c(41L, 41L, 43L, 46L, 51L, 38L, 31L, 40L)
  ),
  all(observed_y >= 0L)
)
print(head(observed_y, 14))
print(sum(observed_y))
~~~

Vì cùng calendar và cùng công thức số học, **counts Python và R phải giống nhau** trong fixture. Nếu khác, kiểm tra weekday mapping, index t=0, lag7 và rounding trước khi nghi mô hình.

### 13.3. Lag features và split đúng thứ tự

~~~r
hist <- calendar[1:N_HISTORY, , drop=FALSE]
hist$y <- observed_y
hist$lag1 <- c(NA_real_, head(observed_y, -1))
hist$lag7 <- c(
  rep(NA_real_, 7), head(observed_y, -7)
)

FEATURES <- c(
  "lag1", "lag7",
  "promo_plan", "special_event_plan", "t",
  paste0("dow_", 1:6)
)

stopifnot(
  hist$lag1[8] == observed_y[7] &&
    hist$lag1[8] == 31,
  hist$lag7[8] == observed_y[1] &&
    hist$lag7[8] == 41,
  all(is.na(hist$lag7[1:7])),
  !anyNA(hist[8:112, FEATURES])
)

train_rows <- hist[
  hist$t >= 7L & hist$t < 70L, ,
  drop=FALSE
]
val_rows <- hist[
  hist$t >= 70L & hist$t < 91L, ,
  drop=FALSE
]
test_rows <- hist[
  hist$t >= 91L & hist$t < 112L, ,
  drop=FALSE
]
stopifnot(
  nrow(train_rows) == 63L,
  nrow(val_rows) == 21L,
  nrow(test_rows) == 21L,
  min(train_rows$t) == 7L,
  max(train_rows$t) == 69L,
  min(val_rows$t) == 70L,
  max(val_rows$t) == 90L,
  min(test_rows$t) == 91L,
  max(test_rows$t) == 111L
)

model_formula <- as.formula(
  paste("y ~", paste(FEATURES, collapse=" + "))
)

fit_model_before <- function(cutoff_t) {
  stopifnot(
    length(cutoff_t)==1L,
    cutoff_t >= 8L,
    cutoff_t <= N_HISTORY
  )
  rows <- hist[
    hist$t >= 7L & hist$t < cutoff_t, ,
    drop=FALSE
  ]
  stats::lm(model_formula, data=rows)
}

model_initial <- fit_model_before(70L)
print(summary(model_initial))
~~~

Trong mô hình này, weekday dummy từ **dow_1 đến dow_6** tương ứng Thứ Ba–Chủ nhật, có intercept; thứ Hai là baseline. Không thêm dow_0 vào formula nếu còn intercept. **Các p-values OLS** trong summary là thông tin về mô hình với assumptions của sai số, không thay thế backtesting ngoài mẫu và không chứng minh tác động nhân quả của promo.

## 14. Thực hành R: recursive forecast không dùng actual trong horizon

### 14.1. Sinh đúng một future design row mỗi bước

~~~r
make_forecast_row <- function(calendar_frame, t, state) {
  if (t < 7L || t >= nrow(calendar_frame)) {
    stop("Target index outside available calendar")
  }
  if (length(state) != t) {
    stop("State must contain exactly observations/predictions 0:(t-1)")
  }
  row <- calendar_frame[t+1L, , drop=FALSE]
  row$lag1 <- as.numeric(state[t])       # y[t-1], R index t
  row$lag7 <- as.numeric(state[t-6L])   # y[t-7], R index t-6
  row
}

recursive_forecast <- function(model, origin_t, horizon,
                               actual_history, calendar_frame) {
  if (
    horizon < 1L || origin_t < 7L ||
    origin_t > length(actual_history) ||
    origin_t+horizon > nrow(calendar_frame)
  ) {
    stop("Invalid origin/horizon/history/calendar")
  }
  state <- as.numeric(actual_history[seq_len(origin_t)])
  preds <- numeric(horizon)
  for (j in seq_len(horizon)) {
    t <- origin_t+j-1L
    x <- make_forecast_row(calendar_frame, t, state)
    point <- as.numeric(
      stats::predict(model, newdata=x)
    )
    point <- max(0, point)
    state <- c(state, point)
    preds[j] <- point
  }
  preds
}

preview <- recursive_forecast(
  model_initial, 70L, 7L, observed_y, calendar
)
stopifnot(
  length(preview) == 7L,
  all(is.finite(preview)),
  all(preview >= 0)
)

state_example <- as.numeric(observed_y[1:70])
first <- make_forecast_row(calendar, 70L, state_example)
stopifnot(first$lag1 == observed_y[70])
state_example <- c(state_example, preview[1])
second <- make_forecast_row(calendar, 71L, state_example)
stopifnot(
  abs(second$lag1-preview[1]) < 1e-12,
  second$lag7 == observed_y[65]
)
print(preview)
~~~

**Đọc index R cẩn thận:** Ở target \(t=71\), lag7 là \(y_{64}\), tương ứng **observed_y[65]** trong R. Tại cùng target, lag1 là **prediction của \(t=70\)** vì đang forecast một block từ origin 70.

### 14.2. Seasonal naïve đệ quy làm baseline

~~~r
seasonal_naive_recursive <- function(
    origin_t, horizon, actual_history, season=7L) {
  if (origin_t < season || horizon < 1L) {
    stop("Insufficient history or invalid horizon")
  }
  state <- as.numeric(actual_history[seq_len(origin_t)])
  preds <- numeric(horizon)
  for (j in seq_len(horizon)) {
    t <- origin_t+j-1L
    point <- state[t-season+1L]  # y[t-season] as R index
    state <- c(state, point)
    preds[j] <- point
  }
  preds
}

baseline_preview <- seasonal_naive_recursive(
  70L, 7L, observed_y, season=7L
)
stopifnot(
  length(baseline_preview) == 7L,
  all(baseline_preview == observed_y[64:70])
)
print(baseline_preview)
~~~

Trong R, với target \(t=70\), seasonal naive lag7 là \(y_{63}\), **observed_y[64]**. Vì thế block 70–76 dùng actual từ t63–69, tức observed_y[64:70]. Trong các horizon lớn hơn 7, baseline cần tự sử dụng dự báo của tuần trước, không truy cập future actual.

## 15. Thực hành R: weekly rolling-origin validation và test

### 15.1. Tính dự báo ở ba origins không chồng target

~~~r
rolling_origin_predictions <- function(
    model, origins, actual_history, calendar_frame) {
  pieces <- lapply(origins, function(origin) {
    pred <- recursive_forecast(
      model, origin, HORIZON,
      actual_history, calendar_frame
    )
    baseline <- seasonal_naive_recursive(
      origin, HORIZON, actual_history, season=7L
    )
    target_t <- origin+0:(HORIZON-1L)
    data.frame(
      origin_t = rep(origin, HORIZON),
      h = 1:HORIZON,
      target_t = target_t,
      target_date = calendar_frame$date[target_t+1L],
      actual = as.numeric(actual_history[target_t+1L]),
      prediction_model = as.numeric(pred),
      prediction_baseline = as.numeric(baseline)
    )
  })
  result <- do.call(rbind, pieces)
  rownames(result) <- NULL
  result
}

VAL_ORIGINS <- c(70L, 77L, 84L)
TEST_ORIGINS <- c(91L, 98L, 105L)

validation_pred <- rolling_origin_predictions(
  model_initial, VAL_ORIGINS, observed_y, calendar
)
stopifnot(
  nrow(validation_pred) == 21L,
  all(validation_pred$target_t == 70:90),
  all(as.integer(table(validation_pred$origin_t)) ==
        c(7L,7L,7L)),
  all(validation_pred$h %in% 1:7),
  all(is.finite(validation_pred$prediction_model)),
  all(is.finite(validation_pred$prediction_baseline))
)
print(head(validation_pred, 10))
~~~

Ở origin 77, đã có actual t70–76 và được dùng làm history, nhưng **model coefficients vẫn là bản fit với t<70** trong validation. Nếu hệ thống cập nhật mô hình mỗi tuần, có thể refit theo từng origin, song phải **tự mô phỏng lại đúng cadence ấy trên cả validation và test**, không chỉ trên test.

### 15.2. Metrics giống Python, với actual đếm đơn

~~~r
score_forecasts <- function(table, pred_col) {
  actual <- as.numeric(table$actual)
  pred <- as.numeric(table[[pred_col]])
  if (
    length(actual) == 0L ||
    !all(is.finite(actual)) ||
    !all(is.finite(pred))
  ) {
    stop("Invalid evaluation vectors")
  }
  residual <- pred-actual
  denom <- sum(abs(actual))
  c(
    n = length(actual),
    MAE_orders = mean(abs(residual)),
    RMSE_orders = sqrt(mean(residual^2)),
    Bias_orders = mean(residual),
    WAPE = if (denom > 0) {
      sum(abs(residual))/denom
    } else {
      NA_real_
    }
  )
}

validation_model_score <- score_forecasts(
  validation_pred, "prediction_model"
)
validation_baseline_score <- score_forecasts(
  validation_pred, "prediction_baseline"
)
stopifnot(
  validation_model_score[["n"]] == 21,
  validation_baseline_score[["n"]] == 21
)
print(validation_model_score)
print(validation_baseline_score)
~~~

R và Python cùng tính MAE, RMSE, bias và WAPE. Sai khác rất nhỏ có thể đến từ floating-point/OLS solver, nhưng cùng actual y, origins, features và loss thì kết quả phải **tương thích về mặt số học**. Nếu chênh lớn, kiểm tra weekday mapping, factor encoding, index offset và lag state.

### 15.3. Khóa lựa chọn theo validation và refit trước test

~~~r
if (
  validation_model_score[["MAE_orders"]] <
  validation_baseline_score[["MAE_orders"]]
) {
  selected_name <- "regression"
  selected_column <- "prediction_model"
} else {
  selected_name <- "seasonal_naive"
  selected_column <- "prediction_baseline"
}
print(selected_name)

# Refit using all actual data available before t=91.
model_pretest <- fit_model_before(91L)
test_pred <- rolling_origin_predictions(
  model_pretest, TEST_ORIGINS, observed_y, calendar
)

test_model_score <- score_forecasts(
  test_pred, "prediction_model"
)
test_naive_score <- score_forecasts(
  test_pred, "prediction_baseline"
)
test_selected_score <- score_forecasts(
  test_pred, selected_column
)

stopifnot(
  nrow(test_pred) == 21L,
  all(test_pred$target_t == 91:111),
  test_selected_score[["n"]] == 21
)
print(list(
  locked_selected_method = selected_name,
  regression_test = test_model_score,
  seasonal_naive_test = test_naive_score,
  selected_test = test_selected_score
))
~~~

**Không chọn lại model theo test MAE** sau khi đã xem cả hai test scores. Test là một holdout để đánh giá lựa chọn từ validation. Nếu muốn thử tiếp features, cần một **new future test/rolling evaluation** hoặc nói rõ test ban đầu đã được dùng cho development.

### 15.4. Sai số theo forecast horizon

~~~r
test_pred$selected_abs_error <- abs(
  test_pred[[selected_column]]-test_pred$actual
)
test_pred$selected_signed_error <- (
  test_pred[[selected_column]]-test_pred$actual
)

by_horizon <- aggregate(
  cbind(
    selected_abs_error, selected_signed_error
  ) ~ h,
  data = test_pred,
  FUN = mean
)
names(by_horizon) <- c(
  "h", "MAE_orders", "Bias_orders"
)
stopifnot(
  nrow(by_horizon) == 7L,
  all(by_horizon$h == 1:7)
)
print(by_horizon)
~~~

Ba điểm/horizon **không đủ** để suy sai số điển hình cho mọi mùa. Trong production, cần rolling-origin test qua nhiều tháng hoặc năm và kiểm tra tail risk, model drift, promotions và holidays.

## 16. Thực hành R: dự báo 7 ngày tương lai và kịch bản promo

### 16.1. Refit trước ngày 27/04

~~~r
final_model <- fit_model_before(N_HISTORY)

future_regression <- recursive_forecast(
  final_model, origin_t=112L, horizon=7L,
  actual_history=observed_y,
  calendar_frame=calendar
)
future_naive <- seasonal_naive_recursive(
  112L, 7L, observed_y, season=7L
)
future_selected <- if (selected_name == "regression") {
  future_regression
} else {
  future_naive
}

forecast <- calendar[113:119, c(
  "date", "t", "dow_mon0",
  "promo_plan", "special_event_plan"
)]
forecast$regression_forecast <- future_regression
forecast$seasonal_naive_forecast <- future_naive
forecast$selected_forecast <- future_selected
forecast$selected_method <- selected_name
forecast$issued_after_date <- "2026-04-26"
forecast$calendar_version <- CALENDAR_VERSION
forecast$promo_plan_version <- PROMO_PLAN_VERSION

stopifnot(
  nrow(forecast) == 7L,
  forecast$date[1] == as.Date("2026-04-27"),
  forecast$date[7] == as.Date("2026-05-03"),
  all(is.finite(forecast$selected_forecast)),
  all(forecast$selected_forecast >= 0)
)
print(forecast)
print(sum(forecast$selected_forecast))
~~~

**Không có actual cho 27/04–03/05 trong fixture.** Các giá trị vừa in ra chỉ là point forecasts từ model, không được đưa ngược lại làm “lịch sử thực” cho model validation/test. Sau khi ngày tương lai diễn ra, actual cần được nạp bằng pipeline riêng, gắn timestamp/cutoff.

### 16.2. Scenario không promo — chỉ đổi known future plan

~~~r
no_promo_calendar <- calendar
no_promo_calendar$promo_plan[
  no_promo_calendar$t %in% c(112L,113L)
] <- 0L

regression_no_promo <- recursive_forecast(
  final_model, 112L, 7L,
  observed_y, no_promo_calendar
)
scenario_result <- data.frame(
  date = calendar$date[113:119],
  regression_planned_promo = future_regression,
  regression_no_promo = regression_no_promo
)
scenario_result$model_conditional_difference <- (
  scenario_result$regression_planned_promo -
  scenario_result$regression_no_promo
)
print(scenario_result)
print(sum(scenario_result$model_conditional_difference))
~~~

Nếu dùng scenario này để lập kế hoạch, cần đánh dấu **assumed plan**, **coefficient/model version** và **forecast origin**. Dự báo no-promo không phải actual hoặc causal counterfactual được chứng minh bằng thí nghiệm.

### 16.3. Biểu đồ so test predictions và actual

~~~r
plot(
  test_pred$target_date, test_pred$actual,
  type="o", pch=16,
  xlab="Ngày (local)",
  ylab="Số đơn/ngày",
  main=paste(
    "Holdout weekly rolling forecast -",
    selected_name
  )
)
lines(
  test_pred$target_date,
  test_pred[[selected_column]],
  type="o", lty=2, pch=1
)
legend(
  "topleft",
  legend=c("Actual", "Forecast"),
  lty=c(1,2),
  pch=c(16,1),
  bty="n"
)
~~~

Đường actual và forecast có thể nhìn trùng nhau nhưng bias/horizon errors vẫn đáng kể. Biểu đồ giúp phát hiện forecast không theo kịp weekend/promotions, nhưng không thay các metrics định lượng và công bố cách chia dữ liệu.

### 16.4. Khi có actual mới, dự báo tuần kế tiếp ra sao?

Một workflow tuần:

1. Tại cuối Chủ nhật, xác nhận **complete watermark** của target y đến ngày đó.
2. Đọc **calendar, promo plan, special-event plan bản as-of origin**.
3. Refit theo policy hoặc sử dụng model version đã duyệt.
4. Forecast 7 ngày **recursive**, chỉ dùng actual cũ và forecasts mới sinh.
5. Lưu cả **forecast vintage, features và assumptions**.
6. Khi tuần kết thúc, chốt actual, tính errors theo horizon và theo slice.
7. Nếu lịch promo/giờ mở thay đổi giữa tuần, phát hành **vintage mới**; không sửa lại forecast đã chốt mà không dấu vết.

Nếu data sources có độ trễ, việc tính lag1 từ “hôm qua” có thể bất hợp lệ; nên dùng **last mature target day**, forecast dài hơn hoặc nowcast có uncertainty. Kết quả từ code chỉ minh họa quy trình khi **lịch sử thật sự đủ đến origin**.

## 17. Thiết kế data contract để mô hình chạy được ngoài notebook

### 17.1. Ba bảng khác vai trò: actual, plan và forecast

| Bảng/nguồn | Grain | Field tối thiểu | Rủi ro khi dùng sai |
| --- | --- | --- | --- |
| **daily_actuals** | Store × local date × metric version | y, source_complete, cutoff, currency/scope | Missing source biến thành zero; actual tương lai vào features |
| **business_calendar** | Store/market × local date × calendar version | weekday, planned_open, planned_hours, holiday_flag | Lịch site khác; actual closure backfill thành planned |
| **promotion_plan_vintage** | Campaign × applicable date × known_at/version | planned_flag/budget, approved_at, changed_at | Dùng final spend/plan đã sửa sau origin |
| **special_event_plan** | Event × local date × version | approved_event, planned_capacity | Sự kiện đột xuất bị “biết trước” giả |
| **weather_forecast_vintage** | Forecast origin × target date × location | predicted temp/rain, provider, issue time | Dùng realized weather thay forecast tại origin |
| **forecast_output** | Store × origin × target day × scenario/model version | yhat, horizon, data vintage, interval fields | Ghi đè lịch sử forecast, không audit được |

**Không nên chỉ dùng một bảng wide sau cùng** có cả y thực, promo thực và weather thực rồi chạy ngược backtest. Các cột “known future” phải có **availability timestamp** và **giá trị được biết lúc forecast phát hành**.

### 17.2. Feature timestamp và data lineage

Mỗi model feature nên trả lời:

1. **Entity grain** của nguồn là gì?
2. **Event time** của bản ghi là gì?
3. **Ingestion/availability time** là gì?
4. **Effective date** và **known_at/approved_at** là khi nào?
5. **Forecast origin** có xảy ra sau known_at và sau watermark hợp lệ không?
6. Có **late-arriving correction** làm thay đổi lịch sử sau khi dự báo phát hành không?
7. Đã thống nhất **timezone local-day**, cách gắn tuần và ngày nghỉ chưa?

Ví dụ: kế hoạch promo bật vào 27/04 có thể được phê duyệt ngày 20/04. Khi phát hành forecast sau 26/04, feature hợp lệ. Nhưng nếu promotion được thêm vào ngày **28/04 sau khi đã phát hành forecast 27/04–03/05**, không được retroactively thêm vào vintage forecast cũ.

### 17.3. SQL logic minh họa as-of join

Đoạn sau là **pseudocode theo kiểu SQL có window functions**; cần điều chỉnh DATE/TIMESTAMP và cú pháp timezone/QUALIFY cho warehouse. Mục tiêu là lấy **kế hoạch mới nhất đã biết trước forecast origin**, không phải kế hoạch cuối cùng sau này.

~~~sql
-- :origin_utc is the forecast issue timestamp.
-- Only approved plans known by the origin are eligible.
WITH eligible_plan_versions AS (
    SELECT
        store_id,
        target_local_date,
        planned_promo_flag,
        approved_at_utc,
        plan_version,
        ROW_NUMBER() OVER (
            PARTITION BY store_id, target_local_date
            ORDER BY approved_at_utc DESC, plan_version DESC
        ) AS version_rank
    FROM promotion_plan_history
    WHERE approved_at_utc <= :origin_utc
),
asof_plan AS (
    SELECT
        store_id,
        target_local_date,
        planned_promo_flag,
        approved_at_utc,
        plan_version
    FROM eligible_plan_versions
    WHERE version_rank = 1
)
SELECT
    c.store_id,
    c.local_date,
    c.day_of_week,
    c.calendar_version,
    p.planned_promo_flag,
    p.approved_at_utc,
    p.plan_version
FROM future_business_calendar AS c
LEFT JOIN asof_plan AS p
    ON c.store_id = p.store_id
   AND c.local_date = p.target_local_date
WHERE c.store_id = 'STORE-FORECAST-01'
  AND c.local_date >= :target_start_date
  AND c.local_date < :target_end_exclusive;
~~~

**Điểm cần xác minh:** Nếu không có plan row, nó là **no promo confirmed** hay **missing plan information**? Không tự COALESCE NULL thành 0 khi planning source có thể chưa đồng bộ. Nên có **calendar snapshot completeness** và **promo-plan coverage** kiểm tra riêng. Nếu plan_version có nhiều cập nhật cùng approved_at, cần deterministic tie-break theo event ID hoặc revision sequence đáng tin.

### 17.4. Kết nối target thực phải kiểm tra grain

Một daily actual hợp lệ có thể được tổng hợp từ order facts:

~~~sql
-- Pseudocode: requires source-specific local-date conversion.
SELECT
    store_id,
    completed_local_date,
    COUNT(DISTINCT order_id) AS completed_orders
FROM verified_completed_order_facts
WHERE completed_local_date >= DATE '2026-01-05'
  AND completed_local_date < DATE '2026-04-27'
  AND eligible_for_forecasting = 1
GROUP BY store_id, completed_local_date;
~~~

**Không xem ngày không có row là zero ngay**. Cần LEFT JOIN expected calendar và source completeness, kiểm tra cửa hàng mở/đóng và data watermark trước khi fill zero hợp lệ. Nếu một order có nhiều event retries hoặc line items, COUNT(*) không phải unique completed orders.

### 17.5. Biến lag phải tính theo đúng ngày và đúng nguồn

Trước khi shift:

- Sắp xếp theo **store_id, local_date**, không theo ingestion order.
- Giữ đủ ngày lịch, bao gồm **zero thật và NA nếu thiếu**, tránh shift qua khoảng trống mà không biết.
- Nếu phân tích **7 calendar-day lag**, thì lag7 là cùng thứ tuần trước trên daily grid.
- Với **business-day lag**, cần tính theo lịch hoạt động đúng site và đặt tên khác.
- Nếu có nhiều stores, phải groupby từng store trước khi shift, tránh lấy lag1 của cửa hàng A làm lag1 của B.
- Nếu days được backfill, lưu lại model-training source version và tính lại features theo policy, không sửa silent.

### 17.6. Missing y lan sang lags như thế nào?

**Tình huống QA độc lập:** Giả sử nguồn daily actual tại t69 bị thiếu. Cột lag1 của t70 sẽ thiếu, và cột lag7 của t76 cũng thiếu. Dùng giá trị actual tương lai để nội suy lỗ hổng này có nguy cơ **rò rỉ thông tin** nếu quá trình dự báo lúc đó không có dữ liệu.

~~~python
# QA scenario only: do not mutate the original fixture.
qa_hist = hist[["date", "t", "y"]].copy()
qa_hist.loc[qa_hist["t"].eq(69), "y"] = np.nan
qa_hist["lag1"] = qa_hist["y"].shift(1)
qa_hist["lag7"] = qa_hist["y"].shift(7)
assert pd.isna(qa_hist.loc[69, "y"])
assert pd.isna(qa_hist.loc[70, "lag1"])
assert pd.isna(qa_hist.loc[76, "lag7"])
print(qa_hist.loc[68:76].to_string(index=False))
~~~

Không gán 0 tùy tiện vào ngày missing rồi coi nó là doanh số 0. Các lựa chọn như lùi origin về last complete day, impute theo thông tin đã có và gắn missingness mask, hoặc không phát hành forecast cho kỳ chưa đủ data đều cần **policy và đánh giá ngoài mẫu**.

## 18. Chẩn đoán hồi quy sau khi có forecast backtest

### 18.1. Residual patterns có thể cho biết model thiếu gì?

Ở train, residual \(r_t=y_t-\widehat y_t\). Ở test ngoài mẫu, residual \(e_t=y_t-\widehat y_{t|T}\) chịu ảnh hưởng cả mô hình và recursive error propagation.

| Dấu hiệu | Diễn giải khả dĩ | Hành động kiểm tra |
| --- | --- | --- |
| Sai số lặp lại mỗi thứ Hai | Chưa bắt weekday effect hoặc store schedule | Slices theo weekday, holiday overlap |
| Underforecast sau promo | Lag effect, promo schedule hoặc spillover chưa model | Promo as-of, interaction, horizon effect |
| Overforecast sau một ngày nhu cầu thấp | Recursive lag1 propagation | So error by horizon và direct model |
| Residual autocorrelation lag7 | Weekly pattern chưa được giải thích đủ | ACF residual, lag/seasonal features |
| Residual variance tăng với demand | Count heteroskedasticity | Poisson/negative binomial, variance scaling |
| Forecast âm trước clipping | OLS không ràng buộc count >=0 | Log-link count regression hoặc business constraint |
| Bias tăng dần theo tháng | Concept drift, trend/specification change | Rolling-origin theo thời gian, refit/change-point |
| Model tốt ở train, kém ở test | Overfit hoặc leakage/regime shift | Baseline, simpler features, data audit |
| Promo coefficient đổi dấu mạnh | Feature correlation, ít promo observations | More time spans, regularization, scenario risk |

### 18.2. Một kiểm tra residual train chỉ để chẩn đoán

~~~python
train_fit_values = model_initial.predict(
    train_rows[FEATURES]
)
train_residuals = (
    train_rows["y"].to_numpy(dtype=float) -
    train_fit_values
)
assert len(train_residuals) == 63
assert np.isfinite(train_residuals).all()

def sample_autocorr(values, lag):
    a = np.asarray(values, dtype=float)
    if lag < 1 or len(a) <= lag:
        return np.nan
    x = a[:-lag] - np.mean(a[:-lag])
    z = a[lag:] - np.mean(a[lag:])
    denom = np.sqrt((x*x).sum() * (z*z).sum())
    return float((x*z).sum()/denom) if denom else np.nan

print({
    "train_residual_sd": float(np.std(train_residuals, ddof=1)),
    "train_residual_corr_lag1": sample_autocorr(
        train_residuals, 1
    ),
    "train_residual_corr_lag7": sample_autocorr(
        train_residuals, 7
    ),
})
~~~

Đây chỉ là **descriptive diagnostics** trên train, không phải formal test với p-value đã kiểm chứng. Residual train thường nhỏ hơn lỗi forecast 7 ngày ngoài mẫu; đừng dùng training standard deviation để tuyên bố interval 90% có coverage thực.

### 18.3. Trend và đa cộng tuyến

Một data generation có \(0{,}03t\) làm xu hướng nhỏ; nhưng trong thực tế:

- Promo thường rơi cuối tuần, khiến **promo_plan và weekday dummies tương quan**.
- Lag1 và lag7 có thể tương quan rất mạnh.
- Thứ trong tuần, holiday, planned closure và campaign có interactions.
- Product launch thay đổi regime sau một ngày, trend tuyến tính cũ có thể vô nghĩa.

OLS vẫn có thể dự báo được khi coefficients không dễ diễn giải, nhưng **extrapolation** và scenario analysis nhạy. Nên kiểm tra condition number/feature distributions, dùng Ridge hoặc giảm features, kiểm tra promotions qua nhiều cycles.

### 18.4. Có nên dùng Poisson/negative binomial thay LinearRegression?

Với count target \(y_t\ge0\), hồi quy tuyến tính có thể dự đoán âm (mã demo phải clip), sai số có thể tăng theo mean. Một **Poisson GLM log link**:

\[
\mathbb E[y_t\mid x_t]=\exp(\beta_0+\beta^\top x_t)
\]

đảm bảo mean dương, nhưng cần đánh giá dispersion, excess zeros, autocorrelation và calibration. Negative binomial có thể phù hợp khi overdispersion, song không tự giải quyết data leakage hoặc known-future covariates. **Lựa chọn model family phải dựa trên target, loss và time-aware validation**, không dựa tên thuật toán.

### 18.5. Không dùng target transform mà quên đổi ngược

Nếu fit regression trên \(\log(1+y)\):

- Prediction ở log scale cần **inverse transform** để về đơn/ngày.
- \(\exp(\widehat{\log(1+y)})-1\) thường không trực tiếp bằng conditional mean trên original scale do Jensen's inequality; có thể cần bias correction nếu mục tiêu là mean count.
- Metrics phải tính trên **original units** phù hợp với staffing.
- Không log-transform âm counts hoặc bỏ quên zero.

Trong fixture ta giữ **identity scale** để minh họa lags/known exog trước; không mặc định mô hình này là lựa chọn production tốt nhất.

## 19. Quy trình thực tế: từ câu hỏi tới forecast có thể kiểm toán

### 19.1. Bảy bước không nên đảo thứ tự

**Bước 1 — Chốt target và hành động.** Ví dụ cần số đơn **hoàn tất** (không phải số đơn tạo), theo store-local day, để lên ca cho tuần tới. Xác định cost của thiếu và thừa công suất, service level cần giữ.

**Bước 2 — Chốt horizon/cadence.** Dự báo **một lần Chủ nhật cho 7 ngày** khác dự báo lại mỗi ngày. Horizon quyết định lags nào được phép dùng và metric đánh giá.

**Bước 3 — Chốt data contract.** Lịch store, timezone, ngày nghỉ, watermark; phân biệt zero thật với missing, planned exog với realized exog. Tạo ma trận availability theo forecast origin.

**Bước 4 — Tạo baseline.** Seasonal naïve cùng thứ tuần trước, rolling mean hoặc simple calendar average; baseline cũng phải được dự báo **đúng horizon**.

**Bước 5 — Huấn luyện có kiểm soát.** Dùng weekday dummies, lag1/lag7 và các exog plan biết trước; fit chỉ train, kiểm tra features và lags không chứa target/future.

**Bước 6 — Backtesting/selection.** Chọn model trên rolling validation, refit theo protocol, chấm holdout test với MAE/bias/WAPE và slice. Không chỉ báo training R².

**Bước 7 — Publish & monitor.** Forecast records phải lưu origin, model version, calendar/promo plan vintage, unit, scenario; so actual sau khi dữ liệu chốt; cảnh báo drift, source lag và các exog plan changes.

### 19.2. Mẫu báo cáo kết quả không thổi phồng

> **Bài toán:** Dự báo số đơn hoàn tất/ngày cho STORE-FORECAST-01, horizon 7 ngày phát hành mỗi Chủ nhật cuối ngày, timezone Asia/Ho_Chi_Minh.
>
> **Input:** Weekday, lag1, lag7, index xu hướng và lịch promo/sự kiện đã phê duyệt tại forecast origin. Actual chỉ dùng đến ngày có dữ liệu hoàn chỉnh, không dùng actual trong forecast horizon.
>
> **Phương pháp:** Seasonal naïve benchmark và linear regression với lagged target. Validation gồm ba origins 70/77/84; lựa chọn model theo MAE validation; test gồm ba origins 91/98/105 với model selection đã khóa. Refit trên lịch sử đến hết 26/04/2026 trước khi dự báo 27/04–03/05.
>
> **Kết quả:** Điền số MAE, RMSE, WAPE, bias và daily forecasts **sau khi thực thi mã**; không tự bịa trước giá trị. Có bảng horizon, weekday và cảnh báo sample chỉ có ba backtest origins trên mỗi đoạn.
>
> **Giới hạn:** Dữ liệu giả định, planned promo/special event được giả định biết trước; mọi hiệu ứng promo là associational. Nếu lịch bị đổi, nguồn y trễ hoặc thay đổi định nghĩa order, cần phát hành vintage/forecast mới. Interval minh họa chưa có coverage guarantee.
>
> **Hành động:** Operations có thể dùng point forecast và các scenarios như input ban đầu cho capacity planning, nhưng chỉ chốt staffing khi đã xét giờ cao điểm, SLA, bất định nhu cầu và chi phí under/overforecast.

### 19.3. Quyền truy cập và bảo vệ dữ liệu

Trong production, order-level logs có thể có **customer_id, địa chỉ giao hàng, payment reference, thiết bị và thông tin cá nhân**. Dự báo store-day counts thường chỉ cần số liệu tổng hợp và calendar/plan có quyền truy cập phù hợp. Nên:

- Không xuất dữ liệu thanh toán hoặc địa chỉ khách vào notebook cho việc tính lag daily counts nếu không cần.
- Dùng **pseudonymous IDs, aggregation, role-based access** và privacy policy.
- Gắn quyền đọc **promotion plan tương lai** nếu đây là thông tin chiến lược chưa công bố.
- Kiểm tra khi nhóm store nhỏ có thể suy ngược hợp đồng hoặc doanh thu khách lớn.
- Lưu audit trail của các bản forecast/campaign plan có thể ảnh hưởng quyết định kinh doanh.

**Tính chính xác dự báo không biện minh việc truy cập dữ liệu cá nhân vượt mục đích.**

## 20. Lỗi thường gặp khi dùng calendar, lag và known exog

| Lỗi | Vì sao nguy hiểm | Cách xử lý |
| --- | --- | --- |
| **Random train/test split** | Train nhìn thấy quan sát tương lai hơn test | Chronological/rolling-origin split |
| **Forecast 7 ngày nhưng dùng actual lag1 của ngày 2–7** | Oracle leakage | Recursive predictions hoặc direct horizon features |
| **Tạo rolling mean chưa shift(1)** | Cửa sổ chứa chính target y_t | Shift target trước rolling |
| **Đo hiện tại bằng actual sau forecast origin** | Sai availability | As-of data watermark |
| **Sử dụng final promo plan trong historical backtest** | Biết lịch đã sửa sau này | Plan vintage known_at≤origin |
| **Dùng realized spend thay approved budget** | Tương lai chưa biết | Known plan hoặc separate spend forecast |
| **Dùng actual weather ngày mai** | Dữ liệu hậu nghiệm | Weather forecast vintage/scenario |
| **Coi mọi holiday planned nhưng thực ra đóng cửa đột xuất** | Unexpected shock bị “biết trước” giả | Planned vs actual events |
| **Sai timezone của daily bucket** | Lag7 và weekday dummies lệch ngày | Convert event UTC→local date trước aggregate |
| **Không có calendar spine** | Missing days bị lược khỏi shift | Expected grid + completeness flags |
| **Fill missing y bằng 0 vô căn cứ** | Tạo demand dips giả | Source QA, keep NA, impute có kiểm soát |
| **Sai lag theo store** | Lag của store khác | Sort/groupby entity |
| **Lag business-day với lag calendar-day bị nhầm** | Mẫu hình tuần sai | Ghi rõ đơn vị lag và expected calendar |
| **Intercept + 7 weekday dummies** | Perfect multicollinearity | 6 dummies + intercept hoặc không intercept |
| **Promo luôn trùng weekend** | Coefficients không nhận dạng rõ | More variation, regularization, interpretation caveat |
| **Lựa chọn 100 features với 63 train rows** | Overfit cao, unstable forecast | Baseline/simpler model/regularization |
| **Training R² cao nên khỏi cần backtest** | Fit quá khứ không đo forecast future | Rolling-origin test theo đúng horizon |
| **Refit bằng test rồi chấm cùng test** | Data leakage trong model selection | Freeze selection, refit pre-origin only |
| **Tuning trên test** | Holdout không còn độc lập | Chốt model bằng validation |
| **Dùng one-step score báo 7-day performance** | Khác thông tin được biết ở origin | Multi-step backtest theo cadence thực |
| **Dùng MAPE khi y=0** | Chia 0, vô hạn/undefined | MAE/RMSE/WAPE có guardrail |
| **WAPE nhỏ ở volume cao rồi gọi mọi store đều tốt** | Large stores lấn small stores | Slice by store, horizon, event |
| **Không kiểm tra bias** | Underforecast nguy hiểm cho staffing | Signed error và asymmetric loss |
| **Forecast âm nhưng không đánh dấu** | OLS không phù hợp count constraint | Clip có giải thích hoặc count GLM |
| **Làm tròn từng bước đệ quy** | Làm tròn sai số lan truyền | Giữ float để recursion, làm tròn cuối |
| **Cộng prediction interval từ OLS iid như chắc chắn 90%** | Serial dependence và exog uncertainty | Calibrate/backtest interval coverage |
| **Tổng forecast tuần được gọi là guaranteed volume** | Point forecast không chắc chắn | Scenario/capacity buffer/risk policy |
| **Coi promo coefficient là causal lift** | Promotion targeting confounding | Experiment/causal design riêng |
| **Không lưu forecast vintage** | Không phân biệt dự báo gốc vs chỉnh sau | Store origin, model, plan versions |
| **Không phát hiện measurement regime change** | Logger/schema đổi tạo forecast drift | Metadata/monitoring/changepoint review |
| **Không theo dõi feature availability** | Production chạy thiếu exog | Coverage checks/fallback rules |
| **Bỏ baseline vì hồi quy “hiện đại hơn”** | Mô hình phức tạp có thể kém hơn | Compare seasonal naïve |

## 21. Checklist trước khi phát hành một hồi quy dự báo

### 21.1. Định nghĩa bài toán

- [ ] Target **completed orders/ngày** có nguồn/eligibility rõ, count không âm.
- [ ] Timezone **Asia/Ho_Chi_Minh** theo store-local day và event timestamps đúng.
- [ ] Forecast origin, horizon **7 ngày** và cadence **chủ nhật sau data cutoff** rõ.
- [ ] Định nghĩa lost capacity và loss khi under/overforecast.
- [ ] Target y chỉ có tới **ngày đã hoàn chỉnh**, không có actual tương lai trong features.
- [ ] Calendar 7-day operation/holiday plans phản ánh đúng target/store.

### 21.2. Feature engineering

- [ ] Lags tính theo cùng entity/store, sắp xếp đúng ngày, không nhảy qua missing slots.
- [ ] lag1 và lag7 là **shift(1)/shift(7)**, không dùng hiện tại.
- [ ] Trailing features phải shift trước rolling, nếu dùng.
- [ ] Day-of-week dummies có baseline để tránh dummy trap.
- [ ] Promo plan và special events có **known_at và version as-of origin**.
- [ ] Không dùng realized spend/weather/clicks/conversions của target future.
- [ ] Có chính sách cho unknown future exog: drop, forecast exog hoặc scenarios.
- [ ] Không xuất plan đã sửa sau origin thành feature retrospective.
- [ ] Metadata feature/currency/units/timezone và missing flags đầy đủ.

### 21.3. Đánh giá ngoài mẫu

- [ ] Training 0–69, validation 70–90 và test 91–111 là các đoạn không overlap target.
- [ ] Ba origins validation **70/77/84**, ba origins test **91/98/105**, mỗi origin forecast 7 ngày.
- [ ] Trong mỗi origin, recursive lags dùng actual **trước origin** và predictions **trong horizon**.
- [ ] Seasonal naïve baseline dùng cùng forecast origin/horizon.
- [ ] Chọn regression/naïve bằng validation MAE **trước khi xem test**.
- [ ] Refit trước test chỉ với \(t<91\), refit operational với \(t<112\).
- [ ] Báo MAE/RMSE/bias/WAPE và n; không dùng MAPE vô điều kiện.
- [ ] Kiểm tra performance theo horizon, weekday, promo/special-event slices, volume thấp/cao.
- [ ] Không khẳng định “regression thắng” trước khi chạy và đọc scores.
- [ ] Nếu test không tốt, điều tra drift/leakage/specification thay vì thay model theo test rồi gọi test là độc lập.

### 21.4. Giao forecast ra quyết định

- [ ] Forecast 27/04–03/05 chỉ có **predictions**, chưa có actual y.
- [ ] Có model_version, data cutoff, calendar/promo plan version và scenario ID.
- [ ] Nếu plan thay đổi, tạo **forecast vintage mới**.
- [ ] Interval/heuristic range có nhãn calibration/coverage đúng.
- [ ] Không diễn giải promo scenario difference là causal lift đã được chứng minh.
- [ ] Capacity rule xét giờ cao điểm, staffing minimum, uncertainty và SLA.
- [ ] Theo dõi data freshness, quality flags, drift, error by horizon và change log.
- [ ] Dữ liệu order/customer và promo plan có quyền truy cập phù hợp.
- [ ] Người phụ trách Operations/Finance/Analytics đã biết rủi ro và điều kiện dùng kết quả.

## 22. Bài tập thực hành

**Bài A–D** dùng đúng dữ liệu/định nghĩa của fixture hồi quy chính hoặc ví dụ tính tay được ghi rõ. **Bài E–H** có dữ kiện tình huống độc lập; không cộng các kịch bản này vào 112 actual observations của fixture Python/R. Phần tự đối chiếu được đặt cuối mục để bạn có thể tự giải trước.

### Bài A — Nhận diện target, origin và điều kiện feature

Hệ thống cần forecast số completed orders theo ngày địa phương ở STORE-FORECAST-01 cho **27/04–03/05/2026**, phát hành sau khi dữ liệu **26/04 đã chốt**.

1. Target, grain và unit là gì?
2. Forecast horizon dài bao nhiêu ngày? Forecast origin là khi nào?
3. Tại ngày 27/04, lag1 và lag7 là actual của ngày nào?
4. Tại ngày 28/04, lag1 có được dùng actual 27/04 khi forecast cả tuần phát hành từ 26/04 không? Dùng gì thay thế?
5. Tại ngày 03/05, lag7 là actual của ngày nào? Có biết tại origin không?
6. Nếu forecast kéo dài đến **04/05** (horizon 8), lag7 ở ngày đó phải lấy từ đâu?
7. Tại sao **actual weather ngày 30/04** không là known-future exog, nhưng **ngày trong tuần 30/04** có thể biết?
8. Nếu 26/04 chưa đủ data watermark, câu “lag1 đã có” còn hợp lệ không?

### Bài B — Dùng hồi quy minh họa để tính tay

Chỉ dùng mô hình **độc lập** tại mục 4:

\[
\widehat y_t=12+0{,}6y_{t-1}
+0{,}2y_{t-7}
+5I_{Sat,t}-6I_{Sun,t}+4P_t.
\]

Tại Chủ nhật forecast origin, actual hôm nay=60, actual thứ Hai tuần trước=50, actual thứ Ba tuần trước=48. Thứ Hai tới có promo, thứ Ba không promo.

1. Dự báo thứ Hai.
2. Dự báo thứ Ba từ **cùng origin** bằng recursion.
3. Nếu không promo ngày thứ Hai, dự báo thứ Hai và thứ Ba là bao nhiêu?
4. Chênh dự báo thứ Hai và thứ Ba giữa hai kịch bản là bao nhiêu?
5. Vì sao không được làm tròn prediction thứ Hai trước khi tính prediction thứ Ba?
6. Chênh hai kịch bản có chứng minh promo **gây thêm** bốn đơn không?

### Bài C — Tạo lịch và lag đúng

Fixture chính có **112 ngày actual** từ t=0 đến t=111 và **7 ngày future** t=112–118.

1. Ngày lịch của t=0, t=111, t=112 và t=118 là gì?
2. Train có t<70 nhưng cần lag7: số training rows hợp lệ là bao nhiêu?
3. Validation và test lần lượt có target indices nào và bao nhiêu ngày?
4. Ba validation origins và ba test origins được dùng là gì?
5. Với target t=7, lag1 và lag7 là y của những index nào? Các giá trị y cụ thể là gì trong fixture?
6. Sự kiện special plan tại t=115 có **được coi là known future** trong fixture không? Tại sao?
7. Nếu có data missing ở t=69, lag1 của t=70 và lag7 của t=76 sẽ ra sao?
8. Tại sao cột lag7 không được tạo bằng **shift(-7)**?

### Bài D — Phân biệt three evaluation protocols

Ba nhóm đều báo đánh giá forecast 7 ngày:

- **Nhóm X:** Dùng y thực ngày hôm trước cho mọi ngày t trong test, kể cả các ngày 2–7 cùng block forecast.
- **Nhóm Y:** Tại mỗi Chủ nhật dùng actual trước origin, dự báo 7 ngày recursive; tuần kế tiếp cập nhật actual đã hoàn tất.
- **Nhóm Z:** Random shuffle các ngày lịch rồi huấn luyện và test, dùng actual lag7 được tạo trên toàn bộ dữ liệu.

1. Nhóm nào thực sự mô phỏng forecast 7-day issued weekly?
2. Nhóm X có thể hợp lệ với câu hỏi/delivery cadence nào?
3. Tại sao báo điểm X làm điểm forecast 7-day là leakage?
4. Nhóm Z có những rủi ro gì?
5. Nếu các rolling origins overlap, cùng target day có thể được chấm nhiều lần không? Cần ghi weighting/horizon thế nào?
6. Kể ít nhất ba đối tượng cần version/cutoff để tái tạo backtest.

### Bài E — Tính metrics không cần thư viện (tình huống độc lập)

Ba ngày actual **[10, 20, 30]** đơn; point forecast **[12, 18, 27]**.

1. Viết signed errors theo quy ước **forecast − actual**.
2. Tính **MAE**, **RMSE**, **Bias**.
3. Tính **WAPE** và đổi ra phần trăm.
4. Khi bias âm, forecast có xu hướng cao hay thấp hơn actual?
5. Nếu có ngày actual=0, MAPE của ngày đó có xác định không?
6. Nếu một mô hình có MAE thấp hơn nhưng underforecast rất nặng ở ngày peak, có đủ cơ sở chọn nó cho staffing không?
7. Với count y, linear regression có thể dự báo âm; nêu hai cách xử lý.

### Bài F — Feature nào có thể dùng? (tình huống độc lập)

Vào 20:00 ngày **26/04/2026**, team phát hành forecast 27/04–03/05:

- Lịch thứ và một dịp event 30/04 đã được duyệt ngày 01/04.
- Promo cho 27/04 được duyệt ngày 20/04, nhưng promotion cho 28/04 **chỉ được thêm vào plan ngày 28/04**.
- Actual advertising spend cho 27/04 được khóa vào 29/04.
- Forecast thời tiết cho 30/04 được phát hành ngày 26/04.
- Actual rainfall 30/04 chỉ biết sau 30/04.
- Orders actual 26/04 bị trễ ingestion tới sáng 28/04.

1. Feature calendar/special event nào hợp lệ?
2. Promo 27/04 và 28/04 có được đưa như known future trong forecast vintage 26/04 không?
3. Có được dùng advertising spend **actual** ngày 27/04 không?
4. Có thể dùng **weather forecast vintage từ 26/04** cho 30/04 không? Khác actual rainfall thế nào?
5. Nếu orders 26/04 chưa đủ vào 20:00, có thể dùng làm lag1 của 27/04 không?
6. Khi promotion 28/04 được thêm vào ngày 28/04, nên xử lý forecast vintage cũ thế nào?
7. Liệt kê metadata cần lưu để audit tình huống này.

### Bài G — Chọn baseline và đánh giá mô hình (tình huống độc lập)

Một team huấn luyện hồi quy phức tạp với 60 features trên 63 training rows. Training R²=0,98 nhưng ở validation 7-day recursive:

| Candidate | Validation MAE (đơn/ngày) | Validation Bias (đơn/ngày) |
| --- | ---: | ---: |
| **Seasonal naïve** | **5,0** | **+0,5** |
| **Regression 60 features** | **7,0** | **−3,5** |

1. Nếu rule đã chốt là chọn model có validation MAE thấp hơn, chọn model nào?
2. Vì sao training R² cao không đủ làm lý do chọn hồi quy?
3. Có nên thay test data để tune lại regression sau khi xem test không?
4. Bias −3,5 có rủi ro thế nào cho kế hoạch nhân sự?
5. Nêu hai cách cải thiện regression mà không cố tình overfit validation.
6. Nếu model được refit sau validation, có được dùng dữ liệu validation làm train trước khi chấm test không? Điều kiện?

### Bài H — Phản biện báo cáo và đề xuất cách làm

Trích một báo cáo giả định:

> “Chúng tôi dự báo một lần cho cả tuần nhưng dùng lag1 lấy từ actual mỗi ngày của tuần test. Random split cho R²=99% nên không cần seasonal naïve. Chúng tôi đưa thời tiết thực, clicks khuyến mại và actual spend của ngày dự báo vào model vì các cột này đã có trong warehouse. Các khoảng tin cậy từ residual train bảo đảm 90% đơn hàng thật nằm bên trong. Hệ số promo dương chứng minh chiến dịch chắc chắn tạo incremental orders. Từ dự báo số đơn bình quân/ngày, hãy lập tức giảm 20% nhân sự.”

1. Chỉ ra ít nhất **mười lỗi hoặc khẳng định vượt bằng chứng**.
2. Nêu pipeline đúng từ event data đến future forecasts.
3. Xây lại validation/test theo **forecast origin hằng tuần**.
4. Chọn bốn metric/slices nên công bố cạnh point forecast.
5. Nêu ít nhất ba ngoại sinh tương lai có thể dùng nếu **known_at≤origin** và ba ngoại sinh phải **dự báo/scenario**.
6. Mô tả cách đánh giá uncertainty/interval mà không tự tuyên bố coverage.
7. Đề xuất bản kết luận ba–bốn câu gửi Operations để ra quyết định có trách nhiệm.

### Tự đối chiếu

<details>
<summary>Đáp án và hướng dẫn</summary>

**Bài A.** Target là **số completed orders hợp lệ**, grain **một store×local calendar day**, đơn vị **đơn/ngày**. Origin là **sau ngày 26/04 đã được chốt**, horizon **7 ngày**. Với target 27/04, lag1=actual **26/04**, lag7=actual **20/04**. Với target 28/04, actual 27/04 chưa biết từ origin 26/04, dùng **prediction 27/04** làm lag1. Target 03/05 có lag7=actual **26/04** (đã chốt). 04/05 ở horizon8 có lag7=**prediction 27/04**. Thứ trong tuần biết theo lịch, actual weather 30/04 chưa biết; có thể dùng weather **forecast phát hành trước origin** với uncertainty. Nếu source 26/04 chưa chốt, lag1 ngày 27/04 không hợp lệ theo data availability; cần lùi last-complete-origin, nowcast hoặc thay đặc tả dự báo.

**Bài B.** Thứ Hai có promo: \(12+0,6(60)+0,2(50)+4=\boxed{62}\) đơn. Thứ Ba từ cùng origin: \(12+0,6(62)+0,2(48)=\boxed{58,8}\). Không promo thứ Hai: forecast thứ Hai \(12+36+10=\boxed{58}\); thứ Ba \(12+0,6(58)+9,6=\boxed{56,4}\). Chênh scenario **+4** vào thứ Hai và **+2,4** vào thứ Ba. Nên giữ prediction dạng float khi recursion, round cuối theo business rule; rounding giữa các bước tạo sai lệch. Coefficient promo là **mô tả có điều kiện**, không chứng minh causal lift nếu campaign targeting và covariates confounded.

**Bài C.** t0=**05/01/2026**, t111=**26/04/2026**, t112=**27/04/2026**, t118=**03/05/2026**. Train có lags hợp lệ t7..69 ⇒ **63 rows**. Validation t70..90 ⇒ **21 rows**, test t91..111 ⇒ **21 rows**. Validation origins **70,77,84**, test **91,98,105**, ba blocks 7 ngày mỗi đoạn. Target t7 có lag1 \(y_6=\boxed{31}\), lag7 \(y_0=\boxed{41}\). Special event t115 có thể dùng vì **đã được phê duyệt trước origin theo giả định fixture**; không vì đó là actual future event. Nếu target y69 missing, lag1 t70 và lag7 t76 đều **NA**. Shift(-7) lấy **giá trị của bảy ngày sau target**, gây leakage chứ không phải lag.

**Bài D.** **Y** phù hợp forecast **bảy ngày phát hành mỗi tuần**. X hợp lệ nếu mỗi ngày chỉ cần **one-step forecast** sau khi actual hôm trước đã chốt; dùng X để báo 7-day fixed-origin score gây oracle-lag leakage. Z dùng future relative dates trong train, có thể rò rỉ regimes và phá temporal generalization, dù lag được shift đúng. Origins overlap có thể tạo nhiều forecasts cho cùng target ở các horizons khác nhau; phải báo **forecast origin, horizon, weighting per origin/target** và tránh dùng các bản forecast không độc lập như các mẫu độc lập không có caveat. Metadata tối thiểu: **target/source version và watermark, feature/calendar version, promo plan known_at, model version, origin/horizon, train cutoff**.

**Bài E.** Signed errors = \([12-10,18-20,27-30]=\boxed{[+2,-2,-3]}\). \(\mathrm{MAE}=(2+2+3)/3=\boxed{7/3\approx2,3333}\) đơn/ngày. \(\mathrm{RMSE}=\sqrt{(4+4+9)/3}=\boxed{\sqrt{17/3}\approx2,3805}\). Bias \((2-2-3)/3=\boxed{-1}\) đơn/ngày, nghĩa là **underforecast trung bình**. WAPE \(7/(10+20+30)=\boxed{7/60\approx11,67\%}\). MAPE ngày actual=0 **không xác định** nếu chia cho 0. MAE nhỏ không bảo đảm staffing tốt khi peak underforecast đắt; cần asymmetric service-level cost, tail/horizon and interval coverage. Hai cách xử lý count âm: **clip/constraint có policy** hoặc dùng **Poisson/negative-binomial log-link** nếu assumptions phù hợp.

**Bài F.** Day-of-week và special event đã duyệt 01/04 hợp lệ theo giả định. Promo 27/04 duyệt 20/04 hợp lệ; promo **28/04 được thêm ngày 28/04** không có trong vintage phát hành 26/04 nên không được đưa vào. Actual advertising spend 27/04 khóa 29/04 không hợp lệ; weather **forecast vintage 26/04** có thể dùng với uncertainty nhưng **actual rainfall** không. Actual orders 26/04 chưa hoàn chỉnh 20:00 nên không được dùng như lag1 đã chốt. Khi plan 28/04 đổi, giữ forecast vintage cũ và có thể phát hành **new vintage** với issue time, scenario/version khác. Audit: origin time, target date/horizon, target watermark, approved_at, plan_version, weather issue timestamp, calendar/timezone, model/data/feature versions, published_at.

**Bài G.** Chọn **seasonal naïve** theo rule MAE validation 5<7. Training R²=0,98 không đo generalization, đặc biệt 60 features/63 rows có overfit và multicollinearity. Không tune bằng test rồi gọi test independent. Bias −3,5 nghĩa forecast thấp hơn actual trung bình **3,5 đơn/ngày**, có thể gây staffing thiếu. Cải tiến: giảm features, chọn lags/calendar có lý do, regularization, more historical data/promotions và proper weekly rolling validation. Sau khi đã khóa lựa chọn ở validation, có thể refit trên **train+validation (t<91)** trước khi test vì mọi dữ liệu đó là lịch sử tại test origin; không dùng any test targets khi refit trước origin.

**Bài H.** Lỗi/giả định thiếu: (1) dùng actual future lag1 trong 7-day forecast; (2) random split; (3) chỉ nhìn R²; (4) không có seasonal naïve; (5) actual weather tương lai; (6) clicks tương lai là hậu nghiệm; (7) actual spend tương lai; (8) chưa lưu plan/vintage/known_at; (9) residual train không bảo đảm 90% prediction coverage; (10) bỏ qua horizon-dependent recursive uncertainty; (11) promo coefficient không causal; (12) chỉ nhìn daily average, bỏ giờ cao điểm và SLA; (13) đề nghị giảm nhân sự chưa có economics/loss; (14) không kiểm tra data maturity, timezone, grain. Pipeline đúng: **dedup events→store-local calendar grid→source completeness→target daily y→lag/calendar/known-future plan as-of origin→chronological train→weekly rolling validation (70/77/84)→lock candidate→pre-test refit→weekly test (91/98/105)→refit actual t<112→future recursive 112–118→save vintage→monitor**. Metrics: MAE, RMSE, signed bias, WAPE; slices theo horizon, weekday, promo, peaks/low-volume. Known-future: weekday, approved holiday/calendar, approved promo plan, committed contract price nếu frozen. Unknown: realized weather, actual spend, actual clicks/sessions/traffic. Interval cần calibration/test nhiều origins theo horizon, kiểm tra dependence/coverage; không gọi band train-residual “guaranteed 90%”. Tóm tắt: “Dự báo tuần tới cần dùng các features biết tại origin, không sử dụng actual của ngày trong horizon làm lag. Chúng ta sẽ chọn giữa hồi quy và seasonal naïve bằng rolling validation, đo test theo MAE/bias/horizon và lưu phiên bản promo plan. Mỗi daily point forecast là ước lượng bất định, chưa chứng minh chiến dịch tạo đơn; Operations cần cân đối peak demand và SLA trước khi thay nhân sự.”

</details>

## 23. Ghi nhớ

- **Dự báo là quyết định tại một thời điểm:** xác định target, origin, horizon, data watermark và các features thực sự có thể biết **as-of origin** trước khi fit model.
- **Biến lịch** (weekday, holiday đã công bố, fiscal periods) thường future-known. **Promo plan, planned hours, special events** future-known chỉ khi lịch đã phê duyệt và được lưu đúng version.
- **Lag1/lag7** là target quá khứ; khi forecast 7 ngày cùng lúc, từ ngày 2 trở đi lag1 phải dùng **prediction trước đó**, không phải actual future. Horizon 8 có thể buộc lag7 cũng là prediction.
- **Actual weather, advertising spend, clicks, traffic hay promo outcomes của ngày tương lai** không phải known-future exog dù về sau có sẵn trong warehouse.
- **Feature engineering tránh leakage:** shift trước rolling; không dùng shift(-k); lịch và plan phải là bản được biết tại forecast origin; không tự fill missing y=0.
- **Mô hình ví dụ:** hồi quy tuyến tính với lag1, lag7, weekday dummies, promo, special event, trend; với intercept dùng **6 weekday dummies**.
- **Dữ liệu mô phỏng:** 112 actual daily counts từ 05/01–26/04/2026, 7 calendar future dates 27/04–03/05. Train có **63 rows hợp lệ**, validation **21**, test **21**.
- **Validation origins 70/77/84**, test origins **91/98/105**: mỗi origin forecast **7 ngày đệ quy**; model được chọn bằng validation MAE trước khi nhìn test.
- **Baseline seasonal naïve** và model hồi quy phải được chấm cùng origins/horizons; không tuyên bố hồi quy tốt hơn cho đến khi có test.
- **MAE, RMSE, WAPE, bias** và slice theo horizon/weekday giúp đánh giá điều kiện sử dụng; MAPE không phù hợp nếu có actual zero, training R² không đo weekly forecast performance.
- **Kịch bản promo vs no promo** là thay đổi input trong mô hình, không tự là **causal uplift**; muốn đo incremental effect cần thí nghiệm hoặc causal design thích hợp.
- **Prediction uncertainty, data lag, model drift, plan changes và cost of errors** phải được đưa vào quyết định nhân lực/công suất; point forecast không phải guarantee.
- **Versioning và quyền truy cập:** lưu model/data/calendar/promo plan versions, origin, cutoff, scenario; bảo vệ thông tin order/customer và chiến lược khuyến mại.

Trước khi phát hành một dự báo có biến lịch, lag và ngoại sinh, hãy hỏi: **“Nếu trở lại đúng thời điểm phát hành dự báo ấy, tôi có thật sự biết mọi giá trị feature đã dùng không, và sai số được đo trên đúng horizon mà doanh nghiệp sẽ ra quyết định không?”**









