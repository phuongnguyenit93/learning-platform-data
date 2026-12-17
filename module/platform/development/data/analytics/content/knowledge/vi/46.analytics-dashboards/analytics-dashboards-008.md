# Thiết kế cảnh báo theo mức độ quan trọng và khả năng hành động

Một dashboard cho thấy **lỗi thanh toán tăng đột biến vào thứ Năm**, **tỷ lệ người dùng gửi liên hệ đủ điều kiện giảm vào thứ Ba**, và **số liên hệ ngày thứ Bảy thấp bất thường**. Có nên gửi ba thông báo đỏ tới toàn bộ lãnh đạo? Chưa chắc. Hai tín hiệu đầu có thể đáng xử lý theo hai quy trình khác nhau; tín hiệu thứ Bảy có thể chỉ là **nguồn ghi nhận liên hệ chưa hoàn tất**, nên thông điệp phù hợp là **cảnh báo chất lượng dữ liệu** chứ không phải kết luận khách hàng rời bỏ sản phẩm.

Trong chương **Dashboard phân tích** thuộc dịch vụ **DATA_ANALYTICS**, bài này hướng dẫn thiết kế cảnh báo dựa trên **mức độ quan trọng, khả năng hành động, độ tin cậy của dữ liệu và trách nhiệm phản ứng**. Mục đích không phải khiến dashboard phát càng nhiều “điểm đỏ” càng tốt, mà là giúp người nhận **biết điều gì đã xảy ra, có thể tin phần nào, cần làm gì, ai xử lý và khi nào phải leo thang**. Các ví dụ sử dụng Python hoặc R để khám phá dữ liệu, kiểm tra ngưỡng, tổng hợp bằng chứng và đề xuất quyết định có căn cứ.

**Tất cả số liệu, vai trò, mức ưu tiên P0/P1/P2, điều kiện cảnh báo, mục tiêu phản hồi và kết quả trong bài đều là giả định tổng hợp để học tập**, không phải quy định của doanh nghiệp thật. Những ví dụ phụ được đánh dấu **độc lập** và không được cộng vào bộ dữ liệu chính.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **metric, indicator, anomaly, alert, incident và business decision**.
2. Đánh giá alert theo hai chiều **importance/severity** và **actionability**, không chỉ độ lệch thống kê.
3. Viết một **alert contract** có điều kiện phát, kỳ đo, mẫu số, độ trễ, người nhận và hành động dự kiến.
4. Phân biệt **business metric degradation** với **data-quality degradation**.
5. Đặt **data-completeness gate**, tránh suy diễn từ dữ liệu chưa chốt hoặc missing.
6. Kết hợp **baseline theo ngữ cảnh, threshold tuyệt đối, tỷ lệ, quy mô ảnh hưởng và điều kiện mẫu tối thiểu**.
7. Hiểu tại sao **p-value, z-score hoặc IQR outlier** không tự là mức độ nghiêm trọng.
8. Định nghĩa **P0/P1/P2/P3** theo chính sách minh họa, cùng thời gian xác nhận và leo thang.
9. Thiết kế **routing, deduplication, grouping, cooldown, hysteresis và resolution**.
10. Dùng **Python/pandas/NumPy** để tạo rule-based alerts trên dữ liệu có timestamp/coverage.
11. Triển khai logic tương đương ở **base R** và minh họa truy vấn **PostgreSQL**.
12. Đối soát **số người duy nhất, tỷ lệ lỗi theo attempts và expected gap** mà không nhầm mẫu số.
13. Tạo nội dung thông báo có **bằng chứng, mức bất định, next action và owner**.
14. Đo **precision/recall, false-alert rate, time to detect, time to acknowledge và response effectiveness**.
15. Biết khi nào cần **canary, guardrail hoặc escalation ngay** dù chưa có ý nghĩa thống kê.
16. Xây quy trình **đánh giá sau sự cố, cập nhật threshold và kiểm soát alert fatigue**.
17. Hiểu giới hạn của mẫu thử nhỏ, số liệu tổng hợp và thay đổi chế độ hoạt động.
18. Trình bày một **đề xuất cấu hình cảnh báo** có khả năng kiểm toán và triển khai an toàn.

## 2. Từ dashboard tới hệ thống phản ứng

Một dashboard chỉ **hiển thị số**. Một alert có ích cần đặt số đó vào một **chuỗi phản ứng**:

~~~text
Câu hỏi kinh doanh / vận hành
  ↓
Metric contract và nguồn dữ liệu
  ↓
Kiểm tra coverage + freshness + chất lượng
  ↓
Baseline và điều kiện phát alert
  ↓
Đánh giá mức độ quan trọng & khả năng hành động
  ↓
Gom nhóm / khử trùng / định tuyến / thông báo
  ↓
Owner xác nhận và kiểm tra nguyên nhân
  ↓
Xử lý, rollback hoặc theo dõi
  ↓
Đóng incident, gắn nhãn kết quả, cải tiến rule
~~~

Nếu không có người nhận hoặc hành động phù hợp, một điểm đỏ có thể chỉ tạo **nhiễu**. Nếu cảnh báo phát trước khi dữ liệu được cập nhật đầy đủ, đội vận hành có thể **điều tra sự cố không hề xảy ra**. Và nếu một sự cố thanh toán quan trọng chỉ xuất hiện như một đường màu đỏ không được đẩy tới on-call, dashboard đẹp vẫn không giúp hệ thống phản ứng.

### 2.1. Thuật ngữ

| Thuật ngữ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Metric** | Đại lượng có định nghĩa, đơn vị, kỳ đo và mẫu số | Payment failures / attempts theo ngày |
| **KPI** | Metric gắn mục tiêu kinh doanh | Qualified-contact rate |
| **Baseline** | Mức tham chiếu được xác định từ ngữ cảnh và kỳ lịch sử | 10% liên hệ đủ điều kiện cùng thứ |
| **Signal/anomaly** | Quan sát có vẻ khác mức bình thường hoặc ngưỡng | Lỗi thanh toán 15% |
| **Alert** | Thông báo phát theo **quy tắc**, kèm bối cảnh và hành động | P0 payment-failure |
| **Incident** | Vấn đề đã được xác minh/đang điều phối xử lý | Cổng thanh toán lỗi sau release |
| **Escalation** | Chuyển lên owner/cấp trách nhiệm cao hơn khi đáp ứng điều kiện | P0 không được ACK |
| **Resolution** | Bằng chứng sự cố đã khắc phục hoặc alert được phân loại | Fix được xác nhận bằng logs |

**Alert không đồng nghĩa incident đã được xác nhận.** Điều kiện phát chỉ giúp **ưu tiên kiểm tra**, chưa kết luận nguyên nhân nhân quả. Cũng không nên hạ thấp một cảnh báo an toàn nghiêm trọng chỉ vì thiếu số liệu đủ lớn để tính p-value.

## 3. Hai chiều quan trọng: mức độ ảnh hưởng và khả năng hành động

Hãy đặt hai câu hỏi độc lập:

1. **Importance/severity:** nếu tín hiệu thật, có thể gây hại/thiệt hại thế nào? Ảnh hưởng bao nhiêu người, số giao dịch, doanh thu, uy tín, an toàn hoặc nghĩa vụ pháp lý? Có khẩn cấp không?
2. **Actionability:** người nhận có thể làm **hành động cụ thể và hợp lệ** để giảm tác hại hoặc xác minh nguyên nhân không? Họ có quyền, runbook, log, thời hạn và đường phục hồi không?

| | **Khả năng hành động cao** | **Khả năng hành động thấp/chưa rõ** |
| --- | --- | --- |
| **Quan trọng cao** | **Phản ứng ngay:** alert tới owner, kiểm tra và giảm hại | **Escalate để tìm owner/triage:** không được bỏ qua chỉ vì chưa rõ cách xử lý |
| **Quan trọng thấp** | Tự động sửa an toàn hoặc tạo ticket theo ca, không nhất thiết page | Quan sát trong báo cáo định kỳ, không bắn thông báo lặp |

Một tín hiệu **quan trọng cao nhưng chưa có cách xử lý rõ** vẫn cần **người chịu trách nhiệm điều tra**. Không dùng “actionability thấp” như lý do để tắt cảnh báo vi phạm dữ liệu/an toàn. Ngược lại, một biến động bé nhưng dễ bấm nút sửa cũng không tự xứng đáng đánh thức on-call lúc nửa đêm.

### 3.1. Severity không phải độ lệch chuẩn

Một nhóm nhỏ có lỗi 10/10 giao dịch (100%) nhưng chỉ 10 attempts có thể có tỷ lệ lỗi rất cao, cần điều tra vì một số nhóm thiết bị cụ thể có nguy cơ bị chặn. Một hệ thống khác lỗi 5% trên **100.000 attempts** có thể ảnh hưởng hàng nghìn người dù độ lệch thống kê thấp hơn. Đánh giá cần **tỷ lệ, số tuyệt đối, phân khúc, mức độ tổn hại và khả năng phục hồi**, không chỉ một con số z-score.

### 3.2. Hậu quả không luôn quy đổi thành tiền

Rò rỉ dữ liệu, sai phân quyền truy cập, một giao dịch trái phép hoặc ảnh hưởng khả năng tiếp cận có thể thuộc **hard safety constraints**: cần stop/escalate theo chính sách dù số tiền ước lượng nhỏ. Việc ghép tất cả vào một điểm tác động tiền tệ có thể che một rủi ro không được phép đánh đổi.

## 4. Nhu cầu người nhận quyết định kênh cảnh báo

| Vai trò giả định | Cần biết | Cách cung cấp phù hợp |
| --- | --- | --- |
| **Payment on-call** | Dịch vụ thanh toán có lỗi cần dừng/khôi phục ngay? | Page P0, dashboard kỹ thuật, runbook |
| **Growth/CRM owner** | Liên hệ đủ điều kiện giảm đủ lớn, nguồn có đáng tin? | P1 qua kênh công việc, drill-down funnel |
| **Data Engineering** | Sự kiện liên hệ có bị mất/trễ, coverage nào chưa đủ? | DATA_QUALITY alert và job lineage |
| **Product owner** | Tác động và trade-off, có cần rollback/reprioritize? | Tổng hợp incident + bằng chứng |
| **Lãnh đạo** | Ảnh hưởng, trạng thái xử lý, quyết định cần phê duyệt | Status summary, không phải 50 duplicate pages |
| **Nhà phân tích** | Quy tắc có false alarms, missing hay drift? | Alert-quality review/validation |

**Người nhận không phải người có thể hành động** sẽ tạo alert fatigue hoặc chuyển tiếp lòng vòng. Mỗi rule cần **primary owner, backup owner và escalation path**; không dùng danh sách email “mọi người” như cách thay thế trách nhiệm.

## 5. Metric contract của tình huống xuyên suốt

Ta xây một dashboard giả định cho nền tảng cho thuê:

| Metric | Đơn vị và định nghĩa | Cửa sổ | Cần nguồn nào đủ? |
| --- | --- | --- | --- |
| **Eligible users** | Số **người dùng duy nhất** đủ điều kiện vào funnel trong ngày, dedup ID | Ngày HCM | User eligibility/visit tracking |
| **Qualified-lead users** | Số người eligible có **ít nhất một liên hệ đủ điều kiện** trong cùng ngày, dedup theo user | Ngày HCM | Qualified-contact events + eligibility |
| **Lead rate** | `qualified\_lead\_users/eligible\_users`, chỉ khi mẫu số dương và hai nguồn đủ | Ngày HCM | Cả eligible và lead |
| **Payment attempts** | Số lần **attempt độc lập** được ghi nhận, dedup attempt ID | Ngày HCM | Payment attempt logs |
| **Failed attempts** | Số payment attempts thất bại theo status final trong cùng mẫu số | Ngày HCM | Payment final-status logs |
| **Failure rate** | `failed\_attempts/payment\_attempts`, chỉ khi source complete | Ngày HCM | Attempt + final-status |
| **Data freshness** | Nguồn đã chốt kỳ/ngày, có watermark hay chưa | As-of review | Per-source completeness |

**Hai tỷ lệ có mẫu số khác nhau:** lead rate tính **người dùng**, payment failure rate tính **attempts**. Một người có thể thực hiện nhiều attempts, nên không cộng hai tử số hoặc so chúng như cùng một đơn vị. Hợp đồng này **không** định nghĩa lead conversion “trong 7 ngày”; nó là qualified contact **cùng ngày báo cáo**, khác mục đích so với cohort attribution dài hơn.

### 5.1. Thời gian và trạng thái quan sát

- Reporting timezone: **Asia/Ho_Chi_Minh**.
- Mỗi hàng: **một ngày** cho một thị trường và dịch vụ giả định.
- Training/baseline: **02/11–29/11/2026**, gồm **28 ngày đã chốt**.
- Evaluation: **30/11–06/12/2026**, gồm **7 ngày**.
- Bản snapshot chấm các ngày evaluation: **07/12/2026 lúc 10:00 HCM**.
- Đúng tại snapshot này, nguồn qualified leads của **05/12 vẫn chưa hoàn chỉnh** dù các nguồn payment và eligible users đã chốt.
- Các ngày khác trong evaluation có đủ cả các nguồn.

Không lấy số của **nửa ngày** so với baseline full-day. Nếu cần realtime, phải tạo **baseline cùng mức maturity** hoặc monitor tốc độ sự kiện theo giờ/phút với expected ingestion lag riêng.

## 6. Baseline có ngữ cảnh, không dùng ngưỡng một số cho mọi ngày

Vì thứ Sáu và thứ Bảy có nhiều người đủ điều kiện hơn, **số lead kỳ vọng** nên dựa trên exposure, không áp ngưỡng “dưới 100 leads là xấu” cho mọi ngày.

Ở bộ dữ liệu tổng hợp, **mỗi tuần training lặp lại cùng một mẫu tham chiếu** để người học đối soát được số học; đây là giản lược phục vụ bài tập, **không phải dữ liệu đủ để suy phân phối noise hoặc false positive rate**:

| Thứ | Eligible users | Qualified-lead users | Lead rate | Payment attempts | Failed attempts |
| --- | ---: | ---: | ---: | ---: | ---: |
| **T2** | 1.000 | 100 | **10%** | 200 | 4 |
| **T3** | 1.100 | 110 | **10%** | 220 | 5 |
| **T4** | 1.150 | 115 | **10%** | 230 | 5 |
| **T5** | 1.200 | 120 | **10%** | 240 | 5 |
| **T6** | 1.800 | 180 | **10%** | 360 | 7 |
| **T7** | 1.700 | 170 | **10%** | 340 | 7 |
| **CN** | 1.200 | 120 | **10%** | 240 | 5 |
| **Tổng 1 tuần** | **9.150** | **915** | **10%** | **1.830** | **38** |

Training bốn tuần có tổng:

\[
\boxed{
\begin{aligned}
N_{\mathrm{eligible,train}}&=4(9.150)=36.600,\\
N_{\mathrm{lead,train}}&=4(915)=3.660,\\
N_{\mathrm{attempt,train}}&=4(1.830)=7.320,\\
N_{\mathrm{failure,train}}&=4(38)=152.
\end{aligned}
}
\]

Median lead rate theo mỗi thứ là **10%**, vì bốn lần của từng thứ giống nhau trong dữ liệu tổng hợp. Failure rate train gộp `152/7.320\approx2{,}08\%`; **không phải 2% chính xác**. Ngưỡng alert trong bài là **ngưỡng quản lý rủi ro giả định**, *không* phải confidence bound 95% hay ngưỡng đã học từ IQR với n=4/weekday (IQR ở đây bằng 0 do lặp).

### 6.1. Dữ liệu production nên có gì thêm?

Một baseline thật nên xem:

- Ít nhất nhiều tuần/chu kỳ đủ để kiểm tra **weekday, holiday, campaign, trend và regime shifts**.
- Chất lượng dữ liệu theo nguồn; không học các ngày đã xác nhận có lỗi pipeline như trạng thái “bình thường”.
- Khác biệt **số người, tỷ lệ, quy mô nhóm và variance** giữa kênh/vùng/thiết bị.
- Mô hình counts/rates phù hợp và **empirical false-alert rate** trên nhiều kỳ đã có nhãn xác minh.
- Không fit lại threshold bằng chính ngày đang đánh giá (**temporal leakage**).

## 7. Tuần đánh giá: ba tín hiệu khác bản chất

| Ngày | Thứ | Eligible | Leads ghi nhận | Payment attempts | Failed attempts | Lead source complete? | Payment complete? |
| --- | --- | ---: | ---: | ---: | ---: | --- | --- |
| **30/11** | T2 | **1.000** | **100** | **200** | **4** | Có | Có |
| **01/12** | T3 | **1.100** | **66** | **220** | **6** | Có | Có |
| **02/12** | T4 | **1.150** | **112** | **230** | **6** | Có | Có |
| **03/12** | T5 | **1.200** | **120** | **240** | **36** | Có | Có |
| **04/12** | T6 | **1.800** | **180** | **360** | **7** | Có | Có |
| **05/12** | T7 | **1.700** | **102** | **340** | **8** | **Không** | Có |
| **06/12** | CN | **1.200** | **116** | **240** | **5** | Có | Có |
| **Tổng tuần** | | **9.150** | **796 ghi nhận** | **1.830** | **72** | **Không đủ toàn tuần** | Có |

**Eligible source hoàn chỉnh cho cả bảy ngày**; chỉ riêng `lead\_source\_complete` thứ Bảy là false. Vì vậy không được trình bày **796/9.150≈8,70%** là lead rate chuẩn của **cả tuần**: tử số thứ Bảy có thể thiếu. Ngược lại `72/1.830≈3,93%` là tỷ lệ payment attempts thất bại được coi đầy đủ **theo giả định completeness** của bộ dữ liệu.

### 7.1. Hai bất thường business được cài, một bất thường nguồn

Các tình huống giả định chủ đích:

- **Thứ Ba 01/12:** lead rate **66/1.100=6%**, so tham chiếu **10%**; dữ liệu chốt. Cần triage nguyên nhân funnel.
- **Thứ Năm 03/12:** failure rate **36/240=15%**, cao hơn mức tham chiếu thứ Năm `5/240≈2,08\%`; dữ liệu chốt. Cần phản ứng kỹ thuật ngay.
- **Thứ Bảy 05/12:** leads ghi nhận `102/1.700=6\%` **nhưng nguồn chưa chốt**; không có quyền kết luận lead rate thực là 6%. Đây là **data-quality alert**, cần xử lý pipeline, không là một business incident đã xác nhận.

**Các ngày còn lại được coi bình thường theo thiết kế ví dụ.** Nhãn này được đưa ra để giải thích rule, không phải kết quả điều tra trên hệ thống thật. Production phải có **incident verification** độc lập trước khi đo precision.

## 8. Quy tắc cảnh báo cần có điều kiện rõ ràng

Bộ rule tổng hợp dùng ba nhóm độc lập:

| Rule | Điều kiện phát sau data gate | Mức / owner | Ý định |
| --- | --- | --- | --- |
| **PAYMENT_FAILURE_SPIKE** | Payment source complete, `attempts\ge100` và `failed/attempts\ge10\%` | **P0**, Payment on-call | Kiểm tra/tạm dừng luồng lỗi nghiêm trọng |
| **QUALIFIED_LEAD_DROP** | Lead + eligible source complete, `eligible\ge500`, `lead\_rate\le7\%`, thấp hơn weekday baseline **≥3pp**, expected gap **≥30 người** | **P1**, Growth/Product analyst | Điều tra funnel/UX/campaign và nguồn |
| **LEAD_SOURCE_GAP** | Sau cutoff dữ liệu và `lead\_source\_complete=FALSE/UNKNOWN` | **P1-DATA**, Data Engineering | Sửa ingestion, không suy business decline |

Ngưỡng là **policy minh họa**, không được diễn giải “xác suất sự cố 95%”. Với payment, điều kiện `attempts\ge100` giúp giảm nhiễu tỷ lệ ở traffic rất nhỏ nhưng **không** được làm mất cảnh báo nghiêm trọng trên phân khúc có ít attempts: nếu có lỗi giao dịch trái phép, mất tiền hoặc privacy breach, hard safety rule cần vận hành **độc lập threshold mẫu số**.

### 8.1. Thứ tự đánh giá an toàn

1. Kiểm tra **hard safety incidents** và nguồn dữ liệu kỹ thuật.
2. Kiểm tra **coverage/freshness** cho từng metric trước khi chia.
3. Nếu thiếu nguồn, tạo **DATA_GAP**; business KPI có trạng thái **UNKNOWN**.
4. Nếu đủ nguồn, tính metric và baseline cùng grain/ngữ cảnh.
5. Áp điều kiện threshold, min exposure, materiality.
6. Kiểm tra **dedup/incidents đang mở** để không gửi lặp cùng sự cố.
7. Route theo **owner và severity**, kèm hành động và đường drill-down.

Không chờ p-value cho **hard harm**. Nhưng cũng không suy ra “hệ thống thanh toán đã hỏng” chỉ vì trigger rate vượt 10%; sự cố phải được **xác minh bằng log/triage**, kể cả trường hợp tăng tỷ lệ lỗi do nguồn attempts bị ghi thiếu.

## 9. Tính expected gap đúng mẫu số

Với lead rate baseline theo thứ là 10%, số lead kỳ vọng **mang tính tham chiếu mô tả**:

\[
E_{\mathrm{ref,lead}}(d)
=\mathrm{eligible}(d)\times0{,}10.
\]

Thứ Ba:

\[
\begin{aligned}
E_{\mathrm{ref,lead}}(\mathrm{T3})&=1.100(0{,}10)=110,\\
\mathrm{observed\ leads}&=66,\\
\mathrm{gap}&=110-66=\boxed{44\text{ người}},\\
\mathrm{rate\ gap}&=10\%-6\%=\boxed{4pp}.
\end{aligned}
\]

Thứ Tư:

\[
E_{\mathrm{ref}}=1.150(0{,}10)=115,\quad
\mathrm{gap}=115-112=\boxed{3},
\]

nên không phát alert theo điều kiện `gap\ge30`, dù thấp nhẹ hơn baseline.

**Thứ Bảy:** `1.700(0{,}10)-102=68` là **khoảng chênh giữa tham chiếu và số đã ingest**, *không* là “68 leads bị mất” vì `lead\_source\_complete=FALSE`. Metric đúng là **UNKNOWN**; 68 không được dùng làm lost business hoặc kết luận funnel decline.

### 9.1. Gap so baseline không phải thiệt hại nhân quả

Thứ Ba thiếu 44 người so tham chiếu, nhưng không được nói “sự cố đã gây mất chính xác 44 khách”. Nhu cầu thật trong một ngày có thể thấp hơn do chiến dịch, lịch lễ, thời tiết, vùng hoặc thay đổi user mix. Muốn ước lượng **causal lost leads**, cần counterfactual đáng tin, dữ liệu so sánh hoặc thiết kế nhận dạng phù hợp. Alert chỉ cung cấp **tín hiệu triage**, không là bằng chứng nguyên nhân.

## 10. Tính tỷ lệ lỗi thanh toán và ý nghĩa của sự kiện

Thứ Năm:

\[
\begin{aligned}
\mathrm{failure\ rate}&=\frac{36}{240}
=\boxed{15\%},\\
\mathrm{reference\ rate}_{T5}&=\frac5{240}
\approx\boxed{2{,}08\%},\\
\mathrm{observed\ minus\ reference\ failures}
&=36-5=\boxed{31\text{ attempts}}.
\end{aligned}
\]

**31** là số attempts thất bại **vượt lượng tham chiếu theo mẫu tổng hợp**, chưa chắc là 31 bookings/hợp đồng bị mất; một attempt thất bại có thể được retry thành công. Dù vậy sự thay đổi lớn, cùng 240 attempts đầy đủ, đủ điều kiện **P0 theo policy giả định** để kiểm tra cổng thanh toán, release gần đây và khả năng tạm dừng luồng lỗi.

### 10.1. Vì sao không chỉ nhìn tỷ lệ lỗi của cả tuần?

Toàn bộ payment week:

\[
\frac{72}{1.830}\approx\boxed{3{,}93\%},
\]

so baseline weekly:

\[
\frac{38}{1.830}\approx\boxed{2{,}08\%}.
\]

Tăng theo tuần có thể bị **làm loãng** bởi sáu ngày bình thường, che incident Thursday **15%**. Vì vậy dashboard có thể có **daily incident monitor** và **weekly trend view** với ý nghĩa khác nhau. Không sử dụng tỷ lệ tổng tuần làm điều kiện duy nhất cho cảnh báo lỗi cấp vận hành nếu thiệt hại có thể phát sinh chỉ trong vài giờ.

## 11. Cổng chất lượng dữ liệu: thiếu quan sát khác kết quả bằng 0

Một dashboard có thể hiển thị **0** vì hệ thống không ghi nhận gì hoặc vì **không nhận được dữ liệu**. Hai trường hợp đó có quyết định rất khác:

| Trạng thái | Ví dụ | Cách xử lý |
| --- | --- | --- |
| **Verified zero** | Nguồn đã chốt, không có user nào tạo lead | Tính metric bằng 0, có thể phát business alert |
| **Partial observations** | Đã ingest 102 leads nhưng source chưa hoàn chỉnh | Đặt business metric **UNKNOWN** |
| **No source data** | Không có bản ghi cho cả một ngày; chưa biết nguồn có hoạt động | DATA_GAP, không `fillna(0)` |
| **Late arrivals** | Events của ngày hôm qua xuất hiện sau cutoff | Chính sách watermark/replay/revision |
| **Duplicated events** | Một retry được đếm thành ba attempts | Data integrity alert, dedup theo ID |
| **Denominator zero** | Không có eligible users nhưng lead count dương | Không tính rate; kiểm tra contract |
| **Conflicting coverage** | Payment đầy đủ nhưng lead events thiếu | Payment có thể chấm; lead **UNKNOWN** |

**Điểm then chốt:** completeness phải đặt **theo metric hoặc từng nguồn**, không đặt một flag duy nhất cho toàn ngày. Thứ Bảy 05/12 có payment source đầy đủ nhưng lead source chưa đủ; payment rate `8/340\approx2{,}35\%` có thể xem như quan sát hợp lệ, trong khi lead rate `102/1.700` **không đủ điều kiện làm bằng chứng business**.

### 11.1. Data freshness và thời điểm chốt

Giả định bộ daily snapshot được đánh giá sau **10:00 HCM ngày 07/12**. Theo hợp đồng, số liệu của tất cả các ngày 30/11–06/12 lẽ ra phải đủ ở thời điểm đó. Nếu ngày 05/12 còn thiếu event, data engineering nhận **LEAD_SOURCE_GAP**; không tự cho rằng hôm đó ít người gửi liên hệ.

Trong hệ thống có late events bình thường, deadline nên dựa trên **empirical ingestion lag/SLAs** đã đo, không đặt tùy ý 10:00 chỉ vì dễ viết code. Bất kỳ thời điểm cutoff nào cũng phải ghi timezone, nguồn dữ liệu, lý do chốt và khả năng backfill.

### 11.2. Khác nhau giữa alert dữ liệu và alert kinh doanh

**DATA_GAP:** “Dữ liệu lead ngày 05/12 chưa chốt, cần kiểm tra ingestion job và watermark.” Đây là **một vấn đề đo lường**, cần owner dữ liệu.

**LEAD_DROP:** “Sau khi xác minh nguồn đủ, tỷ lệ lead ngày 01/12 là 6%, thấp hơn baseline 10% với gap 44 người.” Đây là **tín hiệu vận hành/kinh doanh**, cần điều tra funnel.

Hai alert không nhất thiết có cùng severity, người nhận hoặc hành động. Nếu dùng pipeline thiếu để tạo cả DATA_GAP lẫn LEAD_DROP trên cùng ngày, đội vận hành có thể điều tra sai và mất niềm tin vào dashboard.

## 12. Phân tầng mức ưu tiên P0–P3 theo tác động

Không có chuẩn P0/P1 thống nhất mọi tổ chức. Bảng sau là **quy ước minh họa**, cần chủ sở hữu và khả năng thực thi trước khi triển khai:

| Mức | Mô tả tác động và thời gian | Ví dụ | Hành động |
| --- | --- | --- | --- |
| **P0 — Critical** | Có nguy cơ mất giao dịch, dữ liệu hoặc an toàn lớn, cần phản ứng ngay | Payment failures 15% trên 240 attempts | **Page on-call**, ACK mục tiêu **5 phút**, kiểm tra & giảm hại |
| **P1 — High** | KPI trọng yếu suy giảm có đủ dữ liệu hoặc nguồn KPI quan trọng mất lâu | Lead rate 6% đã chốt; lead source gap | Route owner, ACK mục tiêu **30 phút** |
| **P2 — Medium** | Biến động đáng xem nhưng chưa khẩn hoặc cần thêm điều kiện | Tỷ lệ thấp nhẹ hai ngày | Tạo ticket, xử lý trong giờ làm |
| **P3 — Informational** | Chỉ là thay đổi nhỏ/theo dõi xu hướng | Tăng traffic vào thứ Sáu đúng mùa vụ | Dashboard/digest, không page |

**P0 là chính sách phản ứng, không phải 95% confidence.** Không có p-value nào được tính để gán P0 trong ví dụ; ngưỡng payment 10% và attempts≥100 là một **business/operational policy** giả định. Đội vận hành cần đặt threshold dựa trên **mức thiệt hại, khả năng khôi phục, incident history và alert budget**.

### 12.1. Severity và certainty là hai trục khác nhau

Một cảnh báo có thể **P0 và chưa rõ nguyên nhân**: ta biết failure rate trên nguồn đủ rất cao và rủi ro xử lý thanh toán đáng kể, nhưng chưa biết do code, đối tác hay người dùng. Bản tin nên nói **“Payment-failure rate 15%; nguyên nhân chưa xác minh”**, không nói **“Bản phát hành mới gây lỗi”** khi chưa có bằng chứng.

Một thông điệp khác có thể **P1-DATA với severity business chưa xác định**: dữ liệu cần sửa gấp vì KPI không thể báo; không dùng mức P1-DATA để suy rằng người dùng mất 68 contacts.

### 12.2. Severity không phụ thuộc độ quen thuộc của người nhận

Nếu một cảnh báo quan trọng cao nhưng không có owner, việc phải làm là **tìm/escalate đúng owner**, không hạ mức xuống P3 vì “không biết ai xử lý”. Ngược lại, để đội on-call có thể hành động không có nghĩa mọi tín hiệu cần gửi page vào ban đêm.

## 13. Actionability phải được mô tả bằng một động từ cụ thể

Một alert có actionability tốt trả lời được:

1. **Ai** có quyền làm gì?
2. **Kiểm tra tín hiệu nào đầu tiên** để phân biệt lỗi dữ liệu với lỗi thực?
3. **Hành động giảm hại** nào có sẵn: rollback, failover, sửa ingestion, liên hệ đối tác, điều chỉnh campaign?
4. **Mất bao lâu** để xác nhận và khi nào escalate?
5. **Làm sao biết đã khắc phục**, không chỉ “metric về lại bình thường”?

| Alert | Hành động đầu tiên | Hành động có thể tiếp theo | Bằng chứng đóng |
| --- | --- | --- | --- |
| **PAYMENT_FAILURE_SPIKE** | Kiểm tra status codes, attempt logs, phân bố provider/version | Tạm dừng luồng lỗi, rollback release khi có chứng cứ | Error rate hồi phục, attempts hợp lệ và không còn giao dịch sai |
| **QUALIFIED_LEAD_DROP** | Xác minh coverage, channel mix, funnel steps, recent changes | Điều tra UX, campaign, eligibility, thử rollback khi hợp lý | Nguồn đủ, nguyên nhân/giải pháp ghi nhận, metric theo dõi ổn |
| **LEAD_SOURCE_GAP** | Kiểm tra job, watermark, schema và offset ingest | Retry/replay job, sửa parser, backfill hợp lệ | Cửa sổ nguồn đủ, số liệu đối soát, incident kết thúc |

**Đừng tự động rollback** mọi thứ khi thấy tỷ lệ payment cao; trước tiên xác minh hậu quả và cơ chế lỗi, trừ hard-stop runbook đã có điều kiện an toàn rõ. Tự động hành động quá mức có thể tạo **secondary incident**. Với rủi ro privacy hay giao dịch sai đã xác minh, cần có cơ chế dừng phù hợp ngay.

### 13.1. Actionability thấp có thể là vấn đề thiết kế hệ thống

Một rule “số người active giảm” nhưng không có runbook, lineage hay người chịu trách nhiệm thường tạo cảnh báo khó hành động. Thay vì bỏ mặc, có thể:

- Chuyển sang **weekly review** cho tới khi có triage path.
- Bổ sung **drill-down theo funnel/channels** và nguồn data.
- Tách rule thô thành các alert theo service owner.
- Gắn ticket owner để viết **runbook đầu tiên**.
- Xem lại có thật sự cần push notification không, hay dashboard là đủ.

## 14. Thứ tự ưu tiên của ba alerts trong ví dụ

Sau các điều kiện dữ liệu:

| Ngày | Rule | Mức | Importance | Actionability | Owner | Cần phản ứng |
| --- | --- | --- | --- | --- | --- | --- |
| **03/12** | PAYMENT_FAILURE_SPIKE | **P0** | Cao: 36/240 failed attempts | Cao: log/provider/rollback path | Payment on-call | **Ngay** |
| **01/12** | QUALIFIED_LEAD_DROP | **P1** | Cao: rate giảm 4pp, reference gap 44 | Khá cao: phân tích funnel & changes | Growth/Product analyst | Trong checkpoint theo SLA |
| **05/12** | LEAD_SOURCE_GAP | **P1-DATA** | Cao cho **tính tin cậy KPI**, chưa biết business harm | Cao: ingestion/watermark | Data Engineering | Sửa/đánh dấu unknown |

Thứ Bảy **không đồng thời phát QUALIFIED_LEAD_DROP**, dù tỷ lệ quan sát 6%, vì lead source chưa đủ. Điều đó giúp bảng cảnh báo **không trùng nguyên nhân đo lường** với nguyên nhân kinh doanh.

### 14.1. Không nhân điểm importance × actionability thành chân lý

Một tổ chức có thể dùng scoring 0–5 cho impact, urgency, actionability để sắp danh sách P1/P2, nhưng **trọng số là policy có thể tranh luận**, không phải xác suất sự cố. Ví dụ một privacy breach có **importance cực cao** dù actionability ban đầu thấp; phép nhân cho điểm 0 nếu actionability=0 sẽ sai nguy hiểm.

Quy tắc bền vững hơn là:

1. **Hard-safety class** luôn escalation theo quy định.
2. Trong phần còn lại, gán **severity bằng impact × urgency theo tiêu chí đã thống nhất**.
3. Dùng actionability để chọn **routing và next action**, không hạ severity của rủi ro quan trọng.
4. Kiểm tra **alert volume và điều kiện thông báo** trên nhãn sự cố đã xác minh.

## 15. Thông báo cảnh báo phải nói được “vì sao tôi nhận cái này?”

Một bản tin tốt có:

- **Tiêu đề:** metric + hướng thay đổi + severity + window.
- **Observed value:** numerator, denominator, unit, timezone.
- **Baseline / threshold:** nguồn và phương pháp tham chiếu.
- **Completeness state:** chốt/chưa chốt và as-of.
- **Scope:** vùng, kênh, phiên bản nếu đã xác minh.
- **Potential impact:** khoảng chênh so tham chiếu, không biến thành thiệt hại nhân quả.
- **Action owner/runbook:** người trực, thao tác đầu tiên, nguồn drill-down.
- **Escalation:** ai nhận nếu không ACK và sau bao lâu.
- **Status/incident ID:** để không gửi bản tin mới trùng vấn đề.

### 15.1. Ba thông báo mẫu

> **P0 · Payment failure spike · 03/12/2026 (HCM).** 36/240 payment attempts thất bại (**15%**), vượt ngưỡng policy **≥10%** với ≥100 attempts; nguồn payment đã chốt. Mức tham chiếu thứ Năm: 5/240≈2,08%, tức cao hơn 31 failed attempts so tham chiếu. **Nguyên nhân chưa xác minh.** Owner: Payment on-call. **Kiểm tra error codes/provider/release và đánh giá rollback theo runbook; ACK mục tiêu 5 phút.**

> **P1 · Qualified lead-rate drop · 01/12/2026 (HCM).** 66/1.100 người eligible gửi qualified contact (**6%**) so weekday baseline **10%**; thấp hơn **4pp**, expected gap **44 người**. Cả nguồn eligible/lead đã chốt. **Chưa khẳng định mất 44 khách do lỗi sản phẩm.** Owner: Growth/Product analyst. **Kiểm tra traffic mix, funnel, attribution và thay đổi gần đây; ACK mục tiêu 30 phút.**

> **P1-DATA · Lead source incomplete · 05/12/2026 (HCM).** Nguồn qualified-lead chưa chốt ở snapshot 07/12 10:00 HCM; observed leads **102/1.700 eligible** chỉ là số hiện có, **lead rate = UNKNOWN**. **Không phát LEAD_DROP** cho ngày này. Owner: Data Engineering. **Kiểm tra ingestion job, watermark, backfill/replay và xác minh completeness; ACK mục tiêu 30 phút.**

Các bản tin trên chỉ là **mẫu nội dung**, không giả định đã có hệ thống page/ticket thực sự phát chúng.

## 16. Bố cục dashboard: nơi đặt attention

<svg xmlns="http://www.w3.org/2000/svg" width="850" height="290" viewBox="0 0 850 290" role="img" aria-label="Sơ đồ phân vùng dashboard gồm trạng thái dữ liệu, danh sách alert, xu hướng và runbook">
  <rect x="12" y="10" width="826" height="270" rx="12" fill="#f8fafc" stroke="#64748b" stroke-width="1.5"/>
  <rect x="28" y="28" width="794" height="46" rx="7" fill="#dbeafe" stroke="#2563eb"/>
  <text x="42" y="48" font-size="16" font-family="sans-serif" fill="#1e3a8a">Metric contract + freshness / coverage + timestamp as-of</text>
  <text x="42" y="65" font-size="12" font-family="sans-serif" fill="#1e40af">KPI chỉ được so ngưỡng khi nguồn đủ; missing là UNKNOWN, không tự là zero.</text>
  <rect x="28" y="87" width="373" height="91" rx="7" fill="#fee2e2" stroke="#dc2626"/>
  <text x="42" y="109" font-size="16" font-family="sans-serif" fill="#991b1b">P0 / P1: Action queue</text>
  <text x="42" y="130" font-size="12" font-family="sans-serif" fill="#7f1d1d">Rule · Impact · Owner · Status · ACK</text>
  <text x="42" y="150" font-size="12" font-family="sans-serif" fill="#7f1d1d">Runbook · Incident ID · Escalation</text>
  <rect x="417" y="87" width="405" height="91" rx="7" fill="#e0f2fe" stroke="#0284c7"/>
  <text x="431" y="109" font-size="16" font-family="sans-serif" fill="#075985">Metric trend &amp; baseline</text>
  <text x="431" y="130" font-size="12" font-family="sans-serif" fill="#0c4a6e">Daily / weekday / segment</text>
  <text x="431" y="150" font-size="12" font-family="sans-serif" fill="#0c4a6e">Counts + ratios + denominator + uncertainty</text>
  <rect x="28" y="191" width="373" height="72" rx="7" fill="#fef9c3" stroke="#ca8a04"/>
  <text x="42" y="214" font-size="15" font-family="sans-serif" fill="#854d0e">Data-quality &amp; unknown queue</text>
  <text x="42" y="238" font-size="12" font-family="sans-serif" fill="#713f12">Watermark · Ingestion delay · Replay</text>
  <rect x="417" y="191" width="405" height="72" rx="7" fill="#dcfce7" stroke="#16a34a"/>
  <text x="431" y="214" font-size="15" font-family="sans-serif" fill="#166534">Alert health / postmortem</text>
  <text x="431" y="238" font-size="12" font-family="sans-serif" fill="#14532d">Precision · Volume · MTTD · MTTA · Feedback</text>
</svg>

Sơ đồ chỉ thể hiện **cấu trúc thông tin**, không phải dashboard đã chạy. Nếu công cụ hiển thị Markdown không hỗ trợ inline SVG, có thể biểu diễn cùng bốn khối bằng card/table: **data readiness**, **action queue**, **trend/baseline**, **alert health**.

### 16.1. Đặt “cần hành động ngay” trước biểu đồ đẹp

Thứ tự thường hữu ích:

1. Cảnh báo P0 đang mở, owner và mức độ ảnh hưởng.
2. Cổng dữ liệu cho metric chính: **OK/UNKNOWN**, as-of, freshness.
3. Danh sách alerts P1/P2 có status/ACK.
4. Metric trends có baseline và numerator/denominator.
5. Chi tiết root-cause, runbooks và lịch sử xử lý.
6. Hiệu quả hệ thống cảnh báo: **true/false alerts, fatigue, latency, drift**.

Không dùng màu đỏ cho **mọi delta âm** hoặc màu xanh cho **mọi delta dương**. Tăng failure rate là xấu, tăng qualified lead thường là tốt, tăng support contacts có thể là rủi ro hoặc do campaign hỗ trợ. Màu sắc phải dựa trên **semantics và trạng thái**, kèm nhãn chữ để người dùng không phụ thuộc vào màu.

## 17. Tránh alarm fatigue bằng grouping và deduplication

Một sự cố payment có thể tạo:

- 500 events `payment_failed`.
- Nhiều series theo provider/region/version.
- Cảnh báo failure rate 5 phút, 15 phút, 1 giờ.
- Ticket hỗ trợ tăng.
- Incident update từ nhiều nguồn.

**Không** nên gửi 500 pages cho một sự cố. Hệ thống cần gom theo **incident key** được định nghĩa:

\[
\boxed{
\mathrm{incident\_key}
=\mathrm{service}
+\mathrm{rule}
+\mathrm{scope}
+\mathrm{episode}.
}
\]

Ví dụ `payment/PAYMENT_FAILURE_SPIKE/all-regions/2026-12-03-episode-1`. Tái phát nhiều lần trong cùng episode cập nhật **cùng incident**, không tạo 20 P0 alerts không liên quan.

### 17.1. Dedup không được che sự cố mới

Không dùng “chỉ được page 1 lần/ngày” vô điều kiện. Nếu payment phục hồi rồi lỗi lại do nguyên nhân khác, cần **new episode** hoặc cập nhật severity và thông báo người chịu trách nhiệm. Dedup dựa trên **state, thời gian, scope, symptom và resolution**, với khả năng escalate khi ảnh hưởng mở rộng.

### 17.2. Điều kiện chống lặp

- **Grouping:** gom các metric từ cùng payment provider/release nếu cùng root cause đã xác minh.
- **Dedup:** một alert key có một incident đang mở, update count/peak thay vì page mới.
- **Cooldown:** giới hạn số push cùng incident trong khoảng hợp lý, nhưng vẫn cho **escalation critical**.
- **Hysteresis:** mở alert tại threshold cao hơn, đóng chỉ khi qua threshold thấp hơn/thời gian ổn định.
- **Snooze:** tạm hoãn thông báo cho sự kiện đã biết, phải có expiration/owner.
- **Silence window:** bảo trì được duyệt, phạm vi hẹp và có safety override.

Tất cả cơ chế phải có **audit trail**: ai silence, lý do, hạn kết thúc và điều kiện safety nào **không được silence**.

## 18. Hysteresis: điều kiện mở và đóng không nên giống hệt

Nếu failure rate dao động 9,9%↔10,1% quanh ngưỡng 10%, alert có thể **bật/tắt liên tục**. Có thể:

- **Open:** failure rate ≥10%, attempts≥100, nguồn đủ.
- **Close:** failure rate ≤5% qua **hai cửa sổ đầy đủ liên tiếp** và owner xác minh tình trạng lỗi đã khắc phục.
- **Escalate:** nếu failure rate tăng mạnh hoặc ảnh hưởng scope mới, dù đang cooldown.

Đây là **minh họa về state machine**, không áp nguyên xi rule “hai cửa sổ” cho snapshot bảy ngày trong bộ ví dụ: để kiểm tra close cần có dữ liệu sau 03/12/2026 và độ dài cửa sổ được định nghĩa rõ.

### 18.1. State machine của một alert

~~~text
NORMAL
  │  condition opens after data gate
  ▼
FIRING  ──route/notify──▶ ACKNOWLEDGED
  │                            │
  │                            ▼
  │                       INVESTIGATING
  │                            │
  ▼                            ▼
RECOVERY_PENDING ◀──── mitigation attempted
  │  metrics healthy + owner verifies
  ▼
RESOLVED
  │  new episode after re-trigger
  └──────────────────▶ FIRING
~~~

Không tự đóng một alert chỉ vì metrics thành **NULL**: có thể nguồn dữ liệu đã mất, không phải hệ thống phục hồi. Khi nguồn mất trong lúc incident đang mở, chuyển sang **UNKNOWN_COVERAGE** và giữ owner/escalation phù hợp.

## 19. Giảm nhiễu nhưng không làm mù tín hiệu quan trọng

Một số kỹ thuật giúp giảm false alarms:

| Cách | Ích lợi | Rủi ro |
| --- | --- | --- |
| **Minimum exposure** | Rate ổn định hơn trên ít samples | Bỏ sót incident nghiêm trọng ở phân khúc nhỏ |
| **Absolute gap floor** | Không page vì chênh 1–2 users | Bỏ qua tỷ lệ giảm lớn ở nhóm nhỏ |
| **Multiple-window persistence** | Tránh noise ngắn | Tăng detection delay, không dùng cho safety critical |
| **Seasonal baseline** | So cùng thứ/holiday | Baseline dễ lỗi nếu lịch không tương đồng |
| **Data-quality gating** | Ngăn business false alarms do missing | Nếu ingestion lỗi, business metric có thể bị mù; cần DATA_GAP |
| **Dedup/cooldown** | Giảm pages trùng một incident | Che lỗi tái phát nếu key và timeout sai |
| **Alert aggregation** | Giảm nhiều series cùng root cause | Che subgroup harm hoặc scope escalation |
| **Human triage / severity split** | Giảm tự động hóa không phù hợp | Chậm nếu thiếu người trực |

**Không có bộ lọc nào chỉ có lợi.** Cần đánh giá **recall, detection delay, severity of missed incidents, false pages, action time** cùng lúc. Giảm false alerts từ 100 xuống 10 là tiến bộ chỉ khi ta không bỏ lỡ incident quan trọng hoặc để phản ứng chậm quá mức.

## 20. Alert routing và escalation theo trách nhiệm

Ví dụ một runbook định tuyến:

| Rule | Primary | Backup/escalation | ACK mục tiêu giả định | Nếu không ACK |
| --- | --- | --- | --- | --- |
| PAYMENT_FAILURE_SPIKE P0 | Payment on-call | Incident commander/engineering manager | **5 phút** | Page backup, mở incident bridge |
| QUALIFIED_LEAD_DROP P1 | Growth/Product analyst | Product owner | **30 phút** | Gửi nhắc/escalate theo ca |
| LEAD_SOURCE_GAP P1-DATA | Data Engineering | Data platform on-call | **30 phút** | Escalate tới data owner |
| P2 trend | Metric owner | Analyst | Trong giờ làm | Ticket backlog |
| P3 informational | Dashboard subscribers | Không bắt buộc | Không yêu cầu ACK | Digest định kỳ |

Thời gian trên là **policy minh họa**, không phải SLA đã vận hành. Nếu không có coverage ngoài giờ, không được viết mục tiêu ACK 5 phút như thể có thể thực hiện; phải xác định **rota thực, paging service, backup và rehearsal**.

### 20.1. Escalation không phải đẩy trách nhiệm lên lãnh đạo

Một P0 cần **người có quyền kỹ thuật giảm hại**; lãnh đạo có thể nhận status update nhưng không phải nơi chẩn đoán chi tiết payment logs. Một P1-DATA cần Data Engineering, không nên gửi cho Growth với yêu cầu “giải quyết conversion drop” khi nguồn không đầy đủ.

## 21. Python/pandas: tạo dữ liệu 28 ngày baseline và 7 ngày đánh giá

Đoạn code **tự chứa**, dùng dữ liệu tổng hợp chính từ mục 6–7 và giả định các dòng đã được tổng hợp đúng grain. Không sử dụng số liệu doanh nghiệp thực hoặc API bên ngoài.

~~~python
import numpy as np
import pandas as pd

TZ = "Asia/Ho_Chi_Minh"
START = "2026-11-02"
TRAIN_DAYS = 28
TEST_DAYS = 7

# Mẫu tham chiếu T2 -> CN lặp 4 tuần.
REFERENCE_WEEK = pd.DataFrame({
    "weekday": range(7),             # pandas: T2=0, CN=6
    "eligible_users": [
        1000, 1100, 1150, 1200, 1800, 1700, 1200
    ],
    "lead_users": [
        100, 110, 115, 120, 180, 170, 120
    ],
    "payment_attempts": [
        200, 220, 230, 240, 360, 340, 240
    ],
    "failed_attempts": [
        4, 5, 5, 5, 7, 7, 5
    ],
})
assert REFERENCE_WEEK["eligible_users"].sum() == 9150
assert REFERENCE_WEEK["lead_users"].sum() == 915
assert REFERENCE_WEEK["payment_attempts"].sum() == 1830
assert REFERENCE_WEEK["failed_attempts"].sum() == 38

dates = pd.date_range(
    START, periods=TRAIN_DAYS+TEST_DAYS,
    freq="D", tz=TZ, name="event_date"
)
train_dates = dates[:TRAIN_DAYS]
test_dates = dates[TRAIN_DAYS:]

baseline = pd.concat(
    [REFERENCE_WEEK] * 4, ignore_index=True
)
baseline.index = train_dates
baseline["eligible_complete"] = True
baseline["lead_complete"] = True
baseline["payment_complete"] = True

test = pd.DataFrame({
    "weekday": range(7),
    "eligible_users": [
        1000, 1100, 1150, 1200, 1800, 1700, 1200
    ],
    "lead_users": [
        100, 66, 112, 120, 180, 102, 116
    ],
    "payment_attempts": [
        200, 220, 230, 240, 360, 340, 240
    ],
    "failed_attempts": [
        4, 6, 6, 36, 7, 8, 5
    ],
    "eligible_complete": True,
    "lead_complete": [
        True, True, True, True, True, False, True
    ],
    "payment_complete": True,
}, index=test_dates)

assert len(baseline) == 28 and len(test) == 7
assert baseline.index.max() < test.index.min()
assert baseline["weekday"].tolist() == list(range(7))*4
assert baseline.index.dayofweek.tolist() == baseline["weekday"].tolist()
assert test.index.dayofweek.tolist() == test["weekday"].tolist()
assert baseline["eligible_users"].sum() == 36600
assert baseline["lead_users"].sum() == 3660
assert baseline["payment_attempts"].sum() == 7320
assert baseline["failed_attempts"].sum() == 152
assert test["eligible_users"].sum() == 9150
assert test["lead_users"].sum() == 796
assert test["payment_attempts"].sum() == 1830
assert test["failed_attempts"].sum() == 72
assert test["lead_complete"].sum() == 6

print("Training:", baseline.index.min(), baseline.index.max())
print("Evaluation:", test.index.min(), test.index.max())
print(test)
~~~

**Đơn vị dữ liệu:** mỗi dòng đã chứa distinct eligible users và distinct qualified-lead users. Đoạn code này không đọc event logs hoặc dedup từng user/attempt thật; đó là **điều kiện nguồn đã được giả định**. Trong production, phải xây data contract từ event-level có primary keys, business rules và chốt event-time trước khi chạy rule.

### 21.1. Vì sao không coi 28 ngày giống hệt là baseline thống kê ổn định?

Bốn tuần training cố ý lặp một mẫu để kiểm toán số học. Vì vậy **weekday IQR của lead rate sẽ bằng 0**, không thể dùng để ước lượng biến động tự nhiên hoặc false alarm rate. Các ngưỡng 7%, 3pp, gap30, payment10% là **business thresholds cần được hiệu chỉnh** bằng dữ liệu thật nhiều tuần, seasonality, incident labels và khả năng phản ứng của đội.

## 22. Python: tạo reference đúng theo thứ và tách nguồn đầy đủ

Không “nhìn” dữ liệu test khi fit baseline:

~~~python
baseline["lead_rate"] = (
    baseline["lead_users"] / baseline["eligible_users"]
)
baseline["failure_rate"] = (
    baseline["failed_attempts"] / baseline["payment_attempts"]
)

weekday_reference = baseline.groupby("weekday").agg(
    n_days=("lead_rate", "size"),
    lead_rate_median=("lead_rate", "median"),
    payment_failure_rate_median=("failure_rate", "median"),
    lead_users_median=("lead_users", "median"),
)
assert weekday_reference["n_days"].eq(4).all()
assert np.allclose(
    weekday_reference["lead_rate_median"], .10
)

test["ref_lead_rate"] = test["weekday"].map(
    weekday_reference["lead_rate_median"]
)
test["ref_failure_rate"] = test["weekday"].map(
    weekday_reference["payment_failure_rate_median"]
)

# Tạo trạng thái dữ liệu riêng theo metric.
test["lead_data_ok"] = (
    test["eligible_complete"]
    & test["lead_complete"]
    & (test["eligible_users"] > 0)
    & (test["lead_users"] >= 0)
    & (test["lead_users"] <= test["eligible_users"])
)
test["payment_data_ok"] = (
    test["payment_complete"]
    & (test["payment_attempts"] > 0)
    & (test["failed_attempts"] >= 0)
    & (test["failed_attempts"] <= test["payment_attempts"])
)

# Chỉ tạo rate trên những ngày được xác nhận đủ nguồn.
test["lead_rate"] = np.where(
    test["lead_data_ok"],
    test["lead_users"]/test["eligible_users"],
    np.nan
)
test["failure_rate"] = np.where(
    test["payment_data_ok"],
    test["failed_attempts"]/test["payment_attempts"],
    np.nan
)
test["expected_leads"] = (
    test["eligible_users"]*test["ref_lead_rate"]
)
test["lead_gap_ref"] = np.where(
    test["lead_data_ok"],
    test["expected_leads"]-test["lead_users"],
    np.nan
)

assert np.isnan(test.loc["2026-12-05", "lead_rate"])
assert np.isnan(test.loc["2026-12-05", "lead_gap_ref"])
assert np.isclose(test.loc["2026-12-01", "lead_rate"], .06)
assert np.isclose(test.loc["2026-12-01", "lead_gap_ref"], 44)
assert np.isclose(test.loc["2026-12-03", "failure_rate"], .15)
assert np.isclose(
    test.loc["2026-12-05", "failure_rate"],
    8/340
)

print(weekday_reference)
print(test[[
    "lead_data_ok", "lead_rate", "lead_gap_ref",
    "payment_data_ok", "failure_rate"
]])
~~~

**Lưu ý tính boolean:** nếu completeness gốc là `NULL`/`NA`, production phải định nghĩa **unknown = chưa đủ**, không để `NA` rơi qua một biểu thức boolean rồi được hiểu như TRUE. Ví dụ ở đây đã tạo cờ boolean rõ ràng; khi ingest dữ liệu thật, dùng phép kiểm tra kiểu `is True`/`COALESCE(...,FALSE)` ở bước data contract.

### 22.1. Nếu eligible users = 0 thì sao?

Nếu nguồn hoàn chỉnh, eligible users bằng 0 và qualified-lead users cũng 0, lead rate là **undefined**, không bằng 0% theo nghĩa conversion. Nếu eligible=0 nhưng lead_users>0, đó là **vi phạm data contract**. Cả hai cần trạng thái riêng: `NO_EXPOSURE` hoặc `DATA_INVALID`, không tự chạy rule lead drop.

### 22.2. Nếu source payment thiếu thì sao?

Tương tự, không được tính failed/attempts khi phần final status chưa đủ, kể cả attempts vẫn có số. Một thiếu hụt trong bản ghi “success” có thể làm failure rate tăng giả; một thiếu hụt trong failed attempts có thể làm rate giảm giả. Data gate áp cho **cả tử số/mẫu số và định nghĩa trạng thái final**.

## 23. Python: áp ba rule với một nơi duy nhất định nghĩa ngưỡng

~~~python
RULES = {
    "payment_min_attempts": 100,
    "payment_failure_critical": .10,
    "lead_min_eligible": 500,
    "lead_rate_max": .07,
    "lead_drop_pp_min": .03,       # absolute probability difference
    "lead_expected_gap_min": 30,
}

test["payment_failure_spike"] = (
    test["payment_data_ok"]
    & (test["payment_attempts"] >= RULES["payment_min_attempts"])
    & (test["failure_rate"] >= RULES["payment_failure_critical"])
)

test["lead_drop"] = (
    test["lead_data_ok"]
    & (test["eligible_users"] >= RULES["lead_min_eligible"])
    & (test["lead_rate"] <= RULES["lead_rate_max"])
    & ((test["ref_lead_rate"]-test["lead_rate"])
       >= RULES["lead_drop_pp_min"])
    & (test["lead_gap_ref"] >= RULES["lead_expected_gap_min"])
)

# Deadline snapshot đã qua: các ngày ở evaluation phải đủ nguồn.
test["lead_source_gap"] = ~test["lead_complete"]

assert test.index[test["payment_failure_spike"]].strftime(
    "%Y-%m-%d"
).tolist() == ["2026-12-03"]
assert test.index[test["lead_drop"]].strftime(
    "%Y-%m-%d"
).tolist() == ["2026-12-01"]
assert test.index[test["lead_source_gap"]].strftime(
    "%Y-%m-%d"
).tolist() == ["2026-12-05"]

# Không có một ngày nào vừa lead_source_gap vừa lead_drop.
assert not (
    test["lead_drop"] & test["lead_source_gap"]
).any()
assert test[[
    "payment_failure_spike", "lead_drop", "lead_source_gap"
]].sum().to_dict() == {
    "payment_failure_spike": 1,
    "lead_drop": 1,
    "lead_source_gap": 1,
}

print(test[[
    "eligible_users", "lead_users", "lead_rate", "lead_gap_ref",
    "payment_attempts", "failed_attempts", "failure_rate",
    "payment_failure_spike", "lead_drop", "lead_source_gap"
]])
~~~

### 23.1. Không đảo thứ tự data gate và rule

Nếu code tính `lead_rate=102/1700=0,06` trước rồi dùng ngưỡng ≤7% mà **không kiểm tra lead_complete**, thứ Bảy sẽ phát **LEAD_DROP sai mức tin cậy**. Cách đúng là giữ **rate=NaN/UNKNOWN** đối với ngày chưa hoàn chỉnh; rule business `False` vì **không được chấm**, đồng thời **DATA_GAP=True**.

### 23.2. Biên ngưỡng phải được thống nhất

Ngưỡng trong code là:

- Payment: `\ge10\%` và `attempts\ge100` (inclusive).
- Lead: `\le7\%`, gap rate `\ge3pp` và expected users gap `\ge30`.
- Data gap: khi nguồn lead chưa complete ở thời điểm phải chốt.

Một thay đổi `>` thành `\ge` có thể thay số alerts khi metric bằng ngưỡng, nên nên version policy và thêm **boundary tests**. Không nên bí mật đổi threshold khi thấy kết quả “xấu”.

## 24. Python: tạo alert records với severity, owner và mô tả bằng chứng

Tập hợp một incident record **không phải gửi notification thật**:

~~~python
ALERT_POLICIES = {
    "PAYMENT_FAILURE_SPIKE": {
        "severity": "P0", "owner": "payment_on_call",
        "ack_target_min": 5,
    },
    "QUALIFIED_LEAD_DROP": {
        "severity": "P1", "owner": "growth_product_analyst",
        "ack_target_min": 30,
    },
    "LEAD_SOURCE_GAP": {
        "severity": "P1-DATA", "owner": "data_engineering",
        "ack_target_min": 30,
    },
}

alerts = []
for dt, row in test.iterrows():
    date_key = dt.strftime("%Y-%m-%d")
    if bool(row["payment_failure_spike"]):
        alerts.append({
            "date": date_key,
            "rule": "PAYMENT_FAILURE_SPIKE",
            "observed": float(row["failure_rate"]),
            "numerator": int(row["failed_attempts"]),
            "denominator": int(row["payment_attempts"]),
            "data_status": "COMPLETE",
        })
    if bool(row["lead_drop"]):
        alerts.append({
            "date": date_key,
            "rule": "QUALIFIED_LEAD_DROP",
            "observed": float(row["lead_rate"]),
            "numerator": int(row["lead_users"]),
            "denominator": int(row["eligible_users"]),
            "data_status": "COMPLETE",
        })
    if bool(row["lead_source_gap"]):
        alerts.append({
            "date": date_key,
            "rule": "LEAD_SOURCE_GAP",
            "observed": np.nan,
            "numerator": int(row["lead_users"]),
            "denominator": int(row["eligible_users"]),
            "data_status": "UNKNOWN",
        })

alerts = pd.DataFrame(alerts).sort_values(
    ["date", "rule"]
).reset_index(drop=True)
for field in ["severity", "owner", "ack_target_min"]:
    alerts[field] = alerts["rule"].map(
        {k:v[field] for k,v in ALERT_POLICIES.items()}
    )
alerts["incident_key"] = (
    "rental_analytics/"
    +alerts["rule"]+"/"+alerts["date"]
)
alerts["status"] = "NEW"
alerts["baseline_version"] = "synthetic_2026_11_29_v1"
alerts["snapshot_as_of"] = "2026-12-07 10:00+07"

assert len(alerts) == 3
assert alerts["incident_key"].is_unique
assert alerts["rule"].tolist() == [
    "QUALIFIED_LEAD_DROP",
    "PAYMENT_FAILURE_SPIKE",
    "LEAD_SOURCE_GAP",
]
assert alerts.loc[
    alerts["rule"].eq("LEAD_SOURCE_GAP"), "observed"
].isna().all()
assert alerts.loc[
    alerts["rule"].eq("PAYMENT_FAILURE_SPIKE"), "severity"
].eq("P0").all()
print(alerts.to_string(index=False))
~~~

**Quan trọng:** `incident_key` ở đây là một **khóa minh họa một incident/ngày/rule**, không đủ dùng cho production vì cùng một lỗi có thể kéo dài nhiều ngày; production cần **episode tracking, scope, dedup, backfill updates** và correlation. Code không gửi page, không tạo ticket và không nói owner đã ACK.

## 25. Python: kiểm tra tỷ lệ tổng tuần và phần chưa đủ dữ liệu

~~~python
weekly_payment_failure_rate = (
    test["failed_attempts"].sum()
    /test["payment_attempts"].sum()
)
weekly_lead_rate_naive = (
    test["lead_users"].sum()
    /test["eligible_users"].sum()
)

complete_lead_days = test.loc[test["lead_data_ok"]]
complete_eligible = int(
    complete_lead_days["eligible_users"].sum()
)
complete_leads = int(complete_lead_days["lead_users"].sum())
complete_days_lead_rate = complete_leads/complete_eligible
complete_days_expected_leads = float(
    complete_lead_days["expected_leads"].sum()
)

assert np.isclose(weekly_payment_failure_rate, 72/1830)
assert np.isclose(weekly_lead_rate_naive, 796/9150)
assert complete_eligible == 7450
assert complete_leads == 694
assert np.isclose(complete_days_lead_rate, 694/7450)
assert np.isclose(complete_days_expected_leads, 745)
assert np.isclose(
    complete_days_expected_leads-complete_leads, 51
)

print("Payment failure week (complete):",
      weekly_payment_failure_rate)
print("Lead naive week (INVALID AS COMPLETE):",
      weekly_lead_rate_naive)
print("Lead rate on 6 complete days only:",
      complete_days_lead_rate)
print("Lead coverage: 6/7 days. Excluded 05/12.")
~~~

**Diễn giải đúng:** tỷ lệ lead `694/7.450\approx9{,}315\%` chỉ có nghĩa **sáu ngày đã chốt**; nó không phải lead rate của cả tuần. Nếu so với baseline, phải dùng cùng **sáu weekday** hoặc weighting phù hợp, không so sáu ngày với bảy ngày của một kỳ khác. Ở ví dụ baseline lead rate cho từng thứ đều 10%, nên reference total của sáu ngày là **745**, gap **51**. Đây là **chênh theo baseline** chứ không phải 51 khách “đã mất do lỗi”.

### 25.1. Missingness không phải ngẫu nhiên theo mặc định

Nếu ngày giảm tương tác thật thường tạo lỗi tracking (chẳng hạn app crash làm mất event), bỏ những ngày đó có thể làm dashboard thiên lệch theo hướng **lạc quan**. Nếu data gaps xảy ra nhiều khi traffic tăng mạnh, tỷ lệ cũng có thể sai theo hướng khác. Cần giám sát **mẫu và cơ chế mất dữ liệu**, không chỉ ẩn ngày chưa đủ.

## 26. Python: kiểm tra ngưỡng biên và null dữ liệu

Một số kiểm tra đơn vị bằng quy tắc đơn giản:

~~~python
def payment_rule(fails, attempts, complete):
    if complete is not True:
        return None  # UNKNOWN, not false
    if attempts is None or attempts <= 0:
        return None
    if fails is None or fails < 0 or fails > attempts:
        return None
    return bool(
        attempts >= 100 and
        fails/attempts >= .10
    )

assert payment_rule(10, 100, True) is True   # inclusive
assert payment_rule(9, 100, True) is False
assert payment_rule(9, 90, True) is False
assert payment_rule(36, 240, True) is True
assert payment_rule(36, 240, False) is None
assert payment_rule(1, 0, True) is None      # invalid
assert payment_rule(101, 100, True) is None  # impossible count

def lead_rule(leads, eligible, complete, baseline_rate=.10):
    if complete is not True:
        return None
    if eligible is None or eligible <= 0:
        return None
    if leads is None or not 0 <= leads <= eligible:
        return None
    rate = leads/eligible
    ref_gap = eligible*baseline_rate-leads
    eps = 1e-12  # dung sai số thực, không đổi ngưỡng business
    return bool(
        eligible >= 500
        and rate <= .07+eps
        and baseline_rate-rate >= .03-eps
        and ref_gap >= 30-eps
    )

assert lead_rule(66, 1100, True) is True
assert lead_rule(102, 1700, False) is None
assert lead_rule(70, 1000, True) is True
assert lead_rule(72, 1000, True) is False
assert lead_rule(0, 0, True) is None
~~~

### 26.1. Ghi chú về số thực tại biên

Trong hệ thống số thực, phép so sánh như `0{,}10-0{,}07\ge0{,}03` có thể gặp sai khác cực nhỏ do biểu diễn floating point. Trong các test boundary quan trọng, có thể dùng **integer cross-multiplication cho tỷ lệ**, `Decimal` cho giá trị decimal hoặc tolerance được công bố. Phải chốt **một chính sách nhất quán** giữa SQL/Python/R; đừng âm thầm nới ngưỡng để “hợp kết quả mong muốn”.

Ví dụ function ở trên nhằm minh họa logic, chưa xử lý precision/tolerance sản xuất. Với dữ liệu 70/1000, phép toán Python float trên `0.1-0.07` thường không dưới .03, nhưng với tổ hợp số khác có thể phát sinh lỗi biên. Production nên kiểm thử đủ các trường hợp **trên, dưới và đúng bằng** threshold.

## 27. Python: ghi diễn giải actionability và kiểm tra không overclaim

Một cách an toàn là định nghĩa **decision guidance** theo rule, không viết kết luận nguyên nhân tự động:

~~~python
RUNBOOK_STEPS = {
    "PAYMENT_FAILURE_SPIKE": [
        "Confirm final-state payment logs and duplicate attempts.",
        "Inspect provider, error codes, release and region slices.",
        "Escalate/mitigate under approved payment incident runbook.",
    ],
    "QUALIFIED_LEAD_DROP": [
        "Confirm eligibility and qualified-contact source coverage.",
        "Inspect channel mix, funnel transitions and recent changes.",
        "Form hypothesis; avoid claiming causal lost leads.",
    ],
    "LEAD_SOURCE_GAP": [
        "Check source watermark and ingestion job status.",
        "Reconcile event counts, schema/offset and backfill.",
        "Recompute business KPI only after completeness passes.",
    ],
}

alerts["next_action"] = alerts["rule"].map(
    lambda r: RUNBOOK_STEPS[r][0]
)
alerts["cause_verified"] = False
alerts["business_impact_confirmed"] = False

assert alerts["next_action"].notna().all()
assert not alerts["cause_verified"].any()
assert not alerts["business_impact_confirmed"].any()
print(alerts[[
    "rule", "severity", "owner", "data_status",
    "next_action", "cause_verified"
]])
~~~

Không dùng chuỗi `cause_verified=False` để nói thật ngoài hệ thống: đó là trạng thái **chưa có dữ liệu xác minh** trong ví dụ. Trong production có thể dùng `UNVERIFIED`, `CONFIRMED`, `REJECTED`, `UNKNOWN` rõ hơn boolean; người điều phối cập nhật kèm **bằng chứng và thời điểm**.

## 28. Base R: tái lập ba tín hiệu từ dữ liệu tổng hợp

Đoạn **base R** tự chứa và dùng đúng bảng 28 training days và 7 evaluation days. Không cần gói bên ngoài; dữ liệu `Date` đã thuộc ngày báo cáo HCM. Trong hệ thống event-time thực phải chuyển timestamp trước khi cắt ngày.

~~~r
ref <- data.frame(
  weekday = 0:6,  # 0 = Monday, ..., 6 = Sunday
  eligible = c(1000,1100,1150,1200,1800,1700,1200),
  leads = c(100,110,115,120,180,170,120),
  attempts = c(200,220,230,240,360,340,240),
  failed = c(4,5,5,5,7,7,5)
)

train <- ref[rep(1:7, times=4), ]
train$date <- as.Date("2026-11-02")+0:27
train$lead_complete <- TRUE
train$eligible_complete <- TRUE
train$payment_complete <- TRUE

test <- data.frame(
  date = as.Date("2026-11-30")+0:6,
  weekday = 0:6,
  eligible = c(1000,1100,1150,1200,1800,1700,1200),
  leads = c(100,66,112,120,180,102,116),
  attempts = c(200,220,230,240,360,340,240),
  failed = c(4,6,6,36,7,8,5),
  eligible_complete = TRUE,
  lead_complete = c(TRUE,TRUE,TRUE,TRUE,TRUE,FALSE,TRUE),
  payment_complete = TRUE
)

stopifnot(
  nrow(train)==28, nrow(test)==7,
  sum(train$eligible)==36600,
  sum(train$leads)==3660,
  sum(train$attempts)==7320,
  sum(train$failed)==152,
  sum(test$eligible)==9150,
  sum(test$leads)==796,
  sum(test$attempts)==1830,
  sum(test$failed)==72
)

train$lead_rate <- train$leads/train$eligible
ref_by_weekday <- tapply(
  train$lead_rate, train$weekday, median
)
test$ref_lead_rate <- as.numeric(
  ref_by_weekday[as.character(test$weekday)]
)
stopifnot(all(abs(test$ref_lead_rate-.10)<1e-12))

test$lead_data_ok <-
  test$eligible_complete & test$lead_complete &
  test$eligible>0 & test$leads>=0 &
  test$leads<=test$eligible
test$payment_data_ok <-
  test$payment_complete & test$attempts>0 &
  test$failed>=0 & test$failed<=test$attempts

test$lead_rate <- ifelse(
  test$lead_data_ok, test$leads/test$eligible, NA_real_
)
test$failure_rate <- ifelse(
  test$payment_data_ok, test$failed/test$attempts, NA_real_
)
test$lead_gap <- ifelse(
  test$lead_data_ok,
  test$eligible*test$ref_lead_rate-test$leads,
  NA_real_
)

test$payment_alert <- (
  test$payment_data_ok & test$attempts>=100 &
  test$failure_rate>=.10
)
test$lead_alert <- (
  test$lead_data_ok & test$eligible>=500 &
  test$lead_rate<=.07 &
  test$ref_lead_rate-test$lead_rate>=.03 &
  test$lead_gap>=30
)
test$data_gap <- !test$lead_complete

stopifnot(
  identical(
    as.character(test$date[test$payment_alert]),
    "2026-12-03"
  ),
  identical(
    as.character(test$date[test$lead_alert]),
    "2026-12-01"
  ),
  identical(
    as.character(test$date[test$data_gap]),
    "2026-12-05"
  ),
  is.na(test$lead_rate[6]),
  is.na(test$lead_gap[6]),
  sum(test$payment_alert)==1,
  sum(test$lead_alert)==1,
  sum(test$data_gap)==1
)

print(test[, c(
  "date", "eligible", "leads", "lead_rate",
  "lead_gap", "attempts", "failed", "failure_rate",
  "payment_alert", "lead_alert", "data_gap"
)])
~~~

**Base R dùng `NA_real_` cho ngày thiếu nguồn**, không chuyển nó thành 0. `which()` và indexing với NA trong điều kiện cần chú ý: tập thật có flags missing thì trước khi lọc phải xử lý **unknown rõ ràng**; ví dụ tổng hợp đã đặt `lead_alert=FALSE` khi `lead_data_ok=FALSE` với rate NA, nhưng production cần kiểm tra hành vi logic ba giá trị.

### 28.1. Kiểm tra vấn đề số thực và threshold

Trong ví dụ, ngày thứ Ba rate 0,06 và baseline 0,10 tạo gap 0,04 nên không sát biên 0,03; các trường hợp ở đúng biên cần **unit tests** trước deploy. Không dùng `round(rate,2)` trước khi so nếu yêu cầu xử lý khác: làm tròn có thể thay đổi membership khi rate 0,0696 được hiển thị 7,0%.

## 29. PostgreSQL: tạo baseline 28 ngày và đánh giá 7 ngày bằng SQL

Truy vấn PostgreSQL dưới đây **không đòi bảng ngoài**. Nó tạo 4 tuần baseline từ template bảy weekday, rồi đánh giá tuần 30/11–06/12 bằng cùng business rules.

~~~sql
WITH weekly_reference(
  weekday_iso, eligible_users, lead_users,
  payment_attempts, failed_attempts
) AS (
  VALUES
    (1,1000,100,200,4),
    (2,1100,110,220,5),
    (3,1150,115,230,5),
    (4,1200,120,240,5),
    (5,1800,180,360,7),
    (6,1700,170,340,7),
    (7,1200,120,240,5)
),
training AS (
  SELECT
    DATE '2026-11-02'
      + (7*g.week_idx + r.weekday_iso-1)::integer AS event_date,
    r.weekday_iso, r.eligible_users,
    r.lead_users, r.payment_attempts, r.failed_attempts,
    r.lead_users::numeric / NULLIF(r.eligible_users,0)
      AS lead_rate
  FROM weekly_reference AS r
  CROSS JOIN generate_series(0,3) AS g(week_idx)
),
weekday_baseline AS (
  SELECT
    weekday_iso,
    COUNT(*) AS training_days,
    PERCENTILE_CONT(0.5)
      WITHIN GROUP (ORDER BY lead_rate)
      AS median_lead_rate
  FROM training
  GROUP BY weekday_iso
),
evaluation(
  weekday_iso, eligible_users, lead_users,
  payment_attempts, failed_attempts,
  eligible_complete, lead_complete, payment_complete
) AS (
  VALUES
    (1,1000,100,200,4,TRUE,TRUE,TRUE),
    (2,1100,66,220,6,TRUE,TRUE,TRUE),
    (3,1150,112,230,6,TRUE,TRUE,TRUE),
    (4,1200,120,240,36,TRUE,TRUE,TRUE),
    (5,1800,180,360,7,TRUE,TRUE,TRUE),
    (6,1700,102,340,8,TRUE,FALSE,TRUE),
    (7,1200,116,240,5,TRUE,TRUE,TRUE)
),
scoped AS (
  SELECT
    DATE '2026-11-30'
      + (e.weekday_iso-1)::integer AS event_date,
    e.*,
    b.training_days, b.median_lead_rate,
    (COALESCE(e.eligible_complete,FALSE)
     AND COALESCE(e.lead_complete,FALSE)
     AND e.eligible_users>0
     AND e.lead_users BETWEEN 0 AND e.eligible_users)
      AS lead_data_ok,
    (COALESCE(e.payment_complete,FALSE)
     AND e.payment_attempts>0
     AND e.failed_attempts BETWEEN 0 AND e.payment_attempts)
      AS payment_data_ok
  FROM evaluation AS e
  JOIN weekday_baseline AS b USING (weekday_iso)
),
rated AS (
  SELECT
    s.*,
    CASE WHEN lead_data_ok THEN
      lead_users::numeric / NULLIF(eligible_users,0)
    ELSE NULL END AS lead_rate,
    CASE WHEN lead_data_ok THEN
      eligible_users*median_lead_rate-lead_users
    ELSE NULL END AS expected_lead_gap,
    CASE WHEN payment_data_ok THEN
      failed_attempts::numeric / NULLIF(payment_attempts,0)
    ELSE NULL END AS payment_failure_rate
  FROM scoped AS s
),
flagged AS (
  SELECT
    r.*,
    (
      payment_data_ok
      AND payment_attempts>=100
      AND payment_failure_rate>=0.10
    ) AS payment_alert,
    (
      lead_data_ok
      AND eligible_users>=500
      AND lead_rate<=0.07
      AND median_lead_rate-lead_rate>=0.03
      AND expected_lead_gap>=30
    ) AS lead_alert,
    NOT COALESCE(lead_complete,FALSE)
      AS data_gap_alert
  FROM rated AS r
)
SELECT
  event_date, weekday_iso,
  eligible_users, lead_users,
  lead_rate, median_lead_rate, expected_lead_gap,
  payment_attempts, failed_attempts,
  payment_failure_rate, lead_data_ok, payment_data_ok,
  payment_alert, lead_alert, data_gap_alert
FROM flagged
ORDER BY event_date;
~~~

Kết quả mong đợi:

- `training`: **28 dòng**, `weekday_baseline`: **7 dòng**, mỗi thứ **4 training days**, median lead rate **0,10**.
- `evaluation/scoped/rated/flagged`: **7 dòng**.
- `payment_alert=TRUE` chỉ **2026-12-03**.
- `lead_alert=TRUE` chỉ **2026-12-01**.
- `data_gap_alert=TRUE` chỉ **2026-12-05**.
- `lead_rate` và `expected_lead_gap` của **2026-12-05** là **NULL**, không là 0 hoặc 6%.

### 29.1. SQL để chuyển flagged rows thành một action queue

Trong triển khai thật, `flagged` sẽ có trong một view/table đã được kiểm tra lineage; phía dưới chỉ minh họa **logic**, không phải câu lệnh đầy đủ tự chạy độc lập:

~~~sql
-- Sketch: FROM flagged giả định là bảng/view đã có.
SELECT
  event_date,
  'PAYMENT_FAILURE_SPIKE' AS rule,
  'P0' AS severity,
  'payment_on_call' AS owner
FROM flagged
WHERE payment_alert IS TRUE

UNION ALL

SELECT
  event_date,
  'QUALIFIED_LEAD_DROP',
  'P1',
  'growth_product_analyst'
FROM flagged
WHERE lead_alert IS TRUE

UNION ALL

SELECT
  event_date,
  'LEAD_SOURCE_GAP',
  'P1-DATA',
  'data_engineering'
FROM flagged
WHERE data_gap_alert IS TRUE;
~~~

Khi materialize thật, cần thêm **rule_version, incident_key, source_as_of, owner, notification state, duplicate suppression và audit trail**, không chỉ bốn cột. Cảnh báo không được phát lại mỗi lần dashboard refresh nếu incident chưa đóng.

### 29.2. SQL trên event-level không giống template aggregate

Để dựng metric thật:

- **Eligible users:** chọn mỗi `user_id` duy nhất đủ điều kiện trong ngày địa phương, không lẫn sessions/clicks.
- **Qualified-lead users:** liên kết qualified-contact events với đúng eligible users/day theo định nghĩa, dedup user.
- **Payment attempts:** dedup `attempt_id`, lấy final status đúng cách; một attempt có thể có nhiều status transitions.
- **Calendar spine:** tạo hàng cho ngày thiếu, không tự biến thành 0.
- **Completeness:** kiểm tra watermark theo nguồn trước khi đưa vào điều kiện business.

Không được lấy `COUNT(*)` của raw payment status log làm attempts nếu có retry/status updates; số lượng có thể tăng giả và failure rate bị sai.

## 30. Khi làm dashboard cần hiển thị **các trường chẩn đoán**

Để một người kiểm tra alert có thể hành động:

| Trường cần hiển thị | Giá trị ví dụ | Vì sao cần |
| --- | --- | --- |
| `metric_name` | qualified_lead_rate | Không nhầm với raw clicks |
| `event_date` | 2026-12-01 | Cửa sổ cụ thể |
| `reporting_timezone` | Asia/Ho_Chi_Minh | Tránh gộp sai ngày |
| `observed_numerator` | 66 | Đếm lead users |
| `observed_denominator` | 1100 | Đếm eligible users |
| `observed_rate` | 6% | Hướng thay đổi |
| `baseline_rate` | 10% | Điều kiện so sánh |
| `gap_reference` | 44 người | Quy mô chênh, không phải causal loss |
| `source_status` | COMPLETE | Có đủ điều kiện đánh giá |
| `alert_rule` | QUALIFIED_LEAD_DROP | Nguồn quyết định phát |
| `threshold_version` | v1-illustrative | Cần replay/so lịch sử |
| `severity` | P1 | Priority theo policy |
| `action_owner` | Growth/Product analyst | Có người chịu trách nhiệm |
| `state` | NEW/ACK/INVESTIGATING/... | Tránh alert không ai theo |
| `incident_id` | Key theo episode | Dedup và hậu kiểm |
| `last_updated_at` | Có timezone | Biết dữ liệu/cảnh báo có cũ không |

Không lưu hoặc hiển thị PII không cần thiết trong alert. Một dashboard cấp lãnh đạo thường chỉ cần **tổng hợp theo incident**, trong khi người có quyền kỹ thuật mới được xem logs chi tiết theo chính sách.

### 30.1. Làm rõ units trên cùng biểu đồ

Nếu đặt **số payment attempts** và **failure rate** trên cùng trục Y mà không ghi đơn vị, người đọc có thể tưởng giảm volume là giảm lỗi. Tốt hơn tách **counts** và **rates** hoặc dùng panels có đơn vị rõ. Không dùng trục kép để phóng đại biến động mà không giải thích mối quan hệ.

## 31. Alert quality: đánh giá trên nhãn độc lập sau triage

Để biết alert rule tốt đến đâu, cần một bộ **incident labels** do người/nguồn kiểm tra độc lập, không lấy “rule fired” làm gold.

Với **ví dụ tổng hợp** giả định:

- Lead-related business incident có **một ngày 01/12**; năm ngày lead source khác hoàn chỉnh và không có incident; **05/12 UNKNOWN** vì source chưa đủ, không đánh giá business negative.
- Payment-related incident có **một ngày 03/12**; sáu ngày còn lại giả định normal theo labels đã cài.
- Data-quality incident có **một ngày 05/12**; sáu ngày còn lại complete và giả định normal.

| Rule | Số ngày đủ điều kiện chấm | TP | FP | FN | TN | Lưu ý |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| **QUALIFIED_LEAD_DROP** | **6** | **1** | **0** | **0** | **5** | Ngày 05/12 **không chấm business** |
| **PAYMENT_FAILURE_SPIKE** | **7** | **1** | **0** | **0** | **6** | Payment đầy đủ cả bảy ngày |
| **LEAD_SOURCE_GAP** | **7** | **1** | **0** | **0** | **6** | Nhãn data-quality riêng |

**Không cộng ba bảng thành 21 incident độc lập hoặc tuyên bố model có precision=100% production**: các nhãn, metric, units và eligibility khác nhau, và dữ liệu được tạo theo đúng rule để minh họa. Để đánh giá thật cần **nhiều tuần/series, true incidents được xác minh, false alarms, missed incidents và cấp độ severity**.

### 31.1. Những chỉ số nên dùng

Với từng loại incident:

\[
\mathrm{Precision}=\frac{TP}{TP+FP},
\quad
\mathrm{Recall}=\frac{TP}{TP+FN},
\]

\[
\mathrm{FPR}=\frac{FP}{FP+TN},
\quad
\mathrm{AlertRate}=\frac{\#\mathrm{alerts}}{\#\mathrm{eligible\ evaluations}}.
\]

Nếu `TP+FP=0`, precision **không xác định**, không phải tự động 100%; nếu tập không có incident thật, recall không xác định. Khi một ngày **UNKNOWN_COVERAGE**, báo **prediction coverage** và **unknown rate** riêng, không đưa vào TN.

### 31.2. Precision và recall vẫn chưa đo đủ giá trị vận hành

Một alert phát đúng nhưng đến **sau ba ngày** không hỗ trợ sửa payment kịp; một alert phát P0 cho điều đáng xử lý P2 gây page fatigue. Nên đánh giá thêm:

- **Severity-weighted recall:** bỏ sót P0 nguy hiểm hơn P3.
- **Time to detect/notify/acknowledge/mitigate**.
- **False pages per week** và số incidents trùng.
- **Correct owner routing** và tỷ lệ alert có next action cụ thể.
- **Action taken rate**, không tính “đã ACK” là đã giải quyết.
- **Monitoring coverage**: phần traffic/ngày/segments thực sự được theo dõi.
- **Post-resolution recurrence**: sự cố tái phát và alert có reopen đúng.

## 32. Thời gian phát hiện: cùng đúng nhưng giá trị khác nhau

Định nghĩa các mốc:

\[
\begin{aligned}
t_0&=\text{incident start},\\
t_1&=\text{first signal detectable},\\
t_2&=\text{alert fired},\\
t_3&=\text{owner ACK},\\
t_4&=\text{mitigation effective}.
\end{aligned}
\]

Các khoảng:

\[
\boxed{
\begin{aligned}
\mathrm{DetectionDelay}&=t_2-t_0,\\
\mathrm{NotificationLatency}&=t_2-t_1,\\
\mathrm{MTTA\ per\ incident}&=t_3-t_2,\\
\mathrm{MitigationDelay}&=t_4-t_0.
\end{aligned}
}
\]

**Ví dụ phụ độc lập:** một incident payment bắt đầu **10:00**, tín hiệu có thể nhận biết từ **10:03**, alert phát **10:07**, ACK **10:11**, khắc phục **10:35**:

- Detection delay: **7 phút**.
- Notification latency sau khi đủ tín hiệu: **4 phút**.
- ACK delay: **4 phút**.
- Mitigation delay: **35 phút**.

Đây là **một incident**, không phải MTTA trung bình trên tháng. Để báo mean/median/P90, cần nhiều incidents và chính sách xử lý trường hợp chưa ACK/chưa giải quyết. Nếu dashboard daily chỉ chốt sau 10:00 ngày hôm sau, nó **không phù hợp để cứu một outage thanh toán trong vài phút**; cần kênh alert realtime theo cửa sổ ngắn, trong khi daily dashboard phục vụ phân tích hậu kiểm.

## 33. Quy tắc giờ và cửa sổ khác nhau cho operational vs business alerts

Hai tầng có thể phối hợp:

| Monitor | Độ trễ cần | Window | Phản ứng |
| --- | --- | --- | --- |
| **Payment P0 operational** | Phút | Rolling 5–15 phút với min attempts và coverage | Page on-call ngay |
| **Lead-rate P1 business** | Có thể theo ngày khi cần số chốt | Daily + weekday baseline | Điều tra funnel theo ca |
| **Data-quality freshness** | Theo SLA ingest | Watermark 5/30/60 phút hoặc daily deadline | Sửa pipeline |
| **Trend P2/P3** | Ngày/tuần | 7/28 ngày, seasonal trend | Review/experiment planning |

Các thresholds trong bộ dữ liệu chính **được chấm trên dữ liệu daily**, nên **không được quảng bá là rule P0 đã phát hiện incident trong 5 phút**. Muốn vận hành 5 phút, phải thiết kế **denominator tối thiểu/cùng maturity theo phút, event-time watermark, dedup, smoothing và test thật**; mức 10% ở cửa sổ ngày không tự chuyển sang cửa sổ 5 phút với false alert behavior giống hệt.

### 33.1. Không chọn window ngắn vô hạn

Cửa sổ ngắn phát hiện nhanh nhưng rate có thể nhiễu khi attempts thấp. Cửa sổ dài ổn định hơn nhưng phát hiện trễ/che spike. Cần xác định **time-to-harm**, traffic volume, ingestion lag, cost of false page, calibration và severity. Có thể dùng **multi-window burn rate** hay quy tắc kết hợp nhưng phải đo false alarms và detection delay, không chồng một loạt threshold tùy ý.

## 34. Alert budget: một tỷ lệ lỗi nhỏ có thể tạo hàng trăm thông báo

**Ví dụ phụ độc lập**, không dùng dữ liệu 28+7 ngày: một hệ thống theo dõi **10.000 ngày–series đủ điều kiện**. Trong đó có **10 incident thật** và **9.990 ngày–series bình thường**. Một detector cho:

- **TP=9** và **FN=1** ⇒ recall `9/10=90\%`.
- **FP=100** và **TN=9.890** ⇒ false positive rate `100/9.990\approx1{,}001\%`.

Precision:

\[
\boxed{
\mathrm{Precision}=\frac{9}{9+100}
=\frac9{109}\approx8{,}26\%.
}
\]

Dù recall đạt 90% và FPR chỉ khoảng 1%, có **100/109 cảnh báo sai**. Nếu mỗi cảnh báo cần trung bình **12 phút** triage thủ công, 100 false alerts gây:

\[
100(12)=1.200\text{ phút}
=\boxed{20\text{ giờ triage}}.
\]

**Đây là ví dụ tính chi phí, không phải dữ liệu thật.** Precision phụ thuộc **base rate** của sự cố; cùng FPR có thể hữu ích ở tình huống incident phổ biến nhưng rất kém hiệu quả khi incident hiếm.

### 34.1. Alert budget phải phân theo mức ưu tiên

Một hệ thống có thể chấp nhận số lượng **P3 digest** lớn nhưng không chấp nhận hàng chục **P0 false pages/đêm**. Vì vậy đừng báo một chỉ số “alert rate” chung mà không tách severity:

| Mức | Điều cần theo dõi | Vì sao |
| --- | --- | --- |
| **P0** | False pages/tuần, true severe incident recall, detection delay | Ảnh hưởng trực tiếp tới giấc ngủ, khả năng phản ứng và thiệt hại |
| **P1** | Precision, actionability, time to acknowledge, triage outcome | Tránh hàng đợi không được xử lý |
| **P2** | Ticket backlog, owner capacity, recurrence | Không để biến động tích tụ mà không có hành động |
| **P3** | Digest usefulness, engagement, dashboard visits | Không gây thông báo chủ động quá mức |
| **DATA_GAP** | Data-ready rate, coverage duration, repair time | Cảnh báo business bị mù khi nguồn thiếu |

Không tối ưu “giảm tổng alerts” bằng cách xóa tất cả cảnh báo khó; cần kiểm tra **missed incidents** và **harm-weighted recall**.

## 35. Alert precision không phải đủ: đánh giá khả năng hành động

Sau mỗi incident/alert có thể gán **outcome label**:

| Label sau triage | Ý nghĩa | Có thể cải thiện gì? |
| --- | --- | --- |
| **CONFIRMED_INCIDENT** | Có vấn đề cần xử lý thật | Đo lead time và recovery |
| **EXPECTED_EVENT** | Campaign, holiday hoặc sự kiện đã biết | Đưa ngữ cảnh vào baseline/silence hợp lệ |
| **DATA_QUALITY_ONLY** | Missing/duplicate/late data | Sửa coverage gate |
| **FALSE_SIGNAL** | Data đầy đủ nhưng không có vấn đề đáng hành động | Điều chỉnh materiality/threshold |
| **DUPLICATE_OF_INCIDENT** | Trùng symptom/cùng root cause | Cải thiện grouping/episode key |
| **NOT_ACTIONABLE** | Có lệch nhưng không có owner/runbook/quyết định | Xây runbook hoặc chuyển thành digest |
| **UNKNOWN** | Chưa xác minh được | Không giả sử false hoặc true |

**Không nên chấm toàn bộ các alert chưa được điều tra là false positives**; điều đó tạo sai lệch nhãn theo khả năng người trực. Đồng thời phải chủ động tìm **missed incidents** từ support logs, postmortems, complaint records và on-call retrospectives, nếu không recall sẽ bị đánh giá quá cao.

### 35.1. Một KPI riêng cho hành động

Định nghĩa minh họa:

\[
\mathrm{ActionableAlertShare}
=\frac{\#\text{alerts xác nhận có hành động phù hợp}}
{\#\text{alerts đã được triage đầy đủ}}.
\]

Nó **khác precision** vì một biến động thực có thể không cần hành động, và một DATA_GAP alert có thể chính xác nhưng owner chưa xử lý được. Cần công bố **mẫu số đã triage, số UNKNOWN và khung thời gian**, không dùng chỉ số để quy trách nhiệm cá nhân khi hệ thống thiếu dữ liệu/runbook.

### 35.2. Đừng thưởng đội vì đóng alert nhanh bằng mọi giá

Nếu KPI duy nhất là “mean time to resolve càng thấp càng tốt”, đội có thể đóng alert trước khi khắc phục thực sự. Nên đo thêm **reopen/recurrence**, post-resolution health, user impact và audit chất lượng quyết định. Một alert P0 được “resolved” vì **source mất dữ liệu** là lỗi vận hành, không phải thành công.

## 36. Tuning threshold phải dùng nhãn validation, không dùng tuần test để làm đẹp

Một quy trình hiệu chỉnh:

1. **Baseline/training:** xác định mức tham chiếu theo weekday, trend và exposure, chỉ từ dữ liệu lịch sử.
2. **Validation periods:** áp các ngưỡng ứng viên lên nhiều tuần/segments có coverage và nhãn incident đã xác minh.
3. **Business constraints:** so alert volume/chi phí triage/missed severe harm/time-to-detect với khả năng phản ứng.
4. **Chốt policy:** điều kiện mở/đóng, min exposure, grouping, cooldown, owner.
5. **Holdout test:** đánh giá ngoài mẫu sau khi khóa; không dùng holdout để chọn lại ngưỡng.
6. **Production monitoring:** theo dõi drift, labeled incidents, false pages và version policy.

Trong bộ tổng hợp, các rule được **quy định trước** bằng thresholds 10% payment, 7% lead, 3pp gap và 30 users. Nếu nhìn vào kết quả rồi chọn 7% vì vừa khớp hai ngày mong muốn và báo precision=100%, đó là **overfitting**. Bài không có nhiều labeled periods để khẳng định chất lượng threshold production.

### 36.1. Cost-sensitive decision threshold

Với một classifier có **xác suất incident đã được hiệu chuẩn** `p` và loss hợp lệ:

- Cost nếu page sai: `C_{\mathrm{FP}}`.
- Cost nếu không page và bỏ sót incident: `C_{\mathrm{FN}}`.

Trong mô hình binary đơn giản với chi phí TP/TN bằng 0, risk của page là `(1-p)C_{\mathrm{FP}}`, risk của không page là `pC_{\mathrm{FN}}`. Page nếu:

\[
(1-p)C_{\mathrm{FP}}<pC_{\mathrm{FN}},
\]

tương đương:

\[
\boxed{
p>\frac{C_{\mathrm{FP}}}
{C_{\mathrm{FP}}+C_{\mathrm{FN}}}.
}
\]

Đây là **một mô hình quyết định phụ độc lập**; `p` phải là **xác suất sự cố được calibrate**, không phải lead rate 6%, failure rate 15%, p-value hoặc robust z-score. Với hard harm và constraints pháp lý, không nên quy toàn bộ rủi ro thành một loss nhị phân tùy ý.

### 36.2. Độ phụ thuộc và nhiều kiểm định

Hàng nghìn metric/segment có thể tạo alert trùng cùng incident. Không coi mỗi series/day là một phép thử độc lập để tự tính xác suất “một trong số chúng sai”; nếu dùng hypothesis tests và p-values, cần quan tâm multiple testing/FDR theo giả định, còn policy thresholds phải được đánh giá bằng **empirical false alert rates**. Gộp series theo incident episode giúp giảm notification noise nhưng vẫn cần nhìn các **critical slices** để không che harm ở nhóm nhỏ.

## 37. Hysteresis, seasonal drift và thay đổi trạng thái chuẩn

Ngay cả một rule tốt hôm nay có thể trở nên xấu khi:

- Traffic tăng theo chiến dịch khiến ngưỡng absolute gap=30 quá thấp so volume.
- Sản phẩm tăng trưởng, qualified lead rate bình thường đổi.
- Một provider mới có failure rate nền khác.
- Khách hàng sử dụng nhiều ngôn ngữ/thiết bị hơn, làm mất ổn định event logging.
- Lịch nghỉ lễ làm Saturday/weekday pattern thay đổi.
- Một sự cố kéo dài nhiều ngày bị fit lại vào baseline mới, trở thành “bình thường” giả.

Quản trị baseline nên có **training window, cutoff, version, incident exclusions được xác minh và re-calibration review**. Đừng tự cập nhật baseline gồm ngày có incident chưa xử lý; ngược lại, không giữ baseline cũ mãi để tạo noise sau một thay đổi thực và đã được phê duyệt.

### 37.1. Hysteresis không thay việc phát hiện thay đổi chế độ

Hysteresis chỉ giảm bật/tắt quanh threshold. Nếu failure rate chuyển hẳn từ 2% lên 7% suốt tuần, rule P0 ≥10% có thể **không phát** dù kinh doanh chịu thiệt hại đáng kể. Cần monitor **slow deterioration/trend**, có thể dùng EWMA/CUSUM/change-point detection với ngưỡng và window riêng, rồi route theo severity phù hợp.

### 37.2. So sánh theo lịch phải được kiểm chứng

Baseline “cùng thứ trong tuần” không đủ khi có:

- Ngày lễ/Tết, nghỉ dài hoặc kỳ nghỉ học.
- Marketing campaign hay launch lớn.
- Sự cố nguồn trong lịch sử.
- Dịch vụ hoạt động giờ không đều.
- Thay đổi số người đủ điều kiện theo kênh/segment.

Nếu không có baseline so sánh đáng tin, nên **báo uncertainty và trạng thái needs_review** thay vì tạo ngưỡng chắc chắn giả.

## 38. Case triage: thứ Năm payment failure 15%

Một quy trình xử lý hợp lý trong tình huống giả định:

1. **Page P0** cho payment on-call vì rule thỏa: 240 attempts, 36 failed, source complete.
2. **ACK & verify numerator/denominator:** status final, attempt IDs không trùng, timezone đúng, nguồn đủ tại as-of.
3. **Tách nguyên nhân:** provider, device, payment method, region, recent release, error codes, traffic changes.
4. **Đánh giá user impact:** những attempts nào bị ảnh hưởng, retry có thành công không, có giao dịch sai/trừ tiền nhầm không?
5. **Mitigate theo runbook:** rollback/failover/tạm dừng luồng lỗi nếu có cơ sở và quyền.
6. **Phối hợp support:** hướng dẫn xử lý khách bị ảnh hưởng, tránh tự coi 31 extra failed attempts là 31 doanh thu mất.
7. **Theo dõi recovery:** failure rate theo cửa sổ phù hợp, data source complete và user outcome đúng sau sửa.
8. **Gắn incident label và RCA:** root cause, thời gian bắt đầu/dừng, alert có sớm không, có false duplicate nào.

### 38.1. Nếu event source mất trong khi P0 đang mở?

Không tự chuyển P0 sang RESOLVED vì failure rate về 0 hoặc NULL. Đánh dấu **payment data unavailable** và giữ tình trạng incident/owner tới khi có bằng chứng kỹ thuật khác cho thấy hệ thống phục hồi. Data quality và service health là hai luồng tương tác nhưng không thay thế nhau.

## 39. Case triage: thứ Ba lead-rate giảm, thứ Bảy lead source thiếu

**Thứ Ba — có dữ liệu đầy đủ:**

1. Confirm 66 qualified leads/1.100 eligible, no duplicate/tracking change.
2. Kiểm tra funnel steps, traffic source mix, app version và region.
3. So xem có campaign kết thúc, điều kiện eligibility đổi, tracking event đổi không.
4. Đánh giá business relevance: reference gap 44 users, không tự là causal loss.
5. Nếu do lỗi UX/feature, thẩm định rollback; nếu do nhu cầu thật, không “sửa” metric bằng cách đổi threshold.
6. Ghi nguyên nhân và thời gian phục hồi hoặc giữ state INVESTIGATING.

**Thứ Bảy — nguồn chưa đầy đủ:**

1. Đừng dùng rate 6% để cảnh báo Growth hoặc tính mất 68 leads.
2. Gửi P1-DATA tới Data Engineering với timestamp snapshot và source metadata.
3. Kiểm tra batch schedule, ingestion lag, source status, schema/parser và watermark.
4. Nếu backfill hợp lệ hoàn tất, tạo bản metric **version mới/as-of mới**, audit kết quả.
5. Chỉ khi lead source COMPLETE mới đánh giá lại business rule và quyết định có LEAD_DROP không.
6. Không âm thầm thay dữ liệu lịch sử trong incident log mà không giữ dấu vết version.

### 39.1. Tại sao không tự “trừ đi lỗi thiếu dữ liệu” bằng ước lượng?

Có thể dùng imputation hay mô hình nowcasting cho **ước lượng tạm thời** nếu metric/reporting cần, nhưng phải đánh dấu **estimated/provisional**, có uncertainty và không dùng như observed completed metric để kích hoạt action không đảo ngược. Không có căn cứ để coi 102 observed leads là 100% hoặc 60% dữ liệu của ngày thứ Bảy nếu chưa biết capture rate.

## 40. Bảo mật, khả năng tiếp cận và tính dễ hiểu của cảnh báo

Alert text có thể đi qua email, chat hoặc incident management tool. Vì vậy:

- Không chèn **danh sách user IDs, số điện thoại, địa chỉ, mã thanh toán** vào bản tin rộng rãi; chỉ giữ aggregate và link tới nguồn có phân quyền.
- Link drill-down phải tuân thủ **least privilege**, không cho người chỉ xem dashboard tự đọc raw sensitive data.
- Incident logs cần **retention, audit, deletion/adjustment** đúng chính sách và yêu cầu pháp lý.
- Dashboard nên dùng **nhiều tín hiệu hơn màu**: P0/P1 label, icon/trạng thái chữ, timestamps, độ tin cậy. Không chỉ dùng xanh/đỏ.
- Với số liệu quan trọng, hiển thị **numerator/denominator, timezone, data status, method** để tránh diễn giải sai.
- Không gửi alert không kèm action, không tạo nút “Resolve” mà ai cũng có thể bấm khi chưa có quyền.
- Nếu thông báo được tạo bởi một model hoặc hệ thống AI, phải kiểm chứng **nội dung trích dẫn/evidence**, không để prompt trong event text điều khiển runbook, escalations hoặc truy cập dữ liệu.

### 40.1. Rủi ro từ một đường link dashboard cũ

Một link đã chia sẻ có thể mở ở trạng thái query/as-of mới mà không nói người xem biết; alert lúc 10:00 và dashboard lúc 14:00 có thể ra số khác do backfill. Bản tin cần lưu **snapshot_version, metric_window và as_of**, để khi điều tra có thể replay **tín hiệu đã dẫn đến quyết định ban đầu**, đồng thời xem giá trị hiện tại như một phiên bản cập nhật.

## 41. Bảng QA: số liệu, ngưỡng và đầu ra cần đối soát

Bảng dưới ghi các **kết quả phải khớp** khi đọc mã/tính bằng tay. Đây là QA số học của một bộ dữ liệu tổng hợp, không phải đo hiệu quả thực tế của alert system.

| Kiểm tra | Giá trị kỳ vọng | Lưu ý |
| --- | --- | --- |
| Reporting timezone | **Asia/Ho_Chi_Minh** | Không bucket UTC rồi đổi tên |
| Training days | **28 ngày**, 02–29/11/2026 | Bốn lần mỗi weekday |
| Evaluation days | **7 ngày**, 30/11–06/12/2026 | Đủ tuần T2→CN |
| Snapshot | **07/12/2026 10:00 HCM** | Theo scenario, không realtime |
| Weekly baseline eligible | **9.150** | Unique users/day aggregate |
| Weekly baseline qualified leads | **915** | Rate 10% |
| Weekly baseline payment attempts | **1.830** | Attempt-level |
| Weekly baseline failed attempts | **38** | Rate ≈2,08% |
| Training eligible | **36.600** | 4×9.150 |
| Training leads | **3.660** | 4×915 |
| Training attempts | **7.320** | 4×1.830 |
| Training failures | **152** | 4×38 |
| Weekday median lead rate | **10%** mỗi thứ | Reference, n=4/weekday |
| Evaluation eligible | **9.150** | Đủ nguồn |
| Evaluation leads observed | **796** | Chưa đủ thứ Bảy |
| Evaluation attempts | **1.830** | Đủ nguồn |
| Evaluation failed attempts | **72** | Đủ nguồn |
| Payment week fail rate | **72/1.830≈3,93%** | Có thể báo tổng tuần |
| Lead naive full-week rate | **796/9.150≈8,70%** | **Không được dùng** do thiếu nguồn |
| Lead complete days | **6/7 ngày** | 05/12 UNKNOWN |
| Eligible on complete lead days | **7.450** | 9.150−1.700 |
| Leads on complete lead days | **694** | 796−102 |
| Lead rate on complete days only | **694/7.450≈9,32%** | Không là full-week rate |
| Baseline expected lead complete days | **745** | 10%×7.450 |
| Reference gap on complete days | **51** | 745−694, không causal |
| Tuesday 01/12 lead | **66/1.100=6%** | Source complete |
| Tuesday expected lead | **110** | 10%×1.100 |
| Tuesday rate gap | **4pp** | 10%−6% |
| Tuesday expected gap | **44** | 110−66 |
| Tuesday lead rule | **TRUE/P1** | ≤7%, gap≥3pp, ≥30 người |
| Wednesday 02/12 leads | **112/1.150≈9,74%** | Gap 3, no alert |
| Thursday 03/12 failed | **36/240=15%** | Source complete |
| Thursday reference failed | **5/240≈2,08%** | +31 attempts vs reference |
| Thursday payment rule | **TRUE/P0** | ≥10%, ≥100 attempts |
| Saturday 05/12 observed leads | **102/1.700**, source incomplete | Business rate **UNKNOWN** |
| Saturday payment | **8/340≈2,35%** | Source complete, no payment alert |
| Saturday data-gap rule | **TRUE/P1-DATA** | Lead ingestion investigation |
| Saturday lead-drop rule | **FALSE / not evaluated** | Không phát business claim |
| Business alerts | **2** | Tue lead + Thu payment |
| Data-quality alerts | **1** | Sat lead source |
| Total action-queue records | **3** | Không phải 3 confirmed business incidents |
| Toy lead TP/FP/FN/TN | **1/0/0/5** | 6 evaluable business days |
| Toy payment TP/FP/FN/TN | **1/0/0/6** | 7 days |
| Toy source-gap TP/FP/FN/TN | **1/0/0/6** | 7 days |
| Rare independent scenario precision | **9/109≈8,26%** | TP9, FP100 |
| Independent latency scenario | **7m detect; 4m notify; 4m ACK; 35m mitigate** | Một incident |

### 41.1. QA kỹ thuật không đủ để xác nhận severity

Tính đúng **36/240=15%** không tự chứng minh root cause là một release. Có đủ nguồn dữ liệu không đồng nghĩa mọi attempt đã được dedup đúng. Với rủi ro cao, cần **operational verification và postmortem** sau khi alert fired.

### 41.2. QA business không thay việc kiểm tra quyền hạn

Ngay cả alert có severity P0 đúng, người nhận cũng cần **quyền hợp lệ**, runbook, khả năng rollback an toàn và escalation. Không thiết kế một nút tự động “Khóa thanh toán toàn bộ” chỉ dựa trên tỷ lệ failure và một vài bản ghi.

## 42. Những lỗi thường gặp khi thiết kế dashboard cảnh báo

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Mọi metric đỏ đều gửi page | Alert fatigue | Severity và actionability matrix |
| Severity = \(|z|\) hoặc p-value | Không đo user harm | Impact/urgency/hard constraints |
| Actionability thấp ⇒ xóa alert quan trọng | Bỏ sót risk | Escalate/find owner |
| Chỉ gửi số % mà không có mẫu số | Tỷ lệ méo khi traffic nhỏ | Numerator/denominator trong alert |
| Dùng số leads thô thay rate trong ngày traffic biến động | False comparison | Exposure-aware metric |
| Đếm sessions như unique users | Sai funnel rate | Dedup đúng grain |
| Đếm raw attempt status events thành attempts | Nhiều event cùng attempt | Dedup attempt_id |
| Dùng confirmed contact 7d so same-day denominator | Sai cửa sổ | Metric contract nhất quán |
| Gộp UTC rồi gắn nhãn ngày HCM | Sai boundary | Convert timezone trước bucket |
| Missing ngày = 0 | Cảnh báo business giả | DATA_GAP/UNKNOWN |
| Source chưa chốt nhưng vẫn tính rate | Phân tích partial day | Completeness gate |
| Data source chậm khiến alert tự “resolved” | Che incident thực | State UNKNOWN, không tự close |
| Dùng một complete flag cho cả ngày | Payment chấm sai khi lead thiếu | Gate theo metric/source |
| 796/9150 được báo lead week rate bình thường | Số thứ Bảy chưa đủ | Chỉ báo 6-day complete coverage |
| Gọi 68 leads thứ Bảy là “lost users” | Không biết số thật | Không suy business impact |
| Gọi 44 lead gap thứ Ba là causal loss | Reference không phải counterfactual | Dùng mô tả và investigate |
| Gọi 31 extra payment failures là lost sales | Retry có thể thành công | Xác minh downstream outcomes |
| Áp threshold daily cho 5-minute monitor | False alert profile đổi | Tái hiệu chỉnh theo window |
| P0 theo rule nghĩa là confirmed RCA | Gán nguyên nhân sai | Unverified until investigated |
| Dùng same open/close threshold | Alert flapping | Hysteresis/confirmation |
| Dùng cooldown che tất cả P0 | Miss recurrence/severity escalation | Critical override |
| 1000 duplicate pages cùng incident | Quá tải on-call | Incident key/grouping |
| Group tất cả vùng thành một incident | Che subgroup harm | Scope-aware grouping |
| Không lưu policy/baseline version | Không tái lập alert | Version + as-of snapshot |
| Bật silence không có expiration | Mù monitoring | Owner/reason/TTL/audit |
| Dashboard thiếu owner | Không ai hành động | Primary + backup route |
| ACK mục tiêu 5 phút khi không có on-call | SLA giấy | Rota và escalation thực |
| Giả định precision 100% từ 1–2 incidents toy | Overfitting | Independent labels, nhiều kỳ |
| Coi unknown là true negative | Tăng precision ảo | Tách coverage |
| Chỉ tính alert precision trên alerts đã mở | Không thấy false negatives | Audit missed incidents |
| Chỉ tối ưu số false pages | Có thể bỏ sót P0 | Harm-weighted recall/latency |
| Dùng p-value thay user impact | Nhầm significance với importance | Business cost and constraints |
| Tuning threshold trên chính tuần evaluation | Leakage | Validation, untouched holdout |
| Training bốn tuần giống nhau để suy false alarm rate | Không có noise | Realistic historical validation |
| Tự refit cả những ngày có sự cố chưa xử lý | Học incident thành bình thường | Baseline freeze and audit |
| Alert text không có timezone | Khó đối soát | Event date, TZ, as-of |
| Đường biểu đồ mất dữ liệu nối liền như 0 | Che coverage gap | Broken line + UNKNOWN marker |
| Đổi metric definition mà không version | Xu hướng không so được | Metric contract version |
| Chỉ đo time-to-ACK, không đo mitigation | Closed ticket giả thành công | Recovery evidence |
| Không có incident postmortem | Lặp false/missed alerts | Feedback loop |
| Page chứa PII và payment IDs | Rủi ro privacy | Aggregate và link phân quyền |
| Nút Resolve không phân quyền | Sai trạng thái xử lý | State machine + authority |
| Đưa alert model score vào quyết định bất lợi ngay | Mức tin cậy sai | Human confirmation/constraints |
| Chỉ dùng màu đỏ/xanh | Khó tiếp cận và hiểu sai dấu | Severity labels/icons/text |
| Mẫu số cho precision gộp mọi rule | Label spaces khác nhau | Metrics per rule & eligible unit |
| Gộp “ngày nguồn thiếu” với “ngày business normal” | Recall bị sai | Unknown count/coverage |

### 42.1. Một ví dụ về lỗi hiển thị tỷ lệ mà không có denominator

**Tình huống phụ độc lập:** service A có 1/2 attempts fail (**50%**) và service B có 200/10.000 fails (**2%**). Nếu chỉ sắp xếp theo rate, A đứng cao nhất; nếu chỉ sắp xếp theo số fail, B đứng cao nhất. Để quyết định severity, cần **số attempts, ảnh hưởng người dùng, loại lỗi, khả năng phục hồi và hard constraints**. Một lỗi 1/2 có thể đáng điều tra nếu cả hai là thanh toán giá trị lớn, nhưng không nên mặc định page toàn bộ on-call chỉ vì 50%.

## 43. Bài tập thực hành

Các bài **5–18** và **25–27** dựa trên dữ liệu chính ở mục 6–8:

- Training **28 ngày 02–29/11/2026**: mẫu bảy thứ lặp bốn lần.
- Evaluation **7 ngày 30/11–06/12/2026**, snapshot **07/12/2026 10:00 Asia/Ho_Chi_Minh**.
- Eligible, leads, payment attempts, failures theo bảng ở mục 7; nguồn lead **05/12 chưa hoàn chỉnh**, các nguồn còn lại đủ.
- Payment rule: complete, attempts≥100, failed/attempts≥10%, severity P0.
- Lead rule: complete, eligible≥500, rate≤7%, thấp hơn baseline 10% ≥3pp, expected gap≥30, severity P1.
- Data gap: lead source chưa chốt tại cutoff, severity P1-DATA.

Các bài có nhãn **“ví dụ phụ độc lập”** không được thêm vào mẫu training/evaluation chính.

### Bài 1 — Phân biệt dashboard và alert

Vì sao một biểu đồ màu đỏ chưa phải một alert vận hành tốt? Viết bốn thành phần bắt buộc của một alert có thể hành động.

### Bài 2 — Mức quan trọng và khả năng hành động

Một rule phát hiện sự cố privacy nghiêm trọng nhưng chưa biết owner kỹ thuật. Có được hạ severity xuống P3 vì “actionability thấp” không? Hành động thay thế là gì?

### Bài 3 — Định nghĩa metric/grain

Giải thích sự khác nhau giữa **eligible users**, **qualified-lead users**, **payment attempts** và **failed attempts**. Tại sao hai rate không dùng cùng một mẫu số?

### Bài 4 — Đồng hồ thời gian và nguồn

Một sự kiện vào **01/12/2026 lúc 00:10 HCM** tương ứng **30/11 lúc 17:10 UTC**. Nó thuộc ngày nào của dashboard HCM? Tại sao phải chuyển timezone trước khi cắt ngày?

### Bài 5 — Baseline một tuần

Tính tổng baseline một tuần cho eligible users, leads, payment attempts và failures. Tính lead rate gộp một tuần.

### Bài 6 — Baseline bốn tuần

Tính tổng 28 ngày training cho bốn metric. Vì sao bốn tuần lặp lại nhau trong ví dụ **không** cho phép ước lượng false-alert rate production?

### Bài 7 — Evaluation một tuần

Tính tổng bảy ngày test cho eligible users, **leads ghi nhận**, payment attempts và failed attempts. Cột nào có thể dùng để báo cả tuần và cột nào có completeness gap?

### Bài 8 — Cảnh báo lead thứ Ba

Tính lead rate ngày 01/12, baseline expected leads, gap users và gap điểm phần trăm. Kiểm tra từng điều kiện của **QUALIFIED_LEAD_DROP**.

### Bài 9 — Ngày thứ Tư có cần báo không?

Tính lead rate ngày 02/12 và expected gap so 10% baseline. Vì sao không nên page P1 chỉ vì tỷ lệ thấp hơn 10% một chút?

### Bài 10 — Cảnh báo payment thứ Năm

Tính failure rate ngày 03/12, baseline thứ Năm, số failed attempts vượt tham chiếu. Vì sao alert P0 vẫn cần xác minh, không tự kết luận một release là nguyên nhân?

### Bài 11 — Payment cả tuần

Tính failure rate cả evaluation week và baseline week. Vì sao nhìn mỗi tổng tuần có thể che spike ngày 03/12?

### Bài 12 — Ngày thứ Bảy thiếu dữ liệu

Tính `102/1.700` dưới dạng tỷ lệ quan sát nhưng giải thích vì sao **không** được gọi đó là business lead rate và không được kết luận mất 68 leads.

### Bài 13 — Lead rate chỉ trên những ngày đủ nguồn

Loại thứ Bảy chưa chốt, tính tổng eligible và leads của **sáu ngày còn lại** và tỷ lệ trên sáu ngày. Có được gọi đó là lead rate của cả tuần không?

### Bài 14 — Gap tổng trên ngày đã chốt

Với baseline lead rate 10% mỗi thứ, tính expected leads cho sáu ngày đã chốt và tổng gap so tham chiếu.

### Bài 15 — Số lượng alerts

Theo ba rule, liệt kê **ngày, rule, severity và owner** của tất cả alerts. Có bao nhiêu business alerts và bao nhiêu data-quality alerts?

### Bài 16 — Quy tắc không đồng thời phát hai loại alert

Vì sao ngày 05/12 phải tạo **LEAD_SOURCE_GAP** nhưng không được tạo **QUALIFIED_LEAD_DROP**, dù tỷ lệ từ số đã ingest cũng là 6%?

### Bài 17 — Thứ tự ưu tiên

Giả sử tất cả ba alerts xuất hiện cùng lúc. Bạn gửi **page** nào trước, gửi **ticket hoặc kênh công việc** nào cho ai, và tại sao không gửi ba pages P0 cho mọi người?

### Bài 18 — Biên ngưỡng

**Ví dụ kiểm tra rule:** một ngày đã chốt có 1.000 eligible users và 70 qualified leads, baseline 10%. Có phát lead rule khi điều kiện inclusive ≤7%, gap≥3pp, users gap≥30 không? Nếu có 72 leads thì sao?

### Bài 19 — Data completeness

**Ví dụ phụ độc lập:** eligible=1000, leads=0, source complete TRUE và một ngày khác eligible=1000, leads NULL, source incomplete FALSE. Hai ngày đều được báo lead rate=0% có đúng không?

### Bài 20 — Hysteresis

Một payment failure monitor nhấp nháy giữa 9,9% và 10,1% quanh ngưỡng open 10%. Hãy đề xuất điều kiện close và nêu rủi ro khi đóng alert dựa trên một cửa sổ thiếu dữ liệu.

### Bài 21 — Deduplication

Một payment incident kéo 30 phút và tạo 90 raw notifications, 6 series theo provider/region. Nêu phương pháp giảm alert trùng mà không bỏ qua sự cố mới hoặc mức độ nghiêm trọng gia tăng.

### Bài 22 — Precision khi incident hiếm

**Ví dụ phụ độc lập:** 10.000 ngày–series, 10 incident thật, detector có TP=9, FN=1, FP=100, TN=9.890. Tính recall, FPR và precision.

### Bài 23 — Triage cost

Với ví dụ bài 22, nếu mỗi false alert cần trung bình 12 phút triage, tổng thời gian dùng cho 100 false alerts là bao nhiêu giờ?

### Bài 24 — Latency

**Ví dụ phụ độc lập:** incident start 10:00; first signal detectable 10:03; alert 10:07; ACK 10:11; mitigation effective 10:35. Tính detection delay, notification latency, ACK delay và mitigation delay.

### Bài 25 — Confusion matrix riêng từng rule

Giả sử nhãn trong bộ toy được xác minh độc lập như mô tả ở mục 31. Tính TP/FP/FN/TN cho **lead-drop**, **payment-failure** và **source-gap**. Vì sao không cộng các bảng như một confusion matrix duy nhất?

### Bài 26 — Prediction coverage

Lead business rule chỉ chấm trên 6/7 ngày đủ nguồn. Tính **coverage theo ngày** và **coverage theo eligible users**; vì sao hai tỷ lệ khác nhau?

### Bài 27 — Viết alert text

Viết một alert **P1-DATA** cho ngày 05/12 gồm event date, as-of, nguồn thiếu, dữ liệu quan sát, điều **không được suy**, owner và first action.

### Bài 28 — Threshold theo chi phí

**Ví dụ phụ độc lập:** model dự đoán xác suất incident đã hiệu chuẩn `p`, cost false page `C_{\mathrm{FP}}=10` đơn vị, cost bỏ sót `C_{\mathrm{FN}}=90` đơn vị; chi phí TP/TN=0. Tìm ngưỡng p để page và giải thích vì sao không được dùng **failure rate 15%** như xác suất incident.

### Bài 29 — Thiết kế validation

Một analyst thử hàng chục thresholds trên chính bảy ngày evaluation, giữ threshold cho đúng ba alert, rồi nói “precision=100% chắc chắn ở production”. Nêu ít nhất bốn vấn đề và cách đánh giá hợp lý.

### Bài 30 — Memo đề xuất cảnh báo

Viết **7–10 câu** trình bày metric/grain/timezone, readiness gate, ba rule và outcome, severity/actionability/owner, rủi ro false alarms, bước kiểm chứng, giới hạn của dữ liệu tổng hợp và kế hoạch triển khai/giám sát. Không suy nguyên nhân hay tổn thất nhân quả từ gap so baseline.

## 44. Đáp án và hướng tự đối chiếu

<details>
<summary>Mở đáp án đầy đủ của 30 bài tập</summary>

**Bài 1:** Một biểu đồ có điểm đỏ chỉ cho biết giá trị khác ngưỡng/so sánh; chưa có **mức quan trọng, chất lượng dữ liệu, người chịu trách nhiệm hoặc action**. Alert hữu ích tối thiểu cần (i) metric/grain/window/numerator/denominator; (ii) threshold/baseline và source completeness/as-of; (iii) severity, owner, escalation; (iv) next action/runbook và điều kiện đóng. Một hệ thống tốt còn cần incident ID/dedup và evidence/uncertainty.

**Bài 2:** **Không.** Rủi ro privacy nghiêm trọng vẫn cần escalation/hard safety response dù người nhận đầu tiên chưa có phương án sửa ngay. Cần **tìm và báo owner có thẩm quyền**, dùng incident commander/privacy/security on-call, hạn chế thêm ảnh hưởng theo runbook hợp lệ, mở điều tra và ghi evidence. Actionability thấp là **lỗ hổng năng lực xử lý**, không phải lý do giảm severity từ quan trọng cao thành P3.

**Bài 3:** **Eligible users** đếm người dùng duy nhất đủ điều kiện trong ngày; **qualified-lead users** đếm người eligible có ít nhất một liên hệ đạt định nghĩa trong cùng ngày, một người một lần. **Payment attempts** đếm lần thử thanh toán độc lập qua attempt ID; **failed attempts** là attempts có final status thất bại. Lead rate có mẫu số **eligible users**, failure rate có mẫu số **attempts**. Một người có thể gửi nhiều attempts; không lấy số người làm mẫu số cho payment failure rate hoặc gộp bừa với leads.

**Bài 4:** Sự kiện **01/12 00:10+07** thuộc **01/12** của dashboard HCM, dù timestamp UTC là **30/11 17:10Z**. Nếu bucket UTC trước rồi đổi nhãn sang HCM, sự kiện đã bị gộp vào ngày sai và không tự chuyển sang đúng ngày. Dùng event instant, **convert sang reporting timezone trước khi tạo local event_date**.

**Bài 5:** Baseline một tuần: eligible `1.000+1.100+1.150+1.200+1.800+1.700+1.200=\boxed{9.150}`; leads `100+110+115+120+180+170+120=\boxed{915}`; attempts `200+220+230+240+360+340+240=\boxed{1.830}`; failures `4+5+5+5+7+7+5=\boxed{38}`. Baseline lead rate `915/9.150=\boxed{10\%}`. Baseline payment failure rate `38/1.830≈2{,}08\%`, không phải 2% chính xác.

**Bài 6:** Training bốn tuần: eligible `4(9.150)=\boxed{36.600}`, leads `4(915)=\boxed{3.660}`, attempts `4(1.830)=\boxed{7.320}`, failed `4(38)=\boxed{152}`. Bốn tuần lặp hệt khiến weekday noise **bằng 0 theo thiết kế**, không cho phép ước lượng variance/false alarm rate thật; phải dùng lịch sử nhiều kỳ đa dạng, nhãn incidents và holdout validation.

**Bài 7:** Test week eligible `1.000+1.100+1.150+1.200+1.800+1.700+1.200=\boxed{9.150}`. Leads ghi nhận `100+66+112+120+180+102+116=\boxed{796}`. Payment attempts `200+220+230+240+360+340+240=\boxed{1.830}`. Failed `4+6+6+36+7+8+5=\boxed{72}`. Có thể báo payment week failure rate vì payment complete cả bảy ngày; **không** báo 796/9150 như lead rate hoàn chỉnh cả tuần vì lead source thứ Bảy chưa chốt.

**Bài 8:** Thứ Ba 01/12 `66/1.100=\boxed{0{,}06=6\%}`. Reference expected leads `1.100(0{,}10)=\boxed{110}`; gap `110-66=\boxed{44}` người; rate gap `10\%-6\%=\boxed{4pp}`. Nguồn eligible/lead hoàn chỉnh; eligible≥500; lead rate 6%≤7%; gap 4pp≥3pp; expected gap 44≥30. **QUALIFIED_LEAD_DROP=True, P1**, owner Growth/Product analyst. Không suy ra 44 người bị mất do lỗi.

**Bài 9:** Thứ Tư `112/1.150≈\boxed{9{,}739\%}`. Baseline expected `115`, gap `115-112=\boxed3` người; rate gap ≈`10\%-9{,}739\%=0{,}261pp`. Chưa đạt ≤7%, ≥3pp hoặc gap≥30 nên **không phát P1**. Alert theo biến động cực nhỏ sẽ tăng false alarms và làm giảm khả năng hành động.

**Bài 10:** Thứ Năm 03/12 failure rate `36/240=\boxed{15\%}`; baseline reference cùng thứ `5/240≈\boxed{2{,}083\%}`. Chênh số failed attempts so tham chiếu là `36-5=\boxed{31}`. Đủ ≥100 attempts và rate≥10%, dữ liệu hoàn chỉnh ⇒ **PAYMENT_FAILURE_SPIKE P0**. Tuy nhiên **root cause chưa được xác minh**: có thể provider, status mapping, retry duplication, release hoặc thay đổi cơ cấu giao dịch; chưa đủ chứng cứ để quy cho một bản phát hành hay coi 31 attempts là 31 lost sales.

**Bài 11:** Evaluation weekly failure rate `72/1.830≈\boxed{3{,}934\%}`; baseline weekly `38/1.830≈\boxed{2{,}077\%}`. Dù tỷ lệ tuần chưa chạm ngưỡng P0 10%, ngày thứ Năm là **15%**. Tính tuần có thể làm loãng incident ngắn, nên monitor payment operational có cửa sổ ngắn riêng với completeness/maturity phù hợp.

**Bài 12:** `102/1.700=\boxed{6\%}` là **observed partial ratio** từ những leads đã ingest. Vì `lead\_source\_complete=False`, có thể còn late events nên **business lead rate=UNKNOWN**. Reference lead 10% của 1.700 là 170, chênh số đã ingest là 68; **không được gọi 68 lost leads** vì dữ liệu chưa chốt, cũng không biết coverage thực bằng bao nhiêu.

**Bài 13:** Bỏ 05/12 khỏi **phân tích chỉ trên ngày đủ nguồn**: eligible `9.150-1.700=\boxed{7.450}`; leads `796-102=\boxed{694}`. Rate `694/7.450\approx\boxed{9{,}315\%}`. Đây là **lead rate trên sáu ngày hoàn chỉnh**, không phải full-week rate; nếu so kỳ trước phải so **đúng sáu weekday hoặc weighting tương đương** và báo coverage.

**Bài 14:** Reference theo mỗi weekday =10%, expected on complete lead days `0{,}10(7.450)=\boxed{745}`; observed `694`; reference gap `745-694=\boxed{51}`. Các ngày đóng góp: Tue −44, Wed −3, Sun −4, các ngày còn lại bằng reference. **51** là khoảng hụt mô tả so baseline, không thể khẳng định causal loss.

**Bài 15:** Ba alert:

| Ngày | Rule | Mức | Owner |
| --- | --- | --- | --- |
| **01/12** | QUALIFIED_LEAD_DROP | **P1** | Growth/Product analyst |
| **03/12** | PAYMENT_FAILURE_SPIKE | **P0** | Payment on-call |
| **05/12** | LEAD_SOURCE_GAP | **P1-DATA** | Data Engineering |

Có **2 business alert records** (lead drop + payment failure) và **1 data-quality record**. Không tự khẳng định cả hai business alerts đều là incident có RCA được xác minh.

**Bài 16:** Condition đầu tiên của lead business rule là **dữ liệu eligible và lead phải complete**. Ngày 05/12 `lead\_complete=False`, nên rate đặt **NaN/UNKNOWN**, không thỏa điều kiện phát business alert theo trạng thái kiểm toán; thay vào đó **LEAD_SOURCE_GAP=True**. Nếu thiếu nguồn có hệ thống mà model vẫn flag lead drop, sẽ tạo false business claim và làm cả hai owner điều tra sai.

**Bài 17:** Ưu tiên **PAYMENT_FAILURE_SPIKE P0**: gửi page cho payment on-call, ACK mục tiêu 5 phút theo policy minh họa. **QUALIFIED_LEAD_DROP P1** gửi Growth/Product analyst kèm numerator/denominator và funnel drill-down. **LEAD_SOURCE_GAP P1-DATA** gửi Data Engineering để sửa watermark/ingestion. Không gửi ba pages P0 cho mọi người vì **severity khác, owner khác, hành động khác**; làm vậy gây alert fatigue và mất trách nhiệm. Rủi ro privacy/giao dịch sai được xác minh vẫn có cơ chế hard-stop riêng.

**Bài 18:** Với 1.000 eligible, 70 leads: rate `70/1.000=\boxed{7\%}`, gap rate `10\%-7\%=\boxed{3pp}`, expected users `100`, gap `100-70=\boxed{30}`; dữ liệu complete và eligible≥500 ⇒ **phát lead alert** nếu so inclusive như policy. Với 72 leads: rate **7,2%**, gap **2,8pp**, expected gap **28** ⇒ **không phát**. Trong code số thực, nên kiểm thử phép so ở đúng biên với cách biểu diễn numeric/tolerance nhất quán.

**Bài 19:** **Không.** Trường hợp eligible=1.000, leads=0, source complete TRUE có lead rate **0% thực** và có thể flag. Trường hợp eligible=1.000, leads=NULL và source incomplete FALSE có metric **UNKNOWN/DATA_GAP**, không được thay NULL bằng 0. Chúng dẫn tới owner/hành động khác nhau; đối với missing source cần sửa pipeline trước khi kết luận business.

**Bài 20:** Ví dụ hysteresis: **mở P0 khi rate≥10%** cùng min attempts/coverage, **đóng khi rate≤5% qua hai cửa sổ đầy đủ liên tiếp và owner xác minh**, có thể đổi điều kiện theo rủi ro/traffic. Nếu một cửa sổ thiếu data tạo NULL hay 0, không được coi đó là “rate đã phục hồi”; giữ alert **UNKNOWN_COVERAGE/RECOVERY_PENDING** với owner và escalation phù hợp.

**Bài 21:** Dùng incident key theo **service+rule+scope+episode**, gom 90 raw events và 6 series có cùng root cause vào incident (khi tương quan có bằng chứng), update peak/affected scope thay vì page lại. Dùng cooldown/hysteresis với TTL/audit và **critical override**. Nếu issue đã resolved rồi lỗi trở lại, hoặc severity/scope tăng, phải **reopen/new episode/escalate**; không silence vô thời hạn.

**Bài 22:** Recall `TP/(TP+FN)=9/(9+1)=\boxed{90\%}`. FPR `FP/(FP+TN)=100/(100+9.890)=100/9.990\approx\boxed{1{,}001\%}`. Precision `TP/(TP+FP)=9/(9+100)=9/109\approx\boxed{8{,}26\%}`. Incident hiếm làm rất nhiều cảnh báo sai ngay cả khi FPR có vẻ thấp; đây là ví dụ độc lập, không phải performance của ba rule chính.

**Bài 23:** `100(12)=\boxed{1.200\text{ phút}}=\boxed{20\text{ giờ}}` triage cho false alerts, chưa tính chuyển ca, quản lý incident và opportunity cost. False pages P0 ngoài giờ có tác động khác một P3 digest, nên alert budget cần tách severity.

**Bài 24:** Detection delay `10{:}07-10{:}00=\boxed7` phút. Notification latency `10{:}07-10{:}03=\boxed4` phút. ACK delay `10{:}11-10{:}07=\boxed4` phút. Mitigation delay `10{:}35-10{:}00=\boxed{35}` phút. Không gọi các con số đó là **MTTA/MTTD của tổ chức** khi chỉ có một incident.

**Bài 25:** Lead-drop business rule có **6 ngày đủ điều kiện**, TP=1, FP=0, FN=0, TN=5, ngày 05/12 **UNKNOWN không được đưa vào TN**. Payment rule có 7 ngày, TP=1, FP=0, FN=0, TN=6. Data-gap rule có 7 ngày, TP=1, FP=0, FN=0, TN=6. **Không cộng** thành một confusion matrix vì ba rule theo **đối tượng, label space, điều kiện quan sát, mức ảnh hưởng** khác nhau; đồng thời các labels đã được cài vào bộ synthetic, chưa phản ánh performance thật.

**Bài 26:** Coverage theo ngày của lead business rule `6/7\approx\boxed{85{,}71\%}`. Coverage theo eligible users trên những ngày chấm được `7.450/9.150\approx\boxed{81{,}42\%}`. Hai tỷ lệ khác vì ngày bị thiếu **05/12 có 1.700 eligible users**, lớn hơn trung bình mỗi ngày; trọng số theo traffic làm thiếu coverage nhiều hơn. Dashboard nên ghi **cả hai loại coverage**, không tự nhận 85,71% users được đo.

**Bài 27:** Ví dụ alert: “**P1-DATA · LEAD_SOURCE_GAP · 05/12/2026 HCM.** Tại snapshot **07/12/2026 10:00+07**, nguồn qualified-lead chưa hoàn tất. Đang ghi nhận **102 leads trên 1.700 eligible users**, nhưng **business lead rate = UNKNOWN** và chưa có căn cứ kết luận tỷ lệ 6% hoặc thiếu 68 leads thật. **Owner: Data Engineering**, ACK mục tiêu 30 phút theo policy minh họa. **Kiểm tra ingestion job, watermark, retry/backfill và đối soát distinct users; chỉ tính lại business rule sau khi source hoàn chỉnh.**” Alert đúng không khẳng định đã gửi hay đã giải quyết.

**Bài 28:** Theo cost model nhị phân đơn giản, page nếu `p>C_{\mathrm{FP}}/(C_{\mathrm{FP}}+C_{\mathrm{FN}})=10/(10+90)=\boxed{0{,}10=10\%}`. Tại p=10%, hai hành động có expected loss bằng nhau theo assumptions, cần tie policy. Đây là **calibrated probability of incident**, không phải tỷ lệ **failed attempts/attempts**. Payment failure rate 15% chỉ nói 15% attempts bị fail, không nói có 15% xác suất một incident xảy ra theo nhãn đã định nghĩa.

**Bài 29:** Có ít nhất bốn vấn đề: (1) **tune trên chính evaluation/test** ⇒ overfitting/leakage; (2) data chỉ **7 ngày với incidents cài sẵn** ⇒ không đại diện base rate; (3) ngày 05/12 lead source **incomplete**, không có gold business; (4) các alert thuộc **ba loại khác label space**; (5) không đo **missed incidents, rare harms, detection latency, routing và false pages**; (6) bốn tuần baseline lặp giống nhau không cho empirical variance. Thiết kế đúng: metric contract + completeness gate, train/reference lịch sử đủ dài, **validation có verified labels** để chọn thresholds, untouched holdout nhiều kỳ/segments, measured alert budget và monitoring sau deploy.

**Bài 30:** Một memo mẫu 9 câu: “Dashboard theo dõi **qualified-lead users/eligible users** và **failed payment attempts/payment attempts** trên ngày lịch **Asia/Ho_Chi_Minh**, với nguồn được kiểm tra completeness trước khi đánh giá. Baseline tổng hợp 28 ngày có median lead rate theo weekday **10%**, còn tuần evaluation 30/11–06/12 có một ngày source lead chưa đầy đủ tại snapshot 07/12 10:00 HCM. Rule **PAYMENT_FAILURE_SPIKE P0** phát ở 03/12 với **36/240=15%**, route tới Payment on-call để kiểm tra và giảm hại theo runbook. Rule **QUALIFIED_LEAD_DROP P1** phát ở 01/12 với **66/1.100=6%**, thấp hơn baseline 4pp, reference gap 44 người, route tới Growth/Product analyst. Rule **LEAD_SOURCE_GAP P1-DATA** phát ở 05/12 cho Data Engineering vì dữ liệu lead chưa chốt; **không phát LEAD_DROP** trên tỷ lệ quan sát tạm thời 102/1.700. Mỗi alert cần owner, ACK/escalation, bằng chứng, độ trễ nguồn và incident key để tránh lặp. Các ngưỡng là policy minh họa, **không phải p-values**, và dữ liệu tạo sẵn không đủ chứng minh precision/recall trên production. Trước triển khai cần QA event IDs/coverage, kiểm tra false pages, hard-safety routes và calibrate trên validation có labels độc lập theo nhiều kỳ. Các chênh lệch so baseline **không** được diễn giải thành nguyên nhân sự cố hay số người/giao dịch đã mất chắc chắn.”

</details>

## 45. Checklist thiết kế, triển khai và giám sát cảnh báo

- [ ] Mỗi rule trả lời **một câu hỏi kinh doanh/vận hành rõ**.
- [ ] Đã phân biệt metric, signal, alert, incident và decision.
- [ ] Biết **ai nhận cảnh báo** và vì sao họ có thể hành động.
- [ ] Có **primary owner, backup owner và escalation path** được xác minh.
- [ ] Severity phản ánh **tác động, urgency và hard constraints**, không chỉ z-score.
- [ ] Actionability có **first action, runbook, quyền hạn, evidence** và điều kiện đóng.
- [ ] Importance cao nhưng actionability thấp vẫn có **đường triage/escalation**.
- [ ] Có định nghĩa P0/P1/P2/P3 và thời gian ACK thực sự khả thi.
- [ ] Có on-call rota nếu muốn page ngoài giờ, không chỉ ghi SLA trên giấy.
- [ ] Hard safety/privacy/transaction issues có **stop/escalate** độc lập business threshold.
- [ ] Một alert không tự khẳng định **root cause** khi chưa điều tra.
- [ ] Metric contract ghi **unit/grain, numerator, denominator, timezone, event-time**.
- [ ] Đã xác nhận qualified-lead users là **distinct eligible users**, không là clicks/sessions.
- [ ] Payment failure rate dùng **attempt ID dedup và final status**.
- [ ] Không cộng leads users và payment attempts như cùng loại mẫu số.
- [ ] Đã chốt calendar window và mức chín muồi dữ liệu.
- [ ] Có reporting timezone và chính sách late arrivals/backfill.
- [ ] **Data completeness gate theo nguồn/metric**, không dùng một cờ chung cho toàn ngày.
- [ ] Verified zero được tách khỏi NULL/missing/partial observations.
- [ ] Business metric **UNKNOWN** khi nguồn thiếu; không tự `fillna(0)`.
- [ ] DATA_GAP alerts có owner/runbook và không bị lẫn với business decline.
- [ ] Khi nguồn thiếu giữa incident, không tự đóng alert vì metric về NULL.
- [ ] Baseline so cùng thứ/holiday/segment khi phù hợp và có đủ lịch sử.
- [ ] Training/baseline không bao gồm ngày đang chấm hoặc dữ liệu tương lai.
- [ ] Không dùng baseline 4 tuần lặp hệt để suy variance/FPR thật.
- [ ] Threshold đã chốt rõ inclusive/exclusive và denominator floor.
- [ ] Có materiality floor ở quy mô phù hợp, không bỏ quên nhóm ít traffic nhưng harm cao.
- [ ] Alert contract có **as-of, baseline version, rule version và scope**.
- [ ] Payment P0 rule có route kỹ thuật **phù hợp với window thực tế**.
- [ ] Không quảng bá daily alert thành real-time 5-minute detector.
- [ ] Có cửa sổ phát hiện thích hợp với time-to-harm/ingestion lag.
- [ ] Ngưỡng realtime đã được hiệu chỉnh riêng, không copy mù threshold daily.
- [ ] Có cách hiển thị **counts và rates** rõ đơn vị/mẫu số.
- [ ] Có graph baseline và không nối missing thành 0 bằng đường liên tục.
- [ ] Trạng thái alert/incident có **NEW, ACK, INVESTIGATING, RECOVERY_PENDING, RESOLVED**.
- [ ] Có grouping/dedup theo service, rule, scope và **episode**.
- [ ] Cooldown/snooze có **TTL, owner, lý do, audit** và critical override.
- [ ] Hysteresis có điều kiện open/close khác nhau khi hữu ích.
- [ ] Cảnh báo mới/recurrence vẫn được phát nếu severity/scope tăng.
- [ ] Dashboard action queue hiển thị **owner, ACK, runbook, severity và trạng thái dữ liệu**.
- [ ] Không đưa PII/payment IDs vào kênh thông báo rộng rãi.
- [ ] Drill-down tuân thủ least privilege; có access/audit trail.
- [ ] Cảnh báo dùng thêm nhãn chữ/biểu tượng, không dựa riêng màu.
- [ ] Có nhãn incident được **xác minh độc lập**, không lấy rule fired làm gold.
- [ ] False positives, false negatives và unknown được phân biệt rõ.
- [ ] Đánh giá precision/recall/FPR theo **mỗi rule và đúng eligible evaluation set**.
- [ ] Có đo prediction coverage và data-ready coverage theo ngày/traffic.
- [ ] Không ghi precision=100% khi không có alert hoặc chỉ test 1–2 incident synthetic.
- [ ] Đã tính base rate và **false pages/tuần** theo từng severity.
- [ ] Có giám sát **MTTD, notification delay, MTTA, mitigation time và recurrence**.
- [ ] Không chỉ tối ưu false alert volume mà bỏ quên missed severe incidents.
- [ ] Không dùng p-value/CI để trì hoãn hành động hard-safety khẩn cấp.
- [ ] Chọn/tune thresholds trên validation, giữ holdout ngoài mẫu chưa dùng.
- [ ] Monitor seasonality, drift và rule performance sau thay đổi sản phẩm/nguồn.
- [ ] Có quy trình re-calibration với version và loại trừ incident đã xác minh hợp lý.
- [ ] Có postmortem: nguyên nhân, detection delay, duplicate pages, recovery và lessons learned.
- [ ] Có feedback loop từ incident labels sang rule nhưng không ghi lại lịch sử để làm đẹp số.
- [ ] Báo cáo phân biệt **reference gap**, **potential impact** và **causal realized loss**.
- [ ] Các tình huống phụ độc lập không bị cộng vào training/evaluation chính.
- [ ] Decision owner biết **hành động được yêu cầu, bằng chứng còn thiếu và rủi ro nếu không làm**.

## 46. Ghi nhớ và khuyến nghị

**Alert có giá trị = tín hiệu quan trọng + nguồn đủ tin cậy + người có thể hành động + điều kiện phản ứng rõ + kiểm chứng sau xử lý.** Một dashboard nhiều cảnh báo đỏ có thể kém hữu ích hơn một danh sách ngắn cho thấy **P0 cần xử lý ngay, P1 cần điều tra và DATA_GAP phải sửa nguồn trước khi kết luận business**.

Với ví dụ tổng hợp **28 ngày training + 7 ngày evaluation**:

| Alert đúng logic | Điều kiện và bằng chứng | Owner/hành động |
| --- | --- | --- |
| **P0 PAYMENT_FAILURE_SPIKE · 03/12** | **36/240=15%**, nguồn đủ, vượt ngưỡng 10% | Payment on-call; kiểm tra lỗi/thực hiện giảm hại |
| **P1 QUALIFIED_LEAD_DROP · 01/12** | **66/1.100=6%**, baseline 10%, gap **44** người theo reference | Growth/Product analyst; kiểm tra funnel/nguyên nhân |
| **P1-DATA LEAD_SOURCE_GAP · 05/12** | Leads ghi nhận **102** nhưng nguồn chưa hoàn tất tại snapshot | Data Engineering; kiểm tra ingestion/watermark |

Điều **không được phát:** cảnh báo **LEAD_DROP ngày 05/12** từ tỷ lệ tạm thời 102/1.700=6%; **đây là dữ liệu không đủ điều kiện**, không phải bằng chứng khách hàng liên hệ ít hơn thực tế. Cũng không được kết luận +31 failed payment attempts so tham chiếu là **31 giao dịch mất chắc chắn**, hoặc gap 44 leads là thiệt hại nhân quả.

### 46.1. Bốn quy tắc ngắn

**1. Data-first.** Kiểm tra mẫu số, watermark, completeness, timezone, dedup và metric definition trước khi áp rule business.

**2. Impact-before-score.** Rủi ro người dùng, khả năng phục hồi, severity và trách nhiệm quan trọng hơn một score thống kê đơn độc.

**3. Action-before-notification.** Nếu không ai biết làm gì, thiết kế runbook/triage hoặc chuyển đúng kênh, không gửi hàng loạt pages vô nghĩa.

**4. Learn-from-incidents.** Đo false alerts, missed severe harms, detection delay, owner routing, chất lượng khắc phục và drift, sau đó hiệu chỉnh có validation và audit trail.

Quy trình của dịch vụ **DATA_ANALYTICS** được khép kín như sau:

~~~text
Business question / decision
 → metric & source contract
 → quality / completeness gate
 → context-adjusted reference
 → risk & materiality rules
 → actionable alert routing
 → owner validation and mitigation
 → incident labels / root cause
 → alert-quality & cost review
 → controlled recalibration
~~~

**Kết luận:** Thiết kế cảnh báo theo **mức độ quan trọng và khả năng hành động** giúp dashboard trở thành công cụ hỗ trợ quyết định thực tế. Người phân tích phải đủ thận trọng để nói **“dữ liệu chưa đủ, cần sửa nguồn”** khi đó là điều đúng; đủ nhanh để route **sự cố có khả năng gây hại lớn** tới owner; và đủ minh bạch để phân biệt **tín hiệu, diễn giải, nguyên nhân và quyết định**, thay vì dùng một ngưỡng đỏ để thay toàn bộ quá trình phân tích.
