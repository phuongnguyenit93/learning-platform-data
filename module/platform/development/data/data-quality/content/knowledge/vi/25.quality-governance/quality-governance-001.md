# Phân công chủ sở hữu, người quản lý và người sử dụng dữ liệu

Một bộ dữ liệu đơn hàng báo `98%` độ đầy đủ nguồn. Pipeline đã đánh giá hết các bản ghi nhận được, nhưng có **30 bản ghi bị cách ly**, trong đó **12 bản ghi vi phạm quy tắc số tiền**. Bộ phận vận hành nói nguồn chưa gửi đủ, nhóm dữ liệu nói “job xanh”, bộ phận tài chính cần chốt số, còn dashboard vận hành muốn tiếp tục hiển thị dữ liệu đã hợp lệ. **Ai có quyền quyết định, ai phải sửa, ai phải xác minh và ai chấp nhận rủi ro?**

Đây là vấn đề **quản trị chất lượng dữ liệu**, không thể giải quyết chỉ bằng một câu lệnh `COUNT(*)` hoặc một chỉ số tổng hợp. Nếu nhiều người cùng mang chức danh “owner” nhưng không có **phạm vi, trách nhiệm, quyền phê duyệt, thời hạn và đường leo thang**, lỗi có thể được chuyển qua lại đến khi vượt thời hạn sử dụng. Ngược lại, một người quản trị kỹ thuật có quyền sửa bảng không nhất thiết có quyền **thay định nghĩa nghiệp vụ** hoặc **cho phép dùng dữ liệu sai**.

Bài **“Phân công chủ sở hữu, người quản lý và người sử dụng dữ liệu”** thuộc chương **Quản trị chất lượng** của mô-đun **DATA_QUALITY**. Theo phạm vi mô-đun, chất lượng cần được đánh giá bằng **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**, cùng profiling, quy tắc/chỉ số, phát hiện bất thường, cách ly bản ghi lỗi, giám sát pipeline và kiểm soát bằng **SQL/Java** — không chỉ kiểm định dạng. Bài này tập trung vào **cơ chế phân quyền và chịu trách nhiệm** để các kỹ thuật đó thực sự dẫn đến hành động và quyết định sử dụng đúng.

> **Nguyên tắc:** **Data Owner** chịu trách nhiệm giải trình về ý nghĩa, chính sách và tình trạng chất lượng của data product trong phạm vi đã giao; **Data Steward** duy trì định nghĩa, tiêu chuẩn, hồ sơ chất lượng và phối hợp xử lý; **Data Custodian** vận hành, bảo vệ và phục hồi hạ tầng/dữ liệu theo chính sách; **Data Producer** chịu trách nhiệm đầu ra tại nguồn; **Data Consumer/Consumer Owner** xác định mục đích, ngưỡng chấp nhận và rủi ro sử dụng. Các vai trò có thể do một người hoặc nhiều nhóm đảm nhiệm tùy tổ chức, nhưng **quyền quyết định phải được phân định rõ và kiểm toán được**.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **chủ sở hữu dữ liệu**, **người quản lý nghiệp vụ**, **người quản trị/vận hành kỹ thuật**, **bên tạo dữ liệu** và **bên sử dụng dữ liệu**.
2. Thiết kế **phạm vi sở hữu** theo data product, nguồn, trường dữ liệu, bộ quy tắc, cohort/tenant và mục đích sử dụng; tránh “owner” chỉ có tên trong danh bạ.
3. Xây **RACI** có **đúng một bên Accountable cho mỗi quyết định/phạm vi**; tách trách nhiệm thực thi (Responsible) khỏi quyền phê duyệt.
4. Xác định người có quyền duyệt **định nghĩa chỉ số, ngưỡng chất lượng, thay đổi quy tắc, lỗi nguồn, sửa reference, ngoại lệ tạm thời và publication/restate**.
5. Thiết lập hợp đồng chất lượng với **metric definition, numerator/denominator, source manifest, hard gates, version, evidence, SLA và consumer purpose**.
6. Xử lý một incident có đồng thời **20 sự kiện chưa tới**, **30 sự kiện bị cách ly** và sự khác biệt về yêu cầu của Finance và Ops.
7. Phân biệt **quyết định kỹ thuật `TEST_PASS`** với **quyết định dữ liệu `READY/BLOCK/READY_WITH_LIMITATIONS`**.
8. Dùng **PostgreSQL 15+** mô hình hóa assignment theo thời gian hiệu lực, RACI, hợp đồng consumer, issue, ngoại lệ và audit.
9. Dùng **Java 17+** mô phỏng quyết định có kiểm tra owner, chứng cứ và quyền sử dụng theo consumer.
10. Thiết kế **handover, escalation, quyền riêng tư, audit, change management** và các bài tập tình huống có đáp án.

## 2. Vì sao chất lượng dữ liệu cần người chịu trách nhiệm?

Chất lượng không phải thuộc tính tuyệt đối của một cột hay một tập tin. Một `merchant_id` có thể hợp lệ về định dạng nhưng **không tồn tại trong reference tại event time**; một nguồn nhận 980/1.000 records có thể đầy đủ cho dashboard thử nghiệm nhưng **không đủ cho quyết toán**. Một bảng có tổng số dòng đúng vẫn có thể **thiếu một khóa và thừa một khóa khác**.

Nếu không phân công, các câu hỏi sau không có người trả lời:

- Ai định nghĩa thế nào là một **đơn hàng hợp lệ**?
- Ai chứng minh nguồn phải gửi **1.000**, không phải **980**?
- Ai kiểm tra **đối soát raw→accepted→fact→publication**?
- Ai xử lý 30 events ở quarantine, ai xử lý 20 events chưa tới nguồn?
- Ai có quyền **sửa quy tắc**, ai có quyền **sửa reference**, ai triển khai thay đổi?
- Ai được **chấp nhận ngoại lệ**, cho consumer nào, trong bao lâu?
- Ai xác nhận một bộ dữ liệu đủ dùng cho **Finance Settlement**, nhưng chỉ là bản preview cho **Ops**?
- Ai chịu trách nhiệm thông báo khi **revision mới thay bản cũ**?
- Ai bảo đảm **quyền truy cập và retention** khi mở log hoặc raw events để điều tra?

**Quản trị chất lượng** nối **bằng chứng kỹ thuật** với **quyền quyết định nghiệp vụ**. Nó không thay thế SQL checks, profiling hay monitor; nó xác định **người nhận cảnh báo, mức ảnh hưởng, hành động được phép, điều kiện đóng sự cố và trách nhiệm dài hạn**.

## 3. Thuật ngữ vai trò: đừng dịch “owner” thành mọi quyền

| Vai trò | Trách nhiệm cốt lõi | Không tự động có quyền |
|---|---|---|
| **Data Owner** (chủ sở hữu dữ liệu) | Chịu trách nhiệm giải trình về data product, định nghĩa, chính sách chất lượng, ưu tiên xử lý và phân định phạm vi | Bỏ qua pháp luật, bảo mật hoặc yêu cầu bắt buộc của consumer khác |
| **Data Steward** (người quản lý/điều phối dữ liệu) | Duy trì data dictionary, business rules, metric contracts, profiling evidence, phân loại issue và theo dõi remediation | Đơn phương phê duyệt rủi ro tài chính hoặc cấp quyền dữ liệu nhạy cảm |
| **Data Custodian / Platform Operator** | Vận hành storage, ingestion, lineage, backup, idempotency, access control theo chính sách, khôi phục dịch vụ | Tự đổi ý nghĩa `valid_order`, tự miễn lỗi nghiệp vụ |
| **Data Producer / Source Owner** | Chịu trách nhiệm dữ liệu đầu ra của hệ nguồn, source manifest, IDs, schema contract, retries/corrections | Ép bên tiêu thụ chấp nhận dữ liệu sai hoặc tự xóa quality gates |
| **Data Consumer** | Dùng dữ liệu đúng mục đích, tuân thủ nhãn/expiry, phản hồi lỗi và đối soát kết quả | Đổi định nghĩa nguồn/dữ liệu gốc, tái sử dụng ngoài mục đích đã duyệt |
| **Consumer Owner** | Quyết định điều kiện sẵn sàng **cho use case của mình**, đánh giá tác động và chấp nhận hạn chế trong phạm vi được phép | Vượt qua hard gates về quyền riêng tư, pháp lý, tính toàn vẹn hoặc quyền của consumer khác |
| **Reference Data Owner/Steward** | Quản lý nguồn tham chiếu, hiệu lực SCD, mapping, release/version và correction | Sửa hồi tố raw event không có audit |
| **Security/Privacy Owner** | Phân loại nhạy cảm, chính sách truy cập, xử lý sự cố rò rỉ, duyệt kiểm soát an toàn | Thay thế trách nhiệm định nghĩa business metric của domain |
| **Incident Commander/Service Owner** | Điều phối khi ảnh hưởng nhiều nhóm, quản lý timeline và trạng thái khắc phục | Tự biến incident đóng thành dữ liệu READY |

**Một người có thể mang nhiều vai trò**, chẳng hạn người quản lý miền nghiệp vụ vừa là Data Owner vừa là Consumer Owner. Tuy nhiên, phải lưu **vai trò nào đang được người đó sử dụng để đưa ra từng quyết định**, tránh “tự duyệt ngoại lệ của chính mình” khi chính sách đòi hỏi hai bên độc lập.

### 3.1. Owner không nhất thiết là người viết SQL

Data Owner phải **đủ quyền đặt kỳ vọng và buộc giải trình**, nhưng không bắt buộc trực tiếp vận hành database. Khi phép kiểm `merchant_id` vi phạm, Data Steward có thể xác định cohort/ảnh hưởng, Reference Owner sửa nguồn tham chiếu, Custodian triển khai reprocess, còn Consumer Owner quyết định có thể dùng projection nào.

### 3.2. “Người quản lý” có thể là hai chức năng khác nhau

Trong tiếng Việt, **người quản lý dữ liệu** đôi khi được dùng cho **Data Steward** (quản trị định nghĩa và chính sách) và đôi khi cho **Data Custodian** (giữ và vận hành dữ liệu). Vì vậy tài liệu phân vai cần ghi **tên role code, mô tả quyền, đầu việc, sản phẩm bàn giao** thay vì chỉ dùng danh xưng “quản lý”.

## 4. Tách quyền sở hữu nghiệp vụ khỏi quyền vận hành

Có bốn chiều quyền lực cần phân định:

1. **Quyền định nghĩa:** business grain, trường bắt buộc, rule và ngưỡng theo use case.
2. **Quyền thực thi:** thay pipeline, triển khai schema, vận hành quarantine/retry, xử lý hạ tầng.
3. **Quyền quyết định sử dụng:** READY/BLOCK/READY_WITH_LIMITATIONS theo consumer, thời hạn, tác động.
4. **Quyền quản trị rủi ro và quyền truy cập:** security/privacy/legal, danh mục dữ liệu nhạy cảm, retention.

Một tổ chức có thể phân quyền thế này:

```text
Business Data Owner ── approves definition/policy/priority
        │
        ├── Data Steward ── defines/monitors evidence,
        │                   triages issues, tracks remediation
        │
        ├── Source Producer ── fixes upstream completeness/accuracy
        │
        ├── Reference Owner ── repairs governed mappings/SCD
        │
        └── Data Custodian ── runs storage, quality checks,
                             replay, deployment, audit
                  │
                  ▼
            Curated Data Product
                  │
         ┌────────┴─────────┐
         ▼                  ▼
    Finance Consumer     Ops Consumer
    Owner                Owner
    settlement hard      preview with limitations
    gates                only if authorized
```

**Báo cáo chất lượng có thể do Custodian sản xuất**, nhưng **không vì thế Custodian trở thành Data Owner**. Đồng thời Data Owner không thể tự quyết dùng một projection sai cho Finance nếu Consumer Owner và chính sách kiểm soát không cho phép.

## 5. Chọn phạm vi sở hữu đúng grain

Một row `dataset_name=orders` với field `owner=team-data` thường chưa đủ. Cần xác định:

| Chiều phạm vi | Câu hỏi |
|---|---|
| **Data product** | `orders_curated` hay raw `order_events`? |
| **Source** | `ORDER_API`, payment gateway, CDC từ CRM? |
| **Tenant/domain** | T1 hay toàn bộ tenant? Ai có authority cross-tenant? |
| **Entity/grain** | Một event, một đơn, một line item, một settlement? |
| **Business field** | `amount_minor` do Finance hay Orders domain làm chủ nghĩa? |
| **Metric/rule** | `order_completeness_rate` có metric owner khác data product owner không? |
| **Reference dataset** | Merchant mapping, currency rate, effective period thuộc ai? |
| **Consumer purpose** | Quyết toán, điều hành, phân tích thử nghiệm, mô hình ML? |
| **Environment** | Production vs sandbox và khu vực pháp lý? |
| **Time/version** | Owner effective từ khi nào, ai thay khi owner nghỉ? |

**Không giao một issue “độ đầy đủ 98%” chung chung**; giao theo **dataset, partition/source, window, rule, severity và consumer**. Một vấn đề có thể có **một accountable Data Owner ở cấp data product**, một **responsible Source Owner** cho bản ghi thiếu và một **Consumer Owner** quyết định hậu quả nghiệp vụ.

### 5.1. Quan hệ một-nhiều không đồng nghĩa vô chủ

Một data product có thể có **nhiều Data Stewards** theo vùng/cột và **nhiều Consumers**, nhưng tại một thời điểm và phạm vi quyết định cần biết **ai chịu trách nhiệm giải trình cuối cùng**. Trường hợp hai owners đồng thời ký duyệt cùng metric nhưng có chính sách trái nhau phải được **giải quyết bằng ownership governance**, không để pipeline tự chọn người đầu tiên từ bảng phân công.

### 5.2. Handover cần khoảng thời gian hiệu lực

Một owner cũ có hiệu lực tới `2026-12-01T00:00Z`, owner mới từ đúng thời điểm đó. Dùng interval nửa mở `[valid_from,valid_to)`:

- Hai owner cùng ACTIVE trên khoảng giao nhau → **CONFLICTING_ACCOUNTABILITY**.
- Một khoảng thời gian không ai có nhiệm vụ → **OWNER_GAP**.
- Owner mới chưa duyệt/được gán quyền → **PENDING_HANDOVER**; không được gọi hoàn tất.

Chuyển giao cần danh sách incident mở, alert subscriptions, quality rules, waivers có hiệu lực, source/reference contacts, consumer contracts, access/approvals và tài liệu runbook. **Đổi một ô “owner name”** không đủ.

## 6. RACI: ai thực hiện, ai chịu trách nhiệm giải trình?

RACI viết tắt:

- **R – Responsible:** người/nhóm trực tiếp thực hiện; có thể nhiều R.
- **A – Accountable:** người/bên có quyền kết luận và chịu trách nhiệm giải trình; **một A cho một action trong phạm vi**.
- **C – Consulted:** người phải được hỏi ý kiến, thường trước khi quyết định.
- **I – Informed:** người cần được thông báo kết quả.

“**Đúng một A**” là quy tắc thiết kế quản trị hữu ích cho **mỗi hành động/phạm vi**. Không phải định luật mọi tổ chức; nếu cơ chế phê duyệt yêu cầu **hai chữ ký**, hãy phân biệt **A cho quyết định** với **các phê duyệt bắt buộc**. Không ép một ô RACI thể hiện hết cơ chế dual approval.

### 6.1. Ma trận RACI ví dụ

| Hành động / quyết định | Data Owner | Data Steward | Source Producer | Custodian | Consumer Owner | Reference Owner |
|---|---|---|---|---|---|---|
| Phê duyệt định nghĩa data product | **A** | **R** | C | C | C | I |
| Định nghĩa metric/quy tắc DQ | **A** | **R** | C | C | C | C |
| Sửa completeness tại source | C | C | **A/R** | R nếu connector lỗi | I | — |
| Điều phối incident chất lượng | **A** | **R** | R theo root cause | R theo root cause | C | R theo root cause |
| Sửa mapping/reference SCD | C | C | I | R khi deploy | C | **A/R** |
| Sửa transaction, retry, sink | C | C | C | **A/R** | I | — |
| Phê duyệt consumer Finance READY | C | R cung cấp evidence | C | R xác minh publication | **A** (Finance) | C |
| Phê duyệt preview Ops có hạn | Đồng phê duyệt bắt buộc | **R** chuẩn bị bằng chứng | C | R enforce filter/expiry | **A** (Ops) | C |
| Duyệt restatement nghiệp vụ | **A** cho data correction | **R** lập impact/diff | C | R thực hiện | Phê duyệt/ACK theo consumer | C |
| Đánh giá quyền truy cập nhạy cảm | C | R metadata/classification | C | R enforcement | C | C |

**Tùy tổ chức**, Finance có thể là A cho quyết định tài chính cuối cùng, còn Data Owner là A cho thay đổi tập dữ liệu. Phải ghi **hai action khác nhau** để không có hai A xung đột trong một action. Với privacy/access, **Security/Privacy Owner** có thể là A riêng trong bảng chi tiết; cột đó không được giản lược khỏi quy trình thực tế.

### 6.2. Ví dụ hai quyết định cùng một sự cố

- **Action 1 – APPROVE_SOURCE_REPAIR_PLAN:** A=Source Owner; R=Source Engineering; C=Data Steward và Data Owner.
- **Action 2 – APPROVE_FINANCE_SETTLEMENT:** A=Finance Consumer Owner; R=Finance data operations; C=Data Owner/Steward và Custodian.

Hai actions có A khác nhau nhưng không mâu thuẫn. Không có quyền phê duyệt source repair đồng nghĩa quyền ép Finance dùng số liệu chưa đủ.

## 7. Quyền quyết định phải đi cùng trách nhiệm cung cấp bằng chứng

Một phân công thực thi được phải trả lời:

```text
WHAT:       action / data product / metric / rule
SCOPE:      source, tenant, partition, window, consumer
WHO:        A, R, C, I và người thay thế
AUTHORITY:  approval type, quyền được cấp, non-waivable gates
WHEN:       effective_from/to, response deadline, escalation
INPUT:      required evidence and source-of-truth
OUTPUT:     decision record, reason, version and owner
AUDIT:      who approved, when, what changed, expiry
```

Ví dụ `Data Steward` không nên chỉ nhận task “điều tra chất lượng”. Task cần chỉ rõ **kiểm source manifest T1/W0, raw unique và quarantine reasons, kết luận affected partitions; báo Data Owner trước 11:00**.

### 7.1. Người chịu trách nhiệm cần có quyền tương ứng

Nếu Data Owner bị giao trách nhiệm đạt source completeness nhưng **không có quyền yêu cầu Source Owner sửa dữ liệu**, phải có escalation path được tổ chức công nhận. Nếu Custodian bị yêu cầu chặn publication nhưng hệ thống không hỗ trợ policy gate, đó là **control gap phải được xử lý**, không chỉ lỗi hành vi.

## 8. Fixture xuyên suốt: orders_curated phục vụ hai consumer

Dữ liệu tình huống cố định:

```text
data_product            = orders_curated
tenant                  = T1
source                  = ORDER_API
source_snapshot         = source-W0-v1
window_utc              = [2026-12-10T10:00:00Z,
                           2026-12-10T10:10:00Z)
as_of                   = 2026-12-10T10:20:00Z
source_manifest         = CLOSED, VERIFIED
expected_unique         = 1000
observed_raw_unique     = 980
accepted_unique         = 950
quarantined_unique      = 30
pending_unique          = 0
source_missing_count    = 20
fact_rows               = 950
fact_key/value_diff     = 0
security_incident_count = 0
```

**30 quarantined events** có **một primary reason mỗi event** trong fixture:

| Reason | Số unique events | Người trực tiếp sửa/điều tra |
|---|---:|---|
| `INVALID_AMOUNT` | **12** | Source Producer + nghiệp vụ Orders/Finance |
| `MISSING_MERCHANT` | **10** | Source Producer |
| `UNKNOWN_MERCHANT_REF` | **8** | Reference Data Owner/Steward |
| **Tổng** | **30** | Data Steward tổng hợp và theo dõi |

Ngoài ra, **20 unique events chưa đến nguồn** theo manifest expected 1.000; đây **không** phải 20 bản ghi trong quarantine. Nếu manifest chỉ có số lượng, **không được bịa event IDs** của 20 bản ghi thiếu.

### 8.1. Các tỷ lệ phải nói rõ mẫu số

\[
\text{source coverage}
=\frac{980}{1000}=98\%.
\]

\[
\text{observed quarantine rate}
=\frac{30}{980}\approx3.0612\%.
\]

\[
\text{decision coverage}
=\frac{950+30}{980}=100\%.
\]

\[
\text{usable coverage vs source expectation}
=\frac{950}{1000}=95\%.
\]

**Decision coverage=100% không có nghĩa nguồn đã đầy đủ.** Bản ghi chưa tới không được “đánh giá là PASS”. Một tỷ lệ lỗi trên 980 observed không dự đoán được liệu 20 bản ghi thiếu có lỗi hay không.

### 8.2. Quyết định mong đợi cho hai consumer

**Finance Settlement** có hợp đồng dùng dữ liệu yêu cầu:

- Source manifest xác minh, **100% expected unique**.
- Không có lỗi amount/reference blocking chưa xử lý.
- Accepted→fact key/value parity và số tiền/currency đúng.
- Publication đúng cutoff, quyền truy cập và revision.
- Không được miễn thiếu nguồn bằng preview waiver.

Với fixture: **Finance = BLOCK / NOT_READY**.

**Ops Dashboard** có thể nhận **950 accepted events** trong một **preview có giới hạn** nếu:

- Chỉ hiển thị accepted facts đã kiểm parity và phân quyền.
- Nêu rõ **20 missing source** và **30 quarantined excluded**.
- Không dùng cho settlement, không gọi preview là full coverage.
- Có **phê duyệt Data Owner và Ops Consumer Owner**, owner, reason, expiry.
- Hard security/privacy failures bằng 0; không có override để lộ dữ liệu.
- Nếu hết hạn hoặc chưa đủ hai phê duyệt, **BLOCK**.

Với một **approval hợp lệ trong fixture**: **Ops = READY_WITH_LIMITATIONS**, không phải READY đầy đủ.

## 9. Bản đồ trách nhiệm theo data lifecycle

| Chặng | Bằng chứng | Responsible | Accountable cho quyết định tương ứng |
|---|---|---|---|
| Nguồn tạo event | Source event ID, hash, manifest, source contract | Source Producer | Source Owner |
| Ingestion | Attempts, offsets, schema, quarantine vận hành | Custodian | Platform/Service Owner |
| Standardization | Field normalization, units, mapping | Steward + Custodian | Data Owner về nghĩa; Custodian về triển khai |
| Validation | Rule version, decision, reason, affected keys | Steward, rule implementer | Data Owner về policy |
| Reference lookup | SCD effective matches, missing/overlap | Reference Steward/Owner | Reference Data Owner |
| Raw→fact materialization | Unique key/value parity, transaction/outbox | Custodian | Platform/Service Owner về tính toàn vẹn triển khai |
| Publish | Publication version, consumers, ACL, checksum | Custodian | Consumer Owner về sử dụng; Data Owner về correction |
| Monitoring | Freshness, completeness, drift, alert routing | Steward + Custodian | Data Owner về chất lượng |
| Issue/exception | Incident record, waiver, SLA, owner | Steward | Data Owner hoặc owner của quyết định |
| Consumer usage | Scope, labels, expiry, outcome/error reports | Consumer team | Consumer Owner |

**Hai người có trách nhiệm giải trình ở hai lớp không nhất thiết là “hai A” cho một action.** Hãy định danh action rõ: **“triển khai transaction code”** khác với **“chấp thuận điều kiện nghiệp vụ cho settlement”**.

### 9.1. Đừng đổ mọi lỗi cho Data Steward

Steward nhận và phân loại issue, nhưng nếu 20 events chưa được producer gửi, Steward không thể tự tạo các events đó. Nếu reference SCD bị sai, Steward data product có thể xác định tác động nhưng reference owner phải sửa trong **quy trình source-of-truth của reference**.

## 10. Registry trách nhiệm phải có phiên bản và hiệu lực

Một bảng phân công tối thiểu:

| Trường | Ý nghĩa |
|---|---|
| `dataset_id` | Data product có governance scope |
| `role_code` | DATA_OWNER, DATA_STEWARD, DATA_CUSTODIAN, SOURCE_PRODUCER… |
| `principal_id` | Người/nhóm định danh ổn định, không dùng tên hiển thị làm khóa |
| `scope_key` | Dataset/tenant/source/field/consumer nếu phân vai có cấp nhỏ hơn |
| `valid_from/valid_to` | Khoảng hiệu lực nửa mở |
| `assignment_status` | PROPOSED, ACTIVE, REVOKED |
| `approval_ref` | Ai phê duyệt phân công theo chính sách |
| `delegated_from` | Người ủy quyền và phạm vi, nếu có |
| `backup_principal` | Bên thay khi nghỉ, với điều kiện kích hoạt |
| `effective_policy_version` | Quy trình/quyền cho thời kỳ đó |
| `evidence_ref` | Nguồn đã xác minh assignment |
| `review_due_at` | Ngày rà soát trách nhiệm |

Không chỉ kiểm “có owner tại thời điểm hiện tại”. Với báo cáo RCA, phải biết **ai là owner khi incident xảy ra**, chứ không gắn ngược owner mới lên quyết định cũ.

### 10.1. Chặn owner chồng lấn và owner gap

Các phép kiểm cần có:

```text
for each governed dataset + scope + point in time:
  active accountable DATA_OWNER count = 1
  no overlapping approved DATA_OWNER intervals
  owner principal is active/authorized
  delegated approvals limited by scope/expiry
  RACI A exists for every mandatory action
  on-call backup and escalation are reachable
```

Khi owner đổi, không nên chỉ cập nhật trực tiếp một row. Dùng **append-only assignment history** hoặc close interval rồi mở interval mới với approval và migration of open issues. Không chấp nhận `COALESCE(owner,'platform')` vì điều đó tự động đổi trách nhiệm nghiệp vụ sang nhóm kỹ thuật mà không có thỏa thuận.

## 11. Phân công trách nhiệm cho từng loại lỗi

Với B42? Không: fixture governance của bài này là **`orders_curated/T1/source-W0-v1`** riêng.

| Tín hiệu | Ai phát hiện | Ai nhận làm | Ai xác nhận sửa | Ai chịu tác động |
|---|---|---|---|---|
| Manifest expected=1.000, observed=980 | Monitor, Steward | Source Producer | Source Owner + Steward đối soát manifest | Finance, Ops |
| 12 INVALID_AMOUNT | Rule engine, Steward | Source Producer + business SME | Data Owner/Finance amount semantics; Custodian chạy lại | Finance và các phân tích amount |
| 10 MISSING_MERCHANT | Validity/completeness rule | Source Producer | Steward đối soát source correction | Finance/Ops tùy field |
| 8 UNKNOWN_MERCHANT_REF | Referencial integrity rule | Reference Owner | Reference Steward + domain owner xác nhận hiệu lực | Consumer dùng merchant breakdown |
| accepted→fact key mismatch | Reconciliation job | Custodian | Platform owner + Steward xác nhận diff=0 | Mọi consumer affected |
| Publication quá cutoff | Timeliness monitor | Pipeline/platform hoặc Source tùy first divergence | Owner của service và consumer | Finance |
| Data leak/cross-tenant | Security monitor | Security incident response + Custodian | Security/Privacy Owner | Tất cả consumer có quyền truy cập |

**Định tuyến theo nguyên nhân đã chứng minh**, không theo triệu chứng dashboard. Khi chưa biết nguyên nhân, Steward làm **triage owner** để tránh “không ai nhận”, nhưng không thay thế root-cause owner sau khi xác định.

### 11.1. Tránh nhiều ticket cùng một nguồn lỗi

Ba nhóm có thể mở ticket về P1 chậm, missing manifest và downstream freshness. Dùng `incident_id` chung, các sub-tasks cho producer, custodian, reference owner và consumer. Giữ link giữa **source issue, DQ rule violations, downstream impact, approval và remediation run**.

## 12. Quy tắc chất lượng cũng có chủ sở hữu

Một rule register không nên chỉ có SQL expression. Tối thiểu:

```yaml
rule_id: ORDERS_AMOUNT_POSITIVE
rule_version: v4
data_product: orders_curated
business_definition: positive amount for submitted sale
grain: tenant+source+event_id
scope: accepted sale events
sql_predicate: amount_minor > 0
severity: CRITICAL_FOR_SETTLEMENT
rule_owner_role: DATA_OWNER
rule_steward_role: DATA_STEWARD
technical_implementer_role: DATA_CUSTODIAN
consumer_policies:
  FINANCE_SETTLEMENT: BLOCK_IF_ANY_VIOLATION
  OPS_DASHBOARD: EXCLUDE_INVALID_FROM_PREVIEW
evaluation_population: deduplicated_raw_unique
unknown_handling: QUARANTINE_AND_ESCALATE
effective_from: 2026-12-01T00:00:00Z
approval_ref: dq-rule-approval-v4
required_evidence:
  - source_snapshot
  - manifest
  - decision_reason
  - accepted_fact_key_diff
```

Đây là **mẫu nội dung giả định**. Không được suy mọi sale có amount>0 ở các miền nghiệp vụ khác; refund, điều chỉnh hoặc zero-price promotion có thể có quy tắc khác. Data Owner/Finance phải xác nhận business semantics trước khi áp.

### 12.1. Ai được thay ngưỡng?

Đổi từ `error_rate<=1%` thành `<=5%` làm tỷ lệ PASS tăng nhưng không chứng minh nguồn tốt hơn. Cần:

1. Change request nêu **metric definition, cohort, numerator/denominator, use case**.
2. Phân tích lịch sử, counterfactual và false positives/false negatives.
3. Data Owner duyệt chính sách chất lượng.
4. Consumer Owner xác nhận tác động nếu SLA/decision thay đổi.
5. Security/Legal duyệt nếu ảnh hưởng dữ liệu nhạy cảm hoặc compliance.
6. Custodian/Engineer triển khai và kiểm thử.
7. Ghi **rule/policy version, effective time, approval, rollback plan**.
8. Theo dõi sau đổi, không ghi đè metric history.

### 12.2. Rule owner và incident owner có thể khác nhau

Người phê duyệt ngưỡng độ mới không nhất thiết là người sửa connector bị treo. Rule Owner quyết định **thế nào là lỗi**, còn service owner xử lý **vì sao hiện tại vượt ngưỡng**.

## 13. Hợp đồng giữa producer và data product

Một **data contract** nên ghi:

- Identity/grain: `tenant,source_system,event_id` là unique business event, thế nào là correction.
- Schema và semantic version: money units, timezone, required fields, enum.
- Delivery cadence và cutoff: daily/batch/stream, expected partitions, watermark/grace.
- Manifest: expected unique, checksum/key inventory, close/verified.
- Retry semantics: same event ID/hash duplicate no-op; different hash conflict.
- Reference dependencies: merchant mapping version, valid-time lookup.
- Quality responsibilities: rule owner, source remediation owner, technical operation owner.
- Error interface: quarantine with reason, raw ref, retention, replay path.
- Incident SLA: alert ACK, first response, repair deadline, escalation.
- Change notification: producer schema release, reference version, data availability.
- Lineage/privacy: source of truth, classification, authorized downstream use.

**Producer có nghĩa vụ cung cấp bằng chứng**, không chỉ gửi một file. `COUNT(raw)=980` không chứng minh nguồn đã giao đủ 1.000 nếu manifest không được xác nhận. Khi source không phát hành manifest, coverage là `UNKNOWN_SOURCE_COMPLETENESS` hoặc baseline estimate có nhãn, không tự lấy observed=expected.

## 14. Consumer contract: “đạt chất lượng” phụ thuộc mục đích

Hai consumer sử dụng **cùng snapshot** nhưng có thể có **readiness khác nhau**.

| Điều kiện | Finance Settlement | Ops Dashboard |
|---|---|---|
| Source manifest verified | Bắt buộc | Bắt buộc để biết mức thiếu; nếu thiếu cần BLOCK/UNKNOWN |
| Source unique coverage | 100% | Có thể preview khi thiếu, phải disclose |
| Invalid amount | 0 unresolved | Không được hiển thị invalid records |
| Unknown merchant reference | Không chấp nhận trong settlement | Exclude/label, review giới hạn |
| Accepted→fact key/value parity | Bắt buộc | Bắt buộc đối với accepted projection |
| Timeliness | Deadline quyết toán | SLA hiển thị tạm, có expiry |
| Security/access | Không thể waive | Không thể waive |
| Publication revision | Approved current revision | Preview version có nhãn |
| Exception approval | Không cho preview waiver thay settlement hard gates | Data Owner + Ops Consumer Owner |
| Kết quả fixture | **BLOCK** | **READY_WITH_LIMITATIONS nếu đủ approval** |

**Không suy “Ops cho phép dùng sai amount”**: Ops chỉ được dùng **950 accepted events đã có giá trị hợp lệ và fact parity**. Những bản ghi invalid vẫn bị cách ly; 20 source missing vẫn phải được ghi nhận công khai. Khi preview được duyệt, label cần ghi **as-of, source coverage, loại bản ghi bị loại, owner, expiry, intended use**.

### 14.1. Có ba trạng thái khác nhau

```text
TEST_EXECUTION:
  PASS / FAIL / SKIPPED / INFRA_ERROR

QUALITY_EVIDENCE:
  MEASURED_FINAL / PROVISIONAL / UNKNOWN
  / NOT_COMPARABLE / MISSING_MEASUREMENT

CONSUMER_READINESS:
  READY / READY_WITH_LIMITATIONS / BLOCK
  / NOT_READY / UNKNOWN
```

Ví dụ technical tests chạy thành công (execution PASS) và phát hiện đúng 30 quarantined/20 missing; đó là **test PASS**, không phải **Finance READY**. Data Steward có thể xác nhận báo cáo metric đúng mà **không** được cấp quyền thay Finance ra quyết định dùng dữ liệu.

## 15. Ngoại lệ chất lượng phải được quản trị, không phải một checkbox

Một waiver/exception hợp lệ cần:

```text
exception_id
dataset / tenant / source_snapshot / time window
consumer_id and approved purpose
reason codes, affected fields/records and risk assessment
scope of usable projection (e.g. accepted-only)
specific controls NOT waived
Data Owner approval (who, when, approval_ref)
Consumer Owner approval (who, when, approval_ref)
Security approval if required by policy
start_at, expires_at, auto-revocation conditions
monitoring/evidence links and issue IDs
notification and display disclaimer
rollback/stop-use obligation
review cadence, status and audit history
```

### 15.1. Quyền không thể miễn bằng data-quality waiver

Không dùng waiver DQ để vượt:

- Quyền truy cập trái phép/cross-tenant/PII exposure.
- Yêu cầu pháp lý hoặc retention bắt buộc.
- Tính toàn vẹn tài chính mà Finance contract cấm miễn.
- Source identity/payload conflict chưa rõ, nếu có khả năng nhân sự kiện.
- Accepted→fact sai khóa hoặc amount ở chính projection đang cấp.
- Quyết định từ một người không có authority hoặc approval hết hạn.

**Miễn ngưỡng** không có nghĩa **xóa sự cố**. Quarantine và 20 source missing vẫn là issues mở với owners và thời hạn khắc phục; waiver chỉ giới hạn **phạm vi sử dụng tạm thời**.

### 15.2. Cách xử lý waiver hết hạn

Ví dụ một preview được duyệt tới `11:00 UTC`:

- Tại `10:20`, đủ hai phê duyệt → có thể READY_WITH_LIMITATIONS.
- Tại **`11:00:00`** theo interval `[approved_at,expires_at)`, waiver **hết hiệu lực**.
- Nếu dữ liệu chưa đủ, readiness trở thành **BLOCK** cho preview mới; cache/consumer phải tuân thủ expiry.
- Gia hạn yêu cầu **new approval/version**, không sửa `expires_at` cũ không có audit.

## 16. Lifecycle của một issue chất lượng

```text
DETECTED
  │
  ├─► TRIAGED (scope/severity/owner/consumer impact)
  │       │
  │       ├─► ASSIGNED (responsible + accountable)
  │       │       │
  │       │       ├─► IN_REMEDIATION
  │       │       │       │
  │       │       │       ├─► VALIDATING_FIX
  │       │       │       │       ├─► RESOLVED_VERIFIED
  │       │       │       │       └─► REOPENED
  │       │       │       └─► ESCALATED
  │       │       └─► ESCALATED
  │       └─► UNKNOWN_OWNER → BLOCK_RELEASE / ESCALATE
  └─► FALSE_POSITIVE_CONFIRMED (with evidence/approval)
```

**Waiver không phải một trạng thái “đã sửa”.** Issue vẫn có thể `IN_REMEDIATION` trong lúc Ops được preview có giới hạn. Việc đóng issue cần **fix evidence**, source/replay reconciliation, consumer notification và regression check, không chỉ “alert đã biến mất”.

### 16.1. Mỗi issue cần những gì?

| Trường | Mục đích |
|---|---|
| `issue_id/source_snapshot/rule_version` | Tái hiện đúng sự cố |
| `business_impact` | Consumer, mức thiệt hại, deadline |
| `affected_unique_count` | Population ảnh hưởng có mẫu số |
| `key_evidence_ref` | Link restricted đến keys, không rò PII |
| `root_cause_owner` | Người có nhiệm vụ sửa nguồn gốc |
| `triage_steward` | Điều phối và theo dõi |
| `accountable_owner` | Người giải trình/duyệt đóng |
| `severity/status/created_at` | Điều phối |
| `SLA/next_update_at` | Tránh mất trách nhiệm |
| `remediation_run_id` | Khôi phục/replay có version |
| `validation_proof` | Raw→decision→fact parity |
| `consumer_ack` | Xác nhận ảnh hưởng/hồi phục |
| `waiver_id` | Nếu đang cho phép preview có hạn |

### 16.2. Root cause có thể chưa biết khi issue được tạo

Ban đầu chỉ biết **missing 20**. Steward nhận trách nhiệm **điều phối** và tạo task nguồn; chưa thể tự kết luận do producer, broker, connector hay manifest sai. Sau profiling theo source partition và offset, issue root owner mới được gán cho nhóm tương ứng. Nếu nguyên nhân chưa rõ, có **triage owner mặc định** nhưng không được đánh dấu incident resolved.

## 17. Escalation, response SLA và trách nhiệm thay thế

Một mô hình mẫu:

| Mức | Điều kiện | Người phải làm |
|---|---|---|
| P0 | Lộ dữ liệu, sai settlement đã công bố, cross-tenant | Security/Incident Commander + Data/Consumer Owners lập tức xử lý |
| P1 | Finance cutoff bị chặn do source thiếu hoặc amount critical | Source/Domain Owner nhận issue, Custodian chặn publication, Steward điều phối |
| P2 | Preview tạm thiếu data có owner/expiry | Steward tạo issue, Ops Owner review limitations |
| P3 | Metric drift không ảnh hưởng hard gates | Steward phân tích baseline/source contract |

**Đây là phân cấp minh họa**, không phải SLA chung. Thời hạn như “ACK 15 phút”, “khắc phục 4 giờ” phải do từng tổ chức/consumer chốt. Khi quá SLA, escalation phải tới **người có quyền thực tế**, không chỉ gửi lại email cho người đang bận.

### 17.1. Backup không nên là “bất kỳ ai trong nhóm”

Backup principal cần được chỉ định và có quyền đúng phạm vi, nhưng **delegation** phải ghi:

```text
delegation_id, primary_principal, backup_principal
scope, allowed_decisions, valid_from/to
approved_by, activation_reason, audit_ref
```

Không được tự cho backup quyền duyệt privacy waiver nếu primary cũng không có quyền đó. Khi một Data Owner tạm nghỉ, người tiếp nhận quyền theo delegation không được xóa lịch sử người đã duyệt waiver trước đó.

## 18. Decision record: tách đề xuất, phê duyệt và thực thi

Một record chuẩn cho quyết định sử dụng có ba lớp:

1. **Proposal:** Steward đề xuất hành động cùng chứng cứ, rủi ro, alternatives.
2. **Authorization:** Người có quyền duyệt, có thể cần Data Owner và Consumer Owner độc lập; recorded scope, expiry, evidence.
3. **Enforcement:** Custodian triển khai filter/ACL/expiry/publication revision; ghi proof và ACK.

Ví dụ `EX-W0-OPS-01`:

```text
proposal_by: u-steward
dataset: orders_curated
snapshot: source-W0-v1
consumer: OPS_DASHBOARD
purpose: operational preview only
projection: accepted-only (950 unique fact keys)
limitations:
  - 20 expected source events not yet received
  - 30 quarantined events excluded
  - not suitable for Finance Settlement
approval_data_owner: u-owner at 10:18Z
approval_consumer_owner: u-ops at 10:19Z
expiry: 2026-12-10T11:00:00Z
security_incidents: 0
requirement: fact keys and amounts match accepted
result_at_10_20Z: READY_WITH_LIMITATIONS
```

Không tạo `exception` trống rồi sau đó điền approval vì hai bước không atomic mà consumer đã nhìn thấy; publication gate phải kiểm **đồng thời mọi điều kiện** vào thời điểm sử dụng.

## 19. PostgreSQL 15+: mô hình quản trị tối thiểu

Ví dụ dưới dùng các bảng `dqgov_*` trong **database/schema thử nghiệm cô lập**. Không chạy seed trên production hoặc thay bảng thật. Production cần thêm migration, RBAC, row-level access, append-only audit, organizational directory integration, immutable snapshots, transaction isolation và legal/retention policies.

### 19.1. Data product và assignments có thời gian hiệu lực

```sql
CREATE TABLE dqgov_dataset (
    dataset_id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    business_grain TEXT NOT NULL,
    classification TEXT NOT NULL,
    governance_policy_version TEXT NOT NULL
);

CREATE TABLE dqgov_assignment (
    dataset_id TEXT NOT NULL
      REFERENCES dqgov_dataset(dataset_id),
    role_code TEXT NOT NULL,
    principal_id TEXT NOT NULL,
    valid_from TIMESTAMPTZ NOT NULL,
    valid_to TIMESTAMPTZ,
    assignment_status TEXT NOT NULL,
    approval_ref TEXT NOT NULL,
    PRIMARY KEY (
      dataset_id,role_code,principal_id,valid_from
    ),
    CHECK (
      role_code IN (
        'DATA_OWNER','DATA_STEWARD',
        'DATA_CUSTODIAN','SOURCE_PRODUCER',
        'REFERENCE_OWNER','SECURITY_OWNER'
      )
    ),
    CHECK (
      assignment_status IN (
        'PROPOSED','ACTIVE','REVOKED'
      )
    ),
    CHECK (
      valid_to IS NULL OR valid_to>valid_from
    )
);
```

Một người chịu trách nhiệm `SOURCE_PRODUCER` có thể là nhóm hệ nguồn; principal_id cần trỏ tới **directory identity ổn định** và có escalation path, không phải tên hiển thị.

### 19.2. Kiểm soát overlap của Data Owner

Ở môi trường PostgreSQL cho phép cài extension `btree_gist`:

```sql
CREATE EXTENSION IF NOT EXISTS btree_gist;

ALTER TABLE dqgov_assignment
ADD CONSTRAINT dqgov_one_active_owner_time_range
EXCLUDE USING gist (
  dataset_id WITH =,
  tstzrange(
    valid_from,
    COALESCE(valid_to, 'infinity'::TIMESTAMPTZ),
    '[)'
  ) WITH &&
)
WHERE (
  role_code='DATA_OWNER'
  AND assignment_status='ACTIVE'
);
```

Constraint này ngăn **hai owner ACTIVE cùng dataset có thời gian chồng lấn**. Nó **không bảo đảm luôn có một owner**; cần query/gate riêng phát hiện **0 owner**. Nó cũng không bảo vệ scope field/tenant nhỏ hơn, delegation, revoked history, approval role hay transaction-level handover đầy đủ nếu mô hình thực tế phức tạp hơn.

**Không tự cài extension trên production** khi chưa có change approval/privileges; đây là ví dụ schema test. Nếu không có `btree_gist`, cần phương án transaction/trigger/normalized owner windows và kiểm concurrency tương ứng.

### 19.3. RACI action registry

```sql
CREATE TABLE dqgov_raci (
    dataset_id TEXT NOT NULL
      REFERENCES dqgov_dataset(dataset_id),
    action_code TEXT NOT NULL,
    role_code TEXT NOT NULL,
    raci_type CHAR(1) NOT NULL,
    policy_version TEXT NOT NULL,
    PRIMARY KEY (
      dataset_id,action_code,role_code
    ),
    CHECK (raci_type IN ('R','A','C','I'))
);

CREATE UNIQUE INDEX dqgov_one_A_per_action
ON dqgov_raci(dataset_id,action_code)
WHERE raci_type='A';
```

Index bảo đảm **không quá một A cho một action**, nhưng **không bảo đảm tối thiểu một A**. Phải so với danh sách mandatory actions. Nếu một role là A nhưng **không có assigned principal ACTIVE**, vẫn là **ACCOUNTABILITY_GAP**.

### 19.4. Hợp đồng consumer

```sql
CREATE TABLE dqgov_consumer_contract (
    dataset_id TEXT NOT NULL
      REFERENCES dqgov_dataset(dataset_id),
    consumer_id TEXT NOT NULL,
    consumer_owner_principal TEXT NOT NULL,
    allowed_purpose TEXT NOT NULL,
    allow_limited_preview BOOLEAN NOT NULL,
    require_full_source BOOLEAN NOT NULL,
    require_zero_quarantine BOOLEAN NOT NULL,
    contract_version TEXT NOT NULL,
    active BOOLEAN NOT NULL,
    PRIMARY KEY (dataset_id,consumer_id)
);
```

**Chính sách an ninh không phải một checkbox consumer có thể bỏ qua**; mọi consumer phải qua common security/privacy hard gates trước, dù hợp đồng có `allow_limited_preview=TRUE`.

## 20. PostgreSQL: evidence, issues, ngoại lệ và fact keys

### 20.1. Snapshot evidence với mẫu số rõ ràng

```sql
CREATE TABLE dqgov_snapshot_evidence (
    dataset_id TEXT NOT NULL
      REFERENCES dqgov_dataset(dataset_id),
    source_snapshot_id TEXT NOT NULL,
    window_start TIMESTAMPTZ NOT NULL,
    window_end TIMESTAMPTZ NOT NULL,
    evaluated_at TIMESTAMPTZ NOT NULL,
    manifest_closed BOOLEAN NOT NULL,
    manifest_verified BOOLEAN NOT NULL,
    expected_unique BIGINT NOT NULL,
    observed_raw_unique BIGINT NOT NULL,
    accepted_unique BIGINT NOT NULL,
    quarantined_unique BIGINT NOT NULL,
    pending_unique BIGINT NOT NULL,
    critical_quarantine_unique BIGINT NOT NULL,
    security_incident_count BIGINT NOT NULL,
    source_manifest_ref TEXT NOT NULL,
    rule_version TEXT NOT NULL,
    reference_version TEXT NOT NULL,
    PRIMARY KEY (dataset_id,source_snapshot_id),
    CHECK (window_end>window_start),
    CHECK (expected_unique>=0),
    CHECK (observed_raw_unique>=0),
    CHECK (accepted_unique>=0),
    CHECK (quarantined_unique>=0),
    CHECK (pending_unique>=0),
    CHECK (critical_quarantine_unique>=0),
    CHECK (security_incident_count>=0),
    CHECK (
      accepted_unique+quarantined_unique+
      pending_unique=observed_raw_unique
    ),
    CHECK (
      critical_quarantine_unique<=quarantined_unique
    )
);
```

**Không lấy `expected_unique` từ chính observed raw count**; nó phải có nguồn manifest đã đóng/xác minh. Aggregate evidence chưa thay **event-key-level reconciliation**; bảng sự kiện/fact bên dưới minh họa điều đó.

### 20.2. Raw unique/decision và accepted fact

```sql
CREATE TABLE dqgov_event (
    source_snapshot_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    partition_id TEXT NOT NULL,
    amount_minor NUMERIC(20,0) NOT NULL,
    currency_code TEXT NOT NULL,
    disposition TEXT NOT NULL,
    primary_reason TEXT,
    PRIMARY KEY (source_snapshot_id,event_id),
    CHECK (
      disposition IN (
        'ACCEPTED','QUARANTINED','PENDING'
      )
    ),
    CHECK (
      (disposition='QUARANTINED'
       AND primary_reason IS NOT NULL)
      OR
      (disposition<>'QUARANTINED'
       AND primary_reason IS NULL)
    )
);

CREATE TABLE dqgov_fact (
    source_snapshot_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    amount_minor NUMERIC(20,0) NOT NULL,
    currency_code TEXT NOT NULL,
    publication_revision BIGINT NOT NULL,
    PRIMARY KEY (source_snapshot_id,event_id),
    FOREIGN KEY (source_snapshot_id,event_id)
      REFERENCES dqgov_event(
        source_snapshot_id,event_id
      ),
    CHECK (publication_revision>0)
);
```

**Giới hạn:** FK không chặn fact của một event `QUARANTINED`. Cần kiểm accepted→fact theo keys và values trước publication; production nên enforce tại transaction/state-machine hoặc trigger phù hợp. Trong ví dụ, `dqgov_event` đã được dedup theo event ID đúng identity; production phải kiểm raw hash conflicts/correction version từ source delivery log riêng.

### 20.3. Issue registry

```sql
CREATE TABLE dqgov_issue (
    issue_id TEXT PRIMARY KEY,
    dataset_id TEXT NOT NULL
      REFERENCES dqgov_dataset(dataset_id),
    source_snapshot_id TEXT NOT NULL,
    reason_code TEXT NOT NULL,
    affected_count BIGINT NOT NULL,
    affected_population TEXT NOT NULL,
    severity TEXT NOT NULL,
    responsible_role TEXT NOT NULL,
    triage_principal TEXT NOT NULL,
    issue_status TEXT NOT NULL,
    evidence_ref TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    CHECK (affected_count>=0),
    CHECK (
      severity IN ('CRITICAL','HIGH','MEDIUM','LOW')
    ),
    CHECK (
      issue_status IN (
        'DETECTED','TRIAGED','ASSIGNED',
        'IN_REMEDIATION','VALIDATING_FIX',
        'RESOLVED_VERIFIED','ESCALATED'
      )
    )
);
```

Issue `MISSING_SOURCE_COUNT` có `affected_population='expected_not_observed'`, không trộn 20 với 30 quarantined events. **Cùng một event có thể xuất hiện trong nhiều reasons** ở thực tế; tổng issue counts không mặc định bằng số unique affected.

### 20.4. Ngoại lệ consumer có thời hạn

```sql
CREATE TABLE dqgov_exception (
    exception_id TEXT PRIMARY KEY,
    dataset_id TEXT NOT NULL
      REFERENCES dqgov_dataset(dataset_id),
    source_snapshot_id TEXT NOT NULL,
    consumer_id TEXT NOT NULL,
    decision_type TEXT NOT NULL,
    allowed_projection TEXT NOT NULL,
    limitations TEXT NOT NULL,
    data_owner_principal TEXT NOT NULL,
    consumer_owner_principal TEXT NOT NULL,
    data_owner_approved_at TIMESTAMPTZ NOT NULL,
    consumer_owner_approved_at TIMESTAMPTZ NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    approval_ref TEXT NOT NULL,
    exception_status TEXT NOT NULL,
    CHECK (
      decision_type='READY_WITH_LIMITATIONS'
    ),
    CHECK (
      exception_status IN (
        'ACTIVE','REVOKED','EXPIRED'
      )
    ),
    CHECK (
      expires_at>data_owner_approved_at
      AND expires_at>consumer_owner_approved_at
    ),
    FOREIGN KEY (dataset_id,consumer_id)
      REFERENCES dqgov_consumer_contract(
        dataset_id,consumer_id
      )
);
```

Trong production cần append-only versions và revoke events: update `exception_status` hiện hành không được xóa audit approvals. Bảng demo chưa bắt buộc `approval_ref` là chữ ký hợp lệ, chưa có whitelist policy cho projection và chưa kiểm `security/legal` phức tạp; application gate phải làm rõ.

## 21. PostgreSQL: seed fixture quản trị và hai consumer

### 21.1. Dataset và assignments

```sql
INSERT INTO dqgov_dataset VALUES (
  'orders_curated','T1','ORDER_API',
  'tenant+source+event_id','INTERNAL','gov-v1'
);

INSERT INTO dqgov_assignment (
  dataset_id,role_code,principal_id,
  valid_from,valid_to,assignment_status,approval_ref
)
VALUES
('orders_curated','DATA_OWNER','u-owner',
 '2026-01-01T00:00:00Z',NULL,'ACTIVE','assign-01'),
('orders_curated','DATA_STEWARD','u-steward',
 '2026-01-01T00:00:00Z',NULL,'ACTIVE','assign-02'),
('orders_curated','DATA_CUSTODIAN','u-platform',
 '2026-01-01T00:00:00Z',NULL,'ACTIVE','assign-03'),
('orders_curated','SOURCE_PRODUCER','u-producer',
 '2026-01-01T00:00:00Z',NULL,'ACTIVE','assign-04'),
('orders_curated','REFERENCE_OWNER','u-reference',
 '2026-01-01T00:00:00Z',NULL,'ACTIVE','assign-05'),
('orders_curated','SECURITY_OWNER','u-security',
 '2026-01-01T00:00:00Z',NULL,'ACTIVE','assign-06');
```

### 21.2. Finance và Ops contracts

```sql
INSERT INTO dqgov_consumer_contract (
  dataset_id,consumer_id,consumer_owner_principal,
  allowed_purpose,allow_limited_preview,
  require_full_source,require_zero_quarantine,
  contract_version,active
)
VALUES
('orders_curated','FINANCE_SETTLEMENT','u-finance',
 'Approved financial settlement',FALSE,TRUE,TRUE,
 'finance-contract-v1',TRUE),
('orders_curated','OPS_DASHBOARD','u-ops',
 'Provisional operations dashboard',TRUE,FALSE,FALSE,
 'ops-contract-v1',TRUE);
```

### 21.3. Snapshot evidence

```sql
INSERT INTO dqgov_snapshot_evidence (
  dataset_id,source_snapshot_id,
  window_start,window_end,evaluated_at,
  manifest_closed,manifest_verified,
  expected_unique,observed_raw_unique,
  accepted_unique,quarantined_unique,pending_unique,
  critical_quarantine_unique,security_incident_count,
  source_manifest_ref,rule_version,reference_version
)
VALUES (
  'orders_curated','source-W0-v1',
  '2026-12-10T10:00:00Z',
  '2026-12-10T10:10:00Z',
  '2026-12-10T10:15:00Z',
  TRUE,TRUE,
  1000,980,950,30,0,12,0,
  'restricted://manifest/source-W0-v1',
  'order-rules-v4','merchant-ref-v2'
);
```

`expected=1000` và `raw=980` từ **hai nguồn bằng chứng khác nhau** trong fixture. Nếu manifest không verified thì coverage không được gọi PASS dù số lượng có vẻ hợp lý.

### 21.4. Tạo 980 raw unique với 30 quarantine events

```sql
INSERT INTO dqgov_event (
  source_snapshot_id,event_id,partition_id,
  amount_minor,currency_code,disposition,primary_reason
)
SELECT
  'source-W0-v1',
  'E' || LPAD(i::TEXT,4,'0'),
  CASE WHEN i<=500 THEN 'P0' ELSE 'P1' END,
  CASE WHEN i BETWEEN 951 AND 962
       THEN -100
       ELSE 10000+i END,
  'VND',
  CASE WHEN i<=950
       THEN 'ACCEPTED'
       ELSE 'QUARANTINED' END,
  CASE
    WHEN i BETWEEN 951 AND 962
      THEN 'INVALID_AMOUNT'
    WHEN i BETWEEN 963 AND 972
      THEN 'MISSING_MERCHANT'
    WHEN i BETWEEN 973 AND 980
      THEN 'UNKNOWN_MERCHANT_REF'
    ELSE NULL
  END
FROM GENERATE_SERIES(1,980) AS i;
```

**Dữ liệu âm trong raw là tình huống invalid cố ý**, không phải đề xuất cho phép accepted amount âm. Có đúng 12+10+8=30 unique quarantined. P0 có 500 events, P1 có 480; manifest expected 1.000 không cung cấp expected event IDs cụ thể của 20 thiếu.

### 21.5. Fact fixture chỉ gồm accepted events

```sql
INSERT INTO dqgov_fact (
  source_snapshot_id,event_id,amount_minor,
  currency_code,publication_revision
)
SELECT
  source_snapshot_id,event_id,amount_minor,
  currency_code,1
FROM dqgov_event
WHERE source_snapshot_id='source-W0-v1'
  AND disposition='ACCEPTED';
```

Đây là **seed để minh họa governance gate/query**, không phải chứng minh pipeline integration đã chạy thật. Khi kiểm production, **actual facts phải được pipeline viết** còn expected keys/values phải được xác minh độc lập.

### 21.6. Bốn issues có root-responsible roles

```sql
INSERT INTO dqgov_issue VALUES
('ISS-SRC-20','orders_curated','source-W0-v1',
 'MISSING_SOURCE_COUNT',20,'expected_not_observed',
 'HIGH','SOURCE_PRODUCER','u-steward','ASSIGNED',
 'restricted://incident/ISS-SRC-20',
 '2026-12-10T10:16:00Z'),
('ISS-AMT-12','orders_curated','source-W0-v1',
 'INVALID_AMOUNT',12,'raw_unique_quarantined',
 'CRITICAL','SOURCE_PRODUCER','u-steward',
 'IN_REMEDIATION','restricted://incident/ISS-AMT-12',
 '2026-12-10T10:16:00Z'),
('ISS-MER-10','orders_curated','source-W0-v1',
 'MISSING_MERCHANT',10,'raw_unique_quarantined',
 'HIGH','SOURCE_PRODUCER','u-steward','ASSIGNED',
 'restricted://incident/ISS-MER-10',
 '2026-12-10T10:16:00Z'),
('ISS-REF-08','orders_curated','source-W0-v1',
 'UNKNOWN_MERCHANT_REF',8,'raw_unique_quarantined',
 'HIGH','REFERENCE_OWNER','u-steward','ASSIGNED',
 'restricted://incident/ISS-REF-08',
 '2026-12-10T10:16:00Z');
```

Số 20 ở issue nguồn là **gap theo manifest count**, không mô tả 20 raw event IDs. Root owner có thể được cập nhật sau điều tra vì producer/connector/manifest đều có thể là nguyên nhân. Không gán “đã xác định root cause” chỉ vì ticket được route tới SOURCE_PRODUCER.

### 21.7. Ngoại lệ preview Ops được đồng phê duyệt

```sql
INSERT INTO dqgov_exception VALUES (
  'EX-W0-OPS-01',
  'orders_curated','source-W0-v1','OPS_DASHBOARD',
  'READY_WITH_LIMITATIONS',
  'ACCEPTED_ONLY',
  '950 accepted facts; 30 quarantined excluded; '
  || '20 source expected not observed; '
  || 'not for Finance settlement',
  'u-owner','u-ops',
  '2026-12-10T10:18:00Z',
  '2026-12-10T10:19:00Z',
  '2026-12-10T11:00:00Z',
  'dual-approval-OPS-W0',
  'ACTIVE'
);
```

Một dòng waiver tồn tại trong database **chưa đủ chứng minh tính hợp lệ**: phải xác minh identity của người phê duyệt, authority tại thời điểm quyết định, phạm vi accepted-only, consumer, version, expiry, hard security gates và proof fact parity.

## 22. SQL: kiểm tra chỉ có một Data Owner đang hiệu lực

### 22.1. Kiểm tại thời điểm đánh giá cố định

```sql
WITH params AS (
  SELECT TIMESTAMPTZ
    '2026-12-10T10:20:00Z' AS as_of
),
current_owners AS (
  SELECT a.*
  FROM dqgov_assignment a
  CROSS JOIN params p
  WHERE a.dataset_id='orders_curated'
    AND a.role_code='DATA_OWNER'
    AND a.assignment_status='ACTIVE'
    AND a.valid_from<=p.as_of
    AND (
      a.valid_to IS NULL
      OR p.as_of<a.valid_to
    )
)
SELECT
  COUNT(*) AS active_owner_count,
  CASE
    WHEN COUNT(*)=1 THEN 'PASS_ONE_OWNER'
    WHEN COUNT(*)=0 THEN 'BLOCK_OWNER_GAP'
    ELSE 'BLOCK_OWNER_CONFLICT'
  END AS ownership_gate
FROM current_owners;
```

Fixture: `active_owner_count=1`, `PASS_ONE_OWNER`.

Nếu có **0 owner**, không dùng `COALESCE(owner,'u-platform')`; Custodian có quyền kỹ thuật không tự thành Data Owner. Nếu có **2**, không chọn `MIN(principal_id)` để “giải quyết” xung đột thẩm quyền.

### 22.2. Kiểm role assigned cho một issue

```sql
WITH p AS (
  SELECT TIMESTAMPTZ
    '2026-12-10T10:20:00Z' AS as_of
)
SELECT
  i.issue_id,i.reason_code,i.responsible_role,
  COUNT(a.principal_id) AS assigned_responsibles,
  CASE
    WHEN COUNT(a.principal_id)=0
      THEN 'BLOCK_UNSTAFFED_RESPONSIBILITY'
    ELSE 'PASS_ROLE_ASSIGNED'
  END AS routing_gate
FROM dqgov_issue i
CROSS JOIN p
LEFT JOIN dqgov_assignment a
  ON a.dataset_id=i.dataset_id
 AND a.role_code=i.responsible_role
 AND a.assignment_status='ACTIVE'
 AND a.valid_from<=p.as_of
 AND (a.valid_to IS NULL OR p.as_of<a.valid_to)
WHERE i.dataset_id='orders_curated'
  AND i.source_snapshot_id='source-W0-v1'
GROUP BY i.issue_id,i.reason_code,i.responsible_role
ORDER BY i.issue_id;
```

Fixture: cả bốn issues có role assigned. **Kết quả này chưa chứng minh người đó đã ACK incident**, đủ năng lực xử lý hoặc đang trực; cần query `assigned_principal/on_call/ack_deadline` và escalation riêng.

### 22.3. Kiểm RACI thiếu A

Giả sử chuẩn hóa các action bắt buộc vào bảng `dqgov_raci`:

```sql
INSERT INTO dqgov_raci (
  dataset_id,action_code,role_code,raci_type,policy_version
)
VALUES
('orders_curated','APPROVE_DATA_DEFINITION',
 'DATA_OWNER','A','gov-v1'),
('orders_curated','APPROVE_DATA_DEFINITION',
 'DATA_STEWARD','R','gov-v1'),
('orders_curated','TRIAGE_DATA_INCIDENT',
 'DATA_OWNER','A','gov-v1'),
('orders_curated','TRIAGE_DATA_INCIDENT',
 'DATA_STEWARD','R','gov-v1'),
('orders_curated','REPAIR_SOURCE',
 'SOURCE_PRODUCER','A','gov-v1'),
('orders_curated','REPAIR_SOURCE',
 'DATA_STEWARD','C','gov-v1'),
('orders_curated','REPAIR_REFERENCE',
 'REFERENCE_OWNER','A','gov-v1'),
('orders_curated','REPAIR_REFERENCE',
 'DATA_CUSTODIAN','R','gov-v1'),
('orders_curated','REPAIR_PIPELINE',
 'DATA_CUSTODIAN','A','gov-v1'),
('orders_curated','REPAIR_PIPELINE',
 'DATA_STEWARD','C','gov-v1');
```

Query coverage từ **danh sách actions bắt buộc độc lập**:

```sql
WITH required_actions(action_code) AS (
  VALUES
    ('APPROVE_DATA_DEFINITION'),
    ('TRIAGE_DATA_INCIDENT'),
    ('REPAIR_SOURCE'),
    ('REPAIR_REFERENCE'),
    ('REPAIR_PIPELINE')
),
a_count AS (
  SELECT
    q.action_code,
    COUNT(r.role_code) FILTER (
      WHERE r.raci_type='A'
    ) AS accountables
  FROM required_actions q
  LEFT JOIN dqgov_raci r
    ON r.dataset_id='orders_curated'
   AND r.action_code=q.action_code
  GROUP BY q.action_code
)
SELECT
  action_code,accountables,
  CASE
    WHEN accountables=1 THEN 'PASS_RACI_A'
    WHEN accountables=0 THEN 'BLOCK_MISSING_A'
    ELSE 'BLOCK_MULTIPLE_A'
  END AS gate
FROM a_count
ORDER BY action_code;
```

Expected **5 PASS_RACI_A**. Query chỉ đếm role A; còn phải xác minh principal ACTIVE/authorized tại as-of và approval thực tế trong quyết định. Consumer readiness actions có thể ở **consumer contract + approval register riêng**, không nhất thiết đều nằm trong bảng RACI dataset này.

## 23. SQL: đối soát dữ liệu để tránh phê duyệt trên số liệu sai

### 23.1. Đối soát raw unique, accepted và quarantine

```sql
SELECT
  COUNT(*) AS raw_unique,
  COUNT(*) FILTER (
    WHERE disposition='ACCEPTED'
  ) AS accepted_unique,
  COUNT(*) FILTER (
    WHERE disposition='QUARANTINED'
  ) AS quarantined_unique,
  COUNT(*) FILTER (
    WHERE disposition='PENDING'
  ) AS pending_unique
FROM dqgov_event
WHERE source_snapshot_id='source-W0-v1';
```

Kết quả: `980 raw, 950 accepted, 30 quarantined, 0 pending`. So với `dqgov_snapshot_evidence` và manifest; không chỉ dùng tổng row counts nếu có nguy cơ sai identity.

### 23.2. Kiểm đúng primary reasons

```sql
SELECT
  primary_reason,
  COUNT(*) AS distinct_quarantined_events
FROM dqgov_event
WHERE source_snapshot_id='source-W0-v1'
  AND disposition='QUARANTINED'
GROUP BY primary_reason
ORDER BY primary_reason;
```

Kết quả `INVALID_AMOUNT=12`, `MISSING_MERCHANT=10`, `UNKNOWN_MERCHANT_REF=8`. Nếu một event có nhiều rule failures, **primary_reason** chỉ là một phân loại; phải lưu multi-reason violations riêng và đếm `COUNT(DISTINCT event_id)` khi tính affected rate.

### 23.3. Key/value parity từ accepted đến facts

```sql
WITH accepted AS (
  SELECT event_id,amount_minor,currency_code
  FROM dqgov_event
  WHERE source_snapshot_id='source-W0-v1'
    AND disposition='ACCEPTED'
),
facts AS (
  SELECT event_id,amount_minor,currency_code
  FROM dqgov_fact
  WHERE source_snapshot_id='source-W0-v1'
),
diff AS (
  SELECT
    COALESCE(a.event_id,f.event_id) AS event_id,
    CASE
      WHEN a.event_id IS NULL
        THEN 'FACT_WITHOUT_ACCEPTED'
      WHEN f.event_id IS NULL
        THEN 'ACCEPTED_NOT_PUBLISHED'
      WHEN a.amount_minor IS DISTINCT FROM f.amount_minor
        OR a.currency_code IS DISTINCT FROM f.currency_code
        THEN 'VALUE_MISMATCH'
      ELSE 'MATCH'
    END AS result
  FROM accepted a
  FULL OUTER JOIN facts f
    ON f.event_id=a.event_id
)
SELECT result,COUNT(*) AS event_count
FROM diff
GROUP BY result
ORDER BY result;
```

Fixture: **MATCH=950** và không có mismatch. **Đây chỉ là chứng cứ correctness của accepted→fact trong fixture.** Không biến 950 facts đúng thành 1.000 source records đầy đủ. Không chỉ so `COUNT(fact)=COUNT(accepted)` vì thiếu E0500 nhưng thừa E0999 vẫn có thể cùng số dòng.

### 23.4. So snapshot evidence với actual counts

```sql
WITH event_stats AS (
  SELECT
    source_snapshot_id,
    COUNT(*) AS raw_n,
    COUNT(*) FILTER (
      WHERE disposition='ACCEPTED'
    ) AS accepted_n,
    COUNT(*) FILTER (
      WHERE disposition='QUARANTINED'
    ) AS quarantine_n,
    COUNT(*) FILTER (
      WHERE disposition='PENDING'
    ) AS pending_n
  FROM dqgov_event
  WHERE source_snapshot_id='source-W0-v1'
  GROUP BY source_snapshot_id
)
SELECT
  e.source_snapshot_id,
  e.expected_unique,
  s.raw_n,
  s.accepted_n,s.quarantine_n,s.pending_n,
  e.expected_unique-s.raw_n AS source_gap,
  CASE
    WHEN NOT e.manifest_verified OR NOT e.manifest_closed
      THEN 'UNKNOWN_MANIFEST'
    WHEN s.raw_n<>e.observed_raw_unique
      OR s.accepted_n<>e.accepted_unique
      OR s.quarantine_n<>e.quarantined_unique
      OR s.pending_n<>e.pending_unique
      THEN 'BLOCK_EVIDENCE_MISMATCH'
    WHEN s.raw_n<e.expected_unique
      THEN 'BLOCK_SOURCE_GAP'
    WHEN s.raw_n>e.expected_unique
      THEN 'BLOCK_EXTRA_SOURCE'
    ELSE 'PASS_SOURCE_COUNTS'
  END AS evidence_gate
FROM dqgov_snapshot_evidence e
JOIN event_stats s
  ON s.source_snapshot_id=e.source_snapshot_id
WHERE e.dataset_id='orders_curated'
  AND e.source_snapshot_id='source-W0-v1';
```

Expected `source_gap=20` và `BLOCK_SOURCE_GAP`. Nếu manifest thiếu hoặc chưa verified, phải báo UNKNOWN trước, không lấy observed làm expected.

## 24. SQL: tính readiness riêng cho từng consumer

Đây là **minh họa policy gate**, không phải công cụ cấp quyền dùng dữ liệu thật. Nó kiểm active Data Owner, manifest, source/decision counts, key/value parity, security incident và exception còn hạn. Production phải bổ sung kiểm approved evidence refs, consumer ACL, cutoff, publication revision, source hash và quality hard gates chi tiết.

### 24.1. Xác định số lượng fact mismatch

```sql
WITH accepted AS (
  SELECT event_id,amount_minor,currency_code
  FROM dqgov_event
  WHERE source_snapshot_id='source-W0-v1'
    AND disposition='ACCEPTED'
),
facts AS (
  SELECT event_id,amount_minor,currency_code
  FROM dqgov_fact
  WHERE source_snapshot_id='source-W0-v1'
)
SELECT
  COUNT(*) FILTER (
    WHERE a.event_id IS NULL
       OR f.event_id IS NULL
       OR a.amount_minor IS DISTINCT FROM f.amount_minor
       OR a.currency_code IS DISTINCT FROM f.currency_code
  ) AS fact_key_or_value_diff
FROM accepted a FULL OUTER JOIN facts f
  ON a.event_id=f.event_id;
```

Expected `0`.

### 24.2. Consumer policy decision tại 10:20 UTC

```sql
WITH p AS (
  SELECT TIMESTAMPTZ
    '2026-12-10T10:20:00Z' AS as_of
),
owner_check AS (
  SELECT
    COUNT(*) AS active_owners,
    MAX(principal_id) AS owner_principal
  FROM dqgov_assignment a
  CROSS JOIN p
  WHERE a.dataset_id='orders_curated'
    AND a.role_code='DATA_OWNER'
    AND a.assignment_status='ACTIVE'
    AND a.valid_from<=p.as_of
    AND (a.valid_to IS NULL OR p.as_of<a.valid_to)
),
accepted AS (
  SELECT event_id,amount_minor,currency_code
  FROM dqgov_event
  WHERE source_snapshot_id='source-W0-v1'
    AND disposition='ACCEPTED'
),
facts AS (
  SELECT event_id,amount_minor,currency_code
  FROM dqgov_fact
  WHERE source_snapshot_id='source-W0-v1'
),
fact_gate AS (
  SELECT
    COUNT(*) FILTER (
      WHERE a.event_id IS NULL
         OR f.event_id IS NULL
         OR a.amount_minor IS DISTINCT FROM f.amount_minor
         OR a.currency_code IS DISTINCT FROM f.currency_code
    ) AS diff_n
  FROM accepted a
  FULL OUTER JOIN facts f ON f.event_id=a.event_id
),
evidence AS (
  SELECT *
  FROM dqgov_snapshot_evidence
  WHERE dataset_id='orders_curated'
    AND source_snapshot_id='source-W0-v1'
)
SELECT
  c.consumer_id,
  e.expected_unique,e.observed_raw_unique,
  e.accepted_unique,e.quarantined_unique,
  f.diff_n AS accepted_fact_diff,
  CASE
    WHEN o.active_owners<>1
      THEN 'BLOCK_OWNER_ACCOUNTABILITY'
    WHEN e.manifest_closed IS DISTINCT FROM TRUE
      OR e.manifest_verified IS DISTINCT FROM TRUE
      THEN 'UNKNOWN_MANIFEST'
    WHEN e.pending_unique<>0
      OR e.accepted_unique+e.quarantined_unique
         <>e.observed_raw_unique
      THEN 'UNKNOWN_DECISION_COVERAGE'
    WHEN f.diff_n<>0
      THEN 'BLOCK_FACT_PARITY'
    WHEN e.security_incident_count>0
      THEN 'BLOCK_SECURITY'
    WHEN e.expected_unique=e.observed_raw_unique
      AND e.quarantined_unique=0
      AND e.critical_quarantine_unique=0
      THEN 'READY'
    WHEN c.allow_limited_preview
      AND NOT c.require_full_source
      AND NOT c.require_zero_quarantine
      AND EXISTS (
        SELECT 1
        FROM dqgov_exception x
        CROSS JOIN p
        WHERE x.dataset_id=c.dataset_id
          AND x.consumer_id=c.consumer_id
          AND x.source_snapshot_id=e.source_snapshot_id
          AND x.exception_status='ACTIVE'
          AND x.decision_type='READY_WITH_LIMITATIONS'
          AND x.allowed_projection='ACCEPTED_ONLY'
          AND x.data_owner_principal=o.owner_principal
          AND x.consumer_owner_principal=
                c.consumer_owner_principal
          AND x.data_owner_approved_at<=p.as_of
          AND x.consumer_owner_approved_at<=p.as_of
          AND p.as_of<x.expires_at
      )
      THEN 'READY_WITH_LIMITATIONS'
    ELSE 'BLOCK'
  END AS readiness
FROM dqgov_consumer_contract c
JOIN evidence e ON e.dataset_id=c.dataset_id
CROSS JOIN owner_check o
CROSS JOIN fact_gate f
WHERE c.active
ORDER BY c.consumer_id;
```

Expected:

```text
FINANCE_SETTLEMENT  expected=1000  raw=980  accepted=950
                    quarantine=30   fact_diff=0
                    readiness=BLOCK

OPS_DASHBOARD       expected=1000  raw=980  accepted=950
                    quarantine=30   fact_diff=0
                    readiness=READY_WITH_LIMITATIONS
```

**Quan trọng:** Đây là policy demonstrator. Nhánh `READY` trong SQL là điều kiện chung đơn giản hóa, chưa thể hiện deadline, owner approvals cho mỗi consumer, zero currency/referential issues hay status của source inventory. Nó **chỉ có ý nghĩa khi evidence/role/contract đã được xác minh**. Production cần **policy engine đã duyệt**, quyết định có revision, consumer ACL và điều kiện hard gates của từng use case, không copy query rồi phát hành thật.

### 24.3. Test hết hạn hoặc bị thu hồi

Tại `as_of='2026-12-10T11:00:00Z'`, ngoại lệ có `expires_at=11:00` không còn hiệu lực theo `as_of<expires_at`. Nếu source vẫn 980/1.000 và quarantine chưa giải quyết, **Ops trở về BLOCK**. Nếu `exception_status='REVOKED'` trước đó, cũng BLOCK, kể cả còn thời gian.

### 24.4. Không quên quá hạn sử dụng đã cache

SQL chạy ở server báo BLOCK nhưng một dashboard đã cache preview vẫn có thể hiển thị dữ liệu. Vì vậy enforcement cần **token/data revision TTL, cache invalidation, consumer status banner, event notification** và audit đã thu hồi quyền sử dụng đúng hạn.

## 25. Java 17+: một bộ kiểm điều kiện sở hữu và sử dụng

Ví dụ thuần Java 17 bên dưới mô phỏng **bằng chứng đã được xác minh**. Đây là **unit/reference model**, không phải permission engine production. Hãy dùng nó để định nghĩa expected decisions và viết unit tests trước khi xây DB/CAS/approval workflow thực.

```java
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class QualityGovernanceDecision {
    enum Role {
        DATA_OWNER, DATA_STEWARD, DATA_CUSTODIAN,
        SOURCE_PRODUCER, REFERENCE_OWNER, SECURITY_OWNER
    }

    record Assignment(
        String dataset, Role role, String principal,
        Instant validFrom, Instant validTo, boolean active
    ) {
        boolean validAt(Instant t) {
            return active && !t.isBefore(validFrom)
                && (validTo==null || t.isBefore(validTo));
        }
    }

    record Evidence(
        String dataset, String snapshot,
        long expectedUnique, long observedUnique,
        long accepted, long quarantined, long pending,
        long criticalQuarantine, long securityIncidents,
        boolean manifestClosed, boolean manifestVerified,
        long factMissingKeys, long factExtraKeys,
        long factValueMismatches
    ) {}

    record Consumer(
        String id, String owner, boolean limitedPreviewAllowed,
        boolean requireFullSource, boolean requireZeroQuarantine
    ) {}

    record ExceptionGrant(
        String dataset, String snapshot, String consumerId,
        String dataOwnerApprover, String consumerApprover,
        Instant dataOwnerApprovedAt,
        Instant consumerApprovedAt,
        Instant expiresAt, boolean active,
        String projection
    ) {}

    record Verdict(String readiness, List<String> reasons) {}

    static boolean authorizedGrant(
        ExceptionGrant g, Evidence e, Consumer c,
        String dataOwner, Instant asOf
    ) {
        return g!=null && g.active()
            && g.dataset().equals(e.dataset())
            && g.snapshot().equals(e.snapshot())
            && g.consumerId().equals(c.id())
            && g.dataOwnerApprover().equals(dataOwner)
            && g.consumerApprover().equals(c.owner())
            && !g.dataOwnerApprovedAt().isAfter(asOf)
            && !g.consumerApprovedAt().isAfter(asOf)
            && asOf.isBefore(g.expiresAt())
            && g.expiresAt().isAfter(g.dataOwnerApprovedAt())
            && g.expiresAt().isAfter(g.consumerApprovedAt())
            && "ACCEPTED_ONLY".equals(g.projection());
    }

    static Verdict decide(
        Evidence e, Consumer consumer,
        List<Assignment> assignments,
        ExceptionGrant grant, Instant asOf
    ) {
        List<String> reasons=new ArrayList<>();
        List<Assignment> owners=assignments.stream()
            .filter(a -> a.dataset().equals(e.dataset())
                && a.role()==Role.DATA_OWNER
                && a.validAt(asOf))
            .toList();

        if (owners.size()!=1) {
            return new Verdict(
                "BLOCK",
                List.of(owners.isEmpty()
                    ? "NO_ACCOUNTABLE_DATA_OWNER"
                    : "CONFLICTING_DATA_OWNERS")
            );
        }
        String owner=owners.get(0).principal();

        if (!e.manifestClosed() || !e.manifestVerified()) {
            return new Verdict(
                "UNKNOWN",List.of("MANIFEST_NOT_VERIFIED")
            );
        }
        if (e.expectedUnique()<0
                || e.observedUnique()<0
                || e.accepted()<0
                || e.quarantined()<0
                || e.pending()<0
                || e.criticalQuarantine()<0
                || e.securityIncidents()<0
                || e.factMissingKeys()<0
                || e.factExtraKeys()<0
                || e.factValueMismatches()<0) {
            return new Verdict(
                "UNKNOWN",List.of("INVALID_EVIDENCE_COUNTS")
            );
        }
        if (e.accepted()+e.quarantined()+e.pending()
                !=e.observedUnique()
                || e.pending()>0) {
            return new Verdict(
                "UNKNOWN",
                List.of("INCOMPLETE_DECISION_COVERAGE")
            );
        }

        if (e.factMissingKeys()>0
                || e.factExtraKeys()>0
                || e.factValueMismatches()>0) {
            return new Verdict(
                "BLOCK",List.of("FACT_PARITY_FAILURE")
            );
        }
        if (e.securityIncidents()>0) {
            return new Verdict(
                "BLOCK",List.of("UNWAIVABLE_SECURITY_FAILURE")
            );
        }

        boolean missingSource=
            e.observedUnique()!=e.expectedUnique();
        boolean hasQuarantine=e.quarantined()>0;

        if (missingSource)
            reasons.add("SOURCE_COVERAGE_INCOMPLETE");
        if (hasQuarantine)
            reasons.add("QUARANTINED_EVENTS_PRESENT");
        if (e.criticalQuarantine()>0)
            reasons.add("CRITICAL_INVALID_EVENTS_EXCLUDED");

        // Fully correct source + accepted-only facts:
        if (!missingSource && !hasQuarantine
                && e.criticalQuarantine()==0)
            return new Verdict("READY",List.of(
                "SOURCE_AND_FACT_PARITY_PASS")
            );

        // Finance hard gates cannot be bypassed by preview.
        if (consumer.requireFullSource()
                || consumer.requireZeroQuarantine()
                || !consumer.limitedPreviewAllowed()) {
            reasons.add("CONSUMER_HARD_GATE");
            return new Verdict("BLOCK",List.copyOf(reasons));
        }

        if (!authorizedGrant(
                grant,e,consumer,owner,asOf)) {
            reasons.add("MISSING_OR_EXPIRED_DUAL_APPROVAL");
            return new Verdict("BLOCK",List.copyOf(reasons));
        }

        reasons.add("APPROVED_ACCEPTED_ONLY_PREVIEW");
        return new Verdict(
            "READY_WITH_LIMITATIONS",List.copyOf(reasons)
        );
    }

    static void require(boolean predicate, String description) {
        if (!predicate) throw new AssertionError(description);
    }

    public static void main(String[] args) {
        Instant asOf=Instant.parse(
            "2026-12-10T10:20:00Z"
        );
        List<Assignment> roles=List.of(
            new Assignment(
                "orders_curated",Role.DATA_OWNER,"u-owner",
                Instant.parse("2026-01-01T00:00:00Z"),
                null,true
            ),
            new Assignment(
                "orders_curated",Role.DATA_STEWARD,"u-steward",
                Instant.parse("2026-01-01T00:00:00Z"),
                null,true
            )
        );
        Evidence e=new Evidence(
            "orders_curated","source-W0-v1",
            1000,980,950,30,0,12,0,true,true,
            0,0,0
        );
        Consumer finance=new Consumer(
            "FINANCE_SETTLEMENT","u-finance",
            false,true,true
        );
        Consumer ops=new Consumer(
            "OPS_DASHBOARD","u-ops",
            true,false,false
        );
        ExceptionGrant preview=new ExceptionGrant(
            "orders_curated","source-W0-v1",
            "OPS_DASHBOARD","u-owner","u-ops",
            Instant.parse("2026-12-10T10:18:00Z"),
            Instant.parse("2026-12-10T10:19:00Z"),
            Instant.parse("2026-12-10T11:00:00Z"),
            true,"ACCEPTED_ONLY"
        );

        Verdict f=decide(e,finance,roles,preview,asOf);
        Verdict o=decide(e,ops,roles,preview,asOf);
        require("BLOCK".equals(f.readiness()),
            "Finance must block incomplete source");
        require("READY_WITH_LIMITATIONS".equals(
            o.readiness()),
            "Ops preview requires valid dual approval");

        Verdict expired=decide(
            e,ops,roles,preview,
            Instant.parse("2026-12-10T11:00:00Z")
        );
        require("BLOCK".equals(expired.readiness()),
            "Waiver must expire exactly at expiresAt");

        Evidence badFact=new Evidence(
            e.dataset(),e.snapshot(),
            1000,980,950,30,0,12,0,true,true,
            1,0,0
        );
        require("BLOCK".equals(
            decide(badFact,ops,roles,preview,asOf)
                .readiness()),
            "Preview may not waive accepted fact mismatch");

        List<Assignment> twoOwners=new ArrayList<>(roles);
        twoOwners.add(new Assignment(
            "orders_curated",Role.DATA_OWNER,"u-owner-2",
            Instant.parse("2026-01-01T00:00:00Z"),
            null,true
        ));
        require("BLOCK".equals(
            decide(e,ops,twoOwners,preview,asOf)
                .readiness()),
            "Conflicting accountable owners must block");

        Evidence securityIssue=new Evidence(
            e.dataset(),e.snapshot(),
            1000,980,950,30,0,12,1,true,true,
            0,0,0
        );
        require("BLOCK".equals(
            decide(securityIssue,ops,roles,preview,asOf)
                .readiness()),
            "Security failure cannot be waived");

        System.out.println("Finance: "+f);
        System.out.println("Ops: "+o);
        System.out.println(
          "PASS: ownership, hard gates, "
          + "dual approval, expiry and parity"
        );
    }
}
```

### 25.1. Mã Java minh họa và giới hạn cần nhớ

- Ví dụ **không truy cập directory thật** để chứng minh người ký còn làm việc hoặc có role authority; production phải xác minh identity/approval signature.
- Mã chỉ dùng một mức dataset scope; nếu owner khác nhau theo tenant/field/window, phải **tính role assignment trong đúng scope**.
- `List<Assignment>` không có transaction/concurrency; một role mới được cấp giữa lúc kiểm và phát hành cần **atomic authorization snapshot/recheck**.
- `Evidence` là aggregate đã xác minh giả định; production phải có **manifest validation, raw→decision→fact key-level checks**, không chỉ truyền các số do cùng pipeline tự tạo.
- `ExceptionGrant` không có audit log, revocation history hoặc signature; production không thể chỉ tin một boolean `active`.
- Amount accuracy, currency/FX, reference version, timeliness và security complex policies phải được kiểm thêm.
- `criticalQuarantine=12` trong fixture là các event **đã bị loại khỏi accepted preview**; việc preview được phép không đóng issue và **không thay Finance hard gate**.
- Dùng `Instant` thay vì múi giờ local cho approvals và expiry để tránh ambiguity; lịch nghiệp vụ có thể cần `ZoneId` riêng.
- Trong production, mỗi use case có rule/threshold version và hard gate riêng; method `decide` chỉ là **bản mẫu bài học**.
- Tách `test status` khỏi `consumer readiness`: unit test có thể PASS vì kết luận Finance BLOCK đúng.

## 26. Kiểm soát phân quyền trong thực tế

Governance không chỉ là bảng role. Hệ thống cần **enforce**:

- RBAC/ABAC theo dataset, tenant, classification, purpose và owner approval.
- Least privilege cho raw/quarantine/PII; Stewards có thể xem thống kê và restricted evidence refs mà không xem mọi payload.
- Tài khoản dịch vụ riêng cho ingestion, validation, publication và monitoring.
- Dual control khi chính sách yêu cầu, phân tách đề xuất/thực thi/phê duyệt (*separation of duties*).
- Audit immutable cho thay đổi rule, owner, waiver, publication revision, restatement.
- Không ghi password, token hoặc raw PII vào incident ticket/alert body.
- Backup/restore và retention theo policy, kể cả dữ liệu dùng điều tra RCA.
- Quyền thu hồi waiver và consumer access tại deadline.
- Cơ chế cảnh báo khi principal rời tổ chức, role hết hạn, approval revoked.

**Quyền kỹ thuật truy cập bảng không chứng minh quyền nghiệp vụ quyết định.** Người có database admin privilege vẫn phải tuân thủ policy; cần kiểm soát và theo dõi các đường bypass/quy trình khẩn cấp.

### 26.1. Separation of duties: tại sao hai approval?

Nếu một Data Owner vừa yêu cầu “cho Ops dùng dữ liệu thiếu” vừa duyệt một mình, không có kiểm tra rủi ro ở bên tiêu thụ. Dual approval buộc:

- Data Owner xác nhận **chất lượng đã đo đúng và limitations chính xác**.
- Consumer Owner xác nhận **mục đích sử dụng và rủi ro riêng của use case**.
- Security/Privacy Owner phê duyệt riêng nếu control hoặc classification yêu cầu.

Nếu hai role do **cùng một người** nắm, policy có thể yêu cầu **approver độc lập thay thế**. Không được tự coi hai chữ ký role của cùng principal là separation of duties đã đạt.

## 27. Quản trị thay đổi schema, rule và reference

Một thay đổi nhỏ có thể làm trách nhiệm chuyển dịch:

- Producer thêm field `amount_minor`: Source Owner bảo đảm schema/units, Data Steward cập nhật dictionary, Data Owner phê duyệt nghĩa, Custodian triển khai parser và tests.
- Reference Owner thay merchant SCD interval: phải kiểm overlap/coverage và data product impact; không để một join 1-to-many âm thầm nhân amount.
- Data Owner đổi validity threshold: phải có consumer impact assessment, rule version, acceptance tests và approval.
- Custodian đổi ingestion retry policy: phải kiểm unique event identity, idempotency và downstream effects, không lấy delivery attempts làm business count.
- Consumer đổi mục đích từ Ops preview sang Finance reporting: phải ký **consumer contract mới**, không dùng waiver cũ.

### 27.1. Mẫu change request đầy đủ

```text
change_id
dataset/field/rule/reference ids
old and proposed semantics
impacted producers/consumers/tenants
reason and risk severity
version/effective_from
source snapshot for regression
metrics/baseline before/after
approval matrix (Data Owner, Consumer Owner, Security)
technical implementer and test evidence
rollback and restore plan
consumer notification/ack
post-release monitoring
```

Không sửa lịch sử metric để che việc định nghĩa đã đổi. Khi đổi numerator/denominator hoặc population, tăng **metric version** và ghi rõ chuỗi thời gian nào còn comparable.

## 28. Sự cố dữ liệu đã công bố: ai chịu trách nhiệm sửa?

Giả sử Finance đã nhận revision `r1` sai. Thông báo issue không đủ; quy trình thường cần:

1. **Data Steward** đo ảnh hưởng: keys, sums theo currency, impacted windows và consumers.
2. **Data Owner** phê duyệt kế hoạch khắc phục dữ liệu và mức ưu tiên.
3. **Source/Reference Owner** sửa nguồn authoritative hoặc reference mapping có version.
4. **Custodian** thực hiện revalidation/replay/reprocessing có run ID và transaction safety.
5. **Steward + independent reconciliation** xác minh corrected accepted→fact keys/amounts.
6. **Consumer Owner** xác nhận mức độ phù hợp của revision cho mục đích dùng; Finance có các gate riêng.
7. **Custodian/publisher** phát `r2 supersedes r1` theo giao thức revision, no duplicate effects.
8. **Consumer** ACK, invalidate cache/retract nếu cần; vẫn giữ `r1` để audit.
9. **Incident owner** đóng issue khi root cause/regression/impact records hoàn tất.

Không được cộng một **replacement snapshot r2** vào r1 như một kỳ dữ liệu mới. Không cập nhật mất dấu một settlement đã công bố để “cho bảng sạch đẹp”.

### 28.1. Data Owner không thay được nghĩa vụ của Consumer Owner

Data Owner có thể nói “bản dữ liệu đã được sửa theo rule v5”, nhưng Finance phải kiểm **đối soát sổ cái, cutoff và điều kiện settlement** của mình. Ngược lại, Finance không thể ra lệnh sửa master reference không có approval của Reference Owner.

## 29. Scorecard trách nhiệm và KPI quản trị

Một bảng dashboard quản trị nên hiển thị nhiều hơn tỷ lệ dữ liệu pass.

| Chỉ số | Công thức hoặc trạng thái | Owner xem xét |
|---|---|---|
| **Ownership coverage** | Data products có đúng 1 owner active / products bắt buộc | Governance lead |
| **RACI completeness** | Mandatory actions có đúng 1 A / total actions | Data Owner, Steward |
| **Assignment staleness** | Owners quá review_due hoặc principal inactive | Governance office |
| **Issue ACK within SLA** | Issues ACK đúng hạn / eligible issues | Responsible team |
| **Time to resolution** | Measured separately per severity/cohort | Incident Owner |
| **Open critical issues** | Count distinct root issues, không nhân alerts | Data Owner |
| **Quarantine backlog age** | Age theo rule/severity/partition | Steward, Producer |
| **Missing source coverage** | Verified expected−observed unique | Producer |
| **Accepted→fact parity** | Missing/extra/value mismatches | Custodian |
| **Waiver active/expired** | Count theo consumer/expiry/approval | Data & Consumer Owners |
| **Unowned issues** | Issues không có assigned responsible | Steward, governance lead |
| **Repeat incidents** | Root-cause class tái xuất hiện sau fix | Owners |
| **Restatement consumer ACK** | Consumers nhận revision / affected | Consumer Owner/Custodian |
| **Policy change audit completeness** | Changes có version/approval/evidence | Governance office |
| **Monitor health** | Expected quality observations thực sự được đo | Custodian |

**Không tính “issue resolved rate=100%” khi không có issue được ghi vì monitor đã ngừng chạy.** Cần giám sát **expected measurements**, nguồn tiếp tục gửi và incident capture. Đừng chỉ thưởng nhóm theo tỷ lệ issues đóng: họ có thể bị thúc đẩy chuyển `RESOLVED` khi chưa có proof.

### 29.1. Phân biệt throughput và hiệu quả thực tế

- Nhiều alerts xử lý nhanh **không chứng minh root cause đã sửa** nếu lỗi lặp lại.
- Quality score trung bình cao **không bù** một hard privacy hoặc settlement failure.
- Có người “owner” trong bảng **không chứng minh họ nhận được cảnh báo hoặc có quyền thực thi**.
- Waiver ít cũng không tự chứng minh governance tốt nếu nhóm tự tắt rule để khỏi xin waiver.

## 30. Họp quản trị chất lượng: nên ra quyết định gì?

Một cuộc review có giá trị phải có đầu vào và đầu ra cụ thể, không chỉ đọc dashboard:

**Đầu vào** gồm source/consumer readiness, critical issues, trend theo cohort, root-cause backlog, policy changes, exceptions, owners/trạng thái handover và audit. **Đầu ra** phải là quyết định có:

```text
decision_id, dataset, metric/issue/scope
agreed action and accountable owner
responsible implementers
approval/consultation evidence
target date and verification rule
consumer impact/notification
fallback or rollback
next review
```

Ví dụ: không kết luận chung “nâng chất lượng nguồn”. Quyết định có thể là: **“Source Producer khôi phục manifest gap 20 cho T1/W0 trước cutoff; Steward verify source snapshot v2; Reference Owner sửa 8 unknown mappings trong ref release; Data Owner chỉ duyệt Finance sau khi accepted→fact và 100% source coverage PASS.”**

## 31. Bộ kiểm thử dành cho cơ chế governance

| Test | Điều kiện giả lập | Kỳ vọng |
|---|---|---|
| G01 | Đúng một Data Owner ACTIVE | PASS_ONE_OWNER |
| G02 | Không có owner hiệu lực | BLOCK_OWNER_GAP |
| G03 | Hai owners overlap trong cùng scope | BLOCK_OWNER_CONFLICT |
| G04 | Owner cũ kết thúc đúng khi owner mới bắt đầu | Không overlap/gap theo interval `[)` |
| G05 | Issue có role nhưng chưa có principal active | BLOCK_UNSTAFFED_RESPONSIBILITY |
| G06 | Missing action A | BLOCK_MISSING_A |
| G07 | Hai role A cùng action | Constraint/gate chặn |
| G08 | RACI A có role nhưng principal revoked | BLOCK_UNAUTHORIZED_OWNER |
| G09 | Raw 980, expected 1000 verified | BLOCK_SOURCE_COVERAGE |
| G10 | Decision 950+30=980 | PASS_DECISION_COVERAGE nhưng chưa READY |
| G11 | Quarantine count 30, error reason 12+10+8 | Reason parity PASS |
| G12 | Quarantine 30 trên 980 | 3.0612% observed, không dùng 1000 |
| G13 | Raw 980, 20 missing source | Không invent missing event keys |
| G14 | Finance yêu cầu đủ 1000 | BLOCK |
| G15 | Ops có dual approval accepted-only | READY_WITH_LIMITATIONS |
| G16 | Ops thiếu Data Owner approval | BLOCK |
| G17 | Ops thiếu Consumer Owner approval | BLOCK |
| G18 | Waiver đã hết hạn `as_of=expires_at` | BLOCK |
| G19 | Waiver revoked trước expiry | BLOCK |
| G20 | Waiver thuộc tenant/snapshot khác | BLOCK_SCOPE_MISMATCH |
| G21 | Security cross-tenant incident | BLOCK dù được waiver |
| G22 | Fact thiếu một accepted, thừa một quarantined | FULL OUTER key diff FAIL |
| G23 | Fact amount sai nhưng COUNT đúng | VALUE_MISMATCH/BLOCK |
| G24 | Quarantine critical còn, Finance được ghi “preview” | Không được chuyển sang settlement |
| G25 | Consumer contract hết hiệu lực | Không cấp READY |
| G26 | Source manifest chưa verified | UNKNOWN_MANIFEST |
| G27 | Monitor job không chạy | MISSING_MEASUREMENT, không PASS |
| G28 | Primary+backup là cùng approver cho dual control | Phải kiểm separation of duties |
| G29 | Data Owner thay trong kỳ incident | Lưu historic signer & active authority |
| G30 | Rule threshold đổi không có version | BLOCK_POLICY_CHANGE |
| G31 | Reference release gây SCD overlap | BLOCK_REF_AMBIGUOUS |
| G32 | Custodian sửa facts nhưng không ACK consumer | Incident chưa đóng |
| G33 | Waiver còn hạn nhưng projection có invalid records | BLOCK_PROJECTION_GUARD |
| G34 | Restatement r2 supersedes r1 | Consumer chỉ chọn r2 |
| G35 | Issue closed nhưng source gap còn | REOPEN/FAIL_VERIFICATION |
| G36 | Consumer cache dùng preview sau expiry | Revoke/invalidate/incident |
| G37 | Owner name khớp nhưng directory principal inactive | BLOCK_UNAUTHORIZED_APPROVER |
| G38 | Một incident tạo nhiều issue per reason | Không cộng trùng impacted unique |
| G39 | Data Steward nhận alert nhưng Source Owner không ACK | Escalate responsible team |
| G40 | Dữ liệu mới thêm source partition chưa có owner | UNKNOWN_SCOPE_OWNER |

Các test **G01–G08** tập trung ownership/RACI, **G09–G24** vào evidence và consumer readiness, **G25–G40** vào lifecycle, privacy, audit và remediation. Kết quả test chỉ có giá trị khi **policy/source snapshot/identity directory** được pin theo as-of.

## 32. Runbook áp dụng ngay cho tình huống T1/W0

1. **Mở issue/incident** cho `orders_curated/T1/source-W0-v1`, ghi as-of, manifest, code/rule/ref versions và consumers.
2. **Xác nhận Data Owner/Steward/Custodian/Source/Reference Owners** đang hiệu lực; nếu ownership gap, lập tức escalation.
3. **Kiểm nguồn**: manifest CLOSED/VERIFIED 1.000, raw unique 980; thiếu 20 theo count, không bịa key IDs.
4. **Kiểm decisions**: 950 accepted, 30 quarantined, 0 pending; phân loại 12+10+8 reasons.
5. **Kiểm accepted→fact**: 950 fact rows, key/value diff=0; không chỉ so count.
6. **Định tuyến sub-tasks**: Source Producer điều tra 20 missing và 22 source field issues; Reference Owner điều tra 8 unknown mappings; Custodian kiểm pipeline nếu source producer báo đã gửi.
7. **Chặn Finance** theo settlement contract; ghi lý do source gap, unresolved invalid/reference và cutoff.
8. **Nếu Ops cần preview**, Steward chuẩn bị risk note và projection accepted-only; kiểm no security/privacy breach.
9. **Xin hai approval** Data Owner + Ops Consumer Owner, rõ snapshot/consumer, expiry, label và không cho settlement.
10. **Custodian enforce** accepted-only projection, quyền, TTL/revision và công bố limitation; lưu audit.
11. **Theo dõi sửa nguồn/reference**: run/version, raw immutable, replay/revalidate có idempotency; không sửa trực tiếp historical decisions.
12. **Chạy lại reconciliation** source manifest→raw→decision→fact, per-key/per-currency, timing và consumer readiness.
13. **Nếu đã publish sai**, lập impact plan, phê duyệt restatement, gửi r2 supersedes r1, kiểm consumer ACK/caches.
14. **Chuyển readiness** từng consumer theo evidence mới, không copy trạng thái của Ops sang Finance.
15. **Đóng issue** chỉ khi proof/owner approval/consumer impact đúng; hết waiver phải thu hồi preview nếu chưa có bản đầy đủ.
16. **Cải tiến dài hạn**: source contract manifest, mandatory ownership gate, alerts theo reason, RACI review và regression tests.

### 32.1. Báo cáo incident ngắn có thể kiểm toán

```text
Issue bundle: ISS-W0-20261210
Dataset: orders_curated, tenant=T1
Snapshot: source-W0-v1, manifest verified
Owner: u-owner (DATA_OWNER)
Steward: u-steward
Source owner: u-producer
Custodian: u-platform
Reference owner: u-reference

Expected source unique: 1000
Observed source unique: 980
Accepted: 950; quarantined: 30
Primary reasons:
  INVALID_AMOUNT=12
  MISSING_MERCHANT=10
  UNKNOWN_MERCHANT_REF=8
Accepted-to-fact key/value diff: 0
Security incidents observed: 0

Finance readiness: BLOCK
Ops preview: READY_WITH_LIMITATIONS only with
  Data Owner + Consumer Owner approvals
  accepted-only projection, visible limitations,
  expiry 2026-12-10T11:00:00Z
Follow-ups:
  producer repairs source gap / source fields
  reference owner corrects merchant mapping
  custodian verifies replay, fact and publication
  steward tracks RCA, proofs and consumers
```

**Không đưa raw PII/secret vào báo cáo**. Các references chi tiết phải nằm trong vùng truy cập hạn chế.

## 33. Bài thực hành có đáp án

### 33.1. Bài tập A — Tính các population

Manifest expected 1.000 unique events, raw 980, accepted 950, quarantined 30, pending 0.

**Yêu cầu:** Tính receipt coverage, observed error rate, decision coverage và usable coverage so với expected.

**Đáp án A:** `receipt=980/1000=98%`; `observed error=30/980≈3,0612%`; `decision coverage=(950+30)/980=100%`; `usable coverage=950/1000=95%`. Không xem 20 chưa tới là đã được đánh giá.

### 33.2. Bài tập B — Đúng role sửa lỗi

Có 20 events chưa tới nguồn, 8 merchant references unknown và 10 source events thiếu `merchant_id`.

**Yêu cầu:** Phân công Responsible và Accountable phù hợp.

**Đáp án B:** Source Producer trực tiếp điều tra `missing source` và `missing merchant field`, Source Owner A cho source repair. Reference Owner/Steward sửa lookup mapping của tám unknown references, Reference Owner A cho reference release. Data Steward điều phối evidence/issues; Data Owner A cho policy/readiness data product. Nếu phát hiện connector mất data, Custodian/Platform Service Owner nhận remediation đúng lớp.

### 33.3. Bài tập C — Đúng một A

Ma trận cho action `APPROVE_DATA_DEFINITION` ghi Data Owner A và Data Steward A; Source Producer C.

**Yêu cầu:** Có hợp lệ không?

**Đáp án C:** Không theo quy ước RACI dùng trong bài: có **hai A** cho một action. Có thể đặt **Data Owner A, Steward R, Producer C**. Nếu Steward cần ký đồng thuận, dùng approval workflow riêng, không gán A trùng.

### 33.4. Bài tập D — Steward có quyền cho Finance dùng không?

Steward đã chạy SQL và xác minh source coverage 98%, Finance hard gate yêu cầu 100%.

**Đáp án D:** **Không.** Steward có thể xác nhận phép đo và đề xuất remediation nhưng **Finance Consumer Owner** chịu trách nhiệm quyết định sử dụng theo contract; với 98% phải BLOCK, trừ khi có **policy/change chính thức được phép**, không dùng waiver Ops làm ngoại lệ cho Finance.

### 33.5. Bài tập E — Ops preview có điều kiện

Ops cần dashboard, chỉ dùng 950 accepted events, có dual approval và expiry 11:00. Có 30 quarantined excluded và 20 missing được disclose; no security incident và fact parity=0.

**Đáp án E:** **READY_WITH_LIMITATIONS** tại as-of 10:20 nếu quyền/approval còn hiệu lực, projection đúng accepted-only và không có hard privacy violation. Không gọi READY đầy đủ; còn issue source/quarantine và không dùng cho settlement.

### 33.6. Bài tập F — Waiver hết hạn đúng biên

Expiry `2026-12-10T11:00:00Z`. Monitor đánh giá lúc `10:59:59.999Z` và `11:00:00.000Z`.

**Đáp án F:** Trước expiry có thể hợp lệ nếu mọi điều kiện khác PASS; tại **11:00:00.000Z** hết hiệu lực theo `[start,expiry)`, Ops preview phải **BLOCK** nếu source chưa được sửa. Không gia hạn âm thầm.

### 33.7. Bài tập G — Thiếu owner

Registry Data Owner có row hiệu lực kết thúc 01/12 nhưng owner mới chưa ACTIVE, issue xảy ra 10/12.

**Đáp án G:** `BLOCK_OWNER_GAP`; lập escalation tới governance lead/đơn vị ủy quyền chính thức, tạo handover có approval, không tự gán Custodian làm owner. Tài liệu phải giữ lịch sử owner cũ và trạng thái issue.

### 33.8. Bài tập H — Hai owner chồng hiệu lực

Owner A: `[01/01,15/12)`; owner B: `[10/12,+∞)`, đều ACTIVE trong scope.

**Đáp án H:** Từ 10/12 đến trước 15/12 có **hai owners** → **CONFLICTING_ACCOUNTABILITY**; giải quyết interval/approval trước khi cấp quyền quyết định. Constraint exclusion theo dataset và time có thể chặn overlap.

### 33.9. Bài tập I — COUNT bằng, facts sai

Accepted 950 unique keys; fact cũng có 950 rows nhưng thiếu E0500 và thừa một quarantined key E0970.

**Đáp án I:** Count không phát hiện. `FULL OUTER JOIN` theo event ID cho `ACCEPTED_NOT_PUBLISHED(E0500)` và `FACT_WITHOUT_ACCEPTED(E0970)`, **BLOCK_FACT_PARITY** với cả Finance và Ops, ngay cả khi có waiver accepted-only.

### 33.10. Bài tập J — Quarantine có nhiều reasons

Có 20 distinct events lỗi, mỗi event vi phạm 2 rules. Steward đếm 40 violations và báo “40 bản ghi lỗi”.

**Đáp án J:** Sai mẫu số/grain. **Event-affected count=20**, **violation occurrences=40**; nên báo hai metrics khác nhau, dùng `COUNT(DISTINCT event_id)` cho tỷ lệ bản ghi lỗi. Không cộng reason counts tùy ý nếu chúng chồng nhau.

### 33.11. Bài tập K — Đổi rule để metric xanh

Data Steward đề xuất tăng ngưỡng error rate từ 1% lên 5% vì 30/980≈3,06%.

**Đáp án K:** Không tự đổi. Cần Data Owner phê duyệt risk/metric changes, Consumer Owners đánh giá SLA, Security tham gia nếu có; pin metric/rule version và backtest. Finance vẫn có hard gate **zero critical amount** và 100% source coverage, nên 5% tổng cũng không làm dữ liệu READY.

### 33.12. Bài tập L — Ai sở hữu reference?

`merchant_id` có giá trị nhưng không có mapping effective tại `event_at`. Người quản trị DB đề nghị tự thêm một row vào reference production.

**Đáp án L:** Reference Owner/Steward xác định mapping đúng và phiên bản/valid-time; Data Steward data product đánh giá impact; Custodian triển khai theo approval/test, không tự bịa mapping hay sửa reference trực tiếp. Kiểm 0/1/n effective matches và giữ snapshot lịch sử.

### 33.13. Bài tập M — Một người nắm hai chữ ký

`u-owner` đồng thời được đặt là Consumer Owner Ops; policy đòi hai phê duyệt độc lập. Hệ thống có hai ô chữ ký nhưng cùng principal.

**Đáp án M:** Không bảo đảm separation of duties. Phải nhờ người ủy quyền hoặc approver độc lập theo policy đã duyệt; không tự coi hai role flags là hai người. Lưu cả scope, thời gian và identity của approvers.

### 33.14. Bài tập N — User dùng dữ liệu sai mục đích

Ops được preview accepted-only, nhưng copy bảng sang pipeline quyết toán.

**Đáp án N:** Vi phạm **purpose limitation**. Consumer Owner Ops chịu trách nhiệm bảo đảm dùng đúng mục đích; Custodian cần enforce ACL/purpose labels và audit, Finance tiếp tục BLOCK cho settlement. Waiver không theo dữ liệu tới use case khác.

### 33.15. Bài tập O — Incident đã sửa nhưng chưa công bố lại

Source Producer sửa 20 missing events, Reference Owner sửa mapping, Custodian có raw 1.000 nhưng Finance vẫn đọc revision cũ.

**Đáp án O:** Chưa đóng incident chỉ vì source fixed. Cần revalidate theo rule/reference version, đối soát accepted→fact/key/currency, phát approved restatement/new revision khi cần, consumer ACK/caches và Finance readiness proof. Mọi bước có owner/approvals riêng.

### 33.16. Bài tập P — Tính thời gian chịu trách nhiệm

Owner A hiệu lực `[2026-01-01T00:00Z,2026-12-10T10:00Z)`, Owner B từ `10:00Z`, incident được phát hiện lúc 09:55 nhưng phê duyệt correction lúc 10:20.

**Đáp án P:** Incident detection 09:55 thuộc hiệu lực Owner A; approval 10:20 phải do Owner B hoặc delegate đang có quyền tại 10:20 thực hiện. Audit giữ cả hai, không gắn owner hiện tại vào mọi quyết định lịch sử. B cần nhận handover incident.

### 33.17. Bài tập Q — Monitor im lặng

Dataset có RACI/owner đầy đủ và dashboard quality xanh, nhưng collector expected chạy mỗi 5 phút không tạo observation trong 30 phút.

**Đáp án Q:** Không thể kết luận chất lượng PASS vì **MISSING_MEASUREMENT**. Custodian/Monitoring Service Owner phải xử lý collector, Steward báo scope chưa được đánh giá và Data Owner không duyệt release thiếu evidence; cần monitor-of-monitor.

### 33.18. Bài tập R — Viết một quyết định ngoại lệ đúng chuẩn

Hãy mô tả tối thiểu các field cho phép Ops preview, trong khi Finance tiếp tục BLOCK.

**Đáp án R:** `exception_id,dataset,tenant,snapshot,window,consumer_id=OPS_DASHBOARD,purpose=preview,allowed_projection=accepted-only,exclusions=30 quarantined+20 expected missing,remaining_risks,source_manifest_ref,accepted_fact_parity_ref,security_gate,status,Data_Owner_approval,Ops_Owner_approval,approval_times,expires_at,policy_version,owner,revocation_conditions,consumer_label,notification_and_audit`. Phải ghi rõ **NOT_FOR_FINANCE_SETTLEMENT**. Mọi điều kiện hết hạn hoặc revoked làm preview BLOCK.

## 34. Những sai lầm cần tránh

| Sai lầm | Hậu quả | Cách đúng |
|---|---|---|
| “Team data là owner mọi thứ” | Không ai có authority nghiệp vụ | Role và scope cụ thể |
| Data Steward bị coi là người sửa mọi nguồn | Issue bị chuyển sai nhóm | Steward điều phối, producer/reference fix |
| Custodian được quyền đổi business rule vì có DB access | Policy drift không approval | Quyền thực thi khác quyền định nghĩa |
| Nhiều A cho cùng action không phân tách | Xung đột quyết định | Một A/action; dual approvals riêng |
| Không có A cho critical action | Không ai giải trình | RACI completeness gate |
| Có tên owner nhưng principal inactive | Approval vô hiệu | Directory authority và validity |
| Không pin effective date | Áp owner hiện tại cho quá khứ | Versioned assignment history |
| Không có backup/escalation | Owner nghỉ, incident đứng | Delegation scoped và on-call |
| Owner có trách nhiệm nhưng không có quyền | SLA không thực thi | Authority/escalation rõ |
| Mọi consumer dùng cùng readiness status | Finance dùng data chưa đủ | Consumer-specific contracts |
| Technical TEST_PASS = DATA_READY | Bỏ hard gates | Tách trạng thái |
| Dùng raw 980 làm expected 980 | Completeness tự PASS | Verified source manifest |
| Nhập 20 missing vào quarantine count | Sai mẫu số và root cause | Population riêng |
| Đếm violations như affected events | Error rate sai | COUNT DISTINCT event key |
| Fact count bằng coi parity PASS | Missing/extra keys triệt tiêu | Full outer key/value diff |
| Waiver không expiry | Ngoại lệ kéo dài vô hạn | Short expiry/review/revocation |
| Waiver không rõ consumer/purpose | Bị dùng lại cho Finance | Scope/label/ACL |
| Data Owner tự miễn security/privacy | Vượt authority | Non-waivable hard gates |
| Hai chữ ký cùng principal được coi độc lập | Không separation of duties | Independent approvers nếu policy đòi |
| Bỏ quarantine records để error rate nhỏ | Che vấn đề nguồn | Immutable raw + reason metrics |
| “Fix xong” nhưng không kiểm consumer ACK | Bản sai vẫn dùng | Revision/restate/caches |
| Đổi threshold để dashboard xanh | Nguồn chưa tốt hơn | Change control/backtest |
| Không kiểm monitoring coverage | Không có alert vì collector chết | Monitor the monitor |
| Handover không mang theo issues/waivers | Mất trách nhiệm | Explicit transfer checklist |
| Việc sửa và duyệt bị gộp không audit | Rủi ro tự phê duyệt | Proposal/approval/enforcement |
| Log chứa raw PII để “dễ tra cứu” | Lộ dữ liệu | Restricted evidence refs |
| Dùng waiver để xóa incident | Mất root cause | Issue lifecycle độc lập |

## 35. Ghi nhớ

**Phân công chủ sở hữu, người quản lý và người sử dụng dữ liệu** không phải điền tên vào cột `owner`. Đó là thiết kế **phạm vi, trách nhiệm, quyền quyết định, bằng chứng, SLA, phương án thay thế và lịch sử phê duyệt** trên toàn vòng đời dữ liệu.

- **Data Owner** chịu trách nhiệm về định nghĩa, chính sách và mức độ chất lượng của data product trong phạm vi đã giao.
- **Data Steward** duy trì chuẩn, metric/rule registry, phân tích lỗi và điều phối xử lý bằng bằng chứng.
- **Data Custodian/Platform Owner** vận hành và bảo đảm tính toàn vẹn kỹ thuật, quyền truy cập, transaction/replay/publication theo chính sách.
- **Source Producer/Reference Owner** sửa dữ liệu tại hệ thống có thẩm quyền tương ứng.
- **Consumer Owner** quyết định sẵn sàng theo **mục đích của mình**, không vay mượn waiver của mục đích khác.
- **Security/Privacy** đặt các hard controls không thể tự miễn bằng ngoại lệ chất lượng.

Với fixture **1.000 expected→980 raw→950 accepted+30 quarantined, 20 source missing và 12 critical invalid amounts**, **Finance phải BLOCK**, còn **Ops chỉ được READY_WITH_LIMITATIONS** cho **950 accepted facts** khi có dual approval, hard gates độc lập, công bố hạn chế và expiry. Hãy luôn kiểm **đúng một Accountable theo action/scope, dữ liệu nguồn và manifest có chứng cứ, accepted→fact keys/values, trạng thái issues, hiệu lực quyền và consumer contract**. Chất lượng chỉ trở thành năng lực vận hành khi **mỗi tín hiệu có người được giao xử lý, mỗi rủi ro có người có quyền quyết định, và mọi quyết định có thể kiểm toán**.
