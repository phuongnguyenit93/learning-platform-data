# Thiết kế vùng cách ly và hàng đợi xử lý lỗi

## 1. Vì sao phát hiện lỗi chưa đủ?

Một pipeline **DATA_QUALITY** đọc sự kiện bán hàng từ hàng đợi, kiểm tra schema, độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời, rồi ghi dữ liệu đã được duyệt vào kho phân tích. Trong một batch xuất hiện:

- Một `SALE` có số tiền âm, **vi phạm hợp đồng**.
- Một giao dịch chưa đối soát được do **dịch vụ ledger trả HTTP 503**.
- Một sự kiện có mã sản phẩm chưa xuất hiện trong catalog vì **catalog đến chậm**.
- Một bản ghi mà số tiền order và ledger khác nhau, nhưng chưa rõ do sai dữ liệu hay do bản điều chỉnh đúng.
- Một thông điệp chứa trường nhạy cảm ở một topic chưa được phép tiếp nhận thông tin ấy.

Nếu pipeline **bỏ qua tất cả** các bản ghi lỗi, hệ thống mất dữ liệu và không còn bằng chứng sửa sai. Nếu pipeline **retry tất cả**, bản ghi sai không thể tự trở nên đúng, gây nghẽn và chi phí vô hạn. Nếu pipeline **ghi thẳng tất cả vào bảng chính**, người dùng downstream tiêu thụ dữ liệu chưa đạt chất lượng. Nếu dừng cả batch vì một lỗi, luồng dữ liệu hợp lệ có thể bị chậm không cần thiết.

Đó là lý do phải thiết kế đồng thời:

1. **Vùng cách ly (quarantine):** lưu an toàn dữ liệu chưa được phép đưa vào luồng tiêu thụ, cùng lý do và bằng chứng.
2. **Hàng đợi retry có kiểm soát:** xử lý lại các lỗi có khả năng tự phục hồi hoặc phục hồi sau khi phụ thuộc sẵn sàng.
3. **Dead-letter queue (DLQ):** giữ và chuyển những message thất bại cuối cùng hoặc không thể xử lý tự động theo chính sách, để điều tra/replay có thẩm quyền.
4. **Luồng đánh giá thủ công (review lane):** xử lý xung đột cần con người hoặc nguồn có thẩm quyền xác nhận.
5. **Luồng hợp lệ (accepted path):** chỉ phát hành các dữ liệu đã đáp ứng điều kiện và có bản ghi quyết định bền vững.

Trong chương **Xử lý dữ liệu lỗi**, mục tiêu không phải “sửa cho mọi bản ghi trông hợp lệ”, mà là **định tuyến có thể kiểm toán, giữ raw evidence, bảo vệ dữ liệu nhạy cảm, theo dõi tiến độ xử lý và không đánh mất thông tin**.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **data defect xác định**, **lỗi hệ thống tạm thời**, **xung đột nghiệp vụ chưa kết luận**, **vi phạm bảo mật** và **thiếu dữ liệu kỳ vọng**.
2. Chọn đúng **quarantine, bounded retry, DLQ, review hoặc accepted**, không dùng một loại queue cho mọi trường hợp.
3. Thiết kế state machine, khóa idempotency, retry lease, timeout, số lần thử tối đa, backoff/jitter, acknowledgment và replay.
4. Lưu **reason code, provenance, raw reference, evidence, trạng thái xử lý, owner, cutoff và policy version** để phân loại lại được.
5. Thực hành định tuyến bằng **PostgreSQL** và **Java 17** trên bộ dữ liệu nhỏ có retry receipt, bản ghi chưa đến và nhiều loại lỗi.
6. Tính metric với mẫu số đúng, thiết lập SLA/quality gate, kiểm soát access/retention và khôi phục dữ liệu sau sửa lỗi.

## 2. Phân loại lỗi trước khi quyết định đường xử lý

Không phải mọi thông điệp bị từ chối đều là **dữ liệu sai**. Trước khi định tuyến phải hỏi: *Điều kiện nào đã thất bại? Có bằng chứng dữ liệu sai hay chỉ là phụ thuộc chưa đáp ứng? Sự kiện đã nhận hay còn vắng? Có thể retry an toàn không?*

| Loại | Ví dụ | Trạng thái chất lượng | Định tuyến gợi ý |
|---|---|---|---|
| **Lỗi deterministic theo contract** | `SALE amount < 0`, `customer_id` bắt buộc bị thiếu, schema không tương thích. | Rule tương ứng **FAIL**, có reason. | **Quarantine** và mở yêu cầu sửa nguồn/mapping. |
| **Lỗi phụ thuộc có thể phục hồi** | Ledger 503, product catalog đến chậm, destination timeout. | Rule phụ thuộc **NOT_EVALUATED** nếu chưa có kết luận. | **Retry queue** có giới hạn, timeout và backoff. |
| **Xung đột chưa đủ bằng chứng** | Amount order khác ledger, chưa rõ correction/valid time. | Có thể **FAIL consistency** nếu so đúng contract/snapshot, nhưng **accuracy root cause chưa rõ**. | **Review/hold**, không tự sửa một phía. |
| **Vi phạm luồng dữ liệu nhạy cảm** | Payload có trường cấm ở topic/public sink. | **Security/policy FAIL**. | **Restricted quarantine**, ngăn lộ raw và phát cảnh báo đúng quyền. |
| **Lỗi message framing/parse trước khi đọc được envelope** | Bytes không parse được, không trích xuất được event ID. | Ingestion/parse **FAIL**, record-level rule chưa chạy. | Raw quarantine theo `receipt_id`/transport metadata, không bịa event ID. |
| **Bản ghi kỳ vọng nhưng chưa đến** | Manifest có `e13`, nguồn chưa gửi. | Presence/timeliness có thể FAIL sau SLA; rule của event **NOT_EVALUATED**. | **Missing-event monitor**; không tạo DLQ như thể đã nhận message. |
| **Receipt lặp đã xác minh** | Retry transport cùng `event_id`, version và payload. | Không thêm logical event. | **Idempotent dedupe/ack**, giữ receipt lineage. |
| **Cùng event ID, payload khác** | Hai message cùng ID nhưng amount khác, không có revision hợp lệ. | Identity conflict chưa giải quyết. | **Quarantine conflict**, không dùng `MAX(amount)` chọn đại. |

**Chú ý:** Một rule có thể trả `FAIL` rất chắc chắn, nhưng nguyên nhân gốc (**producer bug, source mapping, ý nghĩa nghiệp vụ**) vẫn cần điều tra. Ngược lại, HTTP 503 chỉ chứng minh phụ thuộc không phản hồi; chưa thể kết luận bản ghi tài chính đang sai.

### 2.1. Permanent, transient, ambiguous và security

- **Permanent until corrected:** input trái contract; retry cùng payload với cùng rule/version không giúp ích.
- **Transient/retryable:** phụ thuộc chưa sẵn, timeout hoặc giới hạn lưu lượng; có điều kiện hồi phục và deadline.
- **Ambiguous/review-required:** cần source of truth, lịch sử thay đổi, chứng từ hoặc quyết định owner.
- **Security-sensitive:** quy trình hạn chế truy cập và thời gian lưu có thể khắt khe hơn quarantine thông thường.

**“Permanent” là tính chất của cùng dữ liệu và chính sách hiện tại**, không có nghĩa vĩnh viễn không được sửa. Khi producer gửi correction hoặc data owner phê duyệt rule version mới, hệ thống có thể **re-evaluate** qua run mới, giữ vết quyết định cũ.

### 2.2. Quarantine khác DLQ, retry và review

| Thành phần | Vai trò chính | Input vào | Đầu ra có thể |
|---|---|---|---|
| **Quarantine store** | Cách ly bản ghi chưa đủ điều kiện và giữ evidence có cấu trúc. | Rule FAIL, parse FAIL, conflict, vi phạm an toàn. | Manual fix, correction, replay có version, giữ/reject theo retention. |
| **Retry queue** | Chờ điều kiện tạm thời phục hồi và thử lại. | Transient error có khả năng retry, attempts chưa hết. | ACCEPTED, tiếp tục retry, DLQ sau exhaustion, hoặc reclassify. |
| **DLQ** | Đánh dấu thông điệp thất bại cuối cùng với bằng chứng và trạng thái dừng tự động. | Max attempts, poison message, unsupported delivery path theo chính sách. | Investigation, corrective deployment, controlled redrive. |
| **Review queue** | Yêu cầu quyết định có thẩm quyền trước khi ghi canonical. | Mâu thuẫn giá trị, identity ambiguity, waiver request. | VERIFIED, corrected/rejected, quarantine, replay. |
| **Accepted/outbox** | Phát hành chỉ sau khi đạt gates. | Đã valid, idempotency đã chốt. | Commit canonical event và downstream delivery có kiểm soát. |

Một tổ chức có thể dùng **cùng nền tảng lưu trữ** cho quarantine và DLQ, nhưng phải tách rõ **ngữ nghĩa, ownership, access, TTL, reason và hành động cho phép**. Trong bài này, **quarantine** là trạng thái bảo vệ chất lượng dữ liệu, còn **DLQ** là đường kết thúc của một quy trình tự động hoặc một lớp vận chuyển. Không đồng nhất “message nằm trong DLQ” với “payload đã được chứng minh sai”.

## 3. Thiết kế kiến trúc end-to-end

```mermaid
flowchart TD
    A["Nguồn / broker / CDC"] --> B["Durable ingress + receipt log"]
    B --> C["Preflight envelope + idempotency + schema"]
    C --> D{"Phân loại"}
    D -->|"Đạt rule và policy"| E["ACCEPTED + transactional outbox"]
    D -->|"Lỗi data contract"| F["QUARANTINED + evidence"]
    D -->|"Lỗi tạm thời"| G["RETRY_SCHEDULED"]
    D -->|"Cần quyết định nghiệp vụ"| H["REVIEW_PENDING"]
    D -->|"Nhạy cảm / trái security policy"| I["RESTRICTED_QUARANTINE"]
    G --> J["Lease / backoff / attempt audit"]
    J --> K{"Thử lại"}
    K -->|"Đã phục hồi"| E
    K -->|"Còn retryable"| G
    K -->|"Hết hạn / hết attempts"| L["DLQ_EXHAUSTED"]
    K -->|"Lỗi deterministic mới"| F
    F --> M["Owner fix / correction / approval"]
    H --> M
    I --> N["Security owner + restricted workflow"]
    L --> M
    M --> O["Replay có version + re-evaluate"]
    O --> C
    E --> P["Consumer / canonical store"]
    B --> Q["Manifest + coverage metrics"]
    F --> Q
    G --> Q
    H --> Q
    I --> Q
    L --> Q
    E --> Q
```

### 3.1. Tách control plane và data plane

**Data plane** mang raw messages, normalized records, output đã chấp nhận và payload artifacts. **Control plane** ghi event ID, route, attempts, reason, owner, deadline, lease, evidence reference và policy version. Tách bạch giúp:

- Không đưa raw PII hoặc payload tài chính nhạy cảm vào dashboard/hàng đợi notification thông thường.
- Thay đổi trạng thái qua một bản ghi điều khiển có transaction, trong khi payload có thể ở object store đã mã hóa và có quyền truy cập.
- Áp TTL/retention khác nhau cho payload và metadata, theo chính sách.
- Theo dõi trạng thái không cần giải mã mọi payload.

Thiết kế này không có nghĩa phải dùng hai sản phẩm công nghệ riêng; đây là **ranh giới trách nhiệm và an toàn**.

### 3.2. Thành phần và trách nhiệm

| Thành phần | Trách nhiệm | Bất biến cần có |
|---|---|---|
| Ingress adapter | Nhận receipt, kiểm tra transport envelope, ghi durable receipt. | Không ACK thành công trước khi quyết định đã bền vững. |
| Envelope parser | Lấy source, event ID/version, schema ID, payload digest, tenant. | Parse fail vẫn có receipt ID và raw reference. |
| Idempotency registry | Phân giải retry trùng thật; phát hiện cùng ID khác payload. | Không tự gộp conflict thành một event. |
| Rule evaluator | Kiểm tra completeness/validity/consistency/accuracy theo version. | Kết quả có `PASS/FAIL/NOT_EVALUATED`, reason. |
| Error router | Chọn quarantine, retry, review, accepted. | Routing dựa trên **policy đã version hóa**, fail closed. |
| Quarantine store | Lưu manifest lỗi, evidence và raw ref an toàn. | Không mất khả năng liên hệ với source/cutoff. |
| Retry scheduler/worker | Backoff, lease, attempts và timeout. | Giới hạn retry, idempotent delivery, không chạy trùng do claim đồng thời. |
| DLQ/redrive controller | Nhận job exhausted và cho phép redrive có quyền. | Không vòng lặp vô hạn giữa retry và DLQ. |
| Review service | Giao owner, approval, correction, waiver có hạn. | Có bằng chứng và người duyệt khác biệt khi cần. |
| Transactional outbox | Phát hành trạng thái accepted và thay đổi downstream. | Sau crash không mất event đã commit hay phát trùng logic. |
| Metrics/alerts | Coverage, backlog, retry storms, SLA, root causes. | Mẫu số rõ ràng, không đánh giá phần missing là PASS. |

### 3.3. ACK, commit và lỗi giữa hai hệ thống

Ví dụ consumer đọc broker rồi ghi database:

1. Nhận message với `transport_receipt_id`, message headers và raw bytes reference.
2. Trong **một database transaction** nếu có thể, lưu receipt/idempotency marker, quyết định route và record/quarantine/retry job hoặc outbox entry.
3. Commit thành công **trước khi ACK offset/message** cho broker.
4. Nếu process crash **sau DB commit, trước ACK**, broker có thể gửi lại. Registry phải nhận ra receipt/event đã xử lý và **không tạo thêm logical event**.
5. Nếu DB commit thất bại, không ACK; broker redelivery và idempotency xử lý lại.

Đây là thiết kế hướng **at-least-once + idempotency**. Không tự hứa “exactly-once end-to-end” khi database, broker và external service không cùng transaction; cần transactional outbox, inbox dedupe và consumer idempotency để đạt **exactly-once logical effect** trong phạm vi được định nghĩa. ACK trước commit có thể làm mất dữ liệu khi crash.

## 4. State machine và hợp đồng chuyển trạng thái

Một trạng thái rõ ràng ngăn việc cùng event vừa được chấp nhận vừa còn trong retry queue không kiểm soát.

```mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> ACCEPTED: Rule PASS + gates
    RECEIVED --> QUARANTINED: Data contract FAIL
    RECEIVED --> REVIEW_PENDING: Unresolved conflict
    RECEIVED --> RETRY_SCHEDULED: Transient dependency
    RECEIVED --> SECURITY_QUARANTINE: Restricted data
    RETRY_SCHEDULED --> RETRY_LEASED: Worker claim
    RETRY_LEASED --> ACCEPTED: Recovery + validation
    RETRY_LEASED --> RETRY_SCHEDULED: Retryable + budget
    RETRY_LEASED --> DLQ_EXHAUSTED: Deadline/attempt limit
    RETRY_LEASED --> QUARANTINED: Deterministic rule FAIL
    QUARANTINED --> REPLAY_REQUESTED: Authorized correction
    REVIEW_PENDING --> REPLAY_REQUESTED: Approved decision
    SECURITY_QUARANTINE --> REPLAY_REQUESTED: Security-approved handling
    DLQ_EXHAUSTED --> REPLAY_REQUESTED: Authorized redrive
    REPLAY_REQUESTED --> REEVALUATING: New run/version
    REEVALUATING --> ACCEPTED: PASS + gates
    REEVALUATING --> QUARANTINED: Still invalid
    REEVALUATING --> RETRY_SCHEDULED: Transient
    REEVALUATING --> REVIEW_PENDING: Still ambiguous
    ACCEPTED --> [*]
```

**Lưu ý:** state machine mô tả trạng thái **của một quyết định trong một run/version**. Sau correction hoặc redrive, tạo **attempt/new evaluation record** liên kết đến quyết định cũ, không xóa lịch sử rồi đổi trạng thái như thể chưa từng có `FAIL`.

### 4.1. Bảng chuyển trạng thái có điều kiện

| Từ | Sang | Điều kiện | Điều tuyệt đối không làm |
|---|---|---|---|
| RECEIVED | ACCEPTED | Đủ envelope, rule và quality gates. | Bỏ qua gate còn `NOT_EVALUATED` mà consumer yêu cầu. |
| RECEIVED | QUARANTINED | FAIL deterministic đã ghi evidence. | Retry vô hạn cùng payload/rule. |
| RECEIVED | RETRY_SCHEDULED | Lỗi retryable, deadline/budget còn. | Gửi retry ngay lập tức không backoff khi dịch vụ down. |
| RETRY_SCHEDULED | RETRY_LEASED | Worker giữ lease độc quyền có token/version. | Hai worker cùng nhận một job là “đã xử lý xong” mà không có idempotency. |
| RETRY_LEASED | ACCEPTED | Rule chấm lại PASS, output commit được. | Đánh ACCEPTED chỉ vì API request trả 200 nhưng chưa commit. |
| RETRY_LEASED | DLQ_EXHAUSTED | Hết max attempts/deadline hoặc poison policy. | Xóa payload/evidence sau khi chuyển DLQ. |
| REVIEW_PENDING | REPLAY_REQUESTED | Quyết định có người duyệt, có evidence. | Tự chọn một giá trị tùy tiện vì muốn đóng ticket. |
| QUARANTINED | REPLAY_REQUESTED | Có correction/contract change được phê duyệt. | Ghi đè raw và đánh PASS lại ngay trên run cũ. |

### 4.2. Terminal và nonterminal không hoàn toàn giống “thành công/thất bại”

`ACCEPTED` là kết thúc **thành công của lần xử lý logic**. `QUARANTINED` hoặc `DLQ_EXHAUSTED` có thể là kết thúc **tạm thời của tự động hóa**, nhưng vẫn còn nghĩa vụ vận hành, retention và owner review. `MISSING_EXPECTED` không phải trạng thái của một message đã nhận; nó là **lỗ hổng coverage của manifest** và chỉ được tạo trong lớp giám sát population.

### 4.3. Ưu tiên kiểm tra bảo mật và độ đúng

Khi một event có nhiều tín hiệu:

1. **Security policy** cần chặn việc phát tán dữ liệu trước.
2. **Envelope/identity conflict** cần được xử lý để không ghép sai raw receipts.
3. **Contract failures** không được bỏ qua vì downstream có thể retry.
4. **Transient dependencies** mới được lên lịch retry nếu các điều kiện an toàn trên đã đáp ứng.
5. **Review** cần có owner, evidence và thời hạn.

Mô hình không nhất thiết có thứ tự if–else duy nhất cho mọi doanh nghiệp; priority phải được mô tả trong **routing policy version**. Trường hợp chưa biết reason phải **fail closed** sang cách ly/điều tra, không tự `ACCEPTED`.

## 5. Bộ dữ liệu thực hành: 14 receipt, 12 sự kiện logic và một sự kiện chưa đến

Giả sử batch đã chốt `batch-A` có manifest kỳ vọng **13 sự kiện logic**, `e01–e13`. Broker đã nhận **14 physical receipts** nhưng chỉ có **12 sự kiện logic phân biệt**, `e01–e12`. Sự kiện `e13` chưa đến tại thời điểm quan sát.

Tất cả sự kiện có cùng tenant/nguồn trong ví dụ; `event_id` đã được xác nhận duy nhất ở phạm vi ấy. Hai receipt lặp có **cùng event ID, payload fingerprint và source version** với receipt gốc; việc lặp này đã được xác minh bằng payload logic, không chỉ so hash một cách mù quáng.

| Receipt | Event | Payload sig | Tín hiệu đầu tiên | Route ở lần đánh giá ban đầu |
|---|---|---|---|---|
| `r01` | `e01` | `sig01` | `OK` | **ACCEPTED** |
| `r02` | `e02` | `sig02` | `OK` | **ACCEPTED** |
| `r03` | `e03` | `sig03` | `OK` | **ACCEPTED** |
| `r04` | `e04` | `sig04` | `UNSUPPORTED_SCHEMA` | **QUARANTINED** |
| `r05` | `e05` | `sig05` | `MISSING_CUSTOMER_ID` | **QUARANTINED** |
| `r06` | `e06` | `sig06` | `NEGATIVE_SALE_AMOUNT` | **QUARANTINED** |
| `r07` | `e07` | `sig07` | `PRODUCT_REFERENCE_PENDING` | **RETRY_SCHEDULED** |
| `r08` | `e08` | `sig08` | `LEDGER_UNAVAILABLE_503` | **RETRY_SCHEDULED** |
| `r09` | `e09` | `sig09` | `SINK_TIMEOUT` | **RETRY_SCHEDULED** |
| `r10` | `e10` | `sig10` | `LEDGER_AMOUNT_DISPUTED` | **REVIEW_PENDING** |
| `r11` | `e11` | `sig11` | `SENSITIVE_PAYLOAD_UNAPPROVED` | **QUARANTINED**, phân vùng bảo mật |
| `r12` | `e12` | `sig12` | `OK` | **ACCEPTED** |
| `r13` | `e01` | `sig01` | Retry transport của r01 | **Không tạo logical event mới** |
| `r14` | `e07` | `sig07` | Retry transport của r07 | **Không tạo logical event mới** |
| *Chưa có receipt* | `e13` | — | Manifest kỳ vọng nhưng không nhận | **MISSING_EXPECTED**, không tạo message giả |

### 5.1. Tại sao cùng một nhóm lỗi có route khác nhau?

- `e04` có schema không đọc được theo contract hiện hành: **quarantine** giữ raw và reason. Nếu lỗi do schema rollout, phải triển khai parser phù hợp hoặc phê duyệt schema evolution **trước khi replay**, không gửi lại ngay vô hạn.
- `e05` thiếu customer ID bắt buộc: **quarantine**, cần correction từ nguồn có thẩm quyền; không gán một ID ngẫu nhiên.
- `e06` là SALE amount âm: **quarantine**, xác minh nguồn SALE hay REFUND; không tự `ABS(amount)` để làm sạch.
- `e07` tham chiếu product catalog chưa tới cutoff: **bounded retry** sau watermark; nếu product ID thực sự không tồn tại theo policy và catalog đã chốt, chuyển sang **deterministic referential failure**.
- `e08` ledger 503: **bounded retry** với circuit breaker/backoff, không giả sử tiền khớp.
- `e09` sink timeout: có thể downstream **đã xử lý thành công nhưng response bị mất**. Retry phải dùng **idempotency key** để tránh ghi gấp đôi.
- `e10` amount order khác ledger: ở snapshot đã chốt có thể là consistency FAIL, nhưng **nguyên nhân và bản ghi nào đúng** chưa rõ; gửi **review** có bằng chứng cả hai phía.
- `e11` không được đưa raw payload vào DLQ chung hoặc log công khai: route vào **security quarantine** với quyền truy cập chặt, chỉ dùng metadata tối thiểu cho cảnh báo.
- `e13` không có message để đưa vào queue. Nguồn phải được giám sát bởi manifest/presence rule, có thể báo **MISSING_AFTER_SLA**.

### 5.2. Tổng hợp chính xác ở ba grain

**Grain receipt vật lý**

```text
14 physical receipts
 ├─ 12 primary receipts cho 12 logical events đã nhận
 └─  2 receipt redelivery trùng đã xác minh (r13, r14)
```

**Grain sự kiện logic đã nhận và định tuyến ban đầu**

```text
12 logical events nhận được
 ├─ 4 ACCEPTED: e01,e02,e03,e12
 ├─ 4 QUARANTINED: e04,e05,e06,e11
 ├─ 3 RETRY_SCHEDULED: e07,e08,e09
 └─ 1 REVIEW_PENDING: e10
```

**Grain expected từ manifest**

```text
13 expected logical events
 ├─ 12 đã nhận và có initial routing decision
 └─  1 MISSING_EXPECTED: e13
```

Đây là **ảnh chụp ở lần định tuyến ban đầu**, chưa gồm việc e07/e08/e09 retry thành công hay e10 được reviewer kết luận. Không được cộng thêm số retry attempts phát sinh sau đó như những event mới.

### 5.3. Các tỷ lệ có thể tính mà không đánh đồng trạng thái

| Metric | Phép tính | Kết quả | Ý nghĩa |
|---|---|---:|---|
| Initial routing coverage trên manifest | `12/13` | **≈ 92,31%** | Đã có quyết định cho bao nhiêu expected events? |
| Accepted trên logical events đã định tuyến | `4/12` | **≈ 33,33%** | Đã được chấp nhận ở lần xử lý đầu. **Không phải tỷ lệ dữ liệu đúng cuối kỳ**. |
| Quarantine rate trên logical events đã định tuyến | `4/12` | **≈ 33,33%** | Cách ly đầu vào chưa được phép publish. |
| Retry scheduled rate trên logical events đã định tuyến | `3/12` | **25,00%** | Lỗi có khả năng phục hồi theo policy. |
| Review pending rate trên logical events đã định tuyến | `1/12` | **≈ 8,33%** | Xung đột cần phê duyệt. |
| Missing expected rate | `1/13` | **≈ 7,69%** | Manifest có sự kiện chưa nhận. |
| Dư receipt do redelivery | `2/14` | **≈ 14,29%** | Hai lần nhận dư ở grain physical receipt. |

**Không cộng `33,33% quarantine` và `25% retry` thành “58,33% lỗi dữ liệu”**. Retry có thể là do dịch vụ tạm gián đoạn; review có thể kết luận dữ liệu hợp lệ; quarantine bảo mật không đồng nghĩa số tiền sai. Tương tự, `4/12 ACCEPTED` ở lần đầu không phải điểm accuracy hoặc reliability cho toàn bộ 13 sự kiện kỳ vọng.

## 6. PostgreSQL: tái lập định tuyến và không làm rơi sự kiện thiếu

Đoạn SQL sau chạy độc lập trên PostgreSQL, **không cần bảng bên ngoài**. Các trường `detected_reason` là output của preflight/rule evaluator giả lập; không phải việc suy trực tiếp validity chỉ bằng chuỗi gắn nhãn trong một hệ thống thật.

### 6.1. Một truy vấn đầy đủ cho 14 receipts

```sql
WITH
raw_receipts(
    receipt_id, event_id, payload_signature, detected_reason
) AS (
    VALUES
        ('r01'::text,'e01'::text,'sig01'::text,'OK'::text),
        ('r02','e02','sig02','OK'),
        ('r03','e03','sig03','OK'),
        ('r04','e04','sig04','UNSUPPORTED_SCHEMA'),
        ('r05','e05','sig05','MISSING_CUSTOMER_ID'),
        ('r06','e06','sig06','NEGATIVE_SALE_AMOUNT'),
        ('r07','e07','sig07','PRODUCT_REFERENCE_PENDING'),
        ('r08','e08','sig08','LEDGER_UNAVAILABLE_503'),
        ('r09','e09','sig09','SINK_TIMEOUT'),
        ('r10','e10','sig10','LEDGER_AMOUNT_DISPUTED'),
        ('r11','e11','sig11','SENSITIVE_PAYLOAD_UNAPPROVED'),
        ('r12','e12','sig12','OK'),
        ('r13','e01','sig01','OK'),
        ('r14','e07','sig07','PRODUCT_REFERENCE_PENDING')
),
expected_events(event_id) AS (
    VALUES
        ('e01'::text), ('e02'), ('e03'), ('e04'),
        ('e05'), ('e06'), ('e07'), ('e08'),
        ('e09'), ('e10'), ('e11'), ('e12'), ('e13')
),
event_profile AS (
    SELECT
        event_id,
        COUNT(*) AS raw_receipts,
        COUNT(DISTINCT (
            payload_signature, detected_reason
        )) AS payload_variants,
        MIN(receipt_id) AS representative_receipt
    FROM raw_receipts
    GROUP BY event_id
),
logical_events AS (
    -- Một representative CHỈ khi cùng event_id có một payload
    -- và một detected outcome theo policy demo.
    SELECT
        r.event_id, r.receipt_id,
        r.payload_signature, r.detected_reason
    FROM raw_receipts AS r
    JOIN event_profile AS p
      ON p.event_id = r.event_id
     AND p.representative_receipt = r.receipt_id
    WHERE p.payload_variants = 1
),
decisions AS (
    SELECT
        e.event_id,
        COALESCE(p.raw_receipts, 0) AS receipt_count,
        l.receipt_id AS representative_receipt,
        CASE
            WHEN p.event_id IS NULL THEN 'NOT_RECEIVED'
            WHEN p.payload_variants > 1
                THEN 'CONFLICTING_DELIVERY'
            ELSE l.detected_reason
        END AS reason_code,
        CASE
            WHEN p.event_id IS NULL THEN 'MISSING_EXPECTED'
            WHEN p.payload_variants > 1 THEN 'QUARANTINED'
            WHEN l.detected_reason = 'OK'
                THEN 'ACCEPTED'
            WHEN l.detected_reason IN (
                'SENSITIVE_PAYLOAD_UNAPPROVED',
                'UNSUPPORTED_SCHEMA',
                'MISSING_CUSTOMER_ID',
                'NEGATIVE_SALE_AMOUNT'
            ) THEN 'QUARANTINED'
            WHEN l.detected_reason IN (
                'PRODUCT_REFERENCE_PENDING',
                'LEDGER_UNAVAILABLE_503',
                'SINK_TIMEOUT'
            ) THEN 'RETRY_SCHEDULED'
            WHEN l.detected_reason = 'LEDGER_AMOUNT_DISPUTED'
                THEN 'REVIEW_PENDING'
            ELSE 'QUARANTINED'  -- fail closed
        END AS route,
        CASE
            WHEN p.payload_variants > 1
                THEN 'RESTRICTED'
            WHEN l.detected_reason =
                 'SENSITIVE_PAYLOAD_UNAPPROVED'
                THEN 'RESTRICTED'
            WHEN l.detected_reason IS NOT NULL
              AND l.detected_reason NOT IN (
                  'OK',
                  'UNSUPPORTED_SCHEMA',
                  'MISSING_CUSTOMER_ID',
                  'NEGATIVE_SALE_AMOUNT',
                  'PRODUCT_REFERENCE_PENDING',
                  'LEDGER_UNAVAILABLE_503',
                  'SINK_TIMEOUT',
                  'LEDGER_AMOUNT_DISPUTED',
                  'SENSITIVE_PAYLOAD_UNAPPROVED'
              ) THEN 'RESTRICTED'
            ELSE 'NORMAL'
        END AS access_class
    FROM expected_events AS e
    LEFT JOIN event_profile AS p
      ON p.event_id = e.event_id
    LEFT JOIN logical_events AS l
      ON l.event_id = e.event_id
)
SELECT
    event_id, receipt_count, representative_receipt,
    reason_code, route, access_class
FROM decisions
ORDER BY event_id;
```

### 6.2. Kết quả mong đợi ở cấp event

| Event | Receipts | Route | Reason |
|---|---:|---|---|
| e01 | 2 | ACCEPTED | OK |
| e02 | 1 | ACCEPTED | OK |
| e03 | 1 | ACCEPTED | OK |
| e04 | 1 | QUARANTINED | UNSUPPORTED_SCHEMA |
| e05 | 1 | QUARANTINED | MISSING_CUSTOMER_ID |
| e06 | 1 | QUARANTINED | NEGATIVE_SALE_AMOUNT |
| e07 | 2 | RETRY_SCHEDULED | PRODUCT_REFERENCE_PENDING |
| e08 | 1 | RETRY_SCHEDULED | LEDGER_UNAVAILABLE_503 |
| e09 | 1 | RETRY_SCHEDULED | SINK_TIMEOUT |
| e10 | 1 | REVIEW_PENDING | LEDGER_AMOUNT_DISPUTED |
| e11 | 1 | QUARANTINED | SENSITIVE_PAYLOAD_UNAPPROVED (**RESTRICTED**) |
| e12 | 1 | ACCEPTED | OK |
| e13 | 0 | MISSING_EXPECTED | NOT_RECEIVED |

Trong 13 hàng, **12** có receipt; **1** missing. Nếu dùng `INNER JOIN` từ expected sang raw, `e13` biến mất khỏi mẫu số và routing coverage có thể bị báo 100%. Nếu đọc raw rồi đếm số dòng, `e01` và `e07` bị đếm hai lần dù là redelivery cùng sự kiện.

### 6.3. Cảnh báo quan trọng về `MIN(receipt_id)`

`MIN(receipt_id)` chỉ được dùng **sau khi đã xác minh `payload_variants=1`** để chọn một receipt đại diện kỹ thuật cho ví dụ. Không dùng `MIN`/`MAX` để quyết định phiên bản sự kiện đúng khi payload mâu thuẫn. Trong production phải so **event version, payload canonicalization, schema ID, source sequence, valid/knowledge time và fingerprint**; nếu cùng ID/version mà payload khác, giữ **tất cả raw** và cách ly nhóm xung đột.

`payload_signature` là ký hiệu minh họa. Dùng chữ ký/hàm băm có chính sách và kiểm tra payload logic theo nghiệp vụ, không chỉ tin vào hai chuỗi hash trùng nhau; collision hoặc canonicalization sai có thể dẫn đến ghép nhầm. `source_system` và `tenant_id` phải là một phần của idempotency scope khi event ID không duy nhất toàn hệ thống.

### 6.4. Truy vấn metric theo manifest trên kết quả đã commit

Giả sử hệ thống đã có hai bảng:

- `dq_expected_events(run_id, source_system, tenant_id, event_id)`: một dòng cho mỗi event kỳ vọng.
- `dq_initial_route_decisions(run_id, source_system, tenant_id, event_id, routing_policy_version, route, reason_code)`: đúng một quyết định **initial routing** có version cho mỗi event đã nhận.

```sql
WITH expected AS (
    SELECT source_system, tenant_id, event_id
    FROM dq_expected_events
    WHERE run_id = :run_id
),
initial AS (
    SELECT source_system, tenant_id, event_id, route
    FROM dq_initial_route_decisions
    WHERE run_id = :run_id
      AND routing_policy_version = :policy_version
),
joined AS (
    SELECT e.event_id, i.route
    FROM expected AS e
    LEFT JOIN initial AS i
      ON i.source_system = e.source_system
     AND i.tenant_id = e.tenant_id
     AND i.event_id = e.event_id
)
SELECT
    COUNT(*) AS expected_events,
    COUNT(route) AS initially_routed_events,
    COUNT(*) FILTER (WHERE route = 'ACCEPTED')
        AS accepted_events,
    COUNT(*) FILTER (WHERE route = 'QUARANTINED')
        AS quarantined_events,
    COUNT(*) FILTER (WHERE route = 'RETRY_SCHEDULED')
        AS retry_scheduled_events,
    COUNT(*) FILTER (WHERE route = 'REVIEW_PENDING')
        AS review_pending_events,
    COUNT(*) FILTER (WHERE route IS NULL)
        AS missing_initial_decisions,
    ROUND(
        100.0 * COUNT(route) /
        NULLIF(COUNT(*), 0), 2
    ) AS initial_routing_coverage_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE route = 'QUARANTINED')
        / NULLIF(COUNT(route), 0), 2
    ) AS quarantine_pct_of_routed
FROM joined;
```

**Điều kiện bắt buộc:** expected duy nhất theo `(run,source,tenant,event)`; decisions duy nhất theo **khóa ấy + policy_version**. Nếu final table chứa attempts, cần chọn đúng **initial decision** hoặc tách history để `LEFT JOIN` không nhân mẫu số. Để phát hiện quyết định ngoài manifest, dùng **anti-join** ngược từ decisions sang expected. Khi `expected_events=0`, không tự báo 100% pass/coverage; kiểm tra batch presence.

**Cùng event có nhiều route trong lịch sử không đồng nghĩa bị duplicate:** initial `RETRY_SCHEDULED` có thể sau đó thành `ACCEPTED`. Bảng summary phải nêu rõ **initial routes** hay **current/final dispositions** và thời điểm chốt; không trộn hai đại lượng khi tính backlog hoặc recovery rate.

## 7. Lược đồ lưu trữ: raw receipts, event state, quarantine và retry là các bảng khác nhau

Thiết kế dữ liệu cần tránh dùng một bảng `errors` duy nhất không rõ grain. Ít nhất nên phân biệt:

1. **Receipt:** một lần nhận message vật lý, có thể là transport retry.
2. **Logical event:** một sự kiện nguồn tại version/snapshot được nhận diện.
3. **Evaluation/route:** một quyết định theo rule/policy version ở một thời điểm.
4. **Quarantine case:** một vụ việc cần cách ly, có thể liên quan nhiều receipts.
5. **Retry job/attempt:** lịch chạy lại và kết quả thử từng lần.
6. **Review task:** quyết định thủ công hoặc đối soát có thẩm quyền.
7. **Outbox event:** tín hiệu đã commit để downstream xử lý.

### 7.1. Phác thảo schema có khóa rõ ràng

Đây là **DDL minh họa PostgreSQL**, chưa bao gồm đầy đủ quyền, retention, migration, partitioning hay foreign keys của production. Nó nêu các bất biến cần có, không yêu cầu người học tạo các bảng vào database của hệ thống thật.

```sql
CREATE TABLE dq_ingest_receipts (
    receipt_id             text PRIMARY KEY,
    run_id                 text NOT NULL,
    source_system          text NOT NULL,
    tenant_id              text NOT NULL,
    source_event_id        text,         -- NULL nếu parse envelope lỗi
    source_event_version   text,
    payload_digest         text,
    raw_object_ref         text NOT NULL,
    ingested_at            timestamptz NOT NULL,
    transport_message_ref  text,
    parser_status          text NOT NULL
);

CREATE TABLE dq_event_state (
    run_id                 text NOT NULL,
    source_system          text NOT NULL,
    tenant_id              text NOT NULL,
    source_event_id        text NOT NULL,
    source_event_version   text NOT NULL,
    payload_digest         text NOT NULL,
    routing_policy_version text NOT NULL,
    current_status         text NOT NULL,
    current_reason         text,
    row_version            bigint NOT NULL DEFAULT 0,
    updated_at             timestamptz NOT NULL,
    PRIMARY KEY (
        run_id, source_system, tenant_id,
        source_event_id, source_event_version
    )
);

CREATE TABLE dq_quarantine_cases (
    case_id                bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run_id                 text NOT NULL,
    source_system          text NOT NULL,
    tenant_id              text NOT NULL,
    source_event_id        text,  -- có thể NULL nếu framing lỗi
    receipt_id             text NOT NULL,
    reason_code            text NOT NULL,
    access_class           text NOT NULL,
    raw_object_ref         text NOT NULL,
    evidence_ref           text,
    routing_policy_version text NOT NULL,
    case_status            text NOT NULL,
    owner_team             text NOT NULL,
    created_at             timestamptz NOT NULL,
    next_review_at         timestamptz,
    CHECK (access_class IN ('NORMAL','RESTRICTED'))
);

CREATE TABLE dq_retry_jobs (
    job_id                 bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run_id                 text NOT NULL,
    source_system          text NOT NULL,
    tenant_id              text NOT NULL,
    source_event_id        text NOT NULL,
    processing_stage       text NOT NULL,
    retry_policy_version   text NOT NULL,
    status                 text NOT NULL,
    attempt_count          integer NOT NULL DEFAULT 0,
    max_attempts           integer NOT NULL,
    next_attempt_at        timestamptz NOT NULL,
    deadline_at            timestamptz NOT NULL,
    leased_until           timestamptz,
    lease_version          bigint NOT NULL DEFAULT 0,
    last_error_code        text,
    updated_at             timestamptz NOT NULL,
    UNIQUE (
        run_id, source_system, tenant_id,
        source_event_id, processing_stage,
        retry_policy_version
    ),
    CHECK (status IN (
        'READY','LEASED','SUCCEEDED',
        'DLQ_EXHAUSTED','CANCELLED'
    )),
    CHECK (attempt_count >= 0),
    CHECK (max_attempts > 0),
    CHECK (attempt_count <= max_attempts)
);

CREATE INDEX dq_retry_due_idx
ON dq_retry_jobs (next_attempt_at, job_id)
WHERE status = 'READY';

CREATE TABLE dq_route_history (
    history_id             bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run_id                 text NOT NULL,
    source_system          text NOT NULL,
    tenant_id              text NOT NULL,
    source_event_id        text,
    receipt_id             text,
    old_status             text,
    new_status             text NOT NULL,
    reason_code            text,
    policy_version         text NOT NULL,
    evidence_ref           text,
    actor_type             text NOT NULL,
    event_at               timestamptz NOT NULL
);

CREATE TABLE dq_outbox (
    outbox_id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    idempotency_key        text NOT NULL UNIQUE,
    event_type             text NOT NULL,
    event_reference        text NOT NULL,
    created_at             timestamptz NOT NULL,
    published_at           timestamptz
);
```

**Không đặt cả raw PII nhạy cảm trong bảng `dq_quarantine_cases`.** Trường `raw_object_ref` trỏ tới object đã mã hóa có ACL; bảng metadata cũng phải có quyền phân tách theo tenant/security class. Bảng `dq_ingest_receipts` có thể nhận receipt không parse được `source_event_id`, còn `dq_event_state` chỉ chứa event có identity đã xác minh. Hai trạng thái ấy không được ép về cùng một khóa giả.

### 7.2. Sơ đồ quan hệ logic

```mermaid
flowchart LR
    A["Expected manifest"] --> B["Event state + route history"]
    C["Ingress receipt / raw reference"] --> D["Identity & dedupe"]
    D --> B
    B --> E["Quarantine cases"]
    B --> F["Retry jobs + attempt log"]
    B --> G["Review tasks"]
    B --> H["Accepted outbox"]
    E --> I["Evidence registry / secure object store"]
    F --> J["DLQ status + controlled redrive"]
    G --> I
    H --> K["Broker publisher / canonical consumer"]
    B --> L["SLA, coverage, routing metrics"]
    E --> L
    F --> L
```

### 7.3. Điều gì cần bất biến?

**Khóa receipt** là unique cho mỗi lần nhận. **Idempotency key của logical effect** phải gồm đủ `source_system, tenant_id, source_event_id, source_event_version`, và có thể thêm `processing_stage` hoặc `operation_type`. Không gộp hai transaction ở hai tenant chỉ vì có cùng ID.

Trong một run:

- **Một accepted output logic** cho mỗi effect idempotency key của cùng version.
- **Một current state** cho mỗi logical event/version; mọi chuyển trạng thái có history.
- **Một active retry job** cho một event/stage/policy version; retry attempts nằm bảng append-only riêng.
- **Một final decision** cho mỗi vòng review/version; các đề xuất và quyết định lịch sử không bị mất.
- **Quarantine** có immutable raw/evidence references và quyền truy cập phù hợp.

Nếu revision mới của source thực sự thay thế một giá trị cũ, đó là **một event version hoặc correction chain có quy tắc**, không được coi mọi payload khác nhau của cùng `event_id` là transport retry.

### 7.4. Thiết kế các khóa theo grain, không theo cách tiện tay

Ví dụ hai thông điệp:

```text
(tenant=T1, source=ERP, event_id=AB12, version=1, amount=100)
(tenant=T2, source=ERP, event_id=AB12, version=1, amount=200)
```

Chúng không phải duplicate nếu ID chỉ duy nhất trong tenant. Tương tự:

```text
(T1, ERP, AB12, version=1, amount=100)
(T1, ERP, AB12, version=2, amount=105)
```

Đây có thể là bản sửa hợp lệ nếu source contract cho phép version 2, có hiệu lực và thứ tự rõ. Dùng `source_event_id` trần làm khóa dedupe sẽ làm mất correction; dùng `payload_hash` trần sẽ coi hai record khác ID nhưng tình cờ giống content là cùng event. Khóa và policy phải phản ánh **identity nguồn**.

## 8. Retry đúng cách: bounded, leased, idempotent và có thời hạn

### 8.1. Một retry policy có thể vận hành

Ví dụ với `LEDGER_UNAVAILABLE_503`:

| Thuộc tính | Giá trị minh họa | Mục đích |
|---|---|---|
| `retryable_reasons` | 503, timeout đã phân loại, reference pending | Không retry data contract FAIL. |
| `max_attempts` | 4 lần **claim từ retry queue** | Tránh vòng lặp vô hạn. |
| `base_delay` | 20 giây | Tránh lặp tức thì. |
| `delay_cap` | 5 phút | Không giãn vô hạn. |
| `backoff` | Exponential + jitter có biên | Giảm retry storm. |
| `total_deadline` | 30 phút kể từ initial failure | Chặn việc treo lâu hơn SLA. |
| `lease_duration` | 2 phút | Worker crash không giữ job vĩnh viễn. |
| `dependency_timeout` | Theo SLA của ledger, ví dụ 10 giây | Không treo call vô hạn. |
| `circuit_breaker` | Open khi dependency lỗi hàng loạt | Giảm tải và bảo vệ upstream. |
| `on_exhaustion` | `DLQ_EXHAUSTED` + owner alert | Không tự quay lại READY. |

**Phân biệt số lần:** `attempt_count` trong bảng `dq_retry_jobs` đếm **lần worker đã claim từ retry queue**, **không bao gồm lần chấm đầu** đã tạo job. Số lần nhận broker (`raw_receipt_count`) cũng khác số lần thử nghiệp vụ. Khi báo KPI phải ghi rõ denominator.

### 8.2. Exponential backoff và jitter

Với lần retry `k=1,2,...`:

\[
d_k=\min(d_{\max},\,d_{\mathrm{base}}\cdot 2^{k-1}).
\]

Nếu base là 20 giây và cap 300 giây, bốn lần retry có delay danh định **20, 40, 80, 160 giây**. Có thể thêm jitter:

\[
d'_k=\min(d_{\max},\, d_k\cdot (1+u)),\quad
u\sim U(0,0{,}2).
\]

Giá trị thực tế cần lưu `next_attempt_at` để run có thể giải thích được; không tái bốc thăm khi xem lại history. Đối với `Retry-After`/rate limit có thẩm quyền, policy có thể yêu cầu đợi **ít nhất** thời gian ấy, nhưng vẫn áp deadline/budget.

**Không lập lịch 10.000 retry cùng một giây** khi một dependency phục hồi. Jitter, rate limit theo source/tenant, bulkhead, concurrency cap và circuit breaker làm giảm “thundering herd”. Một queue có nhiều job không chứng minh có nhiều **data errors**; có thể là một lần ledger outage diện rộng.

### 8.3. PostgreSQL claim job với `FOR UPDATE SKIP LOCKED`

Truy vấn ví dụ dùng bảng `dq_retry_jobs` ở mục 7. Worker chạy câu lệnh trong một transaction ngắn, **commit lease trước khi gọi external API**; không giữ transaction mở trong lúc gọi network.

```sql
WITH candidates AS (
    SELECT job_id
    FROM dq_retry_jobs
    WHERE (
        (status = 'READY' AND next_attempt_at <= now())
        OR (
            status = 'LEASED'
            AND leased_until <= now()
        )
    )
      AND attempt_count < max_attempts
      AND deadline_at > now()
    ORDER BY next_attempt_at, job_id
    FOR UPDATE SKIP LOCKED
    LIMIT 100
)
UPDATE dq_retry_jobs AS j
SET
    status = 'LEASED',
    attempt_count = j.attempt_count + 1,
    lease_version = j.lease_version + 1,
    leased_until = now() + interval '2 minutes',
    updated_at = now()
FROM candidates AS c
WHERE j.job_id = c.job_id
RETURNING
    j.job_id, j.run_id, j.source_event_id,
    j.processing_stage, j.attempt_count,
    j.lease_version, j.leased_until;
```

**Giải thích:**

1. `FOR UPDATE SKIP LOCKED` cho nhiều workers claim những hàng khác nhau mà không chờ nhau trên cùng job.
2. Lease đã hết có thể được claim lại; `lease_version` tăng để tạo **fencing token** cho việc ghi trạng thái.
3. `attempt_count` tăng ngay khi claim. Nếu worker crash trước khi gọi API, lần claim vẫn tiêu tốn ngân sách; điều này phù hợp nếu policy định nghĩa attempts là claims. Nếu muốn đếm actual invocations, cần thêm trạng thái/attempt audit với quy tắc khác.
4. Việc có lease **không làm external side effect exactly-once**. Một worker cũ có thể đã gọi API thành công rồi mất lease; worker mới phải dùng idempotency key ổn định.
5. Job đã `attempt_count=max_attempts` hoặc quá deadline **không được claim nữa**, nhưng vẫn cần một **sweeper** chuyển sang DLQ sau khi lease hết; nếu không, job có thể bị kẹt mãi ở READY/LEASED.

### 8.4. Hoàn thành job an toàn với fencing token

Giả sử worker đã xác minh downstream operation thành công và muốn đánh `SUCCEEDED` cùng outbox trong **một transaction**:

```sql
BEGIN;

WITH committed AS (
    UPDATE dq_retry_jobs
    SET status = 'SUCCEEDED',
        leased_until = NULL,
        updated_at = now()
    WHERE job_id = :job_id
      AND status = 'LEASED'
      AND lease_version = :lease_version
      AND leased_until > now()
    RETURNING
        run_id, source_system, tenant_id,
        source_event_id, processing_stage
)
INSERT INTO dq_outbox (
    idempotency_key, event_type,
    event_reference, created_at
)
SELECT
    run_id || ':' || source_system || ':' ||
        tenant_id || ':' || source_event_id ||
        ':' || processing_stage,
    'RETRY_STAGE_COMPLETED',
    source_event_id,
    now()
FROM committed
ON CONFLICT (idempotency_key) DO NOTHING;

COMMIT;
```

Nếu `UPDATE` không match vì lease hết hoặc token cũ, CTE `committed` rỗng và không sinh outbox. Worker phải kiểm tra số hàng chuyển trạng thái thông qua `RETURNING`/audit trước khi tự nhận đã thành công. Trong production, **đừng ghép khóa bằng dấu `:` nếu các thành phần có thể chứa `:`**; dùng typed columns với unique constraint hoặc encoding an toàn/canonical key. Ở snippet trên, nối chuỗi chỉ minh họa cơ chế outbox; hệ thống thật phải thiết kế key collision-safe.

**Ranh giới đảm bảo:** DB transaction bảo đảm trạng thái retry và outbox cùng commit. Publisher gửi outbox sang broker có thể gửi lặp sau crash; consumer phải idempotent. External service đã thực hiện side effect trước commit cũng có thể được gọi lại sau timeout: cung cấp **stable operation idempotency key** tới service nếu nó hỗ trợ.

### 8.5. Khi retry thất bại lần nữa

Với lỗi **vẫn retryable**, worker giữ lease hợp lệ có thể update `status='READY'` và `next_attempt_at=:computed_backoff_time`, miễn còn budget/deadline. Nếu vừa đạt max attempts hoặc timeout tổng, chuyển `DLQ_EXHAUSTED`. Nếu rule chấm lại cho kết quả **FAIL deterministic**, chuyển vào quarantine — không tiếp tục retry 503 trong khi bản ghi đã vi phạm hợp đồng.

```sql
-- Worker đã kiểm tra vẫn còn ngân sách, chọn next_attempt_at
-- ở application theo retry policy version và lưu vào attempt history.
UPDATE dq_retry_jobs
SET status = 'READY',
    next_attempt_at = :next_attempt_at,
    leased_until = NULL,
    last_error_code = :retryable_reason,
    updated_at = now()
WHERE job_id = :job_id
  AND status = 'LEASED'
  AND lease_version = :lease_version
  AND leased_until > now()
  AND attempt_count < max_attempts
  AND deadline_at > :next_attempt_at
RETURNING job_id, attempt_count, next_attempt_at;
```

Nếu không có hàng nào được update, worker **không** được gửi lại message tùy tiện. Cần kiểm tra lease, policy và quyết định chuyển DLQ. Thao tác cập nhật current state + attempt audit + outbox DLQ phải nằm trong một workflow transactional phù hợp; việc update retry job đơn lẻ chỉ là **một phần** của lifecycle.

### 8.6. Sweeper chuyển job hết hạn sang DLQ

```sql
WITH exhausted AS (
    UPDATE dq_retry_jobs
    SET status = 'DLQ_EXHAUSTED',
        leased_until = NULL,
        updated_at = now()
    WHERE status IN ('READY','LEASED')
      AND (
          attempt_count >= max_attempts
          OR deadline_at <= now()
      )
      AND (
          status = 'READY'
          OR leased_until <= now()
      )
    RETURNING
        job_id, run_id, source_system,
        tenant_id, source_event_id, processing_stage
)
INSERT INTO dq_outbox (
    idempotency_key, event_type,
    event_reference, created_at
)
SELECT
    'DLQ:' || job_id::text,
    'RETRY_EXHAUSTED',
    source_event_id,
    now()
FROM exhausted
ON CONFLICT (idempotency_key) DO NOTHING
RETURNING outbox_id, event_reference;
```

Một `DLQ_EXHAUSTED` cần ghi **last_reason, retry history, owner, DLQ reason, payload ref và replay eligibility** ở cùng transaction/state history. DDL và ví dụ SQL là các mảnh minh họa; production cần ràng buộc giữa `dq_retry_jobs`, `dq_event_state`, `dq_route_history` và `dq_outbox` trong một transaction, cùng quy trình xử lý job `LEASED` có lease bị null/cấu hình sai.

**Không để DLQ tự tái đẩy về retry ngay.** Redrive cần có lệnh được xác thực, xác định issue đã khắc phục, giới hạn tốc độ, tăng `replay_version` và giữ liên kết với dead-letter trước đó.

## 9. Java 17: bộ định tuyến rõ trạng thái và từ chối conflict

Ví dụ Java dưới đây dùng chính dataset 14 receipts, **không cần broker/database**. Nó tập trung vào lớp **quyết định thuần (pure routing)**: đọc expected events, nhóm receipt theo event ID, phát hiện redelivery có cùng payload, nhận diện cùng ID nhưng payload khác, và trả một quyết định cho mỗi expected event.

Giả định của code:

- Mọi receipt đã có **envelope parse được** với `receiptId, eventId, payloadSignature, reasonCode`.
- `eventId` duy nhất trong phạm vi **một tenant, source, event version và run**; code demo đã lọc phạm vi ấy.
- `payloadSignature` và `reasonCode` đã được evaluator đáng tin xác minh; chúng **không phải nhãn do upstream tự khai để tự bypass**.
- Missing-event decisions đến từ manifest, không phải message giả.
- Mọi source event mới ngoài manifest bị đánh dấu **unexpected** ở preflight; code demo từ chối để không làm chúng biến mất.

### 9.1. Bộ định tuyến hoàn chỉnh

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeSet;

public final class InvalidEventRouter {
    public enum Route {
        ACCEPTED,
        QUARANTINED,
        RETRY_SCHEDULED,
        REVIEW_PENDING,
        MISSING_EXPECTED
    }

    public record Receipt(
        String receiptId,
        String eventId,
        String payloadSignature,
        String detectedReason
    ) {}

    public record Decision(
        String eventId,
        String representativeReceiptId,
        int receiptCount,
        Route route,
        String reasonCode,
        String accessClass
    ) {}

    public record Summary(
        int expectedEvents,
        int receivedLogicalEvents,
        int physicalReceipts,
        int duplicateReceiptSurplus,
        long accepted,
        long quarantined,
        long retryScheduled,
        long reviewPending,
        long missingExpected
    ) {}

    private static boolean present(String s) {
        return s != null && !s.isBlank();
    }

    private static Route classify(String reason) {
        return switch (reason) {
            case "OK" -> Route.ACCEPTED;
            case "UNSUPPORTED_SCHEMA",
                 "MISSING_CUSTOMER_ID",
                 "NEGATIVE_SALE_AMOUNT",
                 "SENSITIVE_PAYLOAD_UNAPPROVED" ->
                Route.QUARANTINED;
            case "PRODUCT_REFERENCE_PENDING",
                 "LEDGER_UNAVAILABLE_503",
                 "SINK_TIMEOUT" ->
                Route.RETRY_SCHEDULED;
            case "LEDGER_AMOUNT_DISPUTED" ->
                Route.REVIEW_PENDING;
            default -> Route.QUARANTINED; // fail closed
        };
    }

    public static List<Decision> route(
        List<String> expectedEventIds,
        List<Receipt> receipts
    ) {
        Objects.requireNonNull(expectedEventIds);
        Objects.requireNonNull(receipts);
        if (expectedEventIds.isEmpty()) {
            throw new IllegalArgumentException(
                "Expected manifest empty, cannot certify");
        }

        Set<String> expected = new TreeSet<>();
        for (String eventId : expectedEventIds) {
            if (!present(eventId) || !expected.add(eventId)) {
                throw new IllegalArgumentException(
                    "Duplicate or missing expected event ID");
            }
        }

        Set<String> seenReceipts = new HashSet<>();
        Map<String, List<Receipt>> grouped = new HashMap<>();
        for (Receipt receipt : receipts) {
            Objects.requireNonNull(receipt);
            if (!present(receipt.receiptId())
                    || !present(receipt.eventId())
                    || !present(receipt.payloadSignature())
                    || !present(receipt.detectedReason())) {
                throw new IllegalArgumentException(
                    "Malformed envelope: route to receipt quarantine");
            }
            if (!seenReceipts.add(receipt.receiptId())) {
                throw new IllegalArgumentException(
                    "Duplicate technical receipt ID");
            }
            if (!expected.contains(receipt.eventId())) {
                throw new IllegalArgumentException(
                    "UNEXPECTED_RECEIVED_EVENT: "
                    + receipt.eventId());
            }
            grouped.computeIfAbsent(
                receipt.eventId(), id -> new ArrayList<>())
                .add(receipt);
        }

        List<Decision> output = new ArrayList<>();
        for (String eventId : expected) {
            List<Receipt> group = grouped.get(eventId);
            if (group == null) {
                output.add(new Decision(
                    eventId, null, 0,
                    Route.MISSING_EXPECTED,
                    "NOT_RECEIVED", "NORMAL"));
                continue;
            }

            Receipt sample = group.get(0);
            boolean conflict = group.stream().anyMatch(r ->
                !sample.payloadSignature().equals(
                    r.payloadSignature())
                || !sample.detectedReason().equals(
                    r.detectedReason()));

            // Representative dùng cho trace; không chọn bản "đúng".
            String representative = group.stream()
                .map(Receipt::receiptId)
                .min(Comparator.naturalOrder())
                .orElseThrow();

            if (conflict) {
                output.add(new Decision(
                    eventId, representative, group.size(),
                    Route.QUARANTINED,
                    "CONFLICTING_DELIVERY",
                    "RESTRICTED"));
                continue;
            }

            Route destination = classify(sample.detectedReason());
            String accessClass =
                "SENSITIVE_PAYLOAD_UNAPPROVED".equals(
                    sample.detectedReason())
                || (destination == Route.QUARANTINED
                    && !List.of(
                        "UNSUPPORTED_SCHEMA",
                        "MISSING_CUSTOMER_ID",
                        "NEGATIVE_SALE_AMOUNT"
                    ).contains(sample.detectedReason()))
                ? "RESTRICTED" : "NORMAL";
            output.add(new Decision(
                eventId, representative, group.size(),
                destination,
                sample.detectedReason(), accessClass));
        }
        return List.copyOf(output);
    }

    public static Summary summarize(
        List<Decision> decisions, int physicalReceipts
    ) {
        long received = decisions.stream().filter(
            d -> d.route() != Route.MISSING_EXPECTED).count();
        if (physicalReceipts < received) {
            throw new IllegalArgumentException("Inconsistent receipt count");
        }
        return new Summary(
            decisions.size(), Math.toIntExact(received),
            physicalReceipts,
            physicalReceipts - Math.toIntExact(received),
            decisions.stream().filter(
                d -> d.route() == Route.ACCEPTED).count(),
            decisions.stream().filter(
                d -> d.route() == Route.QUARANTINED).count(),
            decisions.stream().filter(
                d -> d.route() == Route.RETRY_SCHEDULED).count(),
            decisions.stream().filter(
                d -> d.route() == Route.REVIEW_PENDING).count(),
            decisions.stream().filter(
                d -> d.route() == Route.MISSING_EXPECTED).count()
        );
    }
}
```

### 9.2. Chạy lại đúng bộ dữ liệu và đối chiếu PostgreSQL

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

class InvalidEventRoutingDemo {
    static InvalidEventRouter.Receipt item(
        String receipt, String event,
        String signature, String reason
    ) {
        return new InvalidEventRouter.Receipt(
            receipt, event, signature, reason);
    }

    public static void main(String[] args) {
        List<String> expected = new ArrayList<>();
        for (int n = 1; n <= 13; n++) {
            expected.add(String.format(Locale.ROOT, "e%02d", n));
        }

        List<InvalidEventRouter.Receipt> receipts = List.of(
            item("r01","e01","sig01","OK"),
            item("r02","e02","sig02","OK"),
            item("r03","e03","sig03","OK"),
            item("r04","e04","sig04","UNSUPPORTED_SCHEMA"),
            item("r05","e05","sig05","MISSING_CUSTOMER_ID"),
            item("r06","e06","sig06","NEGATIVE_SALE_AMOUNT"),
            item("r07","e07","sig07","PRODUCT_REFERENCE_PENDING"),
            item("r08","e08","sig08","LEDGER_UNAVAILABLE_503"),
            item("r09","e09","sig09","SINK_TIMEOUT"),
            item("r10","e10","sig10","LEDGER_AMOUNT_DISPUTED"),
            item("r11","e11","sig11","SENSITIVE_PAYLOAD_UNAPPROVED"),
            item("r12","e12","sig12","OK"),
            item("r13","e01","sig01","OK"),
            item("r14","e07","sig07","PRODUCT_REFERENCE_PENDING")
        );

        List<InvalidEventRouter.Decision> decisions =
            InvalidEventRouter.route(expected, receipts);
        decisions.forEach(System.out::println);

        var summary = InvalidEventRouter.summarize(
            decisions, receipts.size());
        System.out.println(summary);
        // expectedEvents=13, receivedLogicalEvents=12
        // physicalReceipts=14, duplicateReceiptSurplus=2
        // accepted=4, quarantined=4, retryScheduled=3
        // reviewPending=1, missingExpected=1
    }
}
```

### 9.3. Java không tự thực hiện database transaction

`InvalidEventRouter.route` chỉ tính **quyết định logic**, không có quyền ACK message hoặc ghi raw. Trong production:

- Lưu receipt và kiểm tra idempotency ở **transactional boundary**.
- Đối chiếu expected manifest và event versions tại đúng cutoff.
- Ghi state, evidence, retry job/quarantine case và outbox bằng transaction bền vững.
- Gắn `run_id, policy_version, rule_version, source_event_version` với quyết định.
- Route ngoài catalog (unknown reason) sang cách ly có cảnh báo, không tự chấp nhận.
- Với event ID không parse được hoặc ngoài manifest, cần luồng **receipt-level quarantine/manifest reconciliation** trước khi chấm logical event; exception Java chỉ minh họa fail-fast tại lớp domain.
- Với conflict, lưu **mọi receipt**, không coi representative min là bản đúng.

Trong code, so `payloadSignature` là phép rút gọn theo dữ liệu mô phỏng; production cần **canonical payload comparison phù hợp version**, phạm vi tenant/source và sự bảo đảm về digest để không ghép nhầm.

### 9.4. Tính lịch retry thuần trong Java

Ví dụ cách tính backoff có giới hạn. `jitterUnit` là một số ngẫu nhiên trong `[0,1]` được caller cấp và ghi vào attempt history để có thể tái hiện. Code **không tạo scheduled tasks**, chỉ tính số giây.

```java
public final class RetryBackoff {
    private RetryBackoff() {}

    public static long delaySeconds(
        int retryClaimNumber,
        long baseSeconds,
        long capSeconds,
        double jitterUnit
    ) {
        if (retryClaimNumber < 1 || baseSeconds < 1
                || capSeconds < baseSeconds
                || !Double.isFinite(jitterUnit)
                || jitterUnit < 0.0 || jitterUnit > 1.0) {
            throw new IllegalArgumentException("Bad retry policy");
        }
        long delay = baseSeconds;
        for (int k = 1; k < retryClaimNumber; k++) {
            delay = delay >= capSeconds / 2
                ? capSeconds : delay * 2;
        }
        long jitter = Math.round(delay * 0.2 * jitterUnit);
        return Math.min(capSeconds, delay + jitter);
    }

    public static void main(String[] args) {
        for (int attempt = 1; attempt <= 4; attempt++) {
            System.out.println(
                delaySeconds(attempt, 20, 300, 0.0));
        }
        // 20, 40, 80, 160
    }
}
```

**Cẩn trọng:** nếu `capSeconds` cực lớn, phép nhân `delay * 2` cần tránh overflow; kiểm tra như trên dùng `delay >= capSeconds/2` nhưng vẫn cần test boundary khi cấu hình thay đổi. Trong production nên kiểm tra `baseSeconds, capSeconds` là số hợp lệ có giới hạn, áp deadline/`Retry-After` và lưu `next_attempt_at` từ đồng hồ đáng tin. Jitter của các lần retry không phải một nguồn bằng chứng DQ về payload.

### 9.5. Golden tests

| Test | Kết quả mong đợi |
|---|---|
| Shuffle 14 receipts. | 13 decisions theo event ID và route không đổi. |
| Thêm receipt `r15` cùng e01/sig01/OK. | 15 receipts, vẫn 12 logical events; dư 3 receipts. |
| Thay `r13` thành e01/sig99/OK. | e01 **QUARANTINED/CONFLICTING_DELIVERY**, không chọn một bản. |
| Đổi reason e09 thành `UNKNOWN_ERROR_CODE`. | **QUARANTINED** theo fail closed, không ACCEPTED. |
| Đổi reason e07 từ `PRODUCT_REFERENCE_PENDING` sang `PRODUCT_ID_INVALID_CONFIRMED`. | Quarantine/reclassify, không retry mãi. |
| Xóa `r11` và vẫn giữ e11 trong manifest. | e11 chuyển `MISSING_EXPECTED`; cần presence incident, không tự xóa expected. |
| Bổ sung e13 vào receipts với `OK`. | 13 received logical events, missing giảm về 0. |
| Thêm event `e99` chưa có trong manifest. | Preflight reject, báo unexpected event; không bỏ qua âm thầm. |
| Sử dụng receiptId trùng cho hai payload. | Reject technical receipt ID collision. |
| RetryBackoff với attempts 1–4, base 20, cap 300, jitter 0. | 20, 40, 80, 160 giây. |
| Dịch vụ downstream đã commit nhưng HTTP timeout. | Replay với **cùng idempotency key** không tạo tác động nghiệp vụ thứ hai. |

**Không chạy code Java bằng cách “thử ngẫu nhiên” trên production.** Các ví dụ là chương trình độc lập để người học biên dịch trong môi trường thực hành; worker chỉ viết bài theo STEP 4, không thực hiện vòng QA chuyên môn ở bước này.

## 10. Thiết kế quarantine có thể sửa, truy vết và không làm rò dữ liệu

Một vùng cách ly có ích cần trả lời các câu hỏi: *Bản ghi lỗi nào? Tại sao bị cách ly? Nguồn gốc và phiên bản nào? Đã ảnh hưởng consumer nào? Ai được quyền xem? Điều kiện nào cho phép reprocess?*

### 10.1. Metadata tối thiểu cho một quarantine case

```text
case_id / run_id / batch_id / source_system / tenant_id
receipt_id / source_event_id / source_event_version
event_time / ingested_at / evaluated_at / knowledge_cutoff
raw_object_ref / payload_digest / schema_id
rule_id / rule_version / routing_policy_version
detected_reason / data_contract_outcome / security_class
first_detected_at / last_seen_at / case_status
source_snapshot_id / reference_snapshot_id
evidence_ref / correlation_id / trace_id
owner_team / severity / next_review_at / escalation_policy
correction_ref / approved_by / approval_scope / approval_expiry
replay_request_id / replay_parent_run / resolved_at
```

**Đừng giả vờ có `source_event_id` khi parser hoàn toàn không đọc được envelope.** Cách ly bằng `receipt_id`, transport offset/partition, raw reference và parser error; sau khi parser được sửa mới tạo/link logical identity thông qua bước phê duyệt. Quarantine không bắt buộc đồng nghĩa “có record ID chuẩn”.

### 10.2. Các trạng thái của quarantine case

| Trạng thái case | Khi nào | Hành động được phép |
|---|---|---|
| `OPEN` | Phát hiện lỗi, lưu raw/evidence và owner. | Triage, phân loại, nhận việc. |
| `INVESTIGATING` | Có người/sự kiện đang xác minh. | Bổ sung evidence, xác định source of truth. |
| `WAITING_SOURCE_CORRECTION` | Cần producer sửa giá trị/contract. | Theo dõi SLA và source release. |
| `READY_FOR_REPLAY` | Correction hoặc parser/rule version đã được phê duyệt. | Dry run, kiểm tra dependencies và phạm vi. |
| `REPLAY_IN_PROGRESS` | Redrive được cấp phép đang chạy. | Theo dõi attempts, idempotency và impact. |
| `RESOLVED` | Bản ghi mới đã đạt điều kiện hoặc có quyết định cuối. | Giữ audit, link kết quả mới. |
| `REJECTED_WITH_REASON` | Chủ sở hữu xác nhận không thể/không nên dùng. | Đóng theo retention/record lifecycle. |

**Không** cho `OPEN → RESOLVED` chỉ vì analyst đã đóng ticket, nếu chưa có chứng cứ sửa hoặc quyết định loại bỏ theo thẩm quyền. Một bản ghi vẫn ở quarantine có thể đã hết thời gian lưu raw theo policy; metadata phải phản ánh `PAYLOAD_EXPIRED` và quy định khả năng replay, không giả bộ raw còn tồn tại.

### 10.3. Ví dụ evidence của `e06`

```json
{
  "case_id": "q-case-e06",
  "run_id": "batch-A",
  "source_system": "POS",
  "tenant_id": "training",
  "source_event_id": "e06",
  "receipt_id": "r06",
  "rule_id": "SALE_AMOUNT_VALIDITY",
  "rule_version": "v1",
  "reason_code": "NEGATIVE_SALE_AMOUNT",
  "outcome": "FAIL",
  "observed_amount": "-20",
  "currency": "VND",
  "event_type": "SALE",
  "contract": "amount >= 0",
  "evidence_ref": "ev-e06-rule-v1",
  "raw_object_ref": "secure-object-e06",
  "access_class": "NORMAL",
  "case_status": "OPEN",
  "correction_ref": null
}
```

Đây là **dữ liệu đào tạo giả**, không phải schema bắt buộc. Việc record amount âm **chứng minh rule validity FAIL**, nhưng chưa đủ chứng minh **nguyên nhân gốc** là producer sai dấu, nhầm loại giao dịch hay lịch sử correction. Không tự `ABS(-20)=20` hoặc đổi event type từ SALE thành REFUND để đạt rule khi chưa có nguồn có thẩm quyền.

### 10.4. Security quarantine phải có ranh giới riêng

Trường hợp `e11`:

- Không copy payload nhạy cảm vào queue retry chung, screenshot dashboard, log stack trace hay email hỗ trợ.
- Lưu raw trong kho **mã hóa**, có quyền theo tenant/role và audit access; chỉ hiện safe metadata trong ticket.
- Dùng `reason_code=SENSITIVE_PAYLOAD_UNAPPROVED`, event ID hoặc token truy vết **không chứa PII**, nguồn và severity.
- Có thời hạn giữ, deletion workflow, legal hold và retention policy theo quy định nội bộ áp dụng.
- Phải có **security owner** hoặc người có thẩm quyền đồng ý trước khi mở raw, sao chép, sửa routing hoặc redrive.
- Sau khi sửa producer/sink policy, chấm lại bằng schema/security controls đã phê duyệt; không chuyển mọi dữ liệu từ restricted quarantine sang ordinary quarantine.

Một đường DLQ chung **không tự an toàn** chỉ vì tên gọi “dead-letter”. DLQ cũng là nơi chứa dữ liệu thật; retention, ACL, encryption và payload limits phải được đánh giá như các kho dữ liệu khác.

### 10.5. Dữ liệu không đáng tin là dữ liệu đầu vào, không phải lệnh điều khiển

Raw message, `reason_detail`, ticket comment và log text có thể chứa HTML, JSON bất thường, shell-like text hoặc chuỗi do upstream tạo. Khi hiển thị hoặc replay:

- Không thực thi script/URL/command từ payload hoặc reason detail.
- Không dùng tên file, object key hay tenant ID chưa kiểm tra để ghép đường dẫn lưu trữ trực tiếp.
- Kiểm tra kích thước, content type, encoding, schema version và limits để tránh payload quá lớn làm nghẽn worker.
- Sanitize/escape khi render UI, nhưng giữ **raw original** có phân quyền phục vụ forensic.
- Giữ việc **chấp nhận dữ liệu** khác với việc **tin mọi chỉ dẫn trong dữ liệu**.

## 11. Redrive/replay sau khắc phục: không chỉ “đẩy lại message”

Một bản ghi được sửa có thể ảnh hưởng đến nhiều downstream consumers và các kết quả DQ cũ. Quy trình replay phải kiểm soát **phạm vi, version, thứ tự và tác động nghiệp vụ**.

### 11.1. Checklist trước redrive

1. **Vì sao lỗi xảy ra?** Phân biệt data defect, dependency outage, schema mismatch, policy/taxonomy đổi, source correction hoặc race về thời gian.
2. **Bằng chứng đã đủ chưa?** Source document, approved mapping, correction event, parser release hoặc review decision?
3. **Replay cụ thể những gì?** `case_id`, event/version, batch, partition, thời gian hiệu lực và tenant; không chọn toàn DLQ theo nút bấm vô điều kiện.
4. **Khóa idempotency nào?** Định nghĩa operations sẽ chạy lại và cách tránh tác động gấp đôi tới ledger/payment hoặc table upsert.
5. **Dependencies sẵn sàng?** Source reference đã đến đúng knowledge cutoff, catalog và ledger snapshot đã được chốt?
6. **Chạy dry run/canary được không?** Thử ít bản ghi, so diff trước–sau, theo dõi fanout và outcomes.
7. **Ai được duyệt?** Owner, reviewer/security khi cần, scope và expiry.
8. **Lịch sử sẽ giữ thế nào?** Gắn `replay_request_id`, `replay_parent_run`, rule/policy version và output mới.
9. **Downstream ảnh hưởng ra sao?** Cần backfill, upsert có version, rollback hay correction/retraction?
10. **Nếu replay vẫn lỗi?** Tái cách ly/đặt lịch theo budget **mới đã duyệt**, không tự tạo vòng vô hạn.

### 11.2. Một kịch bản: sửa `e06` và chạy lại

Ban đầu:

```text
Run A / e06 / SALE / amount=-20
  -> validity FAIL
  -> QUARANTINED / q-case-e06
```

Sau đó business xác minh source đã dùng sai dấu trong bản điều chỉnh, producer phát **correction version 2** với amount hợp lệ và chứng từ xác nhận. Tạo:

```text
Source correction: e06 / version=2 / amount=20
Approval: correction-reviewed / evidence-ref=...
Run B / replay_parent_run=A
  -> parse + schema validation
  -> validity/referential/consistency checks
  -> ACCEPTED (nếu tất cả gates đạt)
  -> outbox canonical correction/upsert
```

**Không tự thay raw version 1**. Bản cũ vẫn có quyết định FAIL và evidence; bản mới có định danh/version/cutoff phù hợp. Nếu event version 2 thay thế một giao dịch đã được publish trước đó, downstream cần **correction semantics** (update/retract) được contract định nghĩa, không tự phát thành một giao dịch mới làm doanh số tăng gấp đôi.

### 11.3. Reproduce khác re-evaluate

**Reproduce** là chạy lại đúng snapshot, bytes/version của raw, parser, rule policy, reference snapshot, cutoff, retry/error routing config và kết quả known-at-time để tái hiện quyết định ban đầu.

**Re-evaluate** là đánh giá lại khi nguồn sửa, reference data tới muộn hoặc policy đổi. Re-evaluate có thể hợp pháp chuyển từ `RETRY_SCHEDULED`/`QUARANTINED` sang `ACCEPTED` trong **run mới**. Cần lưu before/after, approvals và consumer impact; không xóa history vì dashboard có thể trông sạch hơn.

### 11.4. Tránh replay “bẩn” gây dữ liệu trùng

Một đơn `e09` gửi đến sink có timeout; API đã ghi thành công nhưng response bị rớt. Nếu worker dùng khóa mới ở mỗi retry, sink có thể ghi hai dòng thanh toán. Phải dùng **stable operation key** như:

```text
(tenant, source_system, event_id, source_event_version,
 destination, business_operation)
```

và kiểm tra sink hỗ trợ idempotency thế nào. Nếu sink **không hỗ trợ idempotent request**, cần thiết kế đối soát/dedupe transactional ở phía consumer hoặc một ledger operation registry. Không dùng `receipt_id` của mỗi lần vận chuyển làm idempotency key vì receipt khác nhau cho cùng event.

## 12. Metric vận hành: nhìn đúng grain và mẫu số

Chỉ số quarantine/DLQ có ít nhất bốn grain: **physical receipts**, **logical events**, **retry attempts** và **expected population**. Một dashboard trộn các grain sẽ báo sai mức lỗi.

### 12.1. Initial routing cohort

Bộ ví dụ ở mục 5:

| Metric | Tử số | Mẫu số | Kết quả |
|---|---:|---:|---:|
| Source/event presence | 12 received logical events | 13 expected logical events | **92,31%** |
| Receipt redelivery surplus | 2 duplicate physical receipts | 14 raw receipts | **14,29%** |
| Initial accepted share | 4 accepted | 12 routed logical events | **33,33%** |
| Initial quarantine share | 4 quarantined | 12 routed logical events | **33,33%** |
| Initial retry-scheduled share | 3 retryable | 12 routed logical events | **25,00%** |
| Initial review share | 1 pending manual | 12 routed logical events | **8,33%** |
| Missing expected share | 1 missing | 13 expected logical events | **7,69%** |

Với 12 events có route, tổng 4+4+3+1=12. `e13` không thuộc bốn loại route của message **đã nhận**. Cách phân hoạch này không bao gồm trạng thái **in-flight**, vì ta đang xét snapshot sau lần định tuyến đầu tiên đã commit.

### 12.2. Một cohort retry ở thời điểm sau

Giả sử chỉ xét ba sự kiện được đưa vào retry ban đầu:

| Event | Lần retry queue đã claim | Kết quả cuối |
|---|---:|---|
| e07 | 1 | **RECOVERED/ACCEPTED** |
| e08 | 2 | **RECOVERED/ACCEPTED** |
| e09 | 4 | **DLQ_EXHAUSTED** |
| **Tổng** | **7 claims** | **2 recovered / 1 exhausted** |

Các chỉ số **theo event**, không theo attempt:

\[
\mathrm{RetryRecoveryRate}
=\frac{2\text{ recovered events}}{3\text{ retry-eligible events}}
=66{,}67\%.
\]

\[
\mathrm{RetryExhaustionRate}
=\frac{1}{3}=33{,}33\%.
\]

Nếu lấy `2/7≈28,57%` thì đó là **tỷ lệ successes trên 7 retry claims**, không phải tỷ lệ sự kiện phục hồi. Việc e08 cần hai lần retry hay e09 tốn bốn attempts cần đo riêng về **chi phí, độ trễ và độ ổn định phụ thuộc**.

Sau cohort này, nếu mọi nhóm khác giữ nguyên, current status trên **12 received logical events** là:

```text
6 ACCEPTED           (e01,e02,e03,e07,e08,e12)
4 QUARANTINED        (e04,e05,e06,e11)
1 REVIEW_PENDING     (e10)
1 DLQ_EXHAUSTED      (e09)
0 RETRY_SCHEDULED
```

`e13` vẫn missing theo manifest. Đây là **current disposition sau retry**, **không** được gộp với bảng initial routing rồi tính tổng 6+4+1+1+4+4+3+1 như thể có 24 events. Snapshot/version/cutoff phải tách biệt.

### 12.3. Metrics nên có trong hệ thống thật

| Metric | Grain/mẫu số | Diễn giải |
|---|---|---|
| `expected_event_presence` | Received logical events / expected manifest events | Data completeness/timeliness của source. |
| `initial_route_rate_by_reason` | Events của reason / all initially routed events | Phân loại công việc đầu vào. |
| `quarantine_open_count` | Cases còn mở, tách access class/owner | Backlog, không phải tỷ lệ lỗi duy nhất. |
| `quarantine_age_p95` | Tuổi của open cases | Có vượt SLA giải quyết không? |
| `retry_job_ready_depth` | Jobs READY theo source/stage | Queue backlog và khả năng worker. |
| `retry_oldest_due_age` | Tuổi job quá hạn xử lý | Phát hiện scheduler chậm/nghẽn. |
| `retry_claim_count` | Attempts/claims, không phải events | Tải và hiệu quả retry. |
| `retry_recovery_event_rate` | Recovered events / retry-eligible events cùng cohort | Chất lượng cơ chế phục hồi. |
| `retry_exhaustion_event_rate` | DLQ exhausted events / retry-eligible events cùng cohort | Mức thất bại lâu dài của tự động hóa. |
| `dlq_depth_and_age` | DLQ items theo owner và thời gian | Rủi ro tồn đọng; DLQ không tự là data defect. |
| `review_pending_age` | Review cases và SLA | Bottleneck do chờ người/nguồn. |
| `redrive_success_rate` | Redrive được duyệt thành công / redrive attempts hợp lệ | Hiệu quả remediation; giữ replay version. |
| `post_replay_regression_count` | Events từng sửa nhưng vẫn FAIL cùng rule | Phát hiện sửa chưa triệt để. |
| `evidence_completeness` | Cases có reason/evidence hợp lệ / cases cần evidence | Khả năng điều tra/kiểm toán. |
| `source_coverage_pct` | Đánh giá từ manifest trước routing | Tránh “0 lỗi” vì nguồn không gửi dữ liệu. |

### 12.4. Bốn cảnh báo khác nhau dù cùng nhìn như “pipeline lỗi”

1. **Quarantine rate tăng**, nhất là sau schema change: nghi data contract/parser regression.
2. **Retry backlog tăng nhưng input validity vẫn ổn**: nghi dependency outage, rate limit hoặc queue worker thiếu capacity.
3. **DLQ exhaustion tăng sau outage dài**: policy deadline/attempt có thể quá ngắn hoặc service chưa phục hồi; redrive theo cohort sau khi root cause được giải quyết.
4. **Missing expected tăng nhưng quarantine/retry đều giảm**: nguồn có thể **không gửi data**, không phải pipeline sạch hơn.

Các cảnh báo này cần phân tích theo **source, tenant, event type, schema version, partition, error class, processing stage và time window**. Một tỷ lệ quarantine cao của kênh mới có thể do schema migration; một spike retry trên tất cả nguồn có thể do sink chung.

### 12.5. Quality gate kết hợp mức nghiêm trọng và độ bao phủ

Một chính sách minh họa:

- **HOLD/BLOCK affected partition** nếu phát hiện vi phạm security, dữ liệu tài chính critical FAIL hoặc cùng event ID có payload conflict chưa giải quyết.
- **Không CERTIFY batch** nếu manifest/source completeness dưới SLA hoặc các rule trọng yếu còn `NOT_EVALUATED`.
- **Cho phép dữ liệu hợp lệ đi tiếp** khi policy chấp nhận xử lý theo từng event và bảo đảm các sự kiện chưa đạt vẫn nằm trong quarantine/retry/review có provenance.
- **Quarantine không bị xóa vì TTL không kiểm soát**; retention và tiêu hủy theo policy, kèm metadata sự kiện đã hết hạn và không thể replay.
- **Không đánh ACCEPTED bởi điểm quality tổng cao** nếu bản ghi cụ thể thất bại critical rule.

Gate cần lưu **lý do từ chối, phạm vi ảnh hưởng và owner**, không chỉ giá trị `BLOCK=true`.

## 13. Runbook vận hành: từ alert đến kết luận có bằng chứng

Khi dashboard báo tăng `retry_depth`, `quarantine_open_count` hoặc `DLQ_EXHAUSTED`, đội vận hành không nên “bấm replay tất cả”. Quy trình cần vừa khôi phục throughput vừa giữ chất lượng, an toàn và khả năng đối soát.

### 13.1. Triage trong các phút đầu

| Câu hỏi | Kiểm tra | Khi nào ưu tiên |
|---|---|---|
| Nguồn có gửi đủ không? | Expected manifest, source batch/offset, watermark và freshness. | Khi số event giảm hoặc thiếu cả partition. |
| Lỗi phát sinh từ một nguồn hay nhiều nguồn? | `source_system`, tenant, schema version, processing stage. | Phân biệt producer bug và shared dependency outage. |
| Có rủi ro lộ dữ liệu không? | Restricted reason codes, unexpected payload field, ACL. | Ưu tiên xử lý bảo mật trước throughput. |
| Có lỗi deterministic không? | `UNSUPPORTED_SCHEMA`, `NEGATIVE_SALE_AMOUNT`, payload conflict. | Ngừng retry vô ích, quarantine và tìm source correction. |
| Có sự cố tạm thời không? | 503/timeout/rate limit, service health, queue lag. | Bật circuit breaker, giãn lịch retry. |
| Có thể phát hành các event PASS độc lập không? | Transaction isolation, consumer contract, quality gates. | Giảm ảnh hưởng mà không bỏ qua dữ liệu lỗi. |
| Có job retry kẹt lease không? | `leased_until`, `lease_version`, worker heartbeat, attempt history. | Crash/timeout hoặc hung worker. |
| DLQ có cần redrive ngay không? | Root cause đã sửa? idempotency? deadline? approval? | Chỉ sau khi chứng minh an toàn. |

**Nguyên tắc điều tra:** giữ một **run/cutoff cố định** khi báo nguyên nhân; dữ liệu đến muộn có thể làm số lượng thay đổi nhưng không được làm biến mất lịch sử incident.

### 13.2. Quy trình nhận việc theo từng route

**Quarantine deterministic:**

1. Kiểm tra reason, rule/contract version và raw reference có thể truy cập đúng quyền.
2. Xem loại lỗi có lặp theo producer release/schema version không.
3. Đối soát nguồn và xác minh liệu rule có đang áp đúng event type/time không.
4. Tạo correction hoặc sửa parser theo change-control; ghi owner.
5. Chạy thử re-evaluate nhỏ, so outcomes và kiểm tra downstream.
6. Replay có version; đóng case bằng bằng chứng hoặc từ chối có lý do.

**Retry transient:**

1. Xác minh dependency, circuit breaker, queue lag, rate limit.
2. Không tăng concurrency quá sức khi shared dependency vẫn down.
3. Theo dõi retry budget/deadline, lease expiration và retry recovery.
4. Khi phục hồi, cho scheduler tiếp tục theo backoff, không đồng loạt flush toàn queue.
5. Nếu exhaustion, giữ DLQ và quyết định redrive theo cohort/version.

**Review ambiguous:**

1. Mở bằng chứng của **cả hai phía** đúng snapshot/currency/valid time.
2. Xác định source of truth và người có thẩm quyền.
3. Ghi quyết định cuối: verified, corrected, rejected hoặc still pending.
4. Không cho reviewer sửa raw vết lịch sử.
5. Theo dõi tuổi review và escalation nếu quá SLA.

**Restricted/security:**

1. Giảm thiểu việc tiếp tục lan truyền payload.
2. Chỉ cho security owner/nhóm được ủy quyền truy cập.
3. Kiểm tra nơi raw đã xuất hiện: topic, log, object store, downstream.
4. Thực hiện remediation/retention theo security policy.
5. Chỉ reprocess khi điều kiện bảo mật được phê duyệt.

### 13.3. Incident postmortem không chỉ đếm số lỗi

Một bản tổng kết cần có:

```text
incident_id / owner / severity / timeline
affected_sources / tenants / event_types / partitions
expected_events / received_events / routed_events
quarantine_count / retry_cohort_count / DLQ_count
critical_rule_fail_count / security_case_count
first_bad_event / last_bad_event / detection_time
source_watermark / processing_cutoff / routing_policy_version
root_cause_evidence / upstream_releases / dependency_events
downstream_consumers_affected / missing_data_window
mitigation / correction / replay_run_id
backfill_verification / recurrence_prevention
```

**Chỉ báo đáng chú ý:** có trường hợp `retry_depth` về 0 vì tất cả job đã chuyển DLQ, **không phải vì hệ thống phục hồi**. Cần đọc đồng thời accepted throughput, DLQ backlog, coverage và thời gian chờ.

## 14. Những anti-pattern khiến xử lý lỗi tạo thêm lỗi

| Anti-pattern | Hậu quả | Thiết kế nên làm |
|---|---|---|
| Retry mọi `FAIL` cùng payload vô hạn. | Bão retry, không sửa được dữ liệu sai. | Chia deterministic/transient/review, giới hạn attempts và deadline. |
| ACK broker trước khi lưu quyết định bền vững. | Crash làm mất message không truy vết. | Commit receipt/route/outbox trước ACK. |
| Ghi accepted đồng thời gửi broker không có outbox. | Crash giữa hai thao tác làm mất hoặc phát trùng. | Transactional outbox + consumer idempotency. |
| Coi broker delivery ID là business event ID. | Redelivery sinh thêm giao dịch. | Identity key theo source/tenant/event/version. |
| Dedupe bằng `DISTINCT` hoặc `MAX(amount)`. | Che event ID conflict và sửa sai ngầm. | Chỉ dedupe retry đã xác minh, giữ conflict quarantined. |
| Retry sau timeout với idempotency key mới. | Sink có thể ghi tác động lần hai. | Key ổn định theo business operation. |
| Không có lease/fencing. | Hai workers ghi trạng thái cạnh tranh. | Claim atomic, `lease_version` và CAS/conditional update. |
| Xem lease là exactly-once của API ngoài. | Worker cũ vẫn có thể hoàn thành side effect. | External idempotency/ledger reconciliation. |
| Không có sweeper cho max attempts. | Job kẹt mãi ở READY/LEASED. | Exhaustion sweeper + owner alert + DLQ outbox. |
| DLQ tự đổ về retry mỗi phút. | Infinite poison-message loop. | Redrive được phê duyệt, có version/budget. |
| Quarantine bằng bảng public chứa raw PII. | Lộ dữ liệu/vi phạm phân quyền. | Secure object references, restricted access và retention. |
| Xóa raw ngay khi rule FAIL. | Không thể sửa, audit hay chứng minh nguyên nhân. | Giữ evidence theo policy, không ghi đè. |
| Thay số âm bằng 0 để qua gate. | Biến dữ liệu sai thành số có vẻ đúng. | Correction từ nguồn có thẩm quyền. |
| Đánh message chưa tới là DLQ. | Tạo DLQ “ảo”, mất cảnh báo source presence thật. | Manifest-based missing monitor. |
| Chỉ báo `COUNT(errors)=0`. | Source mất toàn bộ data vẫn có thể 0 lỗi. | Expected population, batch presence, coverage, timeliness. |
| Cộng raw receipts vào logical event count. | Tỷ lệ lỗi bị retry làm lệch. | Metric đúng grain, dedupe trước route. |
| Báo retry success = successes/attempts khi cần event recovery. | Không phản ánh tỷ lệ event được khôi phục. | Recovery numerator/denominator theo cohort events. |
| Đổi rule rồi ghi đè `FAIL` cũ thành `PASS`. | Mất provenance và mốc quyết định. | New run/version, diff trước–sau. |
| Dùng một queue cho mọi lỗi với ACL giống nhau. | Event nhạy cảm chảy vào nơi không phù hợp. | Security classification và queues/stores phân quyền. |
| Lấy payload/description làm hướng dẫn chạy script. | Rủi ro thực thi nội dung không tin cậy. | Treat as data, escape/validate, sandbox review. |

### 14.1. Phân biệt retry storm với data drift

Đôi khi source thật tăng traffic làm số error receipts tăng nhưng **tỷ lệ lỗi trên logical events** giữ nguyên. Đôi khi số raw receipts tăng do retry storm trong khi logical events không tăng. Hai hiện tượng khác nhau:

- **Traffic growth:** cần đo unique events, throughput, source mix.
- **Transport retry spike:** cần đo `raw_receipts − distinct_verified_events` và ACK/consumer lag.
- **Data quality regression:** cần đo FAIL theo rule trên **population đã chấm**, kèm coverage.
- **Dependency outage:** tăng transient retry/delay, không nhất thiết tăng deterministic data FAIL.

Một biểu đồ raw error count duy nhất không phân biệt được bốn vấn đề, dễ gây remediation sai.

### 14.2. Không dùng tỷ lệ routing làm điểm quality score

Trong ví dụ, initial accepted rate `4/12≈33,33%` chỉ trả lời **bao nhiêu event được accept ngay**. Nó **không** chứng minh `66,67%` dữ liệu bị sai; ba event bị retry có thể đúng hoàn toàn, e10 có thể là adjustment hợp lệ, và e11 là policy/security. Điểm chất lượng cho dataset cần định nghĩa **rule outcomes, applicability, expected denominator, severity, weights và coverage** riêng.

Đối với **batch certification**, một sự kiện SECURITY_QUARANTINE có thể chặn publish dù đa số event accepted; ngược lại các event ACCEPTED riêng lẻ có thể được phép phát hành theo consumer contract trong khi batch tổng vẫn `HOLD`. Không dùng một phần trăm để xóa ranh giới an toàn.

## 15. Bài thực hành

Các bài dùng bộ dữ liệu **14 receipts / 12 logical events đã nhận / 13 expected events** ở mục 5. Mốc quan sát đầu là **sau khi các initial decisions đã commit**, trước khi worker retry hoặc reviewer giải quyết vụ việc. Các mã sự kiện và lỗi là giả định để luyện tập, không phải khuyến nghị vận hành trên dữ liệu sản xuất thật.

### Bài 1 — Chọn route đúng với từng tình huống

1. Phân loại e04, e05, e06, e07, e08, e09, e10, e11 vào các đường `QUARANTINED`, `RETRY_SCHEDULED`, `REVIEW_PENDING` và restricted flow.
2. Với `e07/PRODUCT_REFERENCE_PENDING`, điều kiện nào khiến retry là hợp lý? Khi nào phải đổi sang lỗi referential integrity đã xác định?
3. Với `e09/SINK_TIMEOUT`, vì sao retry có thể tạo duplicate side effect? Nêu một idempotency key phù hợp.
4. Với `e10/LEDGER_AMOUNT_DISPUTED`, có thể tự chọn amount của ledger hoặc amount lớn hơn không?
5. Với e11 có payload nhạy cảm, vì sao không copy raw vào DLQ chung?
6. Với e13 chỉ tồn tại trong manifest, có nên tạo một Kafka message giả rồi đưa vào DLQ không?
7. Nếu một message nhận được nhưng không trích được `event_id`, dùng loại key nào để cách ly?
8. Nếu cùng ID/version có hai payload khác nhau, vì sao `MIN(receipt_id)` không phải bằng chứng chọn bản đúng?

### Bài 2 — Tính đúng theo grain

1. Đếm tổng physical receipts, logical events đã nhận và expected events.
2. Tính số receipt dư do transport redelivery và tỷ lệ dư trên raw receipts.
3. Tính accepted, quarantine, retry-scheduled, review-pending **trên 12 initially routed logical events**.
4. Tính initial routing coverage và missing expected rate **trên 13 expected events**.
5. Có được cộng tất cả các nhóm kể cả e13 rồi chia cho 14 receipts để gọi là tỷ lệ lỗi không?
6. Tại sao `2 duplicate receipts` không đương nhiên là **hai đơn bán hàng trùng**?
7. Giả sử một source gửi 0 bản ghi dù manifest kỳ vọng 100. Nếu dashboard chỉ dựa trên raw FAIL count, kết quả có thể là gì và cần thêm metric nào?

### Bài 3 — Thử biến đổi dataset PostgreSQL

1. Chạy truy vấn `WITH raw_receipts(...)` mục 6.1; đối chiếu đủ 13 hàng và route theo sự kiện.
2. Thay `r14` từ `e07/sig07` thành `e07/sig99`, giữ reason. Kết quả của `e07` là gì, vì sao?
3. Thêm receipt `r15` thuộc `e13` với reason `OK`. Tính lại số receipt, logical events, accepted và missing.
4. Thêm receipt cùng `event_id=e02` nhưng `detected_reason=NEGATIVE_SALE_AMOUNT`. Có được để một reason PASS và một reason FAIL rồi chấm accepted không?
5. Đổi `e11` sang `reason=UNKNOWN_NEW_REASON`. Theo đoạn CASE mặc định, route là gì? Có nên phát hành?
6. Đổi `LEFT JOIN expected→decisions` thành `INNER JOIN`. Sự kiện nào sẽ biến mất và metric coverage nào dễ bị hiểu sai?
7. Nếu thêm `source_system`, `tenant_id` vào dữ liệu, khóa nhóm và join phải thay đổi như thế nào để không gộp event trùng ID giữa hai tenant?

### Bài 4 — Retry policy, lease và idempotency

1. Với `base_delay=20 giây`, `cap=300 giây`, `max_attempts=4`, tính bốn delay không jitter.
2. Nếu HTTP 503 kéo dài tới sau deadline 30 phút, job phải ở trạng thái nào sau khi hết lease/budget?
3. Hai workers A/B cùng claim một job; điều gì giúp giảm khả năng claim trùng và điều gì ngăn worker A ghi state sau khi lease đã được B thay thế?
4. Worker A gọi sink thành công nhưng timeout và crash trước DB commit. Worker B retry sẽ phải dùng **khóa gì**? Tại sao không dùng receipt ID mới?
5. Trong `dq_retry_jobs`, `attempt_count` tăng lúc claim. Nếu worker crash ngay sau claim, điều đó có nghĩa backend đã thực sự gọi API không? Metrics nào phân biệt?
6. Job đã `attempt_count=max_attempts` nhưng `status=READY`; nếu không có sweeper, chuyện gì xảy ra?
7. Vì sao không giữ database transaction mở trong suốt thời gian gọi network?
8. Nếu API trả `Retry-After=120s` mà backoff tính 20s, cần quyết định lịch nào theo policy?

### Bài 5 — Định tuyến theo thời gian và recovery cohort

Giả sử ba retry-eligible events có kết quả sau:

```text
e07: 1 retry claim -> ACCEPTED
e08: 2 retry claims -> ACCEPTED
e09: 4 retry claims -> DLQ_EXHAUSTED
```

1. Tính recovery rate **theo event** và exhaustion rate **theo event**.
2. Tính tổng retry claims và tỷ lệ successes/claims, sau đó giải thích vì sao nó khác event recovery.
3. Đếm current status của 12 events đã nhận **sau retry**, giữ nguyên bốn quarantine và một review.
4. Tại sao không được cộng initial accepted count 4 với current accepted count 6 thành 10 events?
5. Nếu e07 được retry thành công nhưng thay đổi product catalog là sai version, trạng thái ACCEPTED có tự chứng minh referential accuracy không?
6. Nếu e09 bị đẩy vào DLQ vì max attempts, liệu có thể kết luận dữ liệu e09 sai amount không?
7. Nếu toàn bộ retry queue rỗng sau khi chuyển ba jobs sang DLQ, dashboard có được báo sự cố đã phục hồi không?

### Bài 6 — Thiết kế vùng cách ly và bằng chứng

1. Liệt kê ít nhất mười trường metadata của `dq_quarantine_cases`, phân biệt `receipt_id` và `source_event_id`.
2. Thiết kế một case cho e06 với reason `NEGATIVE_SALE_AMOUNT`, policy version, evidence ref và owner.
3. Nếu schema parser không đọc được event ID, phải lấy bằng chứng từ đâu? Có được tạo `event_id='UNKNOWN'` chung cho tất cả không?
4. Với e11, thiết kế khác biệt về access, storage, notification và redrive approval so với e06.
5. Nếu một analyst đóng ticket nhưng correction chưa chạy, có được đánh event là ACCEPTED không?
6. Khi raw quarantine hết hạn theo retention, hệ thống phải ghi điều gì? Có được âm thầm giữ bản sao raw riêng vô hạn không?
7. Nếu evidence có số tài khoản thật, nên hiển thị gì trên dashboard công khai?

### Bài 7 — Redrive và xử lý lỗi mâu thuẫn

1. e06 ban đầu amount = −20 theo SALE, sau correction có version 2 amount = 20. Hãy mô tả các trạng thái và ID/version cần lưu.
2. Nếu e09 đã commit ở sink nhưng response bị mất, replay với operation key mới gây vấn đề gì?
3. Nếu e04 không parse được do producer rollout schema v2 nhưng consumer chỉ hỗ trợ v1, có nên retry liên tục mỗi 5 giây không? Cần những bước thay thế nào?
4. e10 có amount order khác ledger: chứng cứ nào cần đối chiếu trước khi chọn source of truth?
5. Một run mới cho kết quả PASS. Có được xóa `FAIL` của run cũ khỏi audit không?
6. Một reviewer phê duyệt waiver chỉ cho tenant T1/ngày 10/12: nó có áp cho tất cả tenant/ngày sau không?
7. Nếu replay tạo hai output cùng logical event ở downstream, các cơ chế kiểm soát nào bị thiếu?

### Bài 8 — Thiết kế hệ thống và quality gate

Đề xuất một pipeline có các thành phần:

```text
ingress receipt / expected manifest / idempotency registry
rule evaluator / quarantine store / retry scheduler
retry workers / DLQ / review queue / secure evidence
accepted outbox / downstream consumer / observability
```

Trả lời:

1. Chọn **transaction boundary** cho ACK, route decision, retry job và outbox. Nêu tình huống crash giữa DB commit và ACK.
2. Một job retry có lease 2 phút nhưng worker gọi API 3 phút. Điều gì xảy ra nếu B claim lại? Nêu cách tránh ghi state stale và cách bảo vệ external side effect.
3. Các bảng nào cần unique constraints? Giải thích khóa có đủ `source/tenant/event/version/stage`.
4. Nếu score tổng batch đạt 99% nhưng có một security violation, gate nên hành xử thế nào?
5. Nếu manifest báo 1.000 events nhưng chỉ nhận 600, quarantine=0, retry=0, accepted=600, có thể CERTIFY batch không?
6. Nếu source đổi mã sự kiện và parser phân loại tất cả `UNKNOWN_REASON`, tại sao router phải fail closed?
7. Một user yêu cầu “replay toàn bộ DLQ ngay bây giờ”. Những kiểm tra cần có trước khi thực hiện?

### Bài 9 — KPI vận hành và thông báo cho người quản lý

1. Viết một bảng dashboard có **source presence**, **initial route breakdown**, **retry event recovery**, **DLQ backlog**, **quarantine open/age**, **review SLA** và **security critical count**.
2. Nêu mẫu số riêng cho `retry recovery`, `quarantine rate`, `retry claims` và `missing expected rate`.
3. Từ ví dụ e07/e08/e09, đề xuất một thông báo không đánh đồng ba transient errors với ba sai lệch dữ liệu.
4. Giải thích vì sao việc số lượng quarantine giảm nhưng coverage cũng giảm không chứng minh data quality tốt lên.
5. Nêu ít nhất năm metadata cần lưu để **reproduce** quyết định cũ sau khi rule mới được phê duyệt.

## 16. Đáp án và lời giải thực hành

### 16.1. Bài 1 — Routing phải phản ánh nguyên nhân

| Event | Route | Vì sao |
|---|---|---|
| e04 | QUARANTINED | Parser/schema không hỗ trợ; cần source/schema fix hoặc approved evolution. |
| e05 | QUARANTINED | Thiếu customer ID là vi phạm contract hiện hành. |
| e06 | QUARANTINED | SALE amount âm vi phạm validity; không tự ABS. |
| e07 | RETRY_SCHEDULED | Product catalog chưa đến đúng watermark; chờ bounded time. |
| e08 | RETRY_SCHEDULED | Ledger 503 là lỗi dependency tạm thời. |
| e09 | RETRY_SCHEDULED | Destination timeout, cần idempotent side effect. |
| e10 | REVIEW_PENDING | Ledger/order amount conflict chưa xác minh source of truth. |
| e11 | QUARANTINED / RESTRICTED | Payload không được phép lưu/phát ở luồng thông thường. |

`e07` chỉ retry khi policy khẳng định reference đang **chưa hoàn tất nhưng có khả năng đến trong deadline**. Khi catalog đã hoàn tất cùng snapshot mà ID vẫn không có, phân loại lại thành referential integrity FAIL và quarantine. `e09` cần stable operation key chứa tenant/source/event/version/destination/operation; không dùng receipt ID. `e10` cần bằng chứng cả hai phía, hiệu lực thời gian và policy ưu tiên nguồn, không lấy giá trị lớn/nhỏ hoặc mới nhận nhất tùy tiện.

`e11` vào restricted store với ACL và security owner, không copy raw sang shared DLQ. `e13` **không có message**, nên presence monitor phải theo dõi và báo sau SLA. Với envelope không có event ID, dùng **receipt ID + transport metadata/raw ref** làm khóa cách ly tạm; một `event_id='UNKNOWN'` chung có thể gộp nhầm nhiều message. `MIN(receipt_id)` chỉ chọn representative sau khi biết các payload là cùng logical event, không chứng minh một payload xung đột đúng hơn.

### 16.2. Bài 2 — Ba mẫu số

| Đại lượng | Phép tính | Kết quả |
|---|---|---:|
| Raw receipts | Đếm r01–r14 | **14** |
| Logical events đã nhận | Distinct e01–e12 sau kiểm tra identity | **12** |
| Expected events | Manifest e01–e13 | **13** |
| Duplicate receipt surplus | `14−12=2` | **2** |
| Duplicate receipt surplus rate | `2/14` | **14,29%** |
| Initially accepted | `4/12` | **33,33%** |
| Initially quarantined | `4/12` | **33,33%** |
| Initially retry scheduled | `3/12` | **25%** |
| Initially review pending | `1/12` | **8,33%** |
| Initial routing coverage | `12/13` | **92,31%** |
| Missing expected rate | `1/13` | **7,69%** |

Không cộng missing expected vào route của 12 messages rồi chia cho 14 receipts; đó là **trộn grain**. Hai physical redeliveries là **hai lần nhận dư của các event đã xác minh**, không phải hai doanh số trùng. Với manifest kỳ vọng 100 nhưng nhận 0, `COUNT(raw failures)=0` hoàn toàn có thể xảy ra do **không có data để kiểm tra**; presence coverage `0/100=0%` và source timeliness phải báo cảnh báo, không tự công bố 100% quality.

### 16.3. Bài 3 — Đối chiếu PostgreSQL

Truy vấn nguyên bản trả **13 dòng** theo e01–e13. Nếu `r14` đổi thành e07/sig99, nhóm e07 có hai payload signatures: `payload_variants=2`, `route=QUARANTINED`, `reason=CONFLICTING_DELIVERY`. Tại snapshot đó: ACCEPTED **4**, QUARANTINED **5**, RETRY **2**, REVIEW **1**, MISSING **1**; **12** events vẫn đã nhận.

Thêm `r15/e13/sig13/OK` làm **15 receipts**, **13 logical events đã nhận**, **5 ACCEPTED**, **4 QUARANTINED**, **3 RETRY**, **1 REVIEW**, **0 MISSING_EXPECTED**. Duplicate receipt surplus vẫn là **2** nếu không thêm redelivery khác.

Nếu cùng e02 có một receipt `OK` và một receipt `NEGATIVE_SALE_AMOUNT`, không được chọn outcome PASS tùy tiện; đây là **conflicting delivery/decision**, phải giữ hai bằng chứng và xác minh source event version. Nếu e11 có mã lỗi unknown, router mẫu phải **QUARANTINE fail-closed**, kiểm tra an toàn payload trước khi quyết định có thể hiển thị raw; unknown reason không tự là hợp lệ.

Đổi `LEFT JOIN` thành `INNER JOIN` bỏ `e13` ra khỏi kết quả. Nếu tính coverage trên những hàng còn lại, rất dễ báo **12/12=100%** thay vì **12/13≈92,31%**. Khi triển khai nhiều tenant/source, `GROUP BY` và `JOIN` phải có `source_system,tenant_id,event_id,version` đúng phạm vi, không gộp e01 của T1 và T2.

### 16.4. Bài 4 — Retry và lease

Với backoff không jitter: `d1=20s, d2=40s, d3=80s, d4=160s`. Từng retry claim được đếm **riêng** so với initial processing và physical receipts. Khi deadline/max attempts hết và lease không còn hợp lệ, sweeper chuyển job sang `DLQ_EXHAUSTED` có history, không claim tiếp.

`FOR UPDATE SKIP LOCKED` + transaction giúp hai workers không claim cùng một DB row ở cùng thời điểm. `lease_version` như fencing token giúp worker cũ không ghi DB state sau khi lease bị worker mới lấy. Nhưng external API đã gọi có thể vẫn chạy — cần **stable idempotency key** và consumer/server-side protection. Không dùng receipt ID vì transport redelivery sinh ID mới.

`attempt_count` tăng lúc claim nên crash ngay sau claim **không chứng minh đã gọi API**. Muốn phân biệt, lưu riêng `attempt_started_at`, `external_call_started_at`, response/timeout và completion status trong audit. Không giữ DB transaction mở trong khi gọi network vì lock lâu, deadlock/contension và nguy cơ timeout; claim rồi commit, gọi API với timeout, hoàn tất bằng fencing token.

Job `READY` đã đủ attempts sẽ bị loại khỏi claim query và nằm yên nếu không có **sweeper**. Với `Retry-After=120s`, chính sách thường cần chờ **ít nhất 120s** (trừ khi vượt deadline/decision chuyển DLQ), không override sớm bằng 20s chỉ vì phép tính backoff.

### 16.5. Bài 5 — Recovery cohort

\[
\mathrm{RecoveryByEvent}=\frac{2}{3}=66{,}67\%.
\]

\[
\mathrm{ExhaustionByEvent}=\frac{1}{3}=33{,}33\%.
\]

Có **7 retry claims**; `2/7≈28,57%` là tỷ lệ **claim dẫn đến thành công** trong giả định chỉ có một claim success cho mỗi recovered event. Đó là chỉ số theo attempt khác với recovery theo event.

Current statuses trên 12 received events sau retry:

```text
6 ACCEPTED + 4 QUARANTINED
+ 1 REVIEW_PENDING + 1 DLQ_EXHAUSTED = 12
```

Không cộng initial accepted **4** với current accepted **6** vì cùng e01/e02/e03/e12 được đếm lại. `e07` đã ACCEPTED chỉ có ý nghĩa nếu check lại đúng catalog/source version; `e09` DLQ do sink timeout không có nghĩa amount sai. Queue rỗng vì jobs đều chuyển DLQ **không đồng nghĩa outage đã giải quyết**; cần xem accepted throughput, DLQ backlog, coverage và root cause.

### 16.6. Bài 6 — Quarantine an toàn

Metadata tối thiểu có thể gồm `case_id,run_id,batch_id,source,tenant,receipt_id,source_event_id,source_version,reason_code,rule_version,raw_object_ref,evidence_ref,access_class,owner,created_at,status,next_review_at`. `receipt_id` là ID lần nhận; `source_event_id` là identity nghiệp vụ được lấy từ envelope đã parse, có thể null.

Case e06 cần ghi `SALE_AMOUNT_VALIDITY FAIL`, reason `NEGATIVE_SALE_AMOUNT`, raw ref, event/ingest timestamps, policy version, owner và evidence. Nếu thiếu event ID, giữ receipt/transport ID; không sử dụng một ID giả chung rồi dedupe. Với e11, dùng restricted quarantine, hạn chế access, thông báo có metadata an toàn và yêu cầu security approval trước replay.

Ticket được đóng không tự chứng minh dữ liệu đã PASS. Khi raw hết hạn theo retention, ghi trạng thái không thể replay raw hoặc bản retention decision; không giữ bản copy bí mật vô thời hạn ngoài policy. Với PII trong evidence, dashboard công khai chỉ nên có **reason/category/count/opaque evidence reference có kiểm soát**, không hiển thị raw số tài khoản.

### 16.7. Bài 7 — Correction và redrive

Giữ:

```text
Run A / e06 version 1 / amount=-20 / FAIL / QUARANTINED
Correction evidence / reviewer / approved at ...
Run B / e06 version 2 / amount=20 / reevaluation
Run B / ACCEPTED nếu mọi quality gates đạt
Outbox correction/upsert với stable operation key
```

Không dùng cùng receipt ID của lần redelivery làm business operation key mới. Nếu sink đã commit nhưng mất response, replay mù có thể tạo tác động gấp đôi. Với schema v2 unsupported, cần parser/schema registry update hoặc approved transformation, sau đó reprocess; không retry mỗi 5 giây cùng payload như lỗi mạng tạm.

Trường hợp e10 cần so order–ledger tại đúng `as_of/knowledge_cutoff`, currency, tax, refund, valid time, correction version và source of truth. Run mới PASS **không được xóa** run cũ FAIL. Waiver chỉ áp theo tenant, ngày, rule, approval và hạn hiệu lực, không tự mở rộng toàn hệ thống. Duplicate downstream cho cùng logical event thường cho thấy thiếu một hoặc nhiều thành phần: inbox/outbox dedupe, stable operation key, unique constraints, idempotent sink hoặc correction semantics.

### 16.8. Bài 8 — Kiến trúc và gate

Trên một hệ thống broker + database, một phương án đúng là:

1. **Receive** broker message.
2. **Commit** receipt/idempotency + quyết định trạng thái + quarantine/retry/outbox theo một transaction nội bộ.
3. **ACK** broker sau commit. Nếu crash sau commit, redelivery được dedupe và không tạo thêm logical effect.
4. Worker retry claim job ngắn hạn bằng lease; gọi API ngoài transaction; hoàn tất bằng lease version và outbox.
5. Consumer accepted/outbox cũng dùng idempotency key để chống delivery lặp.

Lease 2 phút mà API chạy 3 phút có thể cho B claim lại khi lease A hết. DB cần fencing token/conditional update để ngăn stale state; external API cần idempotency hoặc thiết kế lease/heartbeat/deadline hợp lý. Không tự suy external side effect exactly-once từ DB lock.

Unique constraints cần có cho technical receipt IDs, logical source events/version trong run, final route decisions, một active retry job theo event/stage/policy, attempt IDs, và outbox idempotency keys. Score 99% không xóa được security violation: critical gate có thể **BLOCK** affected scope. Nhận 600/1.000 events nhưng không thấy lỗi nghĩa là **presence 60%**, không đủ để certify toàn batch. Unknown reason fail closed. Redrive DLQ cần root cause fix, scope, owner/security approval, stable idempotency, dry run, replay budget, cutoff và audit.

### 16.9. Bài 9 — Dashboard và thông báo

Một dashboard đúng nên có:

| Nhóm KPI | Ví dụ hiển thị |
|---|---|
| Source coverage | `12/13 expected events received = 92,31%` |
| Initial routing | `4 accepted, 4 quarantine, 3 retry, 1 review` |
| Receipt idempotency | `14 receipts, 2 verified redelivery surplus` |
| Retry recovery | `2/3 retry-eligible events recovered` ở cohort sau |
| DLQ | `1 event exhausted`, tuổi case, owner và stage |
| Quarantine backlog | `4 cases` initial, open age và access class |
| Review SLA | `e10 pending`, age và owner |
| Security | `1 restricted case (e11)`, thông báo không lộ raw |

**Mẫu số:** initial quarantine rate trên **routed logical events**; event recovery trên **retry-eligible logical events** trong cùng cohort; retry claims là tổng **attempts**, không được dùng như event count; missing expected rate trên **expected manifest events**.

Thông báo phù hợp:

> “Tại cutoff của batch A, hệ thống đã tiếp nhận 12/13 sự kiện logic kỳ vọng (92,31%). Bốn sự kiện được chấp nhận ngay, bốn sự kiện cách ly do contract/security policy, ba sự kiện cần retry vì phụ thuộc tạm thời và một sự kiện chờ đối soát. Hai receipt là transport redelivery đã xác minh, không phải hai đơn hàng mới. Ở cohort retry tiếp theo, hai trong ba sự kiện phục hồi, một hết ngân sách và chuyển DLQ. Chưa thể công bố batch đã hoàn toàn đạt chất lượng; cần xử lý e13 còn thiếu, các trường hợp quarantine/review và DLQ theo owner/SLA.”

Quarantine giảm trong khi presence/coverage cũng giảm **có thể là dữ liệu không còn đến để phát hiện lỗi**. Để reproduce, cần lưu ít nhất `run_id,raw_snapshot_ref,source_event_version,expected_manifest_version,routing_policy_version,rule_version,knowledge_cutoff,reference_snapshot_id,attempt_history` và evidence. Khi source/policy sửa, tạo re-evaluation run mới với liên kết lịch sử.

## 17. Checklist trước khi đưa vùng cách ly và hàng đợi xử lý lỗi vào production

### 17.1. Đầu vào, population và định danh

1. **Đúng grain:** phân biệt physical receipt, logical event, evaluation, retry attempt và expected manifest.
2. **Preflight envelope:** source, tenant, event ID/version, schema ID, payload size, timestamp và digest được kiểm tra.
3. **Không mất message chưa parse:** lưu receipt-level raw reference ngay cả khi chưa đọc được event ID.
4. **Dedupe có chứng cứ:** chỉ hợp nhất transport redelivery có cùng identity/version/payload; conflict phải giữ cả hai.
5. **Theo dõi manifest độc lập:** không chỉ quan sát những gì broker gửi; đo source presence, watermark và overdue partitions.
6. **Không gộp tenant/source:** idempotency key, joins và storage ACL phải đúng scope của ID.

### 17.2. Routing và lifecycle

7. **Định nghĩa route theo nguyên nhân:** deterministic FAIL→quarantine, transient→bounded retry, ambiguous→review, security→restricted quarantine.
8. **Không biến NOT_EVALUATED thành PASS hoặc data FAIL:** giữ lý do, cutoff và phụ thuộc chưa sẵn.
9. **Không tự ACCEPT unknown reason:** fail closed, kiểm tra an toàn trước khi mở raw.
10. **State machine có version:** mọi chuyển trạng thái được kiểm soát và ghi audit, không xóa quyết định cũ.
11. **Quarantine có owner và SLA:** case status, evidence, correction và retention rõ.
12. **Review có phê duyệt:** source of truth, phạm vi, thời gian hiệu lực và quyết định cuối có chứng cứ.
13. **DLQ không phải thùng rác:** có backlog monitoring, redrive approval, retention và điều kiện kết thúc tự động.

### 17.3. Retry, outbox và tính bền vững

14. **ACK sau commit bền vững:** receipt/route/retry/outbox không được mất do process crash.
15. **Retry có ngân sách:** max attempts, deadline, exponential backoff, jitter, Retry-After và circuit breaker.
16. **Lease có fencing token:** claim atomic bằng row lock/SKIP LOCKED, stale worker không ghi DB state.
17. **External side effect idempotent:** stable operation key, sink dedupe hoặc reconciliation khi timeout mơ hồ.
18. **Transaction không ôm network:** claim rồi commit, gọi API với timeout, update có conditional version.
19. **Sweeper có DLQ transition:** expired/attempt-exhausted job phải được chuyển trạng thái và cảnh báo.
20. **Outbox/inbox có dedupe:** accepted/replay events không bị mất hoặc nhân logic sau crash.

### 17.4. Bằng chứng, an toàn, khôi phục và quan sát

21. **Bằng chứng đủ để điều tra:** reason code, rule/version, raw ref, nguồn, cutoff, reference snapshot, owner và check timestamp.
22. **Raw không lộ sang dashboard:** encryption, ACL, tenant isolation, restricted quarantine và audit access.
23. **Quản lý retention:** TTL/expiry, legal hold nếu áp dụng, deletion workflow và trạng thái payload đã hết hạn.
24. **Không tự sửa số tiền/ID:** correction từ nguồn/contract, không clamp/cast/COALESCE để làm sạch giả.
25. **Replay có quyền và có scope:** dry run, approval, replay version, stable idempotency và rollback/compensation nếu cần.
26. **Giám sát đúng mẫu số:** raw receipts, events đã nhận, expected events, route cohorts và retry attempts không được trộn.
27. **Theo dõi aging/SLA:** quarantine, DLQ, review và retry backlog theo source/tenant/severity.
28. **Không dùng queue depth đơn lẻ:** kết hợp coverage, accepted throughput, critical FAIL và dependency availability.
29. **Gắn policy version:** retry, parser, routing, data rule, retention và score model có thời gian hiệu lực.
30. **Reproduce/re-evaluate rõ ràng:** giữ lịch sử và liên kết before–after khi đến dữ liệu muộn, sửa nguồn hoặc đổi policy.

### 17.5. Bốn câu hỏi tự kiểm cuối cùng

Trước khi đánh dấu một luồng xử lý lỗi là **sẵn sàng**, người vận hành cần trả lời được:

1. Nếu broker gửi lặp một event sau crash, **sự kiện nghiệp vụ có bị ghi hai lần không?**
2. Nếu không có message nào đến nhưng manifest kỳ vọng dữ liệu, **dashboard có báo thiếu nguồn không?**
3. Nếu một payload chứa dữ liệu nhạy cảm hoặc conflict không giải thích được, **nó có bị ngăn lan truyền và giữ bằng chứng an toàn không?**
4. Nếu một job đã vào DLQ rồi sau đó được replay thành công, **có thể xem cả lịch sử lỗi, nguyên nhân sửa, người phê duyệt và kết quả mới không?**

Nếu bất kỳ câu nào chưa có đáp án kiểm chứng được, không nên chỉ dựa vào tỷ lệ ACCEPTED để tuyên bố toàn bộ pipeline đã an toàn/chất lượng.

**Ghi nhớ:** **Vùng cách ly** bảo vệ downstream khỏi dữ liệu chưa đủ điều kiện và giữ khả năng sửa; **hàng đợi retry** xử lý lỗi tạm thời với ngân sách và idempotency; **DLQ** giữ thất bại đã dừng tự động; **review** cung cấp quyết định có thẩm quyền cho xung đột; **manifest** làm rõ những sự kiện chưa từng đến. Khi xác định đúng grain, lưu evidence có phân quyền, tránh ACK sớm, kiểm soát lease/backoff, đặt quality gate độc lập và đo đủ coverage bằng SQL/Java, hệ thống **DATA_QUALITY** có thể phục hồi dữ liệu lỗi mà không làm mất, nhân đôi hoặc âm thầm hợp thức hóa dữ liệu sai.
