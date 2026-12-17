# Đánh giá theo chân trời, nhóm chuỗi và điều kiện thay đổi phân phối

> **Học phần:** **AI_DEEP_LEARNING** — chương **Chuỗi thời gian**. Một mô hình forecasting có thể đạt MAE tổng thấp nhưng vẫn dự báo kém ở các bước xa, thất bại trên một số nhóm cửa hàng/thiết bị hoặc suy giảm mạnh khi điều kiện vận hành thay đổi. Vì vậy, đánh giá cần đi xa hơn một con số trung bình: đo sai số theo **forecast horizon**, theo **nhóm chuỗi** và theo **điều kiện dữ liệu**; kiểm tra độ ổn định qua nhiều forecast origins; và theo dõi distribution shift sau triển khai. Bài học xây dựng một quy trình đánh giá có thể tái lập, chọn metric phù hợp, so sánh mô hình công bằng và diễn giải drift một cách thận trọng.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao metric tổng có thể che khuất suy giảm theo horizon hoặc theo nhóm.
2. Tính và diễn giải MAE, RMSE, MASE và forecast skill theo từng bước dự báo.
3. Phân biệt micro aggregation, macro aggregation và weighted aggregation.
4. Đánh giá riêng từng series, nhóm entity và điều kiện vận hành.
5. Thiết kế rolling-origin backtesting để đo độ ổn định theo thời gian.
6. Phân biệt covariate shift, target/prior shift và concept drift.
7. Theo dõi thay đổi phân phối bằng thống kê và chỉ báo phù hợp với dữ liệu chuỗi thời gian.
8. Đánh giá prediction intervals và quantile forecasts theo horizon/nhóm.
9. So sánh mô hình trên cùng forecast origins và hiểu phụ thuộc do cửa sổ chồng lắp.
10. Phân tích lỗi theo mùa vụ, volatility, missingness, sự kiện và domain.
11. Xây dựng các hàm Python để báo cáo metric theo horizon và group.
12. Thiết kế monitoring, cảnh báo và quy trình retraining dựa trên bằng chứng.

## 2. Vì sao một metric tổng là chưa đủ?

### 2.1. Một mô hình, nhiều kiểu sai số

Giả sử một mô hình dự báo nhu cầu cho 24 giờ tiếp theo. Sai số trung bình trên toàn bộ 24 bước là 8 đơn vị. Con số này có thể che hai tình huống rất khác nhau:

- Horizon 1–6 có MAE bằng 3, nhưng horizon 19–24 có MAE bằng 15.
- Các cửa hàng lớn có MAE thấp, trong khi cửa hàng nhỏ hoặc mới mở có sai số tương đối rất cao.

Nếu chỉ báo MAE tổng, người đọc không biết mô hình có phù hợp với quyết định cần đưa ra hay không. Một hệ thống lập lịch nhân sự cho 2 giờ tới có thể chấp nhận sai số horizon xa lớn; một hệ thống lập kế hoạch nhập hàng trước 3 tuần thì cần kiểm tra horizon dài.

### 2.2. Ba trục đánh giá

Một báo cáo forecast nên tối thiểu xem xét:

1. **Horizon:** sai số thay đổi ra sao từ bước 1 tới bước H?
2. **Nhóm chuỗi:** mô hình hoạt động thế nào trên từng entity hoặc phân khúc?
3. **Điều kiện dữ liệu:** mô hình có ổn định khi mùa vụ, mức tải, volatility, thiết bị hoặc môi trường thay đổi không?

Ba trục này có thể kết hợp. Ví dụ, báo MAE theo horizon cho từng nhóm cửa hàng và từng chế độ ngày thường/ngày lễ.

### 2.3. Ví dụ

Một hệ thống dự báo tải điện cho 100 trạm có thể có:
- MAE tổng thấp vì 80 trạm đô thị có dữ liệu ổn định;
- sai số lớn ở 10 trạm vùng xa có tín hiệu gián đoạn;
- sai số tăng vào đợt nắng nóng;
- sai số horizon 24 giờ cao hơn đáng kể horizon 1 giờ.

Kết luận “model đạt MAE 4,2” không đủ để quyết định triển khai cho toàn bộ trạm. Cần biết MAE tính theo đơn vị nào, aggregation ra sao và nhóm nào đang chịu rủi ro.

## 3. Đánh giá theo forecast horizon

### 3.1. Định nghĩa lỗi tại từng bước

Với forecast origin \(t\), horizon \(h\), giá trị thực tế \(y_{t+h}\) và dự báo \(\hat y_{t+h|t}\), sai số:

\[
e_{t,h}=y_{t+h}-\hat y_{t+h|t}.
\]

Ký hiệu \(\hat y_{t+h|t}\) nhấn mạnh dự báo cho thời điểm \(t+h\) được phát tại origin \(t\). Không nhầm nó với dự báo được cập nhật sau khi đã quan sát thêm dữ liệu.

Với N forecast origins và horizon H, MAE theo từng horizon:

\[
MAE_h=\frac{1}{N}\sum_{i=1}^{N}
|y_{i,h}-\hat y_{i,h}|.
\]

RMSE theo horizon:

\[
RMSE_h=
\sqrt{\frac{1}{N}\sum_{i=1}^{N}
(y_{i,h}-\hat y_{i,h})^2}.
\]

Với nhiều biến, có thể tính metric riêng cho mỗi cặp (horizon, variable).

### 3.2. Horizon error curve

Vẽ MAE hoặc RMSE theo h=1,...,H. Đường cong giúp nhận ra:
- sai số tăng đều theo horizon;
- một bước cụ thể khó dự báo do chuyển ca hoặc chu kỳ;
- horizon xa suy giảm đột ngột;
- một mô hình tốt ở ngắn hạn nhưng kém ở dài hạn.

Không giả định error luôn tăng đơn điệu. Nếu horizon trùng chu kỳ lặp hoặc một feature lịch biết trước rất mạnh, một số bước xa có thể dễ hơn.

### 3.3. Bảng kết quả theo horizon

| Horizon | MAE | RMSE | MASE | Số forecast |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 2,1 | 3,0 | 0,62 | 500 |
| 2 | 2,5 | 3,5 | 0,70 | 500 |
| 6 | 3,4 | 4,8 | 0,81 | 500 |
| 12 | 4,8 | 6,5 | 0,96 | 500 |
| 24 | 7,2 | 9,4 | 1,18 | 500 |

Các số trong bảng chỉ minh họa. Nếu MASE vượt 1 ở horizon 24, model có MAE scaled lớn hơn seasonal-naive denominator tương ứng theo định nghĩa đã chọn; cần xem baseline và cách tính scale trên train.

### 3.4. Metric tổng hợp qua horizon

Có thể báo:
- **Uniform average:** mọi horizon có trọng số bằng nhau.
- **Weighted average:** horizon quan trọng hơn được đặt trọng số lớn hơn.
- **Worst-horizon metric:** sai số lớn nhất trên các horizon được quan tâm.
- **Short/medium/long buckets:** trung bình theo nhóm horizon.

Ví dụ:

\[
MAE_{\mathrm{weighted}}=
\frac{\sum_{h=1}^{H}w_h MAE_h}
{\sum_{h=1}^{H}w_h}.
\]

Trọng số \(w_h\) phải xuất phát từ yêu cầu sản phẩm hoặc được chọn trên validation. Không chọn trọng số dựa trên test để làm đẹp kết quả.

### 3.5. Đánh giá đúng forecast strategy

Nếu model là recursive, phải rollout đủ H bước bằng các dự báo trước đó. Nếu mỗi bước đánh giá lại với actual history mới, đó là một chuỗi one-step forecast được cập nhật liên tục, không phải một forecast H bước được phát một lần tại origin.

Nếu model là MIMO/direct, mỗi forecast origin tạo toàn bộ vector H bước. So sánh phải dùng cùng origins, cùng horizon và cùng quy tắc xử lý target bị thiếu.

### 3.6. Forecast origins và thời điểm phát dự báo

Một model được gọi lúc 08:00 mỗi ngày có thể có forecast origins khác với model chạy mỗi giờ. Khi so sánh, phải cố định:
- tần suất phát forecast;
- dữ liệu có sẵn tại từng origin;
- cutoff của covariates;
- horizon tính theo bước hay thời gian lịch;
- retraining cadence.

Nếu một model được dùng dữ liệu mới hơn model khác tại cùng timestamp, phép so sánh không công bằng.

## 4. Đánh giá theo nhóm chuỗi và entity

### 4.1. Vì sao cần phân nhóm?

Panel time series có nhiều series: cửa hàng, máy, khu vực, sản phẩm hoặc tài khoản. Một global model có thể học tốt nhóm lớn nhưng kém nhóm nhỏ; model riêng từng entity có thể overfit khi lịch sử ít.

Nên đánh giá:
- từng entity khi số lượng cho phép;
- nhóm theo quy mô;
- nhóm theo domain/địa lý/thiết bị;
- nhóm theo chất lượng dữ liệu;
- nhóm theo lịch sử dài/ngắn;
- nhóm mới và nhóm đã xuất hiện trong train.

### 4.2. Metric theo từng series

Với series \(g\), tính:

\[
MAE_g=\frac{1}{N_gH}
\sum_{i,h}|y_{g,i,h}-\hat y_{g,i,h}|.
\]

Có thể tính thêm MAE theo horizon trong từng group:

\[
MAE_{g,h}=
\frac{1}{N_g}\sum_i
|y_{g,i,h}-\hat y_{g,i,h}|.
\]

Bảng theo group giúp xác định entity nào đóng góp phần lớn lỗi hoặc có hiệu suất thấp bất thường.

### 4.3. Micro aggregation

Micro aggregation cộng lỗi trên toàn bộ quan sát hợp lệ rồi chia tổng số phần tử:

\[
MAE_{\mathrm{micro}}=
\frac{\sum_g\sum_i\sum_h
|y_{g,i,h}-\hat y_{g,i,h}|}
{\sum_g N_gH}.
\]

Series có nhiều forecast origins hoặc nhiều điểm hợp lệ đóng góp trọng số lớn hơn. Micro trả lời câu hỏi: “Trung bình trên tất cả các dự báo/điểm dữ liệu, lỗi là bao nhiêu?”

Nếu các series có đơn vị khác nhau, gộp raw absolute errors có thể vô nghĩa. Ví dụ cộng độ C với doanh thu đồng không tạo metric có ý nghĩa. Khi đó cần chuẩn hóa hoặc tính metric riêng trước khi tổng hợp.

### 4.4. Macro aggregation

Macro aggregation tính metric cho từng group rồi lấy trung bình:

\[
MAE_{\mathrm{macro}}=
\frac{1}{G}\sum_{g=1}^{G}MAE_g.
\]

Mỗi group có trọng số bằng nhau, bất kể số forecast origins. Macro phù hợp khi muốn mọi entity/nhóm được quan tâm ngang nhau, nhưng có thể nhạy với group có rất ít mẫu.

Luôn báo support hoặc số forecast hợp lệ của từng group để người đọc biết độ tin cậy.

### 4.5. Weighted aggregation

Có thể đặt trọng số theo:
- tầm quan trọng kinh doanh;
- số khách hàng hoặc sản lượng;
- chi phí sai số;
- độ ưu tiên vận hành.

\[
MAE_{\mathrm{weighted}}=
\frac{\sum_g w_g MAE_g}{\sum_g w_g}.
\]

Trọng số cần được xác định trước khi xem test results. Nếu trọng số phản ánh doanh thu, cần nói rõ vì sao nhóm doanh thu cao có vai trò lớn hơn.

### 4.6. MASE cho panel data

MASE chuẩn hóa lỗi forecast bằng sai số naive tính trên train. Với series g và seasonal period m:

\[
q_g=
\frac{1}{T_g-m}
\sum_{t=m+1}^{T_g}|y_{g,t}-y_{g,t-m}|.
\]

Sau đó:

\[
MASE_g=
\frac{\operatorname{mean}(|y-\hat y|)_g}{q_g}.
\]

Mỗi series cần denominator được tính từ phần train hợp lệ của chính series đó. Nếu \(q_g=0\), MASE không xác định; không thay bằng số rất nhỏ mà không công bố policy. Có thể báo MAE riêng và đánh dấu MASE unavailable cho series hằng.

MASE hữu ích khi các series có scale khác nhau, nhưng không xóa bỏ mọi khác biệt về độ khó hoặc tính mùa vụ.

### 4.7. Nhóm mới và cold-start

Đánh giá riêng:
- entity có nhiều lịch sử;
- entity có lịch sử ngắn;
- entity hoàn toàn chưa xuất hiện trong train.

Đây là ba điều kiện khác nhau. Nếu sản phẩm phải hỗ trợ entity mới, test phải có group holdout theo entity. Nếu chỉ cần dự báo cho entity hiện có, temporal holdout trong từng entity có thể phù hợp hơn.

## 5. Đánh giá theo điều kiện và chế độ dữ liệu

### 5.1. Phân nhóm theo điều kiện quan sát

Một mô hình có thể hoạt động khác nhau theo:
- giờ cao điểm và thấp điểm;
- ngày thường và ngày nghỉ;
- mùa khô và mùa mưa;
- tải thấp và tải cao;
- volatility thấp và cao;
- dữ liệu đầy đủ và thiếu;
- thiết bị mới và cũ;
- nguồn dữ liệu có noise hoặc độ trễ khác nhau.

Nhóm phải được định nghĩa đủ rõ để tái lập. Nếu dùng điều kiện tương lai để gán group, đó chỉ nên là phân tích hậu kiểm; không được dùng nhãn group đó làm input tại forecast origin nếu nó chưa biết lúc dự báo.

### 5.2. Regime-based evaluation

Một regime là chế độ vận hành hoặc trạng thái thống kê tương đối ổn định trong một giai đoạn, ví dụ:
- nhu cầu bình thường;
- đợt khuyến mãi;
- ngày lễ;
- sự cố thiết bị;
- đợt thời tiết cực đoan;
- giai đoạn sau thay đổi quy trình.

Có thể gắn nhãn regime từ metadata đã biết hoặc quy tắc hậu kiểm. Báo metric theo regime để xem model có suy giảm ở điều kiện đặc biệt.

Không nên tự động xem mọi điểm outlier là một regime mới. Một outlier có thể là lỗi đo, một sự kiện thật hoặc một forecast miss riêng lẻ.

### 5.3. Phân nhóm theo volatility

Volatility có thể đo bằng độ lệch chuẩn, median absolute deviation, rolling standard deviation hoặc biến động tuyệt đối trung bình trong một cửa sổ lịch sử.

Ví dụ:
- low volatility;
- medium volatility;
- high volatility.

Các ngưỡng group nên được xác định từ train/reference period hoặc theo domain rule. Nếu dùng quantiles của toàn bộ timeline, test distribution có thể ảnh hưởng ranh giới group.

### 5.4. Phân nhóm theo mức độ và quy mô

Sai số tuyệt đối thường lớn hơn ở series có scale lớn. Vì vậy có thể báo:
- MAE theo đơn vị gốc;
- MASE hoặc normalized MAE;
- relative error nếu mẫu số ổn định;
- per-series error distribution.

Không chỉ dùng phần trăm lỗi cho nhóm có actual gần zero. WAPE cũng có thể không ổn định khi tổng actual bằng zero hoặc rất nhỏ.

### 5.5. Phân nhóm theo chất lượng dữ liệu

Tách riêng:
- missing rate thấp/cao;
- số timestamp trễ;
- outlier rate;
- số lần imputation;
- sensor uptime;
- dữ liệu đã được sửa hoặc chưa.

Điều này giúp phân biệt model yếu với pipeline đầu vào yếu. Nếu error tăng chủ yếu ở nhóm missingness cao, có thể cần cải thiện data collection/imputation trước khi đổi kiến trúc.

## 6. Distribution shift và drift

### 6.1. Phân phối dữ liệu thay đổi là gì?

Trong triển khai, phân phối dữ liệu có thể khác với giai đoạn train. Nguyên nhân:
- mùa vụ và thời tiết;
- hành vi người dùng thay đổi;
- thiết bị hoặc quy trình được thay;
- chiến dịch kinh doanh;
- chính sách giá;
- thay đổi cách đo hoặc pipeline;
- sự kiện hiếm.

Một mô hình có thể đạt kết quả tốt trên test lịch sử nhưng suy giảm khi môi trường vận hành thay đổi.

### 6.2. Covariate shift

Covariate shift xảy ra khi phân phối input thay đổi:

\[
P_{\mathrm{train}}(X)\ne P_{\mathrm{deploy}}(X),
\]

trong khi quan hệ \(P(Y|X)\) được giả định tương đối ổn định.

Ví dụ:
- nhiệt độ ngoài trời tại deployment cao hơn vùng nhiệt độ trong train;
- lưu lượng truy cập chuyển sang khung giờ mới;
- thiết bị mới tạo range sensor khác.

Theo dõi phân phối feature giúp phát hiện input nằm ngoài vùng train. Tuy nhiên, feature shift không nhất thiết đồng nghĩa model error tăng nếu model vẫn tổng quát tốt.

### 6.3. Target/prior shift

Target shift (marginal/label shift trong một số ngữ cảnh) là thay đổi phân phối của target:

\[
P_{\mathrm{train}}(Y)\ne P_{\mathrm{deploy}}(Y).
\]

Ví dụ nhu cầu trung bình tăng do quy mô kinh doanh mở rộng. Input distribution cũng có thể thay đổi cùng lúc. Cần xem cả target level, scale, zero rate, seasonality và các phân phối có điều kiện.

### 6.4. Concept drift

Concept drift là thay đổi quan hệ giữa input và target:

\[
P_{\mathrm{train}}(Y|X)\ne P_{\mathrm{deploy}}(Y|X).
\]

Ví dụ:
- trước đây nhiệt độ tăng kéo nhu cầu điện tăng theo một mức, nhưng sau khi thay thiết bị làm mát, quan hệ thay đổi;
- chính sách khuyến mãi mới làm phản ứng của khách hàng khác trước;
- quy trình sản xuất thay đổi khiến cùng sensor reading tương ứng output khác.

Concept drift thường khó phát hiện chỉ bằng feature statistics. Cần actual targets sau khi chúng đến và theo dõi forecast errors.

### 6.5. Phân biệt các dạng shift

| Dạng thay đổi | Điều thay đổi | Ví dụ | Tín hiệu theo dõi |
| --- | --- | --- | --- |
| Covariate shift | \(P(X)\) | Nhiệt độ input cao hơn train | Feature distribution |
| Target shift | \(P(Y)\) | Mức nhu cầu trung bình tăng | Target distribution |
| Concept drift | \(P(Y|X)\) | Quan hệ nhiệt độ–nhu cầu thay đổi | Error có điều kiện theo X/group |
| Data quality drift | Quá trình đo/thu thập | Sensor missing hoặc scale đổi | Missingness, range, uptime |
| Seasonality/regime change | Cấu trúc theo thời gian | Lịch hoạt động thay đổi | Error theo calendar/regime |

Các dạng này có thể xảy ra đồng thời. Bảng giúp định hướng chẩn đoán, không phải taxonomy loại trừ nhau tuyệt đối.

## 7. Phát hiện drift cho chuỗi thời gian

### 7.1. So sánh với reference window

Chọn một giai đoạn reference đại diện cho dữ liệu train hoặc một giai đoạn deployment được xem là ổn định. So sánh với recent window:
- mean, median, standard deviation;
- quantiles;
- min/max và range;
- missing rate;
- zero rate;
- histogram hoặc empirical distribution;
- seasonality và autocorrelation;
- tỷ lệ vượt ngoài train range.

Recent window phải đủ lớn để thống kê có ý nghĩa, nhưng đủ ngắn để phát hiện thay đổi kịp thời. Độ dài phụ thuộc sampling interval, chu kỳ mùa vụ và độ trễ nhãn.

### 7.2. Population Stability Index (PSI)

PSI so sánh tỷ lệ mẫu trong các bin giữa reference và current:

\[
PSI=\sum_{i=1}^{K}(p_i-q_i)
\ln\left(\frac{p_i}{q_i}\right),
\]

trong đó \(p_i\) là tỷ lệ ở bin i của reference, \(q_i\) là tỷ lệ ở bin i của current. Cần smoothing khi bin có tỷ lệ bằng 0.

PSI có thể dùng để theo dõi thay đổi feature distribution, nhưng:
- kết quả phụ thuộc cách chọn bin;
- không trực tiếp đo forecast error;
- ngưỡng cảnh báo không phổ quát;
- chuỗi thời gian có autocorrelation nên không thể diễn giải như các mẫu IID độc lập.

Dùng PSI như một tín hiệu giám sát, không phải bằng chứng duy nhất để tự động retrain.

### 7.3. KS test và Wasserstein distance

Kolmogorov–Smirnov test so sánh empirical CDF của hai mẫu một chiều. Wasserstein distance đo khoảng cách dịch chuyển khối lượng giữa hai phân phối.

Các phép đo này có thể hữu ích cho feature/target scalar, nhưng cần:
- xét sample size;
- xử lý autocorrelation;
- điều chỉnh multiple testing nếu theo dõi nhiều feature;
- xem effect size, không chỉ p-value;
- so sánh các cửa sổ có seasonality tương đồng.

Một p-value nhỏ trên dữ liệu lớn không nhất thiết là thay đổi có ý nghĩa vận hành.

### 7.4. Theo dõi residuals và forecast errors

Khi actual target đã đến, tính:

\[
e_{t,h}=y_{t+h}-\hat y_{t+h|t}.
\]

Theo dõi:
- rolling MAE/RMSE;
- bias trung bình của residual;
- error theo horizon;
- error theo entity/regime;
- tỷ lệ vượt ngưỡng nghiệp vụ;
- autocorrelation của residual;
- tỷ lệ lỗi lớn hoặc lỗi kéo dài.

Bias dương/âm cho biết mô hình có xu hướng dự báo thấp/cao theo định nghĩa residual đã chọn. Cần cố định dấu convention để dashboard không gây hiểu nhầm.

### 7.5. Delayed labels

Với forecasting, actual value chỉ có sau horizon tương ứng. Do đó:
- metric horizon 1 có thể cập nhật sớm;
- metric horizon 24 cần đợi đủ 24 bước sau origin;
- metric theo tháng có thể chỉ xác nhận sau khi kỳ tháng hoàn tất.

Monitoring phải lưu forecast origin, horizon, prediction và target timestamp để ghép actual đúng. Không dùng actual đến sau để sửa forecast lịch sử rồi báo đó là performance ban đầu.

### 7.6. Drift có mùa vụ

So sánh thứ Hai tuần này với Chủ nhật tuần trước có thể tạo tín hiệu shift giả nếu chuỗi có weekly seasonality. Nên:
- so sánh cùng thứ/khung giờ;
- dùng seasonal adjustment nếu phù hợp;
- so sánh residual sau baseline mùa vụ;
- duy trì reference theo mùa;
- báo metric theo calendar group.

Không xóa seasonality chỉ để drift detector dễ hoạt động; cần giữ đúng mục tiêu giám sát.

## 8. Backtesting qua nhiều giai đoạn

### 8.1. Rolling-origin backtesting

Chọn nhiều forecast origins theo thời gian. Ở mỗi origin:
1. chỉ dùng lịch sử đã có;
2. fit hoặc cập nhật model theo retraining policy;
3. tạo forecast H bước;
4. chờ actual tương ứng;
5. tính lỗi theo horizon.

Ví dụ:

~~~text
Fold 1: train ----------- origin A -> forecast H
Fold 2: train ---------------- origin B -> forecast H
Fold 3: train --------------------- origin C -> forecast H
                                  thời gian ->
~~~

Rolling-origin cho thấy hiệu suất có ổn định qua nhiều giai đoạn hay chỉ tốt ở một cutoff.

### 8.2. Expanding window và sliding window

- **Expanding window:** train history tăng dần theo thời gian. Phù hợp khi dữ liệu cũ vẫn hữu ích.
- **Sliding window:** train chỉ dùng một khoảng lịch sử gần nhất cố định. Phù hợp khi quan hệ cũ ít đại diện cho hiện tại.

Cần mô phỏng đúng cách model được retrain trong production. Nếu production chỉ retrain mỗi tháng, không nên backtest như thể model được retrain mỗi ngày.

### 8.3. Fixed-origin và rolling forecasts

Hai cách đánh giá trả lời câu hỏi khác nhau:

- **Fixed-origin:** phát một forecast tại t và đánh giá toàn bộ H bước mà không cập nhật bằng actual tương lai.
- **Rolling forecast:** tại mỗi origin mới, cập nhật lịch sử bằng các quan sát đã đến rồi phát forecast mới.

Không thay thế một protocol bằng protocol kia. Báo rõ hệ thống thực tế sử dụng kiểu nào.

### 8.4. Overlapping forecast errors

Nếu phát forecast mỗi giờ với horizon 24, các forecast windows chồng lắp. Cùng một actual timestamp có thể được dự báo từ nhiều origins và nhiều lead times.

Đây là đặc điểm của hệ thống, nhưng sai số không độc lập. Khi tính uncertainty của metric hoặc so sánh model, không nên bootstrap từng phần tử như IID mà bỏ qua cấu trúc thời gian. Có thể dùng block bootstrap theo thời gian hoặc resampling theo origin/series phù hợp thiết kế.

### 8.5. Chọn model theo validation, giữ test cuối

Có thể dùng nhiều validation folds/rolling origins để chọn:
- lookback;
- horizon weights;
- model architecture;
- retraining cadence;
- feature transforms;
- thresholds và alert policy.

Test cuối phải được giữ độc lập. Nếu liên tục xem test và sửa model, test đã trở thành validation.

## 9. Đánh giá uncertainty và prediction intervals

### 9.1. Dự báo điểm không mô tả toàn bộ rủi ro

Hai mô hình có cùng MAE nhưng một mô hình có sai số rất phân tán, mô hình kia ổn định hơn. Trong vận hành, cần biết khoảng giá trị tương lai có thể xảy ra.

Một prediction interval có dạng:

\[
[\hat y^{\mathrm{low}}_{t+h},
\hat y^{\mathrm{high}}_{t+h}].
\]

Quantile model có thể dự đoán \(q_{0.1},q_{0.5},q_{0.9}\), tạo khoảng danh nghĩa 80% giữa quantile 10% và 90%.

### 9.2. Coverage

Empirical coverage:

\[
Coverage=
\frac{1}{N}\sum_{i=1}^{N}
\mathbb{1}
[y_i\in[L_i,U_i]].
\]

Nếu interval được thiết kế ở mức 90%, coverage lý tưởng trên dữ liệu phù hợp sẽ gần 90%. Tuy nhiên, coverage tổng có thể che nhóm hoặc horizon có coverage thấp; hãy tính theo horizon và group.

### 9.3. Interval width

Độ rộng trung bình:

\[
Width=\frac{1}{N}\sum_i(U_i-L_i).
\]

Interval quá rộng có thể đạt coverage cao nhưng ít hữu ích. Cần xem coverage cùng width hoặc dùng interval score để cân bằng độ bao phủ và độ sắc nét.

### 9.4. Quantile pinball loss

Với quantile q và residual \(u=y-\hat y_q\):

\[
\rho_q(u)=
\begin{cases}
qu,&u\ge0\\
(q-1)u,&u<0.
\end{cases}
\]

Pinball loss đánh giá quantile forecast. Có thể tính riêng theo horizon và group. Nếu nhiều quantiles bị crossing (ví dụ q=0.9 dự báo thấp hơn q=0.5), cần kiểm tra kiến trúc hoặc ràng buộc monotonicity.

### 9.5. Calibration theo nhóm

Một model có thể đạt coverage 90% tổng thể nhưng chỉ 65% ở nhóm tải cao. Cần báo:
- coverage theo horizon;
- width theo horizon;
- coverage theo entity/regime;
- pinball loss theo quantile;
- số mẫu hợp lệ của từng nhóm.

Calibration không bảo đảm model chính xác ở mọi điểm; nó đánh giá tần suất bao phủ trên một tập dữ liệu và protocol cụ thể.

## 10. So sánh mô hình một cách công bằng

### 10.1. Paired forecast comparison

Hai model phải được đánh giá trên cùng:
- forecast origins;
- target timestamps;
- horizon;
- entities;
- missing-value mask;
- target scale và metric.

Với mỗi origin/horizon, có thể so sánh absolute errors hoặc squared errors theo cặp. Không so một model trên giai đoạn dễ với model khác trên giai đoạn khó.

### 10.2. Error difference

Đặt:

\[
d_{t,h}=L(e^{(A)}_{t,h})-L(e^{(B)}_{t,h}).
\]

Nếu \(d\) âm theo convention này, model A có loss nhỏ hơn model B trên những quan sát đó. Có thể xem trung bình, median, phân phối và nhóm điều kiện của d.

### 10.3. Diebold–Mariano test

Diebold–Mariano (DM) test là một phương pháp thống kê thường dùng để kiểm tra khác biệt dự báo dựa trên chuỗi loss differential. Tuy nhiên, với horizon nhiều bước và forecast windows chồng lắp, loss differential có thể tự tương quan. Cần chọn variance estimator phù hợp, chẳng hạn điều chỉnh HAC/Newey–West theo protocol và horizon; giả định kiểm định phải được xem xét.

Không nên chạy DM test rồi chỉ báo p-value mà bỏ qua:
- effect size;
- số origins;
- autocorrelation;
- số horizon/series đã kiểm tra;
- multiple comparisons.

### 10.4. Block bootstrap

Block bootstrap lấy mẫu các khối thời gian liên tiếp thay vì từng điểm độc lập. Cách này có thể giữ một phần phụ thuộc cục bộ của chuỗi. Độ dài block cần được chọn phù hợp chu kỳ và mức tự tương quan; không có một kích thước block đúng cho mọi dataset.

Với panel data, có thể resample theo entity rồi theo block thời gian hoặc dùng thiết kế phù hợp cấu trúc cluster. Cần ghi rõ đơn vị resampling.

### 10.5. Statistical significance và business significance

Một cải thiện MAE rất nhỏ có thể có ý nghĩa thống kê khi dữ liệu lớn nhưng không đáng kể về vận hành. Ngược lại, cải thiện ở nhóm rủi ro cao có thể quan trọng dù metric tổng thay đổi ít.

Báo cáo nên có:
- chênh lệch metric;
- khoảng tin cậy nếu có;
- effect size;
- chi phí inference/retraining;
- mức giảm chi phí hoặc rủi ro tương ứng;
- kết quả ở nhóm/horizon quan trọng.

## 11. Phân tích residual và lỗi theo điều kiện

### 11.1. Residual bias

Residual theo quy ước \(e=y-\hat y\):
- residual dương: model dự báo thấp;
- residual âm: model dự báo cao.

Theo dõi mean/median residual theo horizon, group và thời gian. Bias có thể triệt tiêu khi gộp nhiều nhóm có sai lệch trái dấu, nên cần báo theo group.

### 11.2. Residual autocorrelation

Nếu residual có autocorrelation, model có thể bỏ sót cấu trúc thời gian. Kiểm tra ACF hoặc thống kê phù hợp trên residual theo từng horizon. Một chuỗi residual có pattern mùa vụ có thể gợi ý feature lịch hoặc baseline seasonal chưa được khai thác.

Không coi residual IID là mặc định. Các lỗi theo thời gian thường có cấu trúc.

### 11.3. Error decomposition theo regime

Có thể lập bảng:

| Regime | Số forecast | MAE | Bias | Coverage 90% |
| --- | ---: | ---: | ---: | ---: |
| Ngày thường | ... | ... | ... | ... |
| Cuối tuần | ... | ... | ... | ... |
| Ngày lễ | ... | ... | ... | ... |
| Tải cao | ... | ... | ... | ... |
| Missingness cao | ... | ... | ... | ... |

Những số liệu cần được tính từ dữ liệu đánh giá thực tế; bảng trên chỉ là template.

### 11.4. Error slices và sample review

Chọn mẫu:
- lỗi lớn nhất;
- lỗi lớn nhưng model confidence cao;
- lỗi tăng đột ngột sau một ngày cụ thể;
- group có metric thấp;
- horizon xa;
- regime chưa xuất hiện nhiều trong train.

Nghe/kiểm tra dữ liệu nguồn nếu có, xem feature snapshot tại origin, kiểm tra target quality và timestamp. Không kết luận concept drift chỉ từ một vài forecast miss.

## 12. Python: metric theo horizon

Giả sử:
- y_true có shape [N,H,C];
- y_pred có shape [N,H,C];
- valid_mask tùy chọn cùng shape, True tại target hợp lệ.

~~~python
import numpy as np


def horizon_metrics(y_true, y_pred, valid_mask=None):
    y_true = np.asarray(y_true, dtype=np.float64)
    y_pred = np.asarray(y_pred, dtype=np.float64)

    if y_true.shape != y_pred.shape or y_true.ndim != 3:
        raise ValueError("expected matching [N, H, C] arrays")

    valid = np.isfinite(y_true) & np.isfinite(y_pred)
    if valid_mask is not None:
        valid &= np.asarray(valid_mask, dtype=bool)

    error = y_pred - y_true
    abs_error = np.where(valid, np.abs(error), 0.0)
    sq_error = np.where(valid, error ** 2, 0.0)

    count = valid.sum(axis=0)  # [H, C]

    mae = np.divide(
        abs_error.sum(axis=0),
        count,
        out=np.full(count.shape, np.nan, dtype=np.float64),
        where=count > 0,
    )

    mse = np.divide(
        sq_error.sum(axis=0),
        count,
        out=np.full(count.shape, np.nan, dtype=np.float64),
        where=count > 0,
    )

    rmse = np.sqrt(mse)

    return {
        "mae": mae,       # [H, C]
        "rmse": rmse,     # [H, C]
        "count": count,   # [H, C]
        "bias": np.divide(
            np.where(valid, error, 0.0).sum(axis=0),
            count,
            out=np.full(count.shape, np.nan, dtype=np.float64),
            where=count > 0,
        ),
    }
~~~

Hàm này tính metric bằng cách gộp forecast origins trên từng horizon và feature. Bias dùng convention prediction minus actual; nếu muốn residual actual minus prediction, đổi dấu và ghi rõ trong báo cáo.

### 12.1. Tổng hợp theo horizon

~~~python
result = horizon_metrics(y_true, y_pred)

for horizon_index, mae_by_feature in enumerate(result["mae"], start=1):
    print(
        "horizon=", horizon_index,
        "mae_by_feature=", mae_by_feature,
        "count=", result["count"][horizon_index - 1],
    )
~~~

Không lấy trung bình các feature có đơn vị khác nhau nếu chưa chuẩn hóa hoặc đặt weighting có ý nghĩa. Nên giữ MAE từng biến trong đơn vị gốc.

## 13. Python: metric theo nhóm chuỗi

Giả sử mỗi sample row là một forecast origin của một entity; group_ids có shape [N] và cho biết group của sample đó. Nếu mỗi origin có nhiều series, cần mở rộng index để mỗi sample/series được gán đúng group.

~~~python
def metrics_by_group(y_true, y_pred, group_ids, valid_mask=None):
    y_true = np.asarray(y_true)
    y_pred = np.asarray(y_pred)
    group_ids = np.asarray(group_ids)

    if y_true.shape != y_pred.shape or y_true.ndim != 3:
        raise ValueError("expected matching [N, H, C] arrays")
    if len(group_ids) != len(y_true):
        raise ValueError("group_ids must have one value per sample")

    results = {}

    for group in np.unique(group_ids):
        indices = np.flatnonzero(group_ids == group)
        group_mask = None

        if valid_mask is not None:
            group_mask = np.asarray(valid_mask)[indices]

        results[str(group)] = {
            "n_origins": int(len(indices)),
            **horizon_metrics(
                y_true[indices],
                y_pred[indices],
                valid_mask=group_mask,
            ),
        }

    return results
~~~

Đầu ra giữ metric theo horizon và feature cho từng group. Khi báo cáo, nên kèm n_origins và count hợp lệ; group có rất ít quan sát cần được đánh dấu độ bất định cao.

### 13.1. Macro và micro MAE trên cùng đơn vị

~~~python
def macro_micro_mae(group_results):
    group_maes = []
    total_abs_error = 0.0
    total_count = 0

    for result in group_results.values():
        mae = result["mae"]
        count = result["count"]

        valid = np.isfinite(mae) & (count > 0)
        if np.any(valid):
            group_maes.append(float(np.mean(mae[valid])))

        total_abs_error += float(np.nansum(mae * count))
        total_count += int(np.sum(count))

    macro = float(np.mean(group_maes)) if group_maes else np.nan
    micro = (
        total_abs_error / total_count
        if total_count > 0 else np.nan
    )

    return {"macro_mae": macro, "micro_mae": micro}
~~~

Ví dụ macro ở trên lấy trung bình các cell (horizon, feature) hợp lệ trong từng group rồi trung bình giữa group; đây là một lựa chọn aggregation cụ thể. Với feature khác đơn vị, không nên dùng kết quả gộp này. Trong báo cáo thực tế, có thể tính macro theo một feature/horizon đã chọn hoặc chuẩn hóa trước khi gộp.

## 14. Python: coverage và interval width

~~~python
def interval_metrics(y_true, lower, upper, valid_mask=None):
    y_true = np.asarray(y_true, dtype=np.float64)
    lower = np.asarray(lower, dtype=np.float64)
    upper = np.asarray(upper, dtype=np.float64)

    if not (y_true.shape == lower.shape == upper.shape):
        raise ValueError("y_true, lower and upper must match")

    valid = (
        np.isfinite(y_true)
        & np.isfinite(lower)
        & np.isfinite(upper)
    )
    if valid_mask is not None:
        valid &= np.asarray(valid_mask, dtype=bool)

    covered = (y_true >= lower) & (y_true <= upper)
    width = upper - lower

    count = valid.sum(axis=0)
    coverage = np.divide(
        (covered & valid).sum(axis=0),
        count,
        out=np.full(count.shape, np.nan, dtype=np.float64),
        where=count > 0,
    )
    mean_width = np.divide(
        np.where(valid, width, 0.0).sum(axis=0),
        count,
        out=np.full(count.shape, np.nan, dtype=np.float64),
        where=count > 0,
    )

    return {
        "coverage": coverage,
        "mean_width": mean_width,
        "count": count,
    }
~~~

Nếu upper nhỏ hơn lower, interval không hợp lệ; nên kiểm tra trước hoặc đưa thành lỗi validation. Coverage phải được báo cùng width, theo horizon và group.

## 15. Python: pinball loss cho quantile forecasts

~~~python
def pinball_loss(y_true, y_pred_quantile, quantile, valid_mask=None):
    if not 0.0 < quantile < 1.0:
        raise ValueError("quantile must be between 0 and 1")

    y_true = np.asarray(y_true, dtype=np.float64)
    y_pred_quantile = np.asarray(
        y_pred_quantile, dtype=np.float64
    )

    if y_true.shape != y_pred_quantile.shape:
        raise ValueError("target and quantile prediction must match")

    error = y_true - y_pred_quantile
    loss = np.maximum(
        quantile * error,
        (quantile - 1.0) * error,
    )

    valid = np.isfinite(loss)
    if valid_mask is not None:
        valid &= np.asarray(valid_mask, dtype=bool)

    count = valid.sum(axis=0)
    total = np.where(valid, loss, 0.0).sum(axis=0)

    return np.divide(
        total,
        count,
        out=np.full(count.shape, np.nan, dtype=np.float64),
        where=count > 0,
    )
~~~

Quantile forecasts phải được đánh giá với cùng target, origins và mask. Nếu đánh giá nhiều quantiles, báo pinball loss từng quantile và kiểm tra quantile crossing.

## 16. Monitoring sau triển khai

### 16.1. Forecast log cần lưu

Mỗi dự báo nên ghi:
- model version;
- entity/series ID;
- forecast origin;
- target timestamp;
- horizon;
- prediction;
- quantiles/interval nếu có;
- feature snapshot hoặc feature version;
- data freshness và missingness flags;
- actual sau khi có;
- metric sau khi actual đến.

Thiếu forecast origin hoặc target timestamp sẽ khiến việc ghép prediction với actual dễ sai, nhất là khi có nhiều forecast windows chồng lắp.

### 16.2. Ba lớp monitoring

1. **Input/data health:** missingness, timestamp delay, range, schema, distribution.
2. **Forecast behavior:** prediction level, variance, interval width, horizon profile và bias.
3. **Outcome quality:** MAE/RMSE/MASE, coverage, error by group và business threshold sau khi actual đến.

Input drift có thể xuất hiện trước khi actual labels đến. Outcome monitoring thường trễ nhưng mới trực tiếp phản ánh chất lượng dự báo.

### 16.3. Alert policy

Cảnh báo nên kết hợp:
- độ lớn thay đổi;
- thời gian kéo dài;
- số mẫu;
- mức độ quan trọng của group/horizon;
- chất lượng dữ liệu;
- actual error khi đã có.

Không retrain chỉ vì một feature PSI vượt ngưỡng. Trước tiên xác định đó là data pipeline issue, seasonality bình thường, regime mới hay concept drift. Retrain trên dữ liệu sai hoặc nhãn chưa được xác nhận có thể làm tình hình tệ hơn.

### 16.4. Retraining triggers

Có thể cân nhắc retrain khi:
- rolling error vượt baseline/guardrail trong nhiều cửa sổ;
- bias có hệ thống;
- nhóm quan trọng suy giảm kéo dài;
- feature/target regime mới xuất hiện và có đủ dữ liệu đã gán nhãn;
- business process hoặc sensor được thay đổi;
- lịch retraining định kỳ tới hạn.

Trigger phải gắn với validation protocol sau retrain và khả năng rollback model.

## 17. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ báo MAE tổng | Che horizon hoặc group yếu | Báo metric theo horizon và group |
| Gộp đơn vị khác nhau | Metric không có ý nghĩa | Tính per-variable hoặc scale hợp lý |
| Micro metric duy nhất | Group nhỏ bị chìm | Báo macro, micro và support |
| Macro không kèm số mẫu | Group ít dữ liệu bị diễn giải quá mức | Báo count và uncertainty |
| Chọn trọng số sau khi xem test | Tối ưu vào test | Chốt trọng số từ business/validation |
| So model trên origins khác nhau | So sánh không công bằng | Paired forecast origins |
| Đánh giá recursive như one-step | Bỏ qua error propagation | Rollout đúng inference |
| Random split windows chồng lắp | Leakage và confidence quá cao | Temporal/rolling split |
| Dùng p-value như thước đo duy nhất | Bỏ qua effect size | Báo chênh lệch, CI và business impact |
| Bootstrap từng timestamp độc lập | Bỏ qua autocorrelation | Block/cluster bootstrap |
| Gọi mọi input drift là concept drift | Chẩn đoán sai nguyên nhân | Theo dõi input và outcome riêng |
| Retrain ngay khi PSI tăng | Học theo biến động ngẫu nhiên | Kiểm tra data quality và actual errors |
| Không xét seasonality trong drift | Báo động giả | So sánh cùng mùa/khung thời gian |
| Coverage tổng che group mất calibration | Rủi ro ở nhóm nhỏ | Coverage theo horizon và group |
| Không lưu forecast origin | Ghép actual sai | Log origin và target timestamp |
| Dùng actual tương lai khi tạo group input | Leakage | Chỉ dùng metadata biết tại origin |

## 18. Quy trình đánh giá và drift review

1. **Khóa protocol:** forecast origin, horizon, retraining cadence, entities và metric.
2. **Tạo backtest:** rolling-origin hoặc fixed-origin phù hợp production.
3. **Tính metric theo horizon:** MAE/RMSE/MASE và bias.
4. **Tính metric theo group:** entity, quy mô, domain, device và cold-start.
5. **Tính metric theo regime:** mùa vụ, ngày lễ, tải, volatility, missingness.
6. **So sánh baseline:** naive, seasonal naive hoặc baseline nghiệp vụ.
7. **Đánh giá uncertainty:** coverage, interval width và pinball loss.
8. **So sánh model paired:** cùng origins, targets, masks và aggregation.
9. **Phân tích residual:** bias, autocorrelation và error slices.
10. **Kiểm tra shift:** input distribution, target distribution, data health và outcome.
11. **Quyết định:** giữ model, sửa data pipeline, bổ sung feature, hiệu chỉnh hoặc retrain.
12. **Ghi nhận:** model/data version, bằng chứng, owner, thời điểm và tiêu chí rollback.

### 18.1. Mẫu báo cáo

| Hạng mục | Kết quả cần điền |
| --- | --- |
| Model/data version | ... |
| Backtest period | ... |
| Forecast cadence | ... |
| Lookback/horizon | ... |
| Overall MAE/RMSE/MASE | ... |
| Horizon 1/short/long errors | ... |
| Macro vs micro metric | ... |
| Worst-performing groups | ... |
| Error by regime | ... |
| Bias and residual autocorrelation | ... |
| Interval coverage/width | ... |
| Input/target drift indicators | ... |
| Data quality changes | ... |
| Baseline-relative skill | ... |
| Proposed action and evidence | ... |

## 19. Bài tập và tự đối chiếu

### 19.1. Đề bài

1. Một model có MAE tổng bằng 5. Vì sao con số này chưa đủ để kết luận model tốt?
2. Model A có MAE theo horizon [2, 3, 4, 10], model B có [3, 4, 5, 7]. Model nào tốt hơn nếu chỉ quan tâm horizon 1–3? Nếu cần horizon 4?
3. Một panel có 90 series lớn và 10 series nhỏ. Micro MAE tốt nhưng macro MAE xấu. Điều này có thể nói lên điều gì?
4. Phân biệt macro aggregation và micro aggregation.
5. Vì sao MASE phù hợp hơn raw MAE khi so sánh series có scale khác nhau? MASE không giải quyết được vấn đề gì?
6. Input temperature distribution thay đổi nhưng forecast error chưa tăng. Có thể kết luận concept drift không?
7. Phân biệt covariate shift và concept drift bằng công thức phân phối.
8. Một PSI tăng cao ở feature hour-of-day vào tuần có lịch làm việc khác. Cần kiểm tra điều gì trước khi retrain?
9. Với forecast mỗi giờ, horizon 24, vì sao error samples có thể phụ thuộc nhau?
10. Model đạt coverage interval 90% tổng thể nhưng chỉ 60% ở nhóm tải cao. Cần báo cáo và xử lý thế nào?
11. Khi so model A và B, vì sao phải dùng cùng forecast origins?
12. Tại sao block bootstrap có thể phù hợp hơn bootstrap từng điểm độc lập?
13. Actual target đến trễ 24 giờ. Hệ thống monitoring cần lưu thông tin gì để tính lỗi đúng?
14. Nêu một ví dụ target shift và một ví dụ concept drift.
15. Vì sao không nên tự động retrain chỉ vì feature distribution thay đổi?

### 19.2. Tự đối chiếu

1. Cần biết metric theo horizon, group, đơn vị, aggregation, baseline và thời gian đánh giá. Metric tổng có thể che lỗi ở horizon xa hoặc nhóm nhỏ.
2. A tốt hơn ở horizon 1–3 (MAE 2,3,4 so với 3,4,5); B tốt hơn ở horizon 4 (7 so với 10). Lựa chọn phụ thuộc horizon quan trọng của use case.
3. Micro bị nhóm lớn chi phối, trong khi macro cho thấy các series nhỏ có thể đang dự báo kém. Cần xem per-group metric và support.
4. Macro tính metric từng group rồi trung bình đều; micro cộng lỗi và số lượng quan sát trước khi tính, group có nhiều quan sát đóng góp nhiều hơn.
5. MASE chuẩn hóa theo lỗi naive trên train nên so sánh tương đối dễ hơn giữa scale khác nhau. Nó không tự loại bỏ khác biệt về độ khó, seasonality, chất lượng dữ liệu hoặc denominator bằng zero.
6. Không. Đây là bằng chứng input distribution đổi (covariate shift); concept drift liên quan thay đổi \(P(Y|X)\), cần actual targets và error có điều kiện để đánh giá.
7. Covariate shift: \(P(X)\) đổi; concept drift: \(P(Y|X)\) đổi. Hai dạng có thể xảy ra đồng thời.
8. Kiểm tra calendar seasonality, lịch làm việc, data pipeline và reference window có cùng loại ngày hay không. PSI đơn lẻ chưa đủ để retrain.
9. Các forecast windows chồng lắp và nhiều dự báo dùng chung actual timestamps hoặc input history; residual có autocorrelation.
10. Báo coverage và width theo horizon/group, xem sample count và interval calibration. Có thể cần model/quantile calibration riêng hoặc feature/model cải thiện cho nhóm tải cao.
11. Cùng origins bảo đảm cùng thông tin lịch sử, target và điều kiện; nếu khác, khác biệt metric có thể do độ khó giai đoạn chứ không phải model.
12. Block bootstrap giữ một phần phụ thuộc thời gian trong các khối liên tiếp; bootstrap điểm độc lập phá cấu trúc autocorrelation.
13. Lưu model version, entity, forecast origin, target timestamp, horizon, prediction, feature version và actual khi đến; ghép theo target timestamp và origin.
14. Target shift: nhu cầu trung bình tăng do quy mô hoạt động tăng. Concept drift: cùng nhiệt độ và lịch giờ nhưng quan hệ với nhu cầu thay đổi sau chính sách vận hành mới.
15. Input shift có thể là mùa vụ hoặc biến động bình thường mà model vẫn xử lý tốt. Cần kiểm tra data quality, actual errors và business impact trước khi retrain.

## 20. Checklist đánh giá và monitoring forecasting

- [ ] Đã khóa forecast origins, horizon, cadence và retraining policy.
- [ ] Đã báo MAE/RMSE/MASE theo từng horizon.
- [ ] Đã báo metric theo từng biến trên đơn vị phù hợp.
- [ ] Đã tính per-series/per-group metric và kèm số mẫu.
- [ ] Đã phân biệt micro, macro và weighted aggregation.
- [ ] Đã kiểm tra nhóm nhỏ, cold-start và entity mới.
- [ ] Đã phân tích error theo mùa vụ, volatility, tải và data quality.
- [ ] Đã so sánh với naive/seasonal-naive và baseline nghiệp vụ.
- [ ] Đã đánh giá recursive rollout đúng điều kiện inference.
- [ ] Đã đánh giá coverage, width và pinball loss theo horizon/group nếu có interval.
- [ ] Đã so sánh model trên cùng origins, targets và valid masks.
- [ ] Đã xét autocorrelation/overlap khi tính confidence intervals hoặc kiểm định.
- [ ] Đã phân biệt covariate shift, target shift, concept drift và data quality drift.
- [ ] Đã so sánh reference/recent windows có xét seasonality.
- [ ] Đã lưu forecast origin, target timestamp, prediction và model version.
- [ ] Đã thiết kế alert dựa trên mức độ, thời gian kéo dài, support và actual errors.
- [ ] Đã xác định hành động: sửa dữ liệu, hiệu chỉnh, retrain hoặc rollback.
- [ ] Đã giữ test độc lập khỏi quá trình chọn model và ngưỡng.

**Kết luận:** Đánh giá forecasting cần trả lời mô hình sai ở bước nào, trên nhóm nào và trong điều kiện nào. Metric theo horizon cho biết chất lượng suy giảm theo thời gian dự báo; metric theo group cho biết mức độ công bằng và khả năng tổng quát hóa giữa các series; phân tích regime và distribution shift giúp phát hiện môi trường vận hành đã khác giai đoạn train. Monitoring tốt kết hợp input health, forecast behavior và actual errors, đồng thời tôn trọng seasonality, autocorrelation và độ trễ nhãn. Chỉ quyết định hiệu chỉnh hoặc retrain sau khi có bằng chứng đủ rõ về chất lượng và nguyên nhân thay đổi.
