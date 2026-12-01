# Sensitive data discovery rate

## 1. Sensitive data discovery rate là gì?

**Sensitive data discovery rate** là một chỉ số đo **mức độ hệ thống tìm thấy những tài sản, trường dữ liệu hoặc bản sao có chứa dữ liệu nhạy cảm** trong một phạm vi và khoảng thời gian xác định. Chỉ số này giúp tổ chức biết **dữ liệu cần được phân loại, bảo vệ, giảm thu thập hoặc xử lý vòng đời đang xuất hiện ở đâu**, đặc biệt khi dữ liệu đi qua các nguồn chưa được khai báo như object storage, logs, developer environments, ticket attachments, queues, AI context và dịch vụ bên thứ ba.

Tuy nhiên, “discovery rate” **không có một công thức duy nhất được chuẩn hóa cho mọi sản phẩm hoặc tổ chức**. Người thiết kế dashboard phải định nghĩa rõ **đang đo phát hiện mới, tỷ lệ chứa dữ liệu nhạy cảm trong mẫu đã quét, tốc độ tìm được finding, hay tiến độ nhận diện các assets chưa phân loại**. Nếu dùng một tên chỉ số nhưng không ghi **đơn vị đếm, tử số, mẫu số, tập đủ điều kiện, phạm vi quan sát, thời điểm và điều kiện xác minh**, rất dễ đọc sai.

Bài này chọn **định nghĩa vận hành chính**: **tỷ lệ tài sản dữ liệu lần đầu được xác minh là nhạy cảm trong số tài sản đủ điều kiện đã được kiểm tra thành công trong kỳ**, với điều kiện **new-to-catalog** được xác định bởi registry và quy tắc khử trùng lặp đáng tin. Các biến thể như **verified sensitive prevalence**, **raw candidate yield** và **discovery velocity** được báo riêng; không thay tên nhưng giữ nguyên tỷ lệ.

Bài **“Sensitive data discovery rate”**, thuộc chương **Metrics**, là một phần của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, nơi người học thiết kế chính sách **phân loại và tối thiểu hóa dữ liệu**, từ **kiểm kê, gắn nhãn nhạy cảm, xác định mục đích sử dụng và phạm vi chia sẻ** đến **masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn vòng đời**. Discovery metrics không chỉ phục vụ dashboard bảo mật: chúng là tín hiệu để **ngăn dữ liệu nhạy cảm đi vào nơi không cần và kiểm tra hiệu quả của chính sách theo thời gian**.

**Nguyên tắc đầu tiên:** tỷ lệ phát hiện thấp **không tự chứng minh hệ thống có ít dữ liệu nhạy cảm**. Nó có thể nghĩa là dữ liệu đã được dọn đúng, catalog ổn định, scanner thiếu coverage, rule lỗi, metadata không đọc được hoặc inventory bỏ sót nhiều nguồn. Phải đọc discovery rate cùng **coverage, freshness, validation quality, unknowns, risk severity và remediation outcomes**.

### Kết quả học tập

Sau bài này, người học có thể:

1. Định nghĩa **sensitive asset**, **candidate finding**, **verified finding**, **newly discovered asset** và **in-scope eligible scan**.
2. Tính chính xác **sensitive data discovery rate** với tử số, mẫu số, khóa dedup và time window công khai.
3. Phân biệt **discovery rate, sensitive prevalence, precision, recall, coverage, freshness, risk-weighted findings và remediation rate**.
4. Xây **data inventory/taxonomy** cho PII, financial, identity, credentials, confidential business data và derived linkable data.
5. Giải thích ảnh hưởng của **sampling, classifiers, OCR, regex, encrypted assets, schema drift, false positives/negatives**.
6. Tránh **đếm trùng findings**, che dữ liệu UNKNOWN hoặc biến mức độ phát hiện thành KPI thi đua sai.
7. Thiết kế giám sát đa nguồn **DB, APIs, files, logs, streams, backups, AI/RAG, CI/test và SaaS**.
8. Xây **policy-as-code, SQL, pseudocode và audit evidence** để tính metrics có thể đọc lại/kiểm chứng.
9. Thiết kế **dashboard và cảnh báo** có context về nhạy cảm, nơi lưu, owner, purpose và lifecycle.
10. Nối metrics với **classification, minimization, masking, retention, deletion và access control**.
11. Tạo bộ **negative/positive tests**, phân tích edge cases và đề xuất rollout giảm shadow workflows.
12. Giải quyết case study và bài tập thực hành bằng giả định được khai báo rõ ràng.

## 2. Đơn vị đếm: asset, record, field, object, copy hay finding?

Một lỗi lớn là cộng **số fields match regex** với **số files** rồi gọi chung là discovery rate. Cần chọn rõ **canonical counting unit**.

| Đơn vị | Ví dụ | Ý nghĩa | Rủi ro diễn giải |
| --- | --- | --- | --- |
| **Data asset** | Một bảng SQL, collection, bucket prefix hoặc dataset có owner | Nơi cần quản trị | Một bảng có thể chứa tỷ record |
| **Field/column** | email, phone, identity_document_ref | Độ phủ schema classification | Không biết dữ liệu thật xuất hiện bao nhiêu |
| **Record/row** | Một customer profile | Mật độ bản ghi nhạy cảm | Khó/không được phép scan toàn bộ |
| **Object/file** | PDF, CSV, image hoặc blob | Copy cụ thể cần lifecycle | File size và content đa dạng |
| **Event/message** | Kafka order event | Data movement trong stream | Retry tạo duplicates |
| **Copy instance** | Snapshot, DLQ, search document, vector chunk | Exposure/retention | Một source sinh nhiều copies |
| **Finding** | Một match pattern theo detector | Tín hiệu phát hiện | Dễ trùng và false positive |
| **Canonical subject** | Một khách hàng/người học | Rights/impact | Chủ thể có nhiều records; privacy risks |
| **Scanner execution** | Một lần chạy scan trên asset | Vận hành scanner | Re-scan không có nghĩa asset mới |

### 2.1. Định nghĩa mặc định của bài

Ở **KPI chính**, đơn vị là **unique canonical data asset có scope rõ** được kiểm tra thành công một lần trong kỳ. Với **copy-level dashboard**, dùng KPI riêng là **unique discovered sensitive copy instances**. Không cộng 2 tỷ lệ này trực tiếp.

### 2.2. Canonical identity phải ổn định

Ví dụ key có thể dựa **trusted tenant/project + store/account + asset identifier + dataset lineage/version** theo policy, không lấy **tên file hiển thị** có thể đổi hoặc raw customer email. Nếu một file được rename, KPI phải quyết định đó là **same asset moved** hay **new copy** dựa provenance, không tự tăng số phát hiện mới.

### 2.3. Copy khác finding

Một PDF có 25 email matches và một ID scan: có thể tính **1 sensitive file**, **26 candidate matches**, **2 field categories**, **1 source-to-copy artifact**. Đếm “26 sensitive assets” là sai. Những metrics bổ sung có ích nhưng cần label khác.

### 2.4. Asset definition phải đáp ứng điều hành

Một bucket đa dự án không nên coi là một asset duy nhất nếu có hàng nghìn datasets với owner/purpose/retention khác nhau. Ngược lại mỗi object version không cần là asset mới trong KPI business catalog, nhưng nên được ghi là **copy instance** để đánh giá retention/deletion.

## 3. Phân loại những dữ liệu nào là nhạy cảm?

**Sensitive data** trong doanh nghiệp có thể rộng hơn chỉ **PII**. Mỗi tổ chức xác định taxonomy theo luật, hợp đồng, IP, security risk và data usage context.

| Category | Ví dụ | Lý do cần discovery |
| --- | --- | --- |
| Personal identifiers/contact | Email, phone, address, full name kèm context | Privacy/linkability |
| Government/identity evidence | Identity number, passport/scan, verified ID | Identity misuse |
| Financial/payment | Account details, card-related data, invoices | Regulated, loss/fraud |
| Authentication secrets | API key, refresh token, password/private key | Credential compromise |
| Health/special-category | Diagnoses, disability data theo ngữ cảnh | High sensitivity |
| Employee/HR | Salary, performance, disciplinary records | Confidentiality/privacy |
| Customer support free text | Chat logs, screenshots, attachments | Hidden PII/secrets |
| Business confidential | Source code, formulas, commercial terms | IP/business risks |
| Operational metadata | Device IDs, URL paths, correlation IDs | Có thể linkable |
| Pseudonymous identifiers | Hashed email, tokenized customer ref | Re-identification |
| AI-derived | Embeddings, model summaries, tool context | Source linkage/inference |
| Audit/forensics | Security incident artifacts, access logs | Sensitive purpose/retention |
| Unknown/unscannable | Encrypted archives, unsupported media | Chưa đủ chứng cứ sạch |

### 3.1. Nhãn khác category

Một taxonomy minh họa gồm **PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED, UNKNOWN**. **Category** giải thích dữ liệu thuộc loại nào; **label** thể hiện mức bảo vệ theo chính sách. Một dataset có thể có nhiều categories, effective label thường phụ thuộc **category, context, access, aggregation và combination risk**.

### 3.2. Match không đồng nghĩa category verified

Regex nhận dạng chuỗi 10 chữ số không tự xác minh đó là identity number thật. Cần **context, format/validation phù hợp, data source, schema metadata, sampled review có quyền**. Không để raw match value được paste vào dashboard hoặc báo cáo phổ biến.

### 3.3. False-negative khó thấy hơn false-positive

Nếu classifier không phát hiện ảnh passport do OCR fail, KPI discovery có thể giảm trong khi risk không giảm. Vì vậy cần **quality benchmarks** và **UNKNOWN/unscannable coverage**, không chỉ dựa detections.

### 3.4. Label của derivatives

Embeddings, masked IDs và exports có thể vẫn sensitive khi còn khả năng tái định danh hoặc liên kết tới source. Scanner phải có **lineage/context-aware rules**, không xem mọi output đã transform là PUBLIC.

## 4. Định nghĩa toán học của các chỉ số cốt lõi

Ký hiệu trong một cửa sổ quan sát **W** và scope **S**:

- **U** = số unique assets đủ điều kiện đã được inventory trong scope tại thời điểm đánh giá; bao gồm cả những assets chưa quét hoặc đang UNKNOWN.
- **E** = số unique assets thuộc U được scanner **kiểm tra thành công** theo tiêu chuẩn phù hợp (supported method, authorized access, freshness và evaluation status đầy đủ) trong W.
- **C** = số unique assets có ít nhất một **candidate sensitive finding**.
- **V** = số unique assets được **xác minh có dữ liệu nhạy cảm** trong E.
- **N** = số unique assets thuộc V lần đầu được catalog xác nhận sensitive trong W (new-to-catalog); không tính asset đã confirmed từ trước chỉ vì re-scan.
- **F** = số assets attempted nhưng scan thất bại, thiếu quyền hoặc không thể kiểm nội dung.
- **I** = assets chưa được attempted trong W hoặc đang chờ đến lượt.
- **T** = số individual candidate **findings** được đưa vào validation và **TP** = số findings được xác nhận true positive; các findings còn pending không được tự tính false.
- **B** = tổng verified sensitive findings trên **benchmark ground-truth** độc lập, **D** = số benchmark positives scanner bắt đúng.

Trong ví dụ với các nhóm U, E, F, I không chồng nhau: **U = E + F + I**, nhưng trong thực tế một asset có nhiều attempts; chỉ phân loại theo **final effective state** cho kỳ đánh giá để tránh double counting.

### 4.1. Tỷ lệ phát hiện mới — định nghĩa chính

\[
\operatorname{SDDR}_{new}(W,S)=\frac{N}{E}\times100\%.
\]

Đọc là: **Trong 100 unique assets đủ điều kiện đã được kiểm tra thành công kỳ này, có bao nhiêu asset lần đầu được xác nhận chứa dữ liệu nhạy cảm?** Nếu E bằng 0, chỉ số là **N/A**, không là 0%.

### 4.2. Tỷ lệ hiện diện nhạy cảm trong phạm vi đã quét

\[
\operatorname{VerifiedSensitivePrevalence}=\frac{V}{E}\times100\%.
\]

Đây là **prevalence trong tập inspected**, không ước tính tỷ lệ toàn hệ thống khi sampling/scanner access bị thiên lệch. V gồm **đã biết trước và mới phát hiện**, không chỉ N.

### 4.3. Scan coverage

\[
\operatorname{ScanCoverage}=\frac{E}{U}\times100\%.
\]

Nên có **freshness-conditioned coverage** và báo F/I/UNKNOWN. Tỷ lệ 100% trong chỉ các nguồn có connector không chứng minh coverage của các nguồn chưa inventory.

### 4.4. Candidate yield và validation precision

\[
\operatorname{CandidateAssetYield}=\frac{C}{E}\times100\%;
\qquad
\operatorname{FindingPrecision}=\frac{TP}{T_{reviewed}}\times100\%.
\]

Ở đây precision đo trên **candidate findings đã được review**, không tự là precision toàn pipeline nếu validation chỉ kiểm mẫu thuận lợi. Nếu pending cases nhiều, báo riêng **review coverage và selection bias**.

### 4.5. Recall trên benchmark

\[
\operatorname{BenchmarkRecall}=\frac{D}{B}\times100\%.
\]

Ground truth cần gồm cả **missed positives** (ví dụ PDFs/OCR/nested JSON/coded secrets), không lấy chính output của scanner làm chuẩn. Recall đo đúng **benchmark/strata đã kiểm**, không tuyên bố tỷ lệ phát hiện mọi dữ liệu nhạy cảm thật trong production.

### 4.6. Discovery velocity

\[
\operatorname{DiscoveryVelocity}=\frac{N}{\text{số ngày quan sát trong }W}.
\]

Chỉ số tính **assets mới xác nhận/ngày** giúp theo dõi workload, nhưng dễ bị ảnh hưởng scan cadence, onboarding data sources và thay đổi taxonomy.

## 5. Ví dụ tính có mẫu số trung thực

Giả sử trong một tuần, tổ chức có **1.200 unique in-scope assets** được inventory:

| Tình trạng quan sát | Số assets |
| --- | ---: |
| Kiểm thành công với visibility được chấp nhận (**E**) | 900 |
| Scan thất bại/không đọc được/thiếu quyền (**F**) | 120 |
| Chưa được scan trong kỳ (**I**) | 180 |
| **Tổng in-scope inventoried (U)** | **1.200** |

Trong **900** assets kiểm thành công: có **240** assets bị gắn candidate sensitive; sau validation, **180** thực sự sensitive (**V**), trong đó **36** lần đầu được catalog xác minh (**N**), còn **144** đã known sensitive; **60** candidates là false positives trong ví dụ này (giả định tất cả 240 đã review). Các trường hợp true positives từ các nguồn không phát hiện được **không biết chỉ nhờ bộ số này**.

### 5.1. Kết quả

| KPI | Tính toán | Giá trị |
| --- | --- | ---: |
| **New verified sensitive discovery rate** | 36 / 900 | **4,0%** |
| Verified sensitive prevalence trong scanned assets | 180 / 900 | **20,0%** |
| Candidate asset yield | 240 / 900 | **26,7%** |
| Asset-level candidate precision trên mẫu reviewed toàn bộ | 180 / 240 | **75,0%** |
| Successful scan coverage | 900 / 1.200 | **75,0%** |
| Failed/unscannable share | 120 / 1.200 | **10,0%** |
| Unattempted share | 180 / 1.200 | **15,0%** |
| Discovery velocity (7 ngày) | 36 / 7 | **≈ 5,14 assets/ngày** |

**Chú ý:** 180/240 là **precision asset-level candidate** với giả định tất cả candidates được review và không có ambiguity. Nó không phải finding-level precision nếu mỗi asset có nhiều matches. Không được tự gọi 4,0% là “chỉ 4% dữ liệu nhạy cảm trong công ty”, vì mẫu số chỉ là **900 scanned assets** và numerator chỉ **new-to-catalog**.

### 5.2. Recall không thể suy từ 240 candidates

Nếu một **benchmark độc lập** gồm 100 verified sensitive fixtures đại diện nhiều formats và scanner phát hiện 85, benchmark recall = **85%** trong benchmark đó. Không có nghĩa 15% assets production bị bỏ sót hay recall thật bằng 85% nếu test set không đại diện.

### 5.3. Khi 300 assets chưa quan sát

**F+I = 300** phải hiện trên dashboard. Không tính 36/1.200 thành “discovery rate chính” nếu metric được định nghĩa trên **successfully inspected**; cũng không bỏ 300 assets khỏi **coverage KPI và risk review**. Có thể bổ sung **new verified assets / all inventoried** (36/1.200 = 3%) nhưng **đặt tên khác** như inventory-normalized discovery, không thay thế chỉ số chuẩn.

### 5.4. Tại sao discovery rate có thể giảm khi hệ thống tốt hơn?

Sau khi catalog mature, số **new-to-catalog** có thể ít đi dù scanner hoạt động tốt; đồng thời remediation làm giảm dữ liệu sensitive thật trong logs/dev files. Muốn hiểu xu hướng, xem **newly onboarded assets, rescan share, coverage/freshness, benchmark recall, findings validated và remediation** cùng nhau.

## 6. “Discovery” khác “exposure” và “violation”

Một finding sensitive không tự là vi phạm; có dữ liệu nhạy cảm ở đúng vị trí, với purpose/retention/access được phép là điều bình thường. Discovery là **nhận diện dữ liệu**, không là phán xét tính hợp pháp.

| State | Ý nghĩa | Hành động |
| --- | --- | --- |
| DISCOVERY_CANDIDATE | Detector thấy dấu hiệu | Validate/context |
| VERIFIED_SENSITIVE | Có category/label/source evidence | Register/controls |
| NEW_TO_CATALOG | Lần đầu verified trong catalog | Tính N kỳ |
| KNOWN_SENSITIVE | Đã verified từ trước | Không tính N lại |
| POLICY_ALLOWED | Asset có purpose/access/retention phù hợp | Monitor |
| MISPLACED_OR_OVERSHARED | Dữ liệu nhạy ở nơi không được phép | Remediate/incident review |
| EXCESS_RETENTION | Vượt approved schedule/hold rules | Restrict/dispose review |
| UNKNOWN_OR_UNSCANNABLE | Không đủ chứng cứ | Quarantine/review/coverage |
| FALSE_POSITIVE | Review không xác nhận sensitive | Tune detector, keep safe evidence |
| DISPOSED_VERIFIED_IN_SCOPE | Bản sao được xử lý có readback | Track remaining copies |

### 6.1. Không đặt mục tiêu “discovery rate phải bằng 0”

Nếu mục tiêu là giảm số detections, team có thể **tắt scanners, bỏ scope, rename fields hoặc quét ít hơn**. Nên quản trị **coverage, validation, risk reduction, minimization và unresolved findings**, không thưởng cho việc ít nhìn thấy dữ liệu.

### 6.2. Risk finding cần thêm điều kiện

Một customer email trong CRM có thể đúng purpose; email đó trong CI log, AI public prompt, export bucket hoặc developer screenshot có thể không đúng. Risk = **category × location/access × purpose × retention × recipient × controls**, không chỉ pattern match.

### 6.3. Mục đích của discovery là hành động có kiểm soát

Dùng findings để **register owner, label, approve source data handling, giảm fields, chặn new exports, mask logs, dọn copies và kiểm deletion/retention**. Dashboard không phải đích cuối.

## 7. Scope và sample frame: mẫu số đến từ đâu?

Trước khi tính E/U, cần **quy tắc về asset population**. Tập “có connector” thường khác tập **thực sự tồn tại trong hạ tầng và dịch vụ của doanh nghiệp**.

### 7.1. Các tầng scope

1. **Enterprise known estate:** databases, buckets, repos, brokers, SaaS, CI, AI, logs đã biết.
2. **In-scope monitored asset types:** theo agreed governance/purpose/law.
3. **Eligible asset population U:** unique assets có thể/muốn kiểm trong kỳ theo định nghĩa, gồm unsupported nếu thuộc scope.
4. **Attempted assets:** scanner được lên lịch/gọi.
5. **Successfully inspected E:** scan đủ method, permission, freshness/coverage threshold.
6. **Reviewed candidates:** được validation phù hợp.
7. **Confirmed sensitive:** có evidence mức độ tin cậy được chấp nhận.

### 7.2. Unknown outside inventory phải được thừa nhận

Không thể lấy mẫu số của **toàn bộ tài sản chưa được biết**. Khi cloud discovery tìm thêm 300 buckets/collections trước đó không có trong registry, U cần **được cập nhật và versioned**, đồng thời báo **inventory completeness confidence**. Không tự claim 100% enterprise coverage từ số assets duy nhất một connector biết.

### 7.3. Eligible không nghĩa “scanner đọc được”

Nếu object được mã hóa, file format không hỗ trợ hoặc permissions thiếu, asset vẫn thuộc in-scope U khi theo policy phải kiểm. Nó vào **F/UNKNOWN**, không được lặng lẽ gạt khỏi mẫu số chỉ để tăng ScanCoverage.

### 7.4. Scope thay đổi theo thời gian

Mở thêm cloud provider, SaaS, new AI knowledge base hoặc log archive có thể làm U tăng, discovery rate và coverage biến động. Dashboard ghi **scope version, onboarding events, source count, asset class mix và method change** để không so hai tuần không đồng nhất.

## 8. Khử trùng lặp và “newly discovered” có provenance

Một sensitive customer record có thể đi qua **source DB → Kafka → DLQ → search → BI → AI index → backup**. Cách đếm cần phản ánh cả **distinct source asset** và **distinct risky copies**, không biến một subject thành bảy “new users”.

### 8.1. Hai khóa định danh cần thiết

- **Canonical source asset ref:** định danh nguồn nghiệp vụ/dataset đã biết.
- **Copy instance ref:** định danh bản sao cụ thể theo store, recipient, location, version, owner.

Một record có source đã known, nhưng **copy ở unapproved DLQ** mới được phát hiện: **new sensitive copy discovery**, không là **new source asset discovery**.

### 8.2. New-to-catalog cần đối chiếu thời điểm

Asset “new” khi **không có verified sensitive state trong catalog trước đầu kỳ** và được verified trong kỳ; không phải mỗi lần scanner chạy lại báo positive. Với assets đã known nhưng **category mới** (ví dụ thêm identity_document), đo **new category discovery** riêng.

### 8.3. Rename/move/version

Nếu asset đổi folder/name nhưng lineage và identity còn, phải quản trị theo **asset move** hoặc **new copy** tùy semantics. Versioned object có thể là copy instance mới để kiểm lifecycle, nhưng không tự là new business dataset. Ghi **resolution strategy** và confidence.

### 8.4. Multiple detectors

Regex, ML, schema classifier và OCR cùng phát hiện một field không tạo bốn verified sensitive assets. Dùng **finding groups/normalized category and asset refs**; giữ detector-level matches để phân tích quality nhưng không nhân tử số.

## 9. Cửa sổ thời gian: event time, scan time và validation time

Discovery có nhiều thời điểm: asset created, scanner observed, candidate emitted, reviewer confirmed, catalog updated, ticket opened và remediation completed. Chọn clock sai có thể làm “discovery tuần này” biến động khi backlog được duyệt sau.

### 9.1. Metric ghi theo thời điểm nào?

Trong bài, **new discovery** được ghi vào kỳ **first verified at** theo UTC, với **as-of cutoff** và revision rules rõ. Các candidates chờ review không được tính verified trong kỳ trước chỉ để làm đẹp số.

### 9.2. Late arriving validation

Nếu scan tuần 1 nhưng verified tuần 2, metric tuần 2 tăng. Một dashboard khác có thể restate tuần 1 theo event-time; cần chọn **một convention versioned** và hiển thị validation lag. Không trộn hai conventions trong cùng chart.

### 9.3. Scan cadence bias

Một service scan hàng giờ sẽ phát hiện nhanh hơn service scan hàng tháng. Khi so business units, normalizing theo **E scanned unique assets** chưa loại toàn bộ bias về source onboarding và review delays. Cần thêm **coverage, time-to-detect và stratification**.

### 9.4. Freshness

Một asset từng scan thành công năm ngoái không tự được tính E cho tháng này nếu policy yêu cầu current scan. Cần **freshness window theo risk/category/asset type**, và ghi pending/stale separately.

## 10. Hệ thống discovery nhiều lớp

Không có một detector nhìn mọi dữ liệu. Kiến trúc discovery cần kết hợp **schema metadata, content inspection có quyền, classification labels, behavior/network events và lineage**.

~~~mermaid
flowchart TD
    ESTATE[Assets: DB, files, logs, queue, AI, SaaS, backups] --> INV[Trusted inventory and scope registry]
    INV --> PLAN[Scan plan: methods, permissions, freshness]
    PLAN --> SCHEMA[Schema, catalog, labels]
    PLAN --> CONTENT[Scoped regex, ML, OCR, format inspection]
    PLAN --> EVENTS[Data-flow/access/copy events]
    SCHEMA --> NORM[Normalize candidates per asset/category]
    CONTENT --> NORM
    EVENTS --> NORM
    NORM --> VALIDATE[Automated validation and human review]
    VALIDATE -->|Verified| CATALOG[Versioned sensitive data catalog]
    VALIDATE -->|False| TUNE[Detector tuning]
    VALIDATE -->|Unknown| UNKNOWN[Coverage and uncertainty ledger]
    CATALOG --> METRIC[SDDR new, prevalence, coverage and quality]
    UNKNOWN --> METRIC
    METRIC --> ACTION[Owner: label, minimize, mask, restrict or dispose]
    ACTION --> VERIFY[Observed remediation and source-copy reconciliation]
~~~

### 10.1. Schema inspection

DB column names, OpenAPI/JSON Schema, Protobuf and event contracts có thể gợi ý category nhưng **không xác nhận mọi row value**. Dùng category annotations có provenance, schema evolution checks và validation khi category mới.

### 10.2. Content inspection

Regex cho contact/secret shapes, format validators, ML entity extraction và OCR giúp phát hiện unstructured data. Cần **scoped sampling, permissions, no raw payload telemetry, low-risk execution**; không scan toàn bộ dữ liệu cá nhân rồi sao chép về monitoring lake tùy tiện.

### 10.3. Flow inspection

API gateway, broker events, DLP egress và SaaS share changes giúp phát hiện **dữ liệu nhạy đi vào nơi mới** dù source đã classified. Policy phải map **verified destination, purpose, recipient và copied field classes**, không chỉ file content.

## 11. Các nguồn dữ liệu cần đo và giới hạn của chúng

| Nguồn | Discovery method | Blind spot/điều cần nhớ |
| --- | --- | --- |
| Relational DB | Schema + safe sampling + owner labels | JSON, binary, RLS, views |
| NoSQL | Document paths, typed inference | Schema drift, nested arrays |
| Object storage | Inventory + file metadata + restricted content/OCR | Noncurrent versions, encrypted archives |
| Data lake/warehouse | Table partitions, metadata, samples | Historical copies, long-tail files |
| Kafka/broker | Schema registry + sampled payload/headers | DLQ, retries, compacted history |
| Logs/SIEM | Structured event schema + safe pattern checks | Collector pre-redaction copies |
| Search index | Mappings/doc metadata | Stale/derived source copies |
| Redis/cache | Key schema + selected safe inspection | Short TTL and volatile keys |
| API exports | Contract fields, egress events | Direct SDK/service bypass |
| Git/CI | Secret/fixture scanning | Git history, LFS, artifacts |
| Developer endpoints | Approved managed workspace scanning | BYOD, local history, sync |
| SaaS/CRM | Connector metadata, provider attestations | Effective tenant/subprocessors |
| AI/RAG | Prompt/tool schema, vector metadata/source lineage | Provider logs, memorization, encrypted context |
| Backup/DR | Snapshot inventory, restore-test scope | Historical encrypted copies |
| Images/audio/PDF | OCR/transcription in approved environment | Languages, low quality, unsupported formats |

### 11.1. Asset class đi kèm method

Một scan metadata của S3 bucket chỉ xác minh **bucket exists, region, object classes**, không chứng minh mọi file content đã được inspect. `scan_status=SUCCESS` cần gắn **supported method/inspection depth**, không là boolean thiếu ngữ cảnh.

### 11.2. Không dùng kết quả OCR như ground truth

OCR có false negatives/positives, đặc biệt ảnh mờ, ngôn ngữ có dấu, watermark và rotated pages. Đánh dấu **confidence, supported language, inspection failure** và review sampling theo rủi ro.

### 11.3. Scan không được làm lộ dữ liệu

DLP detector có thể vô tình ghi **matched token/raw PII** vào log để phục vụ debug. Ghi **match class, count bucket, safe asset ref, rule version**; raw excerpts nếu thực sự cần chỉ ở restricted evidence store theo purpose/retention.

## 12. Data lineage, purpose và label propagation

Discovery rate chỉ hữu ích nếu findings nối được với **owner và khả năng xử lý**. Một file chứa PII không owner không thể biết liệu cần giữ, xóa, mask hay hạn quyền.

### 12.1. Field-to-copy lineage

Một field email được ghi từ form có thể đi vào **DB, search, support event, message key, SIEM URL, data warehouse, AI prompt và backup**. Discovery nên tạo **edge source → copy, parent version, recipient, category, purpose** trong inventory.

### 12.2. Category propagation không là phép suy vĩnh viễn

Một derived aggregate có thể ít nhạy hơn source nếu được xử lý phù hợp; một log full entity có thể giữ nguyên rủi ro. Category của derivative cần **verified transformations, re-identification review, context**; không tự hạ label vì file tên summary.

### 12.3. Source-of-truth labels

Client-supplied `classification=PUBLIC` không đủ. Dùng trusted data catalog, approved labeling owner, validated schema/version và classification evidence. Phát hiện mismatch giữa actual content và declared label là **misclassification finding** riêng.

### 12.4. Sensitive data discovery là đầu vào của minimization

Khi phát hiện customer phone trong **ShipmentStatusChanged** event, câu hỏi tiếp là: recipient có cần phone không, user có authorize purpose không, field có thể bỏ/tokenize không, message copy retention thế nào? KPI phải nối tới **business remediation**, không chỉ “số PII tìm được”.

## 13. Asset scope, loại trừ và trạng thái UNKNOWN

Một chương trình đo cần định nghĩa rõ **exclusions được phê duyệt** và **gaps chưa được kiểm**, vì hai nhóm không giống nhau.

### 13.1. Exclusion có căn cứ

Một public website asset có thể nằm ngoài **sensitive discovery scan** nếu theo policy không chứa user data và đã được xác minh. Exclusion cần **owner, rationale, scope version, reevaluation trigger và evidence**. Không cho phép team tự exclude các folders scanner thấy quá nhiều PII.

### 13.2. UNKNOWN không phải excluded

File encrypted không kiểm được, unknown media, provider connector mất quyền hoặc offline endpoint vẫn in-scope nhưng **unobserved/unsupported**. Báo **UNKNOWN/FAILED**, assign owner và review deadline; không tính vào E thành công và không loại khỏi U.

### 13.3. Missing owner không làm asset sạch

Một bucket không owner có thể chứa personal data; root-cause có thể là shadow SaaS hoặc legacy exports. Inventory/reconciliation cần đánh dấu **unowned asset at-risk** và tìm source/purpose/recipient trước remediation.

### 13.4. Quarantine trước khi inspect

Một unknown unstructured file có rủi ro phải được inspect trong **approved isolated environment** nếu cần, không download về laptop hoặc gửi tool web bên ngoài chỉ vì classifier chính không đọc được.

## 14. Precision, recall và hiệu chuẩn chất lượng detector

Một scanner có thể báo nhiều findings nhưng phần lớn sai, hoặc báo ít findings vì bỏ sót dữ liệu thật. **Discovery rate không được xem một mình**; cần các metrics về chất lượng phát hiện.

### 14.1. Confusion matrix trên benchmark độc lập

| Ground truth / scanner | Predicted sensitive | Predicted not sensitive |
| --- | ---: | ---: |
| **Actually sensitive** | TP — true positives | FN — false negatives |
| **Actually non-sensitive** | FP — false positives | TN — true negatives |

Từ bảng này:

- **Precision = TP/(TP+FP):** tỷ lệ predictions sensitive là đúng trong tập đã gán nhãn ground truth.
- **Recall = TP/(TP+FN):** trong tổng các assets sensitive đã biết ở benchmark, scanner phát hiện bao nhiêu.
- **Specificity = TN/(TN+FP):** tỷ lệ non-sensitive không bị gắn nhầm.
- **F1 = 2×Precision×Recall/(Precision+Recall):** một cân bằng minh họa, không thay đánh giá cost của missed RESTRICTED findings.

Chỉ số cần **N/A khi mẫu số 0**. Với dữ liệu nhiều categories và matches per asset, định nghĩa confusion matrix theo **asset-level, field-level hoặc finding-level** trước.

### 14.2. Precision của tập review không tự là precision toàn bộ

Nếu reviewer chỉ kiểm các candidates có confidence cao, 95% precision của nhóm đó không áp cho low-confidence candidates chưa được review. Để ước tính pipeline-wide precision, cần **stratified sampling, selection weighting và confidence interval** khi phù hợp.

### 14.3. Recall từ test fixtures có giới hạn

Benchmark chứa mẫu email và credit-card shapes có thể cho recall cao nhưng bỏ qua **rare Vietnamese names, unstructured support notes, obfuscated tokens, OCR PDFs, image text, nested JSON, compressed archives, multi-language or encrypted files**. Nên quản lý **versioned test suite + production-safe adjudicated samples**, với hạn quyền rõ ràng.

### 14.4. Khi nào ưu tiên recall?

Với **valid authentication secrets hoặc identity documents ở nơi không được phép**, missed positive có thể có impact lớn; có thể chọn rule/threshold ưu tiên recall và bắt người review thêm false positives. Không đặt một threshold chung cho mọi label/category.

### 14.5. Quality drift

Một model version mới, schema field rename, localization thay đổi hoặc source API format thay đổi có thể làm precision/recall giảm. Ghi **detector version, category, source, language, confidence bin và calibration result**, không chỉ tổng số findings hàng tháng.

## 15. Kiểm soát chất lượng ground truth

“Verified” phải có tiêu chuẩn, không chỉ là click **Confirm** của một reviewer.

### 15.1. Bằng chứng có thể xác nhận

- **Trusted schema/owner classification** với metadata rõ ràng, đã được validation.
- **Secure content evidence** được reviewer có quyền xem tại nơi lưu restricted, không xuất raw values ra báo cáo.
- **Format-aware validation** của category, với handling cho edge cases.
- **Approved lineage** từ source đã classified, khi transformation giữ effective category.
- **Review decision** với actor/role, category, reason code, timestamp, policy/detector version.
- **Disagreement resolution** hoặc sampling second-review với findings có risk cao.

### 15.2. Không dựa raw string vào evidence store

Một quyết định “contains valid API key” không bắt buộc ghi nguyên secret. Lưu **safe asset ref, secret detector class, confirmation reason, key owner status, incident ref nếu cần**, với access và retention của evidence. Nếu pattern cần manual inspection, làm ở **restricted review tool**.

### 15.3. Đánh giá lại khi source thay đổi

Một cột trước là fake phone test data có thể về sau chứa real phone, hoặc một field notes có content mới. Verification state phải gắn **asset/source version, observation window**, không là lời khẳng định vĩnh viễn rằng dữ liệu không nhạy.

### 15.4. Nhãn phản biện và disagreement

Với ambiguous cases, không ép mọi reviewers cùng một label vì KPI. Ghi **PENDING_ADJUDICATION/UNKNOWN**, escalation theo policy và review calibration, không tự chuyển thành true negative khi deadline tới.

## 16. Sampling, census và độ lệch chọn mẫu

Khi số assets/records lớn, tổ chức có thể scan **metadata toàn bộ** nhưng content sampling. Việc này tạo ra **độ không chắc chắn** phải được báo riêng.

### 16.1. Tách “asset inspected” với “content exhaustively scanned”

Một DB table được kiểm schema và mẫu 1.000/100 triệu rows là **sampled**, không phải exhaustively inspected. Nếu scan contract chỉ yêu cầu schema/sample để xếp loại, E có thể tính là inspected theo **method-specific policy**, nhưng phải ghi **inspection depth, sampling fraction và blind spots**. Không viết “all records scanned”.

### 16.2. Random sampling không luôn đại diện

Rows mới/hot partitions có thể chứa category khác lịch sử; free text có rare secrets; DLQ ít messages nhưng toàn bộ sensitive. Dùng **stratified sampling theo source, tenant, field type, time partition, language, data-owner, new schema, severity**, và **targeted high-risk inspections**.

### 16.3. Selection probability

Khi cần ngoại suy prevalence, sample phải có **inclusion probabilities** đủ rõ; không tính 20 sensitive assets từ top-risk 100 rồi kết luận toàn estate tỷ lệ 20%. Báo **observed prevalence by stratum** hoặc model assumptions/confidence bands.

### 16.4. Changes in sample frame

Sau khi onboarding một source rất nhạy, discovery spike có thể do **new coverage**, không phải business vừa tạo thêm PII. Đánh dấu **new scope vs same-scope recurring scans**, hỗ trợ so cohort không đổi.

### 16.5. Sampling và quyền riêng tư

Content inspection trên records thật phải theo **purpose/need-to-know**, minimal excerpts, restricted executors, no raw scanner logs. Có thể dùng **synthetic fixtures** để test classifier quality, còn review production samples chỉ khi có approval.

## 17. Detector design: regex, ML, context, OCR và structured rules

Một detector nên xuất **candidate category, source ref, field/path class, confidence, method/version và safe reason**, không cần luôn trả raw matched value vào kết quả.

### 17.1. Regex/format validators

Regex tốt để phát hiện **email-like strings, token patterns, account formats, identifiers có checksum**. Nhưng có false positives với fake test data, random IDs và false negatives với encoding, whitespace, Unicode obfuscation. Kết hợp **validations và context labels**.

### 17.2. Entity recognition và ML

NER/ML có thể phát hiện **person names, addresses, health-related text, financial phrases** với context. Đánh giá **model language coverage, threshold, confidence calibration, data processing location/retention và model version drift**.

### 17.3. OCR/unstructured media

Ảnh, scans, PDFs, audio transcriptions và office docs có nhiều payload layers. Một PDF scan cần **render/OCR, embedded metadata/attachments và file format inspection** theo quyền. “OCR no match” không là clean nếu image decode fail hoặc file bị password-protected.

### 17.4. Source/schema-aware discovery

Tên cột `student_id`, `case_notes`, `token_value` và data contract annotations giúp contextual classification. Với nested JSON/Avro/Protobuf/GraphQL, kiểm **unknown fields, maps, oneof, headers, tracing baggage và schema evolution**, không chỉ top-level fields.

### 17.5. Semantic/relationship-based findings

Một field `risk_flag` hoặc `health_eligibility` có thể nhạy theo inference dù không match regex. Khi đó **data owner review, semantic category registry, downstream purpose and relationship** quan trọng hơn pattern frequency.

## 18. Monitoring scan pipeline và evidence states

Để tính đúng, pipeline cần phân biệt **scan attempt, scan success, finding candidate, validation, catalog write và remediation**.

~~~mermaid
stateDiagram-v2
    [*] --> INVENTORIED
    INVENTORIED --> ELIGIBLE: scope and policy verified
    INVENTORIED --> UNKNOWN: no owner/source
    ELIGIBLE --> SCHEDULED
    SCHEDULED --> ATTEMPTED
    ATTEMPTED --> INSPECTED: supported method and fresh observation
    ATTEMPTED --> FAILED: auth/timeout/unsupported
    FAILED --> UNKNOWN: visibility gap
    INSPECTED --> NO_CANDIDATE
    INSPECTED --> CANDIDATE
    CANDIDATE --> VALIDATED_SENSITIVE: evidence confirmed
    CANDIDATE --> FALSE_POSITIVE: reviewed and rejected
    CANDIDATE --> PENDING: validation outstanding
    VALIDATED_SENSITIVE --> NEW_TO_CATALOG: no prior verified state
    VALIDATED_SENSITIVE --> KNOWN_SENSITIVE: prior verified
    NEW_TO_CATALOG --> REGISTERED
    KNOWN_SENSITIVE --> REGISTERED
    REGISTERED --> CONTROL_REVIEW
    CONTROL_REVIEW --> REMEDIATED_VERIFIED: scoped action and readback
    CONTROL_REVIEW --> PRESERVED_AUTHORIZED: policy permits
    CONTROL_REVIEW --> UNKNOWN: missing recipient evidence
~~~

### 18.1. Scan success cần contract

Scanner phải chứng minh **method and target supported, correct tenant, authorized access, inspection depth and complete result receipt**, không chỉ job HTTP 200. Nếu 100/100 API endpoints trả success nhưng connector chỉ list metadata và không inspect content, ghi **metadata-only**.

### 18.2. Re-scan phải idempotent

Một asset có 10 completed scans không được tính là 10 eligible unique assets E. Chọn **latest valid observation trong W** hoặc defined policy window, giữ attempts khác cho scanner reliability metrics.

### 18.3. Validation delay không làm mất candidate

Nếu queue review tồn 10.000 candidates, N thấp không chứng minh scanner yếu; đo **time-to-verify, pending backlog age, validation capacity và source priority**. Không tự tính candidates chưa review thành negative.

### 18.4. Catalog update là transaction riêng

Một finding validated nhưng catalog write fail không được đánh là registered/controlled. Có thể tính riêng **verified-awaiting-catalog** trong work queue; định nghĩa N primary dựa **persisted verified catalog entry** để audit được, với reconciliation retry theo stable idempotency keys.

## 19. Metrics cho database và structured sources

Relational/NoSQL assets có cấu trúc rõ nhưng **fields nhạy cảm bị ẩn trong JSON, binary, join combinations và audit tables**.

### 19.1. Dùng schema và scoped content

- Lấy **catalog/schema metadata**, nullable/type, column-level labels.
- Kiểm **approved sample strategies** theo high-risk fields.
- Phân loại **system-generated IDs** có thể linkable.
- Xác định **multi-tenant joins, RLS permissions, view materialization**.
- Tìm **history/temporal tables, staging schemas, snapshots và exports**.
- Lưu **field category evidence**, không raw SQL rows.

### 19.2. Asset-level vs column-level

Một bảng có 80 cột, 3 cột sensitive: asset-level prevalence là “1 bảng sensitive”, column-level là “3/80 cột sensitive trong bảng đó”. Không so tỷ lệ cột nhạy của một app với tỷ lệ bảng nhạy của app khác như cùng metric.

### 19.3. JSON/BLOB blind spots

Một cột `payload JSONB` chứa `identity_document` ở path sâu có thể không phát hiện nếu scanner chỉ kiểm top-level schema. Báo **nested path inspection coverage** và effective category.

### 19.4. Query access và operational impact

Scan toàn DB trực tiếp có thể gây load, privacy exposure và replica lag. Dùng **read-only metadata, bounded query budgets, sampling, rate limits và owner-approved windows**; không bypass production privacy controls để lấy KPI.

## 20. Logs, telemetry, CI và developer copies

Tỷ lệ phát hiện sensitive trong **nơi không nên có dữ liệu nhạy** thường quan trọng hơn tổng số sensitive DB tables, vì thể hiện rủi ro do copy thừa.

### 20.1. Sensitive-in-log discovery

Kiểm event schema có **raw request body, SQL bind values, session cookies, bearer tokens, email trong URL/metric label**. Không cần đưa toàn log raw về discovery central service: dùng **source-side sampling/redacted signals**, đồng thời audit logging defaults và collector-before-redaction.

### 20.2. Dữ liệu ở CI/repo

Scan **tracked/untracked khi có quyền, Git history/LFS, test fixtures, generated docs, build reports, screenshots, artifact stores**. `.gitignore` chỉ giảm commit mặc định, không bảo vệ file khỏi IDE/backup/AI assistant.

### 20.3. Secrets cần quy trình khác PII

Một API key/refresh token còn active bị tìm thấy trong CI artifact cần **incident/revoke/rotate/access review**, không chỉ tăng discovery KPI. Nếu scanner ghi raw secret vào ticket, chính scanner tạo thêm rủi ro.

### 20.4. Synthetic test fixtures

Một file chứa chuỗi giống số thẻ/số định danh có thể là synthetic marker. Verify **provenance và non-live values**, không tự false-positive mọi fake data hoặc tự cho phép mọi artifact có tên “test” là sạch.

## 21. AI/RAG, SaaS, processors và third-party copies

AI và SaaS có khả năng tạo copies khó kiểm như **prompt traces, tool outputs, vector embeddings, cloud sync versions, support attachments và provider backups**.

### 21.1. AI model input là discovery surface

Một agent query tool trả `CustomerEntity` có cả email, phone, KYC reference, rồi gửi model. Có thể xem đây là **sensitive-in-AI-transfer finding**, dù source DB đã classified từ trước. Với KPI chính, source asset known không tính N mới, nhưng **new destination copy instance** được tính vào copy-discovery.

### 21.2. Embeddings chưa chắc anonymous

Vector và associated chunks có thể liên kết tới source/customer; quy tắc discovery nên dựa **source lineage, linkability, derived category và destination controls**. Một detector regex trên floats không có matches không chứng minh vector store không sensitive.

### 21.3. Vendor observations và provider attestation

External providers có thể chỉ cung cấp **API inventory, contract evidence, audit report, deletion acknowledgment**, không khả năng inspect bytes. Ghi **observed vs provider-attested vs unknown**, không gộp tất cả vào E content-inspected.

### 21.4. Data residency và onward copies

Một SaaS region được chọn không tự kiểm được support access, control-plane logs hoặc cross-region backups. Sensitive discovery của bên thứ ba cần **recipient/account/tenant, categories, jurisdictions, subprocessors và retention**. Legal transfer review là workflow riêng, không suy compliance từ detection.

### 21.5. Không xâm phạm quyền riêng tư khi làm inventory

Scanning SaaS, người dùng/thiết bị, messages và AI logs phải đúng **authorization, contracts, employee/privacy policy và purpose**. Tránh thu dữ liệu cá nhân nguyên bản của nhân viên hoặc khách hàng vào dashboard để đo “số finding”.

## 22. Risk stratification và prioritization

Một sensitive asset được xác minh trong vùng dữ liệu đúng mục đích khác với credential live trong public object. Vì vậy reporting nên có **sensitivity, exposure và remediation** bên cạnh discovery rate.

### 22.1. Một mô hình triage minh họa

Risk signals:
- **Category/effective label**: identity evidence, live secrets, contact, inferred status.
- **Location/purpose**: approved production DB, overbroad CI artifact, ticket screenshot, external model.
- **Access/reachability**: public, cross-tenant, broad internal, task-scoped.
- **Copies/volume**: một file, entire DB dump, repeated events và backups.
- **Lifecycle**: active purpose, expired retention, data subject revocation, legal hold.
- **Confidence**: verified vs candidate/unknown.

Không biến một công thức score tùy chọn thành **kết luận vi phạm pháp luật**, cũng không để số matches (dễ trùng) che category high-risk.

### 22.2. Verified critical findings cần ưu tiên

Một newly discovered valid production secret trong public CI log có thể quan trọng hơn 1.000 email fields trong CRM hợp lệ. Dashboard nên cho **risk-based queue** và incident routing, không chỉ top-source theo match count.

### 22.3. Sampling high risk cần được báo

Nếu team tăng scan các nguồn rủi ro cao, discovery rate có thể tăng dù posture tốt hơn vì tìm được unknown copies. Báo **scan targeting strategy, change in risk mix, new source onboarding** để tránh punish detection.

### 22.4. Mục tiêu cuối là risk reduction

Đo **misplaced sensitive assets remediated, data minimized, secrets revoked, unauthorized shares closed, retention closed** bên cạnh số newly discovered. Discovery nhiều trong giai đoạn đầu là dấu hiệu visibility cải thiện, không nhất thiết rủi ro tăng.

## 23. Policy-as-code cho Sensitive data discovery rate

Ví dụ YAML là **mô hình quản trị và tính chỉ số minh họa**. Không phải cấu hình sẵn dùng cho DLP, AWS Macie, Google Cloud DLP/Sensitive Data Protection, Purview, BigID, database scanner hoặc luật nào. Phải mapping field sang **actual data catalog, scan executors, validation workflows, metrics backend và privacy policies**.

~~~yaml
policy_id: sensitive-data-discovery-rate-v3
policy_version: 3
state: APPROVED_METRIC_CONTRACT
service: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Metrics
topic: Sensitive data discovery rate

scope:
  estate_ref: approved-data-asset-population-v4
  unit_primary: UNIQUE_CANONICAL_DATA_ASSET
  unit_copy_secondary: UNIQUE_COPY_INSTANCE
  scope_version_required: true
  include:
    - relational-and-nosql-datasets
    - object-and-document-repositories
    - api-message-and-event-data-contracts
    - logs-observability-and-analytics-artifacts
    - ci-development-and-approved-endpoint-copies
    - ai-rag-prompt-and-derived-data-stores
    - third-party-processor-and-backup-registries
  exclusions:
    require_owner_approval: true
    require_rationale_and_review_date: true
    cannot_exclude_for_scan_failure: true
  unknown:
    stays_in_inventoried_population: true
    separate_metric_and_owner_required: true

classification:
  labels: [PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED, UNKNOWN]
  categories:
    - personal_contact
    - personal_identifier
    - identity_document
    - financial_record
    - authentication_secret
    - health_or_special_category_contextual
    - confidential_business_data
    - unstructured_personal_content
    - linkable_derived_data
  verified_source: owner-approved-catalog-and-validation-ledger
  client_declared_public_label: NOT_TRUSTED
  encrypted_or_unsupported: UNKNOWN_NOT_CLEAN
  min_validation_evidence: category-and-source-version-confirmed

metric_contracts:
  primary:
    name: newly_verified_sensitive_asset_discovery_rate
    numerator: unique_new_to_catalog_verified_sensitive_assets_in_window
    denominator: unique_eligible_assets_successfully_inspected_in_window
    units: percent
    window: calendar_week_utc
    recorded_at: first_verified_catalog_persisted_at
    zero_denominator: N_A
    dedup_key: canonical_asset_safe_ref
    count_existing_known_sensitive_as_new: false
    include_pending_review: false
    include_unscannable_as_success: false

  prevalence:
    name: verified_sensitive_prevalence_of_inspected_assets
    numerator: unique_inspected_assets_verified_sensitive_in_window
    denominator: unique_successfully_inspected_assets_in_window
    units: percent

  coverage:
    name: successful_scan_coverage
    numerator: unique_eligible_assets_successfully_inspected_in_window
    denominator: all_unique_in_scope_inventoried_eligible_assets
    units: percent
    publish_unknown_and_unattempted: true

  candidate_yield:
    name: candidate_sensitive_asset_yield
    numerator: unique_inspected_assets_with_sensitive_candidate
    denominator: unique_successfully_inspected_assets_in_window
    units: percent

  quality:
    finding_precision:
      denominator: adjudicated_candidate_findings_only
      require_review_sampling_notes: true
    benchmark_recall:
      denominator: independent_verified_positive_benchmark_examples
      require_strata_and_benchmark_version: true
    pending_validation_rate:
      denominator: all_candidate_findings_in_window
      track_age_distribution: true

  discovery_velocity:
    numerator: new_verified_asset_count
    denominator: observed_calendar_days
    units: assets_per_day

scan_success:
  require:
    - authenticated_authorized_executor
    - exact_eligible_asset_and_tenant
    - supported_inspection_method_and_depth
    - current_source_version_or_accepted_snapshot
    - no_truncated_or_partial_inspection_if_contract_forbids
    - fresh_observation_within_approved_window
    - normalized_result_persisted
  disallow_as_success:
    - connector_permission_denied
    - unsupported_encrypted_content
    - metadata_only_misreported_as_content_scan
    - timeout_or_incomplete_worker
    - provider_attestation_without_observed_inspection

identity_and_dedup:
  primary_key: trusted-canonical-asset-safe-ref
  copy_key: trusted-source-plus-destination-copy-instance-ref
  revisions: source-version-and-move-events
  one_asset_many_detectors: deduplicate_for-primary
  one_source_many_copies: keep-copy-level-metric-separate
  new_category_on_known_asset: separate-category-discovery

validation:
  review_states:
    - CANDIDATE
    - PENDING
    - VERIFIED_SENSITIVE
    - FALSE_POSITIVE
    - INSUFFICIENT_EVIDENCE
  require:
    - evidence_type
    - safe_rule_and_detector_version
    - validator_or_approved_automated_provenance
    - confirmed_category_and-effective-label
    - versioned-catalog-persistence
  no_raw_secret_or_pii_in_metric_events: true

quality_assurance:
  benchmark_version_required: true
  strata:
    - structured
    - nested_and_semi_structured
    - text_documents
    - images_ocr
    - source_and_message_logs
    - AI_derived
    - encrypted_or_unscannable
  track_detector_drift_and_unsupported_formats: true
  human_review_when_required_by-risk: true

telemetry:
  allowed:
    - safe_asset_ref
    - safe_copy_ref
    - source_class
    - source_version_ref
    - classification_category_codes
    - effective_label
    - scope_and_policy_version
    - scan_method_and_depth_code
    - result_state
    - reviewer_decision_code
    - detector_version
    - observed_at_and_verified_at
    - owner_safe_ref
    - recipient_class_and-risk-tier
  prohibited:
    - raw_matched_customer_value
    - live_authentication_secret
    - full_request_body
    - unredacted_identity_document
    - raw_sql_bind_values
    - signed_data_url
    - full_sensitive_prompt

remediation_links:
  outputs:
    - owner-and-classification-registration
    - purpose-and-access-review
    - source-side-minimization-review
    - mask-and-log-field-removal
    - secret-revocation-assessment
    - oversharing-and-unapproved-export-review
    - retention-and-deletion-copy-reconciliation
    - third-party-recipient-review
  report_closed_only_with_scoped_evidence: true

governance:
  review_triggers:
    - new-data-source-schema-or-category
    - new-scan-method-or-detector-threshold
    - new-cloud-account-saas-ai-provider-or-connector
    - scope-population-or-dedup-key-change
    - change-in-sampling-or-validation-process
    - new-sensitive-incident-or-data-breach
    - source-deletion-retention-or-hold-change
    - connector-freshness-or-coverage-loss
  metric_changes_require_version_and-backfill-policy: true
~~~

### 23.1. YAML chỉ có giá trị khi được triển khai

Một registry ghi `scan_success.require` không tự khiến cloud connector kiểm đủ object versions. Cần **adapter validation, exact method checks, runtime observation and audit**, không lấy policy declaration làm bằng chứng 100% coverage.

### 23.2. Metric contracts versioning

Khi chuyển từ **unique files** sang **unique data assets** hoặc đổi cách tính “new” theo verification time, cần đổi metric version/series và có giải thích backfill. Không nối hai chuỗi tỷ lệ như thể cùng công thức.

### 23.3. Định nghĩa source-scope vẫn phải có owner

Một dataset chứa personal data nhưng không có owner **không được tự loại khỏi U**. Nó là inventory governance issue, có thể vẫn được scan theo authorization; classification/ownership gap cần track riêng.

## 24. SQL minh họa: tạo tử số/mẫu số mà không lấy raw PII

Ví dụ mô tả các bảng **metadata-only** đã được quản lý:
- `eligible_asset_snapshot`: scope_version, window_ref, canonical_asset_safe_ref, in_scope, approved_exclusion, method requirement.
- `scan_effective_observation`: asset_ref, window_ref, final scan_state, method/depth, observed_at, successful.
- `classification_verification`: asset_ref, category, verified_at, first_verified_at, source_version, evidence_state.
- `candidate_finding`: asset_ref, finding_ref, detector_ref, adjudication state.

Đây là **schema giả định** và SQL dạng PostgreSQL minh họa, không chạy raw production scans.

### 24.1. Mẫu số eligible và scanned

~~~sql
-- Một row/asset/window đã được normalized và deduplicated.
WITH population AS (
    SELECT DISTINCT canonical_asset_safe_ref AS asset_ref
    FROM eligible_asset_snapshot
    WHERE window_ref = :window_ref
      AND scope_version = :scope_version
      AND in_scope = TRUE
      AND approved_exclusion = FALSE
),
inspected AS (
    SELECT DISTINCT o.canonical_asset_safe_ref AS asset_ref
    FROM scan_effective_observation o
    JOIN population p
      ON p.asset_ref = o.canonical_asset_safe_ref
    WHERE o.window_ref = :window_ref
      AND o.final_scan_state = 'SUCCESS'
      AND o.inspection_contract_satisfied = TRUE
      AND o.observation_fresh = TRUE
),
newly_verified AS (
    SELECT DISTINCT v.canonical_asset_safe_ref AS asset_ref
    FROM classification_verification v
    JOIN inspected i
      ON i.asset_ref = v.canonical_asset_safe_ref
    WHERE v.evidence_state = 'VERIFIED_SENSITIVE'
      AND v.first_verified_at >= :window_start_utc
      AND v.first_verified_at < :window_end_utc
      AND v.metric_contract_version = :metric_version
)
SELECT
    (SELECT COUNT(*) FROM population) AS eligible_assets,
    (SELECT COUNT(*) FROM inspected) AS inspected_assets,
    (SELECT COUNT(*) FROM newly_verified) AS new_sensitive_assets;
~~~

**Quan trọng:** `first_verified_at` phải do trusted catalog xác lập, không phải timestamp của lần scan gần nhất. Query giả định verified entry có thuộc scope/source version được xét; hệ thống thực cần **as-of snapshots và version fencing**, tránh dùng state tương lai để restate báo cáo cũ ngoài quy ước.

### 24.2. Tính tỷ lệ tránh divide-by-zero

~~~sql
WITH counts AS (
    SELECT
      :eligible_count::numeric AS eligible_assets,
      :inspected_count::numeric AS inspected_assets,
      :new_verified_count::numeric AS new_assets
)
SELECT
    CASE WHEN inspected_assets = 0 THEN NULL
         ELSE ROUND(100.0 * new_assets / inspected_assets, 2)
    END AS newly_verified_sensitive_discovery_pct,
    CASE WHEN eligible_assets = 0 THEN NULL
         ELSE ROUND(100.0 * inspected_assets / eligible_assets, 2)
    END AS scan_coverage_pct
FROM counts;
~~~

Ở đây các bound parameters là **kết quả counts đáng tin từ query trước**, không do client tự cung cấp vào dashboard. `NULL` được hiển thị là **N/A**, không biến thành 0%.

### 24.3. Phân tách FAILED/UNKNOWN

~~~sql
SELECT
    final_scan_state,
    COUNT(DISTINCT canonical_asset_safe_ref) AS unique_assets
FROM scan_effective_observation
WHERE window_ref = :window_ref
  AND scope_version = :scope_version
GROUP BY final_scan_state
ORDER BY final_scan_state;
~~~

Nếu scan attempts có nhiều rows per asset, cần chọn **effective latest policy-valid observation** trước; không thể dùng count raw attempts. Và cần anti-join với population để hiển thị **UNATTEMPTED** assets không có observations.

## 25. Pseudocode: tính metrics ổn định và xử lý UNKNOWN

Python-like pseudocode sử dụng services/interfaces giả định, không gọi dữ liệu production. Nó cố ý không đọc raw PII; dùng **catalog/scan metadata đã được bảo vệ**.

~~~python
def calculate_sensitive_discovery_metrics(window, scope_ref, services):
    scope = services.scopes.verified_snapshot(scope_ref, window)
    if scope is None:
        return {"state": "UNAVAILABLE", "reason": "scope_missing"}

    eligible = services.assets.unique_in_scope_eligible_assets(scope)
    counted = set()
    examined = set()
    candidate_assets = set()
    verified_assets = set()
    new_assets = set()
    failed_assets = set()
    unattempted_assets = set()

    for asset in eligible:
        asset_ref = asset.canonical_safe_ref
        if asset_ref in counted:
            continue
        counted.add(asset_ref)

        observation = services.scans.effective_observation(
            asset_ref, window, required_method=asset.inspection_contract
        )
        if observation is None:
            unattempted_assets.add(asset_ref)
            continue

        if not services.scans.is_successful_fresh_complete(
            observation, asset, window
        ):
            failed_assets.add(asset_ref)
            continue

        examined.add(asset_ref)
        findings = services.findings.normalized_by_asset_category(
            asset_ref=asset_ref,
            source_version=observation.source_version,
            window=window,
        )

        if any(f.state in ("CANDIDATE", "PENDING") for f in findings):
            candidate_assets.add(asset_ref)
        if any(f.state == "VERIFIED_SENSITIVE" for f in findings):
            verified_assets.add(asset_ref)

        first_verified = services.classification.first_verified_sensitive_at(
            asset_ref, source_version=observation.source_version
        )
        if first_verified is not None and window.includes(first_verified):
            if asset_ref in verified_assets:
                new_assets.add(asset_ref)

    def safe_percent(numerator, denominator):
        return None if denominator == 0 else 100.0 * numerator / denominator

    return {
        "metric_contract_version": scope.metric_contract_version,
        "scope_version": scope.version,
        "eligible_assets": len(counted),
        "inspected_assets": len(examined),
        "failed_or_unknown_assets": len(failed_assets),
        "unattempted_assets": len(unattempted_assets),
        "new_verified_sensitive_assets": len(new_assets),
        "verified_sensitive_assets": len(verified_assets),
        "candidate_assets_observed": len(candidate_assets),
        "new_discovery_rate_pct": safe_percent(
            len(new_assets), len(examined)
        ),
        "verified_sensitive_prevalence_pct": safe_percent(
            len(verified_assets), len(examined)
        ),
        "successful_scan_coverage_pct": safe_percent(
            len(examined), len(counted)
        ),
        "status": "COMPUTED_WITH_VISIBLE_UNCERTAINTY",
    }
~~~

### 25.1. Một nuance về candidate assets

Trong pseudocode, `candidate_assets` bao gồm states còn **CANDIDATE/PENDING**, không tự chứa những findings đã chuyển sang VERIFIED nếu hệ thống chỉ giữ latest state. Với **candidate yield** đúng theo lịch sử, cần separate **ever_candidate_in_window** lineage hoặc immutable candidate event. Không lấy count hiện tại trên pending queue thay C.

### 25.2. Định nghĩa N phải nhất quán

Trong triển khai thật, `first_verified_sensitive_at` phải trả **first verification event được catalog lưu bền vững**; nếu asset đã verified từ tuần trước rồi reclassified trong tuần này, không tính N trừ khi contract có **new category** metric riêng.

### 25.3. Không xóa unknown khỏi denominator

Nếu 120 assets scan fail, chúng vẫn nằm `eligible_assets` U và trong **failed/unknown**, không giảm U. Nếu scanner không có read quyền với BYOD/private SaaS, có thể chỉ ghi asset **UNOBSERVABLE** và thực hiện governance theo authority, không tự nâng quyền để đạt KPI.

### 25.4. Chỉ dùng code để hiểu logic

Pseudocode không xử lý concurrency, late events, source-version changes, dataset merges/splits, scope changes hoặc audit signatures; các điểm này cần **transactional snapshot, deterministic dedup, metric-event idempotency và correctness tests** trong production.

## 26. Dashboard: trả lời câu hỏi đúng trước khi làm biểu đồ

Dashboard discovery không nên chỉ có một đường SDDR. Một người quản lý cần trả lời: **chúng ta đang nhìn bao nhiêu phần của estate; phát hiện gì mới; có bao nhiêu finding thật; rủi ro ở đâu; ai sẽ xử lý; và đã giảm dữ liệu dư thừa như thế nào?**

### 26.1. Các chỉ số đặt cạnh nhau

| Khung dashboard | Chỉ số | Câu hỏi |
| --- | --- | --- |
| Scope | In-scope inventoried assets U, scope version | Mẫu số có bao gồm estate mới không? |
| Observation | Successful E, failed F, unattempted I | Có khoảng trống nào bị che? |
| Discovery | New verified N, SDDR N/E | Lần đầu tìm được bao nhiêu sensitive assets? |
| Prevalence | V/E | Bao nhiêu tài sản inspected đã verified sensitive? |
| Candidate quality | C/E, precision, benchmark recall | Scanner có tin cậy không? |
| Triage | Critical/high/low by asset/location/purpose | Rủi ro nào cần ưu tiên? |
| Remediation | New risk findings, resolved, verified, pending | Đã giảm exposure chưa? |
| Age | Time-to-detect, time-to-verify, time-to-fix | Backlog có kéo dài? |
| Lineage | Source vs new destination copies | Data đã bị sao chép đến đâu? |
| Freshness | Last scan, stale assets, scanner health | Kết quả còn hiệu lực? |
| External | Provider-attested vs observed/unknown | Có phần ngoài tầm nhìn? |
| Business utility | Safe operations completed after minimization | Đã bảo vệ mà vẫn hoạt động? |

### 26.2. Cohorts so sánh

Phân tách theo **database, object store, log, CI, AI, SaaS, new vs existing asset, effective label, category và owner**. Không so thẳng “đội A SDDR 2% tốt hơn đội B 10%” nếu một đội quản tài liệu nhạy và đội khác chỉ hạ tầng tĩnh.

### 26.3. Confidence và footnotes

Mỗi chart nên hiển thị **metric definition/version, scope version, unique counting unit, validation policy, coverage/freshness, sample/benchmark limitations**. Nếu N/E tăng vì scanner nhận diện PDF mới, chú thích **method-change effect**.

### 26.4. Không xếp hạng nhân viên theo số detections

Một developer chủ động báo copy nhạy ở CI sẽ khiến SDDR tăng; đó có thể là hành vi tốt. Hệ thống thưởng cho “ít detected PII” có thể kích thích không chạy scanner hoặc giấu assets. Đo **quality/response/controls** hơn là chỉ cạnh tranh số findings.

## 27. Alert design và threshold có ngữ cảnh

Một tỷ lệ phát hiện 5% không có nghĩa tốt hay xấu nếu không biết baseline, coverage, source mix và category. Threshold tuyệt đối dùng chung dễ báo động sai.

### 27.1. Các nhóm cảnh báo

1. **Critical content/location:** valid credential, identity evidence hoặc high-risk sensitive copy ở public/unapproved location.
2. **Coverage regression:** scanner/connector mất quyền, số UNKNOWN tăng, freshness giảm.
3. **Discovery spike:** N/E tăng bất thường trong cùng stratum với stable scope/method.
4. **Quality regression:** false positive/negative rate và benchmark recall vượt giới hạn đã duyệt.
5. **Validation backlog:** candidates pending lâu, high-risk findings chưa review.
6. **Remediation stall:** verified sensitive assets ở wrong purpose/retention vẫn open.
7. **Schema/feature change:** field mới, SaaS integration, AI tool route hoặc log schema làm phát sinh bản sao.
8. **Unexpected drop:** N/E đột ngột giảm cùng thời điểm coverage, detector version hoặc permissions đổi.

### 27.2. Đặt trigger minh họa, không là chuẩn luật

Ví dụ team có thể review khi **coverage rơi từ 92% xuống 78%** hoặc new high-risk copies tăng mạnh theo cohort. Những ngưỡng này chỉ là **team-specific operational baselines**, cần calibrate bằng historical data, sample uncertainty, business seasonality và severity. Không áp máy móc cho mọi doanh nghiệp.

### 27.3. Alert payload tối thiểu

~~~json
{
  "event_code": "SENSITIVE_DISCOVERY_VERIFIED",
  "safe_asset_ref": "asset-opaque-062",
  "safe_copy_ref": "copy-opaque-321",
  "source_class": "ci-build-artifact",
  "category_code": "authentication_secret",
  "effective_label": "RESTRICTED",
  "scope_version": "scope-v4",
  "metric_contract_version": "sddr-v3",
  "detector_rule_ref": "secret-rule-v6",
  "validation_state": "VERIFIED_SENSITIVE",
  "location_policy_state": "UNAPPROVED_RECIPIENT",
  "owner_safe_ref": "engineering-security-owner",
  "required_action": "SECRET_REVOKE_AND_COPY_REVIEW",
  "raw_sensitive_value_included": false
}
~~~

Event ref có thể vẫn nhạy nếu join được với source; RBAC và retention cho monitoring evidence vẫn cần áp dụng.

### 27.4. Không alert chỉ vì số match

Một large production CRM dataset có hàng triệu customer emails có thể đúng mục đích/đã kiểm soát. Một token live trong log public nguy hiểm hơn nhiều. Alert phải có **category+location+purpose+reachability+status**, không chỉ `sensitive_match_count`.

## 28. Từ discovery sang remediation và data minimization

Discovery phải tạo công việc có **owner, scope và kết quả xác minh**. Nếu dừng ở finding count, chương trình chỉ xây một kho cảnh báo.

### 28.1. Các hành động theo tình huống

| Finding | Điều tra | Hành động có thể phù hợp |
| --- | --- | --- |
| Email trong CRM approved | Purpose/notice/retention/access | Register/monitor, không cần xóa tùy tiện |
| Full phone trong status event | Recipient necessity, schema | Source-side projection/token |
| Raw request body trong SIEM | Logging pipeline and vendor copy | Stop source logging, review retention |
| Customer CSV trong CI | Fixture provenance/role/incident | Remove/restrict copy, synthetic fixtures |
| Live API token trong repo | Credential issuer, usage, clones | Revoke/rotate, investigate copies |
| Passport PDF trong shared drive | Owner, ACL, jurisdiction, hold | Restrict, relocate/dispose as authorized |
| Sensitive RAG vector | Source, ACL, purpose, owner | Filter, retention/deletion linkage |
| Old backup copy | DR schedule, key, hold | Govern lifecycle/restore; no auto purge |
| External SaaS duplicate | Contract/recipient/region | Processor follow-up, no over-share |
| Hash email labeled PUBLIC | Linkability/re-ID assessment | Reclassify and control access |

### 28.2. Không đồng nhất finding close với data disposition

Một ticket đóng sau khi xác minh asset được phép giữ không phải xóa dữ liệu. Ngược lại xóa file từ source không chứng minh **backup, index, Git, vendor** đã xử lý. Dùng states **ALLOWED_CONTROLLED, REMEDIATED_VERIFIED_IN_SCOPE, RESTRICTED_PRESERVATION, PENDING_EXTERNAL, UNKNOWN_RESIDUAL**.

### 28.3. Source-side data minimization

Nếu tìm thấy raw contact trong AI prompt, giải pháp tốt hơn chỉ có output redaction: giới hạn **tool query/projection ở nguồn** để model không nhận toàn profile. Nếu logs có SQL bind params, sửa logging tại source, không đợi SIEM lọc sau khi bytes đã chuyển.

### 28.4. Remediation measurement

Theo dõi **number of newly verified risk findings → accepted actions → validated control changes → copy readback outcomes**, phân loại business allowed vs unapproved. Không dùng giảm N/E làm bằng chứng remediation; N/E có thể giảm vì hết assets mới.

## 29. Detection latency, validation latency và remediation latency

Cần tách ít nhất ba khoảng thời gian:
- **Time-to-discovery:** từ event tạo asset/copy hoặc first exposure đến first candidate observation (nếu trusted timestamp có).
- **Time-to-verification:** từ first candidate đến verified classification/catalog persistence.
- **Time-to-risk-closure:** từ verified risk finding đến validated control/remediation in scope.

### 29.1. Đừng giả biết thời điểm bắt đầu

Một object được tìm thấy hôm nay có thể được tạo ba năm trước nhưng storage metadata đã bị migrate; timestamp không đáng tin. Khi origin event không có provenance, `time_to_discover` là **UNKNOWN**, không điền 0 hay thời gian từ lần scan gần nhất.

### 29.2. SLO theo rủi ro

Secret live public có thể cần response nhanh; confidential approved archive có review cadence khác. SLO phải là **quy tắc vận hành được phê duyệt**, không được tuyên bố là hạn pháp lý chung; kết hợp category, location, accessibility, business impact.

### 29.3. Long-tail latency

Trung bình 1 ngày che 10% high-risk findings mất 60 ngày. Báo **median/P90/P95, unresolved backlog age, high-risk outliers**, và phân biệt data validation chờ con người với technical scanner downtime.

## 30. Impact của thay đổi scope, classifier và migration

Time series SDDR có thể bị “gãy” khi chương trình discovery thay phương pháp. Cần versioning để người đọc không suy kết luận sai.

### 30.1. Những thay đổi thường gây spike

- Onboard một data lake chưa từng kiểm.
- Bật OCR cho PDFs hoặc nhận dạng tiếng Việt tốt hơn.
- Thêm source Kafka DLQ/AI prompt traces.
- Thay **hash/PII detectors**, threshold hoặc field-level taxonomy.
- Tăng scan coverage từ 50% lên 90%.
- Review backlog hàng tháng trong cùng tuần.
- Đổi canonical asset key khi migrate buckets/repositories.
- Chuyển từ field-level sang asset-level counts.
- Bổ sung external SaaS/new provider region.

### 30.2. Same-scope cohorts

Báo **newly onboarded vs stable source cohort**. Ví dụ so SDDR của cùng 800 assets đã quét tuần trước và tuần này khác với tổng 1.200 assets khi vừa onboard 400 sources mới. Không vẽ một đường duy nhất rồi kết luận posture xấu đi.

### 30.3. Dual-run khi thay classifier

Chạy **old/new detector trên synthetic benchmark và approved reference set**, ghi confusion matrix/coverage theo category, review added/missed findings trước rollout. Không silently thay rule rồi gọi sự thay đổi số phát hiện là data quality improvement.

### 30.4. Backfill governance

Nếu late validation được phép cập nhật kỳ quá khứ, dashboard phải báo **revision timestamp, old/new values, reason, metric version**. Một số tổ chức chọn immutable reporting snapshot; hai phương án đều được nhưng không trộn.

## 31. Bảo vệ quyền riêng tư của chính pipeline metrics

Discovery có thể trở thành điểm tập trung dữ liệu nhạy cảm nếu scanners thu mọi matches nguyên bản. Thiết kế **privacy by design** cho hệ thống đánh giá.

### 31.1. Data collection minimization

Chỉ thu **asset/copy safe ref, source class, category/label, detector version, confidence, validation outcome, owner, observed time và action state**. Không cần lưu phone, passport, support text, credential hoặc model prompt trong metrics database.

### 31.2. Least privilege

Scanner dùng **metadata-only hoặc limited sample access theo source approval**. Validator thấy raw sensitive snippets (nếu thật cần) trong restricted enclave. Dashboard viewer không có quyền xem content hoặc download raw files.

### 31.3. Safe references có thể vẫn linkable

Một “opaque ID” nếu kết hợp với internal catalog có thể xác định customer/case; kiểm **IAM, audit, retention, join permissions** đối với register và dashboard. Không đưa safe IDs ra public analytics/export một cách tùy tiện.

### 31.4. Evidence retention và legal holds

Audit evidence cũng có lifecycle; một finding liên quan incident có thể được giữ theo scoped hold, nhưng không tự giữ toàn scanner match payload mãi. Tách **normal metric events** và **restricted case evidence**.

### 31.5. Monitoring employees/BYOD

Discovery trên developer laptops, messaging hay SaaS phải theo **approved device/employee privacy policies, legal basis và role permissions**. Không quét tùy tiện private devices hoặc lấy home-folder contents vì muốn tăng coverage. Ghi **scope limitations và alternative safeguards**.

## 32. False assurance, metric gaming và Goodhart-like effects

Khi một chỉ số trở thành mục tiêu duy nhất, hành vi có thể tối ưu **số báo cáo** thay vì thực sự giảm rủi ro.

### 32.1. Các anti-pattern

| Anti-pattern | Cách tạo metric đẹp giả | Biện pháp |
| --- | --- | --- |
| Giảm scope | Bỏ source khó quét | Scope registry + population denominator |
| Tắt OCR | Ít findings hơn | Benchmark recall/unsupported formats |
| Chỉ quét known-clean data | SDDR thấp | Risk-stratified source coverage |
| Không review candidates | N verified thấp | Validation backlog/age |
| Đếm matches thay assets | SDDR cao ảo | Canonical dedup |
| Re-scan nhiều lần | Velocity cao ảo | New-to-catalog timestamp |
| Reset asset IDs | Assets cũ thành new | Provenance/migration mapping |
| Đổi label PUBLIC | Sensitive count giảm giả | Trusted owner validation |
| Không khai báo third-party copy | 0 SaaS sensitive | Vendor/copy registry |
| Tính UNKNOWN là negative | Prevalence đẹp | Explicit UNKNOWN buckets |
| Đếm ACK là remediated | Closure cao giả | Per-store readback |
| Chỉ đo false positives | Bỏ false negatives | Independent benchmark |
| Đặt cutoff sau review campaign | Bỏ late verification | Fixed windows/revisions |
| Quét nhiều low-risk files | Coverage tăng rỗng | Stratified coverage/risk priorities |

### 32.2. Governance metrics phải chống gaming

Metric contract có **stable population snapshots, dedup keys, method completeness, independent QA và raw query audit**. Change to scope/exclusions được review; không tự đổi công thức theo business unit.

### 32.3. Một chỉ số tốt giúp hành động

Định hướng đúng: **phát hiện đủ rộng, xác minh chính xác, giảm bản sao không cần và duy trì legitimate data use**. Không thúc đẩy team giấu PII đang xử lý hợp lệ hoặc xóa hồ sơ bị legal hold chỉ để KPI bằng 0.

## 33. Ma trận kiểm thử âm/dương cho Sensitive data discovery rate

Các test dùng **synthetic records/markers và isolated test stores**, không tạo thông tin cá nhân thật, live credentials hoặc gửi dữ liệu production sang detector bên ngoài.

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| T01 | E=0, N=0 | SDDR N/A, không 0% |
| T02 | U=0 | Coverage N/A, clarify scope |
| T03 | 900 success / 1.200 eligible | Coverage 75% |
| T04 | 36 new / 900 success | New SDDR 4% |
| T05 | 180 verified / 900 | Prevalence 20% |
| T06 | 240 candidate / 900 | Candidate yield 26,7% |
| T07 | Same asset scanned 10 lần | Count E một lần |
| T08 | Same email có 40 regex matches trong file | Count asset once |
| T09 | Regex và ML cùng detect same category | Asset/category dedup |
| T10 | Asset verified tuần trước re-scan positive | Không tính N mới |
| T11 | Known asset thêm category identity_document | New-category metric riêng |
| T12 | Asset rename nhưng cùng lineage | Không sinh asset mới |
| T13 | Source DB known, new DLQ copy found | Copy discovery, not source-new |
| T14 | Object version mới cùng lineage | Record copy instance riêng |
| T15 | Scanner HTTP success nhưng metadata-only | Không content-success nếu contract yêu cầu content |
| T16 | Scanner 403 permission | F/UNKNOWN, không E |
| T17 | Encrypted file unsupported | F/UNKNOWN |
| T18 | OCR output empty vì decode fail | UNKNOWN, not clean |
| T19 | Large file truncated without reporting | Scan incomplete |
| T20 | Scan stale ngoài freshness window | Không tính E current |
| T21 | Eligible asset never attempted | I denominator coverage |
| T22 | Asset excluded không owner approval | Remains in scope |
| T23 | New inventory source uncovered | U tăng, version scope |
| T24 | Out-of-scope asset truly exempt with evidence | Separate approved exclusion |
| T25 | Finding candidate pending | Không tính verified N |
| T26 | Reviewer rejects candidate | False positive, not N |
| T27 | Finding verified but catalog write failed | Pending catalog, no persisted new N |
| T28 | Late review tuần sau | Attribution consistent with verification window |
| T29 | Late event backfill | Versioned/report revision |
| T30 | Entity NER false positive on fictional name | Calibration and review |
| T31 | Real sensitive free-text missed by regex | Benchmark FN |
| T32 | Scanner recall tested only known positives | Benchmark invalid |
| T33 | Precision calculated on high-confidence subset only | Report selection bias |
| T34 | Two reviewers disagree | Pending adjudication |
| T35 | Positive detector drift after model update | Version/benchmark alert |
| T36 | Nested JSON sensitive field | Inspection depth test |
| T37 | Unknown Protobuf field forwarded in event | Schema/copy discovery |
| T38 | Logs contain fake email marker | Validate synthetic provenance |
| T39 | Logs contain valid token pattern in test fixture | Test-only marker vs live secret distinction |
| T40 | Live credential in real CI artifact | Incident+rotate, not metric only |
| T41 | Hash(email) used as anonymous label | Reidentification review |
| T42 | Vector chunk with source record PII | Classify derived copy |
| T43 | AI tool prompt contains unnecessary CustomerEntity | Finding on AI-transfer copy |
| T44 | Vendor provider attests copy without direct scan | Distinct attested state |
| T45 | Cloud bucket full of old noncurrent versions | Copy-level coverage |
| T46 | Scanner ignores backup archive | Inventory gap |
| T47 | Staging contains production dump renamed sample | Content/provenance detection |
| T48 | BYOD unsupported/not authorized for scan | Govern scope/unknown, no intrusion |
| T49 | Scanner logs raw matched password | Security/privacy failure |
| T50 | Dashboard shows direct phone in drill-down | RBAC/minimization failure |
| T51 | Scan from wrong tenant incorrectly joins IDs | Deny/segregation test |
| T52 | Denominator changed from fields to files mid-series | Metric version change required |
| T53 | Week with 400 new source onboardings | Cohort annotations |
| T54 | Detector threshold change lowers matches | Quality comparison needed |
| T55 | False negative risk in image OCR language | Stratified benchmark |
| T56 | Metrics freshness drops but SDDR falls | Coverage warning, not celebratory |
| T57 | Retention-expired copies discovered | Remediation/hold review |
| T58 | Correctly held sensitive evidence found | Approved preservation not automatic violation |
| T59 | Source deleted but search copy persists | Copy discovery/reconciliation |
| T60 | Data owner verifies no sensitive in synthetic fixture | Reviewed true negative |
| T61 | New verified secret in public repository | Critical action |
| T62 | Customer contact in properly authorized CRM | Register and monitor, not blanket delete |
| T63 | Unknown asset missing owner, scan success | Finding remains owner governance issue |
| T64 | Deleted/remote copies exist outside scan reach | Unknown residual and coverage |
| T65 | Active remediation closes access but raw backup remains | Partial scope, not fully disposed |
| T66 | Dataset aggregate small cohort leaks health status | Contextual sensitive finding |
| T67 | Retry job duplicates same finding event | Idempotent catalog write |
| T68 | Partial validation queue failure | Pending and retry without double-count |
| T69 | Data with special-category context misclassified as generic text | Semantic review |
| T70 | Benchmark from independent labeled synthetic cases | Positive reproducible QA |
| T71 | Verified scan with clean synthetic data | E success, no candidate |
| T72 | Verified sensitive data with approved owner/purpose | V includes, risk allowed |
| T73 | Complete endpoint scan finds unknown shadow export | New copy discovery |
| T74 | Remediation verified via store readback | Proper close status |
| T75 | Remediation ACK only | Pending state |
| T76 | Policy exclusion expires | Asset returns to eligible U |
| T77 | Duplicate bucket aliased by two connectors | Canonical asset dedup |
| T78 | Incremental scan misses historical old objects | Method/age coverage caveat |
| T79 | Dashboard says 100% coverage with 200 unscanned | FAIL |
| T80 | Risk-weighted critical findings prioritized over raw match counts | Positive action quality |

### 33.1. Benchmark fixtures cần bao phủ

Structured, nested JSON, SQL BLOB, OCR PDFs, Unicode tiếng Việt, rotated images, broker headers, source-code secrets, JWT-like synthetic strings, model prompts, small-group aggregates, hashed IDs, unreadable archives và multiple tenants. Không dùng valid production secrets trong test.

### 33.2. Test metric correctness khác detector correctness

Một scanner bắt email tốt nhưng **dedup sai hoặc đặt denominator sai** có thể tạo SDDR sai. Test riêng:
- **Detection quality** trên independent benchmark.
- **Metric aggregation** trên fabricated metadata populations.
- **Lifecycle/idempotency** với late events, re-scan, version change.
- **Governance** với scope exclusions, failed connectors, unknown assets.
- **Privacy** với no raw PII in logs/dashboard.

### 33.3. Positive tests chứng minh operational utility

Scanner tìm đúng source/copy, owner xác nhận category, business purpose phù hợp, policies được áp và metrics không tạo false incident. Một remediation loại raw payload khỏi event vẫn giữ **status-only integration đúng chức năng**, kèm đo copy reduction.

## 34. Công thức KPI bổ trợ cho chương Metrics

Không một tỷ lệ đơn lẻ bao phủ **inventory, detection, quality, prioritization và remediation**. Hệ thống nên có bộ chỉ số hỗ trợ, với **labeled units**.

| KPI | Formula/measurement | Đọc đúng |
| --- | --- | --- |
| New verified asset SDDR | N/E | New-to-catalog per successful scan |
| Sensitive prevalence inspected | V/E | Known+new sensitive among inspected |
| Scan coverage | E/U | Inspection scope, not recall |
| Unobserved/failed share | (F+I)/U | Coverage gap |
| Candidate yield | C/E | Suspicion only |
| Validation throughput | Reviewed findings / period | Review capacity |
| Validation backlog | Pending findings by age | Delayed truth |
| Review precision | TP / reviewed candidates | Depends sampling |
| Benchmark recall | Detected positives / independent positives | Benchmark-specific |
| Time to discovery | Candidate at - verified asset created at | Requires trustworthy anchor |
| Time to verification | Verified at - candidate at | Backlog |
| New critical copies | High-risk new sensitive copy instances / window | Risk emergence |
| Copy ownership coverage | Tracked sensitive copies with owner / discovered copies | Governance |
| Label completeness | Verified labels / eligible data assets | Classification maturity |
| Category drift | Newly detected categories in known assets / stable cohort | Schema/purpose change |
| Sensitive-in-logs share | Verified unsafe log assets / inspected log assets | Misplacement |
| Remediation verified rate | Verified closed high-risk findings / due high-risk findings | Only scoped evidence |
| Post-expiry exposure | Verified assets accessible after approved end | Lifecycle risk |
| Provider blind spots | Unknown external copy paths / inventoried external paths | Visibility limits |
| Detection cost | Compute/worker time per effective scan | Operational efficiency |
| Data minimization value | Fields/bytes removed in approved paths | Not legal compliance alone |

### 34.1. Cần phân biệt metric units

`F+I` ở bảng là **unique assets trạng thái failed/unattempted không chồng nhau**, không là số scan jobs. `Time to discovery` chỉ tính khi **source creation/event time trusted**. Với metric không đủ dữ liệu, trả **N/A/UNKNOWN** chứ không mặc định 0.

### 34.2. Risk-weighted aggregation có hạn chế

Có thể dựng weighted indicators theo severity/risk, nhưng phải công khai **weights và policy version**; không biến trọng số chủ quan thành khách quan hoặc che high-risk individual findings trong average.

### 34.3. Leading và lagging indicators

**Leading:** inventory completeness, scan coverage/freshness, validation capacity, source contract tests. **Lagging:** verified risky copies, actual exposures, post-expiry access, remediation closure. Hai nhóm cần đi cùng nhau, tránh KPI chỉ đo hoạt động scanner.

## 35. Governance: ai sở hữu định nghĩa và kết quả metrics?

Một metrics program cần phân tách **người định nghĩa data asset, người phát hiện, người xác minh, người quyết định xử lý và người đánh giá kết quả**. Không giao hết cho scanner vendor rồi xem số liệu là ground truth.

| Vai trò | Trách nhiệm |
| --- | --- |
| **Data owner** | Xác định purpose, sensitivity category, necessity và control action |
| **Data steward** | Inventory, asset canonical IDs, lineage, labels, unknown ownership |
| **Security/DLP team** | Detector strategy, high-risk findings, incident escalation |
| **Privacy/Legal/Records** | Processing constraints, sensitive categories, lawful retention/rights |
| **Data platform/DBA** | Source catalogs, schema discovery, inspection performance, replicas |
| **Cloud/Platform** | Asset inventory, accounts/regions, IAM/connector coverage |
| **SRE/Monitoring** | Scanner health/freshness, events, dashboard/SLO và pipeline resilience |
| **Engineering/API owners** | Source-side projection/masking, logs, events, unit tests |
| **Analytics/AI owners** | Warehouse, feature data, model prompts/embeddings, tool outputs |
| **Vendor management** | SaaS/processor inventory, subprocessors, evidence and contract changes |
| **CI/Developer security** | Repo/secret/test-artifact discovery, synthetic data paths |
| **QA/Independent assessor** | Benchmark ground truth, sampling, confusion matrix, metric correctness |
| **Incident response** | Credential revoke/rotate, sensitive exposure containment, post-incident evidence |
| **Metric owner** | Stable formula, denominator, scope version, release/change notes |

### 35.1. Quy tắc thay đổi metric contract

Một thay đổi **asset granularity, dedup key, validation threshold, scan success criteria, new-to-catalog definition hoặc time attribution** phải có **review, version, comparison và dashboard annotation**. Không âm thầm sửa công thức để so số với quý trước.

### 35.2. Human review không là rào cản vô hạn

Thiết kế **auto-verified** chỉ cho nguồn/format/detector có approved validation evidence; cases rủi ro/ambiguous qua review. Đo **review capacity, backlog, quality và time-to-verify**, dùng priority để không chặn cả business vì mọi candidate cần manual sign-off.

### 35.3. Ownership của UNKNOWN

Một encrypted ZIP hoặc unsupported SaaS data không có scan result phải có **asset owner và remediation path** (supported inspection, safe migration, restrict or approved exception). Không dùng UNKNOWN vô thời hạn như trạng thái thụ động.

### 35.4. Change triggers

- New **source, cloud account, region, vendor, AI feature, model provider/tenant**.
- Schema mới, type mới, thêm **free-text, image, nested field, token**.
- Detector/ML/OCR threshold hoặc model version đổi.
- Scope/version, sampling method, scan cadence, evidence standard đổi.
- New **retention, legal hold, deletion, third-party transfer** workflow.
- Audit phát hiện false negative/false positive category nghiêm trọng.
- New copy path xuất hiện trong **API, Kafka, logs, CI, vector/warehouse**.
- Scanner loss of permission, unsupported format hoặc significant coverage drop.

### 35.5. Chấm dứt quyền và retention của chính metric store

Khi một reviewer rời team, revoke quyền xem classified asset evidence. Registry/metric events giữ theo **approved security/privacy audit purpose**, không giữ raw findings vĩnh viễn; các case legal hold có scope riêng.

## 36. Kế hoạch triển khai từng giai đoạn

### 36.1. Giai đoạn 1 — Define và inventory

1. Chốt **canonical asset unit** và secondary copy unit.
2. Định nghĩa **sensitive categories/labels** cùng owners.
3. Tạo **scope snapshot U** từ nhiều nguồn: DB, cloud, SaaS, broker, AI, CI, backups.
4. Ghi **approved exclusions** riêng, không exclude failed/unknown.
5. Chọn **new-to-catalog first verification** làm numerator N.
6. Thiết lập **time window, freshness contract, method depth và metric version**.
7. Xây **safe metadata schema và provenance IDs** trước khi scan content.
8. Thử population/dedup correctness bằng synthetic assets.

### 36.2. Giai đoạn 2 — Scan visibility

1. Bắt đầu bằng **source/schema metadata** và high-risk store groups.
2. Bổ sung **approved sampled content scanning** cho relevant formats.
3. Chạy connectors với **least privilege, per-source rate limit và no raw logs**.
4. Ghi **SUCCESS/FAILED/UNKNOWN/UNATTEMPTED** theo canonical asset.
5. Chú thích **inspection depth** để không gọi metadata-only là complete content scan.
6. Duy trì **sensor health, last observation, account/region coverage**.
7. Chạy **independent benchmark** theo categories và source stratum.
8. Báo coverage thật, không thiết kế dashboard chỉ hiển thị green assets.

### 36.3. Giai đoạn 3 — Validate và catalog

1. Normalize candidates/asset/category, dedup multiple detectors.
2. Dùng **automatic approved validation hoặc restricted human review** tùy risk.
3. Ghi **verified categories/labels, first_verified_at, catalog version** bền vững.
4. Tách **new source asset** và **new downstream copy**.
5. Giữ **pending and false positive** riêng, đo review lag.
6. Kiểm false negatives trên synthetic benchmark và controlled reference set.
7. Kết nối findings với **purpose/access/retention/recipient**.
8. Thử late-review, retry/idempotency, rename/move/version migration.

### 36.4. Giai đoạn 4 — Remediate và chứng minh tác động

1. Với **authorized sensitive data**, register/label, giữ normal business flow.
2. Với **misplaced data**, hạn quyền chia sẻ, source-side minimization.
3. Với **active secrets**, assess revoke/rotate và clone/copy exposure.
4. Với **sensitive logs/CI/AI**, loại raw fields tại source, thay synthetic fixtures.
5. Với **retention/erasure**, propagate to derived copies/backups/vendors theo policy.
6. Dùng **per-copy readback/attestation** và report verified/pending/unknown.
7. Đo **critical risk findings closed, copy count reduced, post-expiry exposure**.
8. Kiểm positive business tests để tránh shadow workarounds.

### 36.5. Giai đoạn 5 — Continuous assurance

1. Tự động review khi new sources, schemas, regions, SaaS/AI routes đổi.
2. Theo dõi **stable cohorts** song song newly onboarded assets.
3. So scanner versions bằng **dual-run/benchmark** trước rollout.
4. Audit **denominators, exclusions, stale scans, unowned assets, duplicated events**.
5. Định kỳ refresh retention/DSAR/source-to-copy lineage.
6. Công khai **coverage, precision/recall limitations, backlog và unknowns**.
7. Review cả **operational cost, privacy impact và developer/business utility**.
8. Đánh giá lại risk-based thresholds và KPI incentives.

### 36.6. Rollback khi detector mới lỗi

Nếu classifier v4 tạo quá nhiều false positives, có thể rollback threshold/version hoặc chuyển về **manual review cho high-risk**. Không tắt toàn bộ DLP/scan rồi báo “no sensitive discovered”. Ghi **rollback window, affected cohorts, shadow counts và re-scan plan**.

## 37. Case study: phát hiện PII mới trong logs, AI và bản sao dữ liệu

### 37.1. Bối cảnh

Một nền tảng đặt hàng có **Spring Boot API, PostgreSQL, Kafka, Redis, object storage, CI, warehouse, AI Support và CRM SaaS**. Trước đây data inventory chỉ biết các bảng customer/order trong PostgreSQL. Một chương trình discovery mới kết nối thêm **HTTP logs, Kafka DLQ, CI artifacts, vector store và SaaS file exports**.

Team thấy SDDR tăng nhanh và trưởng nhóm lo “dữ liệu nhạy cảm trong hệ thống đã tăng”. Cần kiểm xem tỷ lệ phản ánh **data growth, visibility improvement hay copy drift**. Cụ thể:
- Một HTTP debug logger ghi **full customer request** vào SIEM.
- Kafka DLQ có **CustomerEntity** dù status consumers chỉ cần trạng thái đơn.
- CI test artifact chứa ảnh chụp thật từ một support ticket.
- AI Support tool output gửi raw phone/address vào prompt provider.
- CRM SaaS có file export chứa cột payment metadata không phục vụ task.
- S3 object versions chứa file identity scan đã xóa current version.
- PostgreSQL CRM contact data được giữ đúng mục đích và quyền.

### 37.2. Dữ liệu minh họa của chiến dịch

| Metric component | Giá trị | Ý nghĩa |
| --- | ---: | --- |
| Eligible inventoried assets U | 1.200 | Gồm tất cả stores/đường copy trong scope |
| Successfully inspected unique E | 900 | Đúng method/freshness |
| Failed/unscannable F | 120 | UNKNOWN cần owner |
| Unattempted I | 180 | Cần lịch scan |
| Candidate assets C | 240 | Nghi sensitive |
| Verified sensitive V | 180 | Có category evidence |
| Newly verified N | 36 | New-to-catalog trong tuần |
| Already known verified | 144 | Không đếm N lại |
| Candidates rejected after complete review | 60 | False positive ở asset-level |
| Independently benchmarked positives | 100 | Test set, không phải toàn production |
| Benchmark positives detected | 85 | Recall 85% **trên test set** |

Kết quả **SDDR = 36/900 = 4,0%**, **prevalence = 180/900 = 20%**, **coverage = 900/1.200 = 75%**, **asset-level reviewed precision = 180/240 = 75%**. Không báo “chỉ 4% assets nhạy cảm” hoặc “scanner phát hiện 85% mọi PII của công ty”.

### 37.3. Phân tích nguồn mới

~~~mermaid
flowchart TD
    SOURCE[(Customer/order source)] --> API[Spring Boot API]
    SOURCE --> BROKER[(Kafka DLQ)]
    SOURCE --> WAREHOUSE[(Warehouse)]
    SOURCE --> CRM[(CRM processor)]
    API --> LOGS[(HTTP logs / SIEM)]
    API --> AI[(AI tool context and prompt)]
    SOURCE --> FILE[(Identity scan versions)]
    FILE --> CI[(Debug screenshot/test artifact)]
    BROKER --> DISC[Discovery inventory]
    LOGS --> DISC
    WAREHOUSE --> DISC
    CRM --> DISC
    AI --> DISC
    CI --> DISC
    FILE --> DISC
    DISC --> VALID[Category validation, lineage and dedup]
    VALID --> METRIC[New assets vs new copies, coverage and quality]
    METRIC --> RISK[Purpose/recipient/access/retention review]
    RISK --> REMEDIATE[Minimize, restrict, rotate, dispose and verify]
~~~

### 37.4. Vì sao SDDR tăng?

Tuần trước scanner chỉ kiểm **DB và object metadata**; tuần này thêm **AI prompts, CI artifacts và DLQ**, nên nhiều sensitive copies **vốn đã tồn tại** nay mới được xác minh. SDDR tăng là **new visibility**, không chứng minh PII mới được tạo trong tuần. Phải hiển thị **source onboarding change và copy-level discovery**.

### 37.5. Remediation dựa category/location

| Finding | Kết luận | Hành động |
| --- | --- | --- |
| Customer contact ở CRM approved | Sensitive nhưng có thể hợp lệ | Verify purpose/contract/retention |
| HTTP body ở SIEM | Overcollection/overexposure risk | Source-side log minimization |
| DLQ full CustomerEntity | Excess message payload | Status-only projection, DLQ TTL/review |
| CI screenshot thật | Sensitive test data misplaced | Synthetic fixture, scope copies and dispose |
| AI prompt raw customer profile | Model/tool oversharing | Minimal tool projection/provider controls |
| CRM export payment metadata | Unnecessary recipient fields | Remove fields and review external copies |
| Noncurrent identity scan version | Retention/version issue | Hold-aware version/backup handling |
| Unscannable encrypted archive | UNKNOWN | Restricted review, no clean assumption |

### 37.6. Báo cáo sau chiến dịch

Một báo cáo tốt: “Chương trình đã mở rộng phạm vi đến 1.200 inventoried assets; 75% được inspected thành công, 25% còn failed/unattempted. Có 36 assets mới verified sensitive; một phần là **derived copies** từ nguồn đã biết. Đã khắc phục logger và webhook contract trong các route thử nghiệm, còn SaaS/provider/backup copies cần follow-up riêng. Benchmark recall hiện 85% trong test set đã versioned, chưa đại diện cho mọi production data.” Không nói “sensitivity increased fourfold” chỉ từ new discovery counts.

### 37.7. Tách close state

Có findings được **classified as authorized** và không xóa, có copy **remediated verified**, có **hold hoặc external request pending** và có **unknown scan**. Một biểu đồ “issues closed” tổng hợp phải chỉ rõ **closure reason**, không gộp approved legitimate data với wiped data.

## 38. Bài tập thực hành và đáp án định hướng

### 38.1. Đề bài

Một học viện trực tuyến cung cấp ứng dụng Spring Boot và AI tutor. Data estate gồm:
- **A:** student profiles (email, phone, age, identity documents);
- **B:** enrollments/progress (course status, assignment results);
- **C:** invoices/refunds và payment metadata;
- **D:** support notes/screenshots;
- **E:** Kafka events, headers, retry/DLQ;
- **F:** logs/APM/metrics labels;
- **G:** data lake/cohorts;
- **H:** AI tutor prompts/RAG/vector/agent memory;
- **I:** Git/CI/dev DB fixtures;
- **J:** external CRM/cloud backup/SaaS processor.

Trong sprint quét đầu tiên, inventory có **2.400 eligible unique assets**. **1.800** inspected thành công, **360** failed/unsupported, **240** chưa attempted. Có **500** assets candidate, **350** verified sensitive, **100** lần đầu catalog verified và **250** đã known sensitive. Giả định 500 candidates đều được review và 150 không đủ bằng chứng sensitive nên bị bác bỏ. Benchmark độc lập có 160 positive fixtures, scanner phát hiện 144.

**Yêu cầu:**

1. Định nghĩa chính xác **asset-level new SDDR** và **verified prevalence**.
2. Tính SDDR N/E, prevalence V/E và coverage E/U.
3. Tính failed và unattempted share.
4. Tính **asset-level candidate precision**, với assumptions đã cho.
5. Tính **benchmark recall** và nêu giới hạn.
6. Giải thích vì sao **candidate yield** không phải SDDR.
7. Đề xuất cách tính **source-new vs new copy instance**.
8. Phác thảo canonical key cho table/file/bucket/copy.
9. Mô tả ảnh hưởng của **re-scan và rename** tới N/E.
10. Đề xuất sampling strata có OCR tiếng Việt, JSON nested, API headers, AI.
11. Thiết kế alert khi scanner mất quyền đọc 120 archived objects.
12. Tách **new scope/onboarding** khỏi changes trong stable cohort.
13. Phân tích một support screenshot chứa PII nhưng được gọi test fixture.
14. Phân tích hash(student_email) còn khả năng liên kết.
15. Phân loại vector embeddings/source chunks và provider copies.
16. Thiết kế remediation cho raw JWT/token trong CI logs.
17. Thiết kế source-side projection để AI Tutor chỉ lấy authorized course facts.
18. Định nghĩa **review/quality evidence** không lưu full raw matched values.
19. Viết ít nhất 20 test cases ở phần 33 cho metric pipeline.
20. Soạn báo cáo điều hành với **coverage gaps, quality limits và risk mitigation**.

### 38.2. Đáp án định hướng

**Câu 1–5:** `N=100, E=1.800, V=350, U=2.400, C=500`. New SDDR = **100/1.800 ≈ 5,56%**; verified prevalence = **350/1.800 ≈ 19,44%**; coverage = **1.800/2.400 = 75%**. Failed share = **360/2.400 = 15%**, unattempted share = **240/2.400 = 10%**. Candidate asset precision giả định full review = **350/500 = 70%**. Benchmark recall = **144/160 = 90%** trên benchmark đã công bố.

**Câu 6–10:** Candidate yield = **500/1.800 ≈ 27,78%** chỉ biểu thị nghi ngờ. Source-new dùng canonical source asset; copy-new dùng store/destination copy identity. Re-scan/rename không tự tạo new sensitive source; OCR/nested/AI cần method-specific stratified QA.

**Câu 11–15:** 120 archive objects scan bị mất quyền trở thành **FAILED/UNKNOWN** và làm giảm coverage, không là negative. Screenshot “test” vẫn PII thật nếu content thật. Hashed IDs có thể linkable; embeddings/vector metadata cần source-lineage classification.

**Câu 16–20:** Secret trong CI cần incident response và revoke/rotate nếu hiệu lực, không chỉ ticket count. AI tool chỉ nhận scoped authorized course facts. Evidence lưu **safe refs, category, rule/version, validation state, owner và method**; dashboard công khai N/E + V/E + E/U + quality benchmark + pending/unknown, không suy compliance từ một phần scanned.

## 39. Các hiểu lầm thường gặp

| Hiểu lầm | Vì sao sai | Điều nên làm |
| --- | --- | --- |
| “Discovery rate càng thấp càng tốt.” | Có thể ít scan/validate | Đọc cùng coverage/quality |
| “4% SDDR nghĩa 4% assets sensitive.” | New-to-catalog khác prevalence | N/E và V/E riêng |
| “Candidate matches là verified data.” | Regex/ML false positives | Validate/category evidence |
| “Scanner tìm 1000 email nghĩa 1000 assets.” | Một file có nhiều matches | Canonical dedup |
| “Re-scan tạo finding mới.” | Already known sensitive | First verified timestamp |
| “Rename file là source mới.” | Identity/lineage không đổi | Move/version mapping |
| “Backup copy và source là một asset.” | Copy location/retention khác | Source/copy metrics riêng |
| “100% connector coverage là enterprise 100%.” | Unknown sources ngoài inventory | Estate discovery |
| “Không đọc được encrypted ZIP nghĩa sạch.” | Unsupport không là negative | UNKNOWN |
| “Job HTTP 200 nghĩa content scan thành công.” | Có thể chỉ list metadata | Inspection-depth contract |
| “Metadata scan = full data scan.” | Nested/unstructured content chưa thấy | Report sampling/method |
| “OCR no match nghĩa không có PII.” | Decode/language false negatives | QA/unknown |
| “Recall biết qua candidate count.” | Cần independent truth | Benchmark |
| “Precision trên high confidence áp mọi candidates.” | Selection bias | Stratified review |
| “Benchmark recall 90% nghĩa production 90%.” | Benchmark coverage hạn | Scope-qualified claims |
| “New assets là new sensitive data created.” | Chỉ mới phát hiện/categorized | Attribution caveats |
| “Increasing SDDR là data breach tăng.” | Có thể visibility tốt hơn | Source/metric cohorts |
| “Falling SDDR là giảm rủi ro.” | Có thể sensor loss | Coverage and backlog |
| “Đã biết field email nên không cần tìm copies.” | DLQ/AI/CI có bản mới | Copy lineage |
| “Data label PUBLIC do client là đáng tin.” | Client có thể sai/bypass | Trusted catalog |
| “Hash email là anonymous.” | Linkability/re-identification | Context review |
| “Embedding không có text nên không sensitive.” | Source-derived data | Lineage label |
| “AI chỉ là processor ngoài scope.” | Prompt/tool/trace copies | Provider discovery |
| “Data test tự không nhạy.” | Có thể production dump | Provenance |
| “.gitignore bảo vệ secret.” | Disk/history/CI vẫn lưu | Scanner + revoke response |
| “Vendor region đủ chứng minh nơi lưu.” | Logs/support/backup khác | Exact copies/locations |
| “Số bytes là risk severity.” | Credential nhỏ rất nhạy | Context and category |
| “0 finding trong logs = logging an toàn.” | Could be scan blind spots | Content/field contract QA |
| “Finding close nghĩa data xóa.” | Có thể approved/pending | Closure reason states |
| “Source delete nghĩa mọi copies xóa.” | Index/backup/vendor còn | Per-copy reconciliation |
| “Dashboard cần raw match để audit.” | Tạo PII lake mới | Safe metadata evidence |
| “Quét mọi laptop bất kể quyền.” | Employee privacy/authorization | Approved endpoint scope |
| “N/A nên hiển thị 0%.” | Denominator zero | Explicit N/A |
| “Có thể đổi công thức giữa hai quý.” | Trend mất ý nghĩa | Metric version/backfill |
| “Data owners có quyền exclude mọi source.” | Dễ game coverage | Governed exclusion |
| “Scan nhiều tài sản low-risk làm KPI đẹp là đủ.” | High-risk blind spots còn | Stratified coverage |
| “Số new detections là số incidents.” | Authorized data không là violation | Purpose/location review |
| “One-size-fits-all threshold đúng mọi source.” | Risk/mix/seasonality khác | Risk-based baseline |
| “Chỉ cần detector tốt.” | Scope, validation, lifecycle cũng cần | End-to-end metric QA |

## 40. Checklist triển khai và tổng kết

### 40.1. Checklist trước khi công bố Sensitive data discovery rate

- [ ] Có owner của **metric contract** và data governance.
- [ ] Định nghĩa **sensitive categories/labels** có provenance và context.
- [ ] Định nghĩa canonical unit: asset, field, copy hay finding.
- [ ] **New verified sensitive discovery rate = N/E** được ghi rõ.
- [ ] N là **new-to-catalog persisted verified** trong time window.
- [ ] E là unique assets **successfully inspected** theo method contract.
- [ ] U là eligible in-scope inventoried assets, không loại FAILED/UNKNOWN.
- [ ] Zero denominator hiển thị **N/A**.
- [ ] SDDR, prevalence, candidate yield, precision, recall, coverage là series riêng.
- [ ] Có **scope version, window/UTC attribution, source strata và owner**.
- [ ] Late verification/backfill policy có version và audit.
- [ ] Một asset re-scan không bị đếm trùng E hoặc N.
- [ ] Rename/move/alias của sources có canonical mapping.
- [ ] New copy instance khác new source asset.
- [ ] Multiple detectors/categories có normalization và dedup phù hợp.
- [ ] Có trusted inventory từ DB, files, logs, Kafka, CI, AI, SaaS, backups.
- [ ] UNKNOWN/unsupported/encrypted assets được nêu và assign owner.
- [ ] Scanner SUCCESS kiểm đúng permission, source version, method và freshness.
- [ ] Metadata-only và sampled scans không bị gọi exhaustive content scan.
- [ ] Sampling strata/source mix được công bố, không ngoại suy vô căn cứ.
- [ ] Independent benchmark có true negatives và missed positives.
- [ ] Precision/recall ghi rõ unit, category, method và sample-selection limits.
- [ ] OCR/nested/unstructured/AI-derived formats có QA riêng.
- [ ] Pending review không tính verified và có backlog age metrics.
- [ ] Reviewer/owner validation có evidence safe và policy version.
- [ ] Metrics pipeline không giữ raw phone, identity scan, secret hoặc prompt.
- [ ] Dashboard viewer có RBAC; safe asset refs vẫn được bảo vệ.
- [ ] Scan trên employee/dev endpoints/SaaS theo đúng authority.
- [ ] Sensor failures/permission losses trở thành coverage alerts.
- [ ] Discovery spike/drop có annotation về scope/classifier changes.
- [ ] New-to-catalog counts không được hiểu là new sensitive data created.
- [ ] Sensitive finding được đánh giá theo purpose/access/recipient/retention.
- [ ] Authorized sensitive source khác misplaced/overshared copy.
- [ ] Critical credential findings có incident/revocation workflow.
- [ ] Sensitive-in-logs/CI/AI findings liên kết source-side minimization.
- [ ] Derived copies và external processors có lineage/disposition states.
- [ ] Remediation closure chỉ ghi verified trong phạm vi đọc lại được.
- [ ] Legal hold có restricted preservation và quyền riêng.
- [ ] Dashboard có unknowns/pending, không tô xanh từ “no findings”.
- [ ] KPI không dùng để thưởng cho việc tắt scan/giấu assets.
- [ ] SQL/pseudocode được test với synthetic metadata và exact count cases.
- [ ] Có negative tests cho zero denominator, duplicates, stale scans, unknowns.
- [ ] Có negative tests cho wrong tenant, new field, false negative, OCR fail.
- [ ] Có positive tests cho authorized sensitive data và verified remediation.
- [ ] Change control khi detector, schema, source, unit hoặc metric formula đổi.
- [ ] Báo cáo gồm **detection quality, business utility và risk reduction**.

### 40.2. Tổng kết

**Sensitive data discovery rate** là thước đo về **khả năng tìm thấy dữ liệu nhạy cảm trong phạm vi quan sát đã xác định**, không phải thước đo tự động chứng minh bao nhiêu phần trăm dữ liệu toàn doanh nghiệp là nhạy cảm hay hệ thống đã tuân thủ quy định.

Với định nghĩa được sử dụng trong bài, **SDDR mới = số unique assets lần đầu được xác minh sensitive / số unique assets eligible đã kiểm thành công trong kỳ**. Muốn đọc đúng, phải đặt cạnh **verified sensitive prevalence, scan coverage, failed/unattempted/UNKNOWN shares, precision/recall trên benchmark và source mix**. Một tỷ lệ tăng có thể phản ánh coverage tăng; một tỷ lệ giảm có thể phản ánh data minimization hiệu quả hoặc scanner ngừng nhìn thấy dữ liệu.

Mỗi finding cần có **category/label, owner, source và copy lineage, purpose, authorized recipient, retention, verification evidence** để quyết định: **giữ hợp lệ, hạn quyền, mask, loại field thừa, revoke secret, xử lý bản sao quá hạn hoặc điều tra**. Scanner không được biến thành kho raw PII mới và không nên tự xóa dữ liệu có legal hold chỉ để KPI đẹp.

**Ghi nhớ:** **Không đánh đồng số lần detector match, số assets mới verified, tỷ lệ có dữ liệu nhạy và mức độ tuân thủ.** Hãy **định nghĩa rõ N/E và scope/đơn vị/thời gian, bảo vệ mẫu số khỏi missing assets, đo chất lượng bằng ground truth độc lập, báo UNKNOWN trung thực**, rồi gắn discovery findings với **phân loại, tối thiểu hóa, quyền truy cập, retention và disposition có bằng chứng**. Chỉ khẳng định đã bảo vệ hoặc xóa trong **phạm vi thực tế đã được kiểm chứng**.

