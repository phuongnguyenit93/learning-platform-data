# ARIMA và điều kiện lựa chọn theo cấu trúc chuỗi

## Mục tiêu học tập

Trong chương **Dự báo** của module **DATA_ANALYTICS**, câu hỏi kinh doanh thường không phải “mô hình ARIMA nào phức tạp nhất?”, mà là:

> **Chuỗi dữ liệu có cấu trúc gì, cần dự báo ở chân trời nào, liệu ARIMA/SARIMA có phù hợp và làm sao chứng minh mô hình hữu ích hơn một dự báo nền đơn giản?**

Một nhà phân tích có thể dự báo số booking hoàn tất mỗi tháng để lên kế hoạch vận hành, doanh thu thuê bao để chuẩn bị ngân sách hoặc số hồ sơ cần xử lý để lập lịch nhân sự. Cả ba đều cần xem **thời gian, tính lặp, dữ liệu thiếu, ngoại lệ, sự thay đổi cơ chế** trước khi chọn mô hình. Không được coi số tương quan trong quá khứ là bằng chứng một can thiệp đã gây ra doanh thu.

Sau bài học, người học có thể:

1. Phân biệt **mức (level), xu hướng, mùa vụ, chu kỳ, tự tương quan, nhiễu và đứt gãy cấu trúc**.
2. Phát biểu mô hình **ARIMA(p,d,q)** và **SARIMA(p,d,q)(P,D,Q)\(_s\)**, ý nghĩa của mỗi bậc, phần dư và giả định.
3. Chọn cách **sai phân thường \(d\)** và **sai phân mùa vụ \(D\)** dựa trên cấu trúc, không máy móc đặt \(d=D=1\).
4. Dùng đồ thị, **ACF/PACF**, kiểm tra tính dừng, phân rã và kiến thức nghiệp vụ để tạo danh sách ứng viên.
5. Phân biệt **ARIMA có drift**, **seasonal naive**, **seasonal drift** và **SARIMA**; hiểu vì sao một mô hình đơn giản có thể thắng mô hình phức tạp.
6. Thiết kế **time-based train/validation/test split**, rolling-origin backtest và so sánh sai số phù hợp với quyết định kinh doanh.
7. Kiểm tra **innovation residuals**, Ljung–Box, mô hình còn sót cấu trúc, outliers, forecast intervals và coverage.
8. Nhận biết giới hạn của ARIMA khi có **nhiều số 0, chuỗi ngắn, nhu cầu ngắt quãng, biến ngoại sinh, thay đổi chính sách, outliers hoặc nhiều chuỗi phân cấp**.
9. Thực hiện mã tái lập bằng **Python/statsmodels** và **base R/stats::arima**; chuẩn bị dữ liệu tháng với SQL PostgreSQL.
10. Diễn giải dự báo như **một phân phối có sai số và giả định**, không phải con số chắc chắn, rồi trình bày khuyến nghị có căn cứ.

> **Toàn bộ số liệu, thời điểm và nguồn dữ liệu trong bài là giả lập để dạy phương pháp, không phải dữ liệu kinh doanh thật của Rental App.** Không có yêu cầu thực hành bổ sung hay ghi chú riêng. Các công thức dưới đây sử dụng ký hiệu quốc tế nhưng giải thích và bài tập bằng tiếng Việt.

## 1. Chốt câu hỏi kinh doanh trước khi nói đến ARIMA

Một bản kế hoạch dự báo tối thiểu trả lời:

| Câu hỏi | Ví dụ cho bộ số giả lập |
| --- | --- |
| **Dự báo đại lượng nào?** | Số booking hoàn tất trong tháng |
| **Đơn vị quan sát là gì?** | Booking duy nhất; đếm theo tháng hoàn tất |
| **Tần suất?** | Một quan sát mỗi tháng, UTC |
| **Thời gian sẵn có?** | 01/2022–12/2025, đúng 48 tháng |
| **Mốc ra quyết định (origin)?** | Sau 31/12/2024 khi tạo forecast holdout |
| **Horizon?** | 1–12 tháng; đánh giá một forecast 12 tháng cùng origin |
| **Lịch phát hành dự báo?** | Cuối mỗi tháng, sau kiểm tra completeness |
| **Chi phí sai số?** | Thiếu năng lực xử lý booking hoặc thừa ca nhân sự |
| **Biến đã biết trong tương lai?** | Tháng lịch; chưa có giá/marketing spend tương lai |
| **Baseline tối thiểu?** | Naive và seasonal naive |
| **Quy tắc đánh giá?** | Walk-forward trong train; test 2025 sử dụng một lần |
| **Giới hạn?** | Không chứng minh nguyên nhân và không đảm bảo mô hình đứng vững sau thay đổi thị trường |

**Forecast target** phải nhất quán với hành động: nếu bộ phận vận hành cần số hồ sơ **đến (arrivals)**, dự báo số booking **hoàn tất (completions)** có thể khác. Không đổi nhãn target theo tiện lợi của dữ liệu sẵn có.

### 1.1. Vấn đề grain và thời điểm

Một booking có thể phát sinh nhiều events, thay đổi trạng thái hoặc bị retry. Để tạo chuỗi số booking hoàn tất:

1. Xác định `booking_id` duy nhất.
2. Xác định **completion_at** nghiệp vụ, không thay bằng ngày ingested.
3. Chuẩn hóa final status, de-duplicate và correction policy.
4. Đếm mỗi booking **một lần** trong tháng hoàn tất.
5. Chốt timezone và lịch tài chính/vận hành.
6. Bảo đảm dữ liệu của tháng cuối **đã mature** trước khi kết luận có giảm cầu.

**Nếu dữ liệu tháng 12 mới tới ngày 15, không tự coi số tháng 12 là số cả tháng.** Đây là vấn đề *partial period censoring*, không phải tín hiệu mùa vụ.

## 2. Chuỗi thời gian có những thành phần cấu trúc nào?

Một biểu diễn mô tả phổ biến:

\[
y_t=T_t+S_t+C_t+I_t,
\]

với \(T_t\) xu hướng, \(S_t\) mùa vụ, \(C_t\) các dao động dài hơn không nhất thiết định kỳ, \(I_t\) thành phần bất thường. Đây là **mô tả cộng**; không mặc nhiên có thể tách từng phần chính xác hoặc cho quan hệ nhân quả.

Nếu biên độ mùa vụ tăng theo mức chuỗi, đôi khi mô hình nhân phù hợp hơn:

\[
y_t=T_t\times S_t\times I_t.
\]

Log-transform khi \(y_t>0\) có thể giúp biến cấu trúc nhân thành cộng và ổn định variance, nhưng tạo bài toán **back-transform và bias**, không tự giải bằng exponentiate point forecast.

### 2.1. Phân biệt các dạng cấu trúc

| Đặc điểm | Dấu hiệu thường gặp | Hệ quả khi chọn mô hình |
| --- | --- | --- |
| Mean ổn định quanh mức | Không có drift/trend rõ | ARMA/ARIMA \(d=0\) là ứng viên |
| Trend ngẫu nhiên | Mức đổi chậm, first difference có thể ổn định | Thử \(d=1\), so với random walk |
| Trend tất định | Tăng gần tuyến tính, residual sau detrend ổn định | Regression với time + ARMA errors cũng đáng thử |
| Mùa vụ chu kỳ \(s\) | Lặp theo tháng/quý/tuần | Seasonal naive, seasonal regressors hoặc SARIMA |
| Mùa vụ + trend | Level tăng và seasonal pattern lặp | SARIMA hoặc trend + seasonal regression |
| Autocorrelation ngắn hạn | Lags ngắn còn cấu trúc | AR/MA terms có thể giúp |
| Volatility thay đổi | Độ phân tán lớn hơn ở mức cao hoặc sau shock | Transform/model variance, interval calibration |
| Đứt gãy cơ chế | Sau đổi giá, sản phẩm, luật hoặc tracking | ARIMA lịch sử có thể sai, cần intervention/scenario |
| Nhiều zero, intermittent | Hàng tháng phần lớn bằng 0 | ARIMA Gaussian có thể rất yếu |
| Cumulative series | Tổng cộng dồn luôn tăng | Cần xem flow/increments, không tự xem “trend mạnh” là nhu cầu thực |

### 2.2. “Chu kỳ” khác “mùa vụ”

Mùa vụ có **chu kỳ lịch tương đối ổn định**: ví dụ số booking tăng vào tháng 7 hằng năm, \(s=12\) cho monthly data. Chu kỳ kinh tế có thể dài/ngắn thay đổi và không gắn với vị trí lịch cố định; đừng ép mọi dao động dài thành seasonal ARIMA.

### 2.3. Số đếm và không âm

Booking count phải là số nguyên không âm, còn dự báo ARIMA theo mô hình tuyến tính Gaussian **có thể âm hoặc có phần thập phân**. Với mức count lớn (ví dụ 100–220/tháng), dự báo liên tục rồi dùng công suất kế hoạch có thể đủ thực dụng; với chuỗi ít sự kiện/zero-inflated, cân nhắc **Poisson/negative-binomial state-space, intermittent demand methods, hoặc aggregation** thay vì coi negative forecast là lỗi làm tròn đơn thuần.

## 3. ARIMA: mô hình hóa quan hệ theo độ trễ sau sai phân

**ARIMA(p,d,q)** có ba bậc:

- \(p\): số thành phần **autoregressive (AR)** của chuỗi đã sai phân.
- \(d\): bậc **ordinary differencing**, thường 0 hoặc 1, đôi khi 2 khi có lý do đặc biệt.
- \(q\): số thành phần **moving average (MA)** của nhiễu đổi mới, **không** phải trung bình trượt thủ công 3 tháng.

Đặt toán tử trễ \(By_t=y_{t-1}\). Sai phân bậc một:

\[
\Delta y_t=(1-B)y_t=y_t-y_{t-1}.
\]

Với \(x_t=(1-B)^dy_t\), mô hình ARMA tổng quát:

\[
\boxed{
\phi(B)x_t=c+\theta(B)\varepsilon_t,
}
\]

trong đó:

\[
\phi(B)=1-\phi_1B-\cdots-\phi_pB^p,
\]

\[
\theta(B)=1+\theta_1B+\cdots+\theta_qB^q,
\]

và \(\varepsilon_t\) là innovation. Dấu của hệ số MA phụ thuộc quy ước phần mềm; so sánh **phương trình và thư viện** trước khi chuyển tham số giữa triển khai.

### 3.1. Những mô hình con

| Cấu hình | Tên/diễn giải gần đúng | Kịch bản thích hợp |
| --- | --- | --- |
| ARIMA(0,0,0) có mean | White-noise quanh mức không đổi | Chuỗi ổn định, không tương quan |
| ARIMA(1,0,0) | AR(1) trên mức | Tự tương quan ở level, stationary |
| ARIMA(0,0,1) | MA(1) | Innovation correlation ở lag gần |
| ARIMA(1,0,1) | ARMA(1,1) | Chuỗi stationary có AR và MA |
| ARIMA(0,1,0), no drift | Random walk | Bước tiếp theo kỳ vọng là mức cuối |
| ARIMA(0,1,0), drift | Random walk with drift | Có drift trung bình của increments |
| ARIMA(1,1,0) | AR(1) trên sai phân | Thay đổi tháng có phụ thuộc lag |
| ARIMA(0,1,1) | MA(1) trên sai phân | Chênh lệch bị ảnh hưởng nhiễu kỳ trước |

**MA(q) trong ARIMA không đồng nghĩa rolling average(q).** MA(q) dùng **innovations chưa quan sát** được ước lượng trong model, không phải trung bình đơn giản của các điểm dữ liệu gần nhất.

### 3.2. Đặc điểm mà mô hình không khẳng định

ARIMA mô hình hóa **động lực dự báo có điều kiện từ quá khứ**, không cho biết việc tăng marketing spend đã **gây** ra lượng booking. Ngay cả khi một hệ số AR dương và dự báo tốt, không được diễn giải thành tác động của chương trình kinh doanh.

### 3.3. Mô hình mức và sai phân cần nhất quán

Nếu \(d=1\), mô hình ARMA được fit trên **increments** về mặt đại số; dự báo \(y_{t+h}\) cần **tích lũy** dự báo increments và gắn với mức cuối cùng. Các thư viện ARIMA đã xử lý việc trở lại level khi gọi `forecast`; không được cộng vào level lần nữa.

Nếu tự fit ARMA lên `np.diff(y)` rồi dự báo, người viết phải **tự hoàn nguyên sai phân** đúng thứ tự. Sai chỗ này có thể làm dự báo lệch hàng trăm đơn vị.

## 4. Tính dừng: một điều kiện quan trọng, không phải “mọi đồ thị phẳng”

Một quá trình **weakly stationary** có mean và covariance structure không đổi theo thời điểm, với covariance phụ thuộc **lag** chứ không phụ thuộc ngày tuyệt đối. ARMA cơ bản giả định dạng này cho phần chuỗi sau xử lý, cùng điều kiện ổn định của hệ số.

### 4.1. Stationary quanh mức cố định

Ví dụ:

\[
y_t=100+u_t,\quad E[u_t]=0,
\]

với \(u_t\) AR(1) stationary nếu \(|\phi|<1\). Chênh lệch tháng có thể khác 0 nhưng không có trend level dài hạn.

### 4.2. Random walk không dừng ở level

\[
y_t=y_{t-1}+\varepsilon_t.
\]

Nếu innovations có variance cố định, variance của \(y_t\) tăng theo thời gian và series level **không stationary**, trong khi:

\[
\Delta y_t=\varepsilon_t
\]

stationary trong mô hình lý tưởng. Đây là nguyên mẫu khiến \(d=1\) có ý nghĩa.

### 4.3. Deterministic trend không nhất thiết là unit root

Nếu:

\[
y_t=100+2t+u_t
\]

với \(u_t\) stationary, việc fit **trend regression + ARMA errors** có thể bảo toàn ý nghĩa trend khác với unit-root differencing. Dùng differencing máy móc có thể khiến forecast uncertainty/long-run assumptions không phù hợp.

### 4.4. Biến đổi không đồng nghĩa tính dừng

Log-transform, Box–Cox, detrending và differencing xử lý **những vấn đề khác nhau**:

- Log/Box–Cox: thường hỗ trợ ổn định **biên độ/variance** và giữ không âm khi back-transform phù hợp.
- Detrend: loại **mức thay đổi tất định** có thể giải thích bởi time regression.
- Differencing: loại **stochastic integration/unit-root type** khi thích hợp.
- Seasonal differencing: loại pattern lặp dưới cấu trúc seasonal unit root nếu có.

Không cứ thấy trend là làm log + \(d=1\) + \(D=1\) cùng lúc; dễ **over-differencing** và mất thông tin dự báo.

## 5. Sai phân thường \(d\): chọn bậc tối thiểu đủ dùng

### 5.1. Sai phân bậc một

Với chuỗi nhỏ:

\[
y=(100,104,107,112,116,120),
\]

đặt \(\Delta y_t=y_t-y_{t-1}\), được:

\[
\boxed{\Delta y=(4,3,5,4,4).}
\]

Chuỗi mức có xu hướng tăng, increments quanh 4. Đây là ví dụ để học phương pháp, **6 điểm không đủ** cho ARIMA/SARIMA production.

### 5.2. Sai phân bậc hai

\[
\Delta^2 y_t
=\Delta y_t-\Delta y_{t-1}.
\]

Với cùng toy series:

\[
\Delta^2 y=(-1,2,-1,0).
\]

Dùng \(d=2\) chỉ khi có cơ sở vững về trend/integration còn lại sau sai phân thứ nhất; \(d=2\) khiến forecast levels nhạy và interval thường mở rộng, đặc biệt ở horizon dài.

### 5.3. Dấu hiệu over-differencing

- ACF của chuỗi đã sai phân có spike âm lớn ở lag 1.
- Forecast trở nên rung lắc bất thường hoặc uncertainty tăng nhanh.
- MA coefficient gần vùng biên không invertible.
- Một mô hình \(d=0\) có deterministic trend và diagnostics tốt hơn.
- Hiệu quả out-of-sample suy giảm dù AIC in-sample trông đẹp.

Spike ACF âm lag1 **không đủ** tự kết luận over-differencing; là dấu hiệu cần đối chiếu đồ thị, model alternatives và backtest.

### 5.4. ADF/KPSS không tự quyết định \(d\)

| Kiểm định | Null hypothesis | Nếu p nhỏ, thường gợi ý |
| --- | --- | --- |
| **ADF** | Có unit root | Chống lại unit-root null |
| **KPSS** | Level- hoặc trend-stationarity, tùy regression | Chống lại stationarity null |

Hai kiểm định có **null khác nhau**, và kết luận phụ thuộc lag selection, sample size, deterministic terms, structural breaks và seasonal effects. Không viết “ADF p>0,05 chứng minh chuỗi nonstationary” — đó chỉ là **chưa bác bỏ null**, có thể do power yếu. Với 36 tháng training, cả hai cần diễn giải cẩn trọng.

Quy trình hợp lý: plot level → domain trend → ACF/PACF → thử \(d=0,1\) khi có lý do → diagnostic residual → rolling-origin performance; dùng kiểm định như **bằng chứng bổ trợ**, không phải nút tự động.

## 6. SARIMA: mùa vụ làm thay đổi điều kiện lựa chọn

Chuỗi theo tháng có thể lặp pattern mỗi năm, tức \(s=12\). **SARIMA(p,d,q)(P,D,Q)\(_s\)** mở rộng ARIMA với:

- \(P\): seasonal AR lags \(s,2s,\ldots\).
- \(D\): seasonal differencing order.
- \(Q\): seasonal MA terms ở multiples of \(s\).
- \(s\): chu kỳ mùa vụ theo số observations.

Dạng toán tử:

\[
\boxed{
\Phi(B^s)\phi(B)
(1-B)^d(1-B^s)^D y_t
=c+\Theta(B^s)\theta(B)\varepsilon_t.
}
\]

### 6.1. Sai phân mùa vụ

Với monthly \(s=12\):

\[
\Delta_{12}y_t=(1-B^{12})y_t=y_t-y_{t-12}.
\]

Đây là **chênh giữa cùng tháng của hai năm liên tiếp**, không phải lấy 12 kỳ làm rolling mean.

Nếu kết hợp \(d=1,D=1\):

\[
\Delta\Delta_{12}y_t
=(1-B)(1-B^{12})y_t
=y_t-y_{t-1}-y_{t-12}+y_{t-13}.
\]

Một tháng dùng tới **lag 13**, và tổng số điểm hiệu quả giảm đáng kể. Với chuỗi 24 tháng, tham số seasonal AR/MA nhiều thường không ổn định.

### 6.2. Khi nào D=1?

D=1 có thể hợp lý nếu seasonal pattern mang dạng **stochastic seasonality** và seasonal differencing giúp ổn định structure. Không phải mọi chuỗi có pattern 12 tháng đều cần \(D=1\).

Nếu mùa vụ khá **ổn định/tất định**, mô hình regression với monthly dummies/Fourier terms và ARMA errors, hoặc một SARIMA \(D=0\) có seasonal AR/MA phù hợp, có thể tốt hơn. Kiểm tra **backtest + residuals** chứ không chọn theo tên mô hình.

### 6.3. Mùa vụ khác nhau theo tần suất

| Tần suất | Pattern thường cần xem | \(s\) gợi ý |
| --- | --- | ---: |
| Monthly | Lặp hàng năm | **12** |
| Quarterly | Lặp năm | **4** |
| Weekly | Lặp gần một năm | Khoảng **52**, cần chú ý lịch 53 tuần |
| Daily | Ngày trong tuần | **7** |
| Hourly | Giờ trong ngày | **24** |

Daily có thể đồng thời weekly + yearly, hourly có thể daily + weekly. **SARIMA đơn mùa vụ** mô hình hóa một seasonal period chuẩn, không tự giải quyết mọi **multiple seasonalities**. Khi cần nhiều chu kỳ, cân nhắc dynamic regression với Fourier terms, TBATS, MSTL + mô hình phần dư hoặc công cụ phù hợp khác.

### 6.4. Không dùng seasonality giả nếu không có chu kỳ quan sát đủ

Một chuỗi chỉ có 15 tháng monthly gần như không cho phép kiểm chứng seasonal year-to-year đáng tin. Một seasonal AR/MA \(s=12\) với nhiều tham số thường rất yếu. Trước khi chọn seasonal model, cần:

- Có đủ nhiều chu kỳ, ideally nhiều năm nếu monthly.
- Tính nhất quán của vị trí tháng và lịch.
- Không có gaps/duplicate months chưa xử lý.
- Kiểm tra baseline seasonal naive.
- Đánh giá hiệu quả OOS ở cùng các tháng/horizons.

## 7. ACF và PACF: công cụ gợi ý, không phải công thức chọn bậc

**ACF** đo tương quan giữa \(x_t\) và \(x_{t-k}\), còn **PACF** đo tương quan trực tiếp của lag k sau khi điều chỉnh các lags trung gian trong một cách ước lượng cụ thể. Nên xem chúng trên **chuỗi thích hợp đã xử lý xu hướng/mùa vụ**, không chỉ level còn trend mạnh.

Các heuristic cổ điển trong lý tưởng stationary:

- **AR(p):** PACF thường “cut off” sau p, ACF có thể giảm dần.
- **MA(q):** ACF thường “cut off” sau q, PACF có thể giảm dần.
- **ARMA:** cả hai thường giảm dần.
- **Seasonal effects:** spikes quanh lag \(s,2s\), có thể gợi ý seasonal terms.

Nhưng:

1. Mẫu ngắn → bands rộng và spikes ngẫu nhiên.
2. Differencing chọn sai → ACF/PACF dễ bị diễn giải sai.
3. Trend và outliers → spikes không phản ánh AR/MA thuần.
4. Các mẫu ARIMA gần nhau có forecast tương đương.
5. Chọn mô hình chỉ theo ACF nhìn thấy có nguy cơ data snooping.

**Quy tắc tốt:** ACF/PACF sinh **candidate set nhỏ**, sau đó so **rolling-origin metrics, residual diagnostic, tính ổn định và mức độ phức tạp**.

## 8. Ví dụ kiểm tay: ARIMA(0,1,0) có drift

Sử dụng:

\[
y=(100,104,107,112,116,120).
\]

Các increment:

\[
(4,3,5,4,4).
\]

Mean increment:

\[
\hat\mu=\frac{4+3+5+4+4}{5}
=\boxed{4}.
\]

Với **random walk + constant drift**:

\[
y_t=y_{t-1}+\mu+\varepsilon_t.
\]

Điểm dự báo:

\[
\boxed{\hat y_{T+h|T}=y_T+h\hat\mu.}
\]

Ở \(y_T=120\):

| Horizon | Naive random walk no drift | Random walk with drift |
| --- | ---: | ---: |
| \(h=1\) | **120** | **124** |
| \(h=2\) | **120** | **128** |
| \(h=3\) | **120** | **132** |

**Đây là dự báo kiểm tay dưới giả định mô hình**, không phải kết quả kiểm chứng trên chuỗi tương lai.

### 8.1. Innovation và khoảng dự báo minh họa

Trừ drift 4 khỏi increments: \((0,-1,+1,0,0)\). Sample variance của 5 increments:

\[
s^2=\frac{0^2+(-1)^2+1^2+0^2+0^2}{5-1}
=\boxed{0{,}5}.
\]

Nếu **coi drift 4 và innovation variance 0,5 như đã biết**, \(\varepsilon\) độc lập Gaussian, thì:

\[
Var(y_{T+h}-\hat y_{T+h|T})=h(0{,}5).
\]

Khoảng 95% minh họa tại \(h=3\):

\[
132\pm1{,}96\sqrt{3(0{,}5)}
\approx\boxed{[129{,}60,\ 134{,}40]}.
\]

**Không dùng khoảng hẹp này làm interval production:** nó **bỏ qua uncertainty do ước lượng drift và variance từ 6 điểm**, chưa xét structural change, heavy tails hoặc model misspecification. Interval thực cần được phần mềm ước lượng và **đánh giá coverage** bằng backtest.

### 8.2. Drift có thể không bền

Nếu increments tăng trong sáu tháng do một campaign chỉ diễn ra tạm thời, dùng drift +4 mãi sẽ dự báo tăng tuyến tính quá mức. Cần có kế hoạch cho **regime changes, known future policy** và so baseline phù hợp.

## 9. Tình huống chính: 48 tháng booking giả lập

Bài dùng chuỗi **48 tháng**:

- **01/2022–12/2025** (đủ 4 năm × 12 tháng).
- Đơn vị: **số booking hoàn tất/tháng**.
- Không có gaps/missing trong dữ liệu mô phỏng.
- Tháng lịch cố định theo UTC và count không âm.
- Một **xu hướng tăng khoảng 2 booking/tháng**, cộng một mẫu seasonal pattern 12 tháng và nhiễu nhỏ có thể tái tạo.

### 9.1. Công thức sinh dữ liệu

Đặt \(t=0,\ldots,47\), \(m(t)=t\bmod12\) (0 là tháng 1):

\[
\boxed{
y_t=120+2t+S_{m(t)}+e_t.
}
\]

Seasonal adjustments \(S\) theo tháng 1→12:

\[
\boxed{
S=(-15,-12,-8,-3,3,10,16,15,10,5,-5,-16).
}
\]

Tổng seasonal adjustments:

\[
\sum_{m=1}^{12}S_m=\boxed{0}.
\]

Nhiễu giả lập \(e_t\) được định nghĩa đầy đủ trong code; không sử dụng random seed bên ngoài. Chuỗi này được **thiết kế có deterministic trend + stable additive annual seasonality**, nên là bài tập so sánh ARIMA/SARIMA với seasonal baseline và **regression trend + month effects**. Vì biết công thức sinh dữ liệu ở đây, người học biết “ground truth”; trong thực tế **không biết trước** decomposition.

### 9.2. Một số giá trị kiểm tay

| Tháng | \(t\) | Trend base \(120+2t\) | Seasonal \(S_m\) | Noise \(e_t\) | Booking \(y_t\) |
| --- | ---: | ---: | ---: | ---: | ---: |
| **01/2022** | 0 | 120 | −15 | −3 | **102** |
| **12/2022** | 11 | 142 | −16 | 0 | **126** |
| **01/2023** | 12 | 144 | −15 | +1 | **130** |
| **12/2023** | 23 | 166 | −16 | +2 | **152** |
| **01/2024** | 24 | 168 | −15 | −1 | **152** |
| **12/2024** | 35 | 190 | −16 | +1 | **175** |
| **01/2025** | 36 | 192 | −15 | +2 | **179** |
| **12/2025** | 47 | 214 | −16 | −2 | **196** |

Tổng bookings theo từng năm:

| Năm | Tổng booking |
| --- | ---: |
| **2022** | **1.572** |
| **2023** | **1.861** |
| **2024** | **2.148** |
| **2025** | **2.437** |

Năm 2025 **chỉ dùng như final holdout**, không chọn bậc hoặc tune mô hình dựa vào nó khi đưa ra phương án cuối.

### 9.3. Tách dữ liệu đúng thời gian

- **Development/train pool:** 01/2022–12/2024, **36 tháng**.
- **Validation:** rolling-origin windows **nằm trong 36 tháng này**, không dùng năm 2025 để chọn mô hình.
- **Final test:** 01/2025–12/2025, **12 tháng**.
- **Forecast origin khi đánh giá final test:** ngay sau **12/2024**, chỉ dùng những gì đã biết đến lúc đó.
- **Horizon test:** 1–12 tháng cùng một origin (multi-step static forecast).

Nếu mỗi tháng cập nhật mô hình bằng dữ liệu 2025 đã thực sự xuất hiện, đó là một **walk-forward operational evaluation khác**, không được so trực tiếp sai số với static-origin forecast 12 tháng như cùng protocol.

### 9.4. Seasonal naive: baseline rất quan trọng

Với monthly seasonality \(s=12\), forecast 2025:

\[
\hat y_{2025,m}=y_{2024,m}.
\]

Hai dự báo kiểm tay:

- **01/2025:** forecast **152** (01/2024), actual **179**, absolute error **27**.
- **12/2025:** forecast **175** (12/2024), actual **196**, absolute error **21**.

Vì trong tình huống synthetic có trend, seasonal naive **thiếu xu hướng khoảng 24 bookings/năm**. Tổng 12 absolute errors của seasonal naive = **289**:

\[
\boxed{MAE_{snaive}=289/12\approx24{,}0833\text{ bookings/tháng}.}
\]

Và:

\[
\boxed{
WAPE_{snaive}=289/2437\approx11{,}86\%.
}
\]

Đây là **baseline thực tính từ dữ liệu đã sinh**, không phải dự báo ARIMA được fit. Việc một mô hình phức tạp thắng seasonal naive trên chuỗi cố tình có trend không tự chứng minh nó tốt trên dữ liệu thị trường có break.

## 10. Chọn ứng viên từ cấu trúc, không từ tên mô hình

Với chuỗi có trend + tháng trong ví dụ, candidate set nên nhỏ và rõ lý do:

| Ứng viên | Cấu trúc nắm bắt | Ưu/nhược |
| --- | --- | --- |
| Last-value naive | Mức hiện tại kéo dài | Baseline tối thiểu, không mùa vụ |
| Seasonal naive \(s=12\) | Pattern cùng tháng năm trước | Không điều chỉnh trend |
| Seasonal naive + year-on-year drift | Mùa vụ + thay đổi hàng năm ước lượng | Dễ hiểu, drift có thể không ổn định |
| ARIMA(0,1,0) + drift | Random walk có drift | Không mô hình mùa vụ |
| ARIMA(1,1,0) + drift | Có dynamics trên monthly increments | Có thể không giải quyết seasonal residue |
| ARIMA(0,1,1) + drift | MA dynamics trên increments | Cũng không tự giải quyết seasonality |
| SARIMA(0,1,1)(0,1,1)\(_{12}\) | Seasonal & nonseasonal differencing + MA | Nhiều bậc hơn, training 36 tháng khá ngắn |
| SARIMA(1,0,0)(1,1,0)\(_{12}\) | Seasonal differencing + AR terms | Xem residual/convergence |
| Trend + monthly fixed effects | Deterministic trend + deterministic season | Rất phù hợp với công thức sinh dữ liệu, cần kiểm tra residual dependence |

**Danh sách là candidates**, không tuyên bố một candidate “chiến thắng” trước khi đánh giá. Với sample ngắn, SARIMA seasonal quá nhiều tham số có thể không hội tụ ổn định; phải **ghi nhận warning/failure**, không âm thầm bỏ khỏi báo cáo và chỉ khoe mô hình tốt nhất.

### 10.1. Vì sao không luôn chọn \(d=1,D=1\)?

Case được tạo với trend tuyến tính và seasonal fixed effects. Một mô hình seasonal regression + trend có thể mô tả rất tốt. Seasonal differencing và ordinary differencing có thể làm giảm effective sample, trong khi trend regression vẫn có một baseline dễ giải thích. Để chọn, so OOS; **không áp sai phân chỉ vì đồ thị có trend/mùa vụ**.

### 10.2. AIC, BIC và AICc dùng khi nào?

Các tiêu chí likelihood như AIC/BIC dùng để đánh giá **fit vs complexity** giữa mô hình likelihood có cách định nghĩa dữ liệu/likelihood so sánh hợp lệ. Với mẫu ngắn, AICc điều chỉnh small-sample bias thường có giá trị. Nhưng:

- Không so AIC giữa những mô hình fit trên **chuỗi đầu vào khác hẳn** (một model fit level, model khác fit log/diff thủ công) một cách tùy tiện.
- Differencing có thể thay đổi effective sample và likelihood conventions.
- Nhiều candidate làm tăng model-selection bias.
- AIC thấp không bảo đảm multi-step forecast error thấp.
- BIC thường penalize complexity mạnh hơn khi n tăng; không tự tối ưu chi phí business.

**Rolling-origin validation là căn cứ chính** cho predictive usefulness tại horizons cần dùng; AIC/BIC là thông tin bổ sung.

### 10.3. Parsimony và convergence

Nếu SARIMA phức tạp có MAE thấp hơn baseline 0,1 booking nhưng fit thất bại nhiều origins hoặc interval không ổn, mô hình đơn giản có thể phù hợp hơn về **ổn định, giải thích và vận hành**. Kế hoạch chọn nên ghi các tiêu chí và ngưỡng materiality **trước** khi nhìn test.

## 11. Chẩn đoán phần dư: dự báo tốt không có nghĩa phần dư “đẹp”

Với mô hình fit \(\hat y\), xem **one-step-ahead innovation residuals** của phần dữ liệu fit, không dùng residual trên final test để chỉnh model rồi tuyên bố test độc lập.

Một pipeline tối thiểu:

1. Plot residual theo thời gian và theo mức fitted.
2. Xem mean residual quanh 0 và xu hướng còn sót.
3. Xem residual ACF/PACF ở lag 1–12/24, đặc biệt lag 12.
4. Kiểm tra **Ljung–Box** với lag hợp lý và bậc mô hình đã dùng.
5. Xem distribution/outliers, heavy tails và variance heterogeneity.
6. Kiểm tra sự ổn định của parameters, convergence và initial burn-in.
7. So empirical forecast interval coverage bằng rolling-origin prediction errors.

**Ljung–Box null:** phần dư không có autocorrelation đến các lag kiểm tra (trong điều kiện kiểm định). p nhỏ gợi ý residual còn cấu trúc, **không chứng minh mô hình sai tuyệt đối**; p lớn không chứng minh residual độc lập hoàn hảo. Nếu test nhiều lags/mô hình, tránh chọn p-value đẹp để biện hộ.

### 11.1. Lỗi thường gặp: dùng residuals trên series đã differenced sai

Nếu tự difference \(y\), fit model trên \(\Delta y\), rồi lấy residual ở level bằng cách trừ \(y_t\) khỏi predicted differenced value, residual vô nghĩa vì **khác đơn vị**. Phần dư dùng trong Ljung–Box phải tương ứng với đúng **prediction target** của fitted model và được xử lý burn-in.

### 11.2. Forecast intervals cần được kiểm tra

Một interval 80% lý tưởng được kỳ vọng chứa outcome xấp xỉ 80% qua nhiều forecast origins tương đồng, nhưng:

- Coverage có thể lệch theo horizon, tháng và mùa vụ.
- Gaussian intervals không tự hợp với counts nhỏ hoặc heavy tails.
- Sau structural break, interval có thể thiếu coverage.
- Số origins ít không đủ để khẳng định calibrated coverage.

Báo **điểm, khoảng, horizon, origin và assumptions**. Khi làm capacity planning, đôi khi dùng một **upper quantile** phù hợp với chi phí thiếu công suất thay vì chỉ point mean.

## 12. Đánh giá dự báo: giữ tương lai ngoài quá trình chọn mô hình

### 12.1. Không dùng random train/test split

Nếu trộn tháng 2024 và 2025 ngẫu nhiên vào train rồi dự báo tháng 2023, mô hình có **future leakage**. Câu hỏi dự báo vận hành yêu cầu train chỉ có thông tin sẵn **trước thời điểm ra quyết định**.

### 12.2. Rolling-origin (walk-forward) trong development pool

Cho series 2022–2024, chọn origins nội bộ:

- Sau **12/2023**: train 24 tháng, forecast 01–03/2024.
- Sau **03/2024**: train 27, forecast 04–06/2024.
- Sau **06/2024**: train 30, forecast 07–09/2024.
- Sau **09/2024**: train 33, forecast 10–12/2024.

Ở mỗi origin:

1. Chỉ fit/transform trên quá khứ tới origin.
2. Dự báo 3 tháng kế tiếp.
3. Ghi error cho từng \(h=1,2,3\).
4. Tổng hợp metrics theo model và horizon.
5. Ghi failure/convergence, không chỉ metric những origins chạy thành công.

Đây là **4 origins × 3 forecast horizons = 12 error records/model** trong validation, vẫn là ít; kết luận cần ghi uncertainty và thời gian lịch cụ thể.

### 12.3. Test 2025 chỉ mở sau khi khóa mô hình/tiêu chí

Sau khi chọn ứng viên từ origins 2024, **fit lại trên đủ 36 tháng 2022–2024**, dự báo 2025 **12 bước từ cùng origin** và đánh giá một lần. Nếu xem test 2025, đổi orders và công bố lại “final test” là **test-set overfitting**. Muốn thiết kế lại, phải có holdout mới hoặc ghi rõ kết quả 2025 nay là development evidence.

### 12.4. Những metric nên dùng

Với \(e_t=y_t-\hat y_t\):

\[
MAE=\frac1n\sum_{t=1}^n|e_t|.
\]

\[
RMSE=\sqrt{\frac1n\sum_{t=1}^ne_t^2}.
\]

\[
Bias=\frac1n\sum_{t=1}^n(\hat y_t-y_t).
\]

Trong bài, **Bias dương là overforecast**, khác nếu bạn dùng \(y-\hat y\). Cần công bố sign convention.

\[
WAPE=\frac{\sum|y_t-\hat y_t|}{\sum|y_t|},
\]

chỉ khi mẫu số không bằng 0 và dữ liệu cùng đơn vị. MAPE \(\frac1n\sum|e_t/y_t|\) không xác định khi actual=0 và dễ làm các tháng nhỏ chi phối quá mức. sMAPE có nhiều convention, cần viết rõ denominator. Với intermittent demand, dùng metrics/sampling phù hợp hơn.

### 12.5. Forecast error khác business error

Nếu dự báo booking thấp hơn actual 30, thiếu staff có thể đắt hơn dự báo cao hơn actual 30 (lãng phí ca). Có thể xây **asymmetric loss**:

\[
L(y,\hat y)
=c_{under}\max(y-\hat y,0)
+c_{over}\max(\hat y-y,0),
\]

trong đó \(c_{under},c_{over}\) là chi phí trên một đơn vị lệch và được Finance/Ops phê duyệt. Khi \(c_{under}>c_{over}\), điểm dùng để ra quyết định có thể là **quantile trên** thay vì conditional mean.

Không tự điền hai costs nếu chưa có; MAE/RMSE chỉ đo sai số kỹ thuật, không phải net benefit.


## 13. Python: tạo đúng 48 điểm dữ liệu và xác minh số học

Mã bên dưới dùng **NumPy** và **pandas**. Để học ARIMA/SARIMA, các mục sau dùng **statsmodels** (thư viện phổ biến nhưng cần có trong môi trường). Không cần đọc file hoặc kết nối Internet. Chỉ có dữ liệu giả lập, không có thông tin khách thật.

### 13.1. Dựng series theo calendar month

~~~python
import numpy as np
import pandas as pd

months = pd.date_range(
    start="2022-01-01",periods=48,freq="MS",tz="UTC"
)
t = np.arange(48,dtype=int)

seasonal = np.array([
    -15,-12,-8,-3,3,10,16,15,10,5,-5,-16
],dtype=int)

noise = np.array([
    -3, 2, 0, 1,-2, 3,-1, 0, 2,-3, 1, 0,
     1,-2, 2, 0,-1, 1,-3, 2, 0, 1,-2, 2,
    -1, 0, 2,-2, 1,-3, 2, 0,-1, 3,-2, 1,
     2,-1, 0, 3,-2, 1,-3, 2, 0,-1, 2,-2
],dtype=int)

assert len(months)==48
assert len(seasonal)==12
assert seasonal.sum()==0
assert len(noise)==48

y_values = 120+2*t+seasonal[t%12]+noise
y = pd.Series(
    y_values.astype(float),
    index=months,
    name="completed_bookings"
)

assert y.index.is_unique
assert y.notna().all()
assert y.ge(0).all()
assert np.isclose(y.iloc[0],102)
assert np.isclose(y.iloc[11],126)
assert np.isclose(y.iloc[12],130)
assert np.isclose(y.iloc[23],152)
assert np.isclose(y.iloc[24],152)
assert np.isclose(y.iloc[35],175)
assert np.isclose(y.iloc[36],179)
assert np.isclose(y.iloc[47],196)

annual_total = y.groupby(y.index.year).sum()
expected_years = {
    2022:1572,2023:1861,2024:2148,2025:2437
}
for yr,total in expected_years.items():
    assert np.isclose(annual_total.loc[yr],total)

train = y.iloc[:36].copy()       # 2022-01 through 2024-12
holdout = y.iloc[36:].copy()     # 2025-01 through 2025-12
assert len(train)==36 and len(holdout)==12
assert train.index.max()<holdout.index.min()

print(annual_total)
print("Train:",train.index.min(),train.index.max())
print("Holdout:",holdout.index.min(),holdout.index.max())
~~~

**Lưu ý**: `y` được tạo ra từ công thức nên `noise` là thông tin người học biết. Khi xây mô hình trong thực tế, không được dùng `noise[t]` chưa xảy ra hoặc công thức trend giả lập để “dự báo chuẩn” rồi so ARIMA; đó là **oracle leakage**. Các dự báo trong code tiếp theo chỉ dùng **observed y trước origin**.

### 13.2. Vì sao không tự dùng tất cả 48 tháng để fit?

Nếu fit với `train=y` (48 tháng), rồi dự báo và so cùng giai đoạn 2025 đã dùng fit, lỗi sẽ **trên tập huấn luyện**, không phải holdout forecast. Code cố ý đặt `train=y.iloc[:36]` trước khi fit bất kỳ model nào; năm 2025 chỉ xuất hiện trong bước đánh giá cuối.

### 13.3. Đồ thị chuỗi và mức thay đổi

~~~python
import matplotlib.pyplot as plt

fig,ax=plt.subplots(figsize=(10,4))
ax.plot(y.index,y.values,marker="o",markersize=3)
ax.axvline(
    train.index[-1],linestyle="--",
    label="Development ends 12/2024"
)
ax.set(
    title="Booking hoàn tất/tháng — dữ liệu giả lập",
    ylabel="Bookings / tháng",
    xlabel="Tháng UTC"
)
ax.legend()
fig.tight_layout()
plt.show()

fig,ax=plt.subplots(figsize=(10,4))
ax.plot(
    train.index[1:],
    np.diff(train.to_numpy()),
    marker=".",markersize=4
)
ax.set(
    title="Ordinary first difference trên train",
    ylabel="Δ bookings",
    xlabel="Tháng UTC"
)
fig.tight_layout()
plt.show()
~~~

**Đồ thị đầu** cho xu hướng + pattern lịch; **đồ thị sai phân** giúp xem dependence của increments. Đây là khám phá dữ liệu; không xác nhận \(d=1\) chỉ bằng mắt.

## 14. Python: kiểm tra mùa vụ và giả thuyết tính dừng

### 14.1. Seasonal difference và ordinary difference

~~~python
import pandas as pd
import numpy as np

ordinary_diff = train.diff().dropna()
seasonal_diff = train.diff(12).dropna()
both_diff = train.diff(12).diff().dropna()

assert len(ordinary_diff)==35
assert len(seasonal_diff)==24
assert len(both_diff)==23

# Same month previous year, e.g. Jan 2023 - Jan 2022.
assert np.isclose(
    seasonal_diff.iloc[0],130-102
)
# Compare Jan 2024 with Jan 2023.
assert np.isclose(
    seasonal_diff.iloc[12],152-130
)

print("Ordinary diff:",ordinary_diff.describe())
print("Seasonal diff:",seasonal_diff.describe())
print("Both differences:",both_diff.describe())
~~~

Khi \(d=1,D=1\), chỉ còn **23 differenced observations** từ 36 train points trước khi xét ARMA lags/burn-in. Một SARIMA nhiều tham số trên lượng thông tin này cần thận trọng.

### 14.2. ACF/PACF trên transformations

~~~python
from statsmodels.graphics.tsaplots import plot_acf, plot_pacf
import matplotlib.pyplot as plt

# Use a small lag count because only 23 transformed points.
fig = plot_acf(both_diff,lags=10)
fig.suptitle("ACF: ordinary + seasonal differencing")
plt.show()

fig = plot_pacf(both_diff,lags=10,method="ywm")
fig.suptitle("PACF: ordinary + seasonal differencing")
plt.show()
~~~

**Không tìm mọi spike có ý nghĩa** rồi thêm tương ứng một tham số AR/MA. Với 23 điểm và nhiều lags, độ bất định lớn; nên đánh giá vài cấu hình đơn giản, ưu tiên **rolling-origin validation** và residual sanity check.

### 14.3. Kiểm định ADF/KPSS như bằng chứng phụ

~~~python
import warnings
from statsmodels.tsa.stattools import adfuller, kpss

# Trend-stationarity null/settings matter.
# Annual seasonality is still present in this raw train.
adf_stat,adf_p,*_ = adfuller(
    train.to_numpy(),
    regression="ct",autolag="AIC"
)

with warnings.catch_warnings(record=True) as caught:
    warnings.simplefilter("always")
    kpss_stat,kpss_p,*_ = kpss(
        train.to_numpy(),
        regression="ct",nlags="auto"
    )

print("ADF statistic/p:",adf_stat,adf_p)
print("KPSS statistic/p:",kpss_stat,kpss_p)
print("KPSS warnings:",[str(w.message) for w in caught])
~~~

**Cách đọc:** ADF và KPSS có null khác nhau; regression="ct" xét một **trend specification**, không tự xử lý hết annual seasonal effects. Với train chỉ 36 tháng, kiểm định có thể thiếu power hoặc nhạy với lựa chọn regression lags. **Không đặt bậc sai phân chỉ vì p-value vượt một threshold**.

### 14.4. Phân rã STL khi đủ mùa vụ

~~~python
from statsmodels.tsa.seasonal import STL

stl = STL(train,period=12,robust=True).fit()

# Descriptive components, not automatically causal factors.
fig = stl.plot()
fig.suptitle("STL exploratory decomposition (train only)")
plt.show()
~~~

STL dùng thông tin trong toàn bộ train window để làm mượt decomposition, vì vậy **không sử dụng kết quả decomposed train đến cuối 2024 như một biến sẵn biết vào 2023** khi chạy validation origin 2023. Nếu dùng STL-derived features, phải **refit ở mỗi origin** để tránh leakage.

## 15. Python: baseline naive, seasonal naive và seasonal drift

Một forecasting pipeline tốt kiểm tra các baseline **trước** khi chạy mô hình phức tạp.

### 15.1. Forecast 12 tháng từ đúng origin

~~~python
import numpy as np
import pandas as pd

def naive_forecast(history,horizon):
    assert len(history)>=1 and horizon>=1
    return np.repeat(
        float(history.iloc[-1]),horizon
    )

def seasonal_naive_forecast(history,horizon,season=12):
    assert len(history)>=season
    assert 1<=horizon<=season
    return history.iloc[-season:].to_numpy(
        dtype=float
    )[:horizon]

def seasonal_drift_forecast(history,horizon,season=12):
    assert len(history)>=2*season
    assert 1<=horizon<=season
    v=history.to_numpy(dtype=float)
    # Mean same-month year-over-year change
    # from pairs fully observed before origin.
    year_change = np.mean(v[season:]-v[:-season])
    return (
        seasonal_naive_forecast(history,horizon,season)
        +year_change
    )

pred_naive=naive_forecast(train,12)
pred_snaive=seasonal_naive_forecast(train,12)
pred_sdrift=seasonal_drift_forecast(train,12)

assert len(pred_naive)==12
assert len(pred_snaive)==12
assert len(pred_sdrift)==12

assert np.isclose(pred_naive[0],175)
assert np.isclose(pred_snaive[0],152)
assert np.isclose(pred_snaive[-1],175)

test_actual=holdout.to_numpy(dtype=float)
snaive_abs_error=np.abs(test_actual-pred_snaive)

assert np.isclose(snaive_abs_error[0],27)
assert np.isclose(snaive_abs_error[-1],21)
assert np.isclose(snaive_abs_error.sum(),289)
assert np.isclose(snaive_abs_error.mean(),289/12)
assert np.isclose(
    snaive_abs_error.sum()/test_actual.sum(),
    289/2437
)

print("Seasonal naive MAE:",snaive_abs_error.mean())
print("Seasonal naive WAPE:",
      snaive_abs_error.sum()/test_actual.sum())
~~~

### 15.2. Seasonal drift khác ARIMA drift

`seasonal_drift_forecast` lấy **trung bình thay đổi cùng tháng qua các năm** rồi cộng vào mỗi tháng dự báo của **năm kế tiếp**. Nó là **baseline mô tả có trend**, không phải khai báo tương đương với một cấu hình SARIMA có tham số giống hệt.

Nếu cần horizon vượt quá 12 tháng, phải xác định chính sách cách áp trend theo từng seasonal cycle. Hàm trên cố ý **chặn horizon>12**, tránh lặng lẽ lặp một công thức ngoài phạm vi của ví dụ.

### 15.3. Baseline trend + monthly fixed effects

Vì chuỗi được sinh bởi trend tuyến tính và seasonal pattern khá ổn định, một regression đơn giản đáng thử:

\[
y_t=\beta_0+\beta_1t+
\sum_{m=2}^{12}\gamma_m 1\{month=m\}+u_t.
\]

Dùng **tháng 1 làm category reference**. Chỉ được dùng **calendar month và index t biết trước**, không dùng actual forecast-period values làm features.

~~~python
import numpy as np

def trend_monthly_forecast(history,horizon):
    assert len(history)>=24
    n=len(history)
    t_train=np.arange(n,dtype=float)
    month_train=np.arange(n)%12

    # 1 intercept, 1 time trend, 11 monthly indicators.
    X_train=np.column_stack(
        [np.ones(n),t_train]
        +[
            (month_train==m).astype(float)
            for m in range(1,12)
        ]
    )

    coefficients=np.linalg.lstsq(
        X_train,
        history.to_numpy(dtype=float),
        rcond=None
    )[0]

    t_next=np.arange(n,n+horizon,dtype=float)
    month_next=np.arange(n,n+horizon)%12

    X_next=np.column_stack(
        [np.ones(horizon),t_next]
        +[
            (month_next==m).astype(float)
            for m in range(1,12)
        ]
    )
    return X_next@coefficients

pred_trend_month=trend_monthly_forecast(train,12)

assert len(pred_trend_month)==12
assert np.all(np.isfinite(pred_trend_month))
print("Trend+month forecast:",pred_trend_month.round(1))
~~~

**Một giới hạn:** hàm giả định train luôn bắt đầu **tháng 1/2022** và giữ các tháng liên tiếp không gaps; ở dữ liệu thực, month indicators phải lấy từ **actual datetime index** nếu origin có thể lệch hoặc lịch bị thiếu. Hơn nữa regression này chưa mô hình dependence của residual; nếu remaining autocorrelation, có thể dùng regression với ARMA errors thay vì chỉ OLS.

## 16. Python/statsmodels: fit ARIMA và SARIMA có kiểm soát

### 16.1. Không tự động kết luận bậc từ một lần fit

Code dưới đây fit một tập ứng viên nhỏ trên **train 2022–2024**. Các models tích phân có drift khác nhau theo **trend specification**:

- Với ARIMA \(d=1,D=0\): `trend="t"` cho phép trend tuyến tính ở level (drift trên increments) trong interface ARIMA của statsmodels.
- Với SARIMA \(d=1,D=1\): `trend="n"` để tránh đưa deterministic trend không phù hợp với bậc tích phân tổng 2, và giữ cấu hình đơn giản.
- Với SARIMA \(d=0,D=1\): cũng dùng `trend="n"` cho ứng viên minh họa.

**Kết quả MLE và warnings có thể thay đổi theo phiên bản statsmodels/optimizer.** Không hardcode AIC, estimated parameters hoặc model ranking.

~~~python
import warnings
import numpy as np
from statsmodels.tsa.arima.model import ARIMA

candidate_specs = {
    "arima_010_drift": {
        "order":(0,1,0),
        "seasonal_order":(0,0,0,0),
        "trend":"t",
    },
    "arima_110_drift": {
        "order":(1,1,0),
        "seasonal_order":(0,0,0,0),
        "trend":"t",
    },
    "arima_011_drift": {
        "order":(0,1,1),
        "seasonal_order":(0,0,0,0),
        "trend":"t",
    },
    "sarima_011_011_12": {
        "order":(0,1,1),
        "seasonal_order":(0,1,1,12),
        "trend":"n",
    },
    "sarima_100_110_12": {
        "order":(1,0,0),
        "seasonal_order":(1,1,0,12),
        "trend":"n",
    },
}

def fit_arima(history,name):
    spec=candidate_specs[name]
    with warnings.catch_warnings(record=True) as found:
        warnings.simplefilter("always")
        fitted=ARIMA(
            history,
            order=spec["order"],
            seasonal_order=spec["seasonal_order"],
            trend=spec["trend"],
            enforce_stationarity=False,
            enforce_invertibility=False,
        ).fit()

    convergence=getattr(fitted,"mle_retvals",{})
    converged=(
        convergence.get("converged",True)
        if isinstance(convergence,dict) else True
    )
    messages=[str(w.message) for w in found]

    return fitted,bool(converged),messages

fit_status=[]
fitted_models={}

for name in candidate_specs:
    try:
        result,converged,warning_messages=fit_arima(
            train,name
        )
        forecast=np.asarray(
            result.forecast(steps=12),
            dtype=float
        )

        okay=(
            converged
            and len(forecast)==12
            and np.isfinite(forecast).all()
        )
        fit_status.append({
            "model":name,
            "status":"ok" if okay else "nonconverged_or_nonfinite",
            "aic":float(result.aic),
            "warnings":warning_messages,
        })
        if okay:
            fitted_models[name]=result

    except Exception as exc:
        fit_status.append({
            "model":name,
            "status":"failed",
            "error":str(exc),
        })

print(pd.DataFrame(fit_status)[["model","status"]])
~~~

**Không bỏ warning vì lý do thẩm mỹ.** Một SARIMA có AIC rất thấp nhưng optimizer không hội tụ hoặc các parameters gần vùng biên có thể không đáng tin. Đánh giá ngoài mẫu cần tính cả **failed origins**, không chỉ dự báo của những lần fit thành công.

### 16.2. Minh họa ARIMA(0,1,0) drift bằng code cho chuỗi toy

~~~python
import numpy as np
from statsmodels.tsa.arima.model import ARIMA

toy=np.array([100.,104.,107.,112.,116.,120.])
toy_increments=np.diff(toy)

assert np.allclose(
    toy_increments,[4.,3.,5.,4.,4.]
)
assert np.isclose(toy_increments.mean(),4)
assert np.isclose(
    toy_increments.var(ddof=1),.5
)

# This toy demonstrates exact hand-calculated forecast
# under drift=4, not an optimizer-specific estimate.
hand_forecast=toy[-1]+4*np.arange(1,4)
assert np.allclose(hand_forecast,[124.,128.,132.])

# In a real fit, estimated drift can differ slightly
# from simple sample mean due to likelihood/optimizer.
toy_fit=ARIMA(
    toy,order=(0,1,0),trend="t"
).fit()
toy_model_forecast=np.asarray(
    toy_fit.forecast(steps=3),dtype=float
)

assert len(toy_model_forecast)==3
assert np.isfinite(toy_model_forecast).all()
print("Hand forecasts:",hand_forecast)
print("Estimated model forecasts:",toy_model_forecast)
~~~

Không assert fitted forecast chính xác tuyệt đối bằng \([124,128,132]\), bởi phần mềm có các quy ước MLE và numerical optimization khác nhau. **Công thức kiểm tay** là chuẩn cho ví dụ lý thuyết, còn estimated forecast cần kiểm tra gần đúng.

### 16.3. Forecast intervals: hiển thị rõ horizon

~~~python
import numpy as np

if "arima_010_drift" in fitted_models:
    fitted=fitted_models["arima_010_drift"]
    fc=fitted.get_forecast(steps=12)

    point=np.asarray(fc.predicted_mean,dtype=float)
    bounds=np.asarray(
        fc.conf_int(alpha=.20),
        dtype=float
    )  # nominal 80% model-based interval

    assert len(point)==12
    assert bounds.shape==(12,2)
    assert np.all(bounds[:,0]<=bounds[:,1])

    preview=pd.DataFrame({
        "date":holdout.index,
        "actual":holdout.to_numpy(),
        "forecast":point,
        "lower80":bounds[:,0],
        "upper80":bounds[:,1],
        "horizon":np.arange(1,13),
    })
    print(preview.head())
else:
    print("ARIMA drift fit unavailable: report as failure.")
~~~

Dùng `alpha=0.20` để yêu cầu **nominal 80% interval**; không tuyên bố empirical coverage đúng 80% chỉ từ một origin 12 horizons. Một forecast interval có thể ra mức âm trên một Gaussian model, nhất là khi count nhỏ; có thể cần mô hình count hoặc transform/constraint phù hợp.

## 17. Python: rolling-origin validation không lộ tương lai

### 17.1. Cố định origins trong development data

Với train pool 36 tháng, dùng:

\[
origin\_cut\in\{24,27,30,33\},\quad h=3.
\]

Tại cut 24, history là 2022/2023 và target ba tháng đầu 2024. Tại cut 33, history đến 09/2024, target 10–12/2024. **Không có điểm nào từ 2025 dùng trong validation**.

### 17.2. Một hàm dự báo chung cho baseline và ARIMA

~~~python
import warnings
import numpy as np
import pandas as pd

baseline_names=[
    "naive","seasonal_naive",
    "seasonal_drift","trend_month"
]
all_names=baseline_names+list(candidate_specs)

def predict_model(name,history,horizon):
    if name=="naive":
        return naive_forecast(history,horizon)
    if name=="seasonal_naive":
        return seasonal_naive_forecast(history,horizon)
    if name=="seasonal_drift":
        return seasonal_drift_forecast(history,horizon)
    if name=="trend_month":
        return trend_monthly_forecast(history,horizon)

    # All other names must be a known ARIMA specification.
    if name not in candidate_specs:
        raise ValueError("Unknown model "+str(name))

    fitted,converged,warns=fit_arima(
        history,name
    )
    if not converged:
        raise RuntimeError(
            "Model did not converge; warnings="+str(warns)
        )

    prediction=np.asarray(
        fitted.forecast(steps=horizon),
        dtype=float
    )
    if (
        len(prediction)!=horizon
        or not np.isfinite(prediction).all()
    ):
        raise RuntimeError("Nonfinite/incomplete forecast")

    return prediction

# Strict development-only folds.
origins=[24,27,30,33]
horizon=3
assert max(origins)+horizon==len(train)

validation_records=[]
fit_failures=[]

for name in all_names:
    for cut in origins:
        history=train.iloc[:cut]
        future=train.iloc[cut:cut+horizon]

        assert len(future)==horizon
        assert history.index.max()<future.index.min()
        assert future.index.max()<=train.index.max()

        try:
            predicted=predict_model(
                name,history,horizon
            )
            actual=future.to_numpy(dtype=float)

            for h,(obs,pred) in enumerate(
                zip(actual,predicted),start=1
            ):
                validation_records.append({
                    "model":name,
                    "origin_cut":cut,
                    "horizon":h,
                    "actual":obs,
                    "predicted":pred,
                    "absolute_error":abs(obs-pred),
                })
        except Exception as exc:
            fit_failures.append({
                "model":name,
                "origin_cut":cut,
                "reason":str(exc),
            })

validation=pd.DataFrame(validation_records)
failures=pd.DataFrame(fit_failures)

print("Successful forecast rows:",len(validation))
print("Failed model/origin fits:",len(fit_failures))
if len(fit_failures):
    print(failures)
~~~

### 17.3. Chỉ so mô hình trên cùng tập validation origins

Nếu một SARIMA fail ở origin cut24, nhưng chạy tốt cut27/30/33, MAE từ 9 error records của nó **không tương đương** MAE 12 records của baseline nếu ba tháng bị thiếu là các tháng khó.

~~~python
required_records = len(origins)*horizon  # 4*3=12

if not validation.empty:
    summary_val=validation.groupby("model").agg(
        n_predictions=("absolute_error","size"),
        MAE=("absolute_error","mean"),
        max_error=("absolute_error","max"),
    )
    summary_val["complete"] = (
        summary_val["n_predictions"]==required_records
    )

    complete_models=summary_val.loc[
        summary_val["complete"]
    ].sort_values("MAE")

    print(summary_val.sort_values("MAE"))
    print("Comparable full-origin models:\n",complete_models)
else:
    print("No successful predictions; do not select a model.")
~~~

**Bộ số học tập** có thể khiến các seasonal SARIMA fits hội tụ kém vì 24–33 tháng quá ngắn. Đó là **phát hiện cần báo cáo**, không phải lý do tự xóa failures và chọn trên những folds thuận lợi. Nếu một candidate không đủ valid origins, ưu tiên mô hình ổn định hoặc sửa thiết kế (thêm lịch sử/giảm bậc) **trong development data**, không dùng holdout 2025 để cứu ranking.

### 17.4. Model selection policy phải khóa trước holdout

Một quy tắc minh họa:

1. Chỉ xét models có **đầy đủ 12 validation forecasts**.
2. Loại model có nonconvergence/NaN/không tái lập.
3. So MAE theo origins và theo từng horizon, cùng với bias.
4. Ưu tiên mô hình đơn giản khi gain dưới ngưỡng ý nghĩa vận hành đã được chốt.
5. Kiểm tra residuals và điều kiện mô hình.
6. Chọn một model, lock settings và fit trên đủ 36 tháng.
7. Dùng 2025 test **một lần**; nếu kết quả kém, báo thật và chuyển sang vòng nghiên cứu tiếp theo với holdout mới.

**Không được lọc model trên MAE 2025** rồi gọi đó là kết quả out-of-sample độc lập. Cho mục đích minh họa, bài tiếp theo báo metrics của **các baseline được xác định trước** và cách đưa một candidate ARIMA vào bảng, chứ không khẳng định ứng viên nào chiến thắng nếu không chạy thực nghiệm.

## 18. Python: đánh giá 2025 test cùng một forecast origin

### 18.1. Hàm metrics với sign convention rõ

~~~python
import numpy as np
import pandas as pd

def score_forecast(actual,forecast):
    a=np.asarray(actual,dtype=float)
    f=np.asarray(forecast,dtype=float)

    if len(a)!=len(f):
        raise ValueError("Lengths differ")
    if len(a)==0 or not (
        np.isfinite(a).all() and np.isfinite(f).all()
    ):
        raise ValueError("Invalid values")

    errors=a-f
    denom=np.abs(a).sum()

    return {
        "n":len(a),
        "MAE":float(np.abs(errors).mean()),
        "RMSE":float(np.sqrt(np.mean(errors**2))),
        "Bias_pred_minus_actual":float((f-a).mean()),
        "WAPE":(
            float(np.abs(errors).sum()/denom)
            if denom>0 else np.nan
        ),
    }

actual_2025=holdout.to_numpy(dtype=float)
baseline_preds={
    "naive":pred_naive,
    "seasonal_naive":pred_snaive,
    "seasonal_drift":pred_sdrift,
    "trend_month":pred_trend_month,
}

baseline_scores={
    name:score_forecast(actual_2025,pred)
    for name,pred in baseline_preds.items()
}

assert np.isclose(
    baseline_scores["seasonal_naive"]["MAE"],289/12
)
assert np.isclose(
    baseline_scores["seasonal_naive"]["WAPE"],
    289/2437
)

print(
    pd.DataFrame(baseline_scores).T
    .sort_values("MAE")
    .round(4)
)
~~~

Code in ra scores thực tế của baselines; không tự đặt bảng “SARIMA luôn tốt hơn” vì dữ liệu chỉ là một synthetic path.

### 18.2. Nếu đã khóa một ARIMA candidate trước khi nhìn test

~~~python
# Example only: precommitted candidate, NOT selected by test.
precommitted_name = "arima_010_drift"

if precommitted_name in fitted_models:
    fitted=fitted_models[precommitted_name]
    candidate_forecast=np.asarray(
        fitted.forecast(steps=12),
        dtype=float
    )

    print(
        precommitted_name,
        score_forecast(actual_2025,candidate_forecast)
    )
else:
    print(
        "No valid precommitted fit; report failure. "
        "Do not tune on 2025 holdout."
    )
~~~

Để **đánh giá mô hình cuối đã được chọn từ validation**, thay `precommitted_name` bằng tên model đã **khóa trước khi mở `holdout`**, rồi fit lại trên train 36 tháng. Nếu sau khi xem điểm test không tốt và đổi ứng viên, phải ghi đó là exploratory iteration thay vì final unbiased test.

### 18.3. Plot actual vs forecasts

~~~python
import matplotlib.pyplot as plt
import numpy as np

fig,ax=plt.subplots(figsize=(10,4.5))
ax.plot(
    holdout.index,actual_2025,
    marker="o",label="Actual 2025 (synthetic)"
)
ax.plot(
    holdout.index,pred_snaive,
    marker=".",label="Seasonal naive"
)
ax.plot(
    holdout.index,pred_sdrift,
    marker=".",label="Seasonal drift"
)
ax.plot(
    holdout.index,pred_trend_month,
    marker=".",label="Trend + month dummies"
)

ax.set(
    title="Static-origin forecast từ 12/2024; test 2025",
    ylabel="Bookings / tháng",
    xlabel="Tháng UTC"
)
ax.legend()
fig.tight_layout()
plt.show()
~~~

Điểm đặc biệt: mỗi đường forecast 2025 ở chart này được tính **một lần** từ dữ liệu kết thúc 2024. Không đưa actual 2025 tháng trước vào dự báo các tháng 2025 tiếp theo; nếu muốn rolling operational chart, phải tạo giao thức đánh giá riêng.


## 19. SQL PostgreSQL: tạo chuỗi tháng đúng grain trước khi fit mô hình

ARIMA không cứu được lỗi nguồn nếu biến mục tiêu đếm nhiều lần cùng booking, thiếu tháng hoặc trộn status. Trước khi sang Python/R, nên tạo một **time-series fact** có đúng **một dòng/tháng** và metadata quality.

### 19.1. Schema minh họa, không phải dữ liệu nội bộ đã xác minh

Giả sử bảng nghiệp vụ đã chuẩn hóa `analytics.completed_bookings` với:

- `booking_id`: **một dòng/booking**.
- `completed_at`: thời gian hoàn tất thực sự, kiểu timestamp with time zone.
- `is_eligible`: đủ phạm vi forecast, không phải free trial/invalid.
- Các corrections đã được finance/ops source xử lý trước.

**Nếu bảng chưa unique booking_id, không nên chữa bằng `COUNT(DISTINCT amount)` hay lấy trạng thái latest bất kỳ**. Cần business dedup theo booking ID và completion event hợp lệ.

### 19.2. Tạo monthly calendar và điền zero có điều kiện

~~~sql
-- PostgreSQL illustrative query.
-- Treat a missing month as TRUE zero only after the
-- pipeline completeness / source coverage checks PASS.
WITH calendar AS (
    SELECT gs::date AS month_utc
    FROM generate_series(
        TIMESTAMP '2022-01-01 00:00:00',
        TIMESTAMP '2025-12-01 00:00:00',
        INTERVAL '1 month'
    ) AS g(gs)
),
completed AS (
    SELECT
        booking_id,
        date_trunc(
            'month',
            completed_at AT TIME ZONE 'UTC'
        )::date AS month_utc
    FROM analytics.completed_bookings
    WHERE is_eligible IS TRUE
      AND completed_at >=
          TIMESTAMPTZ '2022-01-01 00:00:00+00'
      AND completed_at <
          TIMESTAMPTZ '2026-01-01 00:00:00+00'
),
monthly AS (
    SELECT month_utc,COUNT(*) AS completed_bookings
    FROM completed
    GROUP BY month_utc
)
SELECT
    c.month_utc,
    COALESCE(m.completed_bookings,0) AS completed_bookings
FROM calendar AS c
LEFT JOIN monthly AS m USING(month_utc)
ORDER BY c.month_utc;
~~~

Query này **chỉ trả đúng chuỗi để học** nếu nguồn thật có historical coverage 48 tháng và full data maturity. Nếu pipeline bỏ mất toàn bộ records của một tháng, `COALESCE(...,0)` biến **missingness** thành demand 0 và có thể khiến ARIMA phát hiện “seasonality/churn” giả.

### 19.3. SQL QA để tránh dữ liệu giả tạo

~~~sql
-- Booking fact must be unique by business identifier.
SELECT booking_id,COUNT(*) AS n
FROM analytics.completed_bookings
WHERE is_eligible IS TRUE
GROUP BY booking_id
HAVING COUNT(*)>1;

-- Unexpected missing completion times for eligible rows.
SELECT COUNT(*) AS eligible_without_completed_at
FROM analytics.completed_bookings
WHERE is_eligible IS TRUE
  AND completed_at IS NULL;

-- Late source updates and corrections require a separate
-- watermarked/event-time completeness reconciliation.
~~~

Các phép QA khác cần làm (không thể suy chỉ từ bảng trên):

- Lịch sử schema/status definition có thay đổi không?
- Có time zone và daylight saving policy nhất quán không?
- Có backfill/late refunds/corrections không?
- Có đủ **48 complete months** trước khi train không?
- Có booking mùa cao điểm gắn event metadata không?
- Có product launch hoặc outage làm đứt chuỗi không?
- Forecast target là **completed bookings** hay **arrival demand**?

Không truy cập bảng khác hoặc tự điền data quality status nếu source owner chưa xác minh.

### 19.4. Không dùng revenue accounting date thay completion timestamp

Một booking hoàn tất 28/12 nhưng payment settlement vào 03/01 sẽ xuất hiện **khác tháng** nếu target dự báo là booking volume so với cash collected. Hai target hợp lệ nhưng khác. Ghi rõ date field trong metric contract, không chọn cột bất kỳ thuận tiện để model chạy.

### 19.5. Tổng hợp nhiều kênh và hierarchical reconciliation

Nếu dự báo booking theo Web, Mobile và total:

\[
\boxed{
\hat Y_{total,t}
\stackrel{mong\ muốn}{=}
\hat Y_{web,t}+\hat Y_{mobile,t}
}
\]

trên một hierarchy **mutually exclusive**. Nếu một booking có cả hai channel attribution rows, tổng các kênh có thể vượt total; trước hết cần routing/attribution rule đúng.

Đối với nhiều series, có thể dự báo **bottom-up**, **top-down** hoặc reconciliation tối ưu. Việc fit độc lập ARIMA ở từng segment mà không kiểm tra tính cộng gộp sẽ tạo số tổng không nhất quán cho capacity plan.

## 20. Base R: tái tạo dữ liệu, baseline và ARIMA/SARIMA

Mã sau dùng **base R và package `stats` có sẵn trong R**, không cần Python hoặc file. Code hoàn chỉnh khởi tạo lại dữ liệu từ đầu để chạy độc lập. Số liệu chính khớp Python ở mục 13.

### 20.1. Tạo chuỗi `ts` và xác minh từng năm

~~~r
season <- c(
  -15,-12,-8,-3,3,10,16,15,10,5,-5,-16
)
noise <- c(
  -3, 2, 0, 1,-2, 3,-1, 0, 2,-3, 1, 0,
   1,-2, 2, 0,-1, 1,-3, 2, 0, 1,-2, 2,
  -1, 0, 2,-2, 1,-3, 2, 0,-1, 3,-2, 1,
   2,-1, 0, 3,-2, 1,-3, 2, 0,-1, 2,-2
)

t <- 0:47
y <- 120+2*t+season[(t %% 12)+1]+noise
series <- stats::ts(
  y,start=c(2022,1),frequency=12
)

stopifnot(
  length(y)==48,
  length(noise)==48,
  sum(season)==0,
  y[1]==102,
  y[12]==126,
  y[13]==130,
  y[24]==152,
  y[25]==152,
  y[36]==175,
  y[37]==179,
  y[48]==196,
  sum(y[1:12])==1572,
  sum(y[13:24])==1861,
  sum(y[25:36])==2148,
  sum(y[37:48])==2437
)

train_ts <- stats::window(
  series,end=c(2024,12)
)
test_ts <- stats::window(
  series,start=c(2025,1)
)

stopifnot(
  length(train_ts)==36,
  length(test_ts)==12
)
print(series)
~~~

### 20.2. Seasonal naive và seasonal drift từ training history

~~~r
training <- as.numeric(train_ts)
actual_2025 <- as.numeric(test_ts)

snaive <- tail(training,12)

# The same-month historical 12-lag differences
# from fully observed training months only.
historical_yoy <- training[13:36]-training[1:24]
yearly_drift <- mean(historical_yoy)

sdrift <- snaive+yearly_drift

stopifnot(
  length(snaive)==12,
  isTRUE(all.equal(as.numeric(snaive[1]),152)),
  isTRUE(all.equal(as.numeric(snaive[12]),175)),
  isTRUE(all.equal(as.numeric(yearly_drift),24)),
  isTRUE(all.equal(as.numeric(sdrift[1]),176)),
  isTRUE(all.equal(as.numeric(sdrift[12]),199)),
  isTRUE(all.equal(
    mean(abs(actual_2025-snaive)),
    289/12
  )),
  isTRUE(all.equal(
    mean(abs(actual_2025-sdrift)),
    37/12
  ))
)

cat("Seasonal naive MAE:",
    mean(abs(actual_2025-snaive)),"\n")
cat("Seasonal drift MAE:",
    mean(abs(actual_2025-sdrift)),"\n")
~~~

Từ bộ số:

\[
\boxed{YearlyDrift=\mathrm{mean}(y_t-y_{t-12})=24.}
\]

**Dự báo seasonal drift 2025** lần lượt:

\[
(176,182,190,193,204,209,222,221,217,218,205,199).
\]

Actual 2025:

\[
(179,181,188,198,201,213,217,223,218,214,209,196).
\]

Tổng absolute error = **37**, do đó:

\[
\boxed{
MAE_{seasonal\ drift}=37/12\approx3{,}0833.
}
\]

So với seasonal naive **24,0833**, seasonal drift phù hợp hơn trên **đường dữ liệu giả lập có trend ổn định**. Không kết luận đó là quy luật tổng quát của thị trường thật.

### 20.3. ARIMA/SARIMA trong base R

~~~r
# stats::arima supports nonseasonal and seasonal terms.
# Differenced models have special mean/drift treatment;
# this example uses no extra drift in SARIMA.
fit_sarima <- tryCatch(
  stats::arima(
    train_ts,
    order=c(0,1,1),
    seasonal=list(
      order=c(0,1,1),
      period=12
    ),
    method="ML"
  ),
  error=function(e) e
)

if (inherits(fit_sarima,"error")) {
  cat("SARIMA fit failed:",
      conditionMessage(fit_sarima),"\n")
} else {
  sarima_pred <- stats::predict(
    fit_sarima,n.ahead=12
  )

  point <- as.numeric(sarima_pred$pred)
  se <- as.numeric(sarima_pred$se)

  stopifnot(
    length(point)==12,
    all(is.finite(point))
  )

  print(data.frame(
    month=1:12,
    actual=actual_2025,
    sarima_forecast=point,
    approximate_lower80=point-1.2816*se,
    approximate_upper80=point+1.2816*se
  ))
}
~~~

Khi fit chỉ 36 tháng với seasonal differencing và nonseasonal differencing, mô hình có thể **không ổn định/hội tụ yếu**. `tryCatch` chỉ ghi nhận lỗi, không biến một fit thất bại thành thành công. Cần kiểm tra warnings, residuals và thay candidates nếu thiếu dữ liệu.

### 20.4. Trend + calendar month trong R

~~~r
train_df <- data.frame(
  y=training,
  t=0:35,
  month=factor(
    rep(1:12,3),
    levels=1:12
  )
)

calendar_fit <- stats::lm(
  y~t+month,
  data=train_df
)

future_df <- data.frame(
  t=36:47,
  month=factor(
    1:12,
    levels=1:12
  )
)

forecast_calendar <- as.numeric(
  stats::predict(
    calendar_fit,
    newdata=future_df
  )
)

stopifnot(
  length(forecast_calendar)==12,
  all(is.finite(forecast_calendar))
)

print(data.frame(
  month=1:12,
  actual=actual_2025,
  calendar_forecast=forecast_calendar
))
~~~

Vì dữ liệu được sinh bằng deterministic trend và seasonality, regression này là một candidate hợp lý. Nhưng nếu residual có autocorrelation, nên kiểm tra error model thay vì cho rằng OLS forecast intervals đã giải quyết toàn bộ temporal dependence.

### 20.5. Metrics R trùng định nghĩa Python

~~~r
score <- function(actual,pred) {
  stopifnot(
    length(actual)==length(pred),
    all(is.finite(actual)),
    all(is.finite(pred))
  )

  abs_error <- abs(actual-pred)
  denom <- sum(abs(actual))
  c(
    MAE=mean(abs_error),
    RMSE=sqrt(mean((actual-pred)^2)),
    Bias_pred_minus_actual=mean(pred-actual),
    WAPE=if (denom>0) sum(abs_error)/denom
         else NA_real_
  )
}

print(rbind(
  seasonal_naive=score(actual_2025,snaive),
  seasonal_drift=score(actual_2025,sdrift),
  trend_month=score(
    actual_2025,forecast_calendar
  )
))

stopifnot(
  isTRUE(all.equal(
    unname(score(actual_2025,snaive)["WAPE"]),
    289/2437
  )),
  isTRUE(all.equal(
    unname(score(actual_2025,sdrift)["MAE"]),
    37/12
  ))
)
~~~

### 20.6. Cách kiểm residuals bằng base R

~~~r
if (!inherits(fit_sarima,"error")) {
  innovations <- as.numeric(
    stats::residuals(fit_sarima)
  )
  innovations <- innovations[
    is.finite(innovations)
  ]

  # Remove early seasonal/differencing initialization
  # region for this diagnostic illustration.
  if (length(innovations)>13+10) {
    clean_residuals <- innovations[
      14:length(innovations)
    ]

    print(stats::Box.test(
      clean_residuals,
      lag=8,
      type="Ljung-Box",
      fitdf=2
    ))

    print(stats::acf(
      clean_residuals,
      lag.max=8,
      main="SARIMA innovation residual ACF"
    ))
  }
}
~~~

Điều kiện **lag > số tham số AR/MA** là cần thiết để có bậc tự do dương trong Ljung–Box; ở đây `fitdf=2` tương ứng hai MA terms trong candidate. Công thức p-value xấp xỉ và burn-in policy cần xem theo thư viện/estimation method; không diễn giải p lớn là residual chắc chắn trắng, đặc biệt chỉ 36 tháng data.

## 21. Khi nào ARIMA/SARIMA không nên là lựa chọn chính?

### 21.1. Chuỗi nhiều số 0 và nhu cầu ngắt quãng

Nếu số booking theo một phân khúc rất nhỏ là:

\[
(0,0,1,0,0,0,3,0,0,2,0,0,\ldots),
\]

ARIMA Gaussian có thể:

- Dự báo âm.
- Không tách xác suất có nhu cầu với kích thước nếu phát sinh.
- Dự báo mức trung bình kém hữu ích cho inventory constraints.

Có thể cân nhắc **Croston/SBA/TSB** trong một số thiết kế intermittent-demand, count time-series, hurdle/zero-inflated models, aggregate theo tuần/tháng lớn hơn hoặc forecast probabilistic. Mỗi phương án vẫn cần baseline và temporal backtest; không có mô hình mặc định thắng tất cả.

### 21.2. Biến ngoại sinh chi phối

Nếu marketing spend, thời tiết, số lượng listing hoặc việc mở kênh mới thay đổi mạnh, SARIMA chỉ dùng \(y\) quá khứ có thể thiếu thông tin. Có thể xét **ARIMAX/SARIMAX** hoặc dynamic regression với external regressors, nhưng:

- Biến \(X_t\) cho forecast horizon phải **thật sự biết hoặc được dự báo** tại origin.
- Không lấy **actual spend cuối 2025** để dự báo từ 12/2024 nếu spend chưa được lên kế hoạch tại lúc đó.
- Forecast uncertainty từ X cần truyền vào forecast \(y\) nếu X cũng được dự báo.
- Coefficient X trong mô hình quan sát không tự là **causal effect**.

**Ví dụ:** quyết định giá dự kiến từ lịch điều hành có thể là known-future scenario; số marketing spend thực trong tháng cần dự báo hoặc dùng kế hoạch được khóa trước.

### 21.3. Structural break và concept drift

Khi đơn vị điều hành đổi pricing, app onboarding, điều kiện ghi nhận booking hoặc địa bàn phục vụ, quá khứ có thể **không cùng cơ chế** với tương lai. Dấu hiệu:

- Sai số tăng vọt liên tục sau một ngày đổi chính sách.
- Residual có level shift.
- Hệ số model không ổn định khi re-estimate.
- Interval coverage giảm, bias cùng một dấu.
- Growth pattern không còn giống seasonal baseline.

Ứng phó: event annotations, intervention variables, shorter/refit window, scenario forecasts, segmentation theo regimes, external covariates hoặc cân nhắc mô hình khác. **Không chỉ tăng \(p,q,P,Q\)** để “ghi nhớ” break.

### 21.4. Outlier và một tháng có khuyến mãi

Một tháng tăng booking bất thường do voucher 50% có thể tạo một spike. Nếu đó là sự kiện không lặp:

- Đừng để SARIMA coi spike thành seasonal pattern năm sau.
- Ghi lại known event và, nếu hợp lệ, tạo intervention feature.
- So forecast với/không có adjustment trong rolling-origin.
- Không tự xóa tháng spike chỉ để giảm error rồi vẫn tuyên bố forecast mô tả đầy đủ business reality.

**Tình huống độc lập:** nếu dữ liệu chính có thêm một shock +60 ở 06/2024, toàn bộ series và metrics sẽ **khác**; không cộng shock vào bảng 48 điểm đang dùng trong các bài tập nếu chưa thay đổi cách sinh dữ liệu và đối soát.

### 21.5. Chuỗi quá ngắn

Với 18 monthly observations:

- Seasonal naive dùng được từ tháng 13 trở đi, nhưng chỉ có 6 cặp year-over-year.
- SARIMA nhiều bậc seasonal có thể không ước lượng được hoặc rất không ổn.
- Fourier/trend regression cũng có nguy cơ overfit nếu đủ 12 month dummies chỉ có 1–2 observations/level.

Hãy giảm complexity, dùng domain prior hoặc pooling phù hợp và công bố uncertainty. **Một package trả ra coefficients không có nghĩa thông tin đủ để tin**.

### 21.6. Heteroskedasticity và interval calibration

ARIMA mean forecast có thể khá tốt nhưng intervals quá hẹp do volatility thay đổi. Khi vận hành quyết định dựa trên upper quantiles, **miscalibrated interval** có thể nguy hiểm hơn chênh MAE nhỏ. Cần interval coverage theo horizon, empirical residual calibration và phân biệt aleatoric vs parameter/model uncertainty.

### 21.7. Time aggregation và mục tiêu đúng

Một mô hình monthly ARIMA không dự báo được trực tiếp số booking **mỗi ngày trong tháng** nếu không có disaggregation policy. Nếu lập lịch nhân sự theo ngày, có thể cần model daily với weekday/holiday effects hoặc hierarchical temporal reconciliation. Đừng lấy monthly forecast chia đều cho 30 ngày rồi coi weekday/weekend như nhau.

### 21.8. Intermittent external shocks và forecast horizon

ARIMA dự báo dựa vào pattern lịch sử nên có thể hữu ích h=1–3, nhưng không tự có thông tin về sản phẩm sẽ ra mắt sau 9 tháng. Forecast horizon càng xa cần:

- Scenario range.
- Known business plans and constraints.
- Additional uncertainty.
- Review schedule and recalibration.
- Owner quyết định khi model fail.

## 22. Quy trình lựa chọn, vận hành, giám sát và bàn giao

### 22.1. Quy trình chín bước

1. **Định nghĩa quyết định:** planning staffing, supply hoặc budget; quy định unit, granularity và horizon.
2. **Khóa dữ liệu nguồn:** event-time, timezone, unique IDs, mature months, corrections và missing flags.
3. **Khảo sát cấu trúc:** level/trend, seasonality, ACF/PACF, zero counts, outliers và breaks.
4. **Chọn candidate set nhỏ:** naive, seasonal naive, drift, ARIMA và SARIMA phù hợp; alternative regression nếu trend/season deterministic.
5. **Lập time-based validation:** origins, refit policy, horizon và metrics trước khi xem holdout.
6. **Kiểm tra fits:** convergence, residual dependence, stability, forecast intervals và negative forecasts.
7. **Khóa model và đánh giá final holdout:** report all errors, bias, interval coverage đủ origins (nếu có), failures và limitations.
8. **Chuyển thành quyết định:** unit costs, asymmetric loss, capacity constraints và khoảng bất định.
9. **Giám sát sau triển khai:** freshness, drift, error by horizon, retrain/rollback trigger, versioned forecast origin và source snapshot.

### 22.2. Checklist QA trước khi công bố

| Kiểm tra | Nếu bỏ qua | Cách phòng ngừa |
| --- | --- | --- |
| Unique booking grain | Counts bị nhân | One completion per booking |
| Calendar đủ 48 months | Gaps được coi trend | Explicit calendar + coverage |
| Missing vs true zero | Demand drop giả | Watermarks/QA source |
| Partial month | Forecast đánh giá thấp giả | Mature period cutoff |
| Timezone/calendar | Sai tháng, mùa vụ | UTC/company calendar policy |
| Definition status | Booking count thay do code | Versioned target definition |
| Refund/cancel corrections | Restate history không báo | Snapshot version |
| Trend vs unit root | Differencing sai | Plot/test/candidates |
| \(d\) hoặc \(D\) quá cao | Noise/interval phình | Minimal differencing & OOS |
| Seasonal period không hợp | Spike giả | Domain/calendar check |
| Chuỗi ngắn cho SARIMA | Không ổn định/overfit | Fewer parameters & failure report |
| ACF/PACF chọn bậc máy móc | Data snooping | Small candidate set & backtest |
| Hàng tháng multiple seasons | Chưa model đủ lịch | Alternative feature/multiple seasonality |
| Drift không bền | Forecast tăng quá mức | Regime/scenario checks |
| Train/test ngẫu nhiên | Leakage | Chronological split |
| STL trước origin | Leakage | Refitted in each fold |
| Exogenous actual future values | Leakage | Planned/predicted X only |
| AIC không so cùng likelihood | Misranking | Valid comparable scoring |
| Rolling origins không cùng | Validation bias | Same origins/horizons |
| Bỏ model fit failures | Survivorship bias | Log all failures |
| Test nhiều lần để chọn | Overfit holdout | Freeze selection before test |
| MAPE actual zero | Chia zero | MAE/WAPE alternative |
| WAPE sum(actual)=0 | Metric undefined | NA + clear warning |
| Bias sign không rõ | Khuyến nghị sai | Define pred−actual |
| Residual còn seasonal | Sai model structure | Residual ACF/Ljung–Box |
| Model-based interval không calibrated | Understaff/overstock | Empirical coverage |
| Dự báo âm cho count | Vô lý ở mức thấp | Constrained/count model |
| Horizon khác nhau | So sai mục tiêu | Per-horizon metrics |
| Static vs rolling forecast | Coi hai protocol tương đương | Label origin/update |
| Hierarchy không reconcile | Tổng không bằng segments | Hierarchical reconciliation |
| Structural break | Forecast trượt dài | Drift alerts/sensitivity |
| Chi phí bất đối xứng | MAE tốt nhưng quyết định xấu | Asymmetric loss |
| Chỉ nhìn điểm dự báo | Bỏ risk | Prediction intervals/scenarios |
| Không ghi version | Không tái lập | Model/data/origin metadata |

### 22.3. Phân biệt các trạng thái chẩn đoán

- **Fit OK, residual còn autocorrelation:** cân nhắc AR/MA/seasonal terms và dữ liệu đủ; không gọi model hoàn tất.
- **Fit nonconverged:** kiểm tra model identifiability, sample size, initialization; báo trạng thái không đạt.
- **Validation tốt, test kém:** báo domain shift hoặc selection instability; không retroactively chọn model khác bằng test.
- **Point MAE tốt, intervals sai:** cần calibration và uncertainty review, đặc biệt nếu dùng upper quantiles quyết định capacity.
- **Data incomplete:** giữ **forecast status=PRELIMINARY/BLOCKED**, không coi số thiếu thành 0.
- **Forecast không nhất quán với hierarchy:** reconcile ở grain cho quyết định.
- **Business owner đổi horizon:** cần chạy lại evaluation protocol; h=1 MAE không thay cho h=12 risk.

### 22.4. Mẫu bản ghi nhớ dự báo

> “Mục tiêu là dự báo số booking hoàn tất theo tháng, từ snapshot dữ liệu có đủ historical coverage và booking ID duy nhất. Chuỗi giả lập 01/2022–12/2025 có tăng trưởng và mùa vụ 12 tháng. Quy trình phát triển chỉ dùng 2022–2024, với bốn origins nội bộ năm 2024 để so baseline và các ARIMA/SARIMA ứng viên. Tập năm 2025 được giữ riêng, dự báo 12 tháng cùng một origin sau 12/2024. Seasonal naive có MAE 24,083 booking/tháng trên đường số giả lập, trong khi seasonal drift +24 booking cùng tháng năm trước có MAE 3,083; đây không phải kết luận SARIMA luôn kém hay hơn. Khi lựa chọn triển khai, cần xem lỗi theo horizon, bias, fit stability, kiểm định residual, interval coverage và chi phí thiếu/thừa năng lực. ARIMA không giải thích nguyên nhân tăng trưởng, không đảm bảo giữ pattern nếu có thay đổi chính sách. Mô hình chỉ được chốt khi so với baseline theo quy trình đã khóa và có lịch giám sát/tái đánh giá.”

### 22.5. Không tạo ảo giác “dự báo chính xác 100%”

Nếu dữ liệu synthetic sinh từ công thức đã biết, trend+month regression có thể gần hoàn hảo. Điều đó chứng minh **pipeline có thể phát hiện pattern đơn giản**, không chứng minh vận hành thực sẽ đoán trúng mọi tháng. Cần báo chất lượng **theo nhiều regimes, nhiều origins và cập nhật sau triển khai**; không chỉ một hình đẹp của một đường tổng hợp.

## 23. Bài tập thực hành

**Bài 1–24** dùng các định nghĩa và dữ liệu đã trình bày. Bài nào là **tình huống độc lập** sẽ ghi rõ; không sửa chuỗi 48 tháng chính hoặc cộng các ví dụ độc lập vào số liệu chính. Không mở tập 2025 để chỉnh candidate trong một bài thiết kế model.

### Bài 1 — Chọn target dự báo

Đội vận hành cần số hồ sơ đến mỗi ngày, còn bộ dữ liệu có monthly completed bookings. Vì sao không thể dùng trực tiếp dự báo monthly completions làm số arrivals theo ngày? Cần thay đổi gì ở metric contract?

### Bài 2 — Cấu trúc chuỗi

Một chuỗi monthly có level tăng đều và pattern tháng 7 tăng hơn tháng 1 hằng năm. Nêu ít nhất ba khả năng cấu trúc cần xem trước khi đặt \(p,d,q,P,D,Q\).

### Bài 3 — Đọc ký hiệu ARIMA

Trong ARIMA(1,1,1), các số 1 có nghĩa gì? Vì sao MA(1) không phải trung bình trượt hai quan sát gần nhất?

### Bài 4 — Sai phân toy

Cho \(y=(100,104,107,112,116,120)\). Tính \(\Delta y\) và \(\Delta^2y\).

### Bài 5 — Random walk với drift

Từ chuỗi toy ở bài 4, dùng mean increment để forecast h=1,2,3. So với naive no drift.

### Bài 6 — Innovation variance minh họa

Trong toy, sample variance của increments là bao nhiêu? Dưới giả định drift/variance đã biết và Gaussian innovation độc lập, tính interval 95% đơn giản cho \(h=3\). Vì sao interval này thường quá tự tin?

### Bài 7 — \(d\) và D theo mùa vụ

Giải thích \((1-B)y_t\) và \((1-B^{12})y_t\). Dùng cả hai sẽ còn lại bao nhiêu điểm từ 36 monthly observations?

### Bài 8 — Một phép \(\Delta\Delta_{12}\) kiểm tay

Từ chuỗi tổng hợp: \(y_0=102\) (01/2022), \(y_1=112\) (02/2022), \(y_{12}=130\) (01/2023), \(y_{13}=132\) (02/2023). Tính \(\Delta\Delta_{12}y_{13}\).

### Bài 9 — Tính dừng và kiểm định

Phát biểu null hypotheses của ADF và KPSS, giải thích vì sao ADF p>0,05 không chứng minh chắc chắn nonstationary.

### Bài 10 — Chọn mùa vụ

Với monthly data có annual pattern, chọn \(s\) bao nhiêu? Nếu hourly data có đồng thời daily và weekly pattern, SARIMA một \(s\) có tự mô hình hóa đầy đủ không?

### Bài 11 — Tổng theo năm

Từ dữ liệu chính, liệt kê tổng completed bookings 2022, 2023, 2024, 2025; giải thích tại sao không dùng 2025 để chọn mô hình cuối trong giao thức đã nêu.

### Bài 12 — Seasonal naive kiểm tay

Dự báo 01/2025 và 12/2025 bằng seasonal naive từ 2024. Tính signed error \(actual-pred\) cho hai tháng.

### Bài 13 — MAE/WAPE seasonal naive

Tổng absolute errors 2025 của seasonal naive là 289 booking, actual sum 2437. Tính MAE và WAPE, ghi đơn vị.

### Bài 14 — Seasonal drift

Training 2022–2024 có mean year-over-year difference 24 booking. Dự báo tháng 01 và 12/2025 bằng seasonal drift. Với errors toàn năm có tổng absolute error=37, tính MAE và WAPE.

### Bài 15 — Dự báo đã biết hay data leakage?

Một analyst xây seasonal dummies và trend từ calendar months trong tương lai nhưng không dùng future bookings. Có phải leakage không? Nếu dùng actual marketing spend từng tháng 2025 để tạo dự báo 12/2024 mà ở 12/2024 chưa biết spend, thì sao?

### Bài 16 — ACF/PACF

Nêu dạng pattern heuristic AR(p), MA(q), ARMA(p,q) ở ACF/PACF và hai lý do không nên quyết định model chỉ bằng lags có spike.

### Bài 17 — AIC và cross-validation

Một SARIMA có AIC thấp nhất trong train nhưng MAE validation tệ hơn seasonal naive. Nên chọn theo tiêu chí gì khi mục tiêu là forecasting? Nêu điều kiện cần khi so AIC.

### Bài 18 — Rolling-origin protocol

Với development pool 36 tháng và origins cắt tại 24, 27, 30, 33, mỗi lần forecast 3 tháng, có bao nhiêu forecast error records mỗi model? Có forecast nào dùng actual 2025 không?

### Bài 19 — Static vs rolling origin

Hai báo cáo cùng tên “2025 MAE”: A dự báo toàn bộ 2025 từ 12/2024, B refit mỗi tháng bằng các tháng 2025 đã xảy ra. Có thể so trực tiếp như hai model trên một protocol không? Cần metadata gì?

### Bài 20 — Bias và asymmetry

Nếu actual=100, forecast=120, với Bias định nghĩa pred−actual thì signed bias là bao nhiêu? Khi thiếu công suất đắt hơn thừa công suất, có nên chỉ tối ưu MAE không?

### Bài 21 — Khi ARIMA không phù hợp

Một chuỗi có 80% months bằng 0, có cú sốc sản phẩm gần đây và future marketing spend thay đổi mạnh. Nêu ba hạn chế của ARIMA Gaussian và hai hướng thay thế/kiểm chứng.

### Bài 22 — Source QA và SQL

Nêu tối thiểu sáu kiểm tra trước khi dùng bảng completed bookings để tạo monthly series; giải thích vì sao `COALESCE(count,0)` có thể nguy hiểm.

### Bài 23 — Chẩn đoán và intervals

Một ARIMA fit hội tụ nhưng residual ACF có spike lớn ở lag 12 và nominal 80% intervals chỉ cover 50% outcomes ở nhiều origins. Cần làm gì? Có thể nói model “ổn vì AIC thấp” không?

### Bài 24 — Bản ghi nhớ quản trị

Viết 8–10 câu mô tả câu hỏi dự báo, chuỗi 48 tháng, seasonal structure, baseline, giao thức validation/test, điểm sai số seasonal naive/seasonal drift, các giới hạn và khuyến nghị tiếp theo. Phân biệt minh họa với bằng chứng áp dụng sản phẩm thật.

### Gợi ý tự đối chiếu

1. **Bài 1:** Monthly completed bookings khác daily arrivals cả **event** lẫn **frequency**. Cần unique event IDs, arrived_at, timezone, daily calendar, maturity, weekday/holiday effects và horizon theo staffing.
2. **Bài 2:** Xem level/trend **tất định vs random walk**, seasonal period 12, variance thay đổi, autocorrelation, outliers, promotions/breaks; không chốt \(d,D\) trước khi khảo sát.
3. **Bài 3:** \(p=1\) một nonseasonal AR term, \(d=1\) sai phân thường một lần, \(q=1\) một nonseasonal MA innovation term; MA không phải rolling average của 2 điểm.
4. **Bài 4:** \(\Delta y=\mathbf{(4,3,5,4,4)}\), \(\Delta^2y=\mathbf{(-1,2,-1,0)}\).
5. **Bài 5:** Mean increment \((4+3+5+4+4)/5=\mathbf{4}\); drift forecasts \(\mathbf{124,128,132}\); naive random walk \(\mathbf{120,120,120}\).
6. **Bài 6:** Residual increments quanh drift \((0,-1,1,0,0)\). Sample variance **0,5**. \(h=3\): \(132\pm1{,}96\sqrt{1{,}5}\approx\mathbf{[129,60;134,40]}\), chưa gồm uncertainty parameter estimation và misspecification.
7. **Bài 7:** \(\Delta y_t=y_t-y_{t-1}\); \(\Delta_{12}y_t=y_t-y_{t-12}\). Kết hợp \(d=1,D=1\) từ 36 điểm còn **23** trước khi ARMA lags/burn-in.
8. **Bài 8:** \(y_{13}-y_{12}-y_1+y_0=132-130-112+102=\mathbf{-8}\).
9. **Bài 9:** ADF H0 **unit root**; KPSS H0 **stationarity** theo level/trend specification. ADF không bác bỏ có thể do sample nhỏ/low power/seasonality/breaks.
10. **Bài 10:** Monthly annual season \(s=\mathbf{12}\). Hourly thường có daily24 + weekly168; SARIMA chỉ một \(s\) không tự giải quyết multiple seasonalities.
11. **Bài 11:** 2022 **1.572**, 2023 **1.861**, 2024 **2.148**, 2025 **2.437**. Chỉ dùng 2022–24 để develop/validate, 2025 final holdout một lần.
12. **Bài 12:** Seasonal naive 01/2025 dự báo **152**, actual **179**, error \(actual-pred=\mathbf{+27}\); 12/2025 dự báo **175**, actual **196**, error **+21**.
13. **Bài 13:** \(MAE=289/12=\mathbf{24,0833}\) bookings/month; \(WAPE=289/2437\approx\mathbf{11,86\%}\).
14. **Bài 14:** Seasonal drift +24 cho cùng tháng năm trước: Jan **176**, Dec **199**. Tổng absolute error **37**, \(MAE=37/12≈\mathbf{3,0833}\) bookings/month, \(WAPE=37/2437≈\mathbf{1,52\%}\).
15. **Bài 15:** Calendar month và timeline tương lai là **known at origin**, dùng hợp lệ nếu preprocessing chỉ fit trên lịch sử. Future actual marketing spend chưa biết ở 12/2024 là **leakage**; phải dùng planned spend được khóa trước hoặc forecast scenarios.
16. **Bài 16:** Stationary AR(p) gợi ý PACF cutoff, ACF tail; MA(q) ACF cutoff, PACF tail; ARMA cả hai tail. Mẫu ngắn, multiple testing, trend/differencing sai, outliers và seasonal effects làm heuristic không chắc.
17. **Bài 17:** Với mục tiêu forecast, ưu tiên **chronological validation MAE/loss theo đúng horizon**, residual/fit stability và business cost. AIC chỉ so meaningful likelihood/response/effective sample conditions và cùng thiết kế fit hợp lệ; không thay OOS evaluation.
18. **Bài 18:** **4 origins×3 horizons=12 errors/model**, toàn bộ targets ở **2024**, không dùng 2025.
19. **Bài 19:** **Không so như cùng protocol**. A là 12-step static forecast origin12/2024; B là rolling one-step/multi-step cập nhật actuals, có information set khác. Ghi origin, training end, update cadence, horizon, model/version và target times.
20. **Bài 20:** Bias pred−actual \(120-100=\mathbf{+20}\) = overforecast. Nếu underforecast cost lớn, dùng loss bất đối xứng và quantile/interval phục vụ capacity; MAE không thể đại diện chi phí một mình.
21. **Bài 21:** Count Gaussian có thể âm/không xử lý nhiều zero; structural break phá stationary relationship; exogenous spend thiếu làm forecast sai. Thử intermittent/count models, dynamic regression/SARIMAX với X known/predicted, scenario/segmentation và time backtest.
22. **Bài 22:** Unique booking IDs, đúng completion timestamp, UTC calendar, final status, 48 months coverage, full-month maturity, ingest delays, corrections/backfills, event duplicates, stable metric definition, unit consistency. `COALESCE(count,0)` biến **missing source month** thành **true demand 0**, sinh ra false anomalies.
23. **Bài 23:** Residual lag12 cho thấy seasonal structure còn sót; kiểm tra period, \(D/P/Q\), seasonal regressors và outliers. Interval coverage 50% thay vì nominal80% cho thấy undercoverage; phải hiệu chỉnh model/uncertainty và kiểm tra theo horizon/origins. AIC thấp **không đủ**.
24. **Bài 24:** Ví dụ: “Mục tiêu là dự báo số booking hoàn tất mỗi tháng để chuẩn bị năng lực vận hành. Bộ số giả lập có **48 tháng 01/2022–12/2025**, tăng trend gần tuyến tính và có pattern mùa vụ 12 tháng. Chúng tôi dành 2022–2024 làm development pool và 2025 làm final holdout. Trong development, bốn origins năm 2024 được dùng để so baseline và các ARIMA/SARIMA candidates với cùng 3-step horizon. Seasonal naive dự báo tháng năm sau bằng cùng tháng trước, tạo MAE **24,083** bookings/tháng trên 2025 giả lập; seasonal drift +24 tạo MAE **3,083**. Chênh lệch này phù hợp với chuỗi được cố ý sinh có trend ổn định, không chứng minh SARIMA hoặc seasonal drift luôn tốt trong thực tế. Mô hình cuối cần được khóa trước holdout và kiểm tra hội tụ, autocorrelation phần dư, bias, interval calibration và data completeness. Nếu marketing, sản phẩm hay chính sách ghi nhận thay đổi, các dự báo chỉ từ quá khứ có thể không còn đúng. Nên lựa chọn theo forecast horizon và chi phí thiếu/thừa nguồn lực, báo cả khoảng bất định và có lịch monitor/retrain.”

## 24. Kết luận

**ARIMA và SARIMA là các công cụ mô hình hóa sự phụ thuộc theo thời gian, không phải câu trả lời mặc định cho mọi chuỗi kinh doanh.** Chọn \(p,d,q,P,D,Q,s\) phải xuất phát từ **trend, seasonal structure, tính dừng sau xử lý, số observations hữu dụng, độ ổn định của quan hệ quá khứ và mục tiêu forecast horizon**. ACF/PACF và ADF/KPSS giúp đặt giả thuyết; AIC, residual diagnostics và convergence giúp kiểm tra mô hình; **rolling-origin backtest với baselines rõ ràng** mới cung cấp bằng chứng về lợi ích dự báo cho quyết định đã định nghĩa.

Trong tình huống DATA_ANALYTICS giả lập, chuỗi 48 tháng có **2022–2024 làm development** và **2025 làm holdout**, mùa vụ 12 tháng cùng xu hướng tăng. Seasonal naive 2025 có **MAE 24,0833 bookings/tháng**; baseline seasonal drift +24 bookings cùng tháng năm trước có **MAE 3,0833**. Những số này minh họa lợi ích của việc nhận diện cấu trúc, không chứng minh mô hình phức tạp tốt hơn hay dự báo tương lai thực sẽ chính xác tương tự. Khi có structural breaks, outliers, zero-heavy series hoặc exogenous drivers, phải mở rộng candidate set và kiểm tra kỹ giả định.

Một dự báo đáng dùng cho doanh nghiệp phải có **định nghĩa target duy nhất, dữ liệu đủ maturity, forecast origin/horizon công bố, test không bị lộ tương lai, so sánh cùng validation folds, residual và interval checks, cách xử lý mô hình không hội tụ, cùng cost-aware decision rules**. Forecast point chỉ là một phần kết quả; quan trọng hơn là biết **khi nào tin, khi nào cần cảnh báo và khi nào phải chọn phương án khác** để đưa ra **khuyến nghị kinh doanh có căn cứ**.
