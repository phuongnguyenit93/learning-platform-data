# Giới thiệu mô hình mật độ hoặc Isolation Forest cho dữ liệu nhiều biến

Một thị trường cho thuê có **1.200 phiên truy cập** trong ngày. Nếu thông thường phiên truy cập và số yêu cầu thuê cùng tăng, thì **1.200 phiên và 140 yêu cầu** có thể là ngày rất bận nhưng không bất thường; còn **1.200 phiên và chỉ 60 yêu cầu** có thể đáng điều tra, dù riêng 1.200 phiên và riêng 60 yêu cầu đều từng xuất hiện. Một ngưỡng đơn biến kiểu “sessions vượt 1.500 mới cảnh báo” sẽ bỏ sót sự khác thường **trong mối quan hệ giữa các biến**.

Bài **“Giới thiệu mô hình mật độ hoặc Isolation Forest cho dữ liệu nhiều biến”** thuộc chương **Phát hiện bất thường** của module **DATA_ANALYTICS**. Theo định hướng module, người học chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. Bài đi từ việc xác định “bất thường” theo câu hỏi nghiệp vụ, xây dựng feature, so sánh phương pháp **ước lượng mật độ** với **Isolation Forest**, hiệu chỉnh ngưỡng trên dữ liệu quá khứ, kiểm tra tác dụng thực của cảnh báo và thực hành với **SQL, Python, R**.

**Nguyên tắc:** *Anomaly score chỉ là mức độ khác thường theo dữ liệu, mô hình và nhóm tham chiếu đã chọn; nó không tự chứng minh có gian lận, lỗi hệ thống hay nguyên nhân kinh doanh.* Phải xác minh chất lượng ghi nhận, ngữ cảnh và hậu quả trước khi hành động.

*Toàn bộ dữ liệu, tên thị trường, ngày giờ, số lượng và sự kiện dưới đây là **giả định phục vụ học tập**, không phải dữ liệu của một sản phẩm thực. Những bộ số được gọi là ví dụ độc lập không được cộng dồn hoặc giả định là một cùng một hệ thống nguồn.*

## Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **outlier một biến**, **bất thường theo ngữ cảnh**, **bất thường tổ hợp** và **bất thường ở quan hệ giữa nhiều biến**.
2. Định nghĩa đúng **đơn vị phân tích** (market-day, account-day, listing-day), cửa sổ thời gian, nguồn dữ liệu, cơ hội hoạt động, tính đầy đủ và mức độ trưởng thành dữ liệu.
3. Lựa chọn feature về volume, conversion, payment-failure, supply-availability và lịch/địa bàn mà không đưa **outcome tương lai** vào input.
4. Hiểu vì sao **tương quan giữa các feature** khiến một điểm có từng giá trị biên “bình thường” vẫn có thể bất thường khi xét chung.
5. Giải thích trực giác **Gaussian density/Mahalanobis distance**, **kernel density estimation (KDE)**, **Gaussian mixture model (GMM)** và ưu/nhược của từng cách.
6. Giải thích **Isolation Forest** qua phân hoạch ngẫu nhiên, độ dài đường đi, chiều hướng của `score_samples` và tính chất dễ bị cô lập của điểm hiếm.
7. Phân biệt **ranking anomaly scores** với **ra cảnh báo theo threshold**, chọn ngưỡng theo năng lực xử lý và chi phí false alarm.
8. Dùng split theo **thời gian: train → calibration → holdout/test**, không chọn threshold từ chính kỳ đang chấm rồi gọi kết quả ngoài mẫu.
9. Đánh giá mô hình với nhãn đầy đủ/nhãn một phần: precision@k, recall, PR-AUC, alert yield, delay, false-alert burden và **coverage dữ liệu**.
10. Nhận biết rủi ro **missing/zero, contamination, scale, high dimensionality, categorical encoding, seasonality, regime shift, leakage**.
11. Viết ví dụ **SQL tự chứa để kiểm tra và trích feature**, **Python** so sánh Isolation Forest–Gaussian density, và **R** đo khoảng cách đa biến.
12. Giải bài tập độc lập, tính Mahalanobis distance và chọn cảnh báo dựa trên một calibration threshold đã chốt.
13. Lập một quy trình **từ điểm nghi ngờ → điều tra → gắn nhãn → can thiệp → đo hiệu quả** có kiểm toán và bảo vệ dữ liệu.

## 1. Bắt đầu từ quyết định cần hỗ trợ, không từ thuật toán

“Phát hiện bất thường” có thể phục vụ nhiều quyết định rất khác nhau:

| Quyết định | Đơn vị quan sát | Feature phù hợp | Điều tra sau cảnh báo |
| --- | --- | --- | --- |
| Kiểm tra funnel đặt thuê suy giảm bất thường | Market × ngày | Sessions, qualified requests, requests/session, nguồn traffic | Có lỗi UX, thiếu hàng hay tracking bị hỏng? |
| Phát hiện biến động payment failure | Market × ngày/giờ | Failed/attempted payments, phương thức, provider | Sự cố gateway hay thay đổi mix? |
| Tìm listing có hoạt động không giống nhóm tương tự | Listing × tuần | Views, requests, availability, giá tương đối | Listing có đang bị khóa, bots hoặc không phù hợp? |
| Xem account có hành vi sử dụng bất thường | Account × tuần | Phiên, hành động hợp lệ, thói quen trước đó | Có thay đổi mùa vụ hay vấn đề truy cập? |
| Tìm biến động doanh thu không giải thích được | Market × tháng | Normalized MRR, churn, expansion, new MRR | Thay đổi hợp đồng/FX hay lỗi ETL? |

Đối với mọi trường hợp phải trả lời: **tại sao một điểm được đưa đến người điều tra, hành động nào có thể tiếp theo, và chi phí bỏ sót/đánh động nhầm là gì?**

Một mô hình unsupervised có thể liệt kê 20 thị trường khác thường nhưng nếu đội vận hành chỉ xử lý được năm cảnh báo mỗi ngày, cần **ưu tiên theo mức độ ảnh hưởng và xác suất lỗi có thể can thiệp**, không chỉ một danh sách 20 điểm score cao.

### 1.1. Bất thường không đồng nghĩa lỗi hay gian lận

Điểm hiếm có thể là:
- **Sự kiện tích cực:** Nhu cầu tăng đột biến vì chiến dịch thành công.
- **Thay đổi có kế hoạch:** Một thị trường mới ra mắt, tăng cung, áp dụng chính sách giá.
- **Lỗi dữ liệu:** Collector mất partition; số request thành 0 giả.
- **Sự cố vận hành:** Payment gateway lỗi, listings tạm ngừng.
- **Hành vi đáng nghi:** Bots, spam, abuse — cần kiểm chứng bổ sung.
- **Biến động hợp lệ:** Lễ hội khiến traffic và requests tăng cùng nhau.

Do đó output nên là **REVIEW_CANDIDATE**, không là “đã xác định vi phạm”. Nếu cảnh báo dẫn đến tác động bất lợi cho một khách hàng, cần xác minh theo quy trình có con người, đúng quyền hạn và bằng chứng độc lập.

### 1.2. Ba lớp phải phân biệt

1. **Tín hiệu dữ liệu:** Điểm \(x\) khác nhóm tham chiếu ra sao?
2. **Giả thuyết nghiệp vụ:** Tại sao các feature bất thường cùng nhau?
3. **Xác minh & quyết định:** Nguồn nào kiểm tra giả thuyết, hành động nào đáng làm, hệ quả là gì?

Mô hình thường hỗ trợ lớp 1 và cung cấp manh mối cho lớp 2. Nó **không tự hoàn thành** lớp 3.

## 2. Các loại bất thường trong không gian nhiều biến

### 2.1. Point anomaly đơn biến

Ngày có **20.000 sessions** trong khi mọi ngày khác chỉ khoảng 800–1.200. Ngay cả kiểm tra một biến cũng có thể phát hiện.

### 2.2. Contextual anomaly

**1.500 sessions** có thể bình thường vào ngày chạy chiến dịch nhưng cao bất thường vào ngày không có khuyến mại. Một con số không tách khỏi **day-of-week, seasonality, market size, channel mix và hoạt động có kế hoạch**.

Nếu ngưỡng cảnh báo không xét context, sẽ có quá nhiều false positives vào lễ, cuối tuần hoặc tháng ra mắt tính năng.

### 2.3. Joint/correlation anomaly

Mỗi biến riêng có thể thuộc dải lịch sử, nhưng **tổ hợp hiếm**. Ví dụ sessions cao và requests thấp trong thị trường có quan hệ hai biến thường đồng biến.

Đây là lý do cần phương pháp dùng **phân phối chung** hoặc hình học đa chiều, không chỉ z-score độc lập của từng feature.

### 2.4. Collective hoặc sequence anomaly

Mỗi ngày trong một chuỗi năm ngày có thể không quá khác thường, nhưng cả chuỗi liên tục giảm tỷ lệ requests/session so với baseline. Điểm bất thường ở **hình dạng/trình tự**, không chỉ một daily vector.

Isolation Forest chạy độc lập trên từng market-day **không tự phát hiện mọi bất thường trình tự**. Có thể tạo lag/rolling features được tính từ quá khứ, dùng change-point detection hoặc mô hình chuỗi chuyên biệt. Những feature đó phải được xây **chỉ từ dữ liệu có sẵn đến thời điểm cảnh báo**.

### 2.5. Multimodal normality

Thị trường quy mô nhỏ và quy mô lớn có thể tạo **hai cụm hoạt động bình thường**. Một Gaussian đơn đỉnh có thể coi khoảng giữa hai cụm là bình thường giả hoặc đánh giá hai cụm bất hợp lý.

Có thể phân nhóm trước, chuẩn hóa theo thị trường, hoặc dùng **Gaussian mixture/mixture-of-regimes**. Nhưng càng phức tạp càng cần đủ dữ liệu và kiểm tra ổn định.

## 3. Tình huống xuyên suốt: 14 market-days, nhiều loại tín hiệu

Một thị trường cho thuê giả định ghi nhận những ngày **01–14/10/2026**, timezone **Asia/Ho_Chi_Minh**. Tất cả 14 ngày là **ngày đủ điều kiện hoạt động**; 13 ngày nguồn đã complete, còn một ngày có sự cố pipeline. Đơn vị là **một market × một ngày địa phương**.

Các biến:
- `sessions`: Số phiên truy cập đủ điều kiện, đã loại traffic bot/test theo metric contract.
- `qualified_requests`: Số yêu cầu thuê hợp lệ, dedup bằng canonical request ID.
- `payment_fail_rate`: Tỷ lệ **failed payment attempts / eligible payment attempts**, đã chốt theo nguồn payment; **không** phải số failures/request.
- `availability_ratio`: Tỷ phần listings đủ điều kiện có thể nhận yêu cầu trong snapshot/quy tắc ngày đã chốt.
- `source_status`: Health của **các nguồn liên quan** tới daily vector, độc lập với việc có events hay không.

| Ngày | Sessions | Qualified requests | Payment fail rate | Availability ratio | Source status |
| --- | ---: | ---: | ---: | ---: | --- |
| **01/10** | **900** | **90** | **2%** | **90%** | COMPLETE |
| **02/10** | **940** | **98** | **2%** | **88%** | COMPLETE |
| **03/10** | **1.000** | **100** | **3%** | **91%** | COMPLETE |
| **04/10** | **1.030** | **108** | **2%** | **89%** | COMPLETE |
| **05/10** | **1.120** | **116** | **2%** | **87%** | COMPLETE |
| **06/10** | **1.200** | **60** | **3%** | **89%** | COMPLETE |
| **07/10** | **1.100** | **113** | **24%** | **88%** | COMPLETE |
| **08/10** | **1.200** | **140** | **2%** | **89%** | COMPLETE |
| **09/10** | **980** | **Không biết** | **Không biết** | **89%** | **INCOMPLETE** |
| **10/10** | **1.200** | **118** | **2%** | **15%** | COMPLETE |
| **11/10** | **840** | **85** | **2%** | **90%** | COMPLETE |
| **12/10** | **880** | **0 đã xác minh** | **2%** | **90%** | COMPLETE |
| **13/10** | **1.160** | **120** | **2%** | **88%** | COMPLETE |
| **14/10** | **980** | **97** | **2%** | **90%** | COMPLETE |

*Lịch, số liệu và trạng thái đều là giả định học tập. Không dùng 14 ngày này làm “training sample đủ” cho mô hình mật độ hoặc Isolation Forest production; ví dụ Python sẽ tạo lịch sử baseline riêng để train/calibrate.*

### 3.1. Những ngày nên chú ý nhưng chưa được gắn nguyên nhân

**06/10:** 1.200 sessions mà chỉ 60 requests:

\[
RequestsPerSession_{06}
=
60/1200
=\boxed{5\%}.
\]

**08/10:** Cũng 1.200 sessions, nhưng có 140 requests:

\[
RequestsPerSession_{08}
=
140/1200
\approx\boxed{11{,}67\%}.
\]

Nếu các ngày tương tự thường có tỷ lệ khoảng 10%, 06/10 là **ứng viên điều tra quan hệ sessions–requests**, còn 08/10 có thể chỉ là ngày demand cao hợp lệ.

**07/10:** Payment failure rate **24%** cao so với các ngày khác (thường 2–3%). Cần xác minh provider/denominator/schema; không tự gọi “gian lận”.

**10/10:** Availability ratio **15%**, giảm mạnh so với khoảng 87–91%. Có thể do listing inventory, outage nguồn cung, hoặc nguồn availability sai.

**12/10:** Có 880 sessions nhưng **0 qualified requests đã xác minh**. Đây là một **số không thật của metric** (không phải missing), đồng thời là một **ứng viên bất thường kinh doanh**. Nếu chỉ bỏ zero khỏi dữ liệu trước khi fit, ta sẽ bỏ sót tín hiệu.

**09/10:** Mặc dù có 980 sessions và availability89%, dữ liệu requests và payment fail rate **không hoàn chỉnh**. Không được gán requests=0 để làm mô hình coi là anomaly. Đặt cờ **DATA_QUALITY_INCIDENT**, xử lý nguồn rồi mới chấm điểm business.

### 3.2. Các phép kiểm tra cơ bản

Có:
- **14** ngày calendar và eligible.
- **13** ngày có đủ feature/nguồn để chấm daily vector.
- **1** ngày INCOMPLETE là 09/10.

\[
FeatureCoverage=\frac{13}{14}\approx\boxed{92{,}86\%}.
\]

Tổng qualified requests **đã xác minh trên 13 ngày complete**:

\[
90+98+100+108+116+60+113+140+118+85+0+120+97
=\boxed{1245}.
\]

Không được gọi 1.245 là **full 14-day total**, vì 09/10 có requests chưa biết. Cũng không nên đưa ngày09 vào mô hình với `request_rate=0` khi tử số missing.

### 3.3. Đừng gán nhãn “anomaly” chỉ vì bảng này có điểm nổi bật

Bảng 14 ngày chủ yếu minh họa **feature semantics và tình huống triage**. Để biết điểm nào hiếm theo nghĩa thống kê cần **lịch sử reference**, phân khúc, độ biến thiên, tính mùa vụ và phương pháp score. Các ngày 06/07/10/12 là **giả thuyết đáng kiểm tra**, không phải ground-truth anomalies đã được chứng minh.

## 4. Thiết kế đơn vị phân tích và feature vector

Mỗi market-day hợp lệ có thể được biểu diễn bằng:

\[
x_{m,t}
=
\left(
\log(1+Sessions_{m,t}),
\frac{Requests_{m,t}}{Sessions_{m,t}},
PaymentFailRate_{m,t},
AvailabilityRatio_{m,t}
\right).
\]

Có bốn feature:
1. `log_sessions` biểu diễn **quy mô activity** nhưng giảm ảnh hưởng đuôi rất lớn.
2. `requests_per_session` biểu diễn **mối quan hệ traffic–requests**, không chỉ volume.
3. `payment_fail_rate` biểu diễn tín hiệu từ payment funnel.
4. `availability_ratio` biểu diễn mức supply có thể nhận đặt thuê.

Định nghĩa `requests_per_session` chỉ hợp lệ khi **sessions>0 và numerator/denominator cùng scope, cùng thời gian, đủ nguồn**. Nếu sessions=0, không gán ratio bằng 0/0; dùng missing/undefined cùng status. Nếu một session có thể tạo nhiều requests, ratio **không nhất thiết là conversion probability nằm trong [0,1]**; khi đó gọi là *requests per session*, không gọi là xác suất chuyển đổi.

### 4.1. Không để account/day và request/day lẫn grain

Nếu một account tạo nhiều requests hoặc một request bắn nhiều webhooks:
- Group raw events theo canonical `request_id` trước.
- Group visits thành sessions theo quy tắc đã chốt.
- Aggregate thành **market × local date** đúng timezone.
- JOIN payment và availability theo cùng market/day nhưng đúng effective snapshot của mỗi nguồn.
- Kiểm tra uniqueness; không join raw requests với raw payments khiến fanout nhân bản count.

### 4.2. Vì sao cần feature tỷ lệ thay vì chỉ số lượng?

Sessions và requests thường cùng tăng khi market lớn hoặc khi cuối tuần đông. Nếu chỉ feed hai raw counts, model có thể phát cảnh báo **mọi ngày busy** thay vì các ngày **năng suất funnel bất thường**.

Feature tỷ lệ giúp nhận diện quan hệ, nhưng không loại bỏ nhu cầu dùng **denominator**: 1/2 requests/session và 100/200 có cùng 50% nhưng độ tin cậy và tác động khác nhau. Có thể thêm count/exposure hoặc mô hình variance conditional on denominator để phân biệt signal/noise.

### 4.3. Không dùng features biết sau thời điểm cảnh báo

Nếu cảnh báo chạy cuối ngày 06/10, không thể dùng:
- Số refund sẽ xảy ra vào 20/10.
- Kết quả xác minh fraud tháng sau.
- Tổng paid conversion đã chốt sau bảy ngày, nếu còn pending.
- Một nhãn “case đã được đóng điều tra” làm feature.

Khi backtest, phải xây feature **as-of ngày model thực sự sẽ chạy**, không dùng warehouse lịch sử đã backfill bằng thông tin tương lai rồi giả như lúc ấy đã biết.

### 4.4. Chọn feature theo causal/operational story

Đặt câu hỏi:
- Nếu sessions tăng, requests kỳ vọng tăng bao nhiêu?
- Nếu payment fail rate cao, business impact là gì?
- Availability ratio thấp có thể **gây** giảm requests hay chỉ cùng bị ảnh hưởng bởi nguồn dữ liệu?
- Một feature có bị tạo từ cùng nguồn lỗi của target khác không?
- Có biến giải thích quan trọng về campaign, weekend, supply capacity và market size không?

**Một feature tốt không chỉ phân tách các điểm, mà còn có định nghĩa, nguồn, thời gian và cách điều tra rõ ràng.**

## 5. Chặn lỗi dữ liệu trước khi gọi đó là bất thường kinh doanh

Mô hình phát hiện bất thường rất nhạy với những lỗi ETL mà một bảng KPI thông thường có thể che đi:
- Ngày INCOMPLETE được gán thành zero.
- Một shard được nạp hai lần.
- Thay đổi định nghĩa session hoặc request.
- Sai timezone.
- Chuyển đơn vị phần trăm từ 0,02 sang 2.
- Conversion denominator bằng 0.
- Dữ liệu hợp đồng chưa đủ maturity.
- Trùng account ID hoặc request ID.

### 5.1. Hai lớp cảnh báo độc lập

**Data-quality alerts**:
- Mất partition, heartbeat, ingestion watermark.
- Data source late/partial.
- Cột required bị NULL.
- Giá trị ratio ngoài miền hợp lệ do chuyển đơn vị.
- Duplicate canonical IDs.
- Schema/version mismatch hoặc timezone bất nhất.

**Business/behavior anomaly alerts**:
- Qualified requests thấp bất thường **khi tracking đã complete**.
- Payment fails cao bất thường **khi source payment valid**.
- Supply availability sụt mạnh **khi inventory snapshot đáng tin**.
- Một tổ hợp sessions–requests–payment–availability rất hiếm.

Dùng model score để gợi ý kiểm tra data quality có thể hữu ích, nhưng **không được tự gộp hai lớp** và kết luận doanh nghiệp suy giảm chỉ vì ngày dữ liệu thiếu.

### 5.2. Số không thật không được tự biến thành missing

Ngày 12/10 có 0 requests và tracking complete. Không nên “làm sạch” bằng cách:
- Xóa mọi ngày requests=0.
- Forward-fill bằng requests hôm qua.
- Lấy mean một tuần để thay.
- Đánh dấu source incomplete chỉ vì “zero trông lạ”.

Đó là một quan sát hợp lệ **có thể bất thường về kinh doanh**. Cần điều tra độc lập, nhưng giữ zero trong feature để mô hình có cơ hội thấy pattern lạ.

### 5.3. Source completeness là điều kiện vào mô hình

Một quy tắc operational:

~~~text
Nếu không đủ eligibility hoặc source chưa complete:
    route -> DATA_QUALITY / NOT_SCORABLE
    không phát business anomaly score như đã biết đủ

Nếu eligible, mature, complete và features hợp lệ:
    transform với pipeline đã fit trong quá khứ
    score bằng density model và/hoặc Isolation Forest
    so ngưỡng đã chốt
    route -> REVIEW hoặc NORMAL, kèm evidence
~~~

Một ngày không có market hoạt động theo định nghĩa có thể là **STRUCTURAL_NA**, không tự là ngày requests=0 để chấm cùng ngày open. Một ngày mới quá gần chưa chốt có thể là **PENDING**, khác pipeline INCOMPLETE. Đừng ép các status khác nhau về chung giá trị 0.


## 6. Mô hình mật độ: điểm bất thường khi phân phối chung cho xác suất thấp

Một lối tiếp cận là ước lượng mật độ của **các ngày bình thường** \(\hat p(x)\), rồi sắp xếp theo:

\[
Score_{\mathrm{density}}(x)=-\log\hat p(x).
\]

Mật độ thấp dẫn tới score cao, đáng đưa vào danh sách điều tra. Nhưng **mật độ không phải xác suất của đúng một điểm liên tục** \(P(X=x)\), và score không phải xác suất có fraud/outage. Mật độ còn phụ thuộc đơn vị đo và phép biến đổi; chỉ so các scores được tạo bằng **cùng pipeline**.

### 6.1. Vì sao quan hệ nhiều biến quan trọng?

Xét hai feature sau chuẩn hóa:
- \(z_1\): sessions so với mean và standard deviation lịch sử.
- \(z_2\): qualified requests so với mean và standard deviation lịch sử.

Giả sử baseline bình thường có:
- Mean \(\mu=(0,0)\).
- Standard deviation mỗi chiều bằng 1.
- Tương quan \(\rho=0,8\), nghĩa là hai biến thường **cùng tăng**.

Khi đó covariance matrix:

\[
\Sigma=
\begin{bmatrix}1&0,8\\0,8&1\end{bmatrix}.
\]

Hai điểm:

\[
A=(2,2),\qquad B=(2,-2)
\]

đều lệch **hai standard deviations** theo trị tuyệt đối ở từng chiều. Nếu dùng Euclidean distance chuẩn hóa:

\[
z_1^2+z_2^2=8
\]

thì A và B hoàn toàn giống nhau về “mức lệch”. Nhưng khi sessions tăng, requests thường tăng; do đó **cao–cao A** có thể tương đối bình thường hơn **cao–thấp B**.

### 6.2. Khoảng cách Mahalanobis

Với mean \(\mu\) và covariance khả nghịch \(\Sigma\):

\[
D_M^2(x)=(x-\mu)^\mathsf T\Sigma^{-1}(x-\mu).
\]

Trong hai chiều standardized:

\[
D_M^2(z)
=\frac{z_1^2-2\rho z_1z_2+z_2^2}{1-\rho^2}.
\]

Vì \(1-\rho^2=0,36\):

**Điểm A:**

\[
D_M^2(A)=
\frac{4-2(0,8)(2)(2)+4}{0,36}
=\frac{1,6}{0,36}
\approx\boxed{4,44}.
\]

**Điểm B:**

\[
D_M^2(B)=
\frac{4-2(0,8)(2)(-2)+4}{0,36}
=\frac{14,4}{0,36}
=\boxed{40}.
\]

B xa cấu trúc tương quan bình thường hơn nhiều so A. Ví dụ nếu sessions mean1.000 SD100 và requests mean100 SD20:
- A ứng với **1.200 sessions, 140 requests**.
- B ứng với **1.200 sessions, 60 requests**.

Đây là **tham số baseline giả định** để giải thích hình học, không phải mean/variance đã fit từ 14 ngày ở mục 3.

### 6.3. Liên hệ với mật độ Gaussian

Nếu vector thật sự theo Gaussian đa biến:

\[
p(z)
=
\frac{1}{2\pi|\Sigma|^{1/2}}
\exp\left(-\frac{1}{2}D_M^2(z)\right).
\]

Với \(|\Sigma|=0,36\), tỷ số mật độ:

\[
\frac{p(B)}{p(A)}
=
\exp\left[-\frac{1}{2}(40-4,444\ldots)\right]
\approx\boxed{1,9\times10^{-8}}.
\]

Dưới **mô hình Gaussian giả định**, B nằm ở vùng mật độ thấp hơn A rất nhiều. Đây không phải xác suất “B là sự cố”, mà chỉ là **tính khác thường theo hình dạng phân phối tham chiếu**.

### 6.4. Chi-square threshold cần giả định đúng

Nếu \(X\sim N_p(\mu,\Sigma)\), \(\mu,\Sigma\) **đã biết** và quan sát phù hợp giả định, thì:

\[
D_M^2(X)\sim\chi^2_p.
\]

Với \(p=2\):

\[
\chi^2_{2;0,99}\approx\boxed{9,21}.
\]

A có \(D_M^2\approx4,44\) không vượt ngưỡng, B có \(D_M^2=40\) vượt ngưỡng. Nhưng nếu \(\mu,\Sigma\) **ước lượng từ mẫu**, nhất là có contamination, phân phối tham chiếu không còn chính xác theo chi-square này. Temporal dependence, market mix hoặc regime shift cũng phá assumptions. Trong thực hành, nên **hiệu chỉnh threshold trên calibration data tách khỏi training**, rồi xem false alarms/coverage thực tế.

### 6.5. Covariance suy biến và dimensionality

Nếu đưa cả `requests` và `2 * requests` vào feature vector, hai cột trùng thông tin. Covariance không khả nghịch; Mahalanobis có thể hỏng. Khi feature count lớn so sample size:
- Covariance ước lượng nhiễu.
- Determinant gần 0.
- Một số hướng gần như không có biến thiên bị phạt rất mạnh.
- Training contamination làm mean và covariance bị kéo.

Cần loại cột trùng, feature selection, shrinkage hoặc regularization, giảm chiều hay robust covariance tùy bài toán. **Không dùng nghịch đảo ma trận sai rồi tiếp tục gắn cờ hàng loạt**.

## 7. Gaussian density scoring: từ Mahalanobis sang negative log-likelihood

Với \(p\)-dimensional Gaussian:

\[
-\log p(x)
=
\frac{p}{2}\log(2\pi)
+\frac{1}{2}\log|\Sigma|
+\frac{1}{2}D_M^2(x).
\]

Khi \(\mu,\Sigma\) cố định trên cùng hệ tọa độ, ranking theo \(D_M^2\) và negative log-density tương đương. Đây là một baseline **dễ diễn giải**: “điểm này xa phân bố chuẩn hóa và quan hệ covariance bình thường”.

### 7.1. Khi giả định độc lập thì mất tín hiệu joint

Nếu đặt:

\[
\Sigma_{\mathrm{independent}}
=\begin{bmatrix}1&0\\0&1\end{bmatrix},
\]

A và B đều có \(D^2=8\), không phân biệt cao–cao với cao–thấp. Chính **covariance chéo** giúp nhận diện mối quan hệ bất thường mà từng ngưỡng đơn biến bỏ sót.

### 7.2. Cẩn trọng với Gaussian ở dữ liệu count và rate

- Requests là count không âm, thường có overdispersion.
- Payment fail rate bị chặn trong [0,1] và uncertainty phụ thuộc denominator attempts.
- Availability ratio ở [0,1] và có thể dồn sát 0 hoặc 1.
- Ngày zero thật có ý nghĩa, nhưng model Gaussian có thể gán mật độ kỳ lạ.
- Phân phối có thể nhiều đỉnh do weekday/weekend, markets và campaigns.

Gaussian trên transformed features hữu ích để **học tư duy hình học**, nhưng không tự là mô hình sinh dữ liệu đúng. Cần kiểm tra residual density, performance ngoài mẫu và feature semantics.

### 7.3. Gaussian density không phải xác suất rủi ro kinh doanh

Nếu `negative_log_likelihood=15`, không được ghi “rủi ro incident là 15%”. Muốn ước lượng \(P(\text{incident}\mid x)\) cần nhãn có căn cứ, base rate, calibration và validation trên holdout; anomaly score chỉ giúp **xếp hạng xem trước**.

## 8. Kernel Density Estimation: mật độ phi tham số

**Kernel Density Estimation (KDE)** xây mật độ từ dữ liệu training mà không bắt buộc một Gaussian toàn cục. Với \(n\) điểm \(x_i\in\mathbb R^d\), một dạng là:

\[
\hat p_h(x)=\frac{1}{nh^d}
\sum_{i=1}^n
K\left(\frac{x-x_i}{h}\right),
\]

với kernel \(K\) đã chuẩn hóa và bandwidth \(h>0\).

### 8.1. Bandwidth quyết định smoothness

- **Quá nhỏ:** Density tạo rất nhiều đỉnh, một điểm mới gần baseline vẫn bị xem hiếm.
- **Quá lớn:** Density bị làm phẳng, vùng giữa các clusters không có observations có thể nhận mật độ cao giả.
- **Phù hợp:** Chọn theo validation ở quá khứ và kiểm tra alert usefulness, không chọn theo test anomalies đã xem.

### 8.2. Khi nào KDE có ích?

KDE đáng thử khi:
- Có ít feature liên tục (ví dụ 2–5 chiều) với đủ baseline.
- Hình dạng bình thường không gần Gaussian đơn đỉnh.
- Muốn hiểu mật độ hoặc vẽ heatmap hai chiều.
- Dữ liệu đã cùng đơn vị/scale, không thiếu và đã xử lý boundaries.

### 8.3. Curse of dimensionality

Ở số chiều cao, dữ liệu thưa trong không gian lớn:
- Mỗi điểm test có thể xa mọi điểm train.
- Bandwidth nhạy với scale và số chiều.
- Cần lượng training lớn để density ổn định.
- Feature categorical one-hot có thể không phù hợp Euclidean kernel.

Không cứ thêm 100 features là phát hiện tốt hơn. Feature selection, domain ratios, dimensionality reduction và baseline theo nhóm thường quan trọng hơn tăng độ phức tạp.

## 9. Gaussian Mixture Model: nhiều chế độ vận hành bình thường

Khi dữ liệu bình thường có nhiều cụm, có thể dùng **Gaussian Mixture Model (GMM)**:

\[
p(x)
=
\sum_{k=1}^K
\pi_k\mathcal N(x;\mu_k,\Sigma_k),
\quad
\sum_k\pi_k=1,\;\pi_k\ge0.
\]

Score:

\[
Score_{\mathrm{GMM}}(x)=-\log p(x).
\]

### 9.1. Ví dụ hai regimes

- Weekday: 800 sessions, 80 requests là bình thường.
- Weekend: 1.400 sessions, 150 requests cũng bình thường.

Một Gaussian duy nhất có thể mô tả ellipse quá rộng hoặc gán điểm giữa hai cụm là bình thường dù ít xuất hiện. GMM với \(K=2\) có thể giữ hai vùng mật độ tốt hơn. Nhưng nếu weekday/weekend **biết sẵn**, mô hình conditional theo calendar có thể đơn giản và dễ giải thích hơn.

### 9.2. GMM components không phải loại bất thường

Một GMM có \(K=2\) **không có nghĩa** component 1 là normal, component 2 là fraud. Unsupervised mixture phân chia **cấu trúc xác suất**, không gán nguyên nhân. Nếu incidents quá phổ biến trong training, model có thể học riêng một component cho chúng và coi chúng **không còn low-density**.

### 9.3. Ưu điểm

- Biểu diễn nhiều vùng hoạt động bình thường.
- Xét covariance giữa các features.
- Có log-likelihood rõ để score.
- Có thể xem component responsibilities cho diagnostic.

### 9.4. Hạn chế

- Chọn \(K\) phải dựa vào training/validation và lý do business.
- Fit có thể phụ thuộc initialization/local optimum.
- Full covariance dễ suy biến khi component ít observations.
- Nhạy contamination và feature scale.
- Cần regularization, đủ samples và kiểm tra nhiều giai đoạn.

Với ví dụ Python, sử dụng **GMM một thành phần full covariance** như Gaussian-density baseline có thể kiểm tra cùng features với Isolation Forest. Có thể thử thêm \(K>1\) trong một validation protocol riêng nếu dữ liệu thực sự đa chế độ.

## 10. Isolation Forest: điểm hiếm thường cô lập nhanh hơn

**Isolation Forest** xây nhiều **isolation trees**. Mỗi tree lặp:
1. Chọn ngẫu nhiên một feature trong tập được phép.
2. Chọn ngẫu nhiên ngưỡng chia trong phạm vi giá trị tại node.
3. Chia observations thành hai nhánh.
4. Lặp đến khi cô lập điểm hoặc đạt giới hạn cây.

Một điểm nằm ngoài vùng đông thường bị cô lập với **đường đi ngắn** qua nhiều trees. Không cần ước lượng Gaussian density hoặc đảo covariance matrix.

### 10.1. Path length và anomaly score

Gọi \(h(x)\) là độ dài đường đi cô lập \(x\) trong tree và \(\mathbb E[h(x)]\) là trung bình trên nhiều trees. Một công thức chuẩn hóa mang tính giải thích:

\[
s(x,n)
=
2^{-\frac{\mathbb E[h(x)]}{c(n)}},
\]

với:

\[
c(n)
=
2H_{n-1}-\frac{2(n-1)}{n}
\quad(n>2),
\]

và \(H_m=\sum_{j=1}^m1/j\), \(c(1)=0\), \(c(2)=1\).

- Path length **ngắn** → \(s\) gần 1 hơn → dễ là anomaly.
- Path length **dài** → \(s\) nhỏ hơn → thường gần nhóm đông.

Đây là công thức lý thuyết minh họa; từng thư viện có thể **định nghĩa/dấu của điểm score khác**.

### 10.2. Các tham số quan trọng

| Tham số | Tác dụng | Lưu ý |
| --- | --- | --- |
| `n_estimators` | Số cây | Nhiều cây thường giảm dao động nhưng tốn tính toán |
| `max_samples` | Số mẫu xây mỗi cây | Subsampling ảnh hưởng độ sâu, đặc biệt dữ liệu nhiều cụm |
| `max_features` | Số features cho mỗi cây | Có thể bỏ sót tổ hợp nếu feature selection không phù hợp |
| `bootstrap` | Chọn sample có/không hoàn lại | Thay đổi phân phối training các cây |
| `random_state` | Tái lập ngẫu nhiên | Nên cố định cho ví dụ và experiment |
| `contamination` | Ảnh hưởng ngưỡng/offset của predict | **Không tự bằng tỷ lệ incident thật** |

### 10.3. Chiều score trong scikit-learn

Với `sklearn.ensemble.IsolationForest`:
- `score_samples(X)`: thường **thấp hơn** với điểm bất thường.
- `decision_function(X)`: khoảng cách với offset/threshold của model; âm theo convention được coi outlier.
- `predict(X)`: -1 cho outlier, +1 cho inlier theo threshold hiện tại.

Trong phần Python, dùng:

\[
Score_{IF}(x)
=
-\texttt{model.score\_samples}(x)
\]

để **số lớn hơn = đáng nghi hơn**, thống nhất với `Score_GMM=-score_samples`. Sau đó ngưỡng cảnh báo được lấy từ **calibration set riêng**; không dùng `predict` mặc định để tự khẳng định tỷ lệ lỗi thật.

### 10.4. Điểm mạnh

- Không cần giả định phân phối Gaussian.
- Thường hiệu quả tính toán với numeric tabular features và tập dữ liệu khá lớn.
- Khai thác các điểm dễ bị cô lập do một hoặc nhiều chiều.
- Dễ dựng ranking mà không cần nhãn ban đầu.
- Kết hợp tốt với business impact score để ưu tiên review.

### 10.5. Giới hạn

- Split thường **song song trục**, có thể yếu với **joint correlation anomaly** nằm trong dải bình thường của mọi feature.
- Context quan trọng: weekend, market size, campaigns, seasonal trends.
- Feature engineering/encoding có thể thay geometry.
- Rare legitimate segments bị coi bất thường.
- Training quá nhiều incidents có thể làm anomalies không còn hiếm.
- Score không phải xác suất gian lận/sự cố.
- Không tự biết vì sao một điểm được flag; phải giải thích bằng peer comparison và diagnostics.

Isolation Forest mạnh khi feature space tạo được sự cô lập đáng tin; **mối quan hệ ẩn giữa các biến vẫn cần biểu diễn tốt**.

## 11. Chọn phương pháp nào cho dữ liệu nhiều biến?

| Khía cạnh | **Gaussian/Mahalanobis** | **KDE / GMM** | **Isolation Forest** |
| --- | --- | --- | --- |
| Ý tưởng | Distance/density theo covariance | Ước lượng mật độ linh hoạt hơn | Isolate bằng random splits |
| Assumptions | Một phân phối hình ellipse | KDE cần bandwidth; GMM cần \(K\) | Không cần parametric density |
| Joint correlation anomaly | **Mạnh** khi covariance phù hợp | **Có thể mạnh** | Có thể yếu với pattern chéo tinh tế |
| Normal multi-regimes | Một Gaussian thường kém | GMM có lợi thế | Cần context/feature engineering |
| Số chiều lớn | Covariance dễ bất ổn | KDE bị curse; GMM nhiều parameters | Thường thực tế hơn, vẫn cần feature selection |
| Categorical features | Cần encoding/thống kê hỗn hợp | Cơ bản không tự hỗ trợ | Cần encoding, one-hot có thể méo distance |
| Score | \(D_M^2\), \(-\log p\) | \(-\log\hat p\) | Path-based score |
| Threshold | Model-based nếu assumptions đúng, hoặc calibration | Calibration | Calibration hoặc offset/predict |
| Giải thích | Residual/covariance rõ | Density/component/peer points | Cần điều tra feature/peer context |
| Risk | Contamination/normal assumption | Bandwidth/K, high-dimensional sparsity | Axis-aligned geometry, context blindspots |

### 11.1. Không dùng mô hình phức tạp để che một business rule rõ

Payment failure rate tăng từ 2% lên 24%, khi sample size đủ lớn, có thể phát hiện bằng **guardrail rule** đơn giản. Dùng iForest/GMM có ý nghĩa hơn khi cần **sắp xếp nhiều tín hiệu** và nhận ra những quan hệ mà một ngưỡng đơn biến bỏ sót.

### 11.2. Mô hình bất đồng là tín hiệu để điều tra

- Gaussian-density flag nhưng iForest không: có thể là joint relationship chéo bất thường.
- iForest flag nhưng Gaussian-density không: có thể do vùng hiếm không được ellipse đơn đỉnh mô tả tốt.
- Cả hai flag: có thêm lý do để review, nhưng **chưa chứng minh incident**.
- Cả hai không flag: một sự cố nhỏ nhưng gây tổn thất lớn vẫn có thể bị bỏ qua nếu features không chứa tín hiệu.

Không tự chọn model nào cho câu chuyện đẹp hơn sau khi nhìn outcome. Nếu có nhãn, hãy so models trên **cùng tập holdout**.


## 12. Chuẩn hóa feature và chọn nhóm tham chiếu

Các feature trong ví dụ có miền rất khác nhau: sessions khoảng 1.000, requests/session khoảng 0,10, payment fail rate khoảng 0,02, availability ratio khoảng 0,90. Cách tạo feature có thể ảnh hưởng mô hình **nhiều hơn** lựa chọn thuật toán.

### 12.1. Transformations và scale

- `log1p(sessions)` giảm ảnh hưởng của ngày traffic cực cao.
- `requests / sessions` thể hiện quan hệ traffic–requests, nếu hai nguồn đã hoàn chỉnh và denominator dương.
- `StandardScaler` tính mean/SD từ **training only**, rồi dùng cùng scaler để transform calibration/test.
- `RobustScaler` hoặc median/MAD có thể phù hợp khi baseline lệch, nhiều outliers.
- Bounded clipping hoặc quantile transforms cần được versioned và backtest; không tự xóa các extreme values mà ta đang muốn phát hiện.

Scale đặc biệt quan trọng với covariance/KDE/GMM. Isolation Forest dùng random splits theo từng trục nên không chịu ảnh hưởng cùng kiểu Euclidean, nhưng **feature transformations, categorical encoding và missingness** vẫn thay geometry/ranking.

### 12.2. Redundancy và covariance

Nếu features cùng chứa `sessions`, `requests`, `requests/sessions`, sẽ có quan hệ gần xác định. Thêm cả ba có thể giúp mô hình biết exposure, nhưng cũng gây redundancy và covariance kém điều kiện. Cần kiểm tra correlation, feature importance, domain logic và nhu cầu tương thích với thuật toán.

### 12.3. Rate không có ý nghĩa khi denominator 0

Với payment failure:

\[
FailRate=\frac{FailedAttempts}{EligiblePaymentAttempts}.
\]

- Nếu 100 attempts, 0 fail và source complete → **0% thật**.
- Nếu attempts=0, không có fail → **0/0 không xác định**, không gán 0%.
- Nếu source payment incomplete → **UNKNOWN**, không điền 0.
- Nếu 1/2 fail thì rate50% nhưng khác hẳn 500/1000 về độ tin cậy và impact.

Cân nhắc thêm count denominator, uncertainty-aware rate, smoothing với assumptions rõ và cờ `LOW_EXPOSURE`.

### 12.4. Categorical features và group identity

Market ID, provider, device type và plan là categories, không phải số có thứ tự. Không mã hóa `market_a=1, market_b=2, market_c=3` rồi coi khoảng cách các mã có ý nghĩa.

Có thể one-hot với chính sách unknown category, tạo baseline theo nhóm, hoặc dùng residual deviations sau khi điều chỉnh weekday/market. Rare but legitimate market có thể bị flag nhiều nếu global model không có đủ dữ liệu tương tự; cần báo alert burden theo nhóm và điều tra tính công bằng.

### 12.5. Standardize theo bối cảnh có sẵn ở scoring time

Thị trường 100 sessions/ngày và 20.000 sessions/ngày có baseline khác nhau. Một global model dùng raw volume có thể coi thị trường nhỏ “hiếm” chỉ vì scale. Một lựa chọn:
1. Chốt market/weekday/campaign context **được biết tại lúc chấm**.
2. Tính expected baseline từ lịch sử đã mature.
3. Dùng residual/ratio so với context.
4. Dùng model chung trên residual features hoặc model theo market nếu đủ dữ liệu.
5. Giữ so sánh về impact tuyệt đối bên cạnh score.

Không fit scaler theo trung bình của **cả train lẫn evaluation tương lai** rồi gọi kết quả là backtest ngoài mẫu.

## 13. Anomaly score khác ngưỡng phát cảnh báo

Cả Gaussian density lẫn iForest có thể cho một **điểm ranking**. Để vận hành cần thêm ngưỡng, reviewer capacity và cost. Một điểm top 1% chưa chắc gây thiệt hại; một incident có ảnh hưởng lớn vẫn có thể không top nếu features chưa đủ.

### 13.1. Calibration threshold trên quá khứ

Giả sử đã fit model trên training baseline. Lấy một **calibration period riêng**, chấm các scores \(s_i\) theo quy ước **cao hơn = khác thường hơn**. Với ngân sách cảnh báo kỳ vọng khoảng 5% trong điều kiện phân phối tương tự:

\[
T=\widehat Q_{0,95}(s_1,\ldots,s_n).
\]

Quy tắc:

\[
Alert(x)=\mathbf 1\{Score(x)>T\}.
\]

Ở đây **score đúng bằng T không bị flag**, theo quy ước dấu lớn nghiêm ngặt. Khi ties hoặc làm tròn, dùng raw scores và ghi rõ equality rule.

Threshold quantile 95% **không** có nghĩa điểm được flag có 95% xác suất incident, cũng **không bảo đảm** false-positive rate5% khi calibration có anomalies, labels thiếu hoặc time series drift. Nó là chính sách xếp hạng/alert volume cần kiểm chứng.

### 13.2. Contamination không phải nhãn rủi ro đã biết

`IsolationForest(contamination=0.05)` có thể chọn offset để một tỷ phần training scores bị gọi outliers theo `predict`, nhưng không chứng minh đúng 5% vận hành có sự cố. Bài Python sẽ dùng `contamination="auto"` và **calibration threshold riêng**, không tự gọi `predict=-1` là confirmed incident.

### 13.3. Top-k và alert budget

Nếu đội vận hành review được 5 alerts/ngày:
- Có thể lấy top 5 scores **trong các điểm đủ chất lượng**.
- Kết hợp ngưỡng tuyệt đối để tránh flag cả ngày bình thường chỉ vì luôn lấy top 5.
- Dedupe nhiều market-days của cùng incident.
- Có fast-path cho guardrail critical (ví dụ gateway outage đã được xác nhận).
- Ưu tiên theo estimated impact, confidence của source và khả năng can thiệp.

Không chọn threshold sau khi xem test rồi chấm lại chính test để chứng minh precision cao.

### 13.4. Threshold theo segment

Global threshold có thể tạo false-alert burden cao ở market nhỏ hoặc mới launch. Group-specific threshold có thể hữu ích nếu có đủ calibration samples, nhưng không nên chỉnh để làm đẹp phân bố cảnh báo. Cần quyết định ưu tiên **equal alert burden, equal detection opportunity hay expected impact** và báo kết quả theo market/weekday/volume.

## 14. Đánh giá khi nhãn bất thường không đầy đủ

### 14.1. Với ground-truth labels đáng tin

Các metrics có thể gồm:
- **Precision**: Trong alerts, tỷ lệ incident được xác nhận.
- **Recall**: Trong incidents thật, tỷ lệ được model phát hiện.
- **Precision@k**: Bao nhiêu incidents trong top k điểm review.
- **PR-AUC / Average Precision**: Hữu ích khi incidents hiếm, nếu nhãn đủ và sample đại diện.
- **False alerts trên 1.000 market-days**: Chi phí review.
- **Detection delay**: Model báo trước/chậm bao lâu.
- **Business utility**: Lợi ích phát hiện trừ chi phí miss và review.

**Accuracy cao không bảo đảm phát hiện tốt.** Nếu chỉ 0,1% days có incidents, model luôn báo normal vẫn có accuracy99,9% nhưng recall0.

### 14.2. Nếu chỉ alerts được điều tra

Giả sử 100 alerts được review, 70 confirmed incidents. 70/100=70% là **review yield trong nhóm được chọn**, không tự là precision/recall của toàn hệ thống nếu:
- Chỉ những alerts severity cao được review.
- Reviewers bỏ qua market nhỏ.
- Incidents ngoài alerts không được audit.
- Một số cases còn UNKNOWN.
- Label timing chưa đủ chín.

Lưu nhãn `CONFIRMED_INCIDENT`, `CONFIRMED_BENIGN`, `UNKNOWN`, `DUPLICATE` và review policy; cân nhắc random audit một mẫu non-alert nếu muốn ước lượng missed incidents. Không gán unreviewed normal.

### 14.3. Synthetic injections chỉ là stress test

Nếu ta giả lập một ngày payment fail24% hoặc availability15%:
- Model phát hiện ngày đó chứng minh nó nhạy với **kịch bản injection cụ thể**.
- Không chứng minh recall trên mọi incidents thật.
- Không được tính precision với giả định mọi ngày không inject đều benign; có thể còn anomalies tự nhiên.
- Một injection cực rõ thường dễ hơn anomalies production tinh tế.

Dùng injections để kiểm tra pipeline và logic; đánh giá operational value vẫn cần nhãn/impact thực.

### 14.4. Kết nối metrics với năng lực xử lý

Một mô hình PR-AUC cao nhưng gửi 300 alerts mỗi ngày khi team chỉ xử lý được 5 có thể kém hữu ích. So sánh thêm:
- Precision@5 trên cùng holdout và review rule.
- Tỷ lệ alert trùng vụ việc.
- Thời gian review.
- Severity captured.
- Mức tổn thất tránh được (nếu có đối chứng/assumptions).
- Độ trễ phát hiện.
- Tỷ lệ coverage nguồn.

Với ví dụ 14 ngày, **13/14=92,86% feature completeness** khác hoàn toàn **recall/precision của mô hình**. Chưa có verified incident labels thì không tuyên bố độ chính xác dự đoán.

## 15. Chia theo thời gian để tránh leakage

Một phương án dùng trong ví dụ Python, **tách khỏi 14 market-days đánh giá**:
- **Train:** 01/05–29/07/2026, **90 ngày**.
- **Calibration:** 30/07–30/09/2026, **63 ngày**.
- **Evaluation:** 01–14/10/2026, **14 ngày**, chỉ 13 ngày có feature complete.

Các ngày train/calibration được sinh bằng dữ liệu giả định và coi là baseline bình thường có nguồn tốt. Đây là bài thực hành về **thứ tự thời gian**, không đủ để khẳng định train distribution đại diện toàn bộ mùa vụ thật.

### 15.1. Quy trình fit–calibrate–evaluate

1. Chốt metric contract, market/day granularity, timezone và pipeline-health sources.
2. Fit feature transform/scaler **chỉ trên train**.
3. Fit density/GMM và iForest **chỉ trên train**.
4. Chấm calibration với model và scaler đã khóa.
5. Chốt từng threshold từ calibration theo alert budget.
6. Chấm những market-days evaluation có source complete; báo UNKNOWN days riêng.
7. Gửi review candidates, không gán nguyên nhân tự động.
8. Khi có nhãn, đánh giá utility/PR/false alerts trên held-out cases.
9. Nếu sửa mô hình/threshold, đánh giá lại trên **future untouched holdout**, không tự chấm cùng test đã xem.

### 15.2. Rolling features chỉ từ quá khứ hợp lệ

Nếu tạo “độ lệch so baseline 28 ngày gần nhất” để score ngày 06/10, expected baseline phải dùng dữ liệu trước ngày 06/10 và đúng `data_as_of`. Nếu anomaly detection chạy **sau khi ngày 06 chốt**, actual features của 06 được phép dùng để score ngày ấy; nhưng không dùng ngày 07–14/10 để xây kỳ vọng ngày 06.

Một rolling mean chứa ngày test tương lai sẽ làm baseline dịch, giảm anomaly score và tạo leakage. Với anomaly streaming theo giờ, phải normalize theo thời gian đã trôi qua thay vì so partial day với full-day.

### 15.3. Contamination và baseline drift

Nếu lỗi payment kéo dài một tháng và toàn bộ thời gian đó đi vào train như normal, model có thể dần coi lỗi là bình thường. Cần:
- Incident review và quarantine confirmed data errors.
- Training data policy rõ cho genuine business incidents.
- Drift monitoring theo feature/source/calendar.
- Retraining có change log/version.
- Không tự loại mọi outlier vì nhiều rare legitimate cases chứa signal cần nhận diện.
- Giữ một benchmark thời kỳ ổn định để so model mới.

### 15.4. Dependency và temporal split

Market-days liên tiếp phụ thuộc lẫn nhau; train/calibration/test shuffle ngẫu nhiên có thể gây leakage qua chung incidents/campaign. Với window features, overlap hoặc target finality lag, cần đủ gap/embargo và đánh giá rolling-time khi phù hợp. Random seed cố định chỉ đảm bảo kết quả mô phỏng tái lập, **không** chữa temporal dependency.

## 16. Hồ sơ điều tra cần nhiều hơn anomaly score

Một alert nên chứa **metric version, unit, time, source completeness, baseline context, score, threshold và gợi ý kiểm chứng**.

### 16.1. Mẫu hồ sơ ngày 06/10

~~~text
ALERT_ID: synthetic-market-2026-10-06
DATE/TZ: 2026-10-06, Asia/Ho_Chi_Minh
GRAIN: market x local day
STATUS: REVIEW_CANDIDATE (not confirmed)
DATA SOURCE: COMPLETE
MODEL: frozen density model / Isolation Forest
SCORE: to be computed, not pre-assumed
CALIBRATION: historical versioned threshold

FEATURES:
  sessions                 1200
  qualified_requests        60
  requests_per_session      5.0%
  payment_fail_rate         3.0%
  availability_ratio       89.0%

PEER EXAMPLE:
  Oct 08: 1200 sessions, 140 requests, 11.67%

INVESTIGATION:
  collector / request partition / dedup
  UI funnel changes and release log
  traffic channel mix, campaign schedule
  listing supply and payment provider
  same market and weekday peer baseline

CASE RESOLUTION:
  CONFIRMED_DATA_QUALITY / CONFIRMED_BUSINESS_ISSUE /
  EXPECTED_CHANGE / BENIGN_OUTLIER / STILL_UNKNOWN
~~~

Mẫu trên **không tự khẳng định** score 06/10 đã vượt threshold trước khi chạy model. Nó chỉ chỉ ra nguồn dữ liệu và câu hỏi nên kiểm tra.

### 16.2. Statistical score khác impact

Một ngày có 3 sessions và tỷ lệ failure cực lớn có thể rất lạ nhưng ít ảnh hưởng. Ngày 10.000 payment attempts với failure từ2% lên8% có thể đáng ưu tiên hơn. Có thể phối hợp:
- **Unusualness score/rank**.
- **Business impact** dựa trên denominator, loss estimate và SLA.
- **Data confidence** và severity.
- **Actionability**, ownership và khả năng xử lý.

Không đưa future-confirmed loss vào scoring feature khi đánh giá một alert được phát hành trước khi loss ấy biết; nếu dùng impact hậu kiểm, gắn nhãn rõ.

### 16.3. Quy trình triage

1. Xác minh source/status và as-of.
2. So đúng peer group và mùa vụ.
3. Đối soát numerator/denominator/canonical ID.
4. Tìm release, promotion, provider incident, inventory changes.
5. Phân loại data-quality vs business vs expected context.
6. Ước lượng tác động và biện pháp xử lý.
7. Ghi nhãn cùng bằng chứng/owner, còn UNKNOWN nếu chưa đủ.
8. Đưa kết quả review vào monitoring và evaluation phù hợp với selection bias.

### 16.4. Không tự phạt khách từ score unsupervised

Nếu alert liên quan account, score chỉ là **tín hiệu hỗ trợ review**, không phải bằng chứng để tự động khóa, tố cáo hoặc xử phạt. Cần privacy safeguards, kiểm soát truy cập, logs audit, con người xác minh và chính sách rõ cho hành động có hậu quả.

### 16.5. Một cảnh báo tốt không nhất thiết cần model đồng thuận

Nếu density flag nhưng iForest không, hoặc ngược lại, cần tìm hiểu:
- Joint relationship.
- Một feature có thể do lỗi đơn vị.
- Bình thường nhưng thuộc segment hiếm.
- Một yếu tố bối cảnh chưa đưa vào feature.
- Một model fit sai regime.

Hai model đồng ý **tăng lý do để review**, không tự xác nhận sự cố. Hai model cùng bỏ sót không chứng minh không có business harm; có thể features không chứa signal.


## 17. SQL PostgreSQL tự chứa: kiểm tra nguồn rồi trích feature

SQL dưới đây dùng dữ liệu **giả định trong `VALUES`**, không cần kết nối nguồn thật. Nó xác minh ngày đủ điều kiện để chấm và tính `requests_per_session` chỉ khi source COMPLETE. Cột `diagnostic_rule` là **quy tắc triage đơn giản**, không phải điểm Isolation Forest.

~~~sql
-- PostgreSQL. Synthetic market-day fixture.
-- Ratios store 0..1, not 0..100.
WITH daily(
  local_date, sessions, qualified_requests,
  payment_fail_rate, availability_ratio, source_status
) AS (
  VALUES
  (DATE '2026-10-01', 900, 90, 0.02::numeric,0.90::numeric,'COMPLETE'),
  (DATE '2026-10-02', 940, 98, 0.02::numeric,0.88::numeric,'COMPLETE'),
  (DATE '2026-10-03',1000,100, 0.03::numeric,0.91::numeric,'COMPLETE'),
  (DATE '2026-10-04',1030,108, 0.02::numeric,0.89::numeric,'COMPLETE'),
  (DATE '2026-10-05',1120,116, 0.02::numeric,0.87::numeric,'COMPLETE'),
  (DATE '2026-10-06',1200, 60, 0.03::numeric,0.89::numeric,'COMPLETE'),
  (DATE '2026-10-07',1100,113, 0.24::numeric,0.88::numeric,'COMPLETE'),
  (DATE '2026-10-08',1200,140, 0.02::numeric,0.89::numeric,'COMPLETE'),
  (DATE '2026-10-09', 980,NULL::integer,
    NULL::numeric,0.89::numeric,'INCOMPLETE'),
  (DATE '2026-10-10',1200,118, 0.02::numeric,0.15::numeric,'COMPLETE'),
  (DATE '2026-10-11', 840, 85, 0.02::numeric,0.90::numeric,'COMPLETE'),
  (DATE '2026-10-12', 880,  0, 0.02::numeric,0.90::numeric,'COMPLETE'),
  (DATE '2026-10-13',1160,120, 0.02::numeric,0.88::numeric,'COMPLETE'),
  (DATE '2026-10-14', 980, 97, 0.02::numeric,0.90::numeric,'COMPLETE')
),
quality AS (
  SELECT *,
    CASE
      WHEN source_status <> 'COMPLETE' THEN 'NOT_SCORABLE'
      WHEN sessions IS NULL OR sessions <= 0 THEN 'NOT_SCORABLE'
      WHEN qualified_requests IS NULL
        OR qualified_requests < 0 THEN 'NOT_SCORABLE'
      WHEN payment_fail_rate IS NULL
        OR payment_fail_rate NOT BETWEEN 0 AND 1
        THEN 'NOT_SCORABLE'
      WHEN availability_ratio IS NULL
        OR availability_ratio NOT BETWEEN 0 AND 1
        THEN 'NOT_SCORABLE'
      ELSE 'SCORABLE'
    END AS qa_status
  FROM daily
),
features AS (
  SELECT *,
    CASE WHEN qa_status='SCORABLE' THEN
       ROUND(qualified_requests::numeric / NULLIF(sessions,0),4)
       ELSE NULL::numeric
    END AS requests_per_session,
    CASE
      WHEN qa_status <> 'SCORABLE' THEN 'DATA_QUALITY'
      WHEN qualified_requests=0 THEN 'REVIEW_VERIFIED_ZERO'
      WHEN payment_fail_rate>=0.15 THEN 'REVIEW_PAYMENT_FAILURE'
      WHEN availability_ratio<0.50 THEN 'REVIEW_AVAILABILITY'
      WHEN qualified_requests::numeric / sessions < 0.06
        THEN 'REVIEW_LOW_REQUEST_YIELD'
      ELSE 'NO_RULE_FLAG'
    END AS diagnostic_rule
  FROM quality
)
SELECT local_date, sessions, qualified_requests,
       payment_fail_rate, availability_ratio,
       qa_status, requests_per_session, diagnostic_rule
FROM features
ORDER BY local_date;
~~~

**Các kết quả cần đối chiếu:**

| Ngày | QA status | Requests/session | Diagnostic rule |
| --- | --- | ---: | --- |
| 06/10 | SCORABLE | **0,0500** | REVIEW_LOW_REQUEST_YIELD |
| 07/10 | SCORABLE | **0,1027** | REVIEW_PAYMENT_FAILURE |
| 08/10 | SCORABLE | **0,1167** | NO_RULE_FLAG |
| 09/10 | **NOT_SCORABLE** | **NULL** | **DATA_QUALITY** |
| 10/10 | SCORABLE | **0,0983** | REVIEW_AVAILABILITY |
| 12/10 | SCORABLE | **0,0000** | REVIEW_VERIFIED_ZERO |

### 17.1. Tóm tắt đầy đủ và không đầy đủ

Giữ nguyên các CTE đến `features` rồi thay SELECT cuối bằng:

~~~sql
SELECT
  COUNT(*) AS eligible_days,
  COUNT(*) FILTER (WHERE qa_status='SCORABLE')
    AS scorable_days,
  COUNT(*) FILTER (WHERE qa_status='NOT_SCORABLE')
    AS unscorable_days,
  SUM(qualified_requests) FILTER (WHERE qa_status='SCORABLE')
    AS known_request_count,
  ROUND(
    100.0 * COUNT(*) FILTER (WHERE qa_status='SCORABLE')
    / NULLIF(COUNT(*),0), 2
  ) AS feature_coverage_pct,
  COUNT(*) FILTER (WHERE diagnostic_rule LIKE 'REVIEW_%')
    AS rule_review_candidates
FROM features;
~~~

Kết quả dự kiến: **14 eligible days**, **13 scorable**, **1 unscorable**, **1.245 requests trên ngày complete**, coverage **92,86%**, **4 review candidates theo rule** (06,07,10,12/10). Không được gọi bốn ngày ấy là **bốn incidents thật**, và không gọi 1.245 là tổng đầy đủ cả 14 ngày vì 09/10 chưa biết số requests.

### 17.2. Sai lầm gán thiếu dữ liệu thành zero

~~~sql
-- SAI nếu source incomplete được COALESCE thành 0:
SELECT local_date,
       COALESCE(qualified_requests,0) AS model_count
FROM daily;
~~~

Nó tạo `model_count=0` giả cho 09/10, dễ khiến model xếp ngày lỗi pipeline như một business anomaly. Đúng là cần calendar/health/maturity từ nguồn độc lập, rồi mới quyết định có thể gán zero. 12/10 có **zero thật đã được xác minh**, nên không xóa.

### 17.3. Trước khi đưa feature ra mô hình

Trong production phải:
- Chốt một row duy nhất cho mỗi market×local date.
- Dedup request IDs trước khi aggregate; không JOIN raw payments nhân bản request rows.
- Kiểm tra denominator sessions, payment attempts và eligible listings.
- Tách missing, closed và pending theo nguồn phù hợp.
- Kiểm tra ingestion watermark/shards và source as-of.
- Lưu quality status, feature version, metric owners.
- Fit scaler trên **train only**, không phải mọi row trong warehouse.

## 18. Python: Gaussian-density baseline và Isolation Forest

Ví dụ dùng `numpy`, `pandas`, `scikit-learn`. Phần baseline giả lập được tạo **tự chứa**, không truy cập dữ liệu thật. Mục đích là minh họa fit một Gaussian full-covariance qua `GaussianMixture(n_components=1)` và một `IsolationForest` trên **cùng features**, chọn threshold từ **calibration kỳ trước**, rồi chấm 13 ngày đủ dữ liệu của tháng 10.

**Không có nhãn incident đã xác minh**, nên code **không tính precision/recall** và **không hứa trước những ngày nào chắc chắn vượt threshold**.

~~~python
import math
import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler
from sklearn.ensemble import IsolationForest
from sklearn.mixture import GaussianMixture

# 1. Historical normal-like synthetic baseline:
# 2026-05-01 ... 2026-09-30 = 153 days.
rng = np.random.default_rng(20261215)
dates = pd.date_range("2026-05-01", periods=153, freq="D")
weekend = (dates.dayofweek >= 5).astype(float)
sessions = np.maximum(
    100, np.rint(rng.normal(950+180*weekend, 85, 153))
).astype(int)
latent_rate = np.clip(
    rng.normal(0.105,0.008,153), 0.02, 0.25
)
requests = rng.binomial(sessions,latent_rate)
fail = np.clip(rng.normal(0.023,0.006,153),0.001,0.20)
avail = np.clip(rng.normal(0.89,0.025,153),0.65,1.00)

baseline = pd.DataFrame({
    "local_date":dates,
    "sessions":sessions,
    "qualified_requests":requests,
    "payment_fail_rate":fail,
    "availability_ratio":avail,
    "source_status":"COMPLETE"
})

# 2. October market-day fixture.
october = pd.DataFrame({
    "local_date":pd.date_range("2026-10-01",periods=14,freq="D"),
    "sessions":[900,940,1000,1030,1120,1200,1100,
                1200,980,1200,840,880,1160,980],
    "qualified_requests":[90,98,100,108,116,60,113,
                          140,np.nan,118,85,0,120,97],
    "payment_fail_rate":[.02,.02,.03,.02,.02,.03,.24,
                         .02,np.nan,.02,.02,.02,.02,.02],
    "availability_ratio":[.90,.88,.91,.89,.87,.89,.88,
                          .89,.89,.15,.90,.90,.88,.90],
    "source_status":(["COMPLETE"]*8+["INCOMPLETE"]
                     +["COMPLETE"]*5)
})

# 3. Shared feature definition; no fit on evaluation.
def make_features(frame):
    x = frame.copy()
    x["log_sessions"] = np.log1p(x["sessions"])
    x["requests_per_session"] = x["qualified_requests"].div(
        x["sessions"].where(x["sessions"] > 0)
    )
    return x

cols = ["log_sessions","requests_per_session",
        "payment_fail_rate","availability_ratio"]

baseline = make_features(baseline)
october = make_features(october)
train = baseline.iloc[:90].copy()  # through 2026-07-29
cal = baseline.iloc[90:].copy()    # through 2026-09-30

assert len(train)==90 and len(cal)==63
assert train["local_date"].max() < cal["local_date"].min()
assert cal["local_date"].max() < october["local_date"].min()
assert np.isfinite(train[cols].to_numpy()).all()
assert np.isfinite(cal[cols].to_numpy()).all()

# 4. A business row requires all relevant sources complete.
october["scorable"] = (
    october["source_status"].eq("COMPLETE")
    & october["sessions"].gt(0)
    & october["qualified_requests"].notna()
    & october["qualified_requests"].ge(0)
    & october["payment_fail_rate"].between(0,1)
    & october["availability_ratio"].between(0,1)
)
assert int(october["scorable"].sum()) == 13
assert not bool(october.loc[8,"scorable"])
assert math.isclose(
    october.loc[october["scorable"],"qualified_requests"].sum(),
    1245.0
)

# 5. Fit SCALER and both MODELS only on TRAIN.
scaler = StandardScaler()
x_train = scaler.fit_transform(train[cols])
x_cal = scaler.transform(cal[cols])

isoforest = IsolationForest(
    n_estimators=300,
    max_samples="auto",
    contamination="auto",
    random_state=42,
)
isoforest.fit(x_train)

density = GaussianMixture(
    n_components=1,
    covariance_type="full",
    reg_covar=1e-3,
    n_init=3,
    random_state=42,
)
density.fit(x_train)

# Model score direction convention:
# HIGHER means more anomalous for both.
if_cal_scores = -isoforest.score_samples(x_cal)
gauss_cal_scores = -density.score_samples(x_cal)

assert np.isfinite(if_cal_scores).all()
assert np.isfinite(gauss_cal_scores).all()

# 6. Calibrate each score separately on PAST days.
# Quantile95 is an alert-budget rule, not FPR guarantee.
if_threshold = float(np.quantile(if_cal_scores,0.95))
gauss_threshold = float(np.quantile(gauss_cal_scores,0.95))

# 7. Score only October business-SCORABLE rows.
valid_idx = october.index[october["scorable"]]
x_eval = scaler.transform(october.loc[valid_idx,cols])
october["iforest_score"] = np.nan
october["gaussian_score"] = np.nan

october.loc[valid_idx,"iforest_score"] = (
    -isoforest.score_samples(x_eval)
)
october.loc[valid_idx,"gaussian_score"] = (
    -density.score_samples(x_eval)
)

# Strict > threshold, so equal-score ties are not alerts.
october["iforest_alert"] = (
    october["scorable"]
    & october["iforest_score"].gt(if_threshold)
)
october["gaussian_alert"] = (
    october["scorable"]
    & october["gaussian_score"].gt(gauss_threshold)
)
october["data_route"] = np.where(
    october["scorable"],"BUSINESS_SCORABLE","DATA_QUALITY"
)

print("IF threshold:",if_threshold)
print("Gaussian threshold:",gauss_threshold)
print("Scorable October days:",
      int(october["scorable"].sum()))

display_cols = [
    "local_date","data_route","sessions",
    "qualified_requests","requests_per_session",
    "payment_fail_rate","availability_ratio",
    "iforest_score","gaussian_score",
    "iforest_alert","gaussian_alert"
]
print(october[display_cols].to_string(index=False))

review = october.loc[
    october["iforest_alert"] | october["gaussian_alert"]
].sort_values("iforest_score",ascending=False)
print("REVIEW CANDIDATES (not confirmed incidents):")
print(review[display_cols].to_string(index=False))

# 8. Important checks independent of model score values.
d06 = october.loc[5]
d08 = october.loc[7]
d09 = october.loc[8]
d12 = october.loc[11]
assert math.isclose(d06["requests_per_session"],.05)
assert math.isclose(d08["requests_per_session"],140/1200)
assert math.isclose(d12["requests_per_session"],0.0)
assert bool(d12["scorable"])
assert d09["data_route"]=="DATA_QUALITY"
assert pd.isna(d09["iforest_score"])
assert pd.isna(d09["gaussian_score"])
assert not bool(d09["iforest_alert"])
assert not bool(d09["gaussian_alert"])
~~~

### 18.1. Giải thích pipeline

- `GaussianMixture(n_components=1,covariance_type="full")` mô hình hóa joint Gaussian density, có covariance chéo và log-density.
- `IsolationForest` sử dụng random isolation trees, không phải density estimate.
- `-score_samples` được dùng để thống nhất **cao = bất thường hơn** trong code này.
- `StandardScaler` và models chỉ fit trên **90 training days**.
- Threshold lấy riêng từ **63 calibration days** trong quá khứ.
- **09/10** thiếu requests/payment-fail source nên **không nhận business score**.
- Những alerts phát sinh là **review candidates**, không phải incidents được chứng minh.

### 18.2. Vì sao không hứa chính xác model flag những ngày nào?

Điểm số phụ thuộc mẫu lịch sử giả lập, cách feature scaling, threshold percentile, random seed/model version. Bốn ngày có dấu hiệu dễ hiểu (06,07,10,12) **có thể** được hai models ưu tiên nhưng không được coi là nhãn thật; model có thể flag những ngày khác do phân phối baseline. Muốn đánh giá detection quality cần **label evidence** độc lập.

### 18.3. Khác thang score thì không so số tuyệt đối

Không so “Gaussian score 7” với “iForest score0,6” rồi kết luận Gaussian nguy hiểm gấp nhiều lần. Chỉ nên so mỗi score với threshold của **cùng model/version**, hoặc so ranking/utility trên **cùng holdout**.

### 18.4. Một vài hạn chế của ví dụ

Train 90 ngày có thể thiếu mùa lễ; calibration63 ngày quá nhỏ cho đuôi hiếm. Các rates được sinh từ normal-like process đơn giản, không mô phỏng fraud hoặc mọi lỗi vận hành. Đây là **demo kỹ thuật**, không là kiểm định mô hình production, không xác nhận false positive rate hoặc độ chính xác ở tương lai.


## 19. R base: phân biệt joint anomaly bằng Mahalanobis distance

Đoạn R dùng **base R** và dữ liệu tự chứa. Nó không cài Isolation Forest mà minh họa rõ hướng **Gaussian-density/covariance**; muốn so iForest trong R có thể dùng thư viện chuyên dụng phù hợp sau khi xem tài liệu và version, nhưng không giả định package ấy đã có trong môi trường học.

### 19.1. Cùng z-score từng chiều, khác khoảng cách đa biến

~~~r
# Multivariate Gaussian reference example.
# Completely separate from the 14-day market fixture.
rho <- 0.8
Sigma <- matrix(
  c(1,rho,rho,1),
  nrow=2,
  byrow=TRUE
)
mu <- c(0,0)

z <- rbind(
  A_high_high=c(2,2),
  B_high_low=c(2,-2)
)

d2 <- mahalanobis(z,center=mu,cov=Sigma)
print(d2)

stopifnot(
  abs(as.numeric(d2[1]) - 1.6/0.36) < 1e-9,
  abs(as.numeric(d2[2]) - 14.4/0.36) < 1e-9,
  d2[2] > d2[1]
)

# Gaussian density ratio: B relative to A.
density_ratio <- exp(-0.5*(d2[2]-d2[1]))
stopifnot(
  abs(density_ratio-exp(-0.5*(40-1.6/0.36))) < 1e-12
)
cat("p(B)/p(A) =",density_ratio,"\n")

# Chi-square threshold is only a valid theoretical
# reference under known Gaussian mu/Sigma assumptions.
chi_cut <- qchisq(0.99,df=2)
stopifnot(
  abs(chi_cut-9.21034) < 0.0001,
  d2[1] < chi_cut,
  d2[2] > chi_cut
)
print(data.frame(
  point=rownames(z),
  mahalanobis_squared=as.numeric(d2),
  exceeds_gaussian_cut=as.numeric(d2)>chi_cut
))
~~~

Kết quả lý thuyết:
- A: \(D_M^2\approx4,44\).
- B: \(D_M^2=40\).
- Ngưỡng Gaussian \(\chi^2_2\) 99% khoảng9,21.
- B vượt ngưỡng, A không.

### 19.2. Fit baseline covariance và calibrate score riêng

Khác phần 19.1 dùng \(\mu,\Sigma\) **đã biết**, phần sau **ước lượng từ training** rồi dùng quantile calibration độc lập. Không dùng ngưỡng chi-square lý thuyết như bảo đảm nếu covariance estimated.

~~~r
set.seed(2026)

# Synthetic correlated normal-like observations.
n <- 140
u <- rnorm(n)
v <- 0.8*u + sqrt(1-0.8^2)*rnorm(n)
history_z <- cbind(
  z_sessions=u,
  z_requests=v
)

# Chronological roles in this educational array:
# first 90 train; last 50 calibration.
z_train <- history_z[1:90, , drop=FALSE]
z_cal <- history_z[91:140, , drop=FALSE]

center <- colMeans(z_train)
cv <- cov(z_train) + 0.02*diag(2)

stopifnot(
  nrow(z_train)==90L,
  nrow(z_cal)==50L,
  det(cv)>0
)

cal_scores <- mahalanobis(
  z_cal, center=center, cov=cv
)
threshold <- as.numeric(quantile(cal_scores,probs=0.95))

# Separate evaluation examples; not fit or calibrated.
z_eval <- rbind(
  A_high_high=c(2,2),
  B_high_low=c(2,-2),
  C_center=c(0,0)
)
scores <- mahalanobis(z_eval,center=center,cov=cv)
alerts <- scores > threshold

stopifnot(
  length(scores)==3L,
  all(is.finite(scores)),
  is.finite(threshold)
)

print(data.frame(
  point=rownames(z_eval),
  score=as.numeric(scores),
  threshold=threshold,
  review_candidate=as.logical(alerts)
))
~~~

**Kết quả score cụ thể** của phần này phụ thuộc sample generated và covariance fit. Không ghi trước “A chắc chắn không alert” nếu chưa đánh giá; bài toán này chỉ minh họa fit–calibrate–score đúng vai trò thời gian. Dataset generated vẫn gần Gaussian nên chưa đại diện mọi traffic regime hoặc fraud incident.

### 19.3. Kiểm tra trạng thái của 14 market-days bằng R

~~~r
days <- seq.Date(
  as.Date("2026-10-01"),
  as.Date("2026-10-14"),
  by="day"
)
x <- data.frame(
  day=days,
  sessions=c(900,940,1000,1030,1120,1200,1100,
             1200,980,1200,840,880,1160,980),
  requests=c(90,98,100,108,116,60,113,140,
             NA,118,85,0,120,97),
  payment_fail_rate=c(.02,.02,.03,.02,.02,.03,.24,
                      .02,NA,.02,.02,.02,.02,.02),
  availability_ratio=c(.90,.88,.91,.89,.87,.89,.88,
                       .89,.89,.15,.90,.90,.88,.90),
  status=c(rep("COMPLETE",8),"INCOMPLETE",rep("COMPLETE",5)),
  stringsAsFactors=FALSE
)

x$scorable <- (
  x$status=="COMPLETE"
  & x$sessions>0
  & !is.na(x$requests) & x$requests>=0
  & !is.na(x$payment_fail_rate)
  & x$payment_fail_rate>=0 & x$payment_fail_rate<=1
  & !is.na(x$availability_ratio)
  & x$availability_ratio>=0 & x$availability_ratio<=1
)
x$requests_per_session <- ifelse(
  x$scorable, x$requests/x$sessions, NA_real_
)

stopifnot(
  nrow(x)==14L,
  sum(x$scorable)==13L,
  sum(!x$scorable)==1L,
  sum(x$requests[x$scorable])==1245,
  is.na(x$requests_per_session[9]),
  abs(x$requests_per_session[6]-0.05)<1e-9,
  abs(x$requests_per_session[8]-140/1200)<1e-9,
  x$requests_per_session[12]==0
)

cat(
  "Feature completeness:",
  round(100*mean(x$scorable),2),"%\n"
)
print(x[,c("day","status","scorable",
           "requests_per_session","payment_fail_rate",
           "availability_ratio")])
~~~

Nhận xét: `NA` ở ngày 09 phải được giữ là thiếu nguồn; zero ở ngày 12 là **actual thật theo giả định case**. Hàm `na.rm=TRUE` dùng trong tổng/mean không tự chứng minh complete-case estimate đại diện toàn kỳ.

## 20. Giải thích nguyên nhân: feature attribution không đồng nghĩa causal explanation

Một anomaly score cao trả lời **“Điểm này khác lịch sử ra sao?”**, không tự trả lời **“Điều gì gây ra sự khác biệt?”**.

### 20.1. Giải thích dạng so sánh với peer

Với 06/10:
- Sessions: **1.200**.
- Requests: **60**.
- Requests/session: **5%**.
- Một ngày khác có sessions tương tự (08/10) ghi **140 requests**, **11,67%**.

Thông tin này giúp đặt giả thuyết:
- UI funnel có issue?
- Traffic quality thay đổi?
- Không còn listing phù hợp?
- Một loại bot đã qua filter?
- Một ngày campaign thu hút người xem không có ý định thuê?
- Request events bị ghi nhận thiếu dù health tổng báo COMPLETE?

Cần logs, source QA, traffic segmentation và deployment history để phân biệt các nguyên nhân.

### 20.2. Feature importance không phải chứng cứ nguyên nhân

Một số cách giải thích:
- Xem feature deviations so với comparable days.
- So score khi tạm bỏ một feature.
- Xem anomaly score theo một phân khúc/weekday.
- Tính peer nearest-neighbor differences.
- Dùng SHAP/feature attribution của một surrogate được train phù hợp, với caveats về model fidelity và dependence.

**Cảnh báo:** Khi bỏ/thay một feature trong khi giữ các feature tương quan cố định, ta có thể tạo **vector không có thật trong thế giới vận hành**. Ví dụ thay requests từ60 lên140 nhưng giữ mọi biến khác có thể hữu ích để diagnostic, nhưng **không chứng minh** tăng requests là can thiệp khả thi hay nguyên nhân gốc. Feature attribution là **mô tả model**, không tự là causal effect.

### 20.3. Không trộn source anomaly và behavior anomaly

Ngày 09:
- Sessions980 có thể hợp lệ.
- Requests chưa biết vì collector incomplete.
- Nếu fill NA thành 0, requests/session=0 giả.
- Model có thể rank đây là điểm bất thường mạnh nhất.

Đó là **data-quality anomaly**, không phải bằng chứng người thuê không tạo requests. Các nguồn health phải có gating ngoài model trước khi đưa các behavior alerts tới người ra quyết định.

### 20.4. Không tự kết luận gian lận

Nếu một account có activity pattern hiếm, cần tách:
- Legitimate rare users.
- Automated bots sau khi xác nhận.
- Account takeover indicators từ nguồn security có quyền.
- New product workflows.
- Dữ liệu lỗi hoặc device migration.

Không dùng unsupervised anomaly score một mình để kết luận hành vi cố ý hoặc đưa ra hành động bất lợi. Cần review, compliance/privacy controls và audit trail.

## 21. Seasonality, drift và thay đổi định nghĩa chỉ số

### 21.1. Temporal anomaly khác seasonal normality

Một spike traffic dịp lễ có thể là hiếm theo ngày thường nhưng bình thường theo **holiday context**. Nếu chỉ có 90 ngày training, ngày lễ lớn có thể chưa bao giờ xuất hiện.

Cách giảm false positives:
- Feature day-of-week/holiday/campaign schedule biết tại scoring time.
- Baseline theo market và ngày trong tuần.
- Residuals sau expected seasonal trend.
- Train lịch sử đủ nhiều regimes.
- Ghi planned outages/launch dates để reviewers không đoán.

### 21.2. Concept drift làm score đổi nghĩa

Nếu nhu cầu nền tăng do sản phẩm phát triển:
- Global model cũ flag nhiều ngày volume cao dù legitimate.
- Refit quá nhanh có thể “học bình thường hóa” một sự cố kéo dài.
- Percentile thresholds có thể liên tục dịch để luôn alert5%, che biến động đáng kể.

Cần monitor:
- Feature distribution shift.
- Source schema/metric version.
- Density/IF score distribution.
- Alert rate và reviewed incident yield theo thời gian.
- Population mix theo market và denominator.
- Tần suất confirmed data-quality incidents.

Không tự kết luận drift là lỗi: đó có thể là thay đổi kinh doanh cần giải thích, còn recalibration nên có owner và validation mới.

### 21.3. Bài toán collective anomalies

Một market có ratio requests/session giảm từ10% xuống8% suốt 14 ngày, mỗi ngày không đủ extreme để iForest flag. Dù vậy, **mức suy giảm kéo dài** có thể ảnh hưởng lớn. Bổ sung:
- Rolling residual mean chỉ dùng quá khứ hợp lệ.
- CUSUM/forecast residual control charts theo assumptions.
- Change-point detection.
- Consecutive-day alert rules.
- Cửa sổ severity/volume weighted.

Điều này **khác** mô hình anomaly trên từng vector market-day. Không hứa iForest tự phát hiện mọi trend/change point.

### 21.4. Nhiều thị trường và multiple alert burden

Nếu có 500 markets × 30 ngày = **15.000 market-days/tháng**, ngưỡng flag khoảng 5% theo baseline có thể tạo **hàng trăm** review candidates, ngay cả khi không có incident nào. Các điểm có thể correlated do cùng provider outage hoặc market conditions. Cần:
- Group/dedupe incidents.
- Alert budget và suppression.
- Event grouping theo timestamp/provider.
- Human review priority.
- Kiểm tra false alert burden qua nhiều kỳ.
- Quy tắc critical detection ngoài model.

Một threshold percentile **không tự kiểm soát false discovery rate** khi không có p-values/labels và giả định phù hợp.

### 21.5. Versioning và restatement

Khi schema requests thay đổi hoặc một partition được backfill:
- Các market-days trong lịch sử có thể đổi features và scores.
- Model version mới có thể làm score threshold khác.
- Một ngày previously flagged có thể trở thành benign hoặc ngược lại.

Cần lưu `feature_version`, `training_as_of`, `calibration_as_of`, `source_as_of`, `model_version` và `alert_policy_version`, cùng lý do restatement. Không báo thay đổi scores là “incidents tăng” nếu pipeline đã thay định nghĩa.


## 22. Báo cáo phát hiện bất thường theo đúng quyết định

Một bản báo cáo có căn cứ nên trình bày:
- **Đơn vị/period và metric definition**.
- **Số điểm hợp lệ để chấm** và số điểm mất dữ liệu.
- Model/feature/threshold version, cutoff.
- Danh sách **review candidates** và score rank.
- Những feature đáng chú ý với peer comparators.
- Rule-based critical alerts độc lập nếu có.
- Kết quả xác minh/incident label; đừng tự gán nhãn từ score.
- Khả năng xử lý của đội ngũ và next action.

### 22.1. Mẫu báo cáo từ bộ 14 market-days

~~~text
MULTIVARIATE ANOMALY TRIAGE — SYNTHETIC RENTAL MARKET
Period: 2026-10-01 to 2026-10-14 inclusive
Timezone: Asia/Ho_Chi_Minh
Grain: market x eligible local day
Qualified request metric: canonical deduped business events
Sources: requests, sessions, payment, availability, calendar
Source finality: assumed verified where COMPLETE

ELIGIBLE DAYS                         14
BUSINESS-SCORABLE DAYS                13
DATA-QUALITY / NOT_SCORABLE            1  (Oct 09)
FEATURE COVERAGE                   92.86%
KNOWN REQUESTS, COMPLETE DAYS       1245
FULL 14-DAY REQUEST TOTAL          UNKNOWN

TRIAGE CANDIDATES FROM SIMPLE BUSINESS RULE:
  Oct 06 — sessions 1200, requests 60, yield 5.00%
  Oct 07 — payment fail rate 24%
  Oct 10 — availability ratio 15%
  Oct 12 — 0 verified requests with 880 sessions

MODEL REVIEW CANDIDATES:
  To be computed from training and calibration pipeline.
  No verified incident labels in this synthetic fixture.
  Gaussian-density and iForest scores are NOT probabilities.

DATA QUALITY PRIORITY:
  Backfill/check Oct 09; do not fill its requests with zero.

DECISION:
  Review evidence by market/day and severity.
  Confirm issue type before making interventions.
~~~

**Quan trọng:** Bốn review candidates trong báo cáo là **rule-based hypotheses**, chưa phải kết quả chạy Gaussian/GMM/iForest hoặc incident label thật. Khi code tính model scores, những candidate lists có thể khác.

### 22.2. Nếu model báo nhiều hơn năng lực review

Giả sử team có thể xử lý 5 market-day cases mỗi ngày, còn model flag30:
1. Dedup theo chung incident/provider/market.
2. Đưa source INCOMPLETE qua data engineering, không cạnh tranh cùng queue với valid business signals.
3. Tính priority dựa trên severity, reach và time-sensitive risk.
4. Đặt review quota/throttle minh bạch.
5. Random-audit một số non-alert cases để hiểu blind spots nếu có nguồn lực.
6. Ghi missed/unreviewed cases thay vì ngầm coi chúng benign.

### 22.3. Vì sao không đánh giá bằng “mô hình tìm ra bốn ngày đúng”?

Trong case gốc:
- 06 có yield thấp bất thường, chưa rõ business incident.
- 07 có fail rate cao, chưa rõ payment provider.
- 10 có availability thấp, có thể là supply constraint hợp lệ.
- 12 zero request đã xác minh, có thể là lỗi funnel hay đơn giản một ngày không ai tạo requests.
- 09 source incomplete phải được QA trước scoring.

“Đúng” đòi **incident definition và evidence đã được chốt trước khi xem model**, không dựa vào mắt người đọc thấy một giá trị nổi bật.

### 22.4. Từ cảnh báo đến thử nghiệm can thiệp

Một lần alert có thể dẫn tới:
- Kiểm tra lỗi UI/gateway rồi rollback.
- Điều tra availability nguồn cung.
- Chạy chiến dịch reacquisition khi funnel thực sự thấp.
- Cải thiện data quality/ingestion.
- Không hành động nếu sự kiện có kế hoạch.

Để chứng minh can thiệp cải thiện metric cần **thiết kế đánh giá riêng** (holdout, before/after có kiểm soát, difference-in-differences nếu assumptions hợp, hoặc A/B experiment khi khả thi). Giảm anomaly score sau can thiệp **không tự chứng minh** doanh thu tăng hay nguyên nhân đã được chữa.

### 22.5. Khi nào nên dừng rollout?

Cân nhắc giữ ở chế độ shadow/review-only nếu:
- Source completeness thấp hoặc thay schema liên tục.
- Không tái lập được scores từ training_as_of.
- Không có policy cho severe alerts, false alarms và human review.
- Alert volume vượt xa reviewer capacity.
- Model flags chủ yếu rare legitimate segments.
- Không có cách xác minh nguyên nhân của high-score cases.
- Threshold đã tune bằng chính kỳ evaluation rồi gọi là “bài test”.
- Việc cảnh báo tự động tạo hậu quả bất lợi mà không có bằng chứng phù hợp.

**Một hệ thống anomaly detection chưa được kiểm chứng nên bắt đầu bằng quan sát và điều tra, không bằng tự động áp dụng chế tài.**

## 23. Bài tập độc lập: covariance, score threshold và quality gate

*Bộ bài tập này **độc lập** với 14 ngày tháng 10 ở phần 3. Có hai tiểu phần: mô hình Gaussian hai chiều và một hệ thống score alert đã được fit/calibrate. Không ghép điểm số ở hai tiểu phần như chúng cùng một model.*

### Phần A — Joint anomaly khi có tương quan

Giả định hai feature đã standardized \(z_1,z_2\) có:
- Mean vector \(\mu=(0,0)\).
- Covariance matrix:

\[
\Sigma=
\begin{bmatrix}
1&0,6\\
0,6&1
\end{bmatrix}.
\]

- Dữ liệu tham chiếu **được giả định** Gaussian hai chiều, với \(\mu,\Sigma\) đã biết khi giải phần A.
- Ngưỡng 99% của \(\chi^2_2\) là **9,21** (làm tròn).

Ba vector cần đánh giá:

| Điểm | \(z_1\) | \(z_2\) | Bối cảnh |
| --- | ---: | ---: | --- |
| **A** | **1,5** | **1,5** | Hai biến cùng cao |
| **B** | **1,5** | **−1,5** | Một biến cao, biến kia thấp |
| **C** | **0** | **0** | Đúng tâm baseline |

**Câu hỏi:**

1. Tính \(1-\rho^2\) với \(\rho=0,6\).
2. Viết công thức \(D_M^2(z_1,z_2)\) cho covariance trên.
3. Tính \(D_M^2(A)\).
4. Tính \(D_M^2(B)\).
5. Tính \(D_M^2(C)\).
6. Điểm nào vượt threshold \(\chi^2_{2;0,99}=9,21\)?
7. Tại sao một quy tắc ngưỡng \(|z_j|>2\) theo từng biến không flag A/B, trong khi mô hình đa biến có thể flag B?
8. Tính tỷ số Gaussian density \(p(B)/p(A)\) dựa trên hiệu Mahalanobis squared; nêu ý nghĩa, **không gọi đó là xác suất fraud**.
9. Nếu covariance được ước lượng trên 15 observations, ta có được giữ nguyên bảo đảm chi-square 99% như khi tham số đã biết không?
10. Nếu market có nhiều normal regimes, một Gaussian duy nhất có điểm yếu gì?

### Phần B — Calibration threshold và quality gate

Một mô hình anomaly score khác đã được train trên **quá khứ** và cho điểm càng cao càng bất thường. Trên **10 calibration observations riêng**, scores sau khi sắp tăng là:

\[
[0,10;\ 0,12;\ 0,15;\ 0,18;\ 0,22;\
0,25;\ 0,28;\ 0,32;\ 0,40;\ 0,45].
\]

Bài sử dụng cách tính quantile **nearest-rank**:

\[
k=\lceil pn\rceil,\qquad
T_p=s_{(k)},
\]

với \(p=0,90\), \(n=10\). **Rule đã chốt từ trước:** alert nếu **score > threshold**, không phải score ≥ threshold. Đây là bài ngưỡng vận hành, không là conformal coverage guarantee.

Trên **8 cases evaluation độc lập** sau đây, những cases COMPLETE đã được **review và gắn nhãn đầy đủ**. Trường H có nguồn INCOMPLETE nên điểm 0,60 bên dưới chỉ là **pre-gate thử nghiệm**, không phải business score được phép công bố; label vẫn UNKNOWN.

| Case | Pre-gate score | Source state | Kết quả review hợp lệ |
| --- | ---: | --- | --- |
| **A** | **0,16** | COMPLETE | **Benign** |
| **B** | **0,47** | COMPLETE | **Confirmed incident** |
| **C** | **0,44** | COMPLETE | **Benign** |
| **D** | **0,37** | COMPLETE | **Benign** |
| **E** | **0,58** | COMPLETE | **Confirmed incident** |
| **F** | **0,40** | COMPLETE | **Benign** |
| **G** | **0,23** | COMPLETE | **Benign** |
| **H** | **0,60** | **INCOMPLETE** | **UNKNOWN** |

**Câu hỏi:**

11. Tính nearest-rank quantile index \(k\) và threshold \(T_{0,90}\).
12. Điểm nào trong **10 calibration values** vượt threshold theo dấu `>`?
13. Có bao nhiêu cases đủ source để chấm và feature completeness là bao nhiêu?
14. Những cases nào là **business alerts** sau quality gate và threshold?
15. Vì sao **H** không được đưa vào hàng đợi business alerts dù score0,60 cao nhất?
16. Vì sao **F** có score0,40 không bị flag?
17. Trong bảy cases COMPLETE, hãy lập confusion matrix TP, FP, FN, TN.
18. Tính precision trong nhóm alerts.
19. Tính recall trong nhóm confirmed incidents của **bảy cases đã được review đầy đủ**.
20. Tính false-positive rate trên nhóm benign đã review đầy đủ.
21. Nếu sai lầm dùng `score >= threshold`, F bị flag và precision thay đổi thế nào?
22. Có được gọi recall trên **cả 8 cases** là 100% không, khi H vẫn UNKNOWN?
23. Nếu tháng tới có distribution shift, có chắc 10% days sẽ vượt threshold không?
24. Vì sao một score0,58 không nghĩa là 58% xác suất incident?
25. Nếu team chỉ review được hai alerts, nên chọn theo tiêu chí nào ngoài score?
26. Nếu chi phí review là 50 nghìn VND/case, tổng review cost cho tất cả alerts hợp lệ là bao nhiêu? Có chứng minh được net benefit không?
27. Nếu tất cả non-alert cases không được review, còn được tính recall như câu 19 không?
28. Nêu hai nguồn bằng chứng có thể xác minh một case do **data error** thay vì behavior issue.

### Phần C — Thiết kế phương pháp và báo cáo

29. Giải thích khi nào chọn Gaussian full covariance, KDE/GMM hoặc Isolation Forest làm baseline.
30. Vì sao cần tách train/calibration/test theo thời gian?
31. Nêu ba nguyên nhân khiến market-day có score cao nhưng **không** có incident.
32. Mô tả cách kiểm tra một anomaly “requests thấp dù sessions cao” mà không kết luận nguyên nhân từ model.
33. Viết đoạn báo cáo 5–7 câu, có số liệu alert/QA/precision/recall **đúng phạm vi**, và cảnh báo giới hạn sample size.
34. Nếu các alerts xuất hiện liên tục 15 ngày do cùng gateway outage, nên thay cách đếm/triage thế nào?
35. Nếu ngày source incomplete bị điền requests=0 và score cực cao, cần xử lý thế nào trước khi rollout?

**Hãy tự tính và viết kết luận trước khi đọc lời giải.** Không cộng dữ liệu phần A với phần B; phần A có điểm Mahalanobis theo giả định Gaussian, phần B có scores của một model độc lập đã fit trước. Hãy luôn tách **source completeness** khỏi **incident label**.


## 24. Lời giải bài tập và diễn giải chi tiết

### Đáp án phần A — Mật độ chung của hai biến

**1.** Với \(\rho=0,6\):

\[
1-\rho^2=1-0,6^2
=1-0,36
=\boxed{0,64}.
\]

**2. Công thức Mahalanobis trong hai chiều standardized:**

\[
D_M^2(z_1,z_2)
=
\frac{z_1^2-2(0,6)z_1z_2+z_2^2}{0,64}.
\]

Điều này khác \(\sum_j z_j^2\) vì có hạng tử **tương quan chéo**.

**3. Điểm A = (1,5;1,5):**

\[
D_M^2(A)
=
\frac{1,5^2-2(0,6)(1,5)(1,5)+1,5^2}{0,64}
=
\frac{4,5-2,7}{0,64}
=
\frac{1,8}{0,64}
=\boxed{2,8125}.
\]

**4. Điểm B = (1,5;−1,5):**

\[
D_M^2(B)
=
\frac{1,5^2-2(0,6)(1,5)(-1,5)+(-1,5)^2}{0,64}
=
\frac{4,5+2,7}{0,64}
=
\frac{7,2}{0,64}
=\boxed{11,25}.
\]

**5. Điểm C = (0;0):**

\[
D_M^2(C)
=
\frac{0-0+0}{0,64}
=\boxed{0}.
\]

**6. So ngưỡng \(\chi^2_2\) 99%:**

| Điểm | \(D_M^2\) | So với 9,21 | Đánh giá theo giả định Gaussian |
| --- | ---: | --- | --- |
| **A** | **2,8125** | Thấp hơn | Không flag |
| **B** | **11,25** | **Cao hơn** | **Flag làm review candidate** |
| **C** | **0** | Thấp hơn | Không flag |

Đây là kết luận **theo distribution giả định đã biết**, không phải xác nhận B là sự cố thật.

**7.** Ngưỡng \(|z_j|>2\) không flag A hoặc B vì \(|1,5|<2\) ở cả hai biến. Mô hình đa biến thấy B khác thường vì sessions tăng trong khi requests giảm, trái quan hệ đồng biến \(\rho=0,6\). Đây là **joint anomaly**.

**8. Density ratio:**

\[
\frac{p(B)}{p(A)}
=
\exp\left[
-\frac{11,25-2,8125}{2}
\right]
=
\exp(-4,21875)
\approx\boxed{0,0147}.
\]

Nghĩa là dưới Gaussian giả định, mật độ tại B chỉ khoảng **1,47% mật độ tại A**; **không** nghĩa xác suất B là fraud bằng 1,47% hoặc 98,53%.

**9.** Không. Nếu \(\mu,\Sigma\) được ước lượng từ chỉ 15 observations, có thêm parameter uncertainty và covariance có thể bất ổn. Phân phối \(D_M^2\) không còn có thể được coi chính xác \(\chi^2_2\) bằng công thức tham số đã biết. Nên có calibration/holdout riêng và xem cỡ mẫu.

**10.** Một Gaussian đơn đỉnh có thể gộp hai cụm hoạt động bình thường thành ellipse rộng, làm sai mật độ giữa các cụm và báo false anomalies ở một regime hợp lệ. Có thể dùng contextual baseline, GMM/KDE hoặc mô hình chia nhóm, với validation phù hợp.

### Đáp án phần B — Ngưỡng, kiểm tra nguồn và confusion matrix

**11. Nearest-rank threshold:**

Có \(n=10,p=0,90\):

\[
k=\lceil pn\rceil
=\lceil0,90(10)\rceil
=\boxed{9}.
\]

Score thứ chín của calibration set là:

\[
T_{0,90}=\boxed{0,40}.
\]

Rule từ trước: **chỉ alert nếu score > 0,40**. Một cách tính quantile khác (linear interpolation) có thể cho giá trị khác; bài đã **chốt nearest-rank** để không có tranh cãi convention.

**12.** Trong calibration set, chỉ có **0,45** vượt 0,40. Số 0,40 **bằng ngưỡng** nên không flag. 1/10 vượt ngưỡng trong calibration **không bảo đảm** 10% future alerts.

**13. Quality gate:**

Có 8 cases:
- 7 COMPLETE: A–G.
- 1 INCOMPLETE: H.

\[
FeatureCompleteness
=\frac{7}{8}
=\boxed{87,5\%}.
\]

H không đủ điều kiện có business score được công bố, dù có một điểm pre-gate thử nghiệm.

**14. Business alerts:**

Sau khi loại H và áp score \(>0,40\):
- B: 0,47 → **flag**.
- C: 0,44 → **flag**.
- E: 0,58 → **flag**.
- A, D, F, G → không flag.

\[
N_{\mathrm{valid\ alerts}}=\boxed{3}.
\]

**15.** H source INCOMPLETE, label UNKNOWN. Điểm0,60 pre-gate không được dùng để khẳng định behavior anomaly; phải route sang **data-quality investigation**, backfill và chỉ score khi features hợp lệ.

**16.** F có score đúng **0,40**, mà rule là \(score>0,40\), không phải \(\ge\). Do đó F **không flag**.

**17. Confusion matrix trên bảy cases COMPLETE đã review đầy đủ:**

| | Confirmed incident | Benign |
| --- | ---: | ---: |
| **Model alert** | **TP=2** (B,E) | **FP=1** (C) |
| **Model không alert** | **FN=0** | **TN=4** (A,D,F,G) |

Không đưa H vào bảng vì label/source chưa xác minh.

**18. Precision:**

\[
Precision
=
\frac{TP}{TP+FP}
=
\frac{2}{2+1}
=
\boxed{\frac{2}{3}\approx66,67\%}.
\]

**19. Recall trên bảy cases đã review đầy đủ:**

\[
Recall_{labeled\ valid}
=
\frac{TP}{TP+FN}
=
\frac{2}{2+0}
=\boxed{100\%}.
\]

Đây là recall **trong đúng 7 cases valid có nhãn đầy đủ của bài tập**, **không phải recall của cả hệ thống vận hành**.

**20. False-positive rate trong nhóm benign valid:**

\[
FPR
=
\frac{FP}{FP+TN}
=
\frac{1}{1+4}
=\boxed{20\%}.
\]

Specificity \(=4/5=\boxed{80\%}\).

**21. Nếu sai rule thành \(\ge0,40\):**

F bị thêm vào alerts dù đã confirmed benign. Khi đó:
- TP=2.
- FP=2 (C,F).
- FN=0.
- TN=3.

\[
Precision_{\ge}
=\frac{2}{2+2}
=\boxed{50\%}.
\]

False-positive rate mới \(=2/5=\boxed{40\%}\). Cách xử lý **ties** có tác động rõ trong mẫu nhỏ, nên threshold rule phải được versioned.

**22.** Không được gọi recall trên cả 8 cases là 100%. H có nhãn UNKNOWN, source incomplete và có thể ẩn một incident thật; chưa biết nên không thuộc denominator của confusion matrix đã xác minh. Thậm chí kết quả 100% trên 7 cases có nhãn vẫn không khái quát cho dữ liệu tương lai.

**23.** Không. Distribution shift, seasonality, incidents mới, source version hoặc khác quy mô market có thể làm số alerts vượt ngưỡng rất khác 10%. Threshold 90th percentile trong mẫu calibration n10 là **ngưỡng xếp hạng quá khứ**, không bảo đảm alert rate hay FPR tương lai.

**24.** Score0,58 là **điểm do model định nghĩa**, không phải xác suất 58%. Muốn xác suất incident phải có confirmed labels, base-rate correction và calibration được đánh giá trên holdout với đủ dữ liệu.

**25.** Nếu chỉ review được hai:
- Có thể ưu tiên **E (0,58), B (0,47)** theo score trong nhóm valid, nhưng **chưa dùng nhãn đã biết lúc vận hành**.
- Khi thực tế nên phối hợp score với **business impact, affected customers, financial loss, incident severity và timeliness**.
- Lưu C là unreviewed, không tự coi benign.
- Có policy escalation cho business critical rule nếu cost bỏ sót rất cao.

**26. Chi phí review:**

Ba alerts hợp lệ B,C,E, mỗi case50.000 VND:

\[
ReviewCost
=3(50.000)
=\boxed{150.000\text{ VND}}.
\]

Chưa thể chứng minh **net benefit** vì không biết chi phí/số incidents tránh được nếu không cảnh báo, hiệu quả của can thiệp, thời gian phát hiện và chi phí false alerts. Một con số precision không tự là ROI.

**27.** Không. Nếu chỉ những cases alert được review, các non-alert chưa có nhãn; không biết FN/TN nên không ước lượng được recall như bài đã giả định đủ nhãn A–G. Cần sampling/audit non-alert hoặc một thiết kế label acquisition phù hợp.

**28. Ví dụ nguồn xác minh data error:**
- Ingestion watermark/partition manifest, collector health, dead-letter queue.
- Raw request event logs/canonical ledger, schema version, dedup/retry records.
- Sự thay đổi instrumentations, source deployment, timezone.
- Đối soát API gateway, transactions hoặc CRM có định nghĩa khác phù hợp.

Nếu source thiếu, không được lấy score cao để khẳng định người dùng ngừng tạo yêu cầu.

### Đáp án phần C — Phương pháp và quyết định

**29. Chọn mô hình:**
- **Gaussian full covariance/Mahalanobis:** Có ít feature liên tục, một baseline tương đối đơn đỉnh, quan hệ tương quan đáng tin và muốn giải thích joint deviations.
- **KDE:** Ít chiều nhưng density không Gaussian, nhiều data và bandwidth được validation.
- **GMM:** Nhiều normal regimes có thể mô tả bằng Gaussian components; phải chọn \(K\), regularize và tránh mixture học cả incidents.
- **Isolation Forest:** Nhiều numeric features, điểm hiếm có thể cô lập bằng random splits; không cần parametric density nhưng cần xử lý context, scale/encoding và nguy cơ bỏ sót tương quan chéo tinh tế.

Không có model nào thắng mọi bối cảnh; so **same holdout, review burden và business impact**.

**30.** Train để học baseline, calibration để chốt threshold, holdout để đánh giá **trước khi biết outcome**. Nếu fit scaler/threshold theo test rồi tự chấm test, scores và alert volume bị leakage, không còn là bằng chứng về future performance.

**31. Ba ví dụ score cao nhưng không incident:**
- Ngày chiến dịch thành công làm demand tăng hợp lệ.
- Market vừa launch hoặc có holiday/season regime ít thấy trong training.
- Một market nhỏ/rare segment có baseline khác.
- Measurement definition thay đổi, khiến điểm mới hiếm theo model cũ.
- Một outlier thống kê hợp lệ không gây business impact.

**32.** Với 06/10 nhiều sessions nhưng ít requests:
1. Kiểm tra source health/metric coverage từng kênh.
2. Xác nhận requests/session và mẫu số, filters bot/test/dedup.
3. So peer market-days tương tự size, weekday và traffic channel.
4. Kiểm tra UI release, API errors, listing supply, campaign source mix.
5. Đánh giá duration, affected accounts và estimated business impact.
6. Chỉ sau khi có bằng chứng mới gắn root-cause label hoặc can thiệp.

Mô hình phát hiện **mối quan hệ khác thường**, không xác định nguyên nhân.

**33. Báo cáo mẫu:**

> “Chúng tôi đánh giá tám cases giả định bằng mô hình score đã có ngưỡng calibration nearest-rank90% là **0,40**, với chính sách alert khi score **lớn hơn** ngưỡng. Có **7/8 cases** đủ dữ liệu nguồn để chấm (**87,5% completeness**); case H còn INCOMPLETE được đưa vào hàng đợi data quality, không tính là business alert. Trong bảy cases COMPLETE đã được review đầy đủ, có **ba alerts B/C/E**, trong đó hai incident thật và một benign, nên **precision=2/3=66,67%**. Hai incident đã gắn nhãn trong phạm vi này đều được phát hiện (**recall=2/2=100%**), nhưng kết quả không đủ để suy recall toàn hệ thống vì mẫu nhỏ và case H còn UNKNOWN. False-positive rate trên năm benign valid là **1/5=20%**, cao hơn một cách diễn giải ngây thơ rằng ngưỡng90th percentile đồng nghĩa FPR10%. Chúng tôi đề xuất xử lý sự cố nguồn của H, tăng tập holdout theo thời gian, kiểm tra alerts theo market và chỉ mở rộng rollout khi reviewer capacity và hiệu quả kinh doanh được đánh giá.”

**34.** Nếu 15 cảnh báo cùng một gateway outage:
- Gom thành **một incident có duration, số affected days/markets và impact**.
- Không tạo 15 tickets trùng nguyên nhân cho cùng owner.
- Báo song song **day-level hit count** và **incident-level detection/lead time**.
- Giữ dữ liệu điểm/ngày để theo dõi duration/recovery.
- Bảo đảm review metrics không bị thổi phồng bằng các alert lặp.

**35.** Nếu ngày source incomplete bị fill0:
- Dừng business scoring của ngày đó.
- Đánh dấu `NOT_SCORABLE/DATA_QUALITY`.
- Khôi phục/đối soát nguồn, kiểm tra metric contract và timezone.
- Chấm lại khi data complete, lưu historical restatement/version.
- Kiểm tra mọi kỳ training/calibration có tương tự false zeros không.
- Sửa pipeline để ngăn lỗi tái diễn trước khi rollout.

### Tự đối chiếu kết quả trọng tâm

| Mục | Kết quả |
| --- | --- |
| Mahalanobis A với \(\rho=0,6\) | **2,8125** |
| Mahalanobis B | **11,25** |
| Mahalanobis C | **0** |
| Gaussian theoretical threshold | **9,21**, chỉ B vượt |
| Tỷ số density \(p(B)/p(A)\) | **Khoảng 0,0147** |
| Calibration nearest-rank \(k\) | **9** |
| Strict score threshold | **0,40**, chỉ score **>0,40** flag |
| Feature complete cases | **7/8=87,5%** |
| Business alerts | **B,C,E** |
| TP/FP/FN/TN trong 7 valid labeled | **2/1/0/4** |
| Precision | **2/3=66,67%** |
| Recall trong nhóm có nhãn đầy đủ | **2/2=100%** |
| False-positive rate | **1/5=20%** |
| Review cost | **150.000 VND** |
| H incomplete score0,60 | **Data quality; không chấm business** |

**Một điểm score cao không phải incident label. Một ngày incomplete không phải zero thực. Và kết quả recall trên tập nhỏ đầy đủ nhãn không tự là lời hứa cho các thị trường/chế độ vận hành khác.**


## 25. Những sai lầm thường gặp khi dùng mật độ hoặc Isolation Forest

| Sai lầm | Hệ quả | Cách làm đúng |
| --- | --- | --- |
| **Một giá trị hiếm chắc chắn là gian lận.** | Suy nguyên nhân từ anomaly score | Score chỉ tạo ứng viên điều tra |
| **Giá trị mỗi biến không vượt ngưỡng nên tổ hợp chắc bình thường.** | Bỏ sót joint anomalies | Xét covariance, density hoặc features về quan hệ |
| **Hai điểm cùng \(|z|\) có cùng nguy cơ.** | Không xét correlation | Dùng Mahalanobis full covariance phù hợp |
| **Một Gaussian luôn đủ cho nhiều chế độ bình thường.** | Flag weekend hoặc rare markets hợp lệ | Contextual baseline/GMM hoặc chia nhóm |
| **Chi-square threshold chính xác khi covariance tự ước lượng từ 10 hàng.** | Kiểm soát sai false-alert rate | Hiểu assumptions; calibrate trên past holdout |
| **Đặt KDE bandwidth tùy ý rồi chấm trên test.** | Overfit/underfit mật độ | Chọn bandwidth bằng validation quá khứ |
| **GMM component = nhóm fraud.** | Đặt nhãn không có bằng chứng | Components chỉ mô tả statistical regimes |
| **Thêm càng nhiều features càng tốt.** | Curse, covariance suy biến, noise | Feature selection/regularization và review |
| **Cho requests và requests×2 vào cùng covariance.** | Mất khả nghịch | Loại redundant features/regularize |
| **Sessions lớn tuyệt đối luôn anomalous.** | Market lớn bị flag liên tục | Normalize theo market/exposure |
| **Payment fail rate50% luôn có ảnh hưởng ngang nhau.** | 1/2 và 500/1000 khác magnitude | Giữ denominator và uncertainty |
| **0/0 requests/session = 0%.** | Gán missing hoặc no exposure thành zero | Undefined status, không chia0 |
| **Ngày không có request row luôn là zero.** | Lỗi collector thành business drop | Đối soát source health |
| **Xóa mọi ngày requests=0 trước khi fit.** | Mất true zeros có giá trị | Giữ zero đã xác minh |
| **Ngày source incomplete vẫn score nếu sessions có số.** | Một vector thiếu feature trở thành “anomaly” | Chặn NOT_SCORABLE |
| **Điền NA bằng 0 để hợp với scikit-learn.** | Tạo outliers giả | Quality gate hoặc impute có mô hình và nhãn |
| **Đổi 2% thành 2 trong một kỳ dữ liệu.** | Mức scale tăng 100 lần | Tài liệu đơn vị/range validation |
| **Đếm raw webhook retries như requests.** | Tạo spikes giả | Dedup canonical event IDs |
| **JOIN raw payments với raw requests.** | Fanout nhân bản counts | Aggregate theo đúng grain trước JOIN |
| **Fit scaler trên cả October test.** | Rò rỉ phân phối tương lai | Train-only fit transform |
| **Chọn threshold sau khi nhìn October review cases.** | Backtest lạc quan | Calibration riêng, test mới |
| **Dùng random split thời gian bất kể dependence.** | Incident/campaign leak qua split | Chronological/rolling split |
| **Dùng labels của sự kiện chưa trưởng thành.** | Nhãn sai do late events | Maturity và source-as-of gates |
| **Dùng event outcome tương lai làm feature.** | Look-ahead bias | Feature availability timestamp |
| **Ngưỡng top5% = 95% xác suất sự cố.** | Nhầm ranking với posterior probability | Muốn xác suất cần label calibration |
| **Đặt contamination=0,05 chứng minh 5% fraud.** | Nhầm model policy với prevalence | Review, label evidence, empirical evaluation |
| **Trong sklearn, `score_samples` càng cao càng lạ.** | Đảo ngược ranking IF | Kiểm tra score direction; bài dùng dấu âm |
| **So Gaussian score7 với IF score0,6.** | Hai scales khác nhau | So score với model-specific threshold |
| **Score đúng bằng threshold cũng flag dù rule là >.** | Thay alert count/precision | Versioned tie convention |
| **Chỉ tính precision trên alerts đã review rồi suy recall.** | Không biết false negatives | Nhãn non-alert/audit phù hợp |
| **Mọi ngày không inject là benign.** | Synthetic stress test thành precision giả | Xem injection test là test nhạy, không full truth |
| **Model flag 4 ngày = tìm 4 incidents.** | Không có root-cause evidence | Review và classify confirmed labels |
| **False positives không gây hại.** | Reviewer overload, mất niềm tin | Chi phí review, alert suppression, priority |
| **Một market nhỏ hiếm bị flag nghĩa là chất lượng thấp.** | Nhầm legitimate rare segment | Peer baselines và subgroup diagnostics |
| **Một lần model không flag nghĩa là không có sự cố.** | Features thiếu signal hoặc collective drift | Monitor business guardrails và sequence |
| **Một outage kéo dài tạo 15 incidents độc lập.** | Trùng ticket, thổi phồng detection | Group/dedup incident-level evaluation |
| **Model tự cho biết feature nào gây ra sự cố.** | Nhầm attribution với causality | Source logs, experiments và evidence độc lập |
| **Tăng n_estimators tạo xác suất chính xác.** | Thêm trees chỉ giúp ổn định phần nào | Calibration và holdout |
| **Một threshold hoạt động mãi khi có drift.** | Alerts tăng/giảm giả | Monitor, review và recalibrate versioned |
| **Recalibrate để luôn có đúng 5% alerts là tốt.** | Có thể che sự cố hệ thống thật | Dựa trên risk, review và impacts |
| **Không cần bảo vệ dữ liệu account vì chỉ là unsupervised.** | Privacy/công bằng bị xem nhẹ | Truy cập tối thiểu, human review, audit |
| **Precision của bảy cases = precision toàn hệ thống.** | Sai phạm vi suy luận | Báo n, labeling policy, uncertainty |
| **SQL `COALESCE(requests,0)` luôn đúng.** | Missing thành zero, mất source QA | Chỉ zero khi eligible/mature/complete |

### 25.1. Năm câu hỏi phải trả lời trước khi gửi alert

1. **Market-day/account-day có đủ nguồn để chấm chưa?** Nếu chưa, đây là data-quality route.
2. **Điểm hiếm so với nhóm tham chiếu nào?** Training regime, market, weekday, scale và source version.
3. **Score nghĩa gì và ngưỡng đến từ đâu?** Gaussian density, iForest sign, calibration/alert budget.
4. **Có thể xác minh hypothesis bằng nguồn nào?** Logs, contract, payment provider, support, inventory.
5. **Ai chịu trách nhiệm hành động, và false alert/miss gây hại ra sao?** Review capacity và governance.

### 25.2. Một câu kết luận sai và cách sửa

**Sai:** “Isolation Forest cho score0,70, vì vậy xác suất 70% có gian lận. Ngày 09 không có request nên chắc funnel bị hỏng.”

**Đúng:** “Một model ranking xác định ngày có tổ hợp feature lạ so với quá khứ, cần kiểm tra nguồn và business context. Ngày 09 **chưa biết số requests** do pipeline incomplete nên được đưa sang data quality, chưa là business anomaly đã được xác nhận. Điểm số không phải xác suất gian lận và không thể thay quy trình xác minh.”

## 26. Checklist trước khi công bố hệ thống anomaly detection nhiều biến

### A. Câu hỏi kinh doanh và đơn vị quan sát

- [ ] Xác định quyết định cần hỗ trợ: funnel, payment, inventory, safety hoặc revenue.
- [ ] Có định nghĩa **incident** hay ít nhất mục đích review candidate rõ ràng.
- [ ] Chốt granularity: market×day, listing×week, account×day, không trộn.
- [ ] Thời điểm chấm, timezone và event/effective time được ghi rõ.
- [ ] Mẫu số/exposure của mọi tỷ lệ được xác định.
- [ ] Có business owner và reviewer phù hợp với loại alert.
- [ ] Có mô tả chi phí false alarm và miss theo mức độ nghiêm trọng.
- [ ] Không định nghĩa score như xác suất gian lận/sự cố khi chưa được calibrate bằng nhãn.
- [ ] Không để thuật toán tự quyết định hành động bất lợi đối với khách mà không có policy/review.

### B. Nguồn dữ liệu và quality gate

- [ ] Dữ liệu có complete-day calendar và service eligibility đáng tin.
- [ ] Collector/partition/shard completeness có bằng chứng độc lập với event count.
- [ ] Ngày INCOMPLETE/UNKNOWN/PENDING được tách khỏi verified zero.
- [ ] True zero được giữ khi nguồn hợp lệ, không xóa vì “trông lạ”.
- [ ] Raw events đã dedup canonical IDs.
- [ ] Các nguồn payments/requests/sessions/availability cùng timezone và unit scope.
- [ ] Thông số rate ở dạng 0–1 hoặc 0–100 theo contract rõ.
- [ ] Rate denominator0 là undefined, không tự là zero.
- [ ] Feature missing/sentinel values được giải mã đúng source schema.
- [ ] JOIN không làm mất market-days hoặc nhân bản raw events.
- [ ] Có source_as_of, feature_version, metric_definition_version.
- [ ] Các ngày không đủ điều kiện được route sang data quality chứ không chấm business.
- [ ] Có dashboard feature completeness và danh sách ngày thiếu.
- [ ] Các outlier do currency/units/ETL được sửa nguồn, không silently clipped.

### C. Feature engineering và baseline

- [ ] Feature vector có business rationale, không chỉ cột sẵn trong warehouse.
- [ ] Có feature thể hiện **quan hệ giữa các biến**, không chỉ raw volumes.
- [ ] Features được chọn theo thông tin có sẵn tại scoring time.
- [ ] Không dùng future refund/incident labels/actuals để tạo input.
- [ ] Có feature về context seasonality, weekday, capacity, market size khi cần.
- [ ] Rare legitimate groups không tự bị gắn nhãn lỗi.
- [ ] Có cân nhắc denominator uncertainty ở các market ít events.
- [ ] Không mã hóa nominal categorical thành thứ tự số học tùy ý.
- [ ] Xử lý one-hot high cardinality/unknown categories có kiểm chứng.
- [ ] Loại feature trùng hoặc regularize covariance nếu gần singular.
- [ ] Scaling/log transform được fit và version **trên train only**.
- [ ] Có xem outliers lịch sử có contaminating baseline không.
- [ ] Đã kiểm tra drift và distribution shift theo market/time.
- [ ] Không coi mọi trạng thái bình thường chỉ có một cụm Gaussian nếu có nhiều regimes.
- [ ] Training sample đủ so số feature và mùa vụ cần chấm.

### D. Chọn density model và Isolation Forest

- [ ] Có baseline đơn giản theo business rule/robust statistics.
- [ ] Với Mahalanobis, mean/covariance có đủ mẫu và khả nghịch/regularized.
- [ ] Nếu dùng chi-square threshold, các giả định phân phối và parameter estimation được nêu rõ.
- [ ] Gaussian-density score là **negative log-density**, không p-value.
- [ ] KDE bandwidth được validation; số chiều thấp/đủ data.
- [ ] GMM component count và regularization được chọn trước test.
- [ ] GMM components không bị xem là normal/fraud labels tự động.
- [ ] iForest n_estimators/max_samples/max_features/seed được ghi version.
- [ ] Hiểu scikit-learn `score_samples` và dấu bất thường.
- [ ] Không dùng `contamination` làm tỷ lệ incident thực tế.
- [ ] Score direction thống nhất trong dashboard và tính threshold.
- [ ] Hai models khác thang score không được so raw values trực tiếp.
- [ ] Có kiểm tra density vs isolation ranking trên cùng holdout.
- [ ] Có kiểm tra joint-correlation anomalies vốn axis-aligned splits có thể bỏ sót.
- [ ] Có kiểm tra multimodal normality và feature scale.

### E. Calibration, alert policy và evaluation

- [ ] Train, calibration và evaluation tách thời gian phù hợp.
- [ ] Model/scaler không fit lại trên evaluation period.
- [ ] Threshold lấy từ calibration scores có đơn vị/model version rõ.
- [ ] Dấu threshold `>` hoặc `>=` được chốt và kiểm tra ties.
- [ ] Quantile convention (nearest-rank/linear) được ghi.
- [ ] Không gọi percentile alert threshold là xác suất sự cố.
- [ ] Có cảnh báo về calibration nhỏ, correlated daily data và drift.
- [ ] Business critical rules được đánh giá song song, không phụ thuộc một score.
- [ ] Threshold và alert budget phù hợp reviewer capacity.
- [ ] Có dedup/suppression incidents cùng root cause.
- [ ] Có precision@k/recall/PR-AUC nếu nhãn đầy đủ, cùng holdout.
- [ ] Nếu nhãn chỉ từ alerts, không giả định non-alert đều benign.
- [ ] Synthetic injected cases chỉ được gọi stress test, không đại diện recall thật.
- [ ] Có random audit/label sampling khi cần đo missed incidents.
- [ ] Report n của labeled/unlabeled/unknown và source completeness.
- [ ] Có tính false alerts per market/week và chi phí review.
- [ ] Có đo detection lag và business impact nếu đủ bằng chứng.
- [ ] Có subgroup checks market size, season, channel, day-of-week.
- [ ] Model tuning không dùng test rồi chấm lại test như đánh giá ngoài mẫu.
- [ ] Có kế hoạch future/rolling holdout khi đổi threshold/model.

### F. Điều tra, diễn giải và governance

- [ ] Alert record có unit/time/metric/source/model/threshold/version.
- [ ] Feature deviations được so với peer context phù hợp.
- [ ] Model attribution không bị gọi là causal explanation.
- [ ] Root-cause labels dựa trên logs, source verification hoặc quy trình điều tra.
- [ ] Có trạng thái CONFIRMED_INCIDENT / BENIGN / DATA_QUALITY / UNKNOWN.
- [ ] Có review owner, thời hạn phản hồi và escalation criteria.
- [ ] Có phương án xử lý prolonged incidents và duplicate alerts.
- [ ] Có tài liệu về source backfill/historical restatements.
- [ ] Privacy, access control và retention policy được áp dụng.
- [ ] Không tự động phạt, chặn hoặc quy kết hành vi cho khách từ score đơn lẻ.
- [ ] Đánh giá can thiệp có thiết kế phù hợp; giảm score không tự là causal benefit.
- [ ] Monitor drift/alert yield/false alarms và reviewer fatigue.
- [ ] Có PASS/WARN/BLOCK rollout policy theo risk của use case.
- [ ] Cần định kỳ đánh giá cả **mô hình** lẫn **chất lượng nguồn**.

### Ghi nhớ

**Mô hình mật độ** đánh giá điểm dựa trên vùng phân phối chung: một ngày sessions cao và requests thấp có thể hiếm dù mỗi giá trị riêng không cực đoan. **Isolation Forest** nhìn các điểm dễ bị cô lập trong nhiều lần phân chia ngẫu nhiên, thường không cần giả định Gaussian nhưng có blindspots đối với context và quan hệ chéo tinh tế. Cả hai cần feature engineering, train/calibration/test đúng thời gian, ngưỡng rõ và data-quality gate. Điểm score cao **không đồng nghĩa** sự cố thật, nhãn gian lận hay causal explanation; chỉ có kiểm tra nguồn, so nhóm tương đồng và bằng chứng điều tra mới chuyển **ứng viên bất thường** thành kết luận hành động.

Trong **DATA_ANALYTICS**, hãy luôn đưa ra **số quan sát đủ điều kiện, chất lượng nguồn, mô hình/threshold version, mức ảnh hưởng và giới hạn nhãn** cùng kết quả, để phát hiện bất thường trở thành **khuyến nghị có căn cứ thay vì nhầm lẫn hiếm gặp với sự cố đã được chứng minh.**
