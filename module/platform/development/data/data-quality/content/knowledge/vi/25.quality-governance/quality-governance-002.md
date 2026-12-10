# Quản lý thuật ngữ, định nghĩa chỉ số và nguồn chuẩn

Một báo cáo chất lượng dữ liệu hiển thị **“Customer ID completeness: 81,82%”**, nhưng nhóm vận hành lại báo **75%** và nhóm quản trị dữ liệu báo **66,67%**. Ba nhóm không nhất thiết tính sai: có thể nhóm thứ nhất chỉ tính trên bản ghi đã tới hệ thống, nhóm thứ hai tính trên **toàn bộ đơn hàng kỳ vọng**, còn nhóm thứ ba yêu cầu Customer ID **được xác nhận tại nguồn có thẩm quyền**. Sai sót quản trị xuất hiện khi ba tỷ lệ mang **cùng một tên KPI** mà không công bố mẫu số, quy tắc, nguồn chuẩn và thời điểm chốt.

Bài **“Quản lý thuật ngữ, định nghĩa chỉ số và nguồn chuẩn”** thuộc chương **Quản trị chất lượng** trong module **DATA_QUALITY**. Bài trình bày cách tạo **từ điển thuật ngữ nghiệp vụ (*business glossary*)**, **hợp đồng định nghĩa chỉ số (*metric contract*)**, **danh mục nguồn chuẩn (*authoritative source register*)**, cùng quyền sở hữu, vòng đời phê duyệt, lịch sử thay đổi và kiểm soát sử dụng. Người học thực hành **PostgreSQL** và **Java 17** để tái lập kết quả trên cùng một bộ dữ liệu, xác minh mẫu số, snapshot, tính duy nhất và nguồn tham chiếu theo thời điểm.

Phạm vi DATA_QUALITY đánh giá dữ liệu dựa trên **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**, thay vì chỉ kiểm định dạng. Muốn kết quả kiểm có thể giải thích và so sánh qua thời gian, từng khái niệm, quy tắc, KPI và nguồn chuẩn phải có **ngữ nghĩa rõ, phạm vi áp dụng, phiên bản, người chịu trách nhiệm và bằng chứng truy vết**.

> **Nguyên tắc cốt lõi:** Không có một “nguồn chuẩn cho mọi trường hợp” hay một “tỷ lệ đầy đủ” tồn tại độc lập với câu hỏi nghiệp vụ. Cần quản trị **thuật ngữ → phép đo → nguồn dữ liệu → phiên bản theo thời gian → trách nhiệm phê duyệt → bằng chứng thực thi** như một hợp đồng có thể kiểm toán.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **business glossary, data dictionary, data catalog, metric catalog, rule catalog, data contract và nguồn chuẩn**.
2. Thiết kế một thuật ngữ có **tên chuẩn, định nghĩa, loại trừ, ví dụ, đồng nghĩa, owner, phạm vi, hiệu lực và phiên bản**.
3. Xác định **grain** của đối tượng, raw arrival, bản ghi logic, lần đánh giá và finding trước khi tính KPI.
4. Viết **metric contract** có tử số, mẫu số, eligibility, kết quả UNKNOWN, thời gian chốt, snapshot, đơn vị, chiều phân nhóm và quy tắc rounding.
5. Phân biệt **completeness trên dữ liệu đã nhận** với **end-to-end completeness trên dữ liệu kỳ vọng theo manifest**.
6. Chọn nguồn có thẩm quyền theo **khái niệm/thuộc tính, thời kỳ hiệu lực, lĩnh vực nghiệp vụ và mục đích dùng**, không chỉ theo tên hệ thống.
7. Phân biệt **system of record, source of truth, golden record, reference data và derivative/mart**.
8. Xử lý nguồn tham chiếu **thiếu, đến muộn, không nhất quán, xung đột, có nhiều phiên bản** mà không tự biến UNKNOWN thành FAIL hay PASS.
9. Quản lý **valid time, system time, evaluation as-of, publication time**, correction và historical restatement.
10. Thiết kế **RACI, approval workflow, semantic versioning, deprecation và impact assessment**.
11. Áp dụng governance cho **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời** với chỉ số có mẫu số kiểm chứng.
12. Dùng PostgreSQL xây bộ mẫu **12 đơn kỳ vọng, 11 đơn nhận duy nhất, 12 raw arrivals**, đo các KPI 9/12, 9/11 và 8/9.
13. Viết Java 17 tái lập mẫu số và kiểm các invariants bằng **định nghĩa chung, input snapshot được giữ cố định**.
14. Xây lineage từ nguồn → rule → metric → dashboard và phát hiện **semantic drift**.
15. Phát hiện các lỗi quản trị như **đặt tên chỉ số mơ hồ, tự đổi source-of-truth, sửa lịch sử không version, dùng latest reference chấm quá khứ**.
16. Hoàn thành bài tập tình huống, bảng kiểm và mẫu yêu cầu thay đổi hợp đồng chỉ số.

## 2. Vì sao quản trị thuật ngữ là một phần của kiểm soát chất lượng?

Giả sử bốn nhóm nói “số đơn hợp lệ”:

- **Nhóm API:** số raw JSON parse thành công.
- **Nhóm thanh toán:** số order đã đối soát thành công với settlement ledger.
- **Nhóm vận hành:** số order không có bất kỳ quality finding nào.
- **Nhóm sản phẩm:** số đơn trong trạng thái CONFIRMED.

Cả bốn có thể là **bốn khái niệm khác nhau**, không thể gộp bằng một nhãn `valid_orders`. Nếu mỗi nhóm tự tạo công thức, cùng dashboard sẽ chứa những tỷ lệ không thể so, các cảnh báo sai và quyết định khó truy trách nhiệm.

| Vấn đề | Hậu quả | Kiểm soát quản trị |
|---|---|---|
| Thuật ngữ “đơn nhận” không rõ | Đếm raw retry thành đơn mới | Định nghĩa grain + identity |
| “Đầy đủ” không nêu mẫu số | Mất partition nhưng tỷ lệ vẫn tăng | Metric contract + manifest |
| “Khách hàng có thật” không nêu authority | Tham chiếu sai master, nguồn phụ bất đồng | Attribute-level source register |
| Metric dùng latest policy trong lịch sử | KPI của ngày cũ thay đổi âm thầm | Versioned evaluation |
| Nhiều team dùng cùng tên metric khác công thức | Báo cáo mâu thuẫn | Certified metric ID và aliases |
| Rule bị tắt mà dashboard giữ màu xanh | Chỉ số ngừng được kiểm | Rule coverage + self-monitor |
| Reference outage bị xem là “không tìm thấy” | Tăng lỗi giả | UNKNOWN và reference health |
| Sửa bản ghi trực tiếp, không giữ raw | Mất audit và không tái lập | Immutable evidence + corrections |

Chất lượng dữ liệu không chỉ là chạy một truy vấn `IS NOT NULL`. Một KPI đáng tin phải trả lời đủ **“đo gì, trên ai, từ đâu, khi nào, bằng quy tắc nào, ai phê duyệt và phiên bản nào?”**.

## 3. Phân biệt sáu lớp metadata quan trọng

| Lớp | Nội dung quản lý | Ví dụ DATA_QUALITY | Không nên nhầm với |
|---|---|---|---|
| **Business glossary** | Ngữ nghĩa nghiệp vụ và phạm vi sử dụng | “Đơn hàng được xác nhận”, “Customer ID có mặt” | Tên cột vật lý |
| **Data dictionary** | Schema, type, nullable, unit, allowed values | `orders.customer_id TEXT`, `amount_vnd NUMERIC` | Bằng chứng nghiệp vụ chính xác |
| **Data catalog/lineage** | Dataset, owner, path, versions, upstream/downstream | `raw.orders → canonical.orders → quality_metrics` | Chính sách tính KPI |
| **Metric catalog** | Công thức, mẫu số, scope, snapshot, aggregation | `customer_id_present_expected_rate_v1` | Một rule kiểm mỗi record |
| **Rule catalog** | Predicate/expectation và outcome cho entity | `CUSTOMER_ID_PRESENT_v1` | Chỉ số tổng hợp trên population |
| **Source-of-truth register** | Nguồn thẩm quyền theo trường, thời gian, domain | MDM xác nhận Customer ID tại business date | “Nguồn cập nhật gần nhất” |

**Ví dụ liên kết:** thuật ngữ **“Customer ID có mặt”** được định nghĩa trong glossary; rule `CUSTOMER_ID_PRESENT_v1` áp trên một canonical order; metric `customer_id_present_expected_rate_v1` tổng hợp theo order IDs được manifest xác nhận; `customer_master_snapshot_20261209` là nguồn thẩm quyền để làm bước kiểm **tham chiếu** riêng. Một bản có ID không rỗng có thể **PASS completeness nhưng FAIL referential integrity**.

### 3.1. Cùng một tên cột chưa chắc cùng một khái niệm

`customer_id` tại CRM, Payments và Sales API có thể là ba namespace khác nhau:

- CRM dùng `crm_contact_id`; một liên hệ có thể có nhiều tài khoản.
- Payments dùng `payer_account_id`; có thể là tài khoản thanh toán của người khác.
- Sales API dùng `customer_id`; có thể là khóa được hệ nhận đơn tạo trước khi MDM đồng bộ.

Không kết luận có thể JOIN các giá trị bằng nhau nếu chưa có **namespace, quy tắc ánh xạ và thời điểm hiệu lực**. “Cùng kiểu TEXT” chỉ nói về **biểu diễn**, không nói **cùng thực thể**.

## 4. Một thuật ngữ nghiệp vụ đầy đủ phải ghi những gì?

Một bản ghi glossary tối thiểu:

| Trường | Ý nghĩa |
|---|---|
| `term_id` | ID ổn định, không tái sử dụng |
| `canonical_name` | Tên chuẩn dễ hiểu |
| `definition` | Điều kiện cần và đủ khi có thể |
| `domain` | Nhóm nghiệp vụ/chương trình chịu trách nhiệm |
| `scope/inclusions` | Đối tượng, nguồn, trạng thái được tính |
| `exclusions` | Những đối tượng bị loại |
| `examples/counterexamples` | Ca đạt và phản ví dụ |
| `synonyms` | Tên đồng nghĩa đã được duyệt |
| `forbidden_aliases` | Những nhãn dễ gây nhầm |
| `related_terms` | Quan hệ với thuật ngữ khác |
| `owner/steward` | Người quyết định và người duy trì |
| `effective_from/effective_to` | Hiệu lực khái niệm |
| `version/status` | Draft, approved, active, deprecated |
| `evidence/approvals` | Link quyết định nghiệp vụ và reviewer |

### 4.1. Ví dụ thuật ngữ “Đơn hàng kỳ vọng”

~~~yaml
term_id: TERM_EXPECTED_ORDER
canonical_name: "Đơn hàng kỳ vọng trong kỳ"
domain: SalesOrder
definition: >
  Một khóa đơn hàng logic được nguồn SALES_API công bố
  trong manifest đã chốt cho tenant, business date và
  business status thuộc phạm vi hợp đồng.
grain: "tenant_id + order_id + business_version"
included_statuses: [CONFIRMED]
excluded:
  - "Thử nghiệm/synthetic"
  - "Bản raw retry cùng logical key"
  - "Đơn bị hủy trước khi đủ điều kiện theo policy"
authority: "Sales API closed manifest"
valid_time_basis: "business_date in Asia/Ho_Chi_Minh"
owner: "Sales Data Owner"
steward: "Data Governance Steward"
version: "1.0.0"
status: APPROVED
~~~

Đây là **metadata minh họa nằm trong bài**, không phải một tệp cần tạo trong module. Cần quyết định rõ business version của đơn và thời điểm manifest chốt; khi chưa chốt, count chỉ mang trạng thái **provisional**.

### 4.2. Ví dụ và phản ví dụ

- **Được tính:** `O001` là đơn CONFIRMED, tồn tại trong manifest chốt của ngày, tenant T1.
- **Không nhân đếm:** cùng đơn `O008` được giao hai lần do retry với cùng business version.
- **Không tự được tính:** raw `O999` xuất hiện ở consumer nhưng không có trong manifest — phải điều tra unexpected arrival, chưa tự nhận là đơn chính thức.
- **Chưa thể kết luận:** manifest của một partition chưa đóng; không tự coi đơn chưa nhận là missing cuối kỳ.

## 5. Metric contract: công thức không đủ nếu thiếu population

Một metric contract là thỏa thuận **ngữ nghĩa + tính toán + phạm vi + nguồn + chính sách thời gian + chất lượng + trách nhiệm**.

~~~text
metric_id
canonical_name
business_purpose
definition_version
owner, steward, reviewer
entity_grain, logical_key
scope: source, tenant, business status, currency, schema
eligible_population
source_manifest_or_authoritative_denominator
numerator_predicate
denominator_predicate
rule_id + rule_policy_version
required_evaluation_coverage
time_basis: event_at, business_date, timezone, window
snapshot_id, reference_snapshot_id, as_of
unknown/missing/not_applicable policy
dedup/correction policy
aggregation and dimensions
precision, rounding, unit, percent scale
minimum_sample_size, SLO/threshold, severity
lineage to datasets, dashboards and consumers
effective_from, effective_to, approval/status
~~~

Hai KPI có cùng phép `COUNT` nhưng dùng **population khác nhau** là hai metric contracts khác nhau. Không đổi mẫu số rồi giữ nguyên metric ID/version.

### 5.1. Formalize tử số, mẫu số và coverage

Cho `E` là tập **khóa đơn logic kỳ vọng** từ manifest chốt, `R` là tập **khóa đã quan sát duy nhất** trong canonical input, và `P` là tập đơn quan sát có `customer_id` khác NULL/rỗng/blank, với cùng tenant, kỳ, status và policy:

\[
E=\{\text{expected logical order keys}\},
\quad R=\{\text{observed keys}\},
\quad
P=\{k\in R:\operatorname{nonblank}(customer\_id_k)\}.
\]

Ba phép đo khác nhau:

\[
\operatorname{ArrivalCoverage}
=\frac{|E\cap R|}{|E|};
\]

\[
\operatorname{PresenceGivenObserved}
=\frac{|E\cap P|}{|E\cap R|};
\]

\[
\operatorname{PresenceAcrossExpected}
=\frac{|E\cap P|}{|E|}.
\]

Nếu không có expected set hoặc source chưa đóng, KPI thứ nhất và thứ ba **không có mẫu số cuối cùng**, không được tự thay bằng số raw đã nhận. Công thức thứ hai chỉ nói **trong số records quan sát được**, không bao trùm records mất.

### 5.2. Rule outcome không phải raw field flag

Một record có `customer_id='   '` là **không đầy đủ theo policy nonblank** dù khác SQL NULL. Một record có `customer_id='C010'` thì **PASS presence** nhưng vẫn có thể **FAIL referential integrity** nếu `C010` không được authoritative MDM công nhận tại thời điểm nghiệp vụ.

Nếu nguồn tham chiếu unavailable hoặc chưa đóng, **unknown reference verification** phải được tách khỏi **confirmed missing**. Không được gọi một ID “sai” chỉ vì hệ thống không truy được master.

## 6. Nguồn chuẩn: không phải hệ thống gần nhất hoặc dữ liệu mới nhất

Phân biệt các khái niệm:

| Thuật ngữ | Ý nghĩa | Ví dụ |
|---|---|---|
| **System of record (SoR)** | Hệ chịu trách nhiệm ghi nhận và duy trì transaction/event theo domain | Sales API lưu order lifecycle |
| **Source of truth (SoT)** | Nguồn có thẩm quyền cho **một quyết định/thuộc tính** tại scope và as-of xác định | MDM xác nhận identity khách hàng |
| **Golden record** | Bản đại diện hợp nhất theo quy tắc entity resolution | Customer profile chuẩn hóa từ nhiều nguồn |
| **Reference data** | Bảng giá trị/mã/khoảng hiệu lực dùng để đối chiếu | Currency codes, product catalog |
| **Derived mart** | Bảng phục vụ BI đã biến đổi/aggregate | Daily order DQ dashboard |
| **External evidence** | Hóa đơn, hợp đồng, ledger dùng xác minh một sự thật | Settlement ledger cho amount thực thu |

**Một hệ có thể là SoR cho đơn hàng nhưng không phải SoT cho mọi thuộc tính của đơn.** Ví dụ Sales API có thẩm quyền về trạng thái order event; Billing ledger có thẩm quyền về tiền đã settle; MDM có thẩm quyền về customer identity; Product catalog có thẩm quyền về SKU hiệu lực.

### 6.1. Ma trận nguồn có thẩm quyền theo thuộc tính

| Thuộc tính/khái niệm | Authority chính | Điều kiện áp dụng | Nguồn đối chứng |
|---|---|---|---|
| Expected order IDs | Sales API closed manifest | Source + tenant + date + status | Raw ingestion receipts |
| Business order status | Order lifecycle ledger | Event/version effective time | Consumer order mart |
| Customer identity | MDM customer registry | Namespace + customer ID + as-of | CRM mapping |
| Unit price tại giao dịch | Signed quote/contract hoặc price authority theo hợp đồng | SKU, customer tier, effective time | Catalog snapshot |
| Discount hợp lệ | Promotion engine/approved rule | Campaign + eligibility + time | Order payload |
| Paid amount | Settlement/invoice ledger | Payment transaction/currency/as-of | Declared order amount |
| Rule evaluation | Versioned DQ evaluation ledger | Run + entity + policy | Metrics projection |
| Expected KPI denominator | Closed source manifest/eligible population contract | Window/source close | Query receipts and counts |

Đây là **ma trận ví dụ**, không phải quy định chính thức cho một doanh nghiệp cụ thể. Mỗi tổ chức phải xác lập owner, phạm vi, thứ tự ưu tiên và quyền xác minh theo nghiệp vụ thực.


## 7. Đăng ký nguồn chuẩn theo thuộc tính, thời gian và cấp quyết định

Một **source-of-truth register** hữu dụng cần quản lý **phạm vi thẩm quyền**, thay vì một bảng duy nhất `table_name → is_golden`.

| Metadata | Câu hỏi cần trả lời |
|---|---|
| `authority_id` | Quyết định thẩm quyền nào được cấp ID ổn định? |
| `business_term_id / attribute_id` | Thẩm quyền cho khái niệm và thuộc tính nào? |
| `domain, tenant_scope, geography` | Ở lĩnh vực/khu vực/tenant nào? |
| `source_system, dataset, schema` | Nguồn vật lý là gì? |
| `identity_namespace, mapping_rule` | Khóa liên kết từ nguồn cần biến đổi thế nào? |
| `valid_from, valid_to` | Giá trị có hiệu lực từ thời điểm nghiệp vụ nào? |
| `recorded_from, recorded_to` | Khi nào hệ thống biết/ghi nhận phiên bản đó? |
| `source_close / publication watermark` | Dataset đã đủ để kết luận “không có” chưa? |
| `priority / conflict_resolution` | Nếu hai nguồn mâu thuẫn thì ai có quyền quyết định? |
| `freshness SLA / latency` | Dữ liệu nguồn có đến đúng hạn không? |
| `owner, steward, approver` | Ai chịu trách nhiệm và ai phê duyệt? |
| `sensitivity / access policy` | Ai được xem ID, PII hoặc bằng chứng? |
| `quality requirements` | Nguồn chuẩn có được kiểm về đầy đủ, chính xác, duy nhất? |
| `status, version, expiry` | Khi nào thẩm quyền được duyệt/hết hạn? |

**Không có “bản ghi mới nhất luôn đúng”.** Một correction đến ngày 10/12 có thể áp dụng ngược cho sự kiện ngày 09/12; ngược lại, bản master mới nhất có thể chỉ hiệu lực từ ngày 11/12 nên không đúng để đối chiếu order ngày 09/12.

### 7.1. Hai chiều thời gian cần phân biệt

- **Valid time**: giai đoạn giá trị thực sự có hiệu lực trong nghiệp vụ, thường là khoảng nửa mở `[valid_from,valid_to)`.
- **System/recorded time**: giai đoạn phiên bản được hệ thống ghi nhận hoặc biết tới; hữu ích để trả lời “tại lần công bố trước, chúng ta đã biết gì?”.

Ví dụ:

~~~text
customer_id = C004
valid_from = 2026-12-01
valid_to = NULL                     # không có điểm kết thúc đã công bố
recorded_at = 2026-12-03T08:00+07

order_business_date = 2026-12-09
evaluation_as_of = 2026-12-10T09:00+07
reference_snapshot_id = MDM-SNAP-20261210
~~~

Nếu cùng identity có hai hàng effective intervals chồng lấn mà không có policy ưu tiên, không được chọn ngẫu nhiên một hàng bằng `LIMIT 1` rồi gọi là truth. Phải báo **REFERENCE_CONFLICT**, yêu cầu data steward phân xử hoặc áp một tie-break policy đã duyệt và giữ provenance.

### 7.2. Nguồn chuẩn không hoàn chỉnh: phân biệt FAIL và UNKNOWN

| Tình huống | Trạng thái kiểm tham chiếu | Lý do |
|---|---|---|
| Master closed, exhaustive, record ID không tồn tại | **FAIL_REFERENCE_MISSING** | Có chứng cứ vắng mặt trong snapshot có thẩm quyền |
| Master timeout/chưa có snapshot | **UNKNOWN_REFERENCE_UNAVAILABLE** | Không thể xác minh |
| Master chưa source-close, replication đang lag | **UNKNOWN_REFERENCE_INCOMPLETE** | “Chưa thấy” không có nghĩa “không tồn tại” |
| Hai active masters đồng cấp mâu thuẫn | **UNKNOWN_REFERENCE_CONFLICT** hoặc exception | Chưa có authority resolution |
| ID tồn tại nhưng ngoài hiệu lực | **FAIL_REFERENCE_NOT_EFFECTIVE**, nếu policy xác nhận | Có evidence theo valid time |
| ID thuộc namespace khác, chưa có mapping được duyệt | **UNKNOWN_MAPPING** hoặc FAIL theo contract | Không được JOIN trực tiếp |
| ID đúng và một authoritative record hợp lệ | **PASS_REFERENCE** | Tham chiếu thành công |

Đừng dùng một công thức `LEFT JOIN reference ... WHERE reference.key IS NULL` để tự động coi mọi record là lỗi: cần một **control xác nhận snapshot hoàn chỉnh, effective-time scope và quy tắc conflict** trước khi xem kết quả âm là đáng tin.

### 7.3. Khi hai nguồn cùng tuyên bố là chuẩn

Quy trình phân xử:

1. Xác định **thuộc tính chính xác**, không hỏi “nguồn nào đúng cho toàn bộ khách hàng”.
2. Kiểm **phạm vi quyền hạn**: Sales API cho status, MDM cho identity, Billing cho paid amount.
3. So **valid time, recorded time, source freshness và coverage**.
4. Kiểm mapping namespace, correction semantics và effective dates.
5. Kiểm **bằng chứng ngoài hệ** nếu cần, như hợp đồng hoặc ledger.
6. Ghi decision, reviewer, evidence, winner policy và điều kiện hết hạn.
7. Đánh giá downstream impacts và liệu historical KPI có phải restate.
8. Tái kiểm bằng canary/reference conflict fixtures.

Nếu quy tắc ưu tiên thiếu, phải đánh dấu **unresolved conflict**, không lấy nguồn vừa có nhiều bản ghi hơn hoặc vừa cập nhật gần nhất làm chân lý mặc định.

## 8. Quản trị một chỉ số xuyên suốt vòng đời

Một metric có thể đi qua:

~~~mermaid
flowchart LR
  A["Đề xuất thuật ngữ và KPI"] --> B["Steward kiểm semantics, nguồn và grain"]
  B --> C["Owner phê duyệt công thức và thẩm quyền"]
  C --> D["Data engineer triển khai rule + metric"]
  D --> E["Golden examples, SQL/Java, reconciliation"]
  E --> F{"Governance approval"}
  F -- "Chưa" --> G["Trả về sửa định nghĩa"]
  G --> B
  F -- "Đạt" --> H["ACTIVE + version + lineage"]
  H --> I["Monitor adoption, quality, drift"]
  I --> J{"Đổi công thức/phạm vi?"}
  J -- "Có" --> K["Impact assessment + new version"]
  K --> B
  J -- "Không" --> L["Duy trì / deprecate khi cần"]
~~~

### 8.1. Vai trò điển hình

| Vai trò | Trách nhiệm chính | Không nên được phép tự làm |
|---|---|---|
| **Business data owner** | Phê duyệt ngữ nghĩa, mục tiêu, exception và risk | Đổi metric không lưu lịch sử |
| **Data steward** | Bảo trì glossary, kiểm trùng/đồng nghĩa, xử lý conflict | Suy nguồn chuẩn chỉ từ tên cột |
| **Metric owner / Analytics owner** | Định nghĩa công thức, mẫu số, phân nhóm, diễn giải | Gộp hai metric khác định nghĩa dưới một tên |
| **Data engineering** | Áp dụng SQL/Java, lưu snapshots, pipeline và lineage | Tự thay business definition cho dễ query |
| **DQ/rule owner** | Rule applicability, findings, thresholds, evaluation coverage | Coi NOT_EVALUATED là PASS |
| **Source system owner** | Source manifest, master/reference SLA, corrections | Tự xóa raw evidence sau sửa |
| **Risk/Compliance (nếu liên quan)** | Đánh giá tác động, retention/privacy, publication gate | Chỉ xem dashboard không có evidence |
| **Consumer/dashboard owner** | Diễn giải metric version, hiển thị mẫu số và thời gian | Hardcode “mẫu số tiện lợi” riêng |

### 8.2. RACI minh họa

`R = Responsible` (thực hiện), `A = Accountable` (chịu trách nhiệm quyết định), `C = Consulted`, `I = Informed`.

| Công việc | Business owner | Steward | Data Eng | DQ owner | Consumer |
|---|---|---|---|---|---|
| Định nghĩa thuật ngữ | **A** | **R** | C | C | C |
| Chọn authoritative source | **A** | **R** | C | C | I |
| Triển khai metric | C | C | **R** | **A** | I |
| Kiểm hồi quy và coverage | I | C | **R** | **A** | C |
| Thay đổi phiên bản KPI | **A** | **R** | C | C | C |
| Publication/restatement | **A** | C | **R** | C | I |

Đây là **ví dụ phân vai**, không áp đặt sơ đồ tổ chức. Một tổ chức có thể chọn A khác cho triển khai, nhưng mỗi quyết định cần **người chịu trách nhiệm cuối rõ ràng** và tránh tự phê duyệt những thay đổi rủi ro cao.

## 9. Quy chuẩn đặt tên và version của thuật ngữ, rule, metric

Không dùng một tên hiển thị làm khóa định danh. Phân biệt:

- **`term_id`**: `TERM_CUSTOMER_ID_PRESENT`.
- **`rule_id` + policy version**: `CUSTOMER_ID_PRESENT / 1.0.0`.
- **`metric_id` + definition version**: `customer_id_present_expected_rate / 1.0.0`.
- **`reference_source_id` + snapshot**: `CUSTOMER_MDM / MDM-SNAP-20261210`.
- **`evaluation_run_id` + input snapshot**: chạy lại cùng metric trên dữ liệu khác kỳ.
- **`display_name`**: tên báo cáo tiếng Việt, được phép thay hình thức nếu vẫn giữ ngữ nghĩa.

### 9.1. Khi nào cần thay definition version?

| Thay đổi | Có đổi ý nghĩa KPI không? | Hành động |
|---|---|---|
| Sửa lỗi chính tả mô tả, không đổi phạm vi | Không | Metadata revision có audit |
| Thay `COUNT(*)` bằng `COUNT(DISTINCT key)` để sửa sai grain | **Có thể rất lớn** | New definition version, backfill/restate plan |
| Đổi denominator từ observed sang expected | **Có** | **Metric ID hoặc major definition version mới** |
| Cho `customer_id='   '` tính PASS thay vì FAIL | **Có** | Rule + metric semantic version mới |
| Đổi “CONFIRMED” thành “CONFIRMED hoặc PAID” | **Có** | New scope/denominator version |
| Chỉ tối ưu query mà kết quả chứng minh tương đương | Không | Implementation/build version, golden regression |
| Chuyển authoritative source từ MDM sang CRM | **Có thể có** | Authority approval, as-of impact + metric version |
| Đổi rounding từ 2 sang 1 chữ số thập phân hiển thị | Không đổi raw ratio nhưng đổi display contract | Presentation version/metadata, kiểm consumer |
| Đổi tiêu chuẩn tham chiếu “có ID” thành “đang ACTIVE” | **Có** | Rule/metric version mới |
| Đổi threshold cảnh báo từ 98% sang 99% | Không đổi số đo, đổi quyết định alert | **Policy/threshold version** mới |

**Versioning không phải đổi tên file tùy ý.** Nên có ID ổn định, version có hiệu lực theo kỳ, trạng thái duyệt, lịch sử thay đổi và mapping sang dashboards. Có thể dùng semantic versioning (`MAJOR.MINOR.PATCH`) nếu tổ chức định nghĩa rõ thế nào là breaking semantic change; không mặc định mọi patch đều vô hại.

### 9.2. Vòng đời định nghĩa

~~~text
DRAFT → IN_REVIEW → APPROVED → ACTIVE
ACTIVE → DEPRECATED → RETIRED
IN_REVIEW → REJECTED
ACTIVE → CHANGE_REQUEST → NEW_VERSION
~~~

- **DRAFT**: chưa phải contract cho production.
- **APPROVED**: ý nghĩa được ký duyệt, nhưng chưa chắc implementation chạy.
- **ACTIVE**: phiên bản đang được phép dùng trong một scope/time cụ thể.
- **DEPRECATED**: còn đọc được để so lịch sử, không tạo consumer mới.
- **RETIRED**: không dùng cho đánh giá mới, vẫn cần bằng chứng historical nếu retention yêu cầu.

Không ghi đè thuật ngữ/metric version cũ rồi làm dashboard quá khứ tự thay. Nếu sửa quá khứ có chủ đích, thực hiện **restatement** với version, approval và explanation.

## 10. Một metric contract hoàn chỉnh dưới dạng metadata

Ví dụ contract cho **customer ID presence trên toàn bộ đơn kỳ vọng**, không phải tỷ lệ referential integrity:

~~~yaml
metric_id: customer_id_present_expected_rate
definition_version: "1.0.0"
display_name: "Tỷ lệ đơn kỳ vọng có Customer ID"
business_term_ids:
  - TERM_EXPECTED_ORDER
  - TERM_CUSTOMER_ID_PRESENT
dimension: completeness
entity_grain: "tenant_id + order_id + business_version"
scope:
  source: SALES_API
  tenant: T1
  business_status: CONFIRMED
  business_date_timezone: Asia/Ho_Chi_Minh
  synthetic_included: false
denominator:
  source: SALES_API_CLOSED_MANIFEST
  predicate: "eligible logical order keys"
numerator:
  predicate: >
    expected order has a canonical observed version,
    and trim(customer_id) is not empty or null
rule_id: CUSTOMER_ID_PRESENT
rule_policy_version: "1.0.0"
missing_input_policy: "count in denominator, not numerator"
unknown_input_policy: "provisional until source close"
deduplication:
  logical_key: "tenant_id + order_id + business_version"
  retry_policy: "do not count same-version retry twice"
time_basis: "business_date"
source_snapshot_id: "ORDERS-20261209-CLOSED"
result_unit: percent
rounding_display: "HALF_UP, 2 decimals"
aggregation: "ratio of sums, not average of partition rates"
breakdowns: [tenant, business_date, channel]
owner: SalesDataOwner
steward: DataGovernance
implementation_owner: DataEngineering
status: ACTIVE
valid_from: "2026-12-09"
~~~

**Phân biệt metric và rule:** `CUSTOMER_ID_PRESENT` là phép kiểm tại một order; `customer_id_present_expected_rate` tổng hợp kết quả trên **manifest expected keys**. Một nguồn master MDM vẫn cần cho **rule referential integrity riêng**, không phải điều kiện ẩn trong metric presence này.

### 10.1. Bắt buộc định nghĩa xử lý các “điểm méo”

- **Không có manifest chốt:** hiển thị **PENDING/PROVISIONAL**, không tự tính 100% trên observed.
- **Một logical key có hai raw deliveries giống nhau:** một record quan sát, một duplicate transport event.
- **Hai payload khác nhau cùng key/version:** **CONFLICT**, không chọn tùy tiện bản mới nhất.
- **Một đơn được sửa có version mới:** đánh giá theo canonical version và as-of; không đếm cả hai như hai đơn hiện hành.
- **Unknown reference:** tách khỏi numerator PASS của referential rule, không tự coi ID missing nếu master unavailable.
- **Nhiều channel/partition:** tỷ lệ tổng = **tổng numerator / tổng denominator**; không lấy trung bình đơn giản hai phần trăm nếu kích cỡ khác nhau.
- **Mẫu số bằng 0:** kết quả **N/A/NO_ELIGIBLE_RECORDS**, không phải 100% hoặc 0% tùy tiện.
- **Giá trị đã làm tròn:** giữ số đếm gốc và raw decimal ratio; rounding chỉ ở presentation.


## 11. Bộ dữ liệu minh họa: 12 đơn kỳ vọng, 12 raw arrivals

Giả định nguồn **SALES_API** công bố **manifest đã chốt** cho ngày nghiệp vụ **2026-12-09**, tenant **T1** và đơn **CONFIRMED**. Manifest chứa **12 order IDs duy nhất**: sáu đơn WEB, sáu đơn POS. Tất cả các đơn trong ví dụ đều thuộc business version 1; không có correction.

Dữ liệu nhận tại consumer gồm:

- **12 raw arrival rows**, do `O008` được gửi **hai lần cùng payload/version**.
- Chỉ **11 order IDs duy nhất quan sát được**.
- **O012** ở POS có trong manifest nhưng **chưa có arrival**.
- **O003** có `customer_id=SQL NULL`.
- **O009** có `customer_id=''` (chuỗi rỗng).
- Có **9 order IDs đã nhận với customer ID nonblank**.
- `O010` có Customer ID `C010` nhưng **không có trong MDM snapshot đã xác nhận hoàn chỉnh**.
- Tám ID nonblank còn lại có đúng một bản MDM hợp lệ tại business date.

### 11.1. Bảng chi tiết expected vs observed

| Order | Channel | Trong manifest | Raw arrivals | customer_id canonical | Presence rule |
|---|---|---|---:|---|---|
| **O001** | WEB | Có | 1 | C001 | PASS |
| **O002** | WEB | Có | 1 | C002 | PASS |
| **O003** | WEB | Có | 1 | SQL NULL | **FAIL** |
| **O004** | WEB | Có | 1 | C004 | PASS |
| **O005** | WEB | Có | 1 | C005 | PASS |
| **O006** | WEB | Có | 1 | C006 | PASS |
| **O007** | POS | Có | 1 | C007 | PASS |
| **O008** | POS | Có | **2** | C008 | PASS (một đơn logic) |
| **O009** | POS | Có | 1 | Chuỗi rỗng | **FAIL** |
| **O010** | POS | Có | 1 | C010 | PASS presence, **FAIL reference** |
| **O011** | POS | Có | 1 | C011 | PASS |
| **O012** | POS | Có | **0** | Không có input | **MISSING INPUT**, không có rule outcome |

**Ranh giới quan trọng:** `O012` không có evaluation record cho rule presence; không được tạo một **FAIL từ validator chưa chạy**. Tuy nhiên, nếu KPI **end-to-end presence** định nghĩa trên 12 expected keys, `O012` nằm trong **mẫu số và không nằm trong tử số**. Hai kết luận tương thích vì **rule outcome** và **metric population coverage** là hai lớp khác nhau.

### 11.2. Năm KPI khác nhau, mỗi KPI có tên/mẫu số riêng

| Metric contract | Numerator | Denominator | Giá trị |
|---|---:|---:|---:|
| `order_arrival_coverage_v1` | 11 unique expected IDs đã nhận | 12 expected IDs | **91,67%** |
| `customer_id_present_given_observed_v1` | 9 observed IDs có nonblank | 11 expected IDs đã nhận | **81,82%** |
| `customer_id_present_expected_rate_v1` | 9 expected IDs có input nonblank | 12 expected IDs | **75,00%** |
| `customer_ref_valid_among_populated_v1` | 8 nonblank có đúng một MDM record hợp lệ | 9 nonblank đã được kiểm | **88,89%** |
| `reference_verified_across_expected_v1` | 8 expected IDs có identity được MDM xác nhận | 12 expected IDs | **66,67%** |

**Cảnh báo về nhãn:** KPI 66,67% **không phải “customer ID completeness”**; nó đo điều kiện mạnh hơn (**đã có input, có ID nonblank và được nguồn chuẩn xác nhận**). Phải đặt tên rõ.

Cohort theo kênh:

| Channel | Expected | Observed unique | Nonblank | Arrival coverage | Presence given observed | Presence across expected |
|---|---:|---:|---:|---:|---:|---:|
| **WEB** | 6 | 6 | 5 | **100%** | **83,33%** | **83,33%** |
| **POS** | 6 | 5 | 4 | **83,33%** | **80,00%** | **66,67%** |
| **Tổng** | **12** | **11** | **9** | **91,67%** | **81,82%** | **75,00%** |

Tỷ lệ gộp phải tính **\(\sum numerator/\sum denominator\)** (ratio of sums); không lấy trung bình đơn giản phần trăm các cohort trừ khi mẫu số bằng nhau và phép tính được công bố.

### 11.3. Raw retry không đồng nghĩa business duplicate

`O008` có hai arrivals với cùng `tenant_id,order_id,business_version,payload_hash`: một retry idempotent mô phỏng. Có 12 arrivals nhưng chỉ 11 unique logical orders.

\[
\mathrm{ExtraDeliveryRows}=12-11=\boxed{1}.
\]

\[
\mathrm{RetryOverheadShare}=\frac1{12}
\approx\boxed{8{,}33\%}.
\]

8,33% là **tỷ lệ extra raw arrivals**, không phải tỷ lệ business orders bị trùng. Nếu cùng key/version có hai payload hashes khác nhau, cần **conflict quarantine**, không tự chọn bản mới nhất.

## 12. Sáu chiều chất lượng cần ngữ nghĩa và authority riêng

| Chiều | Rule minh họa | KPI phải định nghĩa | Nguồn/chuẩn và nguy cơ |
|---|---|---|---|
| **Đầy đủ** | Customer ID nonblank, expected order tới đủ | Present/expected; observed/expected | Manifest theo source close |
| **Hợp lệ** | Currency thuộc enum, amount là số VND | Valid/eligible evaluated | Schema/currency policy version |
| **Chính xác** | Amount khớp invoice/ledger | Verified correct/comparable | Invoice/ledger as-of |
| **Nhất quán** | Declared total = sum(lines)−discount | Consistent/evaluable | Formula/tax/rounding semantics |
| **Duy nhất** | Không có duplicate logical entity version | Unique canonical entities / logical entities | Idempotency/correction policy |
| **Kịp thời** | Arrival đúng SLA | On-time/expected eligible | Event time/watermark/timezone |

`O010` có `customer_id=C010` nonblank nên **PASS presence**, nhưng theo MDM snapshot có thẩm quyền thì **FAIL referential integrity**. Không cần “sửa” presence KPI để phản ánh lỗi tham chiếu; điều đó làm sai ngữ nghĩa công bố.

### 12.1. Tên hiển thị phải truy được hợp đồng

Các nhãn cần tránh:

- “Valid data %” — không nói rule và population.
- “Missing records %” — thiếu ở source hay checker?
- “Duplicate %” — duplicate raw, business key hay evaluation pairs?
- “Freshness %” — từ event, ingestion hay reference publication?
- “Correct customer %” — đúng theo CRM, MDM hay hồ sơ pháp lý?

Nhãn tốt: **“Tỷ lệ đơn CONFIRMED kỳ vọng có customer_id nonblank — SALES_API T1, theo ngày nghiệp vụ, policy 1.0.0, snapshot CLOSED”**. Trên dashboard có thể hiển thị tên ngắn, nhưng phải truy cập được **metric ID/version, numerator/denominator, time range và authority**.


## 13. Khi nguồn chuẩn tự có lỗi: xác minh mức độ tin cậy

Chỉ vì dataset được gắn `authoritative=true` không có nghĩa nó luôn đúng hoặc đầy đủ. Chính nguồn chuẩn cần kiểm:

- **Uniqueness:** một Customer ID có bao nhiêu active records cùng khoảng hiệu lực? Có overlap không?
- **Completeness:** snapshot có đủ shard/tenant/partition theo manifest không?
- **Validity:** ID, effective dates, currency, status có đúng schema/domain không?
- **Consistency:** phiên bản mới có mâu thuẫn với phiên bản cũ hoặc mapping identity không?
- **Accuracy:** có chứng cứ ngoài nguồn cho các thuộc tính quan trọng không?
- **Timeliness:** nguồn có tới đúng SLA trước kỳ kiểm không?

### 13.1. “Không tìm thấy” trong snapshot incomplete không phải “không tồn tại”

Giả định C010 không có trong MDM **chỉ được kết luận FAIL** vì bài quy ước MDM snapshot **closed/exhaustive** cho T1 và ngày 09/12. Nếu điều kiện ấy không còn đúng:

~~~text
MDM snapshot status = INCOMPLETE
customer_id = C010
lookup result = NOT_FOUND
quality conclusion = UNKNOWN_REFERENCE_INCOMPLETE
~~~

Không có bằng chứng vắng mặt có thẩm quyền. `NOT_FOUND` ở snapshot incomplete không đồng nghĩa `NOT_EXISTS` trong domain.

### 13.2. Hiệu lực theo thời điểm

MDM có hai phiên bản của `C004`:

| Customer ID | Valid from | Valid to (exclusive) | Trạng thái |
|---|---|---|---|
| C004 | 2026-01-01 | 2026-12-01 | LEGACY |
| C004 | 2026-12-01 | NULL | ACTIVE |

Order date **2026-12-09** chỉ match hàng thứ hai. Nếu dùng `ORDER BY updated_at DESC LIMIT 1` không kiểm effective interval, việc chấm dữ liệu tháng 11 bằng master tháng 12 có thể sai.

### 13.3. “Nguồn chuẩn vòng tròn” không xác minh được accuracy

Sai phương pháp:

~~~text
Sales API khai order.customer_id = C010
Sales API tạo bảng known_customer_ids bằng cách DISTINCT
chính các IDs từ order payload
DQ thấy C010 trong bảng này
=> kết luận C010 là đúng khách hàng thật
~~~

Phép kiểm này chỉ chứng minh **một tập tự nhất quán**, không xác minh chính xác. Cần lineage của reference và nguồn độc lập; nếu chưa có, chỉ công bố “ID có mặt” hoặc “phù hợp với danh sách nội bộ”.

## 14. Metadata nhạy cảm và sự phân tách trách nhiệm

Glossary/metric definitions nên dễ tra cứu, nhưng **nguồn tham chiếu và evidence** có thể chứa PII/tài chính nhạy cảm.

| Thành phần | Kiểm soát |
|---|---|
| Định nghĩa thuật ngữ/KPI | Đọc rộng theo quyền nội bộ; sửa cần duyệt |
| Source metadata/lineage | Xem owner/schema/time, không cấp quyền raw mặc định |
| Customer master PII | Least privilege, masking/tokenized join keys |
| Golden reference snapshot | Chỉ reader/service account được phép |
| Quality finding evidence | Lưu reason/path/hash; tránh PII nguyên văn |
| Change approval/audit | Giữ lịch sử bất biến và separation of duties |
| Metric publication | Certified version và consumer contract |
| Correction/restate | Approval, rollback/notification |

Customer IDs `C001`–`C011` trong bài là giả lập. Trong production, không dùng ID nhạy cảm làm canary nếu không có phê duyệt và cách ly.

## 15. Data lineage: từ con số dashboard về chứng cứ

Lineage phải trả lời: một tỷ lệ tính từ **nguồn nào, khi nào, rule/metric version nào và các phép biến đổi nào?**

~~~mermaid
flowchart TD
  A["Sales API closed manifest: 12 expected"] --> B["Population E"]
  C["Raw arrival ledger: 12 arrivals"] --> D["Dedup: 11 observed"]
  D --> E["Presence rule: 9 nonblank"]
  F["MDM snapshot + valid-time"] --> G["Reference rule: 8 verified"]
  E --> G
  B --> H["Expected presence: 9/12"]
  E --> H
  D --> I["Observed presence: 9/11"]
  E --> I
  G --> J["Reference validity: 8/9"]
  K["Catalog + policy approval"] --> H
  K --> I
  K --> J
  H --> L["Certified dashboard + alert"]
  I --> L
  J --> L
~~~

Ba tỷ lệ khác nhau cùng có thể đúng **nếu chúng có metric IDs và contracts khác nhau**. Lỗi là khi cả ba hiển thị dưới cùng nhãn “Customer completeness” không công bố mẫu số.

### 15.1. Metadata gắn với mỗi lần chạy

~~~text
metric_run_id
metric_id, definition_version
business_window_start, business_window_end, timezone
source_manifest_id, source_closed_at
raw_snapshot_id, canonical_snapshot_id
rule_id, rule_policy_version
reference_snapshot_id, reference_health
source_row_count, unique_observed_count
eligible_count, evaluated_count, unknown_count
numerator, denominator, raw_ratio, displayed_ratio
calculated_at, published_at, implementation_build_id
approval_version, owner, consumer_contract_id
~~~

Lưu **tử số và mẫu số** là bắt buộc để tái lập. Không chỉ lưu `75%` vì không biết đó là 9/12, 75/100 hay trung bình đã làm tròn.

## 16. Kiểm tính nhất quán giữa định nghĩa và thực thi

Một contract trong catalog có thể bị triển khai sai trong SQL/Java. Cần kiểm:

| Invariant | Ý nghĩa |
|---|---|
| `numerator <= denominator` với count-based ratio | Chống double count |
| `denominator = manifest unique eligible keys` | Đúng population |
| `observed_keys ⊆ expected_keys` hoặc báo unexpected | Chống lẫn nguồn |
| Một canonical row trên logical key/version | Chống retry inflation |
| `nonblank_count <= unique_observed_count` | Trật tự điều kiện |
| `reference_verified_count <= nonblank_count` | Không kiểm ref cho NULL |
| Mỗi required rule có evaluation hoặc coverage finding | Phát hiện checker bỏ sót |
| `rule_policy_version` phù hợp metric contract | Chống semantic drift |
| `reference_snapshot_id` hiệu lực đúng kỳ | Không dùng latest sai kỳ |
| Tổng numerator/denominator theo cohort bằng tổng | Chống aggregation sai |
| SQL và Java cho cùng counts trên cùng snapshot | Implementation parity |
| Dashboard KPI tính lại từ ledger đúng version | Chống cache/filter drift |

Raw arrivals là 12, nhưng **distinct logical orders=11**. Nếu SQL nhầm dùng `COUNT(*)` raw làm observed denominator, nó có thể ra 9/12=75% — **trùng tình cờ với end-to-end KPI nhưng sai mẫu số và sai phương pháp**. Con số hợp lý không chứng minh định nghĩa đúng.

### 16.1. Metric contract tests cần có ca dương và âm

- **Dương:** all expected arrive, all nonblank, MDM complete → tất cả KPI tương ứng 100%.
- **Âm 1:** một expected ID chưa tới → arrival coverage giảm, conditional presence có thể giữ nguyên.
- **Âm 2:** one customer ID NULL/blank → numerator presence giảm.
- **Âm 3:** một arrival gửi lại → raw count tăng, unique observed không đổi.
- **Âm 4:** reference outage → reference metric UNKNOWN/UNAVAILABLE.
- **Âm 5:** manifest chưa source-close → end-to-end provisional.
- **Âm 6:** hai active MDM rows overlap → REFERENCE_CONFLICT, không nhân numerator.
- **Âm 7:** policy đổi nonblank semantics → version/approval gate báo.
- **Âm 8:** metric group key đổi sai → parity test phát hiện divergence.


## 17. PostgreSQL: dựng manifest và raw arrival ledger

Các ví dụ dưới đây dùng **PostgreSQL**, **TEMP TABLE/VIEW trong cùng một session**, không đọc/sửa production. Chúng mô phỏng nguồn đã chốt và reference snapshot hoàn chỉnh; các trạng thái đóng được **khai báo như test fixtures**, không phải kiểm tra kết nối thật đến Sales API/MDM.

### 17.1. Manifest từ nguồn có thẩm quyền

~~~sql
CREATE TEMP TABLE dq_gov_source_manifest (
    tenant_id TEXT NOT NULL,
    order_id TEXT NOT NULL,
    business_version INTEGER NOT NULL,
    channel TEXT NOT NULL CHECK (
        channel IN ('WEB','POS')
    ),
    business_date DATE NOT NULL,
    business_status TEXT NOT NULL,
    source_system TEXT NOT NULL,
    source_snapshot_id TEXT NOT NULL,
    PRIMARY KEY (tenant_id,order_id,business_version)
);

INSERT INTO dq_gov_source_manifest
 (tenant_id,order_id,business_version,channel,
  business_date,business_status,source_system,
  source_snapshot_id)
VALUES
('T1','O001',1,'WEB','2026-12-09','CONFIRMED',
 'SALES_API','ORDERS-20261209-CLOSED'),
('T1','O002',1,'WEB','2026-12-09','CONFIRMED',
 'SALES_API','ORDERS-20261209-CLOSED'),
('T1','O003',1,'WEB','2026-12-09','CONFIRMED',
 'SALES_API','ORDERS-20261209-CLOSED'),
('T1','O004',1,'WEB','2026-12-09','CONFIRMED',
 'SALES_API','ORDERS-20261209-CLOSED'),
('T1','O005',1,'WEB','2026-12-09','CONFIRMED',
 'SALES_API','ORDERS-20261209-CLOSED'),
('T1','O006',1,'WEB','2026-12-09','CONFIRMED',
 'SALES_API','ORDERS-20261209-CLOSED'),
('T1','O007',1,'POS','2026-12-09','CONFIRMED',
 'SALES_API','ORDERS-20261209-CLOSED'),
('T1','O008',1,'POS','2026-12-09','CONFIRMED',
 'SALES_API','ORDERS-20261209-CLOSED'),
('T1','O009',1,'POS','2026-12-09','CONFIRMED',
 'SALES_API','ORDERS-20261209-CLOSED'),
('T1','O010',1,'POS','2026-12-09','CONFIRMED',
 'SALES_API','ORDERS-20261209-CLOSED'),
('T1','O011',1,'POS','2026-12-09','CONFIRMED',
 'SALES_API','ORDERS-20261209-CLOSED'),
('T1','O012',1,'POS','2026-12-09','CONFIRMED',
 'SALES_API','ORDERS-20261209-CLOSED');

CREATE TEMP TABLE dq_gov_source_control (
    source_snapshot_id TEXT PRIMARY KEY,
    source_system TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    business_date DATE NOT NULL,
    expected_logical_records INTEGER NOT NULL,
    is_closed BOOLEAN NOT NULL,
    closed_at TIMESTAMPTZ NOT NULL
);

INSERT INTO dq_gov_source_control VALUES
('ORDERS-20261209-CLOSED','SALES_API','T1',
 '2026-12-09',12,TRUE,
 TIMESTAMPTZ '2026-12-10 08:00:00+07');
~~~

**Điều kiện quản trị:** phải chứng minh manifest đó do producer/nguồn có thẩm quyền cung cấp, đã chốt tất cả partitions của T1/ngày 09/12. Việc đặt `is_closed=TRUE` trong bài chỉ là **giả định test**.

Kiểm expected population:

~~~sql
SELECT
    COUNT(*) AS manifest_rows,
    COUNT(DISTINCT order_id)
      AS distinct_order_ids,
    COUNT(*) FILTER (WHERE channel='WEB')
      AS expected_web,
    COUNT(*) FILTER (WHERE channel='POS')
      AS expected_pos
FROM dq_gov_source_manifest;
~~~

Kết quả mong đợi: **12, 12, 6, 6**.

### 17.2. Raw arrival ledger, không loại retry trước khi lưu

~~~sql
CREATE TEMP TABLE dq_gov_raw_arrival (
    arrival_id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    order_id TEXT NOT NULL,
    business_version INTEGER NOT NULL,
    channel TEXT NOT NULL,
    business_date DATE NOT NULL,
    business_status TEXT NOT NULL,
    source_system TEXT NOT NULL,
    customer_id TEXT,
    payload_hash TEXT NOT NULL,
    received_at TIMESTAMPTZ NOT NULL
);

INSERT INTO dq_gov_raw_arrival
 (arrival_id,tenant_id,order_id,business_version,
  channel,business_date,business_status,source_system,
  customer_id,payload_hash,received_at)
VALUES
('a001','T1','O001',1,'WEB','2026-12-09',
 'CONFIRMED','SALES_API','C001','hash-001',
 '2026-12-10 07:01:00+07'),
('a002','T1','O002',1,'WEB','2026-12-09',
 'CONFIRMED','SALES_API','C002','hash-002',
 '2026-12-10 07:02:00+07'),
('a003','T1','O003',1,'WEB','2026-12-09',
 'CONFIRMED','SALES_API',NULL,'hash-003',
 '2026-12-10 07:03:00+07'),
('a004','T1','O004',1,'WEB','2026-12-09',
 'CONFIRMED','SALES_API','C004','hash-004',
 '2026-12-10 07:04:00+07'),
('a005','T1','O005',1,'WEB','2026-12-09',
 'CONFIRMED','SALES_API','C005','hash-005',
 '2026-12-10 07:05:00+07'),
('a006','T1','O006',1,'WEB','2026-12-09',
 'CONFIRMED','SALES_API','C006','hash-006',
 '2026-12-10 07:06:00+07'),
('a007','T1','O007',1,'POS','2026-12-09',
 'CONFIRMED','SALES_API','C007','hash-007',
 '2026-12-10 07:07:00+07'),
('a008','T1','O008',1,'POS','2026-12-09',
 'CONFIRMED','SALES_API','C008','hash-008',
 '2026-12-10 07:08:00+07'),
('a009','T1','O009',1,'POS','2026-12-09',
 'CONFIRMED','SALES_API','','hash-009',
 '2026-12-10 07:09:00+07'),
('a010','T1','O010',1,'POS','2026-12-09',
 'CONFIRMED','SALES_API','C010','hash-010',
 '2026-12-10 07:10:00+07'),
('a011','T1','O011',1,'POS','2026-12-09',
 'CONFIRMED','SALES_API','C011','hash-011',
 '2026-12-10 07:11:00+07'),
-- Repeat delivery: same logical key, same payload hash.
('a012','T1','O008',1,'POS','2026-12-09',
 'CONFIRMED','SALES_API','C008','hash-008',
 '2026-12-10 07:12:00+07');
~~~

`payload_hash` ở đây là nhãn giả lập dễ đọc, **không phải SHA-256 thật**. Production cần hash/identity của **full canonical raw payload**, bao gồm các thuộc tính vật lý và policy về ký tự/encoding; không dùng một chuỗi tự đặt để khẳng định hai payload bằng nhau.

~~~sql
SELECT
    COUNT(*) AS raw_arrivals,
    COUNT(DISTINCT (tenant_id,order_id,business_version))
      AS unique_logical_keys,
    COUNT(*) - COUNT(DISTINCT (
      tenant_id,order_id,business_version
    )) AS extra_delivery_rows
FROM dq_gov_raw_arrival;
~~~

Kết quả: **12 raw, 11 unique, 1 extra delivery**.

### 17.3. Phải phát hiện conflicting duplicates trước khi chọn canonical

~~~sql
SELECT
    tenant_id,order_id,business_version,
    COUNT(*) AS arrival_rows,
    COUNT(DISTINCT payload_hash)
      AS distinct_payload_hashes
FROM dq_gov_raw_arrival
GROUP BY tenant_id,order_id,business_version
HAVING COUNT(DISTINCT payload_hash)>1;
~~~

Kỳ vọng **0 rows**. Nếu query có kết quả, cùng logical key/version có nhiều raw payload khác nhau: cần **REVIEW/QUARANTINE/CONFLICT**, không chỉ `DISTINCT ON` để chọn đại một bản rồi bỏ bằng chứng.

Trong demo không có conflict, nên chọn bản nhận sớm nhất làm đại diện retry:

~~~sql
CREATE TEMP VIEW dq_gov_canonical AS
SELECT DISTINCT ON (
    r.tenant_id,r.order_id,r.business_version
)
    r.arrival_id,r.tenant_id,r.order_id,
    r.business_version,r.channel,r.business_date,
    r.business_status,r.source_system,
    r.customer_id,r.payload_hash,r.received_at
FROM dq_gov_raw_arrival AS r
ORDER BY
    r.tenant_id,r.order_id,r.business_version,
    r.received_at,r.arrival_id;
~~~

**Không dùng view này nếu conflict query ở trên trả rows.** Bản được chọn chỉ là đại diện của một idempotent retry; nó không thay thế quy tắc correction có business version/as-of riêng.

### 17.4. Khóa population từ manifest, không khởi đầu bằng raw

~~~sql
CREATE TEMP VIEW dq_gov_population AS
SELECT
    m.tenant_id,m.order_id,m.business_version,
    m.channel,m.business_date,m.business_status,
    m.source_system,m.source_snapshot_id,
    c.arrival_id,
    c.customer_id,
    c.payload_hash,
    (c.arrival_id IS NOT NULL) AS observed,
    (
      c.arrival_id IS NOT NULL
      AND NULLIF(btrim(c.customer_id),'')
          IS NOT NULL
    ) AS customer_id_present
FROM dq_gov_source_manifest AS m
LEFT JOIN dq_gov_canonical AS c
  ON c.tenant_id=m.tenant_id
 AND c.order_id=m.order_id
 AND c.business_version=m.business_version
 AND c.channel=m.channel
 AND c.business_date=m.business_date
 AND c.business_status=m.business_status
 AND c.source_system=m.source_system;
~~~

Chủ ý dùng **LEFT JOIN từ manifest** để `O012` vẫn có một row trong population. Trong production còn phải kiểm những key trùng ID nhưng **khác channel/status/source/time**: chúng cần **unexpected/context conflict** thay vì biến mất khỏi kết quả mà không có giải thích.

~~~sql
SELECT order_id,channel,observed,
       customer_id,customer_id_present
FROM dq_gov_population
ORDER BY order_id;
~~~

Kỳ vọng **12 rows**; `O012 observed=false`; `O003/O009/O012 customer_id_present=false`. Trong ba trường hợp ấy, **O003/O009 có rule FAIL**, còn **O012 không có input nên rule chưa được đánh giá**.

### 17.5. Phát hiện raw không thuộc manifest hoặc sai scope

~~~sql
SELECT
    r.arrival_id,r.tenant_id,r.order_id,
    r.business_version,r.channel,r.business_date
FROM dq_gov_raw_arrival AS r
LEFT JOIN dq_gov_source_manifest AS m
  ON m.tenant_id=r.tenant_id
 AND m.order_id=r.order_id
 AND m.business_version=r.business_version
 AND m.channel=r.channel
 AND m.business_date=r.business_date
 AND m.business_status=r.business_status
 AND m.source_system=r.source_system
WHERE m.order_id IS NULL;
~~~

Kỳ vọng **0 rows**. Nếu có, không ép chúng vào denominator của **expected-order KPI** trước khi xác minh authority: có thể là wrong tenant, wrong date, wrong business status hoặc đơn thật mà manifest bị thiếu.


## 18. PostgreSQL: nguồn chuẩn MDM và effective-time verification

### 18.1. Snapshot control: “không tìm thấy” chỉ có ý nghĩa khi nguồn hoàn chỉnh

~~~sql
CREATE TEMP TABLE dq_gov_reference_control (
    snapshot_id TEXT PRIMARY KEY,
    authority_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    is_closed BOOLEAN NOT NULL,
    is_exhaustive BOOLEAN NOT NULL,
    published_at TIMESTAMPTZ NOT NULL
);

INSERT INTO dq_gov_reference_control VALUES
(
 'MDM-SNAP-20261210',
 'CUSTOMER_MDM_AUTHORITY_V1',
 'T1',
 TRUE,
 TRUE,
 TIMESTAMPTZ '2026-12-10 07:30:00+07'
);
~~~

Trong hệ thật, `closed/exhaustive` phải được xác thực qua **MDM publication manifest**, không phải một flag do cùng consumer tự ghi. Nếu master còn đồng bộ, phép lookup thiếu chỉ trả **UNKNOWN** theo policy.

### 18.2. Dữ liệu reference có phiên bản hiệu lực

~~~sql
CREATE TEMP TABLE dq_gov_customer_mdm (
    snapshot_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    customer_id TEXT NOT NULL,
    valid_from DATE NOT NULL,
    valid_to DATE,
    customer_status TEXT NOT NULL,
    PRIMARY KEY (
      snapshot_id,tenant_id,customer_id,valid_from
    ),
    CHECK (
      valid_to IS NULL OR valid_to>valid_from
    )
);

INSERT INTO dq_gov_customer_mdm
(snapshot_id,tenant_id,customer_id,
 valid_from,valid_to,customer_status)
VALUES
('MDM-SNAP-20261210','T1','C001',
 '2026-01-01',NULL,'ACTIVE'),
('MDM-SNAP-20261210','T1','C002',
 '2026-01-01',NULL,'ACTIVE'),
('MDM-SNAP-20261210','T1','C004',
 '2026-01-01','2026-12-01','LEGACY'),
('MDM-SNAP-20261210','T1','C004',
 '2026-12-01',NULL,'ACTIVE'),
('MDM-SNAP-20261210','T1','C005',
 '2026-01-01',NULL,'ACTIVE'),
('MDM-SNAP-20261210','T1','C006',
 '2026-01-01',NULL,'ACTIVE'),
('MDM-SNAP-20261210','T1','C007',
 '2026-01-01',NULL,'ACTIVE'),
('MDM-SNAP-20261210','T1','C008',
 '2026-01-01',NULL,'ACTIVE'),
('MDM-SNAP-20261210','T1','C011',
 '2026-01-01',NULL,'ACTIVE');
~~~

**Có 9 physical reference rows** nhưng chỉ **8 Customer IDs có thể xác nhận tại 2026-12-09**. `C004` xuất hiện hai lần do effective versions không chồng lấn. `C010` không có trong snapshot.

### 18.3. Tìm valid-time overlap trong authority

~~~sql
SELECT
    a.customer_id,
    a.valid_from AS from_a,
    a.valid_to AS to_a,
    b.valid_from AS from_b,
    b.valid_to AS to_b
FROM dq_gov_customer_mdm AS a
JOIN dq_gov_customer_mdm AS b
  ON a.snapshot_id=b.snapshot_id
 AND a.tenant_id=b.tenant_id
 AND a.customer_id=b.customer_id
 AND a.valid_from<b.valid_from
 AND daterange(a.valid_from,a.valid_to,'[)')
     && daterange(b.valid_from,b.valid_to,'[)')
WHERE a.snapshot_id='MDM-SNAP-20261210';
~~~

Kỳ vọng **0 rows**. Nếu có overlap, không được dùng `LIMIT 1` ngẫu nhiên để tạo PASS; cần kiểm nguyên nhân, role của hai effective versions và conflict-resolution policy. Với hệ bitemporal thực, cần bổ sung **recorded-from/to** và chọn đúng bản đã được biết tại evaluation as-of.

### 18.4. Một reference decision cho mỗi expected order

~~~sql
CREATE TEMP VIEW dq_gov_rule_results AS
SELECT
    p.*,
    'CUSTOMER_ID_PRESENT'::TEXT AS presence_rule_id,
    '1.0.0'::TEXT AS presence_rule_version,
    CASE
      WHEN NOT p.observed THEN 'NOT_EVALUATED_NO_INPUT'
      WHEN p.customer_id_present THEN 'PASS'
      ELSE 'FAIL'
    END AS presence_outcome,
    ctrl.snapshot_id AS reference_snapshot_id,
    ref.active_reference_count,
    CASE
      WHEN NOT p.observed
        THEN 'NOT_EVALUATED_NO_INPUT'
      WHEN NOT p.customer_id_present
        THEN 'NOT_EVALUATED_NO_CUSTOMER_ID'
      WHEN NOT ctrl.is_closed
        OR NOT ctrl.is_exhaustive
        THEN 'UNKNOWN_REFERENCE_INCOMPLETE'
      WHEN ref.active_reference_count=0
        THEN 'FAIL_REFERENCE_MISSING'
      WHEN ref.active_reference_count=1
        THEN 'PASS'
      ELSE 'UNKNOWN_REFERENCE_CONFLICT'
    END AS reference_outcome
FROM dq_gov_population AS p
CROSS JOIN dq_gov_reference_control AS ctrl
LEFT JOIN LATERAL (
    SELECT COUNT(*) AS active_reference_count
    FROM dq_gov_customer_mdm AS m
    WHERE m.snapshot_id=ctrl.snapshot_id
      AND m.tenant_id=p.tenant_id
      AND m.customer_id=p.customer_id
      AND m.valid_from<=p.business_date
      AND (
        m.valid_to IS NULL
        OR p.business_date<m.valid_to
      )
      AND m.customer_status='ACTIVE'
) AS ref ON TRUE
WHERE ctrl.snapshot_id='MDM-SNAP-20261210'
  AND ctrl.tenant_id=p.tenant_id;
~~~

**Điều kiện hidden trong demo:** một snapshot MDM duy nhất, tất cả source keys thuộc T1. Trong production, phải join reference control theo authority/domain, effective snapshot, tenant, namespace và input/evaluation as-of; không dùng cross join nhiều snapshots rồi nhân population.

~~~sql
SELECT
    order_id,channel,customer_id,
    observed,presence_outcome,
    reference_snapshot_id,
    active_reference_count,reference_outcome
FROM dq_gov_rule_results
ORDER BY order_id;
~~~

Kỳ vọng:

- `O003`, `O009`: **presence FAIL**, reference **NOT_EVALUATED_NO_CUSTOMER_ID**.
- `O012`: **presence NOT_EVALUATED_NO_INPUT**, reference tương tự.
- `O010`: presence **PASS**, reference **FAIL_REFERENCE_MISSING**.
- Tám order còn lại: presence PASS và reference PASS, trong đó `O004` match đúng effective row của C004.
- **Không có UNKNOWN** vì control snapshot được định nghĩa complete và không có overlapping active records.

### 18.5. Nếu reference unavailable, cần thay đổi logic kết luận

Trong tình huống outage, không chạy lại `NOT_FOUND` như thể có một snapshot authoritative trống. Phải thay trạng thái reference health bằng **UNKNOWN_REFERENCE_UNAVAILABLE** và **đình hoãn/chặn reference KPI có tính quyết định** theo policy. Một metric ID có hợp đồng “chỉ tính khi MDM complete” không được xuất bản kết quả 0/9 sau outage mà vẫn mang trạng thái FINAL.

## 19. PostgreSQL: tính metrics có tên, mẫu số và đơn vị minh bạch

### 19.1. Bộ counters ở đúng expected-order grain

~~~sql
CREATE TEMP VIEW dq_gov_metric_counts AS
SELECT
    channel,
    COUNT(*) AS expected_orders,
    COUNT(*) FILTER (
      WHERE observed
    ) AS observed_orders,
    COUNT(*) FILTER (
      WHERE presence_outcome='PASS'
    ) AS present_ids,
    COUNT(*) FILTER (
      WHERE presence_outcome='FAIL'
    ) AS missing_id_on_observed,
    COUNT(*) FILTER (
      WHERE presence_outcome='NOT_EVALUATED_NO_INPUT'
    ) AS missing_input_orders,
    COUNT(*) FILTER (
      WHERE reference_outcome='PASS'
    ) AS reference_verified_ids,
    COUNT(*) FILTER (
      WHERE reference_outcome='FAIL_REFERENCE_MISSING'
    ) AS reference_missing_ids,
    COUNT(*) FILTER (
      WHERE reference_outcome LIKE 'UNKNOWN%'
    ) AS reference_unknown
FROM dq_gov_rule_results
GROUP BY channel;
~~~

~~~sql
SELECT
    channel,
    expected_orders,observed_orders,present_ids,
    missing_id_on_observed,missing_input_orders,
    reference_verified_ids,reference_missing_ids,
    reference_unknown
FROM dq_gov_metric_counts
ORDER BY channel;
~~~

Kết quả:

| Channel | Expected | Observed | Present | Missing ID on observed | Missing input | Verified ref | Missing ref | Unknown ref |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| WEB | 6 | 6 | 5 | 1 | 0 | 5 | 0 | 0 |
| POS | 6 | 5 | 4 | 1 | 1 | 3 | 1 | 0 |
| **Total** | **12** | **11** | **9** | **2** | **1** | **8** | **1** | **0** |

Bảng counts **phải được giữ** khi publish KPI. Không chỉ lưu mỗi phần trăm.

### 19.2. Tính KPI tổng bằng ratio of sums, không average of rates

~~~sql
WITH c AS (
    SELECT
      SUM(expected_orders) AS expected_n,
      SUM(observed_orders) AS observed_n,
      SUM(present_ids) AS present_n,
      SUM(reference_verified_ids) AS ref_verified_n,
      SUM(reference_missing_ids) AS ref_missing_n,
      SUM(reference_unknown) AS ref_unknown_n
    FROM dq_gov_metric_counts
)
SELECT
    expected_n,observed_n,present_n,
    ref_verified_n,ref_missing_n,ref_unknown_n,
    ROUND(
      100.0*observed_n/NULLIF(expected_n,0),2
    ) AS arrival_coverage_pct,
    ROUND(
      100.0*present_n/NULLIF(observed_n,0),2
    ) AS presence_given_observed_pct,
    ROUND(
      100.0*present_n/NULLIF(expected_n,0),2
    ) AS presence_across_expected_pct,
    CASE
      WHEN ref_unknown_n>0 THEN NULL
      ELSE ROUND(
        100.0*ref_verified_n/NULLIF(present_n,0),2
      )
    END AS reference_valid_given_populated_pct,
    CASE
      WHEN ref_unknown_n>0 THEN NULL
      ELSE ROUND(
        100.0*ref_verified_n/NULLIF(expected_n,0),2
      )
    END AS reference_verified_across_expected_pct
FROM c;
~~~

Dự kiến:

~~~text
expected_n=12
observed_n=11
present_n=9
ref_verified_n=8
ref_missing_n=1
ref_unknown_n=0
arrival_coverage_pct=91.67
presence_given_observed_pct=81.82
presence_across_expected_pct=75.00
reference_valid_given_populated_pct=88.89
reference_verified_across_expected_pct=66.67
~~~

**Chỉ xuất bản hai reference metrics là FINAL khi reference snapshot closed/exhaustive, input source closed, không còn UNKNOWN/CONFLICT và key-level coverage được đối soát**. Query ở trên minh họa phương pháp tính; production phải kiểm preconditions ở metric orchestration trước khi gắn nhãn FINAL.

### 19.3. Cohort KPI theo channel

~~~sql
SELECT
    channel,
    expected_orders,
    observed_orders,
    present_ids,
    ROUND(
      100.0*observed_orders/
      NULLIF(expected_orders,0),2
    ) AS arrival_pct,
    ROUND(
      100.0*present_ids/
      NULLIF(observed_orders,0),2
    ) AS observed_presence_pct,
    ROUND(
      100.0*present_ids/
      NULLIF(expected_orders,0),2
    ) AS expected_presence_pct
FROM dq_gov_metric_counts
ORDER BY channel;
~~~

Kỳ vọng WEB **100,00 / 83,33 / 83,33**; POS **83,33 / 80,00 / 66,67**.

### 19.4. Ngăn metric được tính “đủ số” dù mất keys

~~~sql
SELECT
    m.tenant_id,m.order_id,m.business_version,
    m.channel
FROM dq_gov_source_manifest AS m
LEFT JOIN dq_gov_canonical AS c
  ON c.tenant_id=m.tenant_id
 AND c.order_id=m.order_id
 AND c.business_version=m.business_version
WHERE c.arrival_id IS NULL;
~~~

Kết quả chỉ có **O012**. Đây là phép kiểm **key-set coverage**; nếu O003 bị mất và một O999 ngoài manifest xuất hiện, raw count vẫn có thể bằng expected 12, nhưng key-set reconciliation sẽ phát hiện hai sai lệch.


## 20. PostgreSQL: quản trị metric contracts và thẩm quyền nguồn

Một bộ quản trị không nên chỉ chứa SQL queries. Nó phải có **metadata với owner, trạng thái, hiệu lực và nguồn có thẩm quyền**. Các bảng dưới là mô hình **TEMP minh họa**; production cần approval, audit và kiểm soát quyền.

### 20.1. Metric catalog theo phiên bản

~~~sql
CREATE TEMP TABLE dq_gov_metric_catalog (
    metric_id TEXT NOT NULL,
    definition_version TEXT NOT NULL,
    metric_title TEXT NOT NULL,
    numerator_definition TEXT NOT NULL,
    denominator_definition TEXT NOT NULL,
    entity_grain TEXT NOT NULL,
    authority_id TEXT NOT NULL,
    rule_policy_version TEXT,
    owner_id TEXT NOT NULL,
    status TEXT NOT NULL CHECK (
      status IN ('DRAFT','IN_REVIEW','APPROVED',
                 'ACTIVE','DEPRECATED','RETIRED')
    ),
    effective_from DATE NOT NULL,
    effective_to DATE,
    PRIMARY KEY (metric_id,definition_version),
    CHECK (
      effective_to IS NULL OR effective_to>effective_from
    )
);

INSERT INTO dq_gov_metric_catalog VALUES
(
 'order_arrival_coverage','1.0.0',
 'Tỷ lệ đơn kỳ vọng đã nhận',
 'Distinct expected keys with canonical arrival',
 'Eligible keys from closed Sales API manifest',
 'tenant_id+order_id+business_version',
 'AUTH_ORDER_MANIFEST_V1',NULL,
 'SalesDataOwner','ACTIVE','2026-12-09',NULL
),
(
 'customer_id_present_given_observed','1.0.0',
 'Customer ID nonblank trên đơn đã nhận',
 'Observed expected keys with nonblank Customer ID',
 'Distinct observed expected order keys',
 'tenant_id+order_id+business_version',
 'AUTH_ORDER_MANIFEST_V1','1.0.0',
 'SalesDataOwner','ACTIVE','2026-12-09',NULL
),
(
 'customer_id_present_expected_rate','1.0.0',
 'Đơn kỳ vọng có Customer ID nonblank',
 'Expected keys with canonical nonblank Customer ID',
 'Eligible keys from closed Sales API manifest',
 'tenant_id+order_id+business_version',
 'AUTH_ORDER_MANIFEST_V1','1.0.0',
 'SalesDataOwner','ACTIVE','2026-12-09',NULL
),
(
 'customer_ref_valid_among_populated','1.0.0',
 'Customer ID populated có MDM reference',
 'Nonblank IDs with exactly one valid MDM record',
 'Distinct observed expected keys with nonblank ID',
 'tenant_id+order_id+business_version',
 'AUTH_CUSTOMER_ID_V1','1.0.0',
 'CustomerDataOwner','ACTIVE','2026-12-09',NULL
),
(
 'reference_verified_across_expected','1.0.0',
 'Đơn kỳ vọng có identity được xác nhận',
 'Expected orders with MDM-verified Customer ID',
 'Eligible keys from closed Sales API manifest',
 'tenant_id+order_id+business_version',
 'AUTH_CUSTOMER_ID_V1','1.0.0',
 'CustomerDataOwner','ACTIVE','2026-12-09',NULL
);
~~~

`numerator_definition` và `denominator_definition` là mô tả có thể đọc; production cần **testable expression IDs, compiled query build hash, SQL/Java implementation version và lineage**, không thực thi tùy ý SQL text từ một ô metadata.

### 20.2. Register cho nguồn thẩm quyền

~~~sql
CREATE TEMP TABLE dq_gov_authority_register (
    authority_id TEXT PRIMARY KEY,
    business_attribute TEXT NOT NULL,
    source_system TEXT NOT NULL,
    dataset_id TEXT NOT NULL,
    tenant_scope TEXT NOT NULL,
    valid_from DATE NOT NULL,
    valid_to DATE,
    source_close_required BOOLEAN NOT NULL,
    owner_id TEXT NOT NULL,
    approval_id TEXT NOT NULL
);

INSERT INTO dq_gov_authority_register VALUES
(
 'AUTH_ORDER_MANIFEST_V1','expected_order_population',
 'SALES_API','ORDERS-CLOSED-MANIFEST','T1',
 '2026-01-01',NULL,TRUE,
 'SalesDataOwner','APPR-001'
),
(
 'AUTH_CUSTOMER_ID_V1','customer_identity_existence',
 'CUSTOMER_MDM','CUSTOMER-MDM-SNAPSHOT','T1',
 '2026-01-01',NULL,TRUE,
 'CustomerDataOwner','APPR-002'
);
~~~

**Authority theo thuộc tính:** Sales API xác định **số đơn kỳ vọng**, MDM xác minh **customer identity**. Không dùng một hệ thống làm nguồn chuẩn cho tất cả fields chỉ vì nó chứa nhiều bảng.

### 20.3. Tìm xung đột/nhãn trùng trước khi certify

~~~sql
SELECT
    metric_title,COUNT(*) AS active_definitions
FROM dq_gov_metric_catalog
WHERE status='ACTIVE'
GROUP BY metric_title
HAVING COUNT(*)>1;
~~~

Kỳ vọng **0 rows** trong demo. Query chỉ tìm nhãn trùng; một governance review còn cần kiểm **hai metric ID có công thức/ý nghĩa tương đương**, hoặc cùng metric ID nhưng hai bản version không tương thích.

Các lỗi phải được đưa vào change review: cùng metric ID nhưng numerator khác và không đổi version; metric vẫn ACTIVE dù authority đã expired; metric DEPRECATED vẫn có consumer mới; metric dùng rule version không tương thích nguồn; nguồn bị đổi nhưng lineage không cập nhật.

## 21. PostgreSQL: assertions cho nguồn, mẫu số và snapshot

Các câu lệnh là **mẫu kiểm thử nếu đưa vào CI/test environment**. Trong bước viết bài này, **chưa thực thi các câu lệnh**.

### 21.1. Manifest closed và số expected keys

~~~sql
SELECT
    c.source_snapshot_id,c.is_closed,
    c.expected_logical_records,
    COUNT(m.order_id) AS manifest_rows,
    COUNT(DISTINCT (
      m.tenant_id,m.order_id,m.business_version
    )) AS manifest_distinct_keys
FROM dq_gov_source_control AS c
LEFT JOIN dq_gov_source_manifest AS m
  ON m.source_snapshot_id=c.source_snapshot_id
 AND m.source_system=c.source_system
 AND m.tenant_id=c.tenant_id
 AND m.business_date=c.business_date
GROUP BY c.source_snapshot_id,c.is_closed,
         c.expected_logical_records;
~~~

Kỳ vọng một row: **is_closed=true, expected=12, manifest_rows=12, distinct_keys=12**. Nếu source chưa chốt hoặc lệch, `presence_across_expected` phải **PROVISIONAL/HOLD**, không FINAL.

### 21.2. Một JOIN reference sai có thể nhân bản record

~~~sql
-- Cố ý sai về phương pháp: không lọc effective interval.
SELECT COUNT(*) AS joined_rows
FROM dq_gov_population AS p
JOIN dq_gov_customer_mdm AS m
  ON m.customer_id=p.customer_id
 AND m.tenant_id=p.tenant_id;
~~~

`C004` có hai effective versions; `COUNT(*)` sau JOIN có thể vượt số orders có reference hợp lệ. Phải lọc **snapshot, tenant, as-of valid-time và status**, rồi xác nhận **một reference match duy nhất mỗi logical order**.

### 21.3. Assertions về đúng grain và counts

~~~sql
WITH c AS (
    SELECT
      COUNT(*) AS expected_n,
      COUNT(*) FILTER (WHERE observed) AS observed_n,
      COUNT(*) FILTER (
        WHERE presence_outcome='PASS'
      ) AS present_n,
      COUNT(*) FILTER (
        WHERE reference_outcome='PASS'
      ) AS verified_n
    FROM dq_gov_rule_results
)
SELECT
    expected_n,observed_n,present_n,verified_n,
    (
      expected_n=12
      AND observed_n=11
      AND present_n=9
      AND verified_n=8
      AND verified_n<=present_n
      AND present_n<=observed_n
      AND observed_n<=expected_n
    ) AS invariant_pass
FROM c;
~~~

Kỳ vọng `invariant_pass=TRUE`. Trong production, số 12/11/9/8 phải lấy từ đúng manifest/snapshot và actuals; chỉ hardcode trong **golden fixture test**.

### 21.4. CI gate cho một fixture ổn định

~~~sql
DO $check$
DECLARE
    n_expected INTEGER;
    n_observed INTEGER;
    n_present INTEGER;
    n_verified INTEGER;
BEGIN
    SELECT
      COUNT(*),
      COUNT(*) FILTER (WHERE observed),
      COUNT(*) FILTER (
        WHERE presence_outcome='PASS'
      ),
      COUNT(*) FILTER (
        WHERE reference_outcome='PASS'
      )
    INTO
      n_expected,n_observed,n_present,n_verified
    FROM dq_gov_rule_results;

    IF n_expected<>12 OR n_observed<>11
       OR n_present<>9 OR n_verified<>8 THEN
        RAISE EXCEPTION
          'Metric regression expected 12/11/9/8 got %/%/%/%',
          n_expected,n_observed,n_present,n_verified;
    END IF;
END
$check$;
~~~

Ngoài test số đếm, cần **key-set reconciliation**: một bản mất và một bản lạ có thể bù nhau về COUNT, nhưng vẫn làm sai population và KPI.


## 22. Chất lượng không đổi nhưng KPI đổi do ngữ nghĩa thay đổi

Giả sử dashboard cũ dùng predicate **`customer_id IS NOT NULL`** (cho phép chuỗi rỗng), còn metric được duyệt yêu cầu **nonblank sau trim**.

Trên cùng 12 expected orders:

- **Policy cũ chỉ yêu cầu non-NULL:** O009 có chuỗi rỗng nhưng vẫn được tính; numerator=10, denominator=12 → **83,33%**.
- **Policy mới yêu cầu nonblank:** O009 không được tính; numerator=9, denominator=12 → **75,00%**.

\[
\Delta_{\mathrm{definition}}
=75{,}00\%-83{,}33\%
\approx\boxed{-8{,}33\ \text{điểm phần trăm}}.
\]

Dữ liệu **không đổi**; định nghĩa đã thay đổi. Không được tuyên bố “chất lượng giảm 8,33 điểm phần trăm” mà không công bố **rule definition change**. Chênh lệch chính xác trước rounding là \(75-83\frac13=-8\frac13\) điểm phần trăm.

Tương tự, nếu tử số là 9 nhưng mẫu số đổi từ **11 observed** sang **12 expected**, tỷ lệ đổi từ **81,82% sang 75,00%**. Đó là **thay đổi metric contract**, không tự động là dữ liệu nguồn xấu đi.

### 22.1. Quy trình đổi phiên bản không phá lịch sử

1. Ghi **change request** với lý do, source/currency/tenant scope, business impact.
2. So current/new numerator và denominator trên **cùng input snapshot**.
3. Phân loại breaking semantic change, config change hoặc optimization không đổi nghĩa.
4. Ghi affected metrics, downstream dashboards, alert policies và consumer owners.
5. Duyệt **new definition version** và effective date; không overwrite bản cũ.
6. Chạy **parallel evaluation** trong giai đoạn chuyển tiếp, giữ cả hai version.
7. Công bố liệu dashboard hiển thị **series tách biệt** hay historical restatement.
8. Nếu restate, phát hành publication generation mới, liên kết bản cũ.
9. Theo dõi drift/parity/notification và rollback.
10. Retire definition cũ khi đã giải quyết consumer migration và retention.

### 22.2. Phân loại nguyên nhân KPI biến động

| Nhóm nguyên nhân | Ví dụ | Bằng chứng cần |
|---|---|---|
| Nguồn thật xấu đi | Producer bỏ ID | Raw + fixed rule/scope |
| Cơ cấu population đổi | Tỷ trọng POS tăng | Cohort counts/weights |
| Định nghĩa metric đổi | Denominator 11 → 12 | Definition versions |
| Rule đổi | Non-NULL → nonblank | Policy hash + golden cases |
| SoT đổi | MDM → CRM | Authority decision + as-of |
| Reference lag/outage | Master thiếu partition | Health + UNKNOWN |
| Checker bỏ sót | Một partition chưa đánh giá | Manifest vs evaluations |
| Dashboard stale | Cache còn kết quả tuần trước | Publication timestamps |

Không coi chênh lệch KPI là chứng cứ nhân quả đầy đủ. Cần **fixed snapshot**, re-evaluation versioned và controls.

## 23. Ngưỡng, SLI và cảnh báo cũng phải được quản trị

**Metric definition** quyết định *đo gì*; **threshold policy** quyết định *khi nào cảnh báo*.

~~~yaml
alert_policy_id: ORDER_CUSTOMER_PRESENCE_SLO
policy_version: "2.0.0"
metric_id: customer_id_present_expected_rate
metric_definition_version: "1.0.0"
scope: "T1/SALES_API/CONFIRMED/daily"
trigger:
  operator: "<"
  threshold_percent: 95.00
required_evidence:
  source_manifest_closed: true
  required_rule_coverage_complete: true
  no_blocking_unknown: true
  min_denominator: 1
severity: HIGH
owner: SalesDataOwner
~~~

Ngưỡng **95% là ví dụ**, không phải tiêu chuẩn chung. Với 9/12=75%, cảnh báo kích hoạt **nếu các điều kiện evidence đã đạt**. Khi manifest chưa đóng hoặc evaluation chưa đủ, phải phát **coverage/monitoring incident** thay vì khẳng định metric FINAL.

### 23.1. Trạng thái KPI tách biệt

- **GOOD/BREACH:** có đủ chứng cứ, so với threshold có ý nghĩa.
- **PROVISIONAL:** source window đang mở, denominator chưa chốt.
- **UNKNOWN/UNTRUSTED:** nguồn, rule coverage hoặc reference không kiểm được.

Không tô xanh `UNKNOWN` bằng `COALESCE(result,100)` và không gọi master timeout là record FAIL nếu chưa có chứng cứ.

### 23.2. Một event kết quả KPI phải tự mô tả

~~~text
metric_id = customer_id_present_expected_rate
definition_version = 1.0.0
business_date = 2026-12-09
tenant_id = T1
source_snapshot = ORDERS-20261209-CLOSED
source_closed = TRUE
rule_policy_version = 1.0.0
numerator = 9
denominator = 12
ratio_raw = 0.75
ratio_display = 75.00%
metric_state = FINAL
alert_policy_version = 2.0.0
alert_state = BREACH
reference_snapshot_id = NOT_REQUIRED_FOR_PRESENCE_METRIC
~~~

Nếu một bản sửa làm tử số thành 10/12, cần **evaluation/publication version mới**, không thay âm thầm giá trị đã công bố mà mất lineage.


## 24. Java 17: tính cùng bộ KPI bằng hợp đồng có kiểu rõ ràng

Ví dụ Java 17 dùng **JDK chuẩn**, không có JSON parser hay kết nối database. Nó nhận dữ liệu synthetic tương đương PostgreSQL và làm bốn việc:

1. Giữ **expected population từ manifest** làm mẫu số thẩm quyền.
2. Khử **idempotent raw retry** trước khi tính observed logical records.
3. Phân biệt **presence** với **reference verification theo business date**.
4. Tính tỷ lệ từ nguyên vẹn counters và assertion để phát hiện bất đồng với SQL.

Mã lưu tên `GovernedMetricsDemo.java` trong project thực hành Java 17. Không cần chạy trong STEP 4; đây là ví dụ thuật toán và bộ assertions có thể tích hợp CI khi xây hệ thống thật.

### 24.1. Java 17 source

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class GovernedMetricsDemo {
    static final LocalDate BUSINESS_DATE =
        LocalDate.of(2026,12,9);

    static final String SOURCE_SNAPSHOT =
        "ORDERS-20261209-CLOSED";

    static final String MDM_SNAPSHOT =
        "MDM-SNAP-20261210";

    record Key(
        String tenantId,
        String orderId,
        int businessVersion
    ) {}

    record Expected(
        Key key,
        String channel,
        LocalDate businessDate
    ) {}

    record Arrival(
        String arrivalId,
        Key key,
        String channel,
        LocalDate businessDate,
        String customerId,
        String payloadHash
    ) {}

    record MdmRecord(
        String tenantId,
        String customerId,
        LocalDate validFrom,
        LocalDate validTo,
        String customerStatus
    ) {
        boolean validAt(LocalDate at) {
            return !validFrom.isAfter(at)
                && (validTo==null || at.isBefore(validTo))
                && "ACTIVE".equals(customerStatus);
        }
    }

    enum RefOutcome {
        PASS,
        FAIL_REFERENCE_MISSING,
        NOT_EVALUATED,
        UNKNOWN_REFERENCE,
        CONFLICT
    }

    record Assessed(
        Expected expected,
        Arrival actual,
        boolean hasCustomerId,
        RefOutcome refOutcome
    ) {
        boolean observed() {
            return actual!=null;
        }
    }

    record Counts(
        int expected,
        int observed,
        int nonblank,
        int referenceVerified,
        int missingInput,
        int missingCustomerId,
        int missingReference,
        int referenceUnknown
    ) {}

    record Metric(
        String metricId,
        String definitionVersion,
        int numerator,
        int denominator
    ) {
        String percentage() {
            if (denominator==0) {
                return "N/A";
            }

            return BigDecimal.valueOf(numerator)
                .multiply(BigDecimal.valueOf(100))
                .divide(
                    BigDecimal.valueOf(denominator),
                    2,
                    RoundingMode.HALF_UP
                )
                .toPlainString() + "%";
        }
    }

    static Key key(String orderId) {
        return new Key("T1",orderId,1);
    }

    static Expected expected(
        String orderId,String channel
    ) {
        return new Expected(
            key(orderId),channel,BUSINESS_DATE
        );
    }

    static Arrival arrival(
        String receipt,
        String orderId,
        String channel,
        String customerId
    ) {
        return new Arrival(
            receipt,
            key(orderId),
            channel,
            BUSINESS_DATE,
            customerId,
            "hash-" + orderId.substring(1)
        );
    }

    static List<Expected> manifest() {
        return List.of(
            expected("O001","WEB"),
            expected("O002","WEB"),
            expected("O003","WEB"),
            expected("O004","WEB"),
            expected("O005","WEB"),
            expected("O006","WEB"),
            expected("O007","POS"),
            expected("O008","POS"),
            expected("O009","POS"),
            expected("O010","POS"),
            expected("O011","POS"),
            expected("O012","POS")
        );
    }

    static List<Arrival> arrivals() {
        List<Arrival> list = new ArrayList<>();

        list.add(arrival("a001","O001","WEB","C001"));
        list.add(arrival("a002","O002","WEB","C002"));
        list.add(arrival("a003","O003","WEB",null));
        list.add(arrival("a004","O004","WEB","C004"));
        list.add(arrival("a005","O005","WEB","C005"));
        list.add(arrival("a006","O006","WEB","C006"));

        list.add(arrival("a007","O007","POS","C007"));
        list.add(arrival("a008","O008","POS","C008"));
        list.add(arrival("a009","O009","POS",""));
        list.add(arrival("a010","O010","POS","C010"));
        list.add(arrival("a011","O011","POS","C011"));

        // Retry đúng same key + same payload + version.
        list.add(arrival("a012","O008","POS","C008"));
        return List.copyOf(list);
    }

    static MdmRecord mdm(
        String customerId,
        String from,
        String to,
        String status
    ) {
        return new MdmRecord(
            "T1",
            customerId,
            LocalDate.parse(from),
            to==null ? null : LocalDate.parse(to),
            status
        );
    }

    static List<MdmRecord> mdmSnapshot() {
        return List.of(
            mdm("C001","2026-01-01",null,"ACTIVE"),
            mdm("C002","2026-01-01",null,"ACTIVE"),
            mdm(
                "C004","2026-01-01",
                "2026-12-01","LEGACY"
            ),
            mdm("C004","2026-12-01",null,"ACTIVE"),
            mdm("C005","2026-01-01",null,"ACTIVE"),
            mdm("C006","2026-01-01",null,"ACTIVE"),
            mdm("C007","2026-01-01",null,"ACTIVE"),
            mdm("C008","2026-01-01",null,"ACTIVE"),
            mdm("C011","2026-01-01",null,"ACTIVE")
        );
    }

    static Map<Key,Expected> expectedKeys(
        List<Expected> manifest
    ) {
        Map<Key,Expected> expected = new LinkedHashMap<>();

        for (Expected row : manifest) {
            if (expected.putIfAbsent(row.key(),row)!=null) {
                throw new IllegalStateException(
                    "Duplicate manifest key: "+row.key());
            }
        }
        return expected;
    }

    static Map<Key,Arrival> canonicalize(
        List<Arrival> raw,
        Map<Key,Expected> manifest
    ) {
        Map<Key,Arrival> result = new LinkedHashMap<>();

        for (Arrival a : raw) {
            Expected declared = manifest.get(a.key());

            if (declared==null) {
                throw new IllegalStateException(
                    "Unexpected source key: "+a.key());
            }

            if (!Objects.equals(
                    a.channel(),declared.channel())
                || !Objects.equals(
                    a.businessDate(),declared.businessDate())) {
                throw new IllegalStateException(
                    "Source context mismatch: "+a.key());
            }

            Arrival previous =
                result.putIfAbsent(a.key(),a);

            if (previous!=null
                && (!Objects.equals(
                        previous.payloadHash(),
                        a.payloadHash())
                    || !Objects.equals(
                        previous.customerId(),
                        a.customerId())
                    || !Objects.equals(
                        previous.channel(),
                        a.channel()))) {
                throw new IllegalStateException(
                    "Conflicting same-version payload: "
                    +a.key());
            }
        }

        return result;
    }

    static boolean nonblank(String raw) {
        // Theo fixture: NULL và chuỗi ASCII blank đều sai.
        // Unicode whitespace cần chung normalization policy.
        return raw!=null && !raw.trim().isEmpty();
    }

    static List<Assessed> assess(
        List<Expected> manifest,
        Map<Key,Arrival> canonical,
        List<MdmRecord> reference,
        boolean mdmClosed,
        boolean mdmExhaustive
    ) {
        List<Assessed> result = new ArrayList<>();

        if (!mdmClosed || !mdmExhaustive) {
            throw new IllegalStateException(
                "Reference health UNKNOWN: not final");
        }

        for (Expected e : manifest) {
            Arrival actual = canonical.get(e.key());
            boolean observed = actual!=null;
            boolean present = observed
                && nonblank(actual.customerId());

            RefOutcome ref = RefOutcome.NOT_EVALUATED;

            if (present) {
                int matches=0;

                for (MdmRecord candidate : reference) {
                    if (candidate.tenantId().equals(
                            e.key().tenantId())
                        && candidate.customerId().equals(
                            actual.customerId())
                        && candidate.validAt(
                            e.businessDate())) {
                        matches++;
                    }
                }

                if (matches==1) {
                    ref=RefOutcome.PASS;
                } else if (matches==0) {
                    ref=RefOutcome.FAIL_REFERENCE_MISSING;
                } else {
                    ref=RefOutcome.CONFLICT;
                }
            }

            if (ref==RefOutcome.CONFLICT) {
                throw new IllegalStateException(
                    "Overlapping reference matches: "
                    +e.key().orderId());
            }

            result.add(
                new Assessed(e,actual,present,ref)
            );
        }

        return List.copyOf(result);
    }

    static Counts aggregate(
        List<Assessed> records,
        String channelFilter
    ) {
        int expected=0,observed=0,nonblank=0;
        int verified=0,missingInput=0;
        int missingCustomer=0,missingReference=0;
        int referenceUnknown=0;

        for (Assessed r : records) {
            if (channelFilter!=null
                && !channelFilter.equals(
                    r.expected().channel())) {
                continue;
            }

            expected++;

            if (!r.observed()) {
                missingInput++;
                continue;
            }

            observed++;

            if (!r.hasCustomerId()) {
                missingCustomer++;
                continue;
            }

            nonblank++;

            switch (r.refOutcome()) {
                case PASS -> verified++;
                case FAIL_REFERENCE_MISSING ->
                    missingReference++;
                case UNKNOWN_REFERENCE ->
                    referenceUnknown++;
                case CONFLICT ->
                    throw new IllegalStateException(
                        "Reference conflict");
                case NOT_EVALUATED ->
                    throw new IllegalStateException(
                        "Unexpected non-evaluated reference");
            }
        }

        return new Counts(
            expected,observed,nonblank,verified,
            missingInput,missingCustomer,
            missingReference,referenceUnknown
        );
    }

    static Metric metric(
        String id,int numerator,int denominator
    ) {
        if (numerator<0 || denominator<0
            || numerator>denominator) {
            throw new IllegalArgumentException(
                "Invalid metric counts: "+id);
        }
        return new Metric(id,"1.0.0",numerator,denominator);
    }

    static void assertCount(
        int actual,int expected,String name
    ) {
        if (actual!=expected) {
            throw new AssertionError(
                name+" expected="+expected
                +" actual="+actual);
        }
    }

    static void reportChannel(
        String label,Counts c
    ) {
        System.out.printf(
            "%s expected=%d observed=%d nonblank=%d " +
            "mdm_verified=%d%n",
            label,c.expected(),c.observed(),
            c.nonblank(),c.referenceVerified()
        );
    }

    public static void main(String[] args) {
        boolean salesManifestClosed=true;
        boolean mdmSnapshotClosed=true;
        boolean mdmSnapshotExhaustive=true;

        if (!salesManifestClosed) {
            throw new IllegalStateException(
                "Expected population provisional");
        }

        List<Expected> sourceManifest=manifest();
        List<Arrival> raw=arrivals();
        Map<Key,Expected> expected =
            expectedKeys(sourceManifest);
        Map<Key,Arrival> canonical =
            canonicalize(raw,expected);

        List<Assessed> evaluated=assess(
            sourceManifest,canonical,mdmSnapshot(),
            mdmSnapshotClosed,mdmSnapshotExhaustive
        );

        Counts all=aggregate(evaluated,null);
        Counts web=aggregate(evaluated,"WEB");
        Counts pos=aggregate(evaluated,"POS");

        int retryExtra=raw.size()-canonical.size();

        assertCount(raw.size(),12,"raw arrivals");
        assertCount(canonical.size(),11,"unique observed");
        assertCount(retryExtra,1,"extra retry rows");
        assertCount(all.expected(),12,"expected");
        assertCount(all.observed(),11,"observed");
        assertCount(all.nonblank(),9,"present IDs");
        assertCount(all.referenceVerified(),8,"MDM verified");
        assertCount(all.missingCustomerId(),2,"blank or null");
        assertCount(all.missingInput(),1,"missing input");
        assertCount(all.missingReference(),1,"missing ref");
        assertCount(all.referenceUnknown(),0,"unknown ref");

        assertCount(web.expected(),6,"WEB expected");
        assertCount(web.observed(),6,"WEB observed");
        assertCount(web.nonblank(),5,"WEB present");
        assertCount(web.referenceVerified(),5,"WEB ref");

        assertCount(pos.expected(),6,"POS expected");
        assertCount(pos.observed(),5,"POS observed");
        assertCount(pos.nonblank(),4,"POS present");
        assertCount(pos.referenceVerified(),3,"POS ref");

        System.out.printf(
            "raw=%d unique_observed=%d retry_extra=%d%n",
            raw.size(),canonical.size(),retryExtra
        );

        reportChannel("ALL",all);
        reportChannel("WEB",web);
        reportChannel("POS",pos);

        List<Metric> metrics=List.of(
            metric(
              "order_arrival_coverage",
              all.observed(),all.expected()),
            metric(
              "customer_id_present_given_observed",
              all.nonblank(),all.observed()),
            metric(
              "customer_id_present_expected_rate",
              all.nonblank(),all.expected()),
            metric(
              "customer_ref_valid_among_populated",
              all.referenceVerified(),all.nonblank()),
            metric(
              "reference_verified_across_expected",
              all.referenceVerified(),all.expected())
        );

        for (Metric m : metrics) {
            System.out.printf(
                "%s@%s=%d/%d=%s%n",
                m.metricId(),
                m.definitionVersion(),
                m.numerator(),
                m.denominator(),
                m.percentage()
            );
        }
    }
}
~~~

### 24.2. Kết quả kỳ vọng

~~~text
raw=12 unique_observed=11 retry_extra=1
ALL expected=12 observed=11 nonblank=9 mdm_verified=8
WEB expected=6 observed=6 nonblank=5 mdm_verified=5
POS expected=6 observed=5 nonblank=4 mdm_verified=3
order_arrival_coverage@1.0.0=11/12=91.67%
customer_id_present_given_observed@1.0.0=9/11=81.82%
customer_id_present_expected_rate@1.0.0=9/12=75.00%
customer_ref_valid_among_populated@1.0.0=8/9=88.89%
reference_verified_across_expected@1.0.0=8/12=66.67%
~~~

### 24.3. Ranh giới học thuật và production hóa

- Mã dùng `trim()` cho **khoảng trắng ASCII trong fixture**; SQL `btrim()` và Java `trim()` không hoàn toàn tương đương với mọi Unicode. Production phải thống nhất normalization policy, dùng golden Unicode cases và version hóa thay đổi.
- `payload_hash` là synthetic label, không phải cryptographic evidence. Production cần hash bytes/payload, canonicalization semantics và chống collision.
- `Map<Key,Arrival>` giữ một đại diện cho idempotent retry; khi cùng business key/version có payload khác, chương trình **reject** thay vì tự chọn winner.
- `mdmClosed` và `mdmExhaustive` trong ví dụ được set TRUE để mô phỏng source; production phải đọc **trusted source publication metadata**. Nếu reference unavailable, giữ `UNKNOWN`/HOLD, không báo `FAIL_REFERENCE_MISSING` giả.
- Chương trình **không xác nhận nguồn master thực** và không chạy Java code trong giai đoạn soạn bài này.
- `BigDecimal` chỉ dùng cho **phần trăm hiển thị**; số tiền trong production cần decimal chính xác, unit/rounding policy riêng.
- Kết quả Java và SQL mô phỏng cùng logic. Muốn kiểm parity thực phải chạy trên cùng immutable snapshot, kiểm exact key sets/outcomes, không chỉ vài counters đã hardcode.
- Khi có nhiều tenants, source systems, business versions hoặc reference snapshots, phải đưa đầy đủ chúng vào key và authority selection; không hardcode T1/2026-12-09 như fixture.


## 25. Tình huống quản trị: yêu cầu đổi nguồn chuẩn từ MDM sang CRM

Giả sử nhóm Sales đề xuất: “MDM cập nhật chậm, hãy lấy Customer ID từ CRM làm nguồn chuẩn vì CRM có nhiều records hơn và dashboard sẽ đạt tỷ lệ cao hơn.” Đề xuất này **chưa đủ cơ sở** để đổi authority. Cần xác định rõ **khái niệm nào** đang được xác minh và **nguồn nào có quyền xác nhận**.

### 25.1. Mẫu change request

~~~text
change_id: GOV-SOT-CUSTOMER-20261210-01
term: Customer Identity
affected_attribute: customer_id
current_authority: CUSTOMER_MDM / authority V1
proposed_authority: CRM / pending review
reason: MDM latency and source records not found
scope: tenant T1, SALES_API orders, date windows
current_metric_ids:
  customer_ref_valid_among_populated
  reference_verified_across_expected
proposed_effective_from: NOT_APPROVED
evidence_required:
  CRM record provenance
  ID namespace mapping accuracy
  overlapping/time-validity checks
  MDM vs CRM conflict sample
  snapshot completeness and freshness
  consumer/report impact
  replay on fixed data snapshot
owner: CustomerDataOwner
steward: DataGovernance
approvers: BusinessOwner, Security/Compliance if applicable
status: IN_REVIEW
~~~

**Không đổi nguồn chuẩn chỉ vì kết quả KPI “xanh hơn”.** Cần chứng minh CRM thực sự có thẩm quyền cho identity, hoặc xác định đây chỉ là **nguồn dự phòng để thu thập evidence**, chưa đủ để đưa ra kết luận FINAL.

### 25.2. Thẩm định bằng tập đối chiếu

Trên tập Customer ID cùng scope/time:

| Nhóm | Ý nghĩa | Hành động |
|---|---|---|
| Có cả MDM và CRM, cùng identity | Hai nguồn đồng thuận | Kiểm provenance và sample |
| Có MDM, CRM không có | CRM có thể incomplete | Không tự downgrade MDM |
| MDM không có, CRM có | Có thể CRM mới hơn, hoặc CRM ghi contact chưa verified | Điều tra effective time/authority |
| Cả hai có nhưng identity khác | Conflict | Steward xử lý, giữ audit |
| Cả hai unavailable | UNKNOWN | Không tự PASS |
| MDM có record mới sau source close | Correction/restatement | Versioned reassessment |

**Không dùng CRM presence làm chứng cứ “MDM sai”** nếu CRM được sinh từ cùng upstream; đối chiếu phải kiểm lineage và quyền xác nhận thực tế. Kết luận sau review có thể là: cải thiện SLA đồng bộ MDM, bổ sung exception workflow, dùng CRM như **reference auxiliary** hoặc chính thức chuyển authority theo thuộc tính và hiệu lực. Những kết luận này có hệ quả governance khác nhau.

### 25.3. Khi thay nguồn chuẩn đã được duyệt

Quy trình:

1. Chốt authority scope, mapping, effective date và conflict-resolution policy mới.
2. Ghi authority decision/version, data owner approval và nguồn evidence.
3. Mở **shadow validation**: chạy MDM cũ và CRM mới trên **cùng raw input snapshot**, không overwrite historical findings.
4. So matched/reference outcomes, thiếu, conflict, UNKNOWN và **coverage** theo source/tenant/time.
5. Cập nhật rule/metric definition versions nếu ngữ nghĩa hoặc mẫu số/điều kiện thay đổi.
6. Chạy regression SQL/Java và boundary tests (IDs mới, inactive, effective interval, source outage).
7. Cập nhật lineage, dashboard labels và consumers; định nghĩa liệu metric series có breakpoint.
8. Duyệt policy về historical restatement; nếu sửa quá khứ, giữ **bản công bố trước và sau**.
9. Monitor new authority health, conflicts, freshness, missing IDs sau rollout.
10. Chỉ retire authority cũ khi đủ dữ liệu/evidence và hết rollback/replay horizon.

**Change outcome phải có trạng thái:** `APPROVED`, `REJECTED` hoặc `REQUIRES_MORE_EVIDENCE`. Không cho một người vận hành tự thay cấu hình reference URL rồi coi đó là quyết định quản trị.

## 26. Những sai lầm thường gặp khi quản lý thuật ngữ, chỉ số và nguồn chuẩn

| Sai lầm | Vì sao nguy hiểm | Cách phòng |
|---|---|---|
| Dùng tên cột làm business definition | Field giống tên nhưng khác domain | Glossary term ID + scope |
| Dùng một “customer master” cho mọi nhu cầu | Authority khác giữa identity, billing, contact | Attribute-level SoT |
| Mọi người cùng sửa từ điển không duyệt | Thuật ngữ drift | Owner + steward + review |
| Một tên KPI cho nhiều denominator | Số liệu mâu thuẫn dù query đúng | Certified metric IDs |
| Không nêu entity grain | Retry/finding count làm nhân bản | Logical key + dedup policy |
| Đếm raw arrivals làm expected population | Mất source records bị che | Independent manifest |
| Dùng `COUNT(*)` sau JOIN MDM SCD2 | Một ID có nhiều effective versions | Temporal join + uniqueness |
| Khai `COUNT(DISTINCT)` mà không giữ raw | Mất chứng cứ duplicate/conflict | Immutable raw + canonical |
| Thiếu value hoặc có chuỗi trống được coi là PASS | Completeness sai | Nonblank semantics + tests |
| Dùng MDM current kiểm đơn tháng trước | Sai valid time | Reference snapshot + effective interval |
| Chọn `updated_at DESC LIMIT 1` làm truth | Che conflicting records | Conflict decision, no arbitrary winner |
| Master chưa chốt nhưng lookup không thấy là FAIL | False rejection | UNKNOWN + source-close gate |
| MDM outage nhưng dashboard báo 0% | Nhầm missing reference với missing source | UNKNOWN/UNTRUSTED |
| Nguồn chuẩn cũng được tính từ same source field | Circular confirmation | Independent authority/lineage |
| Không version khi sửa formula | Lịch sử tự thay đổi | Definition versions/restatement |
| Đổi alert threshold nhưng không audit | Incident behavior drift | Alert policy version |
| Tự sửa KPI để đạt mục tiêu | Metric gaming | Approval và independent evidence |
| Trộn corrections với new orders | Denominator sai | Business version/as-of |
| Không kiểm missing evaluations | Checker lỗi nhưng PASS-rate cao | Required rule coverage |
| Dùng average of percentages | Sai tỷ lệ tổng khi sample sizes khác | Ratio of sums |
| Không định nghĩa N/A khi denominator=0 | Chia 0 hoặc báo 100% tùy ý | Explicit undefined policy |
| Làm tròn quá sớm | Tổng và cohort lệch | Lưu nguyên counts/decimal |
| Không ghi timezone/source close | Dùng sai kỳ, late arrivals | Window contract |
| Không ghi provenance của master | Không chứng minh accuracy | Authority/evidence links |
| Nhầm SoR với SoT | Hệ ghi nhận sự kiện bị coi là authority mọi field | Per-attribute decision |
| Không đánh giá tác động consumer khi đổi metric | Dashboard/cảnh báo gãy ngữ nghĩa | Change-impact mapping |
| Đổi dữ liệu raw để làm KPI đẹp | Mất audit, reference inconsistency | Correction version và approval |
| Không bảo vệ PII trong findings | Lộ dữ liệu khách hàng | Masking, least privilege |
| Không có người phụ trách source | Reference stale không ai xử lý | Owner/SLA/escalation |
| Không kiểm metric SQL/Java parity | Hai engine cùng tên metric ra khác tỷ lệ | Golden snapshots + contract tests |
| Retire old version quá sớm | Không tái lập lịch sử | Retention/replay policy |

### 26.1. Bốn câu hỏi kiểm tra trước khi tin một KPI

1. **Population:** Có bằng chứng độc lập về số records kỳ vọng, entity grain và source close không?
2. **Semantics:** Metric ID/version, numerator, denominator, exclusions, timezone, unit và rule policy có rõ không?
3. **Authority:** Nếu kiểm chính xác/tham chiếu, nguồn chuẩn có quyền cho thuộc tính ấy tại as-of không và snapshot có hoàn chỉnh không?
4. **Reproducibility:** Có thể chạy lại SQL/Java trên cùng input/manifest/reference snapshots và ra đúng số counts không?

Nếu một trong bốn chưa trả lời được, metric cần hiển thị **thiếu chứng cứ hoặc provisional** thay vì được diễn giải như con số chất lượng đã xác minh.


## 27. Bài tập thực hành: xây metric contract cho một nguồn thứ hai

Một công ty khác có **10 order IDs kỳ vọng** trong manifest đã đóng của tenant T2, ngày nghiệp vụ 2026-12-09, status CONFIRMED. Tất cả orders đều thuộc một business version, schema và rule policy thống nhất. Có hai kênh WEB/POS, mỗi kênh **5 orders kỳ vọng**.

### 27.1. Dữ liệu bài tập

| Order | Channel | Trong manifest | Số raw arrivals | customer_id | Reference tại MDM snapshot closed |
|---|---|---|---:|---|---|
| **A01** | WEB | Có | 1 | U001 | Có, valid |
| **A02** | WEB | Có | 1 | U002 | Có, valid |
| **A03** | WEB | Có | 1 | SQL NULL | Không kiểm ref |
| **A04** | WEB | Có | 1 | U004 | Có, valid |
| **A05** | WEB | Có | 1 | U005 | Có, valid |
| **A06** | POS | Có | 1 | U006 | Có, valid |
| **A07** | POS | Có | **2** | U007 | Có, valid |
| **A08** | POS | Có | 1 | Chuỗi rỗng | Không kiểm ref |
| **A09** | POS | Có | 1 | U009 | **Không tồn tại trong MDM** |
| **A10** | POS | Có | **0** | Không có input | Không kiểm ref |

Hai deliveries của **A07** có cùng tenant, order ID, business version và payload hash. MDM snapshot **đã chốt, exhaustive, không có overlap hiệu lực, cùng namespace**. Không có unknown reference trong bộ bài tập trừ các tình huống giả định được nêu riêng ở câu hỏi.

### 27.2. Câu hỏi

1. Giải thích khác biệt giữa **business glossary** và **data dictionary** bằng ví dụ Customer ID.
2. Tại sao `customer_id TEXT NOT NULL` không đủ để định nghĩa completeness “có ID”?
3. Phân biệt metric contract, rule catalog và source-of-truth register.
4. Chỉ ra grain của raw arrival, business order, rule evaluation và KPI.
5. Có bao nhiêu expected logical orders?
6. Có bao nhiêu raw arrival rows và bao nhiêu unique observed orders?
7. Có bao nhiêu duplicate extra delivery rows, tại order nào?
8. Tỷ lệ raw retry overhead trên raw arrivals là bao nhiêu?
9. Có bao nhiêu observed orders có Customer ID nonblank?
10. Có bao nhiêu observed orders có missing/blank Customer ID? Có bao nhiêu expected IDs chưa tới?
11. Tính **arrival coverage** trên expected population.
12. Tính **Customer ID presence among observed**.
13. Tính **Customer ID presence across expected**.
14. Tính **reference validity among populated Customer IDs**.
15. Tính **reference-verified across expected**.
16. Tính các counts và tỷ lệ arrival/presence ở WEB và POS riêng.
17. Vì sao không lấy trung bình đơn giản hai tỷ lệ presence given observed ở WEB/POS?
18. A09 là FAIL ở rule presence hay rule referential integrity?
19. A10 có phải FAIL ở rule presence của validator khi chưa có input không? Có bị tính vào mẫu số end-to-end không?
20. Giải thích vì sao raw count=expected count không chứng minh đã đủ dữ liệu.
21. Nếu MDM snapshot chưa source-close, outcome của A09 nên là gì?
22. Nếu hai MDM rows của U004 có valid intervals overlap, phải xử lý thế nào?
23. Nếu đổi rule từ nonblank sang chỉ non-NULL, numerator presence across expected thay đổi ra sao?
24. Nếu denominator presence đổi từ expected sang observed nhưng numerator giữ nguyên, đó có phải cùng metric version không?
25. Nếu một source khác gửi thêm order A11 không có trong manifest chốt, có được tự đưa A11 vào denominator không?
26. Nếu A07 retry có payload khác nhưng cùng business version, có còn được dedup im lặng không?
27. Nếu một record từ 2026-11-20 bị đối chiếu bằng customer master current 2026-12-10, điều kiện thời gian nào có thể sai?
28. Viết SQL phác thảo tìm expected orders chưa có canonical arrivals.
29. Viết SQL phác thảo đếm customer ID nonblank trên **distinct logical orders**, không trên raw arrivals.
30. Viết SQL phác thảo kiểm overlap valid-time ở customer master.
31. Trong metric contract, nêu ít nhất 15 trường quan trọng để có thể tái lập kết quả.
32. Nêu ba lý do một snapshot authoritative có thể phải trả UNKNOWN thay vì FAIL khi lookup không thấy key.
33. Nếu cùng metric ID nhưng đổi numerator từ 7 sang 8 bằng policy nới lỏng, có cần version không? Vì sao?
34. Nếu alert threshold thay 95% → 90% nhưng metric không đổi, cần version hóa lớp nào?
35. Nêu ít nhất bốn vai trò trong việc phê duyệt thay source-of-truth từ MDM sang CRM.
36. Nêu một quy trình thay nguồn chuẩn an toàn, không làm mất khả năng so sánh lịch sử.
37. Khi tất cả 10 expected arrive và có nonblank ID, có thể tự kết luận 100% customer accuracy không?
38. Nếu phép đo trong dashboard cho 70% còn báo cáo khác 77,78%, cần xác minh những gì trước khi nói một bên sai?
39. Nếu một data mart được xây từ chính Sales API có danh sách U009, nó có đủ làm oracle xác nhận U009 là khách hàng thật không?
40. Đề xuất các **golden tests** để một implementation SQL và một implementation Java 17 cho cùng kết quả.
41. Nếu policy yêu cầu denominator đủ source-close nhưng source đang mở, nên hiển thị trạng thái KPI nào?
42. Phác thảo checklist hậu kiểm khi phát hành định nghĩa metric mới và historical restatement.

## 28. Đáp án gợi ý và giải thích

### 28.1. Thuật ngữ, grain và source

**Câu 1.** Business glossary ghi **“Customer ID là định danh khách hàng do authority MDM xác nhận trong một namespace và thời kỳ”**, hoặc một thuật ngữ “Customer ID có mặt” chỉ kiểm nonblank. Data dictionary ghi cột vật lý `orders.customer_id TEXT`, nullable, charset và constraint. Schema **không tự nói** thuộc tính đó tương ứng customer entity nào.

**Câu 2.** `TEXT NOT NULL` vẫn cho phép chuỗi `''` hoặc `'   '`; nó cũng không chứng minh ID tồn tại tại MDM. Completeness nonblank cần rule có normalization policy; referential accuracy cần authority khác.

**Câu 3.** Metric contract định nghĩa phép đo tổng hợp/numerator/denominator; rule catalog định nghĩa predicate và outcome tại entity grain; source-of-truth register xác định nguồn có thẩm quyền **cho thuộc tính, domain và as-of**.

**Câu 4.** Raw arrival grain là một delivery/receipt ID. Business order grain là `(tenant,order_id,business_version)`. Rule evaluation grain là `(run,order_key,rule_id,policy_version)`. KPI grain là `(metric_id,definition_version,window,scope,snapshot)` với tử số/mẫu số trên population đã chọn.

### 28.2. Tính số record và các mẫu số

**Câu 5.** Expected logical orders = **10**, theo A01–A10 từ closed manifest.

**Câu 6.** Raw arrivals: WEB có 5, POS có 5 (A06,A07 hai lần,A08,A09), tổng **10 raw rows**. Unique observed keys = **9** vì A07 retry và A10 missing.

**Câu 7.** **1 duplicate extra raw row**, ở `A07`; không nhân bản business order.

**Câu 8.** Retry overhead share \(1/10=\boxed{10\%}\) trên raw arrivals; không gọi 10% business orders bị duplicate.

**Câu 9.** Nonblank Customer IDs = **7**: A01, A02, A04, A05, A06, A07, A09.

**Câu 10.** Missing/blank ID trong **observed** = **2** (A03 NULL, A08 empty); missing input expected = **1** (A10). Không gọi A10 là rule FAIL khi chưa có evaluation.

**Câu 11.** Arrival coverage:

\[
\frac9{10}=\boxed{90\%}.
\]

**Câu 12.** Presence among observed:

\[
\frac7{9}\approx\boxed{77{,}78\%}.
\]

**Câu 13.** Presence across expected:

\[
\frac7{10}=\boxed{70\%}.
\]

**Câu 14.** Có **6 nonblank IDs** được MDM xác nhận, một `U009` không tồn tại:

\[
\frac67\approx\boxed{85{,}71\%}.
\]

**Câu 15.** Reference-verified across expected:

\[
\frac6{10}=\boxed{60\%}.
\]

Đây không phải presence KPI vì đã bao gồm điều kiện authority verification.

**Câu 16.** Phân tích theo kênh:

| Cohort | Expected | Observed unique | Nonblank | MDM verified | Arrival coverage | Presence observed | Presence expected |
|---|---:|---:|---:|---:|---:|---:|---:|
| WEB | 5 | 5 | 4 | 4 | **100%** | **80%** | **80%** |
| POS | 5 | 4 | 3 | 2 | **80%** | **75%** | **60%** |
| Tổng | **10** | **9** | **7** | **6** | **90%** | **77,78%** | **70%** |

**Câu 17.** Trung bình đơn giản của 80% và 75% là **77,5%**, trong khi tỷ lệ đúng trên tập observed là \((4+3)/(5+4)=7/9≈77,78\%\). Hai cohort có denominator 5 và 4, nên phải dùng **ratio of sums** hoặc weighted average theo denominator.

### 28.3. Rule outcomes và authority

**Câu 18.** A09 `customer_id=U009` nonblank nên **PASS presence**. Vì MDM closed/exhaustive không có U009, A09 **FAIL_REFERENCE_MISSING** theo quy tắc referential integrity. Không biến nó thành presence FAIL.

**Câu 19.** A10 **chưa được validator đánh giá**, nên outcome presence là **missing evaluation/NOT_EVALUATED_NO_INPUT** theo hệ thống lưu trạng thái, không phải FAIL từ một rule đã chạy. Nhưng A10 vẫn ở denominator **10 expected** và không ở numerator **7 nonblank** của end-to-end metric.

**Câu 20.** Có **10 raw arrivals và 10 expected**, nhưng một raw của A07 bị lặp, còn A10 chưa đến. Hai sai lệch bù nhau về COUNT, trong khi key-set coverage chỉ đạt **9/10**.

**Câu 21.** `UNKNOWN_REFERENCE_INCOMPLETE` (hoặc trạng thái tương đương), không coi U009 bị xác nhận không tồn tại. Chỉ có một `NOT_FOUND` tạm thời, thiếu evidence về vắng mặt trong nguồn authoritative đã chốt.

**Câu 22.** Báo **REFERENCE_CONFLICT**, kiểm effective interval và recorded time; không chọn đại một version. Steward/authority owner phân giải hoặc áp tie-break policy đã duyệt, giữ audit và re-evaluate.

**Câu 23.** A08 có empty string nhưng khác NULL. Khi chỉ yêu cầu non-NULL, numerator presence across expected tăng từ **7 lên 8**, denominator giữ **10**: 70% → **80%**. Nguồn không thay; đây là thay đổi **rule semantics**.

**Câu 24.** Không. Denominator expected=10 cho 70%; denominator observed=9 cho 77,78%. Cần metric ID hoặc semantic definition version khác, công bố nhãn rõ và impact tới consumers.

**Câu 25.** Chưa. A11 là **unexpected arrival** so với manifest chốt. Cần đối chiếu source authority/manifest correction: nếu manifest bị thiếu thì phát hành phiên bản manifest mới có phê duyệt; không tự nới denominator do raw đến.

**Câu 26.** Không. Hai payload khác với cùng logical key/business version là **conflicting duplicate**; phải xác minh correction semantics, source authority và quarantine, không tùy ý lấy arrival cuối.

**Câu 27.** Có thể sai **valid time** (master mới chưa có hiệu lực vào 20/11), **recorded/system time** (tại thời điểm đã công bố trước nguồn chưa biết correction), namespace và reference snapshot as-of. Cần lựa chọn theo chính sách revalidation/restatement.


### 28.4. SQL, metadata và quản trị thay đổi

**Câu 28.** Tìm expected keys chưa xuất hiện trong canonical arrivals:

~~~sql
SELECT m.tenant_id,m.order_id,m.business_version
FROM expected_manifest AS m
LEFT JOIN canonical_arrivals AS c
  ON c.tenant_id=m.tenant_id
 AND c.order_id=m.order_id
 AND c.business_version=m.business_version
WHERE c.order_id IS NULL;
~~~

`expected_manifest` và `canonical_arrivals` là tên giả định của bài tập. Trên bộ mẫu chính, SQL đã thực hiện cùng ý tưởng bằng `dq_gov_source_manifest` và `dq_gov_canonical`. Dùng **LEFT JOIN từ expected** để bản mất không biến mất.

**Câu 29.** Tính numerator trên **unique logical observed keys** sau khi xác minh same-key deliveries không conflict:

~~~sql
WITH unique_observed AS (
  SELECT DISTINCT ON (
    tenant_id,order_id,business_version
  )
    tenant_id,order_id,business_version,
    customer_id
  FROM raw_arrivals
  ORDER BY
    tenant_id,order_id,business_version,
    received_at,arrival_id
)
SELECT COUNT(*) FILTER (
  WHERE NULLIF(btrim(customer_id),'') IS NOT NULL
) AS populated_ids
FROM unique_observed;
~~~

Ở production cần **JOIN với manifest đúng source/tenant/scope** và **bảo vệ trước conflicting duplicates**. Query này chỉ là phác thảo dedup; không dùng `DISTINCT ON` một mình làm authority winner selection.

**Câu 30.** Kiểm hai versions overlap:

~~~sql
SELECT a.customer_id,
       a.valid_from,a.valid_to,
       b.valid_from,b.valid_to
FROM customer_mdm AS a
JOIN customer_mdm AS b
  ON a.snapshot_id=b.snapshot_id
 AND a.tenant_id=b.tenant_id
 AND a.customer_id=b.customer_id
 AND a.valid_from<b.valid_from
 AND daterange(a.valid_from,a.valid_to,'[)')
     && daterange(b.valid_from,b.valid_to,'[)');
~~~

Nếu có overlap cần phân giải theo authority policy, không chọn row đầu. Nếu cùng `valid_from` bị lặp, còn cần source data uniqueness constraint hoặc khóa row IDs để phát hiện; ví dụ sử dụng `a.valid_from<b.valid_from` tránh đếm đối xứng, không thay thế kiểm duplicate cùng start.

**Câu 31.** Ít nhất 15 metadata: `metric_id, definition_version, canonical_name, business_term_ids, owner, steward, entity_grain, logical_key, source_system, eligible_population, numerator_predicate, denominator_predicate, manifest_source_id, source_close_policy, rule_id, rule_policy_version, reference_source_id, reference_snapshot_id, business_window, timezone, input_snapshot_id, correction_policy, dedup_policy, unknown_policy, unit, rounding_policy, breakdowns, effective_from/to, publication_generation, approval_id, lineage_ids`.

**Câu 32.** Ít nhất ba nguyên nhân `UNKNOWN`: (1) MDM snapshot chưa **source-close**/replication lag; (2) registry/master **outage hoặc timeout**; (3) hai authority versions **mâu thuẫn/chồng lấn** chưa giải quyết; (4) chưa có mapping từ nguồn ID namespace sang master; (5) reference snapshot không đúng thời kỳ hiệu lực. Không coi absence trong bản incomplete là evidence FAIL.

**Câu 33.** Có. Nonblank thành non-NULL làm thay đổi tập PASS của A08 và numerator 7→8, trong khi raw không đổi. Cần **rule policy version mới**, tương ứng metric definition/version và dashboard disclosure; không thể giữ nguyên định nghĩa.

**Câu 34.** Cần đổi **alert/threshold policy version**, không bắt buộc đổi **metric definition version** vì chính tỷ số/numerator/denominator không đổi. Downstream alert history phải ghi policy đã áp dụng ở lần tính.

**Câu 35.** Ít nhất: **Customer Data Owner** chịu trách nhiệm identity semantics, **Data Steward** kiểm glossary/mapping/conflicts, **Source system owners** của MDM/CRM xác nhận SLA và provenance, **Data Engineering/DQ owners** chạy tests/replay, **Business Data Owner** ký duyệt tác động, và **Security/Compliance** nếu liên quan PII hoặc quy định.

**Câu 36.** Khóa raw/manifest/metric versions → thiết kế authority scope mới → đối chiếu fixed sample giữa MDM và CRM → xử lý unmapped/conflicted IDs và source-close → duyệt effective date/version → chạy shadow/parallel validation → cập nhật catalog/lineage/consumer contracts → quyết định historical restatement có kiểm toán → canary và monitoring sau rollout. Không thay in-place nguồn tham chiếu của KPI quá khứ.

**Câu 37.** Không. Mười Customer IDs nonblank chỉ chứng minh **completeness of presence** trên expected population. Accuracy/identity correctness cần xác minh với một nguồn có quyền và lịch sử hiệu lực; mọi ID tự đặt vẫn có thể nonblank.

**Câu 38.** So **metric_id, definition_version, numerators và denominators (7/10 vs 7/9), scope, business date/source close, raw retry dedup, source snapshot, rule policy và time as-of**. Hai tỷ lệ có thể đều đúng theo hai population khác nhau; cần đổi nhãn để tránh hiểu lầm.

**Câu 39.** Không. Nếu data mart sao chép `U009` từ chính Sales API, thì lookup chỉ cho biết **self-consistency**, không xác nhận identity từ authority độc lập. Kiểm lineage và nguồn xác nhận, tránh circular validation.

**Câu 40.** Golden cases nên gồm: tất cả expected/observed đúng → 100%; một expected missing → coverage giảm; SQL NULL và blank → presence FAIL; raw retry cùng hash → counts canonical không đổi; conflicting same-key hash → CONFLICT; MDM missing trong snapshot closed → reference FAIL; MDM source incomplete/outage → UNKNOWN; C004 valid-time two versions không overlap → đúng một effective match; hai active reference rows overlap → conflict; changed definition/version → regression gate. So **exact key sets và counters**, không chỉ làm tròn phần trăm.

**Câu 41.** Khi manifest còn mở, end-to-end expected-population metric cần ở trạng thái **PROVISIONAL/PENDING** hoặc **UNKNOWN** theo contract. Có thể báo conditional observed metric với nhãn riêng, nhưng không phát bản final trên denominator tạm.

**Câu 42.** Checklist hậu kiểm: definition/version mới được duyệt; owners và affected consumers được báo; old/new tính trên cùng fixed snapshots; SQL/Java golden parity và alert policy tests đạt; reference authority effective-time được kiểm; lineage/mapping cập nhật; publication generation/previous version retained; policy restatement được ký duyệt; monitoring canary và run coverage không giảm; dashboard labels hiển thị đúng numerator/denominator; rollback/replay và support handoff được chuẩn bị.

### 28.5. Bài tập mở rộng: thay đổi một điều kiện thì phải đổi điều gì?

Thử đổi một trong các giả định của bộ bài tập:

- **A08** đổi từ empty string thành `'  '`: với nonblank-after-trim, vẫn FAIL; với chỉ non-NULL, PASS. Điều này cho thấy **normalization là phần của rule definition**.
- **A09** có ID U009 và MDM chưa closed: **reference outcome đổi từ FAIL thành UNKNOWN**; không tính 6/7 là tỷ lệ final nếu metric yêu cầu tất cả reference checks được xác nhận.
- **A10** có arrival hợp lệ, customer ID U010 đã được MDM xác nhận: expected vẫn 10; observed tăng 9→10; nonblank 7→8; verified 6→7. Các KPI phải được tính lại theo snapshot/publication generation mới.
- **Manifest tăng từ 10 lên 12 expected orders** nhưng observed/nonblank vẫn 9/7: arrival coverage chuyển 9/10→9/12=75%, presence across expected 7/10→7/12≈58,33%. Cần xác minh đây là **thay đổi population hợp lệ** hay lỗi manifest trước khi gắn nhãn “chất lượng giảm”.

Phải ghi **điều kiện đầu vào thay đổi, policy/snapshot version và kết quả mới**. Không giữ nguyên KPI name/version khi ý nghĩa mẫu số hoặc chuẩn đã đổi.


## 29. Checklist triển khai quản trị thuật ngữ, chỉ số và nguồn chuẩn

### 29.1. Thuật ngữ và phạm vi

- [ ] Có **business term ID** ổn định, tên chuẩn, định nghĩa rõ và owner.
- [ ] Đã ghi **inclusions, exclusions, examples và counterexamples**.
- [ ] Có **domain, scope, tenant/source applicability và identity namespace**.
- [ ] Đã phân biệt **thuật ngữ nghiệp vụ** với tên cột/schema vật lý.
- [ ] Có synonyms/forbidden aliases và mapping từ label cũ đến label mới.
- [ ] Có effective-time/version của thuật ngữ và lịch sử phê duyệt.
- [ ] Đã kiểm thuật ngữ trùng, mâu thuẫn hoặc hết phù hợp khi business process đổi.

### 29.2. Hợp đồng KPI và rule

- [ ] Metric ID/version, owner, steward, consumer và mục đích dùng được xác định.
- [ ] Entity grain, logical key, business version và dedup rule đã được duyệt.
- [ ] Eligible population có **scope/source/status/window/timezone** rõ.
- [ ] Numerator và denominator được mô tả **đủ để tái lập**, không chỉ “COUNT hợp lệ”.
- [ ] Có source manifest/authority cho expected population.
- [ ] Quy định xử lý **missing input, NULL/blank, UNKNOWN, NOT_EVALUATED, NOT_APPLICABLE**.
- [ ] Có rule ID/policy version và coverage requirement cho những rule tạo metric.
- [ ] Dùng **ratio of sums** khi tổng hợp nhiều partitions/cohorts.
- [ ] Đã quy định denominator=0 là **N/A**, không tự coi 0%/100%.
- [ ] Có đơn vị, precision, rounding, threshold và alert policy version.
- [ ] Không gộp **completeness, referential validity, accuracy và timeliness** vào một tỷ lệ không thể diễn giải.
- [ ] KPI có hiệu lực theo ngày và status `DRAFT/APPROVED/ACTIVE/DEPRECATED/RETIRED`.
- [ ] SQL/Java implementation build hash và golden tests được liên kết tới metric contract.
- [ ] Có historical/restatement policy khi thay công thức hoặc mẫu số.

### 29.3. Nguồn có thẩm quyền và thời gian

- [ ] Source-of-truth được xác định theo **thuộc tính/domain**, không chỉ hệ thống tổng thể.
- [ ] Đã kiểm **SoR vs SoT vs reference vs golden record vs derived mart**.
- [ ] Có source owner, publication SLA, completeness/source-close metadata.
- [ ] Đã xác định valid time, system/recorded time và evaluation as-of.
- [ ] Có effective interval, status và reference snapshot ID cho lookup.
- [ ] Có quy tắc xử lý **nguồn xung đột, master incomplete, stale, outage hoặc missing mapping**.
- [ ] Kiểm active reference overlap và multiple matches trước khi xác nhận PASS.
- [ ] Không dùng current master một cách mù quáng cho historical transactions.
- [ ] Không sử dụng reference trích từ cùng raw field làm chứng minh accuracy.
- [ ] Trường nhạy cảm có access control/masking và evidence không lộ PII.
- [ ] Authority changes có owner, approval, effective date và downstream impact assessment.

### 29.4. Dữ liệu, giám sát và phát hành

- [ ] Có input manifest/key-set reconciliation ngoài chỉ số COUNT.
- [ ] Raw arrivals, canonical logical orders và current business versions được tách.
- [ ] Duplicate retry cùng hash không tăng logical denominator.
- [ ] Conflicting duplicate payloads bị kiểm soát/quarantine, không bị che bởi `DISTINCT ON`.
- [ ] Missing expected key được báo, không tự tạo PASS/FAIL rule outcome.
- [ ] Có kết quả rule trên đúng snapshot và **required evaluation coverage**.
- [ ] Có kiểm metric invariants: `verified<=present<=observed<=expected` trong scope phù hợp.
- [ ] Có dashboard thể hiện **numerator, denominator, version, window, as-of và nguồn**.
- [ ] Có metric state **FINAL/PROVISIONAL/UNKNOWN/UNTRUSTED**.
- [ ] Có synthetic canary/golden SQL và Java cùng input để phát hiện semantic drift.
- [ ] Có monitoring SLA cho source authority và dashboard freshness.
- [ ] Source/ref outages dẫn đến UNKNOWN/escalation, không tự hiện màu xanh.
- [ ] Có lineage từ manifest/raw/MDM/rule/evaluation đến metric và dashboard.
- [ ] Có owner/incident escalation cho metric conflict và reference dispute.
- [ ] Có audit khi config, policy, glossary, reference hoặc alert threshold đổi.
- [ ] Có kế hoạch correction/re-evaluation, re-publication và downstream reconciliation.

### 29.5. Phê duyệt thay đổi

- [ ] Có yêu cầu thay đổi nêu rõ **lý do nghiệp vụ, risk, scope, old/new semantics**.
- [ ] Phân biệt thay đổi **giải thích**, **implementation-only**, **rule semantics**, **metric denominator** và **authority selection**.
- [ ] Có approval theo RACI, hạn chế self-approval ở thay đổi rủi ro cao.
- [ ] Chạy side-by-side old/new definitions trên **fixed snapshots**.
- [ ] Có golden positive/negative/boundary cases và kiểm **nội dung mã nguồn + metadata**.
- [ ] Có thời điểm hiệu lực, consumer communication, dashboard labels và rollback.
- [ ] Không sửa lịch sử âm thầm: historical restatement có version/approval rõ.
- [ ] Có post-deploy metric monitoring và điều kiện đóng change request.

## 30. Tổng kết: ngữ nghĩa là một phần của chất lượng dữ liệu

Những nguyên tắc cần nhớ:

1. **Thuật ngữ không phải tên cột.** Nó là một định nghĩa nghiệp vụ có phạm vi, ví dụ, ngoại lệ, owner và hiệu lực.
2. **Rule không phải metric.** Rule tạo kết quả tại grain đối tượng; metric tổng hợp trên một population được công bố.
3. **Metric không chỉ là một tỷ lệ.** Cần numerator, denominator, eligibility, time window, rule version, unit, rounding và snapshot.
4. **Nguồn chuẩn không phải “bảng mới nhất”.** Authority phụ thuộc attribute, domain, identity namespace, valid time, publication status và khả năng xác minh.
5. **System of record không mặc nhiên là source of truth cho mọi thuộc tính.**
6. **NULL, empty string, blank, missing input và missing reference là các hiện tượng khác nhau**, phải có taxonomy rõ.
7. Trong bộ dữ liệu minh họa có **12 expected logical orders, 12 raw arrivals nhưng chỉ 11 distinct observed orders** do một retry và một order chưa tới.
8. Có **9 orders customer ID nonblank**, nên presence among observed **9/11=81,82%**, presence across expected **9/12=75,00%**.
9. Trong chín ID có mặt, chỉ **tám được MDM xác nhận tại business date**, nên reference validity **8/9=88,89%** và verified across expected **8/12=66,67%**.
10. **O012 missing input** không phải một rule FAIL đã được thực thi; nó vẫn thuộc expected denominator của end-to-end coverage.
11. **O010 nonblank nhưng không có authority match** là presence PASS, reference FAIL, không cần biến sai ngữ nghĩa của presence metric.
12. **Effective-time master lookup và source-close health** là điều kiện để dùng “không tìm thấy” như bằng chứng âm đáng tin.
13. **Đổi nguồn chuẩn hoặc đổi mẫu số mà không version** khiến chuỗi thời gian KPI thiếu khả năng giải thích.
14. **Không average các tỷ lệ có mẫu số khác nhau** và không để raw retries/joins làm tăng số logical entities.
15. **Glossary + source register + metric/rule catalog + data lineage + approvals + contract tests** là bộ kiểm soát cần phối hợp.
16. **PostgreSQL và Java 17** có thể cùng kiểm counts trên một fixture, nhưng production cần kiểm thực thi, nguồn thẩm quyền và kết quả published độc lập.
17. **Số liệu được chứng nhận cần có thể tái lập**, chứ không chỉ có giao diện dashboard đẹp.

**Câu hỏi quản trị quan trọng nhất:** *“Mỗi khi báo cáo nói dữ liệu đạt 75%, ta có chỉ ra được 75% của tập nào, theo định nghĩa nào, nguồn nào có quyền xác minh, tại thời điểm nào, và ai đã duyệt phép đo ấy không?”* Khi trả lời được bằng metadata, SQL/Java, source snapshots và bằng chứng kiểm toán, tổ chức mới có cơ sở so sánh **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời** của dữ liệu một cách có trách nhiệm, nhất quán và bền vững.
