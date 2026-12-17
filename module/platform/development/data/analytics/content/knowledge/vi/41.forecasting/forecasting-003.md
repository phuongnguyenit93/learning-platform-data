# Exponential smoothing cho mức, xu hướng và mùa vụ

Một nền tảng cho thuê thiết bị cần dự kiến lượng booking được xác nhận trong **12 tháng tiếp theo** để lập kế hoạch nhân sự và nguồn cung. Nếu số booking thường tăng theo năm nhưng vẫn có đỉnh vào tháng 7 và đáy đầu năm, dự báo “tháng tới bằng tháng này” có thể quá đơn giản. Ngược lại, kéo dài một tốc độ tăng cố định vĩnh viễn có thể làm ngân sách nguồn cung phình to, ngay cả khi tăng trưởng dần chậm lại.

**Exponential smoothing (làm mượt hàm mũ)** là họ phương pháp cập nhật trạng thái từ quan sát cũ với trọng số giảm dần theo tuổi dữ liệu, có thể dự báo **mức (*level*)**, **xu hướng (*trend*)** và **mùa vụ (*seasonality*)**. Ba mô hình quan trọng để nắm chắc là:

- **Simple exponential smoothing — SES:** ước lượng và cập nhật **mức**, phù hợp khi không cần thành phần xu hướng/mùa vụ rõ rệt.
- **Holt's linear trend:** cập nhật **mức + xu hướng**; biến thể **damped trend** làm đóng góp xu hướng giảm dần ở horizon xa.
- **Holt–Winters seasonal smoothing:** cập nhật **mức + xu hướng + chỉ số mùa vụ**, theo cách **additive** hoặc **multiplicative**.

Bài **“Exponential smoothing cho mức, xu hướng và mùa vụ”** thuộc chương **Dự báo**, học phần **DATA_ANALYTICS**. Mục tiêu của học phần là chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. Trong bài, người học sẽ đi từ công thức cập nhật bằng tay đến **Python/pandas/statsmodels**, đo sai số trên dữ liệu giữ lại, so với baseline và diễn giải khi nào một mô hình làm mượt không đủ tin cậy.

**Toàn bộ tên quy trình, số booking, đơn vị và giả định là dữ liệu mô phỏng độc lập để học, không phải số liệu hay thực hành thực tế của Rental App.** Bộ ví dụ chính có **48 tháng 01/2022–12/2025**, tính theo **booking confirmed/tháng** đã đóng kỳ. Tại thời điểm dự báo **31/12/2024**, analyst chỉ được biết **36 tháng 2022–2024**, phải dự báo cố định **12 tháng 2025**; 12 giá trị thực tế năm 2025 được giữ riêng để đánh giá sau khi mô hình đã chọn. Các công thức tính tay là **mini-case độc lập**, không đưa số của chúng vào 48 tháng.

**Nguyên tắc xuyên suốt:** việc phân rã thành level, trend và seasonal components là một **giả định mô hình dự báo**, không phải phân rã nguyên nhân. Một fitted model có sai số trong tập học nhỏ có thể dự báo kém; việc chọn smoothing parameters bằng chính dữ liệu test sẽ làm hỏng phép đánh giá; và một dự báo điểm không thể thay thế **khoảng bất định + chi phí quyết định sai**.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích ý nghĩa **trọng số giảm theo hàm mũ** và mức (*level*) được cập nhật qua thời gian.
2. Phân biệt **SES, Holt, Holt damped, Holt–Winters additive, Holt–Winters multiplicative**.
3. Viết công thức cập nhật level của SES và tự tính ví dụ nhỏ theo \(\alpha\).
4. Viết công thức cập nhật level/trend của Holt theo \(\alpha,\beta\).
5. Tính forecast nhiều bước của Holt và hiểu rủi ro ngoại suy tuyến tính vô hạn.
6. Hiểu damped trend bằng \(\phi\), tính tổng đóng góp xu hướng theo horizon.
7. Viết ba phương trình cập nhật của Holt–Winters additive và seasonal forecast.
8. Phân biệt seasonal effect **theo số booking tuyệt đối** với seasonal **theo tỷ lệ**.
9. Giải thích vì sao multiplicative model cần giá trị dương và làm gì khi chuỗi có zero.
10. Phân biệt thuật toán Holt–Winters với họ **ETS(error, trend, seasonal)** dạng mô hình thống kê.
11. Nêu ý nghĩa \(\alpha,\beta,\gamma,\phi\) và lý do cần ước lượng, khởi tạo, ràng buộc.
12. Xác định đúng **seasonal period** theo tần suất dữ liệu, đủ chu kỳ và kiểm calendar.
13. Thiết kế **forecast origin, horizon, train/test split** để không rò rỉ tương lai.
14. Tạo series 48 tháng tự chứa và đối soát từng mức, mùa, nhiễu giả định.
15. Fit SES/Holt/HW trên **36 tháng train**, dự báo **12 tháng test** bằng statsmodels.
16. So sánh công bằng với **naïve, seasonal-naïve** và một baseline seasonal + drift.
17. Tính **MAE, RMSE, WAPE, MASE, bias** với mẫu số và đơn vị rõ ràng.
18. Thiết kế validation theo thời gian để tuning trước khi mở holdout.
19. Kiểm residual autocorrelation, lỗi lệch theo mùa và drift/changepoint.
20. Phân biệt fitted values/one-step residuals với **out-of-sample multi-step errors**.
21. Hiểu giới hạn của prediction intervals, zero/negative forecasts và quyết định nguồn cung.
22. Đưa ra khuyến nghị mô hình dựa trên **sai số, độ ổn định, chi phí và guardrails**, không chỉ fit đẹp.
23. Phân biệt kết quả dự báo với tác động nhân quả của marketing, tăng giá hoặc cải tiến sản phẩm.

## 2. Khóa câu hỏi dự báo trước khi chọn mô hình

Câu hỏi nghiệp vụ ví dụ:

> “Vào cuối ngày 31/12/2024, chúng ta dự kiến bao nhiêu **confirmed bookings** cho từng tháng 01–12/2025? Các mô hình SES, Holt, Holt–Winters và baselines cho dự báo khác nhau thế nào; sai số của mỗi mô hình trên 12 tháng thực tế 2025 là bao nhiêu, theo horizon 1–12?”

### 2.1. Contract dữ liệu cho một bài toán forecast

| Trường | Giá trị đã chốt của case |
|---|---|
| Outcome | Count booking có sự kiện **confirmed** trong tháng |
| Grain | Một hàng/tháng, đúng một event xác nhận đầu tiên trên booking theo metric contract giả định |
| Kỳ | Calendar month, timezone báo cáo **Asia/Ho_Chi_Minh** |
| Source | Dữ liệu mô phỏng trong bài, không đọc bảng hoặc file ngoài |
| Tần suất | **Monthly**, một quan sát mỗi tháng |
| Observation range | **2022-01 đến 2025-12**, đủ 48 tháng |
| Training | **2022-01…2024-12**, 36 tháng |
| Forecast origin | **2024-12-31**, sau khi kỳ 12/2024 đã đóng |
| Forecast horizon | Tháng **2025-01…2025-12**, **h=1…12** |
| Holdout | 12 tháng 2025, **không dùng khi fit/tuning** |
| Seasonality | Có giả thuyết **m=12** vì dữ liệu monthly có pattern lặp năm |
| Reporting unit | **Booking/tháng**; số nguyên ở dữ liệu, forecast có thể không nguyên |
| Business use | Định hướng lập kế hoạch năng lực, cần thêm conversion từ booking sang supply demand |
| Evaluation | Cùng origin/horizon và test cho mọi mô hình; MAE/RMSE/bias, kiểm theo tháng |
| Limits | Nguồn cung, thay đổi chính sách, khuyến mãi, phụ thuộc các tháng chưa mô hình |

**Booking count không phải doanh thu, nhu cầu thiết bị duy nhất, số người dùng hay GMV.** Nếu một booking có thời lượng thuê 7 ngày và một booking khác chỉ 1 ngày, cùng “1 booking” có tải vận hành khác. Để lập ngân sách nguồn cung, cần thêm mô hình quy đổi booking → asset-days/capacity.

### 2.2. Forecast origin và horizon khác nhau thế nào?

- **Origin**: thời điểm cuối cùng mô hình được phép sử dụng thông tin thực tế, ở đây cuối 12/2024.
- **Horizon h=1**: dự báo 01/2025 với thông tin tới 12/2024.
- **Horizon h=12**: dự báo 12/2025 **vẫn dùng đúng thông tin tới 12/2024**.
- **Rolling one-step**: sau khi 01/2025 có actual, có thể dùng nó dự báo 02/2025; đây là **bài toán khác**, không dùng để đánh giá forecast cố định 12 bước từ 12/2024.

Một đường dự báo 2025 dùng actual 2025-11 cho 2025-12 rồi ghi “được lập từ cuối 2024” là **look-ahead leakage**.

## 3. Vì sao gọi là exponential smoothing?

Một cập nhật mức SES:

\[
\boxed{\ell_t=\alpha y_t+(1-\alpha)\ell_{t-1}},
\qquad 0<\alpha\le1.
\]

Mở rộng theo phép thế:

\[
\ell_t=\alpha y_t
+\alpha(1-\alpha)y_{t-1}
+\alpha(1-\alpha)^2y_{t-2}
+\cdots+
(1-\alpha)^t\ell_0.
\]

Với mỗi bước lùi, trọng số của quan sát cũ nhân thêm \(1-\alpha\), tức **giảm theo cấp số nhân**. Trong cửa sổ hữu hạn còn phần trọng số dành cho giá trị khởi tạo \(\ell_0\).

### 3.1. Vai trò của alpha

| \(\alpha\) | Trọng số quan sát mới | Đặc tính trực giác | Rủi ro |
|---|---:|---|---|
| **0,1** | 10% | Mượt, thay đổi chậm | Phản ứng trễ khi mức nền chuyển |
| **0,3** | 30% | Cân bằng ở ví dụ | Vẫn có độ trễ |
| **0,8** | 80% | Bắt kịp thay đổi nhanh | Nhạy với outlier/nhiễu |
| **1,0** | 100% | Level bằng quan sát mới nhất | Gần naïve, không làm mượt |

Không có một \(\alpha\) tốt cho mọi series. Tối ưu phải dựa trên **dữ liệu train và mục tiêu dự báo**, có thể cùng đánh giá về bias/robustness. Chọn \(\alpha\) vì đồ thị nhìn mượt không đồng nghĩa forecast tốt.

### 3.2. Đọc đơn vị

Nếu \(y_t\) đo **booking/tháng**, \(\ell_t\) cũng đo **booking/tháng**. \(\alpha\) không có đơn vị. Dự báo \(108,52\) booking có thể là kỳ vọng point forecast; khi cần cấp phát vật tư nguyên, quy tắc làm tròn/đệm phải nằm trong **quyết định vận hành**, không ép tất cả intermediate states thành số nguyên.

## 4. Simple Exponential Smoothing — SES

### 4.1. Công thức forecast

SES không có trend/seasonality riêng:

\[
\ell_t=\alpha y_t+(1-\alpha)\ell_{t-1}.
\]

Dự báo tại cuối t cho \(h\ge1\):

\[
\boxed{\widehat y_{t+h\mid t}=\ell_t}.
\]

Đường forecast **phẳng cho mọi horizon**. Nó có thể phù hợp với chuỗi xoay quanh một mức nền tương đối ổn định, hoặc làm baseline đơn giản; nếu dữ liệu có trend/mùa vụ rõ, SES thường để lại pattern trong errors.

### 4.2. Ví dụ nhỏ tính bằng tay — độc lập với case 48 tháng

Giả sử ba quan sát liên tiếp \(y_1=110,\ y_2=105,\ y_3=120\), level ban đầu \(\ell_0=100\), \(\alpha=0,3\).

\[
\ell_1=0,3(110)+0,7(100)=\boxed{103}.
\]

\[
\ell_2=0,3(105)+0,7(103)=\boxed{103,6}.
\]

\[
\ell_3=0,3(120)+0,7(103,6)=\boxed{108,52}.
\]

Vì thế:

\[
\widehat y_{4\mid3}=\widehat y_{5\mid3}
=\boxed{108,52}.
\]

**Không cộng ba quan sát mini-case vào tổng booking 48 tháng**. Đây là ví dụ độc lập giúp kiểm công thức.

### 4.3. SES cần những giả định thực dụng gì?

- Không có trend/mùa vụ chi phối, hoặc analyst chấp nhận forecast mức trung bình đơn giản.
- Một quá trình mức cục bộ phù hợp hơn một đường seasonal phức tạp.
- Outlier và thay đổi định nghĩa metric được kiểm trước khi fit.
- Dữ liệu đầu vào đều kỳ, không gộp tháng chưa đủ thời gian.
- Residual diagnostics không cho thấy pattern theo lịch bị bỏ sót.

Nếu SES dự báo thiếu liên tục trong khi series tăng, có thể thiếu trend; nhưng **không tự kết luận “cần Holt” chỉ từ fit trên tập train** — hãy so trên validation trong thời gian.

## 5. Holt's linear trend: mức + xu hướng

SES không thể ngoại suy slope. **Holt** thêm trạng thái **trend \(b_t\)** đo lượng booking tăng/giảm trên **một tháng**.

\[
\boxed{
\ell_t
=\alpha y_t+(1-\alpha)(\ell_{t-1}+b_{t-1})
}
\]

\[
\boxed{
b_t
=\beta(\ell_t-\ell_{t-1})
+(1-\beta)b_{t-1}
}
\]

với \(0<\alpha,\beta\le1\) trong mô tả đơn giản. Các thư viện có thể dùng ràng buộc/parametrization và estimation khác.

Dự báo Holt tuyến tính:

\[
\boxed{
\widehat y_{t+h\mid t}=\ell_t+h\,b_t
}.
\]

Nếu \(b_t=+5\) booking/tháng, dự báo h=12 cộng **60 booking** trên mức \(\ell_t\), trước khi xét mùa vụ; trong Holt đơn thuần **không có seasonal adjustment**.

### 5.1. Ví dụ tính bằng tay — độc lập

Đặt \(\ell_0=100,\ b_0=10,\ \alpha=0,4,\ \beta=0,2\), rồi quan sát \(y_1=110,\ y_2=125\).

Bước 1:

\[
\ell_1=0,4(110)+0,6(100+10)=\boxed{110},
\]

\[
b_1=0,2(110-100)+0,8(10)=\boxed{10}.
\]

Bước 2:

\[
\ell_2=0,4(125)+0,6(110+10)=\boxed{122},
\]

\[
b_2=0,2(122-110)+0,8(10)=\boxed{10,4}.
\]

Dự báo:

\[
\widehat y_{3\mid2}=122+1(10,4)=\boxed{132,4},
\]

\[
\widehat y_{4\mid2}=122+2(10,4)=\boxed{142,8}.
\]

### 5.2. Vì sao ngoại suy xu hướng thẳng có thể nguy hiểm?

Nếu tiếp tục \(+10,4\) mãi mãi, horizon h=60 tăng **624 booking** so với mức hiện tại, dù thị trường có thể bão hòa hoặc supply bị giới hạn. Holt linear là một **quy tắc extrapolate cục bộ**, không phải định luật tăng trưởng.

Holt **không xử lý mùa vụ**: nếu booking thường giảm mạnh từ tháng 8 sang tháng 12, Holt có thể lẫn mùa vụ vào xu hướng cục bộ.

## 6. Damped trend: làm giảm tác động slope ở horizon xa

Damped trend dùng hệ số \(0<\phi<1\), có thể chọn gần 1 nếu muốn giảm nhẹ:

\[
\ell_t=\alpha y_t
+(1-\alpha)(\ell_{t-1}+\phi b_{t-1}),
\]

\[
b_t=\beta(\ell_t-\ell_{t-1})
+(1-\beta)\phi b_{t-1}.
\]

Forecast:

\[
\boxed{
\widehat y_{t+h\mid t}
=\ell_t+
\left(\sum_{j=1}^{h}\phi^j\right)b_t
}.
\]

Với \(\phi=1\), tổng bằng h và trở lại Holt linear không damped. Khi \(0<\phi<1\):

\[
\sum_{j=1}^{h}\phi^j
=\frac{\phi(1-\phi^h)}{1-\phi},
\]

và giới hạn khi \(h\rightarrow\infty\):

\[
\lim_{h\to\infty}
\sum_{j=1}^{h}\phi^j
=\frac{\phi}{1-\phi}.
\]

### 6.1. Mini-case để thấy damped forecast khác Holt

Dùng \(\ell=122,\ b=10,4,\ \phi=0,8\) như **trạng thái cho trước để so hình dạng forecast** (không khẳng định nó là state ước lượng của một fit damped Holt):

- h=1: \(122+0,8\times10,4=\boxed{130,32}\).
- h=2: \(122+(0,8+0,64)\times10,4=\boxed{136,976}\).
- h→∞: \(122+[0,8/(1-0,8)]\times10,4=\boxed{163,6}\).

So với Holt linear ở cùng states: h=1 **132,4**, h=2 **142,8** và về xa tiếp tục tăng không giới hạn. Damping giúp hạn chế ngoại suy, **không đảm bảo** giá trị dự báo được chặn bởi capacity thật.

**Quan trọng:** damped trend trong mô hình fit sẽ có states \(\ell,b\) khác với Holt không damped, vì \(\phi\) tham gia cả bước cập nhật. Ví dụ trên chỉ giữ states bằng nhau để minh họa công thức forecast, không phải phép so fit thực tế.

## 7. Holt–Winters additive seasonality

Khi dữ liệu có xu hướng và seasonal pattern với **biên độ gần như cố định theo số booking**, mô hình cộng seasonal component.

Với \(m\) quan sát trên một vòng mùa vụ (monthly m=12), trạng thái:

- \(\ell_t\): level mới nhất.
- \(b_t\): slope mỗi tháng.
- \(s_t\): seasonal offset của vị trí tháng, có thể dương/âm.

Cập nhật một dạng truyền thống:

\[
\boxed{
\ell_t
=\alpha(y_t-s_{t-m})
+(1-\alpha)(\ell_{t-1}+b_{t-1})
}
\]

\[
\boxed{
b_t=\beta(\ell_t-\ell_{t-1})
+(1-\beta)b_{t-1}
}
\]

\[
\boxed{
s_t=\gamma(y_t-\ell_t)
+(1-\gamma)s_{t-m}
}
\]

với các trạng thái seasonal cũ được **khởi tạo đủ một vòng**. Đây là dạng **additive Holt–Winters recursion không damped**, với cách định nghĩa \(\beta,\gamma\) cụ thể; một số tài liệu/thư viện dùng **ký hiệu \( \beta^*,\gamma^*\)** hoặc cập nhật seasonal theo level/trend trước khi cập nhật, nên không so hệ số theo tên mà bỏ công thức.

Forecast:

\[
\boxed{
\widehat y_{t+h\mid t}
=\ell_t+h b_t+
s_{t+h-m\lceil h/m\rceil}
}
\quad(h=1,2,\ldots).
\]

Subscript seasonal chọn **mẫu mùa gần nhất** tương ứng với tháng target; hệ số trần \(\lceil h/m\rceil\) chỉ giúp vòng chỉ số quay về đúng m vị trí. Với h=1, dùng seasonal state ở tháng tương ứng của năm trước; với h=12, dùng index tháng hiện tại.

### 7.1. Ví dụ một lần cập nhật additive (m=4) — độc lập

Giả sử một chu kỳ 4 quý có **seasonal offsets** \((-10,0,+15,-5)\), tổng 0. Trước khi quan sát quý 1 mới, level \(\ell_0=100\), slope \(b_0=5\), offset cùng quý năm trước \(s_{1-4}=-10\). Dùng \(\alpha=0,4,\beta=0,2,\gamma=0,3\), quan sát mới \(y_1=98\).

\[
\ell_1=0,4(98-(-10))
+0,6(100+5)
=43,2+63
=\boxed{106,2}.
\]

\[
b_1=0,2(106,2-100)
+0,8(5)=1,24+4
=\boxed{5,24}.
\]

\[
s_1=0,3(98-106,2)
+0,7(-10)
=-2,46-7
=\boxed{-9,46}.
\]

Nếu seasonal offset của **quý 2** từ vòng trước là 0, dự báo quý kế:

\[
\widehat y_{2\mid1}
=106,2+5,24+0
=\boxed{111,44}.
\]

**Lưu ý chỉ số mùa vụ trong mini-case:** m=4, không phải m=12 của chuỗi chính. Các states được đặt sẵn để tập thao tác; trong fit thực tế, chúng được khởi tạo/ước lượng theo thuật toán.

### 7.2. Additive hợp khi biên độ mùa vụ tương đối cố định

Giả sử mức nền tăng từ 400 tới 600 booking/tháng, nhưng tháng 7 luôn cao hơn khoảng **65 booking** so với level. Offset +65 là additive. Còn nếu tháng 7 luôn cao hơn khoảng **15%** level, seasonal effect tuyệt đối sẽ tăng khi level tăng — có thể phù hợp mô hình multiplicative hơn.

## 8. Holt–Winters multiplicative seasonality

Khi seasonal swings tỷ lệ với level, dùng \(s_t>0\) như hệ số:

\[
\boxed{
\ell_t
=\alpha\frac{y_t}{s_{t-m}}
+(1-\alpha)(\ell_{t-1}+b_{t-1})
}
\]

\[
\boxed{
b_t=\beta(\ell_t-\ell_{t-1})
+(1-\beta)b_{t-1}
}
\]

\[
\boxed{
s_t=\gamma\frac{y_t}{\ell_t}
+(1-\gamma)s_{t-m}
}
\]

Forecast:

\[
\boxed{
\widehat y_{t+h\mid t}
=(\ell_t+h b_t)\,
s_{t+h-m\lceil h/m\rceil}
}.
\]

Đây là **multiplicative seasonal** với **additive trend**. “Multiplicative seasonality” **không đồng nghĩa** mọi thành phần phải nhân với nhau: trend cũng có thể là additive hoặc multiplicative tùy cấu hình và điều kiện dữ liệu.

### 8.1. Ví dụ tỷ lệ mùa vụ

Với level 500 booking và hệ số tháng cao điểm **1,20**:

\[
500\times1,20=\boxed{600}.
\]

Nếu level tăng lên 700 và factor vẫn 1,20:

\[
700\times1,20=\boxed{840}.
\]

Mức lệch tuyệt đối so level tăng từ **+100** lên **+140** booking. Trái lại, seasonal additive +100 sẽ cho 600 và 800 ở hai levels tương ứng.

### 8.2. Phải xử lý zero và giá trị không dương

Một series **có 0 booking hợp lệ** có thể không phù hợp trực tiếp với Holt–Winters multiplicative vì phép chia \(y_t/s_{t-m}\), ước lượng seasonal factor và likelihood liên quan giá trị dương có giới hạn. Trong nhiều thư viện (bao gồm họ Holt-Winters cổ điển) dữ liệu không dương bị từ chối cho mô hình nhân.

Không tự **cộng 1 vào count** rồi giữ nguyên cách diễn giải mô hình. Những lựa chọn:

- Dùng **additive** với kiểm forecast âm và phương án hiệu chỉnh quyết định.
- Gộp grain phù hợp hơn **nếu có lý do nghiệp vụ** (ví dụ weekly thay daily cho sparse count).
- Dùng **Poisson/negative-binomial time-series** hoặc mô hình intermittent demand khi số lượng hiếm.
- Dùng log/Box–Cox **chỉ khi điều kiện đúng**, báo phương pháp biến đổi và back-transform.

**Một phép nhân seasonal hợp số học không chứng minh uncertainty hay causal drivers đã được mô hình hóa.**

## 9. Bảng chọn SES, Holt, Holt–Winters và ETS

| Mô hình | Level | Trend | Seasonality | Dạng forecast | Điểm cần kiểm |
|---|---|---|---|---|---|
| **SES** | Có | Không | Không | Phẳng theo horizon | Trend/mùa vụ bỏ sót |
| **Holt additive trend** | Có | Tuyến tính | Không | Đường thẳng | Ngoại suy xa |
| **Holt damped** | Có | Damped | Không | Xu hướng tiến tới trần theo state | \(\phi\), horizon |
| **HW additive** | Có | Tùy chọn | Offset số lượng | Trend + seasonal offset | Biên độ theo count |
| **HW multiplicative seasonal** | Có | Tùy chọn | Seasonal ratio | Level/trend × seasonal factor | Zero/âm, tỷ lệ |
| **ETS state-space** | Có | N/A/Ad… | N/A/M… | Model với error specification | Likelihood, intervals, error type |

Ký pháp **ETS(E,T,S)** nói về **Error**, **Trend**, **Seasonality**. Ví dụ:

- **ETS(A,N,N)**: lỗi cộng, không trend, không seasonality, quan hệ gần SES dạng innovations.
- **ETS(A,A,N)**: lỗi cộng, trend cộng, không seasonal, gần Holt.
- **ETS(A,Ad,A)**: lỗi cộng, trend cộng có damping, seasonal cộng.
- **ETS(M,A,M)**: lỗi nhân, trend cộng, seasonal nhân (đòi đầu vào và states hợp lệ).

**Đừng gộp hai khái niệm:** “Holt–Winters additive” thường nhắc cách thêm seasonal offsets; **ETS error type** xác định giả định stochastic/likelihood và có ảnh hưởng đến phân phối dự báo. Thuật toán Holt–Winters fit bằng bình phương sai số trong một API **không tự cho prediction intervals đã hiệu chuẩn**. Với yêu cầu khoảng dự báo, cân nhắc một mô hình ETS state-space có forecast distribution, mô hình xác suất khác, hoặc backtest/calibration ngoài mẫu thích hợp.

## 10. Các tham số và trạng thái cần quản trị

| Ký hiệu | Vai trò | Đơn vị | Diễn giải |
|---|---|---|---|
| \(\alpha\) | Cập nhật level | Không | Độ nhạy với quan sát mới |
| \(\beta\) | Cập nhật slope | Không | Độ nhạy của trend |
| \(\gamma\) | Cập nhật seasonal | Không | Độ nhạy pattern mùa |
| \(\phi\) | Damping slope | Không | Làm đóng góp trend xa nhỏ dần |
| \(\ell_t\) | Level | Booking/tháng | Mức nền tại t |
| \(b_t\) | Slope | Booking/tháng mỗi bước | Thay đổi level qua mỗi kỳ |
| \(s_t\) additive | Seasonal offset | Booking | Chênh so mức nền |
| \(s_t\) multiplicative | Seasonal ratio | Không | Hệ số nhân |
| \(m\) | Số quan sát một vòng | Quan sát | Monthly m=12 cho một năm |
| \(h\) | Forecast horizon | Tháng | Số bước sau origin |

Có thể thấy \(\alpha,\beta,\gamma\) trong khoảng 0–1, nhưng optimizer có thể đặt ràng buộc chéo hoặc tham số hóa khác để đảm bảo stable states. **Không suy kết quả tự động chỉ từ giá trị một hệ số.** Nhìn vào errors, model assumptions và stability cũng quan trọng.

### 10.1. Khởi tạo trạng thái

Cần xác định \(\ell_0,b_0,s_{-m+1},\ldots,s_0\). Các cách thường gặp:

- **Heuristic initialization:** level từ trung bình một vòng, slope từ chênh trung bình các vòng, seasonal offsets từ seasonal averages.
- **Estimated initialization:** để optimizer ước lượng states cùng smoothing parameters, với ràng buộc/điều kiện.
- **Known initialization:** truyền states đã được xác minh trong một tình huống giả định đặc biệt.

Với monthly seasonality m=12, thường cần **ít nhất hai vòng** để khởi tạo pattern theo cách heuristic quen thuộc; 36 tháng train chỉ có **ba vòng**, nên mô hình seasonal linh hoạt có rủi ro overfit. Cần kiểm ổn định parameters, không xem default optimizer như hộp đen.

### 10.2. Chuẩn hóa seasonal indices

Additive seasonal offsets có thể được đặt ràng buộc:

\[
\sum_{j=1}^{m}s_j=0.
\]

Multiplicative factors thường được chuẩn hóa có trung bình quanh 1:

\[
\frac1m\sum_{j=1}^{m}s_j=1.
\]

Đây là **quy ước để nhận dạng level/seasonal states**, không phải “mùa vụ thật” phải tự tổng 0 hay trung bình 1. Different initialization algorithms có thể dùng conventions/constraints khác nhau; khi chuyển thư viện không nên copy states mà không kiểm định nghĩa.

## 11. Ví dụ dữ liệu mô phỏng 48 tháng: level tăng, mùa vụ cố định

Để có số liệu tự chứa và có thể đối chiếu:

\[
\boxed{
Y_t=(400+5t)+S_{t\bmod12}+R_t,
\quad t=0,\ldots,47.
}
\]

- \(t=0\) ứng với **2022-01**; \(t=47\) ứng với **2025-12**.
- \(400+5t\) là **đường mức nền tuyến tính đặt sẵn**: tăng 5 booking mỗi tháng, không phải Holt fit.
- \(S_{t\bmod12}\) là seasonal offset **được đặt sẵn** theo tháng, lặp đúng bốn năm.
- \(R_t\) là 48 số dao động nhỏ **được định sẵn**, tổng 0; không được giả định iid/white noise chỉ từ đó.
- \(Y_t\) là số **booking confirmed** giả định, luôn dương/nguyên trong bài.
- Khi fit SES/Holt/HW, chỉ sử dụng **Y của train**, **không dùng cột mức nền và seasonality gốc làm features**.

### 11.1. Một vòng mùa vụ additive

| Tháng | Seasonal offset \(S_m\), booking | Ý nghĩa |
|---|---:|---|
| 01 | **−60** | Mức nền −60 |
| 02 | **−50** | Mức nền −50 |
| 03 | **−20** | Mức nền −20 |
| 04 | **0** | Ngang mức nền |
| 05 | **+15** | Mức nền +15 |
| 06 | **+40** | Mức nền +40 |
| 07 | **+65** | Mức nền +65 |
| 08 | **+50** | Mức nền +50 |
| 09 | **+20** | Mức nền +20 |
| 10 | **0** | Ngang mức nền |
| 11 | **−25** | Mức nền −25 |
| 12 | **−35** | Mức nền −35 |
| **Tổng** | **0** | Quy ước chuẩn hóa additive |

Ở đây **biên độ mùa vụ theo số booking** không tăng khi mức nền tăng. Vì vậy cơ chế sinh **nghiêng về HW additive**, nhưng một thuật toán khác có thể dự báo tốt trong một test ngắn; không đánh giá model chỉ vì biết rule tạo dữ liệu.

### 11.2. Phần dao động nhỏ theo năm

~~~text
2022: -8, +5, -2, +7, -4, +3, +10, -6, +5, -3, +2, -9
2023: +6, -7, +4, -4, +8, -5, +2, -3, +9, -1, -6, -3
2024: +3, -5, +7, -9, +4, -2, +6, -4, +5, -1, -3, -1
2025: -2, +7, -4, +8, -6, +5, -3, +9, -7, +4, -5, -6
~~~

Tổng 48 số \(R_t=0\); tổng mỗi năm cũng bằng 0. Chúng **được cố tình chọn** để kết quả năm dễ kiểm tay; ngoài đời không có lý do residual phải tổng bằng 0 mỗi năm.

### 11.3. Một số kỳ kiểm tay

| Kỳ | t | Level giả định \(400+5t\) | \(S_t\) | \(R_t\) | Observed \(Y_t\) |
|---|---:|---:|---:|---:|---:|
| 2022-01 | 0 | 400 | −60 | −8 | **332** |
| 2022-02 | 1 | 405 | −50 | +5 | **360** |
| 2022-07 | 6 | 430 | +65 | +10 | **505** |
| 2022-12 | 11 | 455 | −35 | −9 | **411** |
| 2023-01 | 12 | 460 | −60 | +6 | **406** |
| 2023-07 | 18 | 490 | +65 | +2 | **557** |
| 2023-12 | 23 | 515 | −35 | −3 | **477** |
| 2024-01 | 24 | 520 | −60 | +3 | **463** |
| 2024-07 | 30 | 550 | +65 | +6 | **621** |
| 2024-12 | 35 | 575 | −35 | −1 | **539** |
| 2025-01 | 36 | 580 | −60 | −2 | **518** |
| 2025-07 | 42 | 610 | +65 | −3 | **672** |
| 2025-12 | 47 | 635 | −35 | −6 | **594** |

Ví dụ tháng 01/2022:

\[
400-60-8=\boxed{332}.
\]

Tháng 07/2025:

\[
610+65-3=\boxed{672}.
\]

**Không suy từ các con số giả định rằng trend thật của một công ty ngoài đời tăng 5 booking/tháng.** Đường mức nền ở đây là **oracle** vì ta biết mã sinh, không phải kết quả forecast tự động.

### 11.4. Đối soát theo năm và toàn bộ 48 tháng

| Năm | Số tháng | Tổng confirmed booking | Trung bình tháng | Min | Max |
|---|---:|---:|---:|---:|---:|
| **2022** | 12 | **5.130** | 427,50 | 332 | 505 |
| **2023** | 12 | **5.850** | 487,50 | 406 | 557 |
| **2024** | 12 | **6.570** | 547,50 | 463 | 621 |
| **2025** | 12 | **7.290** | 607,50 | 518 | 674 |
| **Tổng** | **48** | **24.840** | **517,50** | **332** | **674** |

Do \(\sum S=0\) ở mỗi năm và \(\sum R=0\) ở mỗi năm, tổng năm bằng tổng đường level gốc. Nhưng điều đó là **tính chất của dữ liệu tự tạo**, không được kỳ vọng annual booking totals ngoài đời luôn tăng chính xác 720 mỗi năm.

## 12. Cách dựng ba baseline cố định origin 12/2024

Đây là **phép dự báo cố định tại 2024-12** cho cả 12 tháng của 2025. Nó không cần SES/Holt/HW và phục vụ kiểm mô hình phức tạp có thật sự tốt hơn dự báo dễ giải thích không.

### 12.1. Naïve level

\[
\widehat Y^{level}_{2025,m}=Y_{2024,12}=539
\qquad\forall m\in\{1,\ldots,12\}.
\]

Tại origin, chỉ cần **last observed** là 539. Mọi tháng target được dự báo **539 booking**.

### 12.2. Seasonal-naïve

\[
\widehat Y^{SN}_{2025,m}=Y_{2024,m}.
\]

Ví dụ tháng 01/2025 = **463** (actual 01/2024), tháng 07/2025 = **621**, tháng 12/2025 = **539**. Mọi giá trị dùng đều đã biết từ 2024 tại origin.

### 12.3. Seasonal + drift đơn giản do ta định nghĩa

Để thấy tác động kết hợp trend và seasonality, tạo **một baseline tùy biến** (không gọi là “mô hình Holt–Winters”) dùng chênh trung bình tháng của **hai năm trong train**:

\[
d=\frac{\mathrm{Total}_{2024}-\mathrm{Total}_{2023}}{12}
=\frac{6570-5850}{12}
=\boxed{60\text{ booking}}.
\]

Forecast cố định origin:

\[
\boxed{
\widehat Y^{SN+drift}_{2025,m}
=Y_{2024,m}+60
}.
\]

**60 là chênh mỗi tháng theo mùa giữa hai năm, không là slope 60 booking/tháng.** Vì hai target cách nhau **12 tháng**, mức nền sinh có \(5\times12=60\) booking; drift baseline đang extrapolate **mức chênh một năm**. Với dữ liệu khác, chênh annual totals có thể gồm cycle/change point và estimator không còn ổn định.

### 12.4. Bảng forecast theo 12 target months

| Target 2025 | Actual | Naïve level | Seasonal-naïve | Seasonal + drift |
|---|---:|---:|---:|---:|
| 01 | **518** | 539 | 463 | 523 |
| 02 | **542** | 539 | 470 | 530 |
| 03 | **566** | 539 | 517 | 577 |
| 04 | **603** | 539 | 526 | 586 |
| 05 | **609** | 539 | 559 | 619 |
| 06 | **650** | 539 | 583 | 643 |
| 07 | **672** | 539 | 621 | 681 |
| 08 | **674** | 539 | 601 | 661 |
| 09 | **633** | 539 | 585 | 645 |
| 10 | **629** | 539 | 564 | 624 |
| 11 | **600** | 539 | 542 | 602 |
| 12 | **594** | 539 | 539 | 599 |

**Đừng đánh đồng cột seasonal+drift với Holt fitted forecast.** Nó là rule minh họa riêng, có baseline từ train và các số được tính bằng tay để người học so với kết quả thư viện.

### 12.5. Sai số trên 12 tháng 2025

Định nghĩa \(e_h=\widehat Y_h-Y_h\) (**forecast−actual**). Với 12 target:

\[
MAE=\frac1{12}\sum_{h=1}^{12}|e_h|,
\qquad
RMSE=\sqrt{\frac1{12}\sum e_h^2},
\]

\[
Bias=\frac1{12}\sum e_h,
\qquad
WAPE=100\,\frac{\sum|e_h|}{\sum Y_h}
\]

khi \(\sum Y_h>0\).

| Baseline fixed origin 12/2024 | MAE (booking) | RMSE | Mean error (forecast−actual) | WAPE |
|---|---:|---:|---:|---:|
| **Naïve level 539** | **72,00** | 82,71 | **−68,50** | **11,85%** |
| **Seasonal-naïve** | **60,00** | 60,81 | **−60,00** | **9,88%** |
| **Seasonal + drift** | **9,00** | 9,90 | **0,00** | **1,48%** |

Với 2025 actual tổng **7.290 booking**:

- Naïve level absolute errors tổng **864**, MAE \(864/12=72\).
- Seasonal-naïve absolute errors tổng **720**, MAE \(720/12=60\).
- Seasonal+drift absolute errors tổng **108**, MAE \(108/12=9\).

Đây là **kết quả số học của bộ mô phỏng**, không là benchmark thị trường hoặc khẳng định Holt–Winters sẽ có MAE=9. Trong tập này, drift 60 khớp cơ chế sinh nên baseline tùy biến rất mạnh; dữ liệu thật có thể có level shifts, xu hướng bão hòa và seasonal pattern thay đổi.

## 13. Vì sao so mô hình phải giữ nguyên test, origin và horizon?

Một so sánh không công bằng sẽ:

- So SES **12-step fixed origin** với Holt–Winters **rolling one-step**.
- Fit HW trên cả 2025 rồi đánh giá chính 2025.
- Dùng year2025 actual để đặt drift 60 cho một forecast “lập cuối 2024”.
- Chọn tham số bằng cách xem 2025 MAE rồi công bố 2025 là untouched test.
- Dùng seasonality từ cả 2022–2025 trước khi split.
- So total MAE ở test12 với MAE trên toàn bộ 36 train.
- Đưa true level/true seasonal do **người tạo dữ liệu biết** vào model nhưng lại gọi đây là năng lực suy từ Y.

**Quy ước của bài:** mỗi mô hình chỉ nhận **36 điểm Y từ 2022–2024**; forecast **đúng 12 điểm 2025**; đánh giá trên cùng observed 2025 với cùng công thức. Nếu cần tune, dùng **rolling-origin validation nằm trong train** trước khi mở holdout, không tune bằng test.

## 14. Notebook Python: khởi tạo 48 tháng không cần file ngoài

Các khối mã dưới đây là một **notebook chạy theo thứ tự**, chỉ dùng NumPy, pandas, matplotlib và statsmodels. Phần mã mô phỏng dùng `trend_oracle`, `seasonal_oracle`, `residual_oracle` **để kiểm dữ liệu đã tạo**; các mô hình forecast chỉ nhận `train` là chuỗi observed.

### 14.1. Tạo nguồn dữ liệu deterministic

~~~python
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

INDEX = pd.date_range(
    start="2022-01-01",
    periods=48,
    freq="MS",
)

t = np.arange(48, dtype=int)

SEASONAL_12 = np.array([
    -60, -50, -20, 0, 15, 40,
    65, 50, 20, 0, -25, -35,
], dtype=int)

RESIDUAL_48 = np.array([
    # 2022
    -8, 5, -2, 7, -4, 3,
    10, -6, 5, -3, 2, -9,

    # 2023
    6, -7, 4, -4, 8, -5,
    2, -3, 9, -1, -6, -3,

    # 2024
    3, -5, 7, -9, 4, -2,
    6, -4, 5, -1, -3, -1,

    # 2025
    -2, 7, -4, 8, -6, 5,
    -3, 9, -7, 4, -5, -6,
], dtype=int)

trend_oracle = 400 + 5*t
seasonal_oracle = SEASONAL_12[t % 12]
residual_oracle = RESIDUAL_48

observed_count = (
    trend_oracle
    + seasonal_oracle
    + residual_oracle
)

frame = pd.DataFrame({
    "confirmed_bookings": observed_count,
    "trend_oracle": trend_oracle,
    "seasonal_oracle": seasonal_oracle,
    "residual_oracle": residual_oracle,
}, index=INDEX)

frame.index.name = "month"

assert len(frame) == 48
assert frame.index.is_unique
assert frame.index.is_monotonic_increasing
assert frame.index.freqstr == "MS"
assert frame["confirmed_bookings"].notna().all()
assert frame["confirmed_bookings"].ge(0).all()
assert frame["confirmed_bookings"].map(
    lambda v: isinstance(v, (int, np.integer))
).all()

assert len(SEASONAL_12) == 12
assert len(RESIDUAL_48) == 48
assert int(SEASONAL_12.sum()) == 0
assert int(RESIDUAL_48.sum()) == 0
assert int(frame["confirmed_bookings"].sum()) == 24840
~~~

Trong bảng này, `INDEX` gắn **ngày đầu tháng** cho nhãn tháng. Điều đó không có nghĩa booking chỉ xảy ra vào ngày đầu tháng: mỗi row là **tổng cả tháng**.

### 14.2. Kiểm dữ liệu từng điểm và tổng năm

~~~python
golden_points = {
    "2022-01-01": 332,
    "2022-02-01": 360,
    "2022-07-01": 505,
    "2022-12-01": 411,
    "2023-01-01": 406,
    "2023-07-01": 557,
    "2023-12-01": 477,
    "2024-01-01": 463,
    "2024-07-01": 621,
    "2024-12-01": 539,
    "2025-01-01": 518,
    "2025-07-01": 672,
    "2025-12-01": 594,
}

for date, value in golden_points.items():
    assert int(frame.loc[
        date, "confirmed_bookings"
    ]) == value

annual = frame[
    "confirmed_bookings"
].resample("YS").agg(
    ["sum", "mean", "min", "max", "count"]
)

assert annual["sum"].tolist() == [
    5130, 5850, 6570, 7290,
]

assert annual["count"].tolist() == [
    12, 12, 12, 12,
]

assert int(annual["sum"].sum()) == 24840

print(annual.to_string())
~~~

**Kiểm tổng không thay kiểm thứ tự tháng.** Nếu dữ liệu gốc bị đảo 2024-06 với 2024-07, tổng năm vẫn đúng nhưng seasonal pattern và forecast có thể sai.

### 14.3. Khóa train/test trước khi fit

~~~python
observed = frame[
    "confirmed_bookings"
].astype(float).copy()

train = observed.loc[
    "2022-01-01":"2024-12-01"
]

test = observed.loc[
    "2025-01-01":"2025-12-01"
]

HORIZON = 12
SEASONAL_PERIODS = 12

assert len(train) == 36
assert len(test) == 12

assert train.index[-1] == pd.Timestamp(
    "2024-12-01"
)

assert test.index[0] == pd.Timestamp(
    "2025-01-01"
)

assert train.index.max() < test.index.min()
assert train.index.freqstr == "MS"
assert test.index.freqstr == "MS"

# Không dùng actual 2025 khi chọn model/hyperparameters.
~~~

Trong **một notebook học tập**, `test` tồn tại để đối chiếu số học, nhưng **chỉ gọi nó ở bước evaluation**. Không dùng `test.mean()` để khởi tạo level, `test` để chọn \(\alpha\), hay oracle 2025 để tạo seasonal indices.

## 15. Khởi tạo minh bạch các baseline

### 15.1. Fixed-origin level/seasonal-naïve/seasonal+drift

~~~python
last_observed = float(train.iloc[-1])

last_year = train.iloc[-12:].to_numpy(
    dtype=float
)

prior_year = train.iloc[-24:-12].to_numpy(
    dtype=float
)

yearly_drift_per_corresponding_month = (
    float(last_year.sum()-prior_year.sum())/12
)

assert last_observed == 539.0
assert yearly_drift_per_corresponding_month == 60.0

baseline_forecasts = pd.DataFrame({
    "actual": test.to_numpy(),
    "naive_level": np.repeat(
        last_observed, HORIZON
    ),
    "seasonal_naive": last_year,
    "seasonal_plus_drift": (
        last_year
        + yearly_drift_per_corresponding_month
    ),
}, index=test.index)

assert len(baseline_forecasts) == 12
assert baseline_forecasts.loc[
    "2025-01-01", "naive_level"
] == 539.0

assert baseline_forecasts.loc[
    "2025-01-01", "seasonal_naive"
] == 463.0

assert baseline_forecasts.loc[
    "2025-01-01", "seasonal_plus_drift"
] == 523.0

assert baseline_forecasts.loc[
    "2025-12-01", "seasonal_naive"
] == 539.0

assert baseline_forecasts.loc[
    "2025-12-01", "seasonal_plus_drift"
] == 599.0

print(baseline_forecasts.to_string())
~~~

**Lưu ý:** baseline `seasonal_plus_drift` là **công thức thủ công đã định nghĩa trước**, không phải estimator tự động của Holt hoặc HW. Nếu phép ước lượng drift từ năm gần nhất quá nhạy, có thể dùng nhiều năm train để điều chỉnh; nhưng khi tune thì không mở 2025.

### 15.2. Các phép đo sai số với định nghĩa nhất quán

~~~python
def forecast_metrics(actual, predicted,
                     mase_denom=None):
    a = np.asarray(actual, dtype=float)
    f = np.asarray(predicted, dtype=float)

    if a.shape != f.shape:
        raise ValueError("Shape mismatch")
    if a.size == 0:
        raise ValueError("Empty evaluation set")
    if not np.isfinite(a).all():
        raise ValueError("Non-finite actuals")
    if not np.isfinite(f).all():
        raise ValueError("Non-finite forecasts")

    errors = f - a

    result = {
        "MAE": float(np.abs(errors).mean()),
        "RMSE": float(np.sqrt(
            np.mean(errors**2)
        )),
        "mean_error": float(errors.mean()),
        "total_absolute_error": float(
            np.abs(errors).sum()
        ),
        "WAPE_pct": (
            100*float(np.abs(errors).sum())
            / float(np.abs(a).sum())
            if np.abs(a).sum() > 0
            else np.nan
        ),
    }

    if mase_denom is not None:
        if mase_denom > 0:
            result["MASE"] = (
                result["MAE"]/mase_denom
            )
        else:
            result["MASE"] = np.nan

    return result


# MASE scale phải tính trên TRAIN, cùng seasonal lag=12.
mase_scale = float(np.mean(np.abs(
    train.to_numpy()[12:]
    - train.to_numpy()[:-12]
)))

assert np.isclose(mase_scale, 60.0)

metrics_by_baseline = {
    name: forecast_metrics(
        baseline_forecasts["actual"],
        baseline_forecasts[name],
        mase_denom=mase_scale,
    )
    for name in (
        "naive_level",
        "seasonal_naive",
        "seasonal_plus_drift",
    )
}

assert np.isclose(
    metrics_by_baseline["naive_level"]["MAE"],
    72.0,
)

assert np.isclose(
    metrics_by_baseline["seasonal_naive"]["MAE"],
    60.0,
)

assert np.isclose(
    metrics_by_baseline[
        "seasonal_plus_drift"
    ]["MAE"],
    9.0,
)

assert np.isclose(
    metrics_by_baseline[
        "seasonal_plus_drift"
    ]["RMSE"],
    np.sqrt(98),
)

assert np.isclose(
    metrics_by_baseline[
        "seasonal_plus_drift"
    ]["mean_error"],
    0.0,
)

print(
    pd.DataFrame(metrics_by_baseline).T.round(3)
)
~~~

**MASE** = MAE của forecast trên test chia cho **MAE seasonal-naïve một bước trên train**, ở đây 60. MASE=1 cho seasonal-naïve test là **ngẫu nhiên theo cấu trúc số liệu case** (MAE seasonal-naïve test bằng train scale), không phải một đẳng thức đúng với mọi tập dữ liệu.

### 15.3. Bảng kiểm các metrics từ baseline

| Mô hình | Tổng absolute errors | MAE | RMSE | Bias forecast−actual | MASE |
|---|---:|---:|---:|---:|---:|
| Naïve level | **864** | **72,00** | **82,71** | **−68,50** | **1,20** |
| Seasonal-naïve | **720** | **60,00** | **60,81** | **−60,00** | **1,00** |
| Seasonal + drift | **108** | **9,00** | **9,90** | **0,00** | **0,15** |

Sai số có đơn vị **booking** trừ WAPE (phần trăm) và MASE (không đơn vị). Tổng absolute errors cộng sai lệch của **12 target months**, không phải số booking thực tế bị “mất”. Mean error âm trong quy ước \(f-a\) là underforecast; muốn báo “forecast bias” phải công bố dấu.

## 16. Kiểm công thức SES bằng tay trước khi dùng thư viện

~~~python
alpha = 0.30
mini_observed = [110.0, 105.0, 120.0]

level = 100.0
level_history = []

for value in mini_observed:
    level = (
        alpha*value
        + (1-alpha)*level
    )
    level_history.append(level)

assert np.allclose(
    level_history,
    [103.0, 103.6, 108.52],
)

mini_ses_forecasts = np.repeat(
    level_history[-1], 2
)

assert np.allclose(
    mini_ses_forecasts,
    [108.52, 108.52],
)
~~~

Đây là **manual smoothing demo** với \(\ell_0=100\) do người viết chọn, **không bằng optimizer-estimated initialization của statsmodels**. Nếu gọi thư viện với `initialization_method="estimated"`, các states/phép fit có thể khác; không dùng expected 108,52 để assert dự báo fitted library khi initialization khác.

### 16.1. Từ 3 quan sát sang 48 tháng: α không phải magic number

Với chuỗi thật có trend và mùa vụ, SES có thể hấp thụ các đợt tăng/giảm theo mùa vào level và tạo dự báo phẳng. Một alpha lớn phản ứng nhanh nhưng có thể **lẫn seasonal peaks thành level shift**; alpha nhỏ mượt nhưng dễ underforecast khi trend tăng liên tục. Đừng tự quyết định alpha trước khi có validation theo thời gian.

## 17. Kiểm công thức Holt bằng tay

~~~python
alpha, beta = .4, .2

holt_l = 100.0
holt_b = 10.0

holt_steps = []

for y in (110.0, 125.0):
    old_l = holt_l
    old_b = holt_b

    holt_l = (
        alpha*y
        + (1-alpha)*(old_l+old_b)
    )

    holt_b = (
        beta*(holt_l-old_l)
        + (1-beta)*old_b
    )

    holt_steps.append((holt_l, holt_b))

assert np.allclose(
    holt_steps,
    [(110.0, 10.0), (122.0, 10.4)],
)

holt_h1 = holt_l + holt_b
holt_h2 = holt_l + 2*holt_b

assert np.isclose(holt_h1, 132.4)
assert np.isclose(holt_h2, 142.8)

phi = 0.8

damped_h1 = holt_l + phi*holt_b
damped_h2 = holt_l + (
    phi+phi**2
)*holt_b

assert np.isclose(
    damped_h1, 130.32
)

assert np.isclose(
    damped_h2, 136.976
)
~~~

Đoạn code **giữ \(\ell,b\) bằng nhau** khi tính hai kiểu forecast, chỉ để so hiệu ứng \(\phi\); nó **không mô phỏng lại quá trình cập nhật** của Holt damped. Nếu muốn manual damped recursion, phải đưa \(\phi b_{t-1}\) vào **cả cập nhật level và slope** ở từng thời điểm.

## 18. Kiểm cập nhật Holt–Winters additive một bước bằng tay

~~~python
alpha, beta, gamma = .4, .2, .3

previous_level = 100.0
previous_slope = 5.0
previous_same_season = -10.0
new_y = 98.0

new_level = (
    alpha*(
        new_y - previous_same_season
    )
    + (1-alpha)*(
        previous_level + previous_slope
    )
)

new_slope = (
    beta*(new_level-previous_level)
    + (1-beta)*previous_slope
)

new_seasonal = (
    gamma*(new_y-new_level)
    + (1-gamma)*previous_same_season
)

next_season_offset = 0.0

forecast_next_quarter = (
    new_level
    + new_slope
    + next_season_offset
)

assert np.isclose(new_level, 106.2)
assert np.isclose(new_slope, 5.24)
assert np.isclose(new_seasonal, -9.46)
assert np.isclose(
    forecast_next_quarter,
    111.44,
)
~~~

Nếu mini-case chạy đúng, ta đã kiểm **logic công thức đã chọn**, không phải tối ưu hyperparameters hay khả năng dự báo. Đừng tạo một seasonal state mới chỉ từ 1 observation rồi xem đó là một vòng mùa vụ đủ độ tin cậy.

## 19. Fit SES, Holt và Holt damped trên 36 tháng train

### 19.1. Sử dụng statsmodels Holt–Winters API

~~~python
from statsmodels.tsa.holtwinters import (
    SimpleExpSmoothing,
    Holt,
    ExponentialSmoothing,
)

ses_fit = SimpleExpSmoothing(
    train,
    initialization_method="estimated",
).fit(optimized=True)

holt_fit = Holt(
    train,
    exponential=False,
    damped_trend=False,
    initialization_method="estimated",
).fit(optimized=True)

holt_damped_fit = Holt(
    train,
    exponential=False,
    damped_trend=True,
    initialization_method="estimated",
).fit(optimized=True)

ses_12 = ses_fit.forecast(HORIZON)
holt_12 = holt_fit.forecast(HORIZON)
damped_12 = holt_damped_fit.forecast(HORIZON)

assert len(ses_12) == HORIZON
assert len(holt_12) == HORIZON
assert len(damped_12) == HORIZON

assert np.isfinite(ses_12.to_numpy()).all()
assert np.isfinite(holt_12.to_numpy()).all()
assert np.isfinite(damped_12.to_numpy()).all()
~~~

**Điểm mạnh:** cùng train và forecast origin. **Điểm cần kiểm ở môi trường thực:** optimizer warning/convergence, estimated parameters và initial states; version package; hiệu năng trên validation. Thư viện tối ưu smoothing parameters từ train, không “biết” \(+5\) hay seasonal offsets gốc do ta cài trong data.

### 19.2. Trực quan hóa ba forecast trước khi nhìn test

~~~python
fig, ax = plt.subplots(figsize=(11, 5))

train.plot(
    ax=ax, label="Train 2022–2024"
)

ses_12.plot(
    ax=ax, label="SES 12-step"
)

holt_12.plot(
    ax=ax, label="Holt linear 12-step"
)

damped_12.plot(
    ax=ax, label="Holt damped 12-step"
)

ax.set_xlabel("Tháng")
ax.set_ylabel("Confirmed bookings/tháng")
ax.set_title(
    "Forecasts from a fixed origin: 2024-12"
)
ax.grid(alpha=.25)
ax.legend()

plt.tight_layout()
plt.show()
~~~

Đây là chart **forecast đã fit mà chưa đánh giá test**. Sau khi mở 2025, vẽ actual riêng; không điều chỉnh đường 2025 bằng dữ liệu actual rồi giữ nhãn “dự báo tại cuối 2024”.

### 19.3. Xem parameters và trạng thái fit

~~~python
for name, fitted in (
    ("SES", ses_fit),
    ("Holt", holt_fit),
    ("Holt damped", holt_damped_fit),
):
    print(name)
    print(fitted.params)

    fit_error = (
        train.to_numpy()
        - fitted.fittedvalues.to_numpy()
    )

    print(
        "In-sample mean absolute one-step error:",
        float(np.abs(fit_error).mean())
    )
~~~

`fitted.params` có thể chứa smoothing_level, smoothing_trend, damping_trend, initial_level, initial_trend. Tên tham số và format có thể khác theo thư viện/version. **In-sample fitted error không thay out-of-sample MAE**: model đã dùng train để ước lượng nên fitted error thường quá lạc quan so với tương lai.

## 20. Fit Holt–Winters additive và multiplicative seasonality

### 20.1. Additive: thêm offset 12 tháng

~~~python
hw_add_fit = ExponentialSmoothing(
    train,
    trend="add",
    damped_trend=False,
    seasonal="add",
    seasonal_periods=SEASONAL_PERIODS,
    initialization_method="estimated",
).fit(optimized=True)

hw_add_damped_fit = ExponentialSmoothing(
    train,
    trend="add",
    damped_trend=True,
    seasonal="add",
    seasonal_periods=SEASONAL_PERIODS,
    initialization_method="estimated",
).fit(optimized=True)

hw_add_12 = hw_add_fit.forecast(HORIZON)

hw_add_damped_12 = (
    hw_add_damped_fit.forecast(HORIZON)
)

assert len(hw_add_12) == 12
assert len(hw_add_damped_12) == 12

assert np.isfinite(
    hw_add_12.to_numpy()
).all()

assert np.isfinite(
    hw_add_damped_12.to_numpy()
).all()
~~~

Tại sao chọn m=12? Mỗi observation là một tháng, và pattern lặp theo **tháng trong năm**; đủ 12 months per seasonal cycle. Có 36 training points, tức **ba vòng**, nên seasonal component có thể fit nhưng chưa có nhiều bằng chứng về độ ổn định mùa vụ ngoài đời.

### 20.2. Multiplicative seasonality: chỉ khi input dương

~~~python
if not train.gt(0).all():
    raise ValueError(
        "Multiplicative seasonality requires "
        "strictly positive training observations"
    )

hw_mul_fit = ExponentialSmoothing(
    train,
    trend="add",
    damped_trend=False,
    seasonal="mul",
    seasonal_periods=SEASONAL_PERIODS,
    initialization_method="estimated",
).fit(optimized=True)

hw_mul_12 = hw_mul_fit.forecast(HORIZON)

assert len(hw_mul_12) == 12
assert np.isfinite(
    hw_mul_12.to_numpy()
).all()
~~~

Không suy rằng HW multiplicative phải tốt hơn khi trend tăng: mô phỏng này dùng **seasonal offsets theo số booking** (+65 tháng 7) chứ không giữ tỉ lệ mùa vụ cố định. Dù vậy **đánh giá dự báo**, không công thức tạo data (oracle), mới là tiêu chí cho model selection thực tế.

### 20.3. Kiểm warning, reproducibility và boundaries

Trong production, nếu quá trình fit gặp convergence warnings, initial states không hợp lệ hoặc forecast phi thực tế, **không bỏ warning** rồi báo mô hình thành công. Ghi nhận:

- Version Python/pandas/statsmodels và cài đặt optimizer.
- Loại initialization, seasonal_periods, trend/seasonal type, damping.
- Số điểm training đủ cho seasonal estimation hay không.
- Ràng buộc smoothing parameters và kết quả tối ưu.
- Các tham số ở biên 0 hoặc 1 và mức nhạy khi thay training window.
- Kết quả dự báo âm trong dữ liệu count không âm.
- Sai số validation theo horizon và điểm outlier.

**Một mô hình không converged có thể vẫn trả số**, nhưng không được coi là mô hình được kiểm định đầy đủ.

## 21. Đánh giá tất cả forecast trên cùng 12 target months

### 21.1. Tập hợp kết quả vào bảng có index đúng tháng

~~~python
model_forecasts = {
    "SES": ses_12,
    "Holt": holt_12,
    "Holt_damped": damped_12,
    "HW_add": hw_add_12,
    "HW_add_damped": hw_add_damped_12,
    "HW_mul": hw_mul_12,
}

evaluation = baseline_forecasts.copy()

for name, forecast in model_forecasts.items():
    # Reindex chủ động theo holdout month labels.
    # Chỉ dùng .to_numpy() khi forecast có
    # thứ tự h=1..12 chính xác như test.
    if len(forecast) != len(test):
        raise ValueError(
            f"{name}: wrong forecast horizon"
        )

    forecast_values = np.asarray(
        forecast, dtype=float
    )

    if not np.isfinite(forecast_values).all():
        raise ValueError(
            f"{name}: non-finite predictions"
        )

    evaluation[name] = forecast_values

assert evaluation.index.equals(test.index)

print(
    evaluation.round(2).to_string()
)
~~~

Ở đây các forecasts đều được sinh theo **thứ tự 12 tháng ngay sau origin**, nên gắn mảng dự báo vào index test cùng thứ tự là hợp lệ. Với pipeline sản xuất, nên kiểm thêm **timestamp target** của forecast theo model output, không dựa vào vị trí khi có thiếu tháng hoặc lịch fiscal khác.

### 21.2. Tính metrics mà không bịa kết quả fitted models

~~~python
candidate_names = [
    "naive_level",
    "seasonal_naive",
    "seasonal_plus_drift",
    "SES",
    "Holt",
    "Holt_damped",
    "HW_add",
    "HW_add_damped",
    "HW_mul",
]

model_scores = pd.DataFrame({
    name: forecast_metrics(
        evaluation["actual"],
        evaluation[name],
        mase_denom=mase_scale,
    )
    for name in candidate_names
}).T

model_scores = model_scores.sort_values(
    by="MAE",
    ascending=True,
)

print(model_scores.round(3).to_string())
~~~

Bài có **số MAE đã đối soát bằng tay cho ba baselines**; còn **MAE/RMSE cụ thể của SES/Holt/HW fitted** sẽ phụ thuộc kết quả optimizer và version phần mềm. Không đưa ra “HW thắng với MAE X” khi chưa có kết quả fit thực tế, cũng không chọn “winner trên 2025” rồi báo đó là performance chưa từng xem nếu trước đó đã thử nhiều cấu hình bằng 2025.

### 21.3. So residuals và lỗi theo horizon

~~~python
evaluation["horizon"] = np.arange(
    1, 13, dtype=int
)

error_by_horizon = pd.DataFrame({
    "h": evaluation["horizon"],
    "actual": evaluation["actual"],
})

for name in candidate_names:
    error_by_horizon[
        f"error_{name}"
    ] = (
        evaluation[name]
        - evaluation["actual"]
    )

print(error_by_horizon.round(2).to_string())
~~~

**12 test months cho đúng một fixed origin**, nên mỗi horizon h=1…12 chỉ có **một lỗi**. Không thể ước lượng độ bất định riêng của h=12 chỉ từ một error. Cần rolling origins ở nhiều thời điểm (cùng h) nếu muốn so horizon-specific performance đáng tin.

### 21.4. Plot forecast + actual 2025 với ghi chú fixed origin

~~~python
fig, ax = plt.subplots(figsize=(12, 5.5))

train.plot(
    ax=ax,
    label="Train (đến 2024-12)",
)

test.plot(
    ax=ax,
    label="Actual holdout 2025",
    marker="o",
)

for name in [
    "naive_level",
    "seasonal_naive",
    "seasonal_plus_drift",
    "HW_add",
    "HW_add_damped",
]:
    ax.plot(
        evaluation.index,
        evaluation[name],
        label=name,
    )

ax.axvline(
    train.index[-1],
    linestyle="--",
    label="Forecast origin",
)

ax.set_title(
    "12-step fixed-origin forecast "
    "từ cuối 2024 — dữ liệu mô phỏng"
)
ax.set_xlabel("Target month")
ax.set_ylabel("Confirmed bookings/tháng")
ax.grid(alpha=.25)
ax.legend()

plt.tight_layout()
plt.show()
~~~

Biểu đồ chứa đường actual 2025 **chỉ phục vụ đánh giá sau khi có data**, không phải đầu vào đã có ở origin. Một model forecast đường có hình mùa vụ đẹp không chắc MAE nhỏ; chỉ nhìn chart là chưa đủ.

## 22. MASE, WAPE và metric theo chi phí vận hành

### 22.1. Định nghĩa và ý nghĩa

**MAE** đo trung bình số booking dự báo lệch tuyệt đối. **RMSE** nhấn mạnh tháng sai cực lớn vì bình phương lỗi. **Bias/mean error** báo khuynh hướng over/underforecast. **WAPE** chuẩn hóa tổng sai lệch tuyệt đối theo tổng nhu cầu thực tế, nhưng nếu tổng actual gần 0 hoặc có xu hướng mạnh, WAPE có thể biến động/khó so giữa các giai đoạn.

**MASE** của bài dùng scale seasonal-naïve trên **training**, không bị lệ thuộc thang đơn vị như MAE:

\[
MASE=
\frac{\frac1H\sum_{h=1}^{H}|Y_{T+h}-\widehat Y_{T+h|T}|}
{\frac1{T-m}\sum_{t=m+1}^{T}|Y_t-Y_{t-m}|}.
\]

Với train có 36 tháng, m=12 và dữ liệu mô phỏng:

\[
\mathrm{MASE\ denominator}
=\boxed{60\text{ booking}}.
\]

Baseline seasonal+drift MAE=9 cho:

\[
MASE=9/60=\boxed{0,15}.
\]

**Nếu denominator bằng 0** (ví dụ train có seasonal values hoàn toàn lặp không sai), MASE **không xác định**; không chia 0 hoặc tự ghi metric 0.

### 22.2. Sai số không đối xứng theo quyết định

Một forecast **thiếu 30 booking** có thể gây mất doanh thu do hết nguồn cung; một forecast **thừa 30 booking** có thể gây tồn kho/ca trực dư. Nếu chi phí không đối xứng:

\[
L(e)=
\begin{cases}
c_{\mathrm{under}}(Y-\widehat Y),&
\widehat Y<Y,\\
c_{\mathrm{over}}(\widehat Y-Y),&
\widehat Y\ge Y.
\end{cases}
\]

Ví dụ **tình huống độc lập**: \(c_{\mathrm{under}}=50.000\) VND/booking thiếu và \(c_{\mathrm{over}}=20.000\) VND/booking thừa. Dự báo thiếu 30 booking gây **1.500.000 VND** chi phí giả định; dự báo thừa 30 gây **600.000 VND**. Đây là **cost assumptions để học**, không phải đơn giá nghiệp vụ đã xác minh.

**Đừng chọn mô hình chỉ bằng MAE** nếu cost/risk bất đối xứng. Có thể dùng quantile forecast/optimal service level sau khi ước lượng distribution và business cost đáng tin. Không dùng đơn vị tiền hư cấu để đưa quyết định tài chính thật.

## 23. Tuning trước khi mở test: rolling-origin nằm trong train

Một lỗi thường gặp là thử 20 phiên bản \(\alpha,\beta,\gamma,\phi\) trên 2025, chọn phiên bản tốt nhất, rồi trình bày 2025 như **untouched test**. Đó là *test-set overfitting*. Cách đúng là:

1. Khóa **outer test 2025**.
2. Chỉ dùng **2022–2024** cho thử nghiệm hyperparameters.
3. Đặt một/một số **validation origins** trong train (ví dụ cuối 2023, vài tháng trong 2024).
4. Với mỗi origin, chỉ fit trên quan sát trước/sát origin, dự báo đúng h mong muốn.
5. Tổng hợp lỗi validation theo h, chọn cấu hình **trước** khi mở test.
6. Fit lại cấu hình đã chọn trên train36, forecast 2025 một lần.
7. Báo uncertainty và số lượng validation folds; ba năm là **dữ liệu ít** cho seasonal period12.

### 23.1. Ví dụ tuning alpha SES thủ công mà không nhìn 2025

Để minh họa rõ info set, dùng **SES với initialization bằng quan sát train đầu tiên** (khác estimated initialization của statsmodels) và chọn alpha từ **12 dự báo one-step trong năm 2024**, dùng duy nhất train 2022–2024.

~~~python
def ses_forecast_one_step(history, alpha):
    values = np.asarray(
        history, dtype=float
    )

    if values.size == 0:
        raise ValueError("Empty history")

    level = float(values[0])

    for y in values[1:]:
        level = (
            alpha*float(y)
            + (1-alpha)*level
        )

    return level


alphas = [.10, .30, .50, .80]
train_values = train.to_numpy(dtype=float)

validation_rows = []

for alpha in alphas:
    one_step_errors = []

    for target_position in range(24, 36):
        history = train_values[
            :target_position
        ]

        predicted = ses_forecast_one_step(
            history, alpha
        )

        actual = train_values[
            target_position
        ]

        one_step_errors.append(
            predicted-actual
        )

    val_mae = float(np.mean(
        np.abs(one_step_errors)
    ))

    validation_rows.append({
        "alpha": alpha,
        "validation_2024_MAE": val_mae,
    })

alpha_validation = pd.DataFrame(
    validation_rows
).sort_values("validation_2024_MAE")

print(alpha_validation.to_string(index=False))

best_alpha = float(
    alpha_validation.iloc[0]["alpha"]
)

# best_alpha chỉ được chọn từ train/validation,
# không từ actual năm 2025.
~~~

Đây là **rolling one-step validation**, không phải **12-step fixed-origin validation**. Nó dạy cách tránh leakage khi chọn alpha nhưng **không thay** đánh giá phù hợp với quyết định h=12. Muốn tune cho **multi-step** phải có đủ origins trong lịch sử để dự báo cùng horizon, hoặc dùng benchmark mô hình/giả định khác; với 36 train months, lựa chọn bị giới hạn rất mạnh.

### 23.2. Không dùng cả train để chọn period bằng cách nhìn test

Nếu đang phân vân seasonal m=12 hay một harmonic 6 tháng, cần có **domain rationale** và validation thích hợp, không chọn chỉ vì cấu hình m=6 có MAE nhỏ nhất trên 2025 rồi dùng chính 2025 để xác nhận. Hơn nữa, monthly count với nhiều mùa vụ hoặc lễ có thể cần model ngoài HW một mùa, thay vì kéo m tùy tiện.

## 24. Residual diagnostics sau khi fit

### 24.1. In-sample one-step fitted errors

~~~python
fitted_models = {
    "SES": ses_fit,
    "Holt": holt_fit,
    "Holt_damped": holt_damped_fit,
    "HW_add": hw_add_fit,
    "HW_add_damped": hw_add_damped_fit,
    "HW_mul": hw_mul_fit,
}

training_errors = {}

for name, fitted in fitted_models.items():
    residual = (
        train.to_numpy()
        - np.asarray(
            fitted.fittedvalues,
            dtype=float,
        )
    )

    if not np.isfinite(residual).all():
        raise ValueError(
            f"{name}: non-finite train residuals"
        )

    training_errors[name] = residual

    print(
        name,
        "train mean residual:",
        float(residual.mean()),
        "train MAE:",
        float(np.abs(residual).mean()),
    )
~~~

Ở đây residual định nghĩa **actual−fitted** để phù hợp cách vẽ diagnostics; **test error ở mục 15 định nghĩa forecast−actual**. Hai dấu khác nhau không sai nếu được công bố, nhưng **không trộn chúng trong một bảng bias**.

### 24.2. Kiểm ACF ở các lags nhỏ và mùa vụ

~~~python
from statsmodels.graphics.tsaplots import (
    plot_acf,
)

fig, axes = plt.subplots(
    2, 1,
    figsize=(10, 7),
)

plot_acf(
    training_errors["SES"],
    lags=12,
    ax=axes[0],
)

axes[0].set_title(
    "SES train residual: còn seasonal lag12?"
)

plot_acf(
    training_errors["HW_add"],
    lags=12,
    ax=axes[1],
)

axes[1].set_title(
    "HW additive train residual"
)

plt.tight_layout()
plt.show()
~~~

Đọc diagnostics:

- ACF residual có peak seasonal có thể chỉ ra pattern còn bị bỏ sót.
- Mean residual lệch dấu lâu có thể báo model bias/level shift.
- Residual variance tăng theo fitted level có thể gợi multiplicative errors hoặc transform.
- Outlier quá lớn cần kiểm **data quality vs shock thật** trước khi sửa.
- ACF bands và p-values ở n=36 có **power hạn chế**, còn tham số được ước lượng; không coi “không significant” là bằng chứng chắc chắn white noise.

### 24.3. Kiểm Ljung–Box có điều kiện

~~~python
from statsmodels.stats.diagnostic import (
    acorr_ljungbox,
)

lb = acorr_ljungbox(
    training_errors["HW_add"],
    lags=[6, 12],
    return_df=True,
)

print(lb.to_string())
~~~

Ljung–Box là kiểm định về autocorrelation tổng hợp dưới giả định thích hợp. **Không diễn giải máy móc p-value**: với 36 quan sát và nhiều parameters ước lượng, điều kiện xấp xỉ có thể kém; cần xét effective degrees of freedom, size và model structure. Một p-value lớn **không chứng minh** mô hình forecast tốt hoặc residual độc lập theo mọi nghĩa.

## 25. Cách xử lý forecast âm và nhu cầu count

SES/Holt/HW additive có thể sinh **forecast nhỏ hơn 0** trong series đếm nếu level/trend và seasonal offsets làm ra giá trị âm, nhất là horizon xa. Dữ liệu booking count thực tế **không âm**, do đó:

- Báo rõ forecast **trước** mọi xử lý để phát hiện sai mô hình.
- Nếu chỉ cần **quyết định số lượng không âm**, có thể áp max(0, forecast) tại lớp business decision **sau khi ghi audit**; không lặng lẽ clip để che model fail.
- Khi nguyên lý đòi forecast distribution hợp lệ cho counts, cân nhắc **count time-series** (Poisson/NB, state-space phù hợp), đặc biệt với counts nhỏ/sparse.
- Nếu tính interval, phải đảm bảo **lower bound không âm** theo cách hợp lệ, không chỉ thay lower=0 rồi khẳng định coverage không đổi.
- Dự báo float (ví dụ 523,7 booking) là **ước lượng kỳ vọng**, không phải một transaction fractional đã xảy ra.
- Quy tắc làm tròn năng lực (ví dụ ceil khi thiếu hụt đắt) là **decision policy**, không phải bước fit.

**Không dùng phần trăm sai số trên actual=0 mà không kiểm:** MAPE không xác định ở 0 và cực nhạy với giá trị nhỏ. MAE, scaled errors, pinball loss và đánh giá theo chi phí là các lựa chọn tùy mục tiêu.

## 26. Khoảng dự báo và bất định của ETS

### 26.1. Điểm dự báo không cho biết rủi ro

Một forecast **600 booking tháng 7** không nói xác suất booking thực tế nằm trong 550–650 hay khả năng tháng rất cao 800. Độ bất định đến từ:

- **Noise/innovation** trong chuỗi.
- **Ước lượng level/trend/seasonality** từ sample ngắn.
- **Model uncertainty** (SES/Holt/HW loại nào).
- **Structural breaks** do thay supply/price/policy.
- **Exogenous events** ngoài lịch.
- **Long-horizon uncertainty** thường tăng theo h (tùy model).

Holt–Winters cổ điển cập nhật states và tối ưu SSE **không tự cho prediction intervals chính xác cho mọi loại dữ liệu**. Một **ETS state-space** xác định error distribution có thể làm cơ sở cho khoảng dự báo theo model, nhưng khoảng đó vẫn **có điều kiện trên giả định** và có thể sai khi structural break.

### 26.2. Cách tiếp cận khả thi

1. Dùng model forecast distribution được xác định rõ, ví dụ **ETS state-space** phù hợp error/trend/seasonal.
2. Hoặc bootstrap innovations/residuals với cách làm tôn trọng temporal dependence, states và horizon.
3. Hoặc calibration/conformal trên tập validation riêng với giả định exchangeability/coverage thích hợp; kiểm theo horizon.
4. Backtest interval coverage trên các origins/horizons chưa dùng fit hoặc calibration.
5. Báo interval **80%/95%** cùng phương pháp và sample size; không gọi đó là bảo đảm chắc chắn.
6. Nếu business risk bất đối xứng, xem quantiles/service-level decision thay vì point mean.

**Không bịa một khoảng “±1,96×residual SD” cho mọi h**: với smoothing có cập nhật state và trend, forecast variance thường phụ thuộc horizon, model dynamics và param uncertainty. Năm 2025 chỉ có **12 holdout tháng của một origin** nên không đủ kiểm coverage theo từng horizon.

### 26.3. ETSModel khác Holt–Winters fitter

Trong statsmodels, `statsmodels.tsa.holtwinters.ExponentialSmoothing` cung cấp triển khai Holt–Winters classical. `statsmodels.tsa.exponential_smoothing.ets.ETSModel` là một mô hình ETS state-space khác, cho phép chỉ định **error component**. Không nên so trạng thái, SSE, AIC hoặc interval giữa hai API như thể chúng đồng nghĩa về likelihood và định nghĩa states. Nếu thực hiện, phải khóa version, dạng error và điều kiện dữ liệu.

## 27. Tại sao có trend không bảo đảm Holt tốt hơn SES?

### 27.1. Hướng dự báo phụ thuộc horizon

- Trong **h=1**, một SES alpha lớn có thể theo sát level cục bộ, dù series có mild trend.
- Trong **h=12**, SES dự báo phẳng có thể underforecast nếu xu hướng tiếp tục.
- Holt cộng slope có thể tốt khi trend ổn định, nhưng dễ overforecast khi thị trường bão hòa.
- Holt damped giảm ngoại suy xa, nhưng có thể underforecast trong tăng trưởng thật sự tuyến tính.
- HW có seasonal parameters, có thể tốt cho pattern lặp nhưng rủi ro overfit nếu ít chu kỳ.
- Mô hình đơn giản thường vững hơn khi dữ liệu ngắn hoặc metric thường đổi định nghĩa.

**Lựa chọn đúng không phải “chuỗi có trend thì luôn Holt”**, mà là mô hình có forecast errors và risk/quality phù hợp với quyết định tại horizon mục tiêu.

### 27.2. Mô hình mạnh có thể thất bại vì supply constraints

Giả sử booking count tăng vì công ty mở thêm nguồn cung trong 2024, nhưng 2025 hết công suất. HW fit trên 2022–2024 có thể tiếp tục extrapolate slope và seasonal peaks, nhưng nếu capacity capped, forecast có bias dương. Cần metadata supply và scenario, không chỉ smoothing.

### 27.3. Chọn damping có lý do

Damping \(\phi\) không nên được đặt thấp chỉ vì muốn có forecast an toàn. Dùng:

- Domain knowledge (nhu cầu/nguồn cung có dấu hiệu bão hòa).
- Rolling-origin validation theo **h cần ra quyết định**.
- Kiểm sensitivity khi thay \(\phi\) và cut-off.
- Long-horizon scenario; có giới hạn công suất và rủi ro thị trường.
- Ngoại sinh nếu có known future changes, thay vì dùng damping thay cho mô hình nguyên nhân.

## 28. Khi HW additive hay multiplicative gặp sai lệch?

### 28.1. Biên độ mùa vụ cố định/tỷ lệ cố định

**Additive** hợp khi khoảng chênh tháng cao điểm so baseline gần ổn định theo booking. **Multiplicative** hợp khi tỷ lệ tăng theo mùa gần ổn định theo level. Nhưng thực tế:

- Seasonal amplitude có thể biến đổi do thị phần.
- Một vùng mới mở làm mix sản phẩm khác.
- Tháng 2 ít ngày nên count thấp mà per-day rate không đổi.
- Lễ Tết theo âm lịch di chuyển giữa các tháng Gregorian.
- Chiến dịch marketing hằng năm có thể đổi quy mô và tháng.
- Ngoại sinh làm seasonal pattern có structural break.

Nếu seasonal pattern không ổn định, cần xem regression calendar effects, multiple-seasonal models, change points hoặc mô hình hierarchy theo phân khúc. Không ép một HW m=12 mô tả mọi biến động.

### 28.2. Seasonal period theo số bước quan sát

| Time grain | Mùa vụ thường xét | m/ghi chú |
|---|---|---|
| Monthly | 12 tháng/năm | **m=12** |
| Weekly | Năm | ≈52,53 tuần, cần calendar policy |
| Daily | 7 ngày/tuần | **m=7** |
| Hourly | 24 giờ/ngày | **m=24** |
| Hourly | 7×24 giờ/tuần | **m=168**, nhiều mùa vụ |
| Sub-daily | Nhiều chu kỳ | Có thể cần MSTL/complex seasonality |

Một HW đơn với `seasonal_periods=24` ở hourly data **không tự mô hình cả weekly seasonality**. Khi có nhiều seasonalities, cân nhắc multi-seasonal models hoặc Fourier regression/ML phù hợp.

## 29. Missing periods, true zero, outliers, backfills

### 29.1. Missing không phải 0

| Tình huống | Cách hiểu đúng | Quyết định xử lý |
|---|---|---|
| Kỳ có xác nhận **0 booking** và nguồn đầy đủ | True zero | Giữ 0, xem model nào hợp |
| Không có row tháng trong warehouse | Có thể missing | Kiểm ingestion/close, không auto 0 |
| Tháng mới qua ngày 15 | Partial month | Không so trực tiếp full month |
| Nguồn có late events | Incomplete snapshot | Version/watermark |
| Sản phẩm chưa mở ở một vùng | Not applicable | Không tự gộp vào cùng population |
| Chiến dịch làm spike booking | Có thể shock thật | Giữ và annotate khi hợp lệ |
| Duplicate confirmations | Tăng ảo | Dedup theo booking ID/event rule |
| Metric confirmation đổi rule | Level shift giả | Restate/history break flag |

SES/Holt có thể **học zero do missing** và hạ level đột ngột. Robust fitting không thay việc xác định nguồn dữ liệu đúng.

### 29.2. EDA/QA trước fit

~~~python
assert frame.index.is_unique

expected_index = pd.date_range(
    frame.index.min(),
    frame.index.max(),
    freq="MS",
)

assert frame.index.equals(expected_index)

assert (
    frame["confirmed_bookings"].notna()
).all()

assert (
    frame["confirmed_bookings"] >= 0
).all()

# Dữ liệu mô phỏng là integer count; trong thực tế
# cần kiểm event-level dedup và close watermark.
assert np.issubdtype(
    frame["confirmed_bookings"].dtype,
    np.integer,
)
~~~

**Không auto `fillna(0)` nếu một tháng thiếu dữ liệu.** Với kho dữ liệu thật, trước khi fit phải kiểm mapping timezone, event definitions, late-arrival status và calendar exposures. Một file tháng đầy đủ vẫn có thể sai nếu các event đã bị mất hoặc đếm đôi.

## 30. SQL minh họa từ booking events sang monthly series

Để áp dụng trên dữ liệu thật, cần một **metric contract** cho “confirmed booking count”, event được tin cậy và xử lý cancellation/reconfirmation. Tên bảng dưới đây là **giả định** cho mục đích học, không khẳng định đang tồn tại:

- `demo.booking_events`: `event_id, booking_id, event_name, occurred_at` với occurred_at kiểu `TIMESTAMPTZ`.
- Một booking có thể gửi duplicate `booking_confirmed` events; chọn confirmation đầu tiên theo policy giả định.
- Lịch tháng dùng timezone Asia/Ho_Chi_Minh.
- Nếu một booking bị hủy/xác nhận lại, lựa chọn **first-confirmed** có thể không đúng metric “net confirmed tại close”; phải thay contract, không chỉ đổi SQL.

### 30.1. Aggregate đúng hạt booking và kỳ

~~~sql
WITH confirmed_events AS (
    SELECT
        booking_id,
        event_id,
        occurred_at,
        ROW_NUMBER() OVER (
            PARTITION BY booking_id
            ORDER BY occurred_at ASC, event_id ASC
        ) AS rn
    FROM demo.booking_events
    WHERE event_name = 'booking_confirmed'
      AND booking_id IS NOT NULL
      AND event_id IS NOT NULL
      AND occurred_at IS NOT NULL
),
first_confirmed AS (
    SELECT booking_id, occurred_at
    FROM confirmed_events
    WHERE rn = 1
),
calendar AS (
    SELECT generate_series(
        DATE '2022-01-01',
        DATE '2025-12-01',
        INTERVAL '1 month'
    )::date AS month_start
),
by_month AS (
    SELECT
        DATE_TRUNC(
            'month',
            occurred_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
        )::date AS month_start,
        COUNT(*) AS confirmed_booking_count
    FROM first_confirmed
    WHERE occurred_at >=
          TIMESTAMPTZ '2022-01-01 00:00:00+07'
      AND occurred_at <
          TIMESTAMPTZ '2026-01-01 00:00:00+07'
    GROUP BY 1
)
SELECT
    c.month_start,
    b.confirmed_booking_count,
    (b.month_start IS NOT NULL) AS has_source_row
FROM calendar c
LEFT JOIN by_month b
  ON b.month_start = c.month_start
ORDER BY c.month_start;
~~~

**Lưu ý:** query minh họa chưa tự phân biệt **true zero** và **ingestion missing**; cột `has_source_row` cho biết bảng aggregate có row, không chứng minh nguồn hoàn chỉnh. Phải kiểm ingestion and snapshot close. Và SQL **không trả tổng 24.840** trừ khi bảng demo thực sự chứa chính dữ liệu tự tạo; nó chỉ mô tả cách chuyển source events sang monthly series.

### 30.2. Vì sao phải giữ month dimension?

Nếu một tháng không có event hoặc bị thiếu ingestion, groupby đơn thuần **không trả row**. Lúc đó `pd.Series` có missing month khiến `seasonal_periods=12` biểu diễn sai khoảng cách thời gian. Join calendar grid giúp thấy kỳ thiếu, nhưng **đừng tự điền 0** khi chưa xác định semantic.

### 30.3. Ghi model forecast provenance

Một bảng forecast production nên có:

| Field | Ý nghĩa |
|---|---|
| `model_version` | Model và code được dùng |
| `forecast_origin` | Thời điểm thông tin được chốt |
| `target_period` | Tháng cần dự báo |
| `horizon` | 1–12 tháng |
| `metric_id` | Booking confirmed theo contract |
| `train_start/train_end` | Cửa sổ đã dùng fit |
| `model_spec` | SES/Holt/HW, trend/seasonal/error type |
| `smoothing_params` | Parameters và initialization |
| `prediction` | Dự báo điểm, đơn vị booking |
| `interval_*` | Nếu có, phương pháp và coverage mục tiêu |
| `actual_as_of` | Snapshot actual khi đánh giá |
| `data_quality_status` | Trạng thái đủ kỳ, snapshot, missing |
| `eval_version` | Hệ thống scoring/metrics |

Nhờ các khóa này, analyst có thể **truy lại dự báo đã phát hành** ngay cả khi actual sau đó được backfill hoặc model được retrain.

## 31. Từ forecast sang quyết định vận hành

### 31.1. Chọn một dự báo không có nghĩa chọn số nhân sự bằng chính dự báo đó

Dự báo **booking/tháng** còn phải qua các bước:

1. Dự báo số booking theo kỳ và các phân khúc có ý nghĩa.
2. Ước lượng **số ngày thuê/booking**, tỷ lệ hủy, trả trễ, sử dụng đồng thời.
3. Chuyển thành **asset-days** hoặc mức tải đội hỗ trợ theo mô hình vận hành đã hiệu chuẩn.
4. Kiểm capacity hiện hữu, lịch bảo trì, time-to-replenish và quality requirements.
5. Dùng scenario/prediction interval để xác định safety margin.
6. So chi phí thiếu nguồn cung với chi phí dư nguồn cung.
7. Khóa thời điểm chốt forecast rồi theo dõi sai số khi actual trưởng thành.
8. Đánh giá điều kiện supply thực tế thay đổi; data chỉ ghi **confirmed** có thể bị **capacity-constrained**, không phản ánh toàn bộ latent demand.

Một công ty có thể thấy count confirmed phẳng dù nhu cầu tăng vì thiếu thiết bị để xác nhận thêm booking. Dữ liệu chuỗi confirmed lúc đó là **outcome chịu giới hạn vận hành**, không nhất thiết bằng nhu cầu tiềm ẩn. Holt/Winter smoothing không tự giải được vấn đề *censored demand*.

### 31.2. Khuyến nghị mẫu từ chính case mô phỏng

> “Tại origin **31/12/2024**, chúng tôi chỉ dùng **36 tháng booking confirmed giả định** để dự báo **12 tháng 2025**. Có ba baseline: level-naïve 539 booking/tháng, seasonal-naïve lấy đúng tháng 2024, và seasonal+drift bằng tháng 2024 cộng **60 booking** theo chênh trung bình 2024–2023 trong train. Khi so với **12 actual 2025** của case (tổng **7.290 booking**), MAE ba baseline lần lượt là **72,00; 60,00; 9,00 booking**. Việc seasonal+drift thắng rõ trong bộ số liệu do cơ chế tạo trend và seasonal cố định, **không đảm bảo** nó thắng trên dữ liệu khác. Các mô hình SES/Holt/Holt–Winters cần được fit, kiểm convergence và so trên cùng holdout; không công bố MAE của chúng khi chưa chạy. Vì chỉ có ba năm train và một origin test, phải báo bất định và kiểm nhiều rolling origins trước khi dùng kết quả cho tuyển dụng hoặc đặt mua thiết bị. Khi chuyển booking forecast sang inventory/staffing, cần kiểm số ngày thuê, cancellations, nguồn cung và chi phí under/over-planning.”

Một memo đủ căn cứ nên phân biệt **baseline values được tính tay**, **kết quả fitted model chưa quan sát nếu chưa thực thi**, **giả định business** và **hành động cần kiểm thêm**.

### 31.3. Một bảng model card ngắn

| Mục cần ghi | Ví dụ cho bài |
|---|---|
| Target | Confirmed bookings/tháng |
| Forecast origin | 2024-12 close |
| Horizon | 1–12 tháng 2025 |
| Training | 36 monthly observations 2022–2024 |
| Baseline | Last-value, seasonal-naïve, seasonal+drift |
| Candidates | SES, Holt, Holt damped, HW additive/multiplicative |
| Seasonal period | 12 |
| Initialization | Estimated states (mô hình fitted) |
| Training diagnostics | Fit errors, ACF, warnings, parameter bounds |
| Outer evaluation | 12 tháng 2025, fixed origin |
| Metrics | MAE, RMSE, bias, MASE/WAPE và cost nếu có |
| Uncertainty | Chưa có interval được hiệu chuẩn trong case |
| Data issues | Missing, true zero, duplicate, partial month, backfill |
| Exclusions | Không tính doanh thu/asset-days từ count trực tiếp |
| Restrictions | Không kết luận nguyên nhân nhân quả từ forecast |
| Versioning | Data snapshot, code/dependency, fit parameters |

## 32. Những sai lầm thường gặp khi dùng exponential smoothing

| Sai lầm | Vì sao gây hại | Cách sửa |
|---|---|---|
| Dùng SES cho chuỗi có mùa vụ rõ mà không kiểm | Residual lặp theo tháng | So HW và baselines theo test |
| Chọn alpha cao chỉ vì forecast bắt kịp tháng gần nhất | Fit noise/outlier | Validation theo horizon |
| Chọn alpha quá nhỏ chỉ vì chart mượt | Level shift bị phản ứng chậm | Out-of-sample bias, drift |
| Gọi \(\beta\) là slope | \(\beta\) là hệ số smoothing, \(b_t\) mới là slope | Phân biệt parameter và state |
| Gọi \(\gamma\) là seasonal effect | \(\gamma\) chỉ điều khiển cập nhật, \(s_t\) mới là effect | Đọc đúng trạng thái |
| Holt linear extrapolate mãi mãi | Growth bão hòa, forecast phi lý | Damped/scenario/capacity |
| Dùng \(\phi\) cho h=1 nhưng h>1 vẫn cộng h×b | Sai damped formula | Dùng \(\sum \phi^j b\) |
| Damped Holt giữ nguyên states của Holt fit | Damping thay cả bước update | Fit riêng, so forecast |
| Gộp multiplicative seasonal với multiplicative error | Hai khái niệm khác nhau | Đặt model spec rõ ETS(E,T,S) |
| Dùng HW-mul cho count=0 | Chia/likelihood không hợp lệ | Model additive hoặc count model |
| Dùng offset +65 như factor 1,65 | Sai đơn vị | Additive booking vs multiplicative ratio |
| Seasonal period=12 cho mọi time grain | Một vòng mùa tính theo observations | Đọc monthly/daily/hourly |
| Chỉ 12 data points rồi fit 12 seasonal indices chắc chắn | Quá ít vòng/khởi tạo | Thu thập nhiều cycles |
| Không khóa seasonal initialization | Kết quả nhạy optimizer | Ghi method/version/states |
| Dùng mean của cả 2025 để khởi tạo train 2024 | Future leakage | Fit train only |
| Fit STL/full-series seasonality trước khi split | Rò rỉ target tương lai | Đưa trong training pipeline |
| Dùng actual 2025-11 để dự báo 2025-12 từ origin 2024-12 | Trộn fixed-12-step với rolling-1-step | Khóa origin/horizon |
| Tune HW bằng MAE 2025 rồi nói 2025 untouched | Test-set overfitting | Inner validation trong train |
| Coi một origin 2025 có đủ đo lỗi theo từng horizon | Mỗi h chỉ 1 error | Nhiều rolling origins |
| So train fitted MAE với test forecast MAE | Hai bài toán khác nhau | Cùng out-of-sample horizon |
| Chọn HW vì in-sample SSE thấp nhất | Overfit seasonal states | Validation và diagnostics |
| Bỏ optimizer warning rồi công bố | Fit không đáng tin | Kiểm convergence/bounds |
| Coi Holt forecast âm là số booking có thể xảy ra | Count không âm | Model/decision policy |
| Clip âm về 0 trước khi chẩn đoán | Che model failure | Báo raw forecast và policy |
| Báo 95% interval chỉ từ ±1,96 residual SD | Horizon/parameter effects bị bỏ | ETS probabilistic/validated interval |
| Coi ETS state-space và HW-classic cùng likelihood | Khác error spec và estimator | Document API, model assumptions |
| MAPE khi actual=0 | Chia zero/unstable | MAE/MASE/cost metrics |
| WAPE được hiểu như phần trăm lỗi bình quân từng tháng | WAPE là ratio tổng | Công bố công thức/mẫu số |
| MASE scale tính từ test | Leakage, mất reference hợp lệ | Scale từ train |
| Forecast bias dấu bị đảo giữa bảng | Confusion under/over | Định nghĩa \(f-a\) nhất quán |
| Tổng forecast sau làm tròn từng tháng | Sai tổng khi cần planning | Giữ float, round ở quyết định |
| Gọi confirmed booking là latent demand | Capacity-constrained bookings | Theo dõi requests/unserved |
| Không xét số ngày của tháng/holidays | Seasonal count sai cơ chế | Calendar/exposure/holidays |
| Điền missing month=0 | Tạo seasonality/shock giả | Kiểm completeness |
| Backfill thay actual nhưng không version | Không tái lập backtest | Snapshot/version |
| Gộp thiết bị/region mix thay đổi mà không kiểm | Forecast một chuỗi có structural break | Segmentation/hierarchy, change point |
| Xem forecast tăng là marketing gây ra tăng | Nhân quả không xác định | Experiment/causal analysis |
| Forecast point được xem là commitment | Bỏ uncertainty | Scenario/interval/guardrails |
| So model chỉ theo MAE khi cost thiếu cung lớn hơn dư | Decision không tối ưu | Cost-weighted loss/quantile |

## 33. Bài tập thực hành

### Đề bài

Dùng **bộ 48 tháng hư cấu** trong mục 11, train **36 tháng 2022–2024** và test **12 tháng 2025**, trừ các câu ghi rõ *mini-case độc lập*. Không cộng mini-case SES/Holt/HW quý hay chi phí 50.000/20.000 VND vào dữ liệu chính. Với câu tính forecast, ghi **origin**, **horizon**, **đơn vị** và nếu có error thì ghi **quy ước dấu**.

1. Định nghĩa exponential smoothing và vì sao trọng số của quan sát cũ giảm theo cấp số nhân.
2. Viết công thức update level của SES với \(\alpha\).
3. Một SES với \(\alpha=0,1\) và \(\alpha=0,8\) khác nhau về độ nhạy thế nào?
4. Viết công thức forecast \(h\)-step của SES và hình dạng đường dự báo.
5. Với mini-case SES \(\ell_0=100,\alpha=0,3,y_1=110\), tính \(\ell_1\).
6. Tiếp tục \(y_2=105\), tính \(\ell_2\).
7. Tiếp tục \(y_3=120\), tính \(\ell_3\) và forecast h=2.
8. Viết công thức update level và slope của Holt không damped.
9. Phân biệt \(\beta\) và \(b_t\), ghi đơn vị của từng đại lượng.
10. Với mini-case Holt \(\ell_0=100,b_0=10,\alpha=0,4,\beta=0,2,y_1=110\), tính states mới.
11. Với \(y_2=125\), tính \(\ell_2,b_2\) theo mini-case.
12. Dự báo Holt tại states \(\ell=122,b=10,4\) cho h=1, h=2 và h=12.
13. Viết công thức forecast Holt damped theo \(\phi\).
14. Với states \(\ell=122,b=10,4,\phi=0,8\), tính damped h=1 và h=2.
15. Tính giới hạn h→∞ của damped forecast với states ở câu 14.
16. Vì sao damped forecast minh họa không phải forecast đã fit mô hình Holt damped?
17. Viết ba công thức cập nhật Holt–Winters additive.
18. Với mini-case HW m=4, \(\ell_0=100,b_0=5,s_{1-4}=-10,y_1=98,\alpha=0,4,\beta=0,2,\gamma=0,3\), tính \(\ell_1\).
19. Tính tiếp \(b_1,s_1\) của mini-case HW additive.
20. Nếu quý kế có seasonal offset=0, tính forecast quý tiếp.
21. Viết ý nghĩa m=12 ở monthly series; nếu daily weekly seasonality, m bằng bao nhiêu?
22. Với level=500 và seasonal additive +65, forecast bao nhiêu? Với level=700 thì sao?
23. Với seasonal multiplicative factor=1,20, level=500 và 700 cho forecast bao nhiêu?
24. Vì sao dữ liệu có zero booking khiến HW multiplicative có vấn đề?
25. Phân biệt Holt–Winters additive seasonal và ETS additive error.
26. Kể tên \(\alpha,\beta,\gamma,\phi,\ell,b,s,m,h\) và chức năng.
27. Seasonal offsets additive của case có tổng bằng bao nhiêu? Đây là luật tự nhiên hay quy ước?
28. Trong case 48 tháng, true level tại \(t=0,t=35,t=47\) là bao nhiêu?
29. Tính \(Y_{2022-01}\) theo level, seasonal, residual.
30. Tính \(Y_{2024-12}\) và \(Y_{2025-01}\) theo công thức sinh dữ liệu.
31. Tính \(Y_{2025-07}\) và \(Y_{2025-12}\) theo ba thành phần.
32. Tổng observed mỗi năm và cả 48 tháng là bao nhiêu?
33. Train/test split của case và forecast origin/horizons được xác định thế nào?
34. Tại origin 12/2024, baseline naïve level dự báo cả 2025 bằng bao nhiêu mỗi tháng?
35. Seasonal-naïve dự báo 2025-01, 2025-07, 2025-12 là bao nhiêu?
36. Trong baseline seasonal+drift, tính drift từ hai annual totals train.
37. Seasonal+drift dự báo 2025-01, 2025-07, 2025-12 là bao nhiêu?
38. Với 2025-01 actual=518, tính error \(f-a\) của cả ba baselines.
39. Với 2025-07 actual=672, tính error \(f-a\) của ba baselines.
40. Với 2025-12 actual=594, tính error \(f-a\) của ba baselines.
41. Tính tổng dự báo 2025 của ba baselines và so với actual tổng 2025.
42. MAE của ba baselines trên 12 tháng test là bao nhiêu?
43. RMSE và mean error \(f-a\) của ba baselines là bao nhiêu?
44. Viết công thức WAPE và tính WAPE của seasonal+drift trên test.
45. Tính seasonal MASE training scale và MASE của ba baselines.
46. Vì sao seasonal+drift có MAE thấp trong case mà không bảo đảm thắng trên dữ liệu thật?
47. Tại sao không lấy actual 2025-11 dự báo 2025-12 nếu origin cố định 12/2024?
48. Nếu thật sự forecast từng tháng rolling one-step trong 2025, việc dùng actual tháng trước có được không?
49. Nêu khác biệt giữa `SimpleExpSmoothing`, `Holt` và `ExponentialSmoothing` trong statsmodels.
50. Khi fit HW với monthly m=12 và 36 train points, có bao nhiêu vòng mùa vụ? Rủi ro gì?
51. Nêu ba kiểm tra sau khi fit trước khi công bố mô hình HW.
52. In-sample fitted residuals và 12-step out-of-sample forecast errors khác nhau ở đâu?
53. Vì sao SES fitted errors có ACF đỉnh mùa vụ có thể là tín hiệu sai specification?
54. MASE denominator bằng 0 nên báo thế nào? MAPE khi actual=0 có hợp lệ không?
55. Nếu count forecast của Holt âm, có nên lặng lẽ clip và xem như model đã đạt không?
56. Nêu hai phương án hợp lý để ước lượng khoảng dự báo, và vì sao ±1,96×SD không tự đúng cho mọi horizon.
57. Với *mini-case chi phí độc lập*, thiếu forecast 30 booking với \(c_{\rm under}=50.000\) VND/booking và dự báo thừa 30 với \(c_{\rm over}=20.000\), chi phí hai trường hợp?
58. Nếu tháng 02 thiếu dữ liệu ETL, có nên điền 0 để đủ 48 tháng không? Phải kiểm gì?
59. Một chiến dịch mới trùng thời gian forecast trend tăng: có thể nói chiến dịch gây tăng không? Cần phương pháp nào?
60. Viết memo 8–10 câu trình bày nguồn và metric, origin/horizon, baseline scores, điều chưa biết của SES/HW fitted, giới hạn và hướng dùng cho lập kế hoạch.

## 34. Gợi ý tự đối chiếu và đáp án

Phần đáp án được tách khỏi đề để người học tự làm trước. Số tiền ở câu 57 là **chi phí hư cấu của mini-case độc lập**; các con số booking ở phần khác thuộc đúng **một bộ 48 tháng** của mục 11.

1. Làm mượt hàm mũ là cập nhật states qua tổ hợp quan sát mới và trạng thái trước; trọng số \(y_{t-j}\) chứa \(\alpha(1-\alpha)^j\), giảm nhân theo tuổi khi \(0<\alpha<1\). Còn trọng số dành cho khởi tạo.
2. \(\ell_t=\alpha y_t+(1-\alpha)\ell_{t-1}\); \(\alpha\) là hệ số không đơn vị trong 0–1.
3. \(\alpha=0,1\) cho trọng số 10% quan sát mới, mượt nhưng chậm; \(\alpha=0,8\) cho trọng số 80%, phản ứng nhanh nhưng nhạy outlier. Chọn theo validation.
4. \(\widehat y_{t+h|t}=\ell_t\) cho mọi \(h\ge1\); đường forecast SES **phẳng**, vì không có trend/season states.
5. \(\ell_1=0,3(110)+0,7(100)=\boxed{103}\).
6. \(\ell_2=0,3(105)+0,7(103)=\boxed{103,6}\).
7. \(\ell_3=0,3(120)+0,7(103,6)=\boxed{108,52}\); forecast h=1 và h=2 đều **108,52** (đơn vị quan sát mini-case).
8. \(\ell_t=\alpha y_t+(1-\alpha)(\ell_{t-1}+b_{t-1})\); \(b_t=\beta(\ell_t-\ell_{t-1})+(1-\beta)b_{t-1}\); \(\widehat y_{t+h|t}=\ell_t+h b_t\).
9. \(\beta\) là **trọng số smoothing không đơn vị**, còn \(b_t\) là **slope booking tăng/giảm trên một kỳ**. Nhầm hai đại lượng sẽ sai ý nghĩa kết quả.
10. \(\ell_1=0,4(110)+0,6(110)=\boxed{110}\), \(b_1=0,2(110-100)+0,8(10)=\boxed{10}\).
11. \(\ell_2=0,4(125)+0,6(120)=\boxed{122}\), \(b_2=0,2(122-110)+0,8(10)=\boxed{10,4}\).
12. h=1: \(122+10,4=\boxed{132,4}\); h=2: \(122+20,8=\boxed{142,8}\); h=12: \(122+124,8=\boxed{246,8}\).
13. \(\widehat y_{t+h|t}=\ell_t+\big(\sum_{j=1}^{h}\phi^j\big)b_t\), với \(0<\phi<1\); tổng geometric series \(=\phi(1-\phi^h)/(1-\phi)\).
14. h=1: \(122+0,8(10,4)=\boxed{130,32}\). h=2: \(122+(0,8+0,64)10,4=\boxed{136,976}\).
15. Tổng hạn \(\phi/(1-\phi)=0,8/0,2=4\), nên level limit \(122+4(10,4)=\boxed{163,6}\). Damping chỉ là forecast mechanism, không thực sự chặn capacity.
16. Mini-case giữ \(\ell,b\) của Holt không damped để minh họa forecast; model damped fit lại dùng \(\phi\) trong **cả update** nên states sẽ có thể khác.
17. \(\ell_t=\alpha(y_t-s_{t-m})+(1-\alpha)(\ell_{t-1}+b_{t-1})\); \(b_t=\beta(\ell_t-\ell_{t-1})+(1-\beta)b_{t-1}\); \(s_t=\gamma(y_t-\ell_t)+(1-\gamma)s_{t-m}\). Forecast bằng level+hb+seasonal cùng vị trí ở vòng trước.
18. \(\ell_1=0,4(98+10)+0,6(105)=43,2+63=\boxed{106,2}\).
19. \(b_1=0,2(6,2)+0,8(5)=\boxed{5,24}\); \(s_1=0,3(98-106,2)+0,7(-10)=\boxed{-9,46}\).
20. Forecast quý 2 \(\ell_1+b_1+s_{\mathrm{Q2}}=106,2+5,24+0=\boxed{111,44}\).
21. Với dữ liệu **monthly**, m=12 là **12 quan sát (mỗi quan sát tương ứng một tháng)** trong một vòng **12 tháng**. Với dữ liệu **daily** và mùa vụ theo tuần, m=7 là **7 quan sát (mỗi quan sát tương ứng một ngày)** trong một vòng **7 ngày**. m luôn đo **số quan sát trên một vòng**, không phải số quan sát trên mỗi tháng/ngày.
22. Additive +65: level500→\(\boxed{565}\); level700→\(\boxed{765}\) booking.
23. Multiplicative factor1,20: level500→\(\boxed{600}\); level700→\(\boxed{840}\) booking. Seasonal impact theo tỷ lệ.
24. Mô hình nhân cần denominators/states và observations dương; zero có thể gây chia 0, ratio không xác định hoặc vi phạm yêu cầu library. Cân nhắc additive/count model/transform phù hợp.
25. Holt–Winters **additive seasonal** là cách tạo seasonal offset trong cập nhật; ETS(A,*,*) **additive error** xác định dạng innovations/error distribution. Hai trục cấu hình khác nhau.
26. \(\alpha\) level smoothing; \(\beta\) trend smoothing; \(\gamma\) seasonal smoothing; \(\phi\) damping; \(\ell\) level; \(b\) slope; \(s\) seasonal state; \(m\) periods/vòng; \(h\) forecast steps.
27. Tổng mùa vụ là **0**. Đó là quy ước normalization của additive indices và một tính chất **được đặt sẵn** trong case, không là luật dữ liệu thực.
28. \(t=0\): level **400**; \(t=35\): \(400+5×35=\boxed{575}\); \(t=47\): \(400+5×47=\boxed{635}\) booking.
29. Tháng 01/2022 \(Y=400-60-8=\boxed{332}\).
30. Tháng 12/2024 \(T=575,S=-35,R=-1\) nên \(Y=\boxed{539}\). Tháng 01/2025 \(T=580,S=-60,R=-2\) nên \(Y=\boxed{518}\).
31. Tháng 07/2025: \(610+65-3=\boxed{672}\). Tháng 12/2025: \(635-35-6=\boxed{594}\).
32. **2022=5.130; 2023=5.850; 2024=6.570; 2025=7.290**; tổng 48 tháng **24.840 booking**.
33. Train 2022-01…2024-12 **36 tháng**, origin **cuối 12/2024**, test 2025-01…2025-12 **12 tháng**, horizons **1–12** từ cùng origin.
34. Naïve forecast từ last observed 2024-12 **539** cho mỗi tháng của 2025. Nó không là 1-step rolling nếu dự báo 12 tháng cùng lúc.
35. Seasonal-naïve lấy cùng tháng 2024: Jan **463**, Jul **621**, Dec **539**.
36. Drift seasonal chuẩn hóa theo tháng: \((6570-5850)/12=\boxed{60\text{ booking}}\), là **chênh một năm của cùng tháng**, không là 60 booking tăng mỗi tháng liên tiếp.
37. Jan **463+60=523**; Jul **621+60=681**; Dec **539+60=599**.
38. Target Jan actual518: naïve \(539-518=\boxed{+21}\); seasonal-naïve \(463-518=\boxed{-55}\); seasonal+drift \(523-518=\boxed{+5}\) booking.
39. Jul actual672: naïve \(539-672=\boxed{-133}\); seasonal-naïve \(621-672=\boxed{-51}\); seasonal+drift \(681-672=\boxed{+9}\).
40. Dec actual594: naïve \(539-594=\boxed{-55}\); seasonal-naïve \(539-594=\boxed{-55}\); seasonal+drift \(599-594=\boxed{+5}\).
41. Actual 2025 total **7.290**. Naïve 539×12=**6.468** (thấp hơn actual 822). Seasonal-naïve dự báo tổng bằng tổng 2024 **6.570** (thấp hơn 720). Seasonal+drift dự báo \(6570+12×60=\boxed{7290}\), tổng bằng actual nhưng monthly errors vẫn khác 0.
42. Naïve total abs error864/12=**MAE72**; seasonal-naïve720/12=**MAE60**; seasonal+drift108/12=**MAE9** booking.
43. RMSE: naïve **≈82,71**, seasonal-naïve **≈60,81**, seasonal+drift **≈9,90** booking. Bias \(f-a\): **−68,50; −60,00; 0,00** tương ứng. Không nhầm forecast−actual với actual−forecast.
44. \(WAPE=100\sum|f-a|/\sum a\), khi \(\sum a>0\). Seasonal+drift \(108/7290×100\approx\boxed{1,48\%}\).
45. Training seasonal scale = mean \(|Y_t-Y_{t-12}|\) của 24 cặp trong 36 train = **60 booking**. MASE naïve \(72/60=\boxed{1,20}\), seasonal-naïve \(60/60=\boxed{1,00}\), seasonal+drift \(9/60=\boxed{0,15}\).
46. Rule tạo dữ liệu có mức nền tăng **5/tháng** và seasonal offsets lặp, nên chên cùng tháng năm sau khoảng +60; drift train khớp. Nếu thực tế có cycle, saturation, changes, shock hoặc một năm nhiễu mạnh, rule này có thể sai.
47. Cuối 2024 **chưa có actual 2025-11**. Dùng actual 2025-11 để dự báo 2025-12 được lập từ cuối 2024 là **future leakage**, không công bằng với 12-step forecast.
48. Có, nếu **rolling one-step** thực sự phát hành forecast sau khi actual tháng trước đã available/closed. Phải đổi mô tả bài toán và so mọi model theo cùng rolling origins.
49. `SimpleExpSmoothing`: level-only; `Holt`: level+trend, có thể damped; `ExponentialSmoothing`: thêm cấu hình trend/seasonal dạng HW (cũng có thể chỉ level/trend). Cần cùng initialization/version và fair evaluation.
50. Có **36/12=3 vòng mùa vụ**. Đủ để thử fit additive/mul với initialization thích hợp nhưng ít để khẳng định seasonal pattern ổn định; nguy cơ overfit, boundary/optimizer sensitivity.
51. Ví dụ kiểm convergence warnings/parameter bounds; residual ACF/pattern và bias; forecast finite/không âm hợp lý; out-of-sample metrics vs baselines; sensitivity theo cutoff/initialization.
52. In-sample fitted residuals đo sai lệch khi model đã fit trên **chính train** và có thể dùng thông tin toàn train; test 12-step errors đo dự báo từ **origin đã khóa** trên target chưa dùng fit, sát câu hỏi quyết định hơn.
53. SES không mô hình seasonal state, nên residual có pattern lag12 cho thấy cấu trúc mùa vụ còn sót. Nhưng ACF ở n=36 có uncertainty và có thể có trend/structural break; cần kiểm source và model assumptions.
54. MASE denominator=0 thì **không xác định**, báo N/A và dùng metric khác. MAPE với actual=0 là **không định nghĩa**; không tự gán 100%.
55. Không. Báo forecast gốc, điều tra model/data/constraints; nếu cần quyết định không âm thì áp business policy có lưu audit, hoặc dùng count model/distribution phù hợp.
56. Có thể dùng **ETS state-space forecast distribution** với error spec hợp lệ, hoặc bootstrap/calibration trên dữ liệu train/validation theo horizon; đều cần coverage backtest. Công thức ±1,96 SD bỏ dynamics/parameter uncertainty và giả định phân phối.
57. Chi phí thiếu \(30×50.000=\boxed{1.500.000\text{ VND}}\). Chi phí thừa \(30×20.000=\boxed{600.000\text{ VND}}\); tình huống hư cấu độc lập, cho thấy cần cost-sensitive decision.
58. **Không.** Kiểm ingestion watermark, completeness, calendar, metric definition, source retries và snapshot close. Chỉ sau khi xác nhận true zero mới điền 0; missing có thể cần impute theo giả định với uncertainty rõ.
59. **Không.** Forecast trend và marketing có thể cùng chuyển động do seasonality, demand/supply và confounding. Muốn nói nhân quả cần A/B/geo-lift hoặc quasi-experiment có điều kiện nhận dạng đáng tin; smoothing chỉ dự báo/mô tả.
60. Ví dụ: “Chúng tôi xây dựng chuỗi **confirmed bookings giả định**, một quan sát mỗi tháng, từ 2022–2025, với **24.840 booking** tổng. Dự báo được lập ở **cuối 12/2024** chỉ từ **36 tháng 2022–2024**, với horizon **12 tháng năm 2025**. Baseline level-naïve dự báo **539 booking/tháng**, seasonal-naïve lấy cùng tháng 2024 và baseline seasonal+drift cộng **60 booking** từ chênh bình quân 2024–2023. Trên holdout 2025, MAE lần lượt **72,00; 60,00; 9,00 booking**; đây là kết quả của dữ liệu mô phỏng, không phải performance của hệ thống thật. SES/Holt/Holt–Winters được hướng dẫn fit trên train nhưng cần chạy, kiểm convergence và đo cùng test trước khi kết luận thứ hạng. Dữ liệu chỉ có **ba vòng mùa vụ trong train** và một origin test, nên uncertainty và ổn định seasonal pattern còn hạn chế. Dự báo confirmed bookings không tự tương đương nhu cầu tài sản/nhân sự vì còn thời lượng thuê, hủy, nguồn cung và giới hạn công suất. Đội vận hành nên kiểm metric quality, calendar, capacity và chi phí under/over-planning trước khi ra quyết định. Nếu có can thiệp marketing, không suy tác động nhân quả từ kết quả smoothing.”

## 35. Checklist trước khi bàn giao mô hình dự báo

### 35.1. Metric và dữ liệu

- [ ] Metric booking confirmed có định nghĩa business, grain và event dedup rõ.
- [ ] Một booking chỉ được tính một lần theo policy, xử lý re-confirm/cancel phù hợp.
- [ ] Tần suất **monthly** thống nhất, timezone UTC→local theo calendar contract.
- [ ] Mọi tháng trong range có mặt và **đã chốt kỳ**; không so partial month với full.
- [ ] Missing khác true zero; không fill 0 khi nguồn chưa đầy đủ.
- [ ] Snapshot/as-of version và ingestion watermark có thể truy lại.
- [ ] Count không âm và đơn vị booking/tháng được ghi rõ.
- [ ] Thay đổi phạm vi sản phẩm, kênh, vùng, supply được annotate.
- [ ] Có kiểm outliers, duplicates, late events và source changes.
- [ ] Không biến level đã làm tròn thành số liệu observed nếu thực ra là forecast.
- [ ] Có kiểm calendar days, holiday, opening/closing periods khi phù hợp.
- [ ] Có kiểm count constrained bởi nguồn cung/capacity hay không.

### 35.2. Mô hình và công thức

- [ ] Biết SES cập nhật level bằng \(\alpha\), dự báo nhiều bước phẳng.
- [ ] Biết Holt cập nhật \(\ell,b\) bằng \(\alpha,\beta\), forecast \(\ell+hb\).
- [ ] Damped forecast dùng \(\sum_{j=1}^{h}\phi^j b\), không dùng \(\phi hb\) cho mọi h.
- [ ] Với HW, có update level, trend và seasonal state.
- [ ] m đúng số observations trên một seasonal cycle.
- [ ] Đã chọn additive vs multiplicative seasonal dựa trên shape/level và validity.
- [ ] Không dùng multiplicative seasonal với data zero/negative không hợp lệ.
- [ ] Hiểu HW seasonal type và ETS error type là hai trục khác nhau.
- [ ] Smoothing params được fit/tune bằng train/validation, không nhìn outer test.
- [ ] Initialization method, optimizer/version và seasonal indices rõ.
- [ ] Có kiểm optimizer warnings, boundary parameters, fit stability.
- [ ] Không lấy oracle trend/seasonal của mô phỏng làm features forecasting.
- [ ] Kiểm sensitivity với training cutoff, demand shifts và selected model.
- [ ] Residual diagnostics gồm bias, ACF, seasonal leftover, outliers/variance.
- [ ] Không chọn mô hình chỉ bằng in-sample SSE hoặc hình dạng forecast đẹp.

### 35.3. Backtesting và uncertainty

- [ ] Có **forecast origin**, **target period** và **horizon** ở mỗi forecast row.
- [ ] Training 2022–2024, test 2025 được khóa trước fit.
- [ ] Không đưa actual 2025 vào states/hyperparams khi dự báo từ 2024-12.
- [ ] Các baselines và fitted models được so trên đúng cùng 12 target months.
- [ ] Nếu dùng rolling one-step, mọi mô hình đều được đánh giá rolling one-step.
- [ ] Nếu dùng fixed-origin multi-step, không dùng actual giữa test.
- [ ] Có validation trong train để tuning, không tune trên outer test rồi báo unbiased.
- [ ] Với từng horizon cần nhiều origins nếu muốn error distribution đáng tin.
- [ ] MAE/RMSE/bias/WAPE/MASE được tính cùng denominator và dấu đúng.
- [ ] MASE scale lấy train, không test; xử lý scale=0.
- [ ] MAPE không dùng máy móc khi actual=0.
- [ ] Có kiểm forecast finite/không âm hợp lý với count.
- [ ] Point forecast không được trình bày như chắc chắn; có intervals/scenarios nếu cần.
- [ ] Prediction intervals phải có method và kiểm empirical coverage, không bịa ±1,96 SD.
- [ ] Model comparisons không dựa vào một kết quả may mắn của một origin duy nhất.
- [ ] Có đánh giá theo business loss khi under/over-forecast khác chi phí.
- [ ] Prediction/metrics được lưu kèm version và actual snapshot.

### 35.4. Diễn giải và quyết định

- [ ] Đã phân biệt mô hình dự báo với phân tích nhân quả marketing/giá.
- [ ] Đã nêu seasonal amplitude/ratio và rủi ro structural break.
- [ ] Khi demand/capacity thay đổi, có scenario thay vì extrapolate vô điều kiện.
- [ ] Không đồng nhất booking forecast với nhu cầu tồn kho hay lãi ròng.
- [ ] Có chuyển từ bookings sang asset-days/service hours bằng mô hình riêng.
- [ ] Có guardrails chất lượng, cancellation, refunds, user experience và chi phí.
- [ ] Có người chịu trách nhiệm kiểm data drift, retraining và alert.
- [ ] Khi mô hình mới fail, có baseline/fallback trước khi ra quyết định.
- [ ] Nội dung ví dụ được ghi rõ **hư cấu**, không coi là KPI thực tế.
- [ ] Memo tách **sự thật quan sát, mô hình đã fit, score trên holdout, giả định và hành động**.

## 36. Tổng kết

**SES** là phương pháp cập nhật mức với trọng số giảm theo hàm mũ; dự báo nhiều bước của SES nằm ngang. **Holt** thêm trạng thái xu hướng và ngoại suy \(\ell+h b\); **Holt damped** dùng hệ số \(\phi\) để giảm đóng góp slope ở horizon xa. **Holt–Winters** thêm trạng thái mùa vụ với **offset additive** hoặc **factor multiplicative**, tùy biên độ dao động theo số lượng hay theo tỷ lệ. **ETS** mở rộng cách hiểu thành một mô hình có cấu trúc error–trend–seasonal; cần tách error type với seasonal type và không tự giả định prediction intervals.

Trong bộ **48 tháng confirmed bookings hư cấu**, ta tạo được **24.840 booking**, mức nền \(400+5t\), seasonal offsets lặp 12 tháng và residuals nhỏ. Với **36 tháng train** và forecast origin cuối **12/2024**, ba baseline fixed-origin trên **12 tháng 2025** cho MAE **72,00 (naïve level)**, **60,00 (seasonal-naïve)** và **9,00 (seasonal+drift)** booking. Đây là đối soát số học của case, **không phải kết quả fit SES/Holt/HW**, càng không phải bằng chứng một phương pháp thắng ở mọi dữ liệu.

**Ghi nhớ cuối bài:** trước khi chọn exponential smoothing hãy khóa metric, grain, thời điểm dữ liệu sẵn có và horizon; học đúng công thức cập nhật level–trend–seasonality; fit và tune trên training/validation trong thời gian; so với baselines trên test chưa từng dùng để chọn mô hình; kiểm residual, lỗi, uncertainty và chi phí quyết định sai. Chỉ khi làm được những việc đó, dự báo mới hỗ trợ kế hoạch vận hành có căn cứ thay vì biến một đường dự đoán trông đẹp thành lời khẳng định chắc chắn.
