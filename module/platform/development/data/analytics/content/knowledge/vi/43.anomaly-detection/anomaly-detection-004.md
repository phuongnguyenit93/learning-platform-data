# Sử dụng control chart theo điều kiện và giả định phù hợp

## Mục tiêu học tập

Trong chương **Phát hiện bất thường** của module **DATA_ANALYTICS**, người phân tích phải phân biệt ba việc rất khác nhau:

1. **Mô tả:** Một chỉ số hôm nay cao hơn trung bình tháng trước.
2. **Phát hiện tín hiệu:** Chỉ số vượt mức biến thiên dự kiến của một quy trình được xem là ổn định theo mô hình/giả định đã chốt.
3. **Chẩn đoán nguyên nhân:** Chứng minh hoặc tìm bằng chứng vì sao chỉ số thay đổi, có nên can thiệp và đánh giá can thiệp như thế nào.

**Control chart (biểu đồ kiểm soát thống kê/SPC)** chủ yếu phục vụ việc thứ hai. Nó không tự cho biết một quan sát cao là lỗi hệ thống, một nhân viên làm kém hay một chiến dịch đã tạo hiệu quả.

Bài học đặt câu hỏi:

> **Khi nào sử dụng control chart, chọn loại nào theo đại lượng và cấu trúc dữ liệu, tính giới hạn kiểm soát ra sao, và phản ứng thế nào trước một điểm phát tín hiệu mà không đánh đồng với vi phạm mục tiêu kinh doanh?**

Sau bài, bạn có thể:

- Phân biệt **common-cause variation** và **special-cause signals** mà không quy ngay special cause thành lỗi hay causal effect.
- Xác định **đơn vị quan sát, rational subgroup, mẫu số, cơ hội phát sinh lỗi, tần suất, điều kiện ổn định và phase I/II**.
- Chọn hợp lý **I–MR, X̄–R, X̄–S, p/np và c/u**; biết khi nào nên xem biến thể hoặc mô hình khác.
- Tính thủ công giới hạn **±3 sigma** và hiểu hệ số từ moving range hoặc subgroup range.
- Nhận biết **control limits** không phải **specification limits, SLA hoặc khoảng tin cậy cho mean**.
- Dùng mẫu số biến động đúng cách cho **p/u charts**, không vẽ một đường limit cố định khi variance thay đổi theo mẫu số.
- Kiểm tra độc lập gần đúng, phân phối Binomial/Poisson, quá phân tán, seasonality, case mix và autocorrelation.
- Thiết kế baseline phase I, giám sát phase II, freeze limits, quy tắc signal, action owner, false-alarm burden và process-change audit trail.
- Thực hành ba tình huống giả lập: **20+4 ngày xử lý**, **20+4 tuần tỷ lệ đơn vị lỗi**, **8+1 kỳ số lỗi trên exposure**, bổ sung ví dụ X̄–R và c chart độc lập.
- Viết code **Python/pandas**, **base R** và ví dụ SQL PostgreSQL chuẩn bị dữ liệu, tự kiểm tra số học và giới hạn.
- Tạo quy trình phản hồi bất thường và trình bày khuyến nghị kinh doanh có căn cứ.

> **Toàn bộ quy trình và số liệu trong bài đều là giả lập phục vụ học tập**, không phải chỉ số nội bộ của Rental App. Không có ghi chú nội dung đặc biệt được cung cấp. Các phương pháp phục vụ giám sát dữ liệu đã chọn; việc đánh giá tác động nhân quả của thay đổi quy trình vẫn cần thiết kế phân tích riêng.

## 1. Từ “số khác thường” đến câu hỏi SPC có thể trả lời

Giả sử thời gian xử lý một hồ sơ thường quanh **41 phút**, hôm nay là **49 phút**. Có thể đã có lỗi, nhưng cũng có thể hồ sơ phức tạp hơn, nhân viên mới, hệ thống chậm, thời gian đo thay đổi hoặc dao động tự nhiên.

Một control chart hữu ích cần xác định rõ:

- **Đơn vị:** hồ sơ, giao dịch, ca, giờ hay tuần?
- **Metric:** thời gian liên tục, tỷ lệ đơn vị fail hay số lỗi?
- **Quy trình:** cùng loại hồ sơ, cùng SLA/QA rubric, cùng hệ thống ghi nhận?
- **Cơ chế sinh biến động:** xấp xỉ normal/independent, Binomial, Poisson hay có overdispersion?
- **Baseline ổn định:** dữ liệu nào được phép dùng để ước lượng centerline và limits?
- **Quy tắc signal:** vượt 3σ, run/zone rules hay kết hợp?
- **Hành động:** ai điều tra, kiểm log gì, khi nào dừng can thiệp hoặc thay baseline?

**SPC phù hợp nhất khi ta muốn giám sát một quy trình lặp lại** và có thể định nghĩa một baseline có ý nghĩa. Nếu chuỗi biến động theo cơ chế mùa vụ mạnh hoặc đổi chế độ liên tục, việc đặt một đường ±3σ quanh một mean toàn kỳ có thể gây cảnh báo sai.

### 1.1. Hai loại biến động

| Khái niệm | Diễn giải | Ví dụ |
| --- | --- | --- |
| **Common cause** | Biến thiên thường lệ do hệ thống đang vận hành | Mỗi ngày chênh vài phút do nhiều nhân tố nhỏ |
| **Special-cause signal** | Quan sát hoặc pattern không phù hợp với mức biến thiên kỳ vọng dưới baseline đã chốt | Thời gian một ngày vượt UCL |
| **Root cause** | Cơ chế được điều tra, có bằng chứng độc lập | Sự cố đồng bộ hoặc thay đổi định nghĩa tính giờ |
| **Business breach** | Vi phạm mục tiêu/SLA/spec | Thời gian >45 phút |
| **Data incident** | Dữ liệu thu thập/ETL sai | Log duplicate hoặc missing |

Một signal **không đồng nghĩa** đã tìm thấy root cause. Ngược lại, một SLA breach có thể **không** phải special-cause signal nếu toàn bộ quy trình đang ổn định nhưng thường xuyên không đạt yêu cầu.

### 1.2. Ví dụ “ổn định nhưng không đủ tốt”

Nếu quy trình ổn định quanh thời gian xử lý **50 phút**, giới hạn kiểm soát khoảng **44–56 phút**, còn SLA yêu cầu **≤40 phút**, hầu hết điểm có thể nằm trong control limits nhưng **hầu hết đều vi phạm SLA**. Điều đó cho thấy cần **thay đổi năng lực/quy trình**, không phải chờ có special-cause signal.

**Control limits mô tả biến thiên quy trình; specification limits xác định mức chấp nhận của kinh doanh.**

## 2. Dữ liệu và measurement contract: nền tảng của một biểu đồ đúng

Một control chart không thể cứu measurement contract sai. Ví dụ “tỷ lệ lỗi ngày” có thể là:

- Số lỗi trên tổng giao dịch.
- Số giao dịch có ít nhất một lỗi / tổng giao dịch.
- Số lỗi trên mỗi 100 cơ hội kiểm tra.
- Số sự cố bị phát hiện / số lượt audit.

Bốn đại lượng có **mẫu số và giả định phân phối khác nhau**.

### 2.1. Trường nên khóa trước khi vẽ

| Thành phần | Ví dụ | Rủi ro |
| --- | --- | --- |
| Business entity | `work_unit_id` | Một unit bị đếm nhiều lần vì rework |
| Metric definition | Một unit fail first QA nếu ≥1 critical/major defect | Đổi rubric làm đổi tỷ lệ |
| Event time | `first_qa_at` | Dùng `updated_at` sai kỳ |
| Reporting period | Một tuần ISO hoặc bảy ngày bắt đầu T2 | Trộn tuần ngắn/dài |
| Eligible population | Tất cả units có first QA đủ maturity | Loại units khó khỏi denominator |
| Exposure | Tổng số cơ hội quan sát lỗi | Không cùng chuẩn giữa các kỳ |
| Sample size | \(n_i\) số eligible units của kỳ i | Biến động n bị bỏ qua |
| Process grouping | Team, work class, kênh, thị trường | Case mix gây tín hiệu giả |
| Measurement system | QA rubric, agent, tool version | Observer bias/mismeasurement |
| Baseline phase | W1–W20, đã kiểm tra process stability | Trộn incidents vào baseline |
| Monitoring phase | W21 trở đi, limits frozen | Tự chỉnh limits sau alarm |
| Chart version | Phương pháp + tham số + data cutoff | Không truy vết được alerts |

### 2.2. Grain trước khi tổng hợp

- **Individual chart:** một phép đo liên tục cho mỗi time point, với khoảng thời gian và logic sampling đã khóa.
- **X̄–R/X̄–S chart:** một **subgroup** chứa nhiều phép đo của các work units lấy gần nhau trong cùng điều kiện.
- **p chart:** mỗi kỳ có \(n_i\) **units**, trong đó \(d_i\) units fail; một unit fail nhiều lỗi vẫn chỉ tính một defective unit.
- **np chart:** số defective units khi \(n\) gần như cố định và thiết kế yêu cầu giữ đúng n.
- **c chart:** số **defects/events** trên một đơn vị cơ hội **cố định**.
- **u chart:** số defects trên một **exposure** có thể thay đổi; một unit có thể có nhiều lỗi.

Không join raw QA events × labor activities rồi `COUNT(*)` để tính số defective units: quan hệ many-to-many sẽ nhân số liệu. Phải gom về đúng `work_unit_id` rồi tính indicator.

## 3. Chọn control chart theo kiểu dữ liệu và sampling

| Dữ liệu | Kích thước nhóm | Chart cơ bản | Giả định chính |
| --- | --- | --- | --- |
| Đo liên tục một lần tại mỗi thời điểm | \(n=1\) | **I–MR** | Stable level, short-term variation từ MR; dependence không quá mạnh |
| Đo liên tục trong các rational subgroups nhỏ | \(2\le n\lesssim10\), n cố định | **X̄–R** | Trong subgroup biến thiên tương đối đồng nhất, distribution thích hợp |
| Đo liên tục trong subgroups lớn hơn | Thường \(n\ge10\), n cố định | **X̄–S** | Dùng within-subgroup SD thay range; constants phụ thuộc n |
| Unit defective / total units | \(n_i\) có thể đổi | **p** | Binomial gần đúng, denominator rõ, independence/dispersion phù hợp |
| Số defective units | n cố định | **np** | Binomial, constant n |
| Số defects trên diện tích/thời gian/cơ hội cố định | Exposure cố định | **c** | Poisson, equal opportunity, var≈mean |
| Số defects trên exposure thay đổi | Exposure \(E_i\) đổi | **u** | Poisson conditional on exposure, rate ổn định |
| Time between rare events | Interval giữa incidents | **g/t-type** hoặc survival chart | Rare-event mechanism, censoring và exposure đúng |
| Shift nhỏ cần phát hiện sớm | Dữ liệu hợp lệ theo từng method | **EWMA/CUSUM** | Cần tuning/ARL evaluation và assumptions rõ |

Đây là **bảng khởi đầu**, không phải máy chọn chart tuyệt đối. Nếu quá phân tán, autocorrelation, strong seasonality hoặc nhiều zero, cần điều chỉnh mô hình/thống kê chứ không “ép” p/u chart cơ bản.

### 3.1. Câu hỏi ra quyết định quan trọng

1. Metric là continuous hay counts?
2. Counts là **defective units** hay **number of defects**?
3. Mỗi kỳ có **mẫu số/exposure tương đương** không?
4. Có rational subgroups hay chỉ một phép đo?
5. Distribution/independence/variance assumptions phù hợp không?
6. Có đủ baseline để ước lượng stable limits không?
7. Có costs và owner cho false alarms không?

### 3.2. np và c chỉ khi mẫu số/cơ hội thật sự cố định

Nếu tuần A có 100 hồ sơ, tuần B có 200 hồ sơ, việc vẽ **số defective units** rồi dùng một horizontal limit duy nhất dễ cho rằng tuần B bất thường chỉ vì **có nhiều cơ hội phát sinh lỗi hơn**.

Đổi sang **p** và giới hạn riêng từng \(n_i\). Tương tự, khi số trang QA, giờ vận hành hoặc số điểm kiểm tra khác nhau, **u** thường hợp lý hơn c.

## 4. Rational subgroups: lấy nhóm có ý nghĩa vận hành

Trong X̄–R/X̄–S, **rational subgroup** là nhóm quan sát được lấy dưới điều kiện đủ gần nhau để variation **within subgroup** phản ánh biến động ngắn hạn thông thường; variation **between subgroups** giúp phát hiện thay đổi quy trình.

Ví dụ:

- Mỗi 2 giờ lấy ngẫu nhiên **5 hồ sơ cùng work class và cùng QA rubric**.
- Một subgroup không được gom 3 hồ sơ dễ ca sáng với 2 hồ sơ phức tạp ca đêm chỉ vì vừa đủ 5.
- Không chọn chỉ các hồ sơ đạt SLA hoặc được review thành công.
- Nếu sampling trong subgroup làm data phụ thuộc mạnh hoặc có nhiều máy/người khác nhau, phải đánh giá cấu trúc phân cấp.

**Không tạo subgroups sau khi nhìn outcome để làm chart đẹp.** Quy tắc membership nên có trước khi thu dữ liệu, nếu không signals có thể phản ánh việc thay đổi cách chia nhóm.

### 4.1. Within và between variation

Với subgroup \(i\), size \(n\):

\[
\bar X_i=\frac1n\sum_{j=1}^n X_{ij},\qquad
R_i=\max_j X_{ij}-\min_j X_{ij}.
\]

Các subgroup mean biến động vì sampling noise và thay đổi between groups. R chart theo dõi **within-subgroup dispersion**, còn X̄ chart theo dõi **process center**. **Phải xem dispersion chart trước khi diễn giải mean chart**, vì một thay đổi variance làm limits của mean chart kém tin cậy.

## 5. Control limits, centerline và ba sigma

Giả sử một thống kê chart \(T_i\) có baseline expected center \(\mu_T\) và baseline standard deviation \(\sigma_T\). Limits kiểu Shewhart:

\[
\boxed{CL=\mu_T,\quad UCL=\mu_T+3\sigma_T,\quad LCL=\mu_T-3\sigma_T.}
\]

Với tỷ lệ/đếm, limits có thể được **clamp về miền hợp lệ**: 0≤p≤1, counts≥0.

Một điểm \(T_i>UCL_i\) hoặc \(T_i<LCL_i\) là **signal theo rule đã chọn**, không phải probability rằng nhân viên có lỗi.

### 5.1. Tại sao ±3σ?

Nếu \(T_i\) thực sự độc lập, normal với mean và sigma **đã biết**, xác suất một quan sát nằm ngoài hai phía ±3σ khoảng:

\[
P(|Z|>3)\approx0{,}0027=0{,}27\%.
\]

Trung bình số quan sát chờ tín hiệu khi in-control:

\[
ARL_0\approx1/0{,}0027\approx370.
\]

**Các con số trên chỉ minh họa cho một điểm normal, independent và parameters đã biết**. Ước lượng center/limits từ dữ liệu, dependence, discrete counts và thêm run rules làm false-alarm rate khác đi.

### 5.2. Một chart dài có thể phát tín hiệu dù process không đổi

Dưới giả định độc lập normal và limits biết chính xác, xác suất **ít nhất một** điểm vượt 3σ trong 100 điểm:

\[
1-(1-0{,}0027)^{100}\approx\boxed{23{,}7\%}.
\]

Vì thế **không phải mỗi signal đều là incident**. Cần runbook xem data quality, context, severity và cost phản hồi. Thêm 10 chart độc lập và nhiều run rules tăng alert load thêm nữa.

### 5.3. Khác biệt với confidence interval và spec limits

| Loại khoảng | Mục đích |
| --- | --- |
| **Control limits** | Phát hiện thống kê quy trình có vẻ rời baseline ổn định |
| **CI của mean** | Ước lượng uncertainty của một tham số population |
| **Prediction interval** | Khoảng dự kiến cho giá trị tương lai theo model |
| **Tolerance interval** | Che phủ một tỷ lệ population với độ tin cậy cho trước |
| **Specification/SLA** | Giới hạn do business/engineering yêu cầu |
| **Alert policy threshold** | Điều kiện operational phải kiểm tra/điều tra |

Giới hạn kiểm soát **không lấy từ SLA 45 phút** và cũng không thể khẳng định process đạt yêu cầu chỉ vì điểm nằm trong UCL.

## 6. Phase I và Phase II: không tự động cập nhật limits mỗi kỳ

### 6.1. Phase I — Lập và kiểm baseline

- Chọn dữ liệu ở chế độ vận hành đủ **tương đồng** với mục tiêu giám sát.
- Xác minh completeness, metric definition, sampling logic, period granularity.
- Vẽ chart tạm để tìm dấu hiệu unstable process.
- Điều tra special causes được ghi nhận; **không xóa điểm bất thường chỉ vì muốn limits nhỏ hơn**.
- Khi có root-cause đã xác nhận và chính sách audit rõ, cân nhắc phân đoạn baseline hoặc sửa measurement system.
- Ước lượng parameters và **freeze** chart version khi ổn định.

Heuristic thường thấy là **khoảng 20–25 subgroups** để có bước đầu kiểm limits cho variable charts, nhưng **không phải ngưỡng đủ chứng minh stability**. Với rare events/mẫu nhỏ, cần nhiều hơn hoặc phương pháp khác; chất lượng baseline quan trọng hơn một số lượng cố định.

### 6.2. Phase II — Theo dõi quy trình hiện tại

- Dùng **centerline và giới hạn từ Phase I đã đóng băng**.
- Chấm các observations mới vào chart mà **không dùng chúng để ước lượng lại baseline ngay lập tức**.
- Khi có signal, xác minh nguồn, phân loại severity và điều tra.
- Nếu đã có **process change bền vững và được xác minh**, thiết kế một baseline/version mới có audit trail; không gộp các regimes rồi làm mờ thay đổi.

**Không kéo đường UCL lên sau một tuần xấu**: làm vậy “hợp thức hóa” signal bằng chính dữ liệu cần giám sát.

### 6.3. Khi baseline chưa ổn định

Nếu Phase I đã có pattern dài hạn, seasonality mạnh hoặc các lần đổi policy chưa đánh dấu, việc tính CL/UCL một lần rồi gọi “in control” là không đáng tin. Cần:

- Chẩn đoán biến đo, subgroups, event taxonomy.
- Phân đoạn theo chế độ/quy trình có cơ sở nghiệp vụ.
- Hoặc mô hình trend/seasonality/exposure và kiểm **residuals**.
- Đảm bảo phần dư đủ điều kiện trước khi áp dụng chart lên residuals (tránh fitted-residual reuse làm đánh giá quá tự tin).

## 7. I–MR chart: khi chỉ có một đo liên tục mỗi kỳ

**Individuals (I)** dùng \(x_i\), **Moving Range (MR)** của hai quan sát liên tiếp:

\[
MR_i=|x_i-x_{i-1}|,\quad i=2,\ldots,m.
\]

Với baseline size \(m\):

\[
\bar x=\frac1m\sum_{i=1}^m x_i,\qquad
\overline{MR}=\frac1{m-1}\sum_{i=2}^m MR_i.
\]

Cho moving range length 2, hệ số \(d_2\approx1{,}128\). Ước lượng short-term sigma:

\[
\hat\sigma_{within}\approx\frac{\overline{MR}}{1{,}128}.
\]

Limits Individuals:

\[
\boxed{
CL_I=\bar x,\quad
UCL_I=\bar x+2{,}66\overline{MR},\quad
LCL_I=\bar x-2{,}66\overline{MR}.
}
\]

Limits MR length 2:

\[
\boxed{
CL_{MR}=\overline{MR},\quad
UCL_{MR}=3{,}267\overline{MR},\quad
LCL_{MR}=0.
}
\]

Các constants **2,66 và 3,267** là xấp xỉ từ distribution range normal và cỡ moving subgroup 2, **không phải hằng số phổ quát** cho mọi loại dữ liệu.

### 7.1. Điều kiện phù hợp

- Dữ liệu đo liên tục trên **cùng đơn vị**, một observation đúng mỗi kỳ.
- Quy trình tương đối ổn định và observations không bị strong serial correlation.
- Baseline nằm trong chế độ vận hành đồng nhất, không trộn weekdays/teams khác hẳn.
- Phân phối không quá lệch/extreme so với giả định làm chart bị sai calibration.
- MR dùng **các observations liên tiếp thực sự**, không nối qua data gap dài hoặc ghép hai quy trình khác nhau.

Nếu quá nhiều 0, heavy tails, seasonality hoặc trend, không vội dùng Individuals limits để tuyên bố incidents; cần xem transform, regression adjustment hoặc alternative chart.

## 8. Case A: thời gian xử lý giả lập (I–MR)

**Case A độc lập** với các cases p/u/c phía sau. Metric giả lập là thời gian xử lý (phút) của **một hồ sơ tham chiếu cùng class/QA rubric mỗi ngày**, có một phép đo/day. Ngày 1–20 là baseline candidate, ngày 21–24 là monitoring.

### 8.1. Toàn bộ dữ liệu

| Ngày | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Phút** | 41 | 40 | 43 | 42 | 39 | 42 | 41 | 44 | 41 | 42 |

| Ngày | 11 | 12 | 13 | 14 | 15 | 16 | 17 | 18 | 19 | 20 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Phút** | 40 | 43 | 42 | 41 | 39 | 43 | 41 | 42 | 40 | 41 |

Giám sát:

| Ngày | **21** | **22** | **23** | **24** |
| --- | ---: | ---: | ---: | ---: |
| Phút | **41** | **49** | **40** | **38** |

**Giả định minh họa**: measurement system và work class không đổi; chưa phát hiện trend/seasonality/autocorrelation đáng kể trong baseline nhỏ. Trong thực tế cần kiểm, không nên suy từ 20 số.

### 8.2. Centerline và MR

Tổng ngày 1–20:

\[
\sum x_i=\boxed{827},\quad m=20,\quad
\boxed{\bar x=827/20=41{,}35\text{ phút}}.
\]

19 moving ranges:

\[
(1,3,1,3,3,1,3,3,1,2,3,1,1,2,4,2,1,2,1).
\]

\[
\sum MR_i=\boxed{38},\quad
\boxed{\overline{MR}=38/19=2\text{ phút}}.
\]

Sigma estimate:

\[
\hat\sigma\approx2/1{,}128=\boxed{1{,}773\text{ phút}}.
\]

### 8.3. Limits I và MR từ baseline 20 ngày

\[
UCL_I=41{,}35+2{,}66(2)=\boxed{46{,}67}.
\]

\[
LCL_I=41{,}35-2{,}66(2)=\boxed{36{,}03}.
\]

\[
CL_{MR}=2,\quad UCL_{MR}=3{,}267(2)=\boxed{6{,}534},\quad LCL_{MR}=0.
\]

Giữ nguyên các limits này cho ngày 21–24, không cập nhật \(\bar x\) hoặc \(\overline{MR}\) bằng ngày 22=49.

### 8.4. Đọc tín hiệu

| Ngày | Giá trị | So với I limits [36,03;46,67] | Diễn giải |
| --- | ---: | --- | --- |
| 21 | 41 | Trong limits | Chưa signal theo rule một điểm |
| **22** | **49** | **Vượt UCL 46,67** | **Signal** |
| 23 | 40 | Trong limits | Chưa signal I; nhưng MR từ 49→40 là **9** |
| 24 | 38 | Trong limits | Không signal I một điểm |

MR 21→22: \(|49-41|=\boxed{8}\), vượt UCL MR 6,534. MR 22→23: \(|40-49|=\boxed{9}\), cũng vượt. **Vì vậy cả I và MR charts phát tín hiệu quanh ngày 22.**

**Không kết luận** nguyên nhân là nhân viên sai. Thứ tự điều tra:

1. Kiểm event timestamps, xử lý thiếu log/duplicate và định nghĩa phút.
2. Kiểm hồ sơ ngày 22 có cùng complexity/case mix không.
3. Kiểm service downtime, queue, staffing, ticket escalation.
4. Xác minh measurement system (bấm giờ, chuyển ca).
5. Chỉ sau đó đưa ra corrective action phù hợp.

**Không tự bỏ ngày 22 để tính limits mới**: nếu có confirmed special cause và chính sách loại outlier hợp lệ, phải ghi lý do và chart version.

### 8.5. Khi tính MR qua ranh giới baseline/monitoring

MR 21 được so với observation ngày 20 (41→41), đúng vì hai điểm liên tiếp cùng process. Khi có ngày nghỉ không được đo hoặc process version thay đổi giữa ngày 20–21, MR tại boundary có thể không đại diện short-term variation. Cần **cờ gap/version** thay vì nối mù.

## 9. X̄–R và X̄–S: nhiều phép đo trong một subgroup

Nếu mỗi ca lấy **5 hồ sơ gần nhau**, một Individuals chart cho subgroup mean có thể không dùng đúng dispersion; nên xem X̄–R hoặc X̄–S.

Với subgroups \(i=1,\ldots,k\), mỗi subgroup size n cố định:

\[
\overline{\overline X}=\frac1k\sum_i\bar X_i,\qquad
\bar R=\frac1k\sum_i R_i.
\]

X̄–R limits:

\[
\boxed{
UCL_{\bar X}=\overline{\overline X}+A_2\bar R,\quad
LCL_{\bar X}=\overline{\overline X}-A_2\bar R.
}
\]

R limits:

\[
\boxed{
UCL_R=D_4\bar R,\quad
LCL_R=D_3\bar R.
}
\]

Hệ số \(A_2,D_3,D_4\) phụ thuộc **size n**; không lấy constants của n=5 dùng cho n=3, n=10 hoặc subgroups có missing.

### 9.1. Ví dụ X̄–R độc lập với Case A

Giả lập **5 subgroups**, mỗi subgroup có **5 phép đo**, sau khi tính đã có:

\[
\bar X_i=(10{,}2,\ 10{,}0,\ 10{,}4,\ 9{,}8,\ 10{,}1)
\]

\[
R_i=(2,\ 3,\ 2,\ 3,\ 2).
\]

\[
\overline{\overline X}=\boxed{10{,}1},\qquad
\bar R=\boxed{2{,}4}.
\]

Với n=5, constants tiêu chuẩn xấp xỉ:

\[
A_2=0{,}577,\quad D_3=0,\quad D_4=2{,}114.
\]

Nên:

\[
UCL_{\bar X}=10{,}1+0{,}577(2{,}4)=\boxed{11{,}4848},
\]

\[
LCL_{\bar X}=10{,}1-0{,}577(2{,}4)=\boxed{8{,}7152}.
\]

\[
UCL_R=2{,}114(2{,}4)=\boxed{5{,}0736},\quad LCL_R=0.
\]

**Quan trọng:** chỉ có **5 subgroups**, không đủ để tuyên bố Phase I đã thiết lập limits đáng tin trong vận hành. Đây là bài **kiểm công thức**, không phải approval để triển khai production SPC.

### 9.2. X̄–S khi n lớn

Với subgroups lớn, sample SD \(s_i\) thường ổn định/hiệu quả hơn sample range. X̄–S dùng \(\bar s\) và constants \(A_3,B_3,B_4\) theo n:

\[
UCL_{\bar X}=\overline{\overline X}+A_3\bar s,\qquad
LCL_{\bar X}=\overline{\overline X}-A_3\bar s,
\]

\[
UCL_S=B_4\bar s,\qquad
LCL_S=B_3\bar s.
\]

Phải lấy constants đúng nguồn/size và kiểm within-subgroup distribution. Nếu subgroup sizes thay đổi, không dùng một constant bộ n cố định; cân nhắc thiết kế lại sampling hoặc công thức theo n_i.

## 10. p/np charts: số đơn vị lỗi, không phải số lỗi

Cho kỳ i:

- \(n_i\): số units đủ điều kiện, đã được quan sát với một rule QA ổn định.
- \(d_i\): số unique units có **ít nhất một lỗi**.
- \(p_i=d_i/n_i\): tỷ lệ defective units.

Baseline weighted proportion:

\[
\boxed{
\bar p=\frac{\sum_i d_i}{\sum_i n_i}.
}
\]

Không lấy mean của các tỷ lệ \(p_i\) nếu \(n_i\) khác nhau, trừ khi có mục đích khác và được ghi rõ.

Giới hạn p chart kiểu normal approximation:

\[
\boxed{
UCL_{p,i}=\min\left(1,\bar p+
3\sqrt{\frac{\bar p(1-\bar p)}{n_i}}\right)
}
\]

\[
\boxed{
LCL_{p,i}=\max\left(0,\bar p-
3\sqrt{\frac{\bar p(1-\bar p)}{n_i}}\right).
}
\]

### 10.1. Điều kiện Binomial

- Với mỗi unit một outcome fail/pass được định nghĩa rõ.
- \(n_i\) biết chính xác; \(d_i\le n_i\).
- Conditional on n, các units xấp xỉ independent/exchangeable với cùng cơ hội fail.
- Một probability \(\bar p\) tương đối ổn định trong baseline.
- Không có strong clustering/correlation, case-mix shifts hoặc overdispersion chưa xử lý.
- Normal approximation hợp lý với counts không quá nhỏ và p không quá gần 0 hoặc 1.

Nếu \(n_i\bar p\) hoặc \(n_i(1-\bar p)\) nhỏ, giới hạn ±3σ **có thể có false-alarm properties khác mong muốn**. Cân nhắc **exact-binomial control limits**, model-based charts hoặc grouping/longer aggregation; không ép counts vào normal rồi gắn nhãn p-value cố định.

### 10.2. np chart với n cố định

Nếu n không đổi qua kỳ:

\[
CL_{np}=n\bar p,
\]

\[
UCL_{np}=n\bar p+3\sqrt{n\bar p(1-\bar p)},
\]

\[
LCL_{np}=\max(0,n\bar p-3\sqrt{n\bar p(1-\bar p)}).
\]

Chart np kiểm số units fail thay vì proportion. Nếu n thay đổi, **p chart** thường phù hợp hơn; người xem không nên so raw counts của tuần 100 units với tuần 200 units rồi gọi biến động process.


## 11. Case B: p chart với mẫu số thay đổi

**Case B độc lập** với thời gian xử lý ở Case A. Metric: **unique work units bị fail lần QA đầu / số work units đủ điều kiện được QA lần đầu trong tuần**. Mỗi unit có outcome fail/pass; giả sử đã theo dõi đủ maturity, QA rubric không đổi và không có unit bị mất khỏi mẫu vì bị chặn.

### 11.1. Dữ liệu baseline 20 tuần

| Tuần | \(n_i\) eligible | \(d_i\) defective | \(p_i\) |
| --- | ---: | ---: | ---: |
| 1 | 120 | 6 | 5,00% |
| 2 | 160 | 9 | 5,625% |
| 3 | 140 | 7 | 5,00% |
| 4 | 180 | 10 | 5,556% |
| 5 | 130 | 7 | 5,385% |
| 6 | 170 | 8 | 4,706% |
| 7 | 150 | 9 | 6,00% |
| 8 | 200 | 11 | 5,50% |
| 9 | 120 | 5 | 4,167% |
| 10 | 160 | 8 | 5,00% |
| 11 | 140 | 7 | 5,00% |
| 12 | 180 | 8 | 4,444% |
| 13 | 130 | 8 | 6,154% |
| 14 | 170 | 9 | 5,294% |
| 15 | 150 | 7 | 4,667% |
| 16 | 200 | 10 | 5,00% |
| 17 | 120 | 6 | 5,00% |
| 18 | 160 | 9 | 5,625% |
| 19 | 140 | 6 | 4,286% |
| 20 | 180 | 9 | 5,00% |
| **Tổng** | **3.100** | **159** | **5,129%** |

Lưu ý tổng số units \(n_i\) **khác nhau**, 120–200; các tỷ lệ riêng không nên lấy trung bình đều để làm baseline chart vì kỳ 120 units không cung cấp cùng lượng thông tin với kỳ 200 units.

### 11.2. Centerline weighted

\[
\boxed{
\bar p=\frac{159}{3100}
\approx0{,}0512903=5{,}129\%.
}
\]

Giới hạn ±3σ của p chart phụ thuộc sample size.

**Với n=200:**

\[
SE=\sqrt{\frac{0{,}0512903(1-0{,}0512903)}{200}}
\approx0{,}015598.
\]

\[
UCL_{200}\approx0{,}0512903+3(0{,}015598)
=\boxed{0{,}098084=9{,}8084\%}.
\]

\[
LCL_{200}\approx0{,}0512903-3(0{,}015598)
=\boxed{0{,}004496=0{,}4496\%}.
\]

**Với n=80:**

\[
UCL_{80}\approx\boxed{0{,}125278=12{,}5278\%},
\quad LCL_{80}=\boxed{0}.
\]

Tỷ lệ 11% có thể signal nếu n=200 nhưng không signal với n=80 theo giới hạn normal approximation trên. **Đó là điều tự nhiên do uncertainty khác nhau**, không phải chart hai tiêu chuẩn.

### 11.3. Dữ liệu monitoring W21–W24

| Tuần | Eligible \(n_i\) | Defective \(d_i\) | \(p_i\) | LCL | UCL | Vượt limit? |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| **W21** | **200** | **25** | **12,50%** | 0,4496% | **9,8084%** | **Có, phía trên** |
| W22 | 80 | 5 | 6,25% | 0% | 12,5278% | Không |
| W23 | 160 | 8 | 5,00% | 0% | 10,3608% | Không |
| W24 | 120 | 0 | 0% | 0% | 11,1701% | Không theo rule vượt limit strict |

**W21:** \(25/200=12{,}5\%>9{,}8084\%\), một signal cần điều tra. Không được cập nhật \(\bar p\) bằng 25 defective units của W21 để làm nới UCL.

**W24:** tỷ lệ 0% nằm **đúng tại LCL bị clamp về 0** nên không vượt limit theo rule strict. Tuy nhiên trong Binomial với p=159/3100 và n=120, xác suất **0 defective units** xấp xỉ:

\[
P(D=0)=(1-\bar p)^{120}\approx\boxed{0{,}001803}.
\]

Con số này rất nhỏ; **normal-approximation p chart với lower limit bị clamp có thể bỏ sót tín hiệu thấp bất thường**. Chẳng hạn, nếu quy tắc exact **một phía** đã chốt ngưỡng tail 0,0027 thì 0,001803 sẽ phát tín hiệu; nhưng dưới quy tắc **hai phía chia đều** tổng alpha 0,0027 (mỗi tail 0,00135), nó **chưa vượt ngưỡng phía dưới**. Với n nhỏ, tỷ lệ sát 0 hoặc quyết định quan trọng về phía thấp, phải chọn exact-binomial tail/limits và kiểm false-alarm **trước khi xem kết quả**. Không biến một mức p-value thành xác suất “cải tiến có thật”.

### 11.4. Dữ liệu mới bị ảnh hưởng bởi composition?

Giả sử tuần 21 có nhiều hồ sơ khó hơn hoặc rubric QA được siết chặt. Một p chart gộp trên n=200 có thể signal dù **within-class failure probability không đổi**.

Checklist:

- Tách tỷ lệ lỗi theo **predefined work class** và cùng QA rule.
- Vẽ phase baseline cho homogeneous processes hoặc xem risk-adjusted chart.
- Kiểm tra case mix, team distribution và source freshness.
- Không tự chuẩn hóa bằng một biến **phát sinh sau outcome**.
- Nếu thay đổi policy/process version, không trộn baseline cũ và mới như một stable process.

**Mục tiêu SPC là phát tín hiệu cần điều tra**, không xác định nguyên nhân của 25 defective units.

### 11.5. Overdispersion

Dưới Binomial baseline:

\[
Var(D_i\mid n_i)=n_i\bar p(1-\bar p).
\]

Nếu units cùng nhóm/ca có sự phụ thuộc hoặc probability thay đổi theo team, empirical variation có thể **lớn hơn** variance Binomial. Khi đó p chart thường có **quá nhiều false alerts**.

Các lựa chọn có điều kiện:

- Chia/chuẩn hóa process theo risk/case mix hợp lệ.
- Dùng **beta-binomial** hoặc hierarchical model để diễn đạt heterogeneity nếu phù hợp.
- Cân nhắc **Laney p′** (dùng standardization và between-subgroup dispersion) sau khi kiểm tra assumptions và đủ subgroups.
- Kiểm tra serial correlation và dispersion chứ không tự nới limits để xóa alerts.

Laney p′ không phải “nút sửa chart luôn đúng”; một số overdispersion có thể đến từ process shift thực, và nới giới hạn mù quáng sẽ che tín hiệu cần điều tra.

## 12. c/u charts: đếm số lỗi và mức độ phơi nhiễm

### 12.1. Defective units khác defects

Một hồ sơ có 3 lỗi (ví dụ thiếu giấy tờ, sai mã, sai giá trị):

- p/np: **1 defective unit**.
- c/u: **3 defects**.

Không bao giờ dùng p chart cho \(d>n\) (vì “3 defects/1 unit” không phải proportion). Khi mỗi unit có nhiều cơ hội và số cơ hội khác nhau, cần tính exposure và dùng chart phù hợp.

### 12.2. c chart: cơ hội không đổi

Giả sử mỗi ca kiểm toán cùng **một tập tiêu chí, số units và exposure thiết kế cố định**, số defects \(c_i\) mỗi ca được giả định Poisson với rate \(\bar c\).

\[
CL_c=\bar c,\qquad
UCL_c=\bar c+3\sqrt{\bar c},\qquad
LCL_c=\max(0,\bar c-3\sqrt{\bar c}).
\]

Nếu exposure không cố định, count fluctuations tự nhiên tăng khi có nhiều opportunities. Khi đó c chart là lựa chọn kém; cần u chart hoặc count regression.

### 12.3. Case c chart độc lập: 16 ca chuẩn hóa

Giả lập số defects tại **16 ca có exposure như nhau**:

\[
(4,6,5,7,5,4,6,8,5,7,6,4,5,7,6,5).
\]

\[
\sum c_i=\boxed{90},\qquad
\bar c=90/16=\boxed{5{,}625}.
\]

\[
UCL_c=5{,}625+3\sqrt{5{,}625}
\approx\boxed{12{,}7401},
\]

\[
LCL_c=\max(0,5{,}625-3\sqrt{5{,}625})=\boxed{0}.
\]

Một ca monitoring có **15 defects** sẽ vượt UCL **12,7401** theo rule đã chọn.

**Cảnh báo:** 16 ca baseline chỉ đủ minh họa công thức, không đủ tự bảo đảm Poisson/equidispersion hoặc stable Phase I. Nếu counts rất nhỏ, exact Poisson tail limits có thể hợp hơn approximation 3σ.

### 12.4. u chart: exposure biến động

Với mỗi kỳ i:

- \(c_i\): số defects.
- \(E_i>0\): exposure, ví dụ 100, 200 giờ máy hoặc các “cơ hội chuẩn” hợp lệ.
- \(u_i=c_i/E_i\): defects/exposure.

\[
\boxed{\bar u=\frac{\sum c_i}{\sum E_i}.}
\]

Dưới Poisson \(C_i\mid E_i\sim Poisson(E_i\bar u)\):

\[
Var(u_i\mid E_i)=\frac{\bar u}{E_i}.
\]

Giới hạn:

\[
\boxed{
UCL_{u,i}=\bar u+3\sqrt{\frac{\bar u}{E_i}},
\quad
LCL_{u,i}=\max\left(0,\bar u-3\sqrt{\frac{\bar u}{E_i}}\right).
}
\]

Exposure cần có **đơn vị thực tế đúng và tương đương** giữa các kỳ; dùng “trên 100 units” chỉ là nhân u lên 100, phải nhân center và limits cùng hệ số.

## 13. Case C: u chart với số cơ hội kiểm khác nhau

**Case C độc lập** với A/B và c example. Giả lập số defects trên các “cơ hội kiểm chuẩn” qua **8 kỳ baseline**; một cơ hội kiểm có thể dẫn tới nhiều loại lỗi được đếm theo taxonomy đã chốt, với giả định Poisson có rate trên exposure tương đối đồng nhất.

| Kỳ | Exposure \(E_i\) | Defects \(c_i\) | Rate \(u_i=c_i/E_i\) |
| --- | ---: | ---: | ---: |
| 1 | 100 | 6 | 0,0600 |
| 2 | 80 | 4 | 0,0500 |
| 3 | 150 | 9 | 0,0600 |
| 4 | 120 | 9 | 0,0750 |
| 5 | 100 | 5 | 0,0500 |
| 6 | 140 | 8 | 0,0571 |
| 7 | 160 | 8 | 0,0500 |
| 8 | 90 | 6 | 0,0667 |
| **Tổng** | **940** | **55** | **0,05851** |

Weighted center:

\[
\boxed{\bar u=55/940\approx0{,}0585106
\text{ defects per exposure}}.
\]

Tức **khoảng 5,8511 defects/100 exposures**, nếu toàn bộ opportunities đồng nhất theo taxonomy đã chốt.

### 13.1. Giới hạn cho E=100

\[
UCL_{100}
=0{,}0585106+
3\sqrt{0{,}0585106/100}
\approx\boxed{0{,}131078}.
\]

\[
LCL_{100}=0.
\]

Một kỳ mới có **100 exposures và 18 defects**:

\[
u_{new}=18/100=\boxed{0{,}18}.
\]

Vì \(0{,}18>0{,}131078\), đó là **signal theo u chart**.

### 13.2. Vì sao không vẽ counts c chart?

Một kỳ có 160 exposure và 8 defects; kỳ khác có 80 exposure và 4 defects. Hai kỳ có **cùng rate 0,05**, dù counts khác gấp đôi. c chart trên counts không cùng cơ hội có thể nhìn một kỳ “cao hơn” do volume, không do process deterioration.

### 13.3. Lựa chọn exposure hợp lệ

Exposure có thể là:

- Số giờ máy hoạt động.
- Số trang tài liệu được kiểm tra nếu các trang có cơ hội phát sinh defect tương đương.
- Số work units × số checkpoints đã chuẩn hóa (nếu mỗi checkpoint thật sự tương đương).
- Số giao dịch kiểm tra ở cùng độ sâu và taxonomy.

**Không** dùng “số khách” làm exposure nếu số bước kiểm của khách A gấp 20 lần khách B mà không có hiệu chỉnh. Khi exposure không proportional với expected defects, giả định Poisson offset bị sai và u chart báo lệch.

### 13.4. Giới hạn khi ít baseline kỳ

8 kỳ baseline là quá ít để tự khẳng định stable process/Poisson fit. Ví dụ chỉ dạy đối soát. Trong thực tế, hãy thu thêm kỳ, xem variance vs mean/overdispersion, seasonality, dependence và khả năng exposure weighting trước khi freeze limits.

## 14. Điều kiện phân phối: normal, binomial, poisson không chỉ là nhãn

### 14.1. I–MR và X̄–R/S

- Limits thường dựa trên ước lượng dispersion của process ổn định, gần normal hoặc subgroup means xấp xỉ normal trong điều kiện thích hợp.
- Strong skew/heavy tails, autocorrelation, measurements bounded near zero có thể gây limits sai.
- Sampling rational subgroup, measurement consistency và within-subgroup variation quan trọng hơn “cứ chạy Shapiro test rồi chọn chart”.
- Với n lớn, Central Limit Theorem có thể giúp phân phối **subgroup mean** gần normal, nhưng không cứu time dependence hoặc process mix.

**Không lẫn normality của point observations với normality của subgroup mean** khi n lớn.

### 14.2. p/np Binomial

- Outcome defective là Bernoulli per eligible unit, \(0\le d\le n\).
- Var binomial tỷ lệ \(p(1-p)/n\).
- Nếu n nhỏ hoặc p sát 0/1, normal approximation có thể báo limit không phù hợp.
- Clustering và variable risk dẫn đến overdispersion và false alarms.

### 14.3. c/u Poisson

- Lỗi đếm trên cơ hội/exposure rõ, có thể có nhiều defects per unit.
- Mean count proportional với exposure, variance conditional ≈ mean.
- Severe zero inflation, contagion/clustering hoặc changing risk dẫn đến overdispersion.
- Khi expected count rất thấp, exact Poisson limits/rare-event charts đáng xét.
- Khi underlying rate thay đổi theo mùa vụ, cần stratification/risk adjustment hoặc time model.

### 14.4. Independence và serial correlation

Nếu dữ liệu liên tiếp có autocorrelation dương cao, moving range có thể **đánh giá thấp variance dài hạn**, khiến I chart có nhiều alerts; hoặc process nhiều shift/gián đoạn gây ước lượng sai. Với p/u chart, phụ thuộc theo ca/team cũng làm Binomial/Poisson variance không còn đúng.

Cần:

1. Plot time series và ACF/residuals.
2. So day-of-week, holidays, promotion cycles.
3. Chẩn đoán batch/cluster effects.
4. Cân nhắc chart theo homogeneous periods, model-based residual chart hoặc predictive monitoring có uncertainty calibrated.
5. **Không** lấy residuals fit bằng cả dữ liệu giám sát rồi dùng giới hạn từ chính nó mà tuyên bố “out-of-sample”.

### 14.5. Khi overdispersion hoặc underdispersion

Với p chart, có thể ước lượng dispersion factor từ standardized residuals; với u chart, dùng các biện pháp tương tự nhưng lựa chọn phải phù hợp data-generating process.

Nếu sample size đủ, **Laney p′/u′** có thể điều chỉnh khoảng giới hạn khi between-period dispersion khác giả định nominal. Tuy nhiên cần:

- Kiểm tra định nghĩa và independence trước.
- Ghi rõ method, baseline và sigma_z estimate.
- Hiểu tác động trade-off false alarms vs missed signals.
- Không biến overdispersion do **process bất ổn thật** thành lý do nới limits rồi đóng incident.

Một risk-adjusted GLM (binomial/negative binomial/Poisson với offset) có thể phù hợp hơn khi case mix/exposure thay đổi có cấu trúc, nhưng limits/alarms trên residuals hoặc predictive distributions cũng phải được kiểm calibration.

## 15. Control charts khi có trend, seasonality hoặc thay đổi case mix

### 15.1. Ngày trong tuần khác nhau

Giả sử số yêu cầu hỗ trợ thứ Hai luôn cao gấp đôi Chủ nhật. Vẽ c chart cho **daily counts** với một expected mean cố định dù weekday khác có thể đánh dấu **mọi thứ Hai** là special cause. Đây là **seasonality dự đoán được**, không phải “incident lặp lại liên tục”.

Lựa chọn:

- Nhóm theo weekday/cùng exposure, có đủ baseline mỗi subgroup.
- Hoặc dự báo expected count \(\lambda_t\) theo calendar/covariates và giám sát standardized deviations.
- Hoặc aggregate theo tuần nếu business decision chịu được mất độ phân giải.

Không áp cùng limits nếu quá trình sinh dữ liệu thực tế phụ thuộc weekday một cách hệ thống.

### 15.2. Case mix shifts và tỷ lệ lỗi

Khi nhóm khó tăng tỷ trọng, p chart aggregate có thể phát tín hiệu dù within-stratum error probabilities không đổi. Cần risk-adjust trước khi kết luận process deteriorated.

Phân tích nên báo:

- Observed proportion và mẫu số.
- Proportion theo preassigned strata.
- Standardized rate trên **target mix được chốt trước**.
- Số unit mỗi stratum và diagnostic của model/case-mix.
- Audit việc gán class trước outcome để tránh post-treatment leakage.

**Không lấy kết quả một chart aggregate làm bằng chứng nhân viên làm kém** nếu các ca được giao không tương đương.

### 15.3. Structural break

Một thay đổi UI/QA rubric có thể làm nhiều defects được phát hiện hơn chứ không hẳn quality thực tế xấu đi. Cần:

- Chỉ rõ policy/tool version và effective date.
- Đo cùng outcome definition và sampling policy.
- Freeze chart cũ để ghi tín hiệu tại lúc đổi.
- Khi xác minh process mới ổn định, tạo phase I baseline mới có version.
- Nếu cần ước lượng **tác động của thay đổi**, thiết kế pre/post với control hoặc randomized experiment, không suy causal chỉ từ chart.

### 15.4. Dashboard doanh thu và quy trình vận hành khác nhau

Lượng đơn hàng/GMV chịu seasonality, campaign, product adoption và external shocks; I chart trên daily revenue không có điều chỉnh thường rất dễ giả định sai. Trong khi một **tỷ lệ lỗi first QA trong cùng quy trình chuẩn** có thể thích hợp cho p chart hơn.

Chọn control chart vì **process mechanism** phù hợp, không vì dashboard nào cũng muốn có một đường UCL/LCL.

## 16. Quy tắc phát tín hiệu và tải cảnh báo

### 16.1. Rule cơ bản

**Một điểm ngoài 3σ** là rule phổ biến, tương đối dễ giải thích. Mỗi chart cần công bố:

- Tail: one-sided hay two-sided?
- Strict comparison: \(>\) UCL hoặc \(<\) LCL; điểm đúng limit xử lý thế nào?
- Có áp dụng các **run/zone rules** bổ sung không?
- Có tách counts discrete và exact thresholds không?
- Có minimum n/exposure và data-quality gate không?
- Có công bố alert severity và owner không?

### 16.2. Run rules

Một số quy tắc supplementary thường dùng để phát hiện shift nhỏ hơn:

- Nhiều điểm liên tiếp cùng phía centerline.
- Pattern nhiều điểm nằm ngoài 2σ nhưng chưa vượt 3σ.
- Một chuỗi tăng/giảm liên tiếp.
- Phân bố điểm bất thường gần centerline hoặc zone boundaries.

**Không có một bộ run rules phù hợp mọi metric.** Cần chọn phiên bản (ví dụ Western Electric hoặc Nelson), số điểm và dấu chuẩn rõ, đánh giá false-alarm properties dưới dependence. Thêm nhiều rules làm tăng sensitivity **và** false alarms.

### 16.3. EWMA/CUSUM

Shewhart chart thường nhạy với **shift lớn/đột ngột**. Nếu cần phát hiện drift nhỏ kéo dài, có thể nghiên cứu:

\[
EWMA_t=\lambda x_t+(1-\lambda)EWMA_{t-1},
\]

với \(0<\lambda\le1\), hoặc CUSUM tích lũy sai lệch so target.

Nhưng:

- Phải thiết kế/tuning \(\lambda\), control limits và initial-state đúng.
- Không đem ±3σ của I chart áp nguyên lên EWMA.
- Need evaluate in-control/out-of-control run lengths, false alarms, serial dependence.
- Đổi chart type là thay đổi monitoring protocol cần versioning.

### 16.4. Nhiều charts cùng lúc

Nếu vận hành đồng thời chart thời gian xử lý, QA defects, SLA breaches, backlog, complaints và 10 segments, một số cảnh báo sẽ xảy ra chỉ do testing burden. Cần:

- Alert routing, severity/priority.
- Dedup correlated alerts cùng incident.
- Minimum sample size và exposure gates.
- Business consequence để ưu tiên điều tra.
- Phân biệt high-severity safety metric và exploratory warnings.
- Định kỳ đánh giá precision/recall trên **incident labels có QA**, không tự định nghĩa signal của chart là ground truth incident.

## 17. Hành động khi nhận signal: chẩn đoán trước, không “tamper” dữ liệu

Một runbook:

~~~mermaid
flowchart TD
    A["Metric mới / điểm quan sát"] --> B{"Data QA & maturity đạt?"}
    B -- "Không" --> C["Gắn DATA_QUALITY_BLOCKED; sửa nguồn"]
    B -- "Có" --> D{"Vượt rule đã khóa?"}
    D -- "Không" --> E["Tiếp tục monitor; xem SLA/spec riêng"]
    D -- "Có" --> F["Mở signal; severity, owner, chart version"]
    F --> G["Kiểm source, sampling, case mix, process change"]
    G --> H{"Có root cause được xác minh?"}
    H -- "Chưa" --> I["Điều tra, không kết luận cá nhân/causal"]
    H -- "Có" --> J["Biện pháp, rollback/escalation theo rủi ro"]
    I --> K["Ghi findings và follow-up"]
    J --> K
    K --> L["Chỉ review baseline mới khi process ổn định"]
~~~

### 17.1. Data incident vs process incident

Khi một ngày có 0 defects nhưng pipeline QA mất dữ liệu:

- Không “chúc mừng quality 100%”.
- Dừng chấm chart nếu missingness làm metric sai.
- Kiểm `ingested_at`, source coverage, QA job health.
- Chạy lại metric sau khi backfill và lưu **restatement**.
- Giữ lịch sử rằng alert trước là data-quality issue.

### 17.2. Không điều chỉnh quy trình vì từng điểm common-cause

Nếu mỗi ngày dao động 40–43 phút trong một process ổn định, thay thứ tự ưu tiên, thay người, sửa SLA mỗi lần metric tăng 1 phút có thể **tăng biến động**. Trong SPC, đây là vấn đề **tampering**: can thiệp vào common-cause noise mà không có bằng chứng cơ chế có thể làm hệ thống xấu hơn.

Ngược lại, nếu process **ổn định nhưng không đạt SLA**, cần một dự án cải tiến có plan đo/chi phí, không chỉ chờ chart signal.

### 17.3. Hướng điều tra W21 p chart

Tuần W21 tỷ lệ defective 12,5% với n=200, vượt UCL theo Binomial approximation. Hành động theo thứ tự:

1. Kiểm **n=200 unique eligible** và \(d=25\) **unique defective units**.
2. Kiểm QA rubric / severity / migration / team assignment.
3. Kiểm source correction và lateness.
4. Đối chiếu work-class composition và shift mix.
5. Xem reason codes, sampling audits và policy changes.
6. Nếu defect là serious safety/compliance, áp stop/escalation theo policy, không chờ thêm tuần.
7. Sau xác minh, ghi root cause hoặc unknown, corrective action, outcome monitoring và decision owner.

**Kết luận không được nhảy thẳng từ “W21>UCL” sang “nhân viên đã gây lỗi”.**

## 18. Control chart và đề xuất cải tiến: viết thành quyết định có thể kiểm chứng

Khi chart có signal cần phản hồi; khi process ổn định nhưng không đạt yêu cầu cần thay đổi hệ thống. Hai hướng đều cần measurement plan.

| Thành phần | Đối với Case A | Đối với Case B |
| --- | --- | --- |
| Metric | Một thời gian xử lý/ngày | Unique defective units / eligible units/tuần |
| Chart | I–MR | p với \(n_i\) thay đổi |
| Baseline | Ngày 1–20 | Tuần 1–20 |
| Center | 41,35 phút | 159/3100≈5,129% |
| Tín hiệu | Ngày22=49>UCL 46,67 | W21=25/200=12,5%>UCL9,808% |
| Hành động đầu | Kiểm giờ/log, complexity, downtime | Kiểm IDs, rubric, mix, QA sampling |
| Guardrails | QA quality, final SLA, workload | QA severity, blocked backlog, final accepted |
| Kết luận causal | Chưa có | Chưa có |
| Khi nào rebaseline | Sau process change ổn định và ghi version | Sau QA/process change có evidence và stable monitoring |

Nếu muốn đo tác động một checklist, cần **pre/post hoặc thiết kế thực nghiệm với control phù hợp**; control chart có thể theo dõi ổn định và hỗ trợ phát hiện điểm thay đổi, nhưng **không tự loại thời gian, seasonality và confounding**.


## 19. Python/pandas: tính và kiểm từng chart bằng dữ liệu tự chứa

Các khối Python dưới đây dùng **NumPy, pandas** và chỉ khi vẽ mới cần **Matplotlib**. Code tự tạo dữ liệu giả lập trong bài, không truy cập file hay hệ thống thực. Chạy theo thứ tự. Các cases A, B, C và ví dụ c/X̄–R **không được cộng gộp** vì đo các đại lượng khác nhau.

### 19.1. I–MR: baseline 20 ngày và monitoring bốn ngày

~~~python
import numpy as np
import pandas as pd

i_baseline = np.array([
    41,40,43,42,39,42,41,44,41,42,
    40,43,42,41,39,43,41,42,40,41
],dtype=float)

i_monitoring=np.array([41,49,40,38],dtype=float)

assert len(i_baseline)==20
assert len(i_monitoring)==4
assert i_baseline.sum()==827

baseline_mr = np.abs(np.diff(i_baseline))
assert len(baseline_mr)==19
assert np.isclose(baseline_mr.sum(),38)

i_cl=i_baseline.mean()
mr_cl=baseline_mr.mean()

i_ucl=i_cl+2.66*mr_cl
i_lcl=i_cl-2.66*mr_cl
mr_ucl=3.267*mr_cl
mr_lcl=0.0
sigma_within=mr_cl/1.128

assert np.isclose(i_cl,41.35)
assert np.isclose(mr_cl,2.0)
assert np.isclose(i_ucl,46.67)
assert np.isclose(i_lcl,36.03)
assert np.isclose(mr_ucl,6.534)
assert np.isclose(sigma_within,2/1.128)

monitor_days=np.arange(21,25)
individual_alarm=(
    (i_monitoring>i_ucl) |
    (i_monitoring<i_lcl)
)
assert individual_alarm.tolist()==[False,True,False,False]

# Consecutive moving ranges: last baseline (day20)
# -> day21, then day21->22, 22->23, 23->24.
monitor_mr=np.abs(
    np.diff(np.r_[i_baseline[-1],i_monitoring])
)
assert np.allclose(monitor_mr,[0,8,9,2])
mr_alarm=monitor_mr>mr_ucl
assert mr_alarm.tolist()==[False,True,True,False]

i_report=pd.DataFrame({
    "day":monitor_days,
    "minutes":i_monitoring,
    "individual_signal":individual_alarm,
    "moving_range":monitor_mr,
    "mr_signal":mr_alarm
})
print("I limits:",i_lcl,i_cl,i_ucl)
print("MR limits:",mr_lcl,mr_cl,mr_ucl)
print(i_report)
~~~

**Quan trọng:** giới hạn được tính từ `i_baseline` **20 ngày**, còn `i_monitoring` chỉ để chấm và xác nhận signal. Không gọi `mean(np.r_[i_baseline,i_monitoring])` làm centerline cho phase II.

### 19.2. Biểu đồ I và MR với hai panels riêng

~~~python
import matplotlib.pyplot as plt
import numpy as np

all_x=np.r_[i_baseline,i_monitoring]
days=np.arange(1,len(all_x)+1)

fig,ax=plt.subplots(figsize=(10,4.4))
ax.plot(days,all_x,marker="o")
ax.axhline(i_cl,linestyle="--",label="CL phase I")
ax.axhline(i_ucl,linestyle=":",label="UCL phase I")
ax.axhline(i_lcl,linestyle=":",label="LCL phase I")
ax.axvline(20.5,linestyle="--",label="Phase II starts")
ax.set(
    title="Individuals chart — thời gian xử lý giả lập",
    xlabel="Ngày theo thứ tự",
    ylabel="Phút"
)
ax.legend()
fig.tight_layout()
plt.show()

all_mr=np.abs(np.diff(all_x))
mr_days=days[1:]

fig,ax=plt.subplots(figsize=(10,4.4))
ax.plot(mr_days,all_mr,marker="o")
ax.axhline(mr_cl,linestyle="--",label="CL MR")
ax.axhline(mr_ucl,linestyle=":",label="UCL MR")
ax.axhline(mr_lcl,linestyle=":",label="LCL MR")
ax.axvline(20.5,linestyle="--",label="Phase II starts")
ax.set(
    title="Moving Range chart — length 2",
    xlabel="Ngày kết thúc cặp observations",
    ylabel="Absolute difference (phút)"
)
ax.legend()
fig.tight_layout()
plt.show()
~~~

Không trình bày MR ngày 1 vì chưa có cặp quan sát trước; cũng không nối qua đứt đoạn quy trình, cuối tuần có missing days hoặc một thay đổi cách tính giờ.

### 19.3. p chart: dữ liệu 20 tuần baseline

~~~python
import numpy as np
import pandas as pd

p_n=np.array([
    120,160,140,180,130,170,150,200,120,160,
    140,180,130,170,150,200,120,160,140,180
],dtype=int)

p_d=np.array([
    6,9,7,10,7,8,9,11,5,8,
    7,8,8,9,7,10,6,9,6,9
],dtype=int)

assert len(p_n)==20
assert len(p_d)==20
assert np.all(p_n>0)
assert np.all((p_d>=0)&(p_d<=p_n))
assert p_n.sum()==3100
assert p_d.sum()==159

pbar=p_d.sum()/p_n.sum()

def p_chart_limits(n,baseline_p):
    n=np.asarray(n,dtype=float)
    if not np.all(n>0):
        raise ValueError("Denominator must be positive")
    if not 0<=baseline_p<=1:
        raise ValueError("Invalid baseline probability")

    sigma=np.sqrt(
        baseline_p*(1-baseline_p)/n
    )
    lcl=np.maximum(0,baseline_p-3*sigma)
    ucl=np.minimum(1,baseline_p+3*sigma)
    return lcl,ucl

baseline_lcl,baseline_ucl=p_chart_limits(p_n,pbar)
assert np.isclose(pbar,159/3100)

baseline_p_report=pd.DataFrame({
    "week":np.arange(1,21),
    "eligible_n":p_n,
    "defective_d":p_d,
    "rate":p_d/p_n,
    "LCL":baseline_lcl,
    "CL":np.repeat(pbar,20),
    "UCL":baseline_ucl
})
print("p baseline:",pbar)
print(baseline_p_report.round(4))
~~~

### 19.4. p chart phase II không cập nhật centerline

~~~python
p_new_n=np.array([200,80,160,120],dtype=int)
p_new_d=np.array([25,5,8,0],dtype=int)
assert np.all((p_new_d>=0)&(p_new_d<=p_new_n))

new_p=p_new_d/p_new_n
new_lcl,new_ucl=p_chart_limits(p_new_n,pbar)
new_signal=(new_p<new_lcl)|(new_p>new_ucl)

assert np.isclose(pbar,.05129032258064516)
assert np.isclose(new_ucl[0],.0980843728708245)
assert np.isclose(new_ucl[1],.12527821251136007)
assert np.isclose(new_ucl[2],.10360766127633755)
assert np.isclose(new_ucl[3],.11170118173913082)

assert new_signal.tolist()==[True,False,False,False]
assert np.isclose(new_p[0],.125)
assert np.isclose(new_p[1],.0625)
assert np.isclose(new_p[2],.05)
assert np.isclose(new_p[3],0)

new_report=pd.DataFrame({
    "week":[21,22,23,24],
    "n":p_new_n,
    "defective":p_new_d,
    "rate":new_p,
    "LCL":new_lcl,
    "UCL":new_ucl,
    "signal_normal_3sigma":new_signal
})
print(new_report.round(6))
~~~

### 19.5. p chart: normal approximation vs exact lower-tail diagnostic

~~~python
# P(X=0) for X ~ Binomial(n=120,p=pbar):
exact_prob_zero=(1-pbar)**120

assert np.isclose(
    exact_prob_zero,.0018030164154014098
)
assert np.isclose(new_lcl[3],0)
assert new_p[3]==0
assert not new_signal[3]

print({
    "P_0_fail_at_n120_under_binomial":exact_prob_zero,
    "normal_clamped_LCL_at_n120":new_lcl[3],
    "p_chart_rule_signal":bool(new_signal[3])
})
~~~

Đây là một **đối chiếu về khả năng bỏ sót phía dưới của approximation**, không phải giấy phép thay đổi rules sau khi thấy W24. Nếu dùng exact-binomial chart, phải quyết định tail probability và cách chọn discrete limits **trước khi áp dụng**, xem cả risk của multiple rules.

### 19.6. Plot p chart với limits theo n_i

~~~python
import matplotlib.pyplot as plt
import numpy as np

full_n=np.r_[p_n,p_new_n]
full_d=np.r_[p_d,p_new_d]
full_rate=full_d/full_n

full_lcl,full_ucl=p_chart_limits(full_n,pbar)
weeks=np.arange(1,25)

fig,ax=plt.subplots(figsize=(10,4.4))
ax.plot(weeks,full_rate*100,marker="o",label="Defective %")
ax.plot(weeks,full_lcl*100,linestyle=":",label="LCL by n")
ax.plot(weeks,full_ucl*100,linestyle=":",label="UCL by n")
ax.axhline(pbar*100,linestyle="--",label="CL weighted")
ax.axvline(20.5,linestyle="--",label="Monitoring starts")
ax.set(
    title="p chart — mẫu số thay đổi 80–200",
    xlabel="Tuần",
    ylabel="Defective units (%)"
)
ax.legend()
fig.tight_layout()
plt.show()
~~~

UCL là **đường biến thiên theo n**, không phải một đường ngang. Nếu chart hiển thị n không rõ, người xem có thể hiểu nhầm thay đổi limits là thay đổi chính sách QA.

### 19.7. u chart: 8 kỳ baseline và một kỳ monitoring

~~~python
import numpy as np
import pandas as pd

u_exposure=np.array([
    100,80,150,120,100,140,160,90
],dtype=float)
u_defects=np.array([
    6,4,9,9,5,8,8,6
],dtype=int)

assert len(u_exposure)==8
assert len(u_defects)==8
assert np.all(u_exposure>0)
assert np.all(u_defects>=0)
assert np.isclose(u_exposure.sum(),940)
assert u_defects.sum()==55

ubar=u_defects.sum()/u_exposure.sum()

def u_chart_limits(exposure,rate):
    e=np.asarray(exposure,dtype=float)
    if np.any(e<=0) or rate<0:
        raise ValueError("Invalid exposure or rate")
    sigma=np.sqrt(rate/e)
    lcl=np.maximum(0,rate-3*sigma)
    ucl=rate+3*sigma
    return lcl,ucl

u_lcl,u_ucl=u_chart_limits(u_exposure,ubar)

monitor_exposure=np.array([100.])
monitor_defects=np.array([18])
monitor_rate=monitor_defects/monitor_exposure
new_u_lcl,new_u_ucl=u_chart_limits(
    monitor_exposure,ubar
)

assert np.isclose(ubar,55/940)
assert np.isclose(new_u_ucl[0],.13107755532490684)
assert np.isclose(monitor_rate[0],.18)
assert monitor_rate[0]>new_u_ucl[0]

print("Baseline u:",ubar)
print("New u:",monitor_rate[0])
print("UCL u:",new_u_ucl[0])
~~~

### 19.8. c chart và X̄–R: hai ví dụ tính công thức độc lập

~~~python
import numpy as np

c_baseline=np.array([
    4,6,5,7,5,4,6,8,5,7,6,4,5,7,6,5
],dtype=int)
assert c_baseline.sum()==90
assert len(c_baseline)==16

cbar=c_baseline.mean()
c_lcl=max(0,cbar-3*np.sqrt(cbar))
c_ucl=cbar+3*np.sqrt(cbar)

assert np.isclose(cbar,5.625)
assert np.isclose(c_lcl,0)
assert np.isclose(c_ucl,12.740124735378853)
assert 15>c_ucl
print("c chart limits:",c_lcl,cbar,c_ucl)

subgroup_means=np.array([10.2,10.0,10.4,9.8,10.1])
subgroup_ranges=np.array([2,3,2,3,2])

xbarbar=subgroup_means.mean()
Rbar=subgroup_ranges.mean()

A2=.577
D3=0.
D4=2.114

xbar_lcl=xbarbar-A2*Rbar
xbar_ucl=xbarbar+A2*Rbar
range_lcl=D3*Rbar
range_ucl=D4*Rbar

assert np.isclose(xbarbar,10.1)
assert np.isclose(Rbar,2.4)
assert np.isclose(xbar_lcl,8.7152)
assert np.isclose(xbar_ucl,11.4848)
assert np.isclose(range_lcl,0)
assert np.isclose(range_ucl,5.0736)

print("Xbar-R limits:",
      xbar_lcl,xbarbar,xbar_ucl,
      range_lcl,Rbar,range_ucl)
~~~

Dữ liệu X̄–R chỉ có **5 subgroups**, còn c chart chỉ có **16 baseline periods**; các assertions chỉ chứng minh **các phép tính nhất quán**, không phải chứng nhận assumptions hoặc tính ổn định của Phase I.

### 19.9. Checklist code tự động cuối ví dụ

~~~python
assert len(i_baseline)==20
assert np.isclose(i_cl,41.35)
assert np.isclose(i_ucl,46.67)
assert individual_alarm.sum()==1
assert mr_alarm.sum()==2

assert p_n.sum()==3100
assert p_d.sum()==159
assert np.isclose(pbar,159/3100)
assert new_signal.tolist()==[True,False,False,False]

assert np.isclose(u_exposure.sum(),940)
assert u_defects.sum()==55
assert monitor_rate[0]>new_u_ucl[0]

assert c_baseline.sum()==90
assert 15>c_ucl
assert np.isclose(xbar_ucl,11.4848)
assert np.isclose(range_ucl,5.0736)

print("DEMO_CONTROL_CHART_ARITHMETIC=PASS")
~~~

**Không gọi đây là QA học thuật/QA dữ liệu production**. Nó chỉ xác minh synthetic data, formulas và expected numeric examples. Muốn đưa vào thực tế phải có source quality, dispersion/seasonality diagnostics, chart calibration, ownership và review.

## 20. Base R: tái lập control limits

Các khối sau dùng **base R** (không cần package) và không phụ thuộc Python. Chạy theo thứ tự. Nếu tái sử dụng một bộ dữ liệu khác, phải xem lại chart choice chứ không mặc định giữ constants n=5 hoặc MR length=2.

### 20.1. I–MR trong R

~~~r
i_baseline <- c(
  41,40,43,42,39,42,41,44,41,42,
  40,43,42,41,39,43,41,42,40,41
)
i_monitoring <- c(41,49,40,38)

mr <- abs(diff(i_baseline))
xbar <- mean(i_baseline)
mrbar <- mean(mr)

i_ucl <- xbar+2.66*mrbar
i_lcl <- xbar-2.66*mrbar
mr_ucl <- 3.267*mrbar
mr_lcl <- 0

stopifnot(
  length(i_baseline)==20,
  length(mr)==19,
  sum(i_baseline)==827,
  sum(mr)==38,
  isTRUE(all.equal(xbar,41.35)),
  isTRUE(all.equal(mrbar,2)),
  isTRUE(all.equal(i_ucl,46.67)),
  isTRUE(all.equal(i_lcl,36.03)),
  isTRUE(all.equal(mr_ucl,6.534))
)

i_signal <- (
  i_monitoring>i_ucl
  |i_monitoring<i_lcl
)

mr_monitor <- abs(diff(
  c(tail(i_baseline,1),i_monitoring)
))
mr_signal <- mr_monitor>mr_ucl

stopifnot(
  identical(as.logical(i_signal),
            c(FALSE,TRUE,FALSE,FALSE)),
  all(mr_monitor==c(0,8,9,2)),
  identical(as.logical(mr_signal),
            c(FALSE,TRUE,TRUE,FALSE))
)

print(data.frame(
  day=21:24,
  observed=i_monitoring,
  I_signal=i_signal,
  MR=mr_monitor,
  MR_signal=mr_signal
))
~~~

### 20.2. p chart mẫu số thay đổi trong R

~~~r
p_n <- c(
  120,160,140,180,130,170,150,200,120,160,
  140,180,130,170,150,200,120,160,140,180
)
p_d <- c(
  6,9,7,10,7,8,9,11,5,8,
  7,8,8,9,7,10,6,9,6,9
)

stopifnot(
  length(p_n)==20,length(p_d)==20,
  sum(p_n)==3100,sum(p_d)==159,
  all(p_n>0),
  all(p_d>=0&p_d<=p_n)
)

pbar <- sum(p_d)/sum(p_n)

p_limits <- function(n,p) {
  stopifnot(all(n>0),p>=0,p<=1)
  se <- sqrt(p*(1-p)/n)
  list(
    LCL=pmax(0,p-3*se),
    UCL=pmin(1,p+3*se)
  )
}

new_n <- c(200,80,160,120)
new_d <- c(25,5,8,0)
limits <- p_limits(new_n,pbar)
rate <- new_d/new_n

signal <- (
  rate<limits$LCL
  |rate>limits$UCL
)

stopifnot(
  isTRUE(all.equal(pbar,159/3100)),
  isTRUE(all.equal(
    limits$UCL[1],.0980843728708245
  )),
  isTRUE(all.equal(
    limits$UCL[2],.12527821251136007
  )),
  identical(as.logical(signal),
            c(TRUE,FALSE,FALSE,FALSE)),
  isTRUE(all.equal(
    (1-pbar)^120,.0018030164154014098
  ))
)

print(data.frame(
  week=21:24,
  eligible=new_n,
  defective=new_d,
  p=rate,
  LCL=limits$LCL,
  UCL=limits$UCL,
  signal=signal
))
~~~

### 20.3. u chart trong R

~~~r
exposure <- c(100,80,150,120,100,140,160,90)
defects <- c(6,4,9,9,5,8,8,6)

stopifnot(
  sum(exposure)==940,
  sum(defects)==55,
  all(exposure>0)
)

ubar <- sum(defects)/sum(exposure)

u_limits <- function(e,u) {
  stopifnot(all(e>0),u>=0)
  se <- sqrt(u/e)
  list(
    LCL=pmax(0,u-3*se),
    UCL=u+3*se
  )
}

new_u <- 18/100
new_limits <- u_limits(100,ubar)

stopifnot(
  isTRUE(all.equal(ubar,55/940)),
  isTRUE(all.equal(
    new_limits$UCL,.13107755532490684
  )),
  new_u>new_limits$UCL
)

print(c(
  baseline_u=ubar,
  monitored_u=new_u,
  monitored_UCL=new_limits$UCL
))
~~~

### 20.4. c chart và X̄–R trong R

~~~r
c_baseline <- c(
  4,6,5,7,5,4,6,8,5,7,6,4,5,7,6,5
)

cbar <- mean(c_baseline)
c_lcl <- max(0,cbar-3*sqrt(cbar))
c_ucl <- cbar+3*sqrt(cbar)

stopifnot(
  sum(c_baseline)==90,
  isTRUE(all.equal(cbar,5.625)),
  isTRUE(all.equal(c_lcl,0)),
  isTRUE(all.equal(
    c_ucl,12.740124735378853
  )),
  15>c_ucl
)

subgroup_means <- c(10.2,10.0,10.4,9.8,10.1)
subgroup_ranges <- c(2,3,2,3,2)

xbarbar <- mean(subgroup_means)
Rbar <- mean(subgroup_ranges)

x_ucl <- xbarbar+.577*Rbar
x_lcl <- xbarbar-.577*Rbar
r_ucl <- 2.114*Rbar

stopifnot(
  isTRUE(all.equal(xbarbar,10.1)),
  isTRUE(all.equal(Rbar,2.4)),
  isTRUE(all.equal(x_ucl,11.4848)),
  isTRUE(all.equal(x_lcl,8.7152)),
  isTRUE(all.equal(r_ucl,5.0736))
)

print(c(
  c_center=cbar,c_UCL=c_ucl,
  xbar_center=xbarbar,
  xbar_LCL=x_lcl,xbar_UCL=x_ucl,
  R_center=Rbar,R_UCL=r_ucl
))
~~~

### 20.5. Mã nào đúng nhưng vẫn có thể cho kết luận sai?

Những dòng `stopifnot` chỉ đối chiếu:

- Số observations và tổng.
- Mẫu số và rate.
- Constants và limits.
- Signals theo rules đã chốt.

Chúng **không** xác nhận units độc lập, exposure đồng nhất, Poisson/Binomial approximation, source snapshot correctness hay root cause. Việc chạy đúng code là điều kiện cần cho **số học**, không phải điều kiện đủ cho **kết luận thống kê và hành động kinh doanh**.


## 21. SQL PostgreSQL: tổng hợp đúng grain trước khi áp SPC

Các câu SQL dùng **PostgreSQL** với `VALUES` giả lập hoặc tên bảng **chỉ mang tính mô tả thiết kế**, không truy cập nội bộ công ty. Tính toán chart có thể thực hiện ở Python/R sau khi SQL đã tạo **một hàng/kỳ, đủ maturity và không nhân bản entities**.

### 21.1. p chart: tính center và limits không đưa monitoring vào baseline

~~~sql
-- PostgreSQL, self-contained dataset for Case B.
WITH baseline(week_no,eligible_n,defective_d) AS (
    VALUES
      (1,120,6),(2,160,9),(3,140,7),(4,180,10),
      (5,130,7),(6,170,8),(7,150,9),(8,200,11),
      (9,120,5),(10,160,8),(11,140,7),(12,180,8),
      (13,130,8),(14,170,9),(15,150,7),(16,200,10),
      (17,120,6),(18,160,9),(19,140,6),(20,180,9)
),
monitoring(week_no,eligible_n,defective_d) AS (
    VALUES
      (21,200,25),
      (22,80,5),
      (23,160,8),
      (24,120,0)
),
center AS (
    SELECT
        SUM(defective_d)::numeric
        /NULLIF(SUM(eligible_n),0) AS pbar,
        SUM(eligible_n) AS baseline_n,
        SUM(defective_d) AS baseline_d
    FROM baseline
),
limits AS (
    SELECT
        m.week_no,m.eligible_n,m.defective_d,
        c.pbar,c.baseline_n,c.baseline_d,
        m.defective_d::numeric
          /NULLIF(m.eligible_n,0) AS observed_rate,
        GREATEST(
            0::numeric,
            c.pbar-3*sqrt(
                c.pbar*(1-c.pbar)/m.eligible_n
            )
        ) AS lcl,
        LEAST(
            1::numeric,
            c.pbar+3*sqrt(
                c.pbar*(1-c.pbar)/m.eligible_n
            )
        ) AS ucl
    FROM monitoring AS m
    CROSS JOIN center AS c
)
SELECT
    week_no,eligible_n,defective_d,
    baseline_n,baseline_d,
    pbar,observed_rate,lcl,ucl,
    (observed_rate<lcl OR observed_rate>ucl)
      AS three_sigma_signal
FROM limits
ORDER BY week_no;
~~~

Expected: **baseline_n=3100**, **baseline_d=159**, **pbar≈0,0512903** cho tất cả monitoring rows; chỉ **W21** signal theo normal ±3σ rule. Câu query sử dụng mẫu số của từng dòng, không tính lại centerline bằng 4 tuần mới.

### 21.2. u chart: defects/exposure theo Poisson assumption

~~~sql
-- Correct executable PostgreSQL version for Case C.
WITH exposure_base(period,exposure) AS (
    VALUES
      (1,100::numeric),(2,80::numeric),
      (3,150::numeric),(4,120::numeric),
      (5,100::numeric),(6,140::numeric),
      (7,160::numeric),(8,90::numeric)
),
defect_base(period,defects) AS (
    VALUES
      (1,6::numeric),(2,4::numeric),
      (3,9::numeric),(4,9::numeric),
      (5,5::numeric),(6,8::numeric),
      (7,8::numeric),(8,6::numeric)
),
center AS (
    SELECT
        SUM(d.defects)/SUM(e.exposure) AS ubar,
        SUM(d.defects) AS total_defects,
        SUM(e.exposure) AS total_exposure
    FROM exposure_base AS e
    JOIN defect_base AS d USING(period)
),
monitoring AS (
    SELECT 9 AS period,
           100::numeric AS exposure,
           18::numeric AS defects
)
SELECT
    m.period,
    c.total_exposure,c.total_defects,
    c.ubar,
    m.defects/m.exposure AS observed_u,
    GREATEST(
      0::numeric,
      c.ubar-3*sqrt(c.ubar/m.exposure)
    ) AS lcl,
    c.ubar+3*sqrt(c.ubar/m.exposure) AS ucl,
    (
      m.defects/m.exposure >
      c.ubar+3*sqrt(c.ubar/m.exposure)
    ) AS upper_signal
FROM monitoring AS m CROSS JOIN center AS c;
~~~

Kỳ vọng: **total_exposure=940**, **total_defects=55**, \(u\approx0{,}0585106\), monitoring **0,18** vượt **UCL≈0,131078**. Khi đưa vào kho dữ liệu thật, cần có unique exposure unit/time policy trước khi tính.

### 21.3. I–MR: dùng `LAG` trong đúng process/order

~~~sql
WITH baseline(day_no,minutes) AS (
    VALUES
      (1,41),(2,40),(3,43),(4,42),(5,39),
      (6,42),(7,41),(8,44),(9,41),(10,42),
      (11,40),(12,43),(13,42),(14,41),(15,39),
      (16,43),(17,41),(18,42),(19,40),(20,41)
),
with_lag AS (
    SELECT
        day_no,minutes,
        LAG(minutes) OVER (ORDER BY day_no)
          AS previous_minutes
    FROM baseline
),
mr AS (
    SELECT
        day_no,minutes,
        CASE
          WHEN previous_minutes IS NULL THEN NULL
          ELSE ABS(minutes-previous_minutes)
        END AS moving_range
    FROM with_lag
)
SELECT
    COUNT(*) AS baseline_points,
    SUM(minutes) AS sum_minutes,
    AVG(minutes::numeric) AS individuals_center,
    COUNT(moving_range) AS n_ranges,
    SUM(moving_range) AS sum_ranges,
    AVG(moving_range::numeric) AS mr_center
FROM mr;
~~~

Kỳ vọng: **20 points**, sum minutes **827**, Individuals CL **41,35**, **19 ranges**, sum **38**, MR CL **2**.

**Nếu cần phân tích nhiều team**, phải `PARTITION BY team/process_version` trong `LAG`. Nếu trong một team có missing dates dài, nên kiểm gap trước khi coi hai observations là “liên tiếp” theo nghĩa thống kê.

### 21.4. Từ raw QA events sang unique defective-unit fact

Một schema **giả định**:

- `ops.eligible_units(work_unit_id,eligible_at,work_class_pre,team_id,process_version)`: một work unit.
- `ops.qa_events(qa_event_id,work_unit_id,qa_at,qa_result,qa_rubric_version)`: nhiều QA events/work unit.

Để tính tỷ lệ first QA defective theo cohort week, nên dedup QA events và tạo một row/work unit trước:

~~~sql
-- Illustrative schema, NOT a verified company table.
WITH first_qa_ordered AS (
    SELECT
        q.work_unit_id,
        q.qa_at,
        q.qa_result,
        ROW_NUMBER() OVER (
            PARTITION BY q.work_unit_id
            ORDER BY q.qa_at,q.qa_event_id
        ) AS rn
    FROM ops.qa_events AS q
    -- Upstream must dedup event retries and corrections.
),
first_qa AS (
    SELECT
        work_unit_id,qa_at,qa_result
    FROM first_qa_ordered
    WHERE rn=1
),
unit_fact AS (
    SELECT
        e.work_unit_id,
        e.eligible_at,
        e.work_class_pre,
        e.team_id,
        e.process_version,
        f.qa_at,
        f.qa_result
    FROM ops.eligible_units AS e
    LEFT JOIN first_qa AS f
      ON e.work_unit_id=f.work_unit_id
),
weekly AS (
    SELECT
        date_trunc(
          'week',
          eligible_at AT TIME ZONE
          'Asia/Ho_Chi_Minh'
        )::date AS week_start,
        COUNT(*) AS eligible_n,
        COUNT(*) FILTER (
            WHERE qa_result='fail'
        ) AS defective_d,
        COUNT(*) FILTER (
            WHERE qa_result IS NULL
        ) AS outcome_missing
    FROM unit_fact
    GROUP BY 1
)
SELECT
    week_start,eligible_n,defective_d,
    outcome_missing,
    CASE
      WHEN outcome_missing=0 AND eligible_n>0
      THEN defective_d::numeric/eligible_n
      ELSE NULL
    END AS validated_defect_rate
FROM weekly
ORDER BY week_start;
~~~

Chỉ chấm chart khi QA outcomes đã **đủ maturity** và source QA PASS. Nếu first QA có thêm trạng thái `pending` hoặc `unknown` không phải NULL, phải đưa vào `outcome_missing` hoặc gate tương ứng, **không tự coi là pass**.

**Cảnh báo nguồn:** query trên chỉ minh họa grain; nó chưa tự xử lý policy changes, corrections, late-arrival snapshots, cùng khi một unit đã bị checklist chặn chưa đến first QA. Cần kiểm riêng **full eligible denominator, recorded-at freshness, event order, cross-process version** và giữ QA status hợp lệ theo dữ liệu thực.

## 22. Checklist phân tích và mẫu phản hồi kinh doanh

### 22.1. Những lỗi dễ làm control chart sai

| Sai sót | Hệ quả | Cách phòng |
| --- | --- | --- |
| Dùng mean toàn kỳ gồm ngày signal | Baseline bị nới rộng | Freeze Phase I |
| Chọn chart theo tên chứ không theo grain | Distribution sai | Dữ liệu→chart decision table |
| Lẫn defects và defective units | Tỷ lệ vượt 1 hoặc đếm sai | Unit ID và taxonomy |
| Dùng np khi n biến động | Volumes cao tạo báo động giả | p chart theo \(n_i\) |
| Dùng c khi exposure biến động | Volume = “anomaly” | u chart theo exposure |
| Mean tỷ lệ không weighted | Baseline lệch | Sum d / sum n |
| Tự coi 0 missing data là zero defects | False improvement | Completeness gate |
| Dùng cùng ±3σ limit cho n80 và n200 | False-alarm không đồng nhất | Dynamic p limits |
| Bỏ clamp LCL của proportion | Rate âm vô nghĩa | Max(0,LCL) |
| Coi approximation là exact | Small-n tail bị sai | Binomial/Poisson exact review |
| Mạnh tay xóa outlier | Che special cause | Root-cause annotation/version |
| Trộn work classes | Simpson/mix distortion | Preassigned strata |
| Trộn QA rubric/process versions | Process không đồng nhất | Versioned baseline |
| Dùng X̄ chart mà bỏ R/S chart | Variance shift bị bỏ | Monitor dispersion first |
| Lấy 5 subgroups làm baseline chắc chắn | Parameter uncertainty lớn | Thêm stable data |
| Serial correlation cao | Cảnh báo sai dày | ACF/residual review |
| Strong weekday pattern | Mùa vụ thành incident | Homogeneous strata/model |
| Overdispersion | p/u false alerts nhiều | Risk/dispersion model |
| Chọn nhiều run rules sau khi thấy dữ liệu | Multiple-testing | Lock rules trước |
| Gắn SPC signal bằng causal effect | Quy kết sai | Investigate; causal design riêng |
| Dùng control limits làm SLA | Mục tiêu bị hiểu sai | Separate spec/SLA |
| Không có owner | Alert không dẫn đến hành động | Severity & escalation |
| Không ghi chart version | Không tái lập | Data/metric/model versions |

### 22.2. Runbook kiểm soát chất lượng báo cáo

Trước khi xuất một dashboard có UCL/LCL, ghi rõ:

1. **Đại lượng:** liên tục, rate defective units hay defects/exposure?
2. **Chart choice:** vì sao loại đó thay cho các loại khác?
3. **Baseline:** thời gian, size, event population, exclusions hợp lệ.
4. **Giới hạn:** công thức, constants, approximation/exact rule, n/exposure.
5. **Monitoring:** điểm mới không được update baseline limits.
6. **Preconditions:** completeness, independence/dispersion, stationarity/risk mix.
7. **Signal:** rule cụ thể, một hay hai phía, run rules, n eligible.
8. **Kết luận:** signal hay no signal; tách rõ SLA/spec vi phạm.
9. **Investigation:** checks, root cause status, interventions, severity.
10. **Giám sát tiếp:** owner, thời hạn tái đánh giá, chart/rebaseline version.

### 22.3. Bản thông điệp mẫu cho Case B

> “Trong 20 tuần baseline giả lập, có 159 units fail first QA trên 3.100 units eligible, tương ứng **5,129%**. Dùng p chart do mẫu số tuần thay đổi, UCL phụ thuộc số units từng tuần. Tuần giám sát W21 có 25/200 units fail (**12,5%**), vượt UCL khoảng **9,81%** của n=200 theo normal ±3σ approximation. Đây là tín hiệu quy trình cần xác minh, không phải kết luận một cá nhân gây lỗi. Trước hành động, cần kiểm completeness, dedup QA events, case mix, rubric/process version và source corrections; đồng thời xem critical defect severity, SLA và backlog. Giới hạn baseline chưa được thay đổi bởi W21. Nếu root cause được xác nhận, owner sẽ đánh giá corrective action và theo dõi hiệu quả, tạo version baseline mới chỉ khi quy trình mới đã ổn định.”

### 22.4. Không thay data quality bằng biểu đồ đẹp

Dashboard có thể đẹp nhưng **không còn ý nghĩa** nếu một trong các vấn đề sau xảy ra:

- Failed QAs của tuần cuối chưa ingested.
- Một work unit có hai QA attempts bị đếm thành hai defective units.
- W21 gồm nhiều complex units hơn baseline mà không báo.
- R chart nối hai units cách nhau một tháng.
- Một c chart vẽ raw defects khi số reviews tuần này tăng gấp đôi.
- Weekly p chart dùng cùng UCL cho n=80 và n=200.
- Baseline được recalculated sau khi nhận high W21 để “giảm số cảnh báo”.

Đặt data quality status và n/exposure ngay trong chart hoặc dưới chart; **thiếu dữ liệu trọng yếu thì không chấm điểm signal**.

## 23. Bài tập thực hành

Các bài 1–24 dùng **những case giả lập độc lập** đã nêu; bài nào dựa Case A, B, C hoặc ví dụ X̄–R/c chart sẽ ghi rõ. Không cộng units, defects hoặc person-minutes của những case khác loại vào nhau.

### Bài 1 — Chọn chart cho thời gian một hồ sơ/ngày

Mỗi ngày có một thời gian xử lý hồ sơ cùng class. Không thể tạo subgroup trong ngày. Chọn loại chart, điều kiện cần kiểm, và metric nào để theo dõi biến động ngắn hạn.

### Bài 2 — Chọn chart cho năm hồ sơ/ca

Mỗi ca có năm hồ sơ được lấy gần nhau, cùng quy trình. Chọn chart cho mean/dispersion và nêu tại sao việc xem hai chart quan trọng.

### Bài 3 — Chọn X̄–S

Một ca được lấy subgroup 15 phép đo liên tục, có subgroup SD. X̄–S dùng thống kê nào và cần constants gì?

### Bài 4 — p hay np?

Tuần A có 100 units, tuần B 200, metric là **units fail ít nhất một lần**. Chọn chart và giải thích tại sao không dùng cùng UCL trên raw failed counts.

### Bài 5 — c hay u?

Một kỳ đánh giá 80 opportunities, kỳ khác 160 opportunities, mỗi opportunity có thể có nhiều defects. Chọn chart và xác định exposure cần ghi.

### Bài 6 — I chart: centerline

Trong Case A baseline 20 ngày, tổng thời gian là 827 phút. Tính mean.

### Bài 7 — I chart: moving range

Trong Case A có 19 moving ranges, tổng là 38 phút. Tính MRbar và short-term sigma estimate.

### Bài 8 — I limits

Từ Case A, \(\bar x=41,35\), \(\overline{MR}=2\). Tính I UCL/LCL.

### Bài 9 — MR limits và signal

Từ MRbar 2, tính MR UCL. Ngày 22 có 49 phút, ngày 21=41, ngày 23=40. Tính hai ranges và phân loại signals.

### Bài 10 — Control limit và SLA

Một process có I chart 36,03–46,67 phút, SLA là ≤40 phút. Một điểm 43 phút trong limits có nghĩa đạt SLA không? Một ngày 49 phút có những kết luận nào và không có kết luận nào?

### Bài 11 — p chart: weighted center

Case B baseline có 159 defective units / 3.100 eligible. Tính pbar theo %, tại sao không lấy mean không trọng số của 20 weekly rates?

### Bài 12 — p limits n=200

Tính p UCL/LCL khi n=200 với pbar159/3100, ±3σ.

### Bài 13 — n=80 khác n=200

Với cùng pbar, UCL n=80 gần bao nhiêu? So với n=200 và giải thích nguyên nhân.

### Bài 14 — W21 p chart

Case B W21 n=200, defective=25. Tính rate và kết luận có signal theo rule đã khóa không. Nêu ít nhất ba QA checks trước root-cause claim.

### Bài 15 — W24 zero defects

Case B W24 n=120, d=0. Normal ±3σ p chart LCL bị clamp về 0. W24 có signal theo rule strict không? Xác suất exact \(P(D=0)\) khoảng bao nhiêu, và vì sao hai cách đánh giá có thể khác?

### Bài 16 — Kiểm tra Binomial và overdispersion

Nêu ít nhất bốn giả định/điều kiện để dùng p/np chart có ý nghĩa. Khi cùng một ca có nhiều units với cùng lỗi do outage, điều gì xảy ra?

### Bài 17 — c chart

Với 16 kỳ bằng exposure, tổng defects=90. Tính cbar, UCL/LCL và phân loại kỳ monitoring có 15 defects.

### Bài 18 — u chart baseline

Case C có 55 defects trên 940 exposures. Tính ubar trên một exposure và trên 100 exposures.

### Bài 19 — u chart monitoring

Với ubar55/940, monitoring có 100 exposures và 18 defects. Tính observed u, UCL và kết luận.

### Bài 20 — X̄–R kiểm công thức

Cho 5 subgroup means \(10,2;10,0;10,4;9,8;10,1\) và ranges \(2;3;2;3;2\), constants n=5 \(A_2=0,577,D_3=0,D_4=2,114\). Tính centerlines, UCL/LCL. Có đủ baseline để triển khai production chưa?

### Bài 21 — False alarms và multiple rules

Với independent normal points, limits ±3σ biết chính xác, xác suất false alarm hai phía gần 0,0027/point. Trong 100 points, xác suất có ít nhất một false alarm là bao nhiêu? Nếu thêm nhiều run rules thì nguy cơ gì?

### Bài 22 — Tình huống seasonality/case mix

Daily support tickets cao vào thứ Hai; tuần W21 lại nhận nhiều complex units hơn. Nêu cách tránh báo “incidents” sai do weekday/exposure và mix.

### Bài 23 — SQL và data quality

Bảng QA có mỗi work unit nhiều events vì rework; labor ledger cũng nhiều rows/unit. Vì sao join trực tiếp có thể làm p chart sai? Nêu cách chuẩn hóa grain, cutoff, QA maturity và versioning.

### Bài 24 — Bản ghi nhớ ra quyết định

Soạn 8–10 câu gửi trưởng bộ phận giải thích lựa chọn chart, một signal Case A hoặc B, giả định, source QA, SLA/spec, hành động điều tra và điều kiện rebaseline. Không quy kết nguyên nhân hay tác động chỉ từ UCL breach.

### Gợi ý tự đối chiếu

1. **Bài 1:** **I–MR**, một continuous observation/period. Kiểm units, process version, data spacing, serial correlation, seasonality, measurement quality và baseline stability; MR của hai lần đo liên tiếp cho biến động ngắn hạn.
2. **Bài 2:** **X̄–R**, mỗi rational subgroup n=5 đồng nhất; X̄ theo dõi center, R theo dõi within-subgroup dispersion. Nếu R bất ổn thì mean limits khó tin.
3. **Bài 3:** **X̄–S** với subgroup mean và subgroup sample SD; dùng \(A_3,B_3,B_4\) đúng n=15, cùng giả định về within-group variation và normality/independence thích hợp.
4. **Bài 4:** **p chart** vì \(n_i\) thay đổi và mỗi unit defective là một binary outcome. np chart với một limit raw count cố định có thể báo n200 “lỗi nhiều” chỉ vì xử lý nhiều units hơn.
5. **Bài 5:** **u chart** cho số defects/exposure với \(E_i=80,160\); tỷ lệ defects/opportunity và limits thay theo exposure. c chart yêu cầu opportunity cố định.
6. **Bài 6:** \(\bar x=827/20=\boxed{41,35\text{ phút}}\).
7. **Bài 7:** \(MRbar=38/19=\boxed{2}\); \(\hat\sigma\approx2/1,128=\boxed{1,773\text{ phút}}\).
8. **Bài 8:** \(UCL_I=41,35+2,66×2=\boxed{46,67}\); \(LCL_I=41,35-2,66×2=\boxed{36,03}\).
9. **Bài 9:** \(UCL_{MR}=3,267×2=\boxed{6,534}\), MR21→22 \(=|49−41|=\boxed{8}\), MR22→23 \(=|40−49|=\boxed{9}\), cả hai vượt UCL. I day22=49 cũng vượt UCL 46,67.
10. **Bài 10:** 43 phút **vi phạm SLA≤40** dù không vượt UCL 46,67. 49 phút là signal theo I chart và vi phạm SLA, **chưa biết nguyên nhân hay cá nhân chịu lỗi**.
11. **Bài 11:** \(\bar p=159/3100=\boxed{0,0512903=5,129\%}\); weighted vì size từng tuần khác nhau, không để tuần ít units quyết định bằng tuần nhiều units.
12. **Bài 12:** \(UCL_{200}\approx\boxed{0,098084=9,8084\%}\), \(LCL_{200}\approx\boxed{0,004496=0,4496\%}\).
13. **Bài 13:** \(UCL_{80}\approx\boxed{0,125278=12,5278\%}\) rộng hơn UCL n200 vì \(SE\propto1/\sqrt n\).
14. **Bài 14:** W21 \(25/200=\boxed{12,5\%}\), vượt UCL9,8084%, signal. Kiểm unique work IDs, first QA outcome, source completeness, rubric/process version, work class mix và QA coverage.
15. **Bài 15:** Theo normal rule **không** vượt LCL=0 (0 đúng LCL). Nhưng \(P(D=0)=(1-159/3100)^{120}\approx\boxed{0,001803}\), cho thấy exact Binomial tail có thể báo khác; phải predefine exact chart/tail rules, không chọn phương pháp sau khi thấy số.
16. **Bài 16:** Binary per unit, \(d\le n\), independence/exchangeability gần đúng, p ổn định, sample size/normal approximation phù hợp, không có large unmodeled risk shifts. Units cùng outage bị clustering → variance thực lớn hơn Binomial, nhiều false alerts nếu vẫn dùng p chart cơ bản.
17. **Bài 17:** \(cbar=90/16=\boxed{5,625}\), \(UCL≈\boxed{12,7401}\), \(LCL=0\); monitoring 15>12,7401 là signal dưới c chart approximation (equal exposure, Poisson assumption).
18. **Bài 18:** \(\bar u=55/940=\boxed{0,0585106}\) defects/exposure, tương đương **5,8511 defects/100 exposures**.
19. **Bài 19:** Observed \(18/100=\boxed{0,18}\); \(UCL=0,0585106+3\sqrt{0,0585106/100}≈\boxed{0,131078}\), signal phía trên.
20. **Bài 20:** X̄ center \(\overline{\overline X}=\boxed{10,1}\), R center \(\bar R=\boxed{2,4}\). X̄ limits **8,7152/11,4848**, R limits **0/5,0736**. Chỉ 5 subgroups **không đủ kết luận** phase I ổn định production.
21. **Bài 21:** \(1-(1-0,0027)^{100}≈\boxed{0,237=23,7\%}\). Thêm rules/charts thường tăng false-alarm burden; cần calibration, priority và protocol.
22. **Bài 22:** Với weekday effects, dùng homogeneous days hoặc model expected counts/offset theo ngày rồi giám sát deviations, và xác minh source. Với case mix, phân tích within-class/standardized p trước, class phải gán trước outcome.
23. **Bài 23:** QA events × labor entries sẽ **fan-out**, nhân cả counts/rates hoặc giờ công. Dedup QA by event ID, lấy **first QA per work unit**, aggregate labor per unit riêng, join one-to-one với eligible units, kiểm maturity/UNKNOWN, UTC/local week cutoff và process/rubric versions. Không coi missing là pass.
24. **Bài 24:** Ví dụ: “Tỷ lệ first QA fail cần dùng **p chart** vì sample size thay đổi theo tuần, còn thời gian xử lý một điểm/ngày dùng **I–MR** khi baseline tương đối ổn định. Trong Case B, 20 tuần baseline có 159 defective units trên 3.100 eligible, center khoảng **5,129%**. Tuần W21 có 25/200 units fail (**12,5%**), vượt UCL khoảng **9,81%** từ baseline, nên mở signal để kiểm tra. Đây không phải bằng chứng nhân viên gây lỗi hoặc một can thiệp tạo tác động. Nhóm cần kiểm unique IDs, first QA statuses, complete source, rubric/process version và work mix. Các SLA/critical defect thresholds được giám sát độc lập với control limits. Nếu phát hiện source sai, ghi data-quality incident và restatement; nếu process shift được xác minh, xử lý theo severity và ownership. Không đưa W21 vào centerline để nới giới hạn. Chỉ thiết lập baseline mới sau khi có process version ổn định và đủ dữ liệu kiểm tra. Dashboard cần ghi rõ chart type, n_i, giả định và rule đã khóa trước để người xem hiểu ý nghĩa tín hiệu.”

## 24. Kết luận

**Control chart chỉ phát hiện những tín hiệu khác thường so với một baseline được định nghĩa đúng, không quyết định thay người, quy kết nguyên nhân hay chứng minh tác động nhân quả.** Để lựa chọn hợp lý, trước hết phải phân biệt **biến liên tục và thuộc tính, một phép đo và rational subgroup, defective units và defect counts, constant opportunity và variable exposure**. Sau đó kiểm tra distribution, independence, subgroup construction, process stationarity, overdispersion, seasonality và chất lượng nguồn dữ liệu.

Trong các ví dụ DATA_ANALYTICS giả lập: **I–MR** từ 20 ngày baseline có center **41,35 phút**, giới hạn **36,03–46,67**, nên ngày 22=49 phút phát signal. **p chart** từ 20 tuần baseline có \(159/3100≈5,129\%\), tuần W21 \(25/200=12,5\%\) vượt UCL n200≈9,808%; biến thiên mẫu số làm UCL thay theo n. **u chart** có 55 defects/940 exposures, kỳ mới 18 defects/100 exposures vượt UCL≈0,131078. Các signal cần kiểm chứng nguồn, case mix, giả định và severity; chúng chưa phải root cause.

Một hoạt động SPC có ích phải có **baseline phase I được kiểm chứng, limits phase II đóng băng, metric contract, n/exposure công khai, rule predeclared, data-quality gates, owner và runbook phản hồi**. Nếu quy trình ổn định nhưng vẫn vi phạm SLA, bài toán là cải tiến năng lực; nếu signal xuất hiện, cần điều tra trước khi thay đổi quy trình. Kết hợp các nguyên tắc này với Python/R/SQL để bảo đảm số học và theo dõi vận hành, nhóm phân tích mới có thể đưa ra **khuyến nghị kinh doanh có căn cứ**.
