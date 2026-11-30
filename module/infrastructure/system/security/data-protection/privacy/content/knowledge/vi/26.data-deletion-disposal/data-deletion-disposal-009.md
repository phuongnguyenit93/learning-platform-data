# Xóa thất bại và cơ chế retry

## 1. Khi nút “Xóa” hoạt động nhưng dữ liệu vẫn còn

Một nền tảng học trực tuyến nhận yêu cầu xóa dữ liệu cá nhân trong phạm vi được pháp luật cho phép. Dịch vụ hồ sơ đã xóa bản ghi ở database chính, nhưng dịch vụ tìm kiếm bị timeout; data warehouse tạm không phản hồi; nhà cung cấp email chỉ xác nhận đã nhận yêu cầu; một job trong hàng đợi vẫn sẵn sàng phát lại thông tin cũ. Ứng dụng hiển thị thông báo “Đã xóa thành công” vì nhận HTTP 200 từ API nội bộ, trong khi dữ liệu vẫn có thể được xử lý ở các hệ thống khác.

Tình huống đó cho thấy **gửi lệnh xóa**, **thực thi lệnh xóa** và **chứng minh kết quả xóa** là ba bước khác nhau. Khi mạng lỗi, dịch vụ dừng, dữ liệu bị khóa bởi nghĩa vụ lưu giữ hoặc nhà cung cấp không trả kết quả, hệ thống cần biết **lỗi nào có thể thử lại, lỗi nào phải dừng để đánh giá, cách tránh xóa nhầm, cách xử lý những thao tác đã thành công một phần và cách chứng minh nghĩa vụ được thực hiện**.

**Xóa thất bại và cơ chế retry** là chủ đề thuộc chương **Xóa và hủy dữ liệu** của học phần **SECURITY_DATA_PROTECTION_PRIVACY**. Bài tập trung vào khả năng xử lý lỗi trong toàn bộ vòng đời dữ liệu cá nhân: xác định mục đích, giảm số bản sao cần xóa, áp dụng Privacy by Design, phối hợp quyền của chủ thể, hợp đồng nhà cung cấp, thời hạn lưu giữ, đánh giá tác động và chứng cứ thực thi.

> **Nguyên tắc cốt lõi:** Retry không phải cứ gọi DELETE nhiều lần cho tới khi API trả 200. Một hệ thống đáng tin cậy phải **giữ đúng phạm vi và điều kiện xóa, tránh tác dụng phụ của lệnh lặp, phát hiện trạng thái không chắc chắn, kiểm tra những bản sao liên quan và có quy trình xử lý khi không thể tự động khắc phục**.

### Kết quả học tập

Sau bài, người học có thể:

1. Phân biệt các trạng thái **requested, accepted, executing, partially completed, verified, blocked, failed và unknown**.
2. Nhận diện **lỗi tạm thời, lỗi vĩnh viễn, lỗi nghiệp vụ/pháp lý, lỗi dữ liệu, lỗi bảo mật và kết quả không xác định**.
3. Thiết kế **idempotent deletion commands**, retry có giới hạn, exponential backoff, jitter và deduplication.
4. Hiểu khác biệt **at-least-once delivery**, xử lý đúng một lần ở mức nghiệp vụ và những giới hạn của “exactly once”.
5. Dùng **outbox, durable queue, DLQ, reconciliation, per-system adapters và bounded workflow**.
6. Tránh lỗi **xóa nhầm tenant, mất điều kiện legal hold, vượt scope hoặc xóa bản ghi bị thay đổi** khi retry.
7. Phối hợp xóa qua **primary DB, replicas, cache, search, object versions, warehouse, logs, queues, AI và processors/subprocessors**.
8. Xử lý **backup, restore, dữ liệu hồi sinh, hạn lưu và ngoại lệ hợp lệ**.
9. Thiết kế **kiểm chứng kết quả**, monitoring, SLA/SLO theo nghĩa vụ thực tế và escalation.
10. Thực hiện kiểm thử lỗi có kiểm soát và diễn tập xử lý sự cố.

**Phạm vi pháp lý:** GDPR và các quy tắc quyền riêng tư được dùng làm ví dụ nguyên tắc. Quyền xóa, trường hợp bắt buộc giữ, việc hạn chế xử lý, thời hạn phản hồi và nghĩa vụ thông báo phải xác định theo **luật hiện hành, vai trò controller/processor, mục đích, loại dữ liệu và hợp đồng cụ thể**. Bài không đặt một số lần retry hay deadline pháp lý chung cho mọi hoạt động.

## 2. Xóa dữ liệu là quy trình có điều kiện, không chỉ một thao tác database

Một quyết định xóa có thể phát sinh từ:

- **Retention expiry:** dữ liệu hết thời hạn/tiêu chí lưu giữ đã duyệt.
- **Yêu cầu của chủ thể dữ liệu:** quyền xóa theo những điều kiện và ngoại lệ pháp lý áp dụng.
- **Account/service closure:** kết thúc quan hệ, nhưng có thể còn những nghĩa vụ giữ nhất định.
- **Hết mục đích xử lý:** một dữ liệu không còn cần thiết cho tác vụ đã được đánh giá.
- **Thu hồi lựa chọn** trong trường hợp hoạt động dựa trên một sự đồng ý hợp lệ; hậu quả cụ thể tùy luật.
- **Vendor offboarding:** trả lại/xóa dữ liệu khi kết thúc cung cấp dịch vụ theo chỉ dẫn/hợp đồng và ngoại lệ.
- **Khắc phục dữ liệu thu thập/chia sẻ sai:** có thể cần hạn chế, xóa hoặc thực hiện biện pháp phù hợp.
- **Thay kiến trúc:** bỏ bản sao cũ, snapshot/staging clone hoặc dữ liệu dẫn xuất không cần.

Những lý do này **không đồng nhất**. Chẳng hạn, đóng tài khoản có thể cho phép xóa profile hoạt động nhưng **không tự yêu cầu xóa ngay chứng từ đang phải giữ hợp lệ**. Trước khi phát lệnh xóa, phải xác định **điều kiện, thẩm quyền, tập dữ liệu, mục đích, ngoại lệ và hệ thống liên quan**.

### 2.1. Ba câu hỏi về đúng/sai

1. **Có nên xóa không?** Quyết định pháp lý/nghiệp vụ hợp lệ và đang còn hiệu lực?
2. **Đã xóa đúng chưa?** Có xóa đúng dữ liệu, đúng tenant, đúng mục đích, không xóa quá phạm vi?
3. **Đã hoàn tất nghĩa vụ chưa?** Các bản sao và bên nhận liên quan đã được xử lý theo phạm vi cần, có bằng chứng không?

Một DELETE thành công về kỹ thuật chỉ giúp trả lời một phần câu hỏi thứ hai.

## 3. Vòng đời hoàn chỉnh của một tác vụ xóa

~~~mermaid
flowchart TD
    A[Trigger: DSAR/retention/vendor exit] --> B[Verify authority and exact scope]
    B --> C[Evaluate law, purpose and holds]
    C --> D[Create versioned disposition decision]
    D --> E[Discover systems and copy lineage]
    E --> F[Create durable scoped tasks]
    F --> G[Execute via system-specific adapters]
    G --> H[Collect outcomes and evidence]
    H --> I{All applicable obligations verified?}
    I -->|No: transient failure| J[Bounded retry with revalidation]
    J --> G
    I -->|No: unknown/blocked| K[Investigate, contain or escalate]
    K --> L[Repair, valid exception or new decision]
    L --> H
    I -->|Yes| M[Close with minimal evidence]
~~~

### 3.1. Vì sao phải có bước “evaluate” trước “retry”?

Một job xóa có thể nằm trong queue nhiều giờ; trong thời gian đó xuất hiện **legal hold hợp lệ**, điều kiện pháp lý thay đổi, dữ liệu được gắn với một record khác hoặc vendor thay hệ thống. Tự gọi lại một lệnh cũ mà không kiểm tra **phạm vi và điều kiện còn hiệu lực** có thể gây xóa sai.

### 3.2. Vì sao phải có bước “verify”?

Một API trả 202 có thể chỉ đưa yêu cầu vào queue; HTTP 204 có thể chỉ xóa **một dòng**; object storage có thể đặt **delete marker** nhưng còn các phiên bản cũ. Cần biết **adapter đã cam kết outcome nào**, có kiểm chứng bằng truy vấn, listing, test và vendor evidence theo khả năng hợp lệ.

## 4. Định nghĩa “thất bại” theo nghĩa vụ chứ không chỉ HTTP status

| Mức | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Decision failure** | Scope không rõ, không có thẩm quyền | Không được tự xóa; cần review |
| **Dispatch failure** | Không ghi được outbox hoặc gửi command vào bus | Lệnh chưa tới consumer |
| **Execution failure** | DB không truy cập được, object storage timeout | Chưa biết lệnh được thực thi |
| **Partial failure** | DB xóa, search và vendor chưa xử lý | Chưa hoàn tất toàn workflow |
| **Verification failure** | Không đủ quyền quan sát trạng thái hoặc trả kết quả | Không thể xác nhận outcome |
| **Policy conflict** | Legal hold mới ngăn xóa một phần | Có thể phải giữ/hạn chế hợp lệ |
| **Authorization failure** | Token sai scope hoặc tenant | Không được vòng qua quyền để retry |
| **Data mapping failure** | Không tìm đúng external ID của vendor | Nguy cơ xóa nhầm hoặc bỏ sót |
| **Unknown outcome** | Timeout sau khi remote service nhận request | Có thể đã xóa hoặc chưa |
| **Resurrection** | Restore/backfill tái tạo dữ liệu cũ | Outcome trước đó bị vô hiệu hóa vận hành |
| **Evidence failure** | Vendor nói “đã xóa” nhưng thiếu scope/bản sao | Chưa thể chứng minh đủ |
| **Rights communication failure** | UI thông báo đã xóa hết khi còn pending | Chủ thể nhận thông tin sai |

### 4.1. Không phải mọi trạng thái chờ đều là sự cố

Một backup đang nằm trong vòng đời lưu giữ được đánh giá và chịu **kiểm soát không tái sử dụng, không phục hồi sai** có thể có trạng thái hợp lệ riêng. Không nhất thiết cần xóa vật lý mọi byte tức khắc nếu công nghệ, nghĩa vụ và pháp luật quy định khác. Nhưng phải nói đúng trạng thái, giới hạn và điều kiện.

### 4.2. Không phải API NOT_FOUND lúc nào cũng là lỗi

Nếu một record **chưa từng tồn tại ở một adapter**, NOT_FOUND có thể là outcome hợp lệ. Nhưng nếu **ID mapping sai**, NOT_FOUND có thể che việc record thật vẫn còn. Kiểm chứng phải gắn **record/tenant/purpose mapping và dữ liệu nguồn**.

## 5. Các loại lỗi: nên tự retry hay phải dừng?

| Loại lỗi | Ví dụ | Hành động mặc định gợi ý |
| --- | --- | --- |
| **Transient network** | Connection reset, 502/503, timeout ngắn | Retry có giới hạn + backoff/jitter |
| **Throttling** | HTTP 429, rate budget tạm hết | Tôn trọng Retry-After hợp lệ; giới hạn tốc độ |
| **Temporary dependency outage** | Search cluster đang rolling restart | Retry có hạn, circuit breaker |
| **Concurrency conflict** | Record/version đang cập nhật | Đọc lại state, resolve conflict, không retry mù |
| **Permanent schema mismatch** | Unsupported field/contract version | Dừng adapter, sửa mapping/contract |
| **Unauthorized/forbidden** | 401/403, thiếu quyền | Kiểm tra credential/thẩm quyền; không nâng quyền tự động |
| **Invalid identifier** | External ID không map được | Review identity mapping, không xóa theo tên/email đoán |
| **Legal hold/required retention** | Hold hợp lệ vừa có hiệu lực | Block đúng scope, không retry phá hold |
| **Unsupported deletion operation** | Vendor không có per-record erase | Manual/legal/vendor remediation, không spam API |
| **Unclear state** | Request sent, response lost | Query by idempotency/case ID, reconcile |
| **Copy discovered later** | Mới thấy staging export | Tạo task có scope sau review, không đóng case giả |
| **Corrupted proof** | Audit thiếu policy version | Không tự báo VERIFIED; bổ sung chứng cứ |

### 5.1. Retry chỉ phù hợp với lỗi có khả năng tự hết

Nếu vendor trả **400 schema invalid**, gọi lại 100 lần sẽ không đổi nội dung. Nếu API báo **403**, tăng quyền của service account để “làm cho job chạy” có thể tạo nguy cơ xóa ngoài thẩm quyền. Cần **phân loại lỗi, sửa nguyên nhân và review**.

### 5.2. Lỗi tạm thời vẫn có thể cần can thiệp người

Một outage nhiều giờ hoặc quota luôn bị vượt có thể trở thành **SLO incident**, đặc biệt khi nghĩa vụ quyền sắp tới hạn. Retry không được thay cảnh báo và trách nhiệm.

## 6. Taxonomy của lỗi xóa theo các lớp hệ thống

~~~text
DELETION_FAILURE
├── PRECONDITION
│   ├── POLICY_NOT_APPROVED
│   ├── SCOPE_AMBIGUOUS
│   ├── SUBJECT_NOT_VERIFIED
│   ├── LEGAL_HOLD_CONFLICT
│   └── RIGHTS_CONDITION_REQUIRES_REVIEW
├── AUTHORIZATION
│   ├── TENANT_SCOPE_MISMATCH
│   ├── SERVICE_PERMISSION_DENIED
│   └── RECIPIENT_NOT_APPROVED
├── TRANSPORT
│   ├── NETWORK_TIMEOUT
│   ├── CONNECTION_RESET
│   └── THROTTLED
├── EXECUTION
│   ├── TRANSIENT_DEPENDENCY_UNAVAILABLE
│   ├── SCHEMA_VERSION_MISMATCH
│   ├── CONCURRENT_CHANGE
│   └── UNSUPPORTED_ACTION
├── OUTCOME
│   ├── PARTIALLY_COMPLETED
│   ├── UNKNOWN_REMOTE_STATE
│   ├── VERIFICATION_NOT_AVAILABLE
│   └── RECREATED_BY_REPLAY_OR_RESTORE
└── GOVERNANCE
    ├── MISSING_COPY_INVENTORY
    ├── RETENTION_EXCEPTION_UNRESOLVED
    └── EVIDENCE_GAP
~~~

### 6.1. Error codes phải ổn định và tránh chứa dữ liệu cá nhân

Có thể ghi **error_code, adapter_id, policy_id, decision_ref, correlation_id, retry count** mà không lưu email, health note hoặc raw document. Nếu lỗi cần forensic payload, bảo vệ riêng và giới hạn mục đích/retention.

### 6.2. Unknown là trạng thái riêng

Timeout **sau khi request rời hệ thống** khác timeout trước khi mở kết nối. Nếu không biết bên nhận đã xử lý chưa, trạng thái **UNKNOWN** đòi truy vấn/reconciliation trước khi thử lại tác vụ có tác động không idempotent.

## 7. At-least-once delivery và lời hứa “exactly once”

Trong message queues, delivery thường có thể **lặp** do consumer crash sau khi thực thi nhưng trước ACK. Những hệ thống gọi API ngoài cũng có thể gửi lại vì mất response.

### 7.1. Kịch bản điển hình

~~~mermaid
sequenceDiagram
    participant Q as Queue
    participant W as Deletion worker
    participant V as Vendor API
    Q->>W: Deliver command C
    W->>V: Delete case C
    V->>V: Execute deletion
    V--xW: Response lost
    W--xQ: Worker crashes before ACK
    Q->>W: Redeliver command C
    W->>V: Delete case C again?
~~~

Nếu vendor API chỉ có nghĩa “gửi lệnh đóng tài khoản và tính phí”, request lặp có thể tạo tác dụng phụ. Cần **idempotency key hoặc khả năng query existing operation**.

### 7.2. Exactly-once effect là mục tiêu ở mức nghiệp vụ

Có thể thiết kế để mỗi **decision/scope/action** được thực hiện không gây hậu quả sai khi nhận nhiều lần. Không nên tuyên bố “exactly once end-to-end” chỉ dựa vào một tùy chọn của queue, vì vẫn có **database, external API, retries và crash windows**.

### 7.3. Một câu trả lời HTTP 200 không bảo đảm ACK bền vững

Nếu worker trả success rồi không commit trạng thái, sau restart command có thể chạy lại. Cần phối hợp **durable state, ack timing và idempotency**.

## 8. Idempotency: retry an toàn khi lệnh được thực thi lặp

**Idempotency** trong bài này là thuộc tính giúp gọi lại cùng một thao tác xóa có phạm vi xác định **không gây tác dụng phụ ngoài dự kiến**, ngay cả khi trạng thái đã được xử lý trước đó.

### 8.1. Bắt đầu từ định danh bất biến

Một khóa idempotency có thể được hình thành từ:

~~~text
deletion_decision_id
+ target_adapter_id
+ tenant_scope
+ data_product
+ exact_subject_or_record_scope
+ action
+ decision_version
~~~

Không nhất thiết ghép tất cả thành chuỗi hiển thị; có thể băm metadata được chuẩn hóa. Không dùng email thô làm key công khai hoặc dùng mỗi số học viên không kèm tenant.

### 8.2. Phân biệt cùng lệnh và lệnh mới

- **Cùng decision_id, same scope, same action:** retry/dedupe.
- **Khác scope hoặc changed legal decision:** một tác vụ khác cần đánh giá.
- **Cùng subject nhưng chính sách/version khác:** không tự ghi đè, cần resolution.
- **Cùng record ID tái sử dụng cho người khác:** phải có immutable identity/binding, tránh xóa nhầm.

### 8.3. Kết quả NOT_FOUND có điều kiện

Khi record không tồn tại, có thể xem DELETE đã đạt outcome nếu **đúng identity mapping và không còn bản liên quan trong adapter**, đồng thời không có điều kiện cần kiểm tra khác. Không coi NOT_FOUND là success tuyệt đối nếu vendor chỉ tìm theo ID sai.

### 8.4. Idempotency store cũng cần retention

Một bảng lưu **deletion decision IDs và subject references** là dữ liệu có thể liên kết cá nhân. Có purpose, quyền, TTL/retention và bảo vệ riêng; không giữ vô hạn mọi trường “đã xóa” để thuận tiện.

## 9. Mẫu deletion command có scope, version và thời điểm

~~~json
{
  "command_id": "delcmd-synthetic-041",
  "decision_id": "disp-decision-synthetic-041",
  "operation_type": "delete_scoped_records",
  "target_adapter": "progress-search-index",
  "data_product": "learner_progress",
  "tenant_ref": "tenant-a-test",
  "subject_ref": "subject-pseudonymous-test-041",
  "data_scope_version": "source-record-generation-7",
  "policy_ref": "retention-policy-v4",
  "approved_action_ref": "approved-action-test-041",
  "legal_hold_evaluation_ref": "hold-eval-test-041",
  "idempotency_key": "scoped-hash-test-041",
  "requested_at": "2026-11-30T03:00:00Z",
  "retry_policy_ref": "delete-retry-transient-v2",
  "correlation_ref": "deletion-case-test-041"
}
~~~

Các định danh chỉ là mẫu đào tạo; dữ liệu thật cần được đánh giá quyền, tính ổn định, độ nhạy và giới hạn lưu.

### 9.1. Điều gì không nên đưa vào command?

Không gửi **full learner profile, điểm số, nội dung chat, số giấy tờ, support_note hoặc access token** chỉ để adapter định vị record. Dùng định danh/ánh xạ tối thiểu và endpoint có xác thực thích hợp.

### 9.2. Version giúp chống xóa dữ liệu mới

Giả sử một record ID được tái sử dụng sau khi học viên đăng ký lại theo cơ chế hợp lệ; một lệnh cũ được retry nhiều ngày sau có thể nhắm sai dữ liệu. Cần ràng buộc **record generation, decision validity và immutable subject identity**, hoặc dùng thiết kế không tái sử dụng định danh.

## 10. State machine của một deletion case

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> VALIDATING
    VALIDATING --> BLOCKED_REVIEW: precondition/hold/identity issue
    VALIDATING --> PLANNED: authorized and scoped
    PLANNED --> DISPATCHED
    DISPATCHED --> EXECUTING
    EXECUTING --> PARTIAL: some adapters complete
    EXECUTING --> UNKNOWN: lost response or unclear state
    EXECUTING --> RETRY_SCHEDULED: transient failure
    RETRY_SCHEDULED --> VALIDATING: revalidate before retry
    UNKNOWN --> RECONCILING
    RECONCILING --> EXECUTING: verified not yet applied
    RECONCILING --> PARTIAL: some outcomes verified
    PARTIAL --> RETRY_SCHEDULED: remaining transient tasks
    PARTIAL --> BLOCKED_REVIEW: permanent or legal blocker
    PARTIAL --> VERIFYING: required adapters report outcomes
    EXECUTING --> VERIFYING
    VERIFYING --> VERIFIED_COMPLETE: all applicable conditions met
    VERIFYING --> PARTIAL: evidence gap
    BLOCKED_REVIEW --> VALIDATING: approved correction
    VERIFIED_COMPLETE --> [*]
~~~

### 10.1. Không dùng state DONE trước khi đối soát

**DISPATCHED** chỉ chứng minh lệnh đã có đường đi; **EXECUTING** chỉ chứng minh job bắt đầu; **PARTIAL** chưa bảo đảm yêu cầu hoàn tất; **VERIFIED_COMPLETE** đòi tiêu chí theo từng loại bản sao và ngoại lệ đã được đánh giá.

### 10.2. Trạng thái cấp case và cấp adapter

Case tổng có thể chưa hoàn tất dù một số adapter VERIFIED. Mỗi adapter cần có **status, last_attempt, error_class, next_action, evidence, owner**. Không nên ghi một dòng boolean chung.

## 11. Chiến lược retry: exponential backoff với giới hạn

Một request lỗi do quá tải có thể thành công sau một khoảng tạm nghỉ. Gọi lặp ngay lập tức tạo **retry storm**, làm dịch vụ càng không hồi phục.

### 11.1. Công thức tham khảo

Với lần thử lại thứ \(n\), có thể tính:

\[
d_n = \min(d_{\max}, d_{\mathrm{base}}\cdot 2^{n-1})
\]

Trong đó **base** và **max delay** phải được đặt theo hệ thống, yêu cầu và rủi ro, không phải nghĩa vụ pháp lý cố định. Với **full jitter**, lấy ngẫu nhiên trong khoảng từ 0 tới \(d_n\), hoặc dùng biến thể phù hợp để phân tán tải.

### 11.2. Ví dụ mô phỏng, không phải cấu hình mặc định

~~~text
baseDelay = 2 giây
capDelay  = 60 giây

Lần retry 1: backoff cap = 2 giây
Lần retry 2: backoff cap = 4 giây
Lần retry 3: backoff cap = 8 giây
Lần retry 4: backoff cap = 16 giây
...
Jitter chọn một thời điểm trong khoảng cho phép.
~~~

Đây là ví dụ toán học, **không phải khuyến nghị bắt buộc mọi hệ thống phải retry theo các mốc này**. Với vendor API, phải tôn trọng quota, điều khoản và các tín hiệu như **Retry-After**.

### 11.3. Giới hạn số lần và tổng thời gian

Một retry policy nên có **attempt cap, overall operation deadline hoặc escalation threshold**, đồng thời xét thời hạn nghĩa vụ theo luật/hợp đồng. Hết retry budget không có nghĩa bỏ case; chuyển sang **manual review, circuit recovery hoặc remediation**.

### 11.4. Retry budget không phải cớ để bỏ nghĩa vụ

Nếu hệ thống đã thử ba lần và thất bại, phải có **owner và phương án khắc phục**. Không xóa case khỏi queue và báo “permanently failed, no action” khi nghĩa vụ vẫn còn.

## 12. Jitter, rate limit và tránh retry storm

Khi một vendor phục hồi sau outage, hàng nghìn job xóa cùng thức dậy. Nếu mọi worker có cùng delay, request dồn vào cùng giây.

### 12.1. Các biện pháp

- Full/equal/decorrelated jitter theo thiết kế vận hành.
- Rate limit theo vendor, tenant và operation.
- Concurrency caps, không chỉ số lần retry.
- Retry budget toàn service.
- Circuit breaker khi dependency mất khả dụng.
- Queue priority theo tác động và deadline đã đánh giá.
- Backpressure với producer.
- Phân biệt lỗi cần retry và lỗi cần đánh giá.
- Observability cho backlog, failure age và deadline risk.

### 12.2. Không biến retry thành DDoS nội bộ

Một worker gọi lại liên tục HTTP 429 mà không tôn trọng quota có thể làm chậm mọi DSAR của các tenant. Thiết kế **fairness và isolation** theo queue/key để job của một đối tác không chặn tất cả.

### 12.3. Không retry thao tác nguy hiểm trên cùng đối tượng khi scope đã thay

Dù retry policy cho phép, phải **revalidate** khi có nguy cơ legal hold, data generation hoặc authorization thay đổi. Delay tự nó không đảm bảo quyết định cũ còn đúng.

## 13. Retry-After, timeout và error classification

HTTP status là tín hiệu, không là logic cuối cùng. Ví dụ:

| Tín hiệu | Diễn giải thường gặp | Điều cần kiểm tra |
| --- | --- | --- |
| 429 | Rate limit | Retry-After hợp lệ, vendor quota |
| 502/503/504 | Gateway/service tạm không đáp ứng | Request đã tới backend chưa? |
| Network timeout | Chưa có response | **Unknown outcome** nếu có thể đã xử lý |
| 401 | Authentication failure | Token lifecycle, không dùng quyền ngoài scope |
| 403 | Authorization denied | Rule/tenant/operation, không nâng quyền mù |
| 404 | Resource missing | Mapping đúng không? Đã xóa hay sai ID? |
| 409 | Conflict | Legal hold, version, concurrency hay state? |
| 410 | Gone | Semantics API và scope, có thể đã xóa |
| 400/422 | Validation/schema error | Chỉnh contract/mapping, không retry nguyên |
| 202 | Accepted | Poll/callback để xác minh thực thi |
| 200/204 | Success tại endpoint | Outcome có bao gồm descendants/bản lưu khác không? |

### 13.1. Network timeout là trường hợp cần xử lý kỹ

Nếu request DELETE đã đến vendor nhưng response mất, gọi lần hai chỉ an toàn khi **có idempotency** hoặc có cách **query trạng thái theo operation ID**. Nếu không, cần thiết kế reconciliation/bằng chứng để tránh tác động phụ.

### 13.2. Không copy nguyên error body vào log tập trung

Vendor có thể gửi thông tin cá nhân trong lỗi hoặc request context. Parse có kiểm soát, lưu **code, correlation, sanitized diagnostics** thay raw body.

## 14. Durable queue và transactional outbox

### 14.1. Vấn đề dual write

Một service cập nhật **account_closed=true** trong database, rồi cố publish **delete_downstream**. Nếu process crash giữa hai bước, record đổi trạng thái nhưng downstream không được xóa.

**Transactional outbox** là một giải pháp thường dùng khi database và messaging không có một giao dịch toàn cục: ghi **business event cùng outbox record** trong một transaction, sau đó publisher gửi outbox có retry.

~~~mermaid
sequenceDiagram
    participant App as Account service
    participant DB as Transactional database
    participant Pub as Outbox publisher
    participant Bus as Queue
    participant Orch as Deletion orchestrator
    App->>DB: Commit close state + outbox record
    DB-->>App: Transaction committed
    Pub->>DB: Read unpublished outbox
    Pub->>Bus: Publish deletion event with id
    Bus-->>Pub: ACK
    Pub->>DB: Mark outbox delivered
    Bus->>Orch: Deliver event, possibly repeated
    Orch->>Orch: Validate, dedupe, authorize
~~~

### 14.2. Outbox giảm thất lạc nhưng không xóa duplication

Publisher crash sau khi queue nhận nhưng trước cập nhật **delivered** sẽ gửi lại. Consumer phải **idempotent**, không tin outbox bảo đảm exactly-once toàn chuỗi.

### 14.3. Outbox có retention và bảo mật riêng

Record nên giữ **event_ref, subject/tenant reference phù hợp, action, policy version, state, timestamps** thay vì full profile. Outbox và retry logs cũng cần lifetime, quyền và monitoring, không thành kho chứa dữ liệu cá nhân vô hạn.

## 15. Inbox, deduplication và hành vi worker sau crash

Một consumer có thể duy trì bảng **inbox/processed operation** theo idempotency key để biết command đã từng hoàn thành.

~~~text
receive(command C)
  validate signature/producer/scope
  check decision still applicable
  inspect durable outcome state of (C, adapter)
  if VERIFIED: ack without duplicate side effects
  if UNKNOWN: reconcile before retry
  else: execute in bounded transaction or idempotent API
  persist sanitized outcome
  ack only after durable record
~~~

### 15.1. Không dùng một bảng processed=true cho cả quyền và thực thi

Nếu một worker đã ghi processed=true **trước khi gọi vendor**, rồi crash, lệnh sẽ mất. Nếu ghi sau khi vendor xóa nhưng trước ACK, có thể bị giao lặp. Phải thiết kế **state transitions và idempotent external effects** chứ không chỉ đổi thứ tự boolean.

### 15.2. Idempotency key phải gắn hành động

Một case có thể vừa phải **restrict** vừa phải **delete** những data classes khác nhau. Không nên dùng một key cho mọi action khiến command sau bị dedupe nhầm.

## 16. Dead-letter queue không phải thùng rác quên đi

**Dead-letter queue (DLQ)** lưu message không thể xử lý theo luồng chính sau lỗi/schema/policy hoặc vượt retry budget. Đối với dữ liệu cá nhân, DLQ vừa là **công cụ sửa lỗi**, vừa là **bản sao cần retention và quyền**.

### 16.1. Một DLQ record nên cho biết

- Command/decision/correlation ID.
- Adapter và data product.
- Scope reference không chứa full hồ sơ.
- Policy/version đã dùng.
- Lỗi loại nào, last attempt và first failure.
- Phạm vi có thể retry tự động hoặc yêu cầu review.
- Owner và deadline/priority theo nghĩa vụ.
- Hành động/quyết định tiếp theo.
- Trạng thái reprocess/quarantine/closed.
- Evidence xử lý để tránh replay sai.

### 16.2. Không bao giờ dùng DLQ làm “completed”

Một message bị đẩy vào DLQ vẫn biểu thị **nghĩa vụ chưa được xác minh**. Dashboard và phản hồi quyền không được coi DLQ như đã kết thúc.

### 16.3. Khi sửa và replay

Trước replay, kiểm tra **policy version, legal holds, subject mapping, data generation, target adapter và quy tắc hiện hành**. Không phát lại một DELETE cũ nhiều tháng sau mà không đánh giá.

### 16.4. DLQ bản thân phải có lịch lưu

DLQ có thể chứa dữ liệu cá nhân nếu schema sai. Cần giảm payload tại nguồn, mã hóa/quyền, TTL hợp lý và kế hoạch tránh mất nghĩa vụ khi bản DLQ hết hạn. **Xóa message khỏi DLQ khác với giải quyết việc xóa dữ liệu đích**.

## 17. Circuit breaker và dependency outage

Khi một vendor API liên tục timeout, circuit breaker có thể **tạm ngừng gửi request mới** để tránh tải không cần, rồi thử lại có kiểm soát khi phụ thuộc phục hồi.

~~~mermaid
flowchart TD
    A[Deletion adapter request] --> B{Circuit state}
    B -->|Closed| C[Call dependency]
    C -->|Success| D[Persist outcome]
    C -->|Transient failure threshold| E[Open circuit]
    E --> F[Queue durable pending task]
    F --> G[Alert on backlog/deadline]
    G --> H[Half-open probe after recovery rule]
    H -->|Healthy| I[Resume controlled processing]
    H -->|Still failing| E
    B -->|Open| F
~~~

### 17.1. Không đóng case vì circuit open

Lệnh phải còn trong **durable backlog**, có owner/monitoring và khả năng xử lý trở lại. Circuit breaker là **bảo vệ phụ thuộc**, không phải quyết định privacy.

### 17.2. Ưu tiên tránh outage cascade

Các job xóa có thể chạy ngầm nhưng vẫn là nghĩa vụ quan trọng; cần quota/fairness để hệ thống chính còn phục vụ và xóa được xử lý đúng hạn theo điều kiện pháp lý thực tế.

### 17.3. Probe không nên gửi dữ liệu thật không cần

Một health check có thể xác minh endpoint bằng request không chứa PII hoặc tài khoản giả. Không dùng DELETE hồ sơ thật làm “ping” dịch vụ.

## 18. Timeout giữa chừng: xử lý trạng thái không xác định

Một lệnh xóa tới database thành công, nhưng worker crash trước khi commit audit. Có hai sự thật:

- Data có thể đã được xóa.
- Evidence của orchestrator chưa ghi đủ.

Trạng thái đúng là **UNKNOWN_PENDING_RECONCILIATION**, không tự coi cả thất bại lẫn thành công.

### 18.1. Ba cách đối soát

1. **Idempotency lookup:** API hỗ trợ tra theo operation key.
2. **Read-after-delete verification:** truy vấn đúng scope và quyền, hiểu semantics replica/soft-delete.
3. **Durable audit/outcome endpoint:** adapter trả kết quả gắn transaction/version.

Không phải lúc nào có đủ ba. Ghi **verification limits** và escalations.

### 18.2. Đọc sau xóa cũng có thể stale

Search index eventual consistency hoặc DB read replica lag có thể tạm trả record cũ. Cần **consistency boundary, watermark, version/replication status** trước khi kết luận DELETE đã thất bại.

### 18.3. Tránh xác minh bằng cách tạo bản sao thừa

Một job kiểm chứng không nên export toàn bộ hồ sơ bị xóa sang hệ thống mới. Có thể dùng **count, scoped identifiers, test markers, object existence checks và sanitized evidence**.

## 19. Partial failure trong hệ thống phân tán

Một yêu cầu có thể liên quan nhiều nơi:

~~~text
Primary DB            VERIFIED_REMOVED
Search index          RETRY_SCHEDULED
Warehouse             VERIFIED_PURGED
Email vendor          ACKNOWLEDGED_PENDING_EXECUTION
Object storage        VERSION_CLEANUP_PENDING
Cache                 INVALIDATED
Backup snapshot       MANAGED_BY_REVIEWED_LIFECYCLE
AI feature store      UNKNOWN_MAPPING
Overall case          PARTIALLY_COMPLETED
~~~

### 19.1. Không rollback bằng cách hồi sinh dữ liệu đã xóa

Một mô hình **distributed saga** có thể dùng để điều phối nhiều bước, nhưng **compensating action của xóa không phải “phục hồi dữ liệu đã disposed”** theo mặc định. Việc tạo lại dữ liệu có thể trái luật hoặc quyền của chủ thể. Saga nên tập trung vào **stateful progress, retries, compensation không gây tiết lộ mới và escalation**.

### 19.2. Cần nghĩa vụ cấp hệ thống

Một adapter có thể thuộc **required verified targets**, adapter khác có **valid backup lifecycle exemption**. Outcome tổng phải dựa trên **quyết định được duyệt**, không đếm mọi adapter đều phải trả DELETED tuyệt đối.

### 19.3. Partial không đồng nghĩa có thể đóng

Nếu chưa xử lý vendor records liên quan mà UI báo “đã xóa dữ liệu hoàn toàn”, hệ thống không trung thực. Cần giữ case và phản hồi đúng luật/tình trạng thực.

## 20. Revalidation và chống time-of-check/time-of-use (TOCTOU)

Một lệnh xóa có thể được tạo ngày thứ Hai, thực thi ngày thứ Tư sau outage.

### 20.1. Những thay đổi cần xét

- Legal hold mới được ban hành hợp lệ.
- Một phần dữ liệu chuyển sang nghĩa vụ giữ riêng.
- Subject/tenant ownership được sửa.
- Chính sách/luật hoặc điều kiện xử lý đổi.
- Data product được migrate.
- Record generation hoặc external ID thay.
- Vendor API/contract version đổi.
- Quyền thực thi của service account bị thu hồi.
- Chủ thể có case đang tranh chấp tính chính xác.
- Phát hiện yêu cầu ban đầu có sai phạm vi.
- Dữ liệu đã được xử lý ở adapter khác.
- Sự cố đang diễn ra cần bảo toàn bằng chứng.

### 20.2. Quy tắc an toàn

Trước một hành động **khó hoàn tác**, kiểm tra những điều kiện bắt buộc còn hiệu lực trong ranh giới giao dịch/authorization được thiết kế. Không cho retry worker **tự ra quyết định pháp lý mới** khi có conflict.

### 20.3. Revalidation không phải lý do trì hoãn vô hạn

Nếu dependency của policy evaluator bị lỗi liên tục, cần escalation, backup process hợp lệ và theo dõi thời hạn nghĩa vụ. Không dùng “không thể kiểm tra hold” thành mặc định giữ mãi mà không ai xử lý.

## 21. Scope binding và ngăn xóa nhầm tenant

Một nhà cung cấp có thể dùng external ID **12345** cho cả customer A và B trong những namespace khác nhau.

### 21.1. Mẫu sai

~~~javascript
// Sai: thiếu tenant và data generation.
await vendor.deleteUser(request.externalUserId);
~~~

### 21.2. Mẫu có ràng buộc hơn

~~~javascript
// Pseudocode: phải kiểm tra contract, mapping và quyền.
await vendorAdapter.deleteScopedSubject({
  tenantRef: approvedDecision.tenantRef,
  externalSubjectRef: verifiedMapping.externalSubjectRef,
  recipientRef: approvedDecision.recipientRef,
  dataProduct: approvedDecision.dataProduct,
  decisionVersion: approvedDecision.version,
  idempotencyKey: command.idempotencyKey
});
~~~

### 21.3. Không dùng email để “tìm gần đúng”

Email có thể đổi hoặc được tái sử dụng. Xóa mọi record trùng email mà không phân biệt **identity, tenant, chủ thể và nghĩa vụ** có thể làm mất dữ liệu người khác.

### 21.4. Kiểm thử với hai tenant giả

Tạo cùng numeric ID ở tenant A/B; lệnh của A không được xóa, ẩn, hạn chế hoặc tạo event cho B. Không thử bằng hồ sơ người thật ngoài phạm vi được cấp phép.

## 22. Xóa dữ liệu tại primary DB: giao dịch và bằng chứng

Một adapter primary DB có thể thực hiện delete/update trong transaction phù hợp.

### 22.1. Những biện pháp cơ bản

- Xác định **record owner, tenant, data class và generation**.
- Kiểm tra **policy/hold** và quyền tương ứng.
- Dùng điều kiện WHERE chính xác; không xóa theo field không ổn định.
- Với nhiều bảng, xem giao dịch/cascade phù hợp nhưng không xóa vượt scope.
- Ghi **outcome metadata và version** trong boundary đáng tin.
- Kiểm tra ảnh hưởng của **triggers, cascades, audit logs, replication**.
- Test retry khi transaction commit nhưng response mất.
- Không đánh dấu xóa thành công chỉ vì không gặp exception nếu câu lệnh nhắm sai bản ghi.

### 22.2. Ví dụ SQL minh họa với scope

~~~sql
-- Ví dụ giáo dục: không chạy trực tiếp lên dữ liệu thật.
DELETE FROM learner_progress
WHERE learner_ref = :verified_learner_ref
  AND tenant_ref = :authorized_tenant_ref
  AND record_generation = :expected_generation
  AND retention_state = 'approved_for_disposition';
~~~

Phần kiểm tra hold và decision phải được thiết kế nhất quán với transaction, vì chỉ dựa vào cột **retention_state** có thể chưa đủ nếu hold vừa thay.

### 22.3. DELETE 0 rows: phải diễn giải

Có thể record đã xóa, có thể generation sai, có thể tenant sai, có thể trạng thái bị đổi. Adapter cần phân loại **ALREADY_SATISFIED, SCOPE_MISMATCH, CONCURRENT_CHANGE, UNKNOWN** dựa trên bằng chứng đáng tin, không mặc định 0 là thành công.

## 23. Read replicas và eventual consistency

Một DELETE thành công trên primary có thể chưa xuất hiện ở replica ngay tức khắc.

### 23.1. Kiểm chứng ở đúng lớp

- Primary transaction committed?
- Replication log position/watermark đã qua mốc xóa?
- Query service vẫn truy vấn replica cũ?
- Connection cache hoặc ORM identity map giữ object?
- Có failover tới replica chưa cập nhật?
- Replica đã trở thành primary ở thời điểm nào?
- Có nguồn downstream khác tái tạo record?

### 23.2. Retry xóa primary không sửa được replica lag

Nếu primary đã xóa mà replica chưa nhận event, lặp DELETE vào primary có thể chẳng làm thay đổi gì. Cần xử lý **replication health, consistency gate, routing hoặc tạm hạn chế query**.

### 23.3. Tránh khẳng định “không còn dữ liệu” trên một query duy nhất

Đọc một replica có kết quả 0 không chứng minh backup, data warehouse hoặc vendor đã xử lý. Kiểm chứng theo **copy graph**.

## 24. Search index và materialized views

Một record có thể bị xóa khỏi source nhưng còn nằm trong search index, document cache, snippet hoặc materialized view.

### 24.1. Các điểm lỗi

- Index worker timeout.
- Delete event bị mất.
- Index có document ID khác source.
- Reindex chạy từ snapshot cũ.
- Search cache giữ snippet.
- Multi-tenant search filter lỗi.
- Index replication trễ.
- Vector index vẫn có chunk/embedding.
- View refresh thất bại.

### 24.2. Retry đúng hành động

Nếu source đã xóa, có thể cần **remove indexed document/rebuild derived index**, không lặp xóa nguồn. Adapter phải biết **source ID → index IDs** và xác minh kết quả tìm kiếm với marker giả.

### 24.3. Reindex có thể hồi sinh dữ liệu

Một background rebuild lấy từ raw event archive quá hạn có thể tạo lại index item. Cần **policy-aware indexing, ingestion filter và deletion ledger**, không chỉ retry remove một lần.

## 25. Cache, CDN và những kết quả trả về cũ

Một yêu cầu xóa đã xử lý ở backend nhưng cache vẫn trả response chứa dữ liệu.

### 25.1. Nhóm lỗi

- Invalidation request bị drop.
- TTL dài hơn mục đích.
- Cache key không gắn tenant.
- CDN edge chưa purge.
- Service worker giữ bản offline.
- Browser local storage có snapshot.
- Một cache refresh từ replica stale.
- Signed link còn hiệu lực.
- App mobile sync lại dữ liệu sau khi reconnect.

### 25.2. Kiểm soát cần thiết

- Invalidate theo **subject/tenant/data class** hoặc resource tags.
- Đảm bảo response nhạy cảm có caching policy phù hợp.
- Kiểm tra key uniqueness, auth và TTL.
- Retry purge theo API contract, không spam.
- Ngăn repopulation từ nguồn stale.
- Kiểm tra client sync/offline events theo quyền.
- Nhận biết **không thể thu hồi tuyệt đối file đã tải về thiết bị ngoài quản lý**; có kế hoạch hạn chế phân phối và trách nhiệm bên nhận.

### 25.3. Cache TTL không phải đủ nếu trả nhầm người

Dù cache chỉ giữ vài phút, cross-tenant misdelivery có thể rất nghiêm trọng. **Authorization + tenant isolation** là điều kiện độc lập với thời hạn.

## 26. Object storage, file versions và bản sao dẫn xuất

Một đối tượng trong object storage không chỉ có một key. Có thể có **phiên bản cũ, thumbnail, preview, file chuyển mã, OCR output, CDN cache, replicated object, archive tier và backup**.

### 26.1. Delete marker khác xóa phiên bản

Một object storage có **versioning** có thể trả 404 sau khi thêm delete marker, trong khi **non-current versions** còn tồn tại theo lifecycle. Adapter phải nêu rõ outcome:

~~~text
OBJECT_MARKED_DELETED
CURRENT_VERSION_UNAVAILABLE
NONCURRENT_VERSION_LIFECYCLE_PENDING
DERIVED_PREVIEW_REMOVAL_PENDING
REPLICATION_CLEANUP_PENDING
VERIFICATION_COMPLETE_FOR_DEFINED_SCOPE
~~~

Không gộp tất cả thành DELETE_SUCCESS chỉ vì không tải được URL hiện tại.

### 26.2. Đường đi của một tệp bài nộp

~~~mermaid
flowchart TD
    A[Assignment upload] --> B[(Original object)]
    B --> C[Thumbnail/preview]
    B --> D[OCR text]
    B --> E[CDN]
    B --> F[Object versions/replica]
    D --> G[Search index]
    D --> H[AI retrieval chunk]
    B --> I[Backup]
    J[Disposition decision] --> K[Copy graph orchestrator]
    K --> B
    K --> C
    K --> D
    K --> E
    K --> F
    K --> G
    K --> H
    K --> I
~~~

Một thao tác xóa file cần kiểm tra **tập hậu duệ liên quan** theo chính sách, không chỉ original.

### 26.3. Retry khi xóa nhiều phiên bản

Có thể phải xử lý hàng trăm version IDs; nếu batch chỉ xóa được một số, lưu **checkpoint theo object/version group** và retry **phần còn thiếu**, không làm lại mù toàn bộ và không gọi xóa bản mới được tạo hợp pháp sau quyết định cũ.

### 26.4. Object retention lock và legal hold

Nếu object ở chế độ lưu không thể sửa/xóa theo nghĩa vụ hợp lệ, adapter phải báo **BLOCKED_BY_VALID_RETENTION** kèm evidence, không tìm cách bypass root/admin để ép xóa. Nếu retention lock đặt sai, cần review và remediation theo thẩm quyền.

### 26.5. Xóa link không thu hồi file đã tải

Thu hồi signed URL/capability có thể giảm truy cập tương lai. Nó không bảo đảm một bên nhận đã tải file không còn bản sao; cần **recipient/contract obligations và risk assessment**.

## 27. Event streaming, Kafka-like logs và dead-letter

Các hệ thống event streaming có thể là nguồn phục hồi dữ liệu dù primary đã dispose.

### 27.1. Phân biệt ba lớp

1. **Event retention:** Message còn trong log/partition cho tới khi hết hạn hoặc compact theo policy.
2. **Processing eligibility:** Consumer có còn được xử lý record cho mục đích hiện hành không?
3. **Derived copies:** Warehouse/search/analytics đã tạo thêm gì từ event?

Xóa primary không tự động xóa các message trong event bus hoặc dữ liệu đã tạo ở consumer.

### 27.2. Retry khi consumer gặp lỗi

~~~text
Receive event E
→ verify source, schema, tenant, purpose and policy state
→ determine if event should be discarded/suppressed/restricted
→ process with dedupe and bounded retry
→ persist outcome
→ ACK only after durable decision
~~~

Không dùng cơ chế replay để **đưa dữ liệu đã xóa/hạn chế vào analytics** trái điều kiện xử lý.

### 27.3. Poison message và schema evolution

Một message thuộc schema cũ có thể khiến parser lỗi vĩnh viễn. Retry vô hạn sẽ giữ partition bị chặn. Giải pháp có thể là **migrate parser, quarantine có hạn, ghi evidence, manual review và update data contract**, không lặng lẽ drop nghĩa vụ xóa.

### 27.4. Cẩn trọng với tombstones

Tombstone có thể ngăn tái tạo record nhưng bản thân chứa **subject reference và trạng thái xử lý**, có thể là dữ liệu cá nhân. Thiết kế quyền, thời hạn và cách xóa ledger khi hợp lệ.

### 27.5. Không tự hứa physical per-message erase

Một số streaming platforms có đặc điểm segment retention hoặc compaction thay vì xóa ngay mỗi message. Cần **policy, access restriction, retention, replay prevention và hạn kỹ thuật được đánh giá**.

## 28. Data warehouse, ETL và kết quả xóa “chưa materialize”

Một job xóa ở warehouse có thể hoạt động bất đồng bộ, cần compaction, update materialized views hoặc refresh exports.

### 28.1. Các failure modes

- Query job submitted nhưng chưa chạy.
- Job chạy nhưng chỉ ảnh hưởng staging table.
- Một partition không được quét.
- Permission không cho xóa row.
- SQL filter thiếu tenant.
- External tables trỏ về bản lưu chưa dọn.
- Materialized view vẫn chứa dữ liệu.
- Cache của BI/query result còn bản cũ.
- Snapshot/clone của warehouse tồn tại.
- ETL backfill tái nạp dữ liệu.
- Derived features chứa ID liên kết.
- Export CSV đã rời hệ thống.

### 28.2. Thực hiện theo data product

Một adapter nên liệt kê **raw, staging, curated, views, BI exports và derived datasets** liên quan. Nếu xóa raw nhưng aggregate có thể suy ra người từ nhóm nhỏ, cần phân tích riêng.

### 28.3. Retry đúng job và đúng partition

Khi warehouse trả **job_id**, không submit lại vô hạn một thao tác chưa rõ kết quả; ưu tiên **poll job state**, kiểm tra idempotency và so metadata/record scope. Nếu chỉ một partition lỗi, retry phần đó theo policy.

### 28.4. Không dùng COUNT(*) không scope làm verification

COUNT(*) = 0 trong một view không chứng minh không còn ở raw tables, backups hoặc exports. Cần **source-to-copy reconciliation và scope theo tenant/subject/purpose**.

## 29. Logs, traces và hệ thống giám sát

Một yêu cầu xóa có thể gặp **observability systems** khó xử lý từng record và có mục đích bảo mật riêng.

### 29.1. Vì sao log là trường hợp khó?

Một service có thể log **email, IP, user ID, token, request URL, health note** trong các thời điểm khác nhau. Log được nhân sang centralized collector, SIEM, cloud storage và vendor. Nếu retention quá dài, việc xóa từng subject ở log có thể khó hơn ở database.

### 29.2. Ưu tiên giảm dữ liệu từ nguồn

- Không log token hoặc secret.
- Không ghi raw request/response body mặc định.
- Dùng field allowlist cho structured logging.
- Tránh email trong metric labels hoặc URLs.
- Tránh free text nhạy cảm trong spans và traces.
- Giữ audit metadata tối thiểu thay full data.
- Có lịch lưu theo loại log và mục đích.
- Theo dõi các bản sao log ở vendor/subprocessor.

### 29.3. Khi cần xử lý log cũ

Đánh giá **điều kiện quyền/xóa/ngoại lệ, khả năng tìm đúng subject, mức nhạy cảm, kỹ thuật redaction/rotation, retention lifecycle và access restriction**. Không ra lệnh xóa mọi security log có thể phải giữ hợp lệ hoặc phá chứng cứ sự cố.

### 29.4. Retry log deletion có thể không hỗ trợ

Một log platform có thể chỉ hỗ trợ **delete dataset/partition** hoặc retention window, không xóa cá nhân. Adapter phải báo chính xác **UNSUPPORTED_GRANULARITY** và chuyển governance review; không fake success.

## 30. AI, embeddings, feature stores và model providers

Một tài liệu học tập đã được xóa ở nguồn nhưng còn trong **RAG index**, embedding, feature store, prompt logs hoặc snapshot đánh giá model.

### 30.1. Lineage của dữ liệu AI

~~~mermaid
flowchart TD
    A[User text/document] --> B[Chunking]
    B --> C[(Vector index)]
    B --> D[Retrieval cache]
    D --> E[Prompt/context]
    E --> F[External model API]
    F --> G[Output/summaries]
    F --> H[Provider logs when applicable]
    C --> I[Search result]
    G --> J[Downstream feature store]
~~~

### 30.2. Khi xóa nguồn

- Xác định các **chunks/index entries** liên quan.
- Xem embeddings/metadata còn liên kết cá nhân không.
- Xác định prompt/cache/output liên quan theo purpose và điều kiện.
- Gửi yêu cầu tới model provider khi vai trò/hợp đồng cho phép.
- Xác minh loại bỏ khỏi retrieval, không chỉ xóa UI chat.
- Ngăn rebuild từ snapshot/source cũ.
- Phân biệt dữ liệu dùng **inference** và dùng **training/model improvement**.

### 30.3. Retry xóa vector index

Một API remove vector theo ID có thể thành công nhưng query index replica vẫn trả chunk cũ. Cần version/consistency checks và test với **synthetic markers**, không dùng retrieval của người thật ngoài quyền.

### 30.4. Không giả định có API “untrain user”

Một mô hình có thể không hỗ trợ xóa ảnh hưởng của một subject trực tiếp. Cần **đánh giá pháp lý/chuyên môn, hồ sơ xử lý, bản dữ liệu training/evaluation, khả năng remediation và rủi ro còn lại**, không hứa technical erasure toàn model khi không có phương pháp được xác minh.

### 30.5. Đừng dùng “vector không chứa tên” để loại khỏi scope

Embeddings và nhãn có thể còn liên kết người hoặc suy diễn thông tin. Cần xét khả năng nhận dạng trong bối cảnh thực tế.

## 31. Vendor/processor: retry ở bên ngoài hệ thống

Xóa tại vendor là bài toán phối hợp **API, hợp đồng, vai trò xử lý và bằng chứng**, không chỉ HTTP.

### 31.1. Trước khi gửi

1. Xác định vendor là **processor, subprocessor hay controller độc lập** trong hoạt động cụ thể.
2. Kiểm tra chỉ dẫn/điều kiện và thẩm quyền theo hợp đồng/luật.
3. Ánh xạ đúng subject/tenant/customer account.
4. Chọn action và dataset đúng: delete, restrict, return hoặc terminate.
5. Biết endpoint, region, môi trường và credentials đã duyệt.
6. Xem vendor có operation ID/idempotency key/status API?
7. Biết khả năng xử lý **logs, backups, sub-subprocessors**.
8. Có owner, contact escalation và hạn xử lý nghĩa vụ.
9. Không gửi full profile/ID giấy tờ khi chỉ cần reference phù hợp.
10. Không gọi API thật bằng dữ liệu người dùng để test lỗi chưa được phép.

### 31.2. Các trạng thái vendor cần phân biệt

| Vendor status | Hệ thống nên hiểu |
| --- | --- |
| REQUEST_RECEIVED | Đã nhận request |
| QUEUED | Chưa thực thi |
| EXECUTING | Đang xử lý |
| MAIN_STORE_DELETED | Chỉ kho chính đã xử lý |
| BACKUP_LIFECYCLE_PENDING | Cần quản trị bản sao theo lịch đã đánh giá |
| PROCESSOR_CHAIN_PENDING | Còn subprocessor hoặc hệ liên quan |
| VERIFIED_PER_DEFINED_SCOPE | Đã có bằng chứng cho phạm vi được xác định |
| BLOCKED_LEGAL_BASIS | Cần đánh giá luật/ngoại lệ |
| UNKNOWN | Không xác minh được |
| FAILED_REQUIRES_REVIEW | Không tự retry mù |

Vendor có thể không hỗ trợ toàn bộ trạng thái. Khi đó cần **mapping rõ và limitations**, không tự diễn giải **ticket closed** thành xóa hoàn toàn.

### 31.3. Retry-After theo contract

Một vendor hạn chế 10 yêu cầu/phút không nên bị gọi hàng nghìn DELETE sau outage. Dùng **rate limit, batching khi hỗ trợ, idempotency và escalation channel**.

### 31.4. Không giả lập quyền với controller độc lập

Nếu bên nhận là controller độc lập cho dữ liệu đã được chia sẻ, tổ chức không mặc nhiên có quyền ra lệnh xóa toàn bộ hệ thống của họ như với processor. Cần xem **nghĩa vụ pháp lý, quan hệ và cơ chế phối hợp quyền**.

## 32. Backup, snapshot, PITR và delete thất bại

Backup có thể phục vụ DR, tính toàn vẹn và nghĩa vụ phù hợp; một số công nghệ **không cho xóa từng bản ghi ngay** khỏi snapshot.

### 32.1. Mô hình kết quả trung thực

~~~text
PRIMARY: VERIFIED_REMOVED
ACTIVE_REPLICAS: VERIFIED_PROPAGATED
BACKUP: UNDER_APPROVED_RETENTION_POLICY
RESTORE_PROTECTION: RECONCILIATION_REQUIRED_AND_TESTED
BACKUP_EXPIRY: GOVERNED_BY_SNAPSHOT_LIFECYCLE
LEGAL_REVIEW: RECORDED_WHEN_APPLICABLE
~~~

Không báo backup DELETED nếu chỉ biết primary đã xử lý.

### 32.2. Restore gây “resurrection”

Một snapshot trước thời điểm disposition có thể chứa record cũ. Nếu restore thẳng vào production rồi cho các consumers chạy, record đã xóa/hạn chế có thể xuất hiện lại.

~~~mermaid
flowchart TD
    A[Restore snapshot to isolated environment] --> B[Load current decision/rights ledger]
    B --> C[Apply deletion/restriction/relevant holds]
    C --> D[Verify affected subject/data scopes]
    D --> E{All mandatory gates satisfied?}
    E -->|No| F[Keep isolated, remediate or review]
    F --> C
    E -->|Yes| G[Reopen production access]
    G --> H[Reconcile caches, indexes, queues, vendor sync]
~~~

### 32.3. Retry deletion không nên phá recovery

Không nên vì một DSAR mà xóa toàn bộ backup ở production **không xét khả năng phục hồi, luật và nghĩa vụ còn lại**. Thiết kế backup lifecycle và restore reconciliation phải được thẩm quyền đánh giá và kiểm thử.

### 32.4. Failure khi xóa backup hết hạn

Một snapshot có TTL đã tới hạn nhưng storage policy bị lỗi hoặc object lock bất thường: cần **phân loại, tiếp tục hạn chế quyền và theo dõi remediation**. Không coi "backup exceptions" là giấy phép giữ vô hạn.

## 33. Legal hold, retention obligations và retry bị chặn hợp lệ

Một số yêu cầu xóa có thể đụng dữ liệu đang cần giữ theo luật, tranh chấp hoặc nghĩa vụ khác.

### 33.1. Phân biệt hai trường hợp

- **Valid hold / obligation:** Quyết định không xóa một phạm vi xác định có cơ sở và thẩm quyền.
- **System failure to evaluate hold:** Hệ thống không trả lời, chưa biết có hold không.

Trường hợp thứ nhất **không nên retry để vượt hold**. Trường hợp thứ hai cần **pause/recovery/escalation** và không tự xóa khi chưa xác minh điều kiện bắt buộc.

### 33.2. Hold phải theo scope

Một tranh chấp liên quan **hóa đơn cụ thể** không tự biện minh giữ tất cả clickstream hay health notes. Hold record nên có **case, authority, affected data classes/records, effective time, owner, review trigger và release process**.

### 33.3. Không cho retry xóa bypass bằng admin

Khi adapter trả 403 vì retention lock hợp lệ, tăng quyền để “ép thành công” có thể trái nghĩa vụ. Cần **legal/privacy review, alternative handling và evidence**.

### 33.4. Sau khi hold được tháo

Re-evaluate **các nghĩa vụ giữ khác, chính sách hiện hành và quyền của chủ thể** trước khi thực thi các tác vụ chờ. Không mặc định mọi record bị hold phải xóa ngay hoặc giữ mãi.

### 33.5. Restriction thay deletion khi có điều kiện

Nếu phải giữ nhưng cấm một số mục đích, cần propagate **RESTRICTED** tới search, analytics, vendors và quyền truy cập; không coi tình trạng retention lock là có thể tiếp tục dùng tự do.

## 34. DSAR và thời hạn thực hiện quyền: deadline-aware retries

Yêu cầu xóa theo quyền của chủ thể cần xử lý **đúng điều kiện, phạm vi và thời hạn luật áp dụng**. Một job thất bại không làm deadline biến mất.

### 34.1. Các mốc cần ghi

- Yêu cầu được tiếp nhận.
- Danh tính/thẩm quyền được xác minh theo cách phù hợp.
- Phạm vi và ngoại lệ được đánh giá.
- Quyết định được phê duyệt.
- Lệnh xóa/hạn chế được dispatch.
- Từng adapter thực thi.
- Kết quả được kiểm chứng.
- Vendor/subprocessor đã phản hồi đầy đủ hay còn pending.
- Người dùng nhận thông tin theo luật.
- Case có issue/exception đang mở cần follow-up.

### 34.2. Không dùng cùng một deadline cho mọi loại yêu cầu

GDPR, pháp luật Việt Nam, các hợp đồng và quy trình khác có thể có **thời hạn, điều kiện gia hạn hoặc ngoại lệ** khác. Retry scheduler cần nhận **deadline/priority từ workflow có thẩm quyền**, không mã hóa một con số thành “luật chung”.

### 34.3. Escalation trước rủi ro trễ

Nếu vendor chưa verified và thời hạn nghĩa vụ sắp tới theo quy trình, hệ thống phải báo **responsible owner, privacy/legal và kênh khẩn** theo mức rủi ro. Không chờ retry budget hết rồi mới thông báo.

### 34.4. Phản hồi chủ thể phải chính xác

Nếu chỉ xóa primary và còn vendor pending, không nên hứa “mọi bản sao đã được xóa hoàn toàn” khi chưa có bằng chứng. Nội dung phản hồi phải do **quy trình pháp lý/quyền** xác định, diễn đạt đúng việc đã làm và những giới hạn hợp lệ.

## 35. Retention expiry khác right-to-erasure request

Một rule retention chạy định kỳ và một DSAR có thể đều dẫn tới disposal nhưng khác nguồn quyết định.

| Chiều | Retention schedule | DSAR / other rights workflow |
| --- | --- | --- |
| Trigger | Hết điều kiện lưu theo policy | Yêu cầu và đánh giá pháp lý |
| Subject scope | Data class/partition/record được xác định | Chủ thể đã được xác minh và phạm vi quyền |
| Exceptions | Hold/other obligations | Ngoại lệ quyền và nghĩa vụ giữ tương ứng |
| Evidence | Policy evaluation, expiration, per-system outcome | Case, thẩm quyền, quyết định, kết quả, phản hồi |
| Priority | Theo mức rủi ro và lịch áp dụng | Theo nghĩa vụ/thời hạn quyền cụ thể |
| Retry behavior | Batch/reconciliation hoặc event | Case-specific, có trạng thái để người phụ trách theo dõi |
| UI message | Không phải lúc nào có message riêng | Phản hồi theo quy trình và luật |

### 35.1. Không reset retention clock khi retry

Lần retry thứ năm không tạo một trigger nghiệp vụ mới; không được dùng **last_retry_at** làm ngày bắt đầu lưu khiến dữ liệu quá hạn tồn tại mãi.

### 35.2. Một lệnh có thể bị ảnh hưởng bởi cả hai

Nếu dữ liệu đã hết hạn theo policy đồng thời có DSAR, workflow nên **hợp nhất evidence và tránh duplicate side effects** nhưng vẫn giữ **lý do pháp lý và trách nhiệm riêng** cho từng nguồn yêu cầu.

## 36. Monitoring xóa thất bại mà không tạo thêm bản sao cá nhân

Một hệ thống quan sát tốt nên trả lời:

- Bao nhiêu deletion cases đang mở?
- Bao nhiêu adapter **VERIFIED, UNKNOWN, RETRY_SCHEDULED, BLOCKED**?
- Độ trễ từ trigger/decision tới completion?
- Có case gần deadline không?
- Có record/data class nào quá hạn không có ngoại lệ?
- Loại lỗi nào tăng đột ngột?
- Có vendor/region/service nào đang outage?
- Có dữ liệu đã disposed bị hồi sinh?
- Có hệ thống nào chưa được inventory hoặc thiếu adapter?
- Retry có gây tải và chặn xử lý các request khác không?
- Dữ liệu nhạy cảm có bị đưa vào error logs của retry worker không?

### 36.1. Audit ở mức metadata

~~~json
{
  "case_ref": "synthetic-deletion-041",
  "decision_ref": "synthetic-decision-041",
  "policy_version": 4,
  "tenant_ref": "synthetic-tenant-a",
  "adapter_ref": "search-index",
  "attempt_number": 3,
  "state": "RETRY_SCHEDULED",
  "error_class": "TRANSIENT_DEPENDENCY_UNAVAILABLE",
  "next_action": "bounded_retry",
  "raw_profile_logged": false
}
~~~

Ngay cả metadata **subject_ref** có thể liên kết cá nhân nên vẫn cần quyền và retention; không đưa toàn bộ private data vào dashboards.

### 36.2. Theo dõi coverage

Một job retry có thể chạy hoàn hảo với năm adapters nhưng bỏ sót subprocessor mới. Phải có **copy inventory completeness**, đối chiếu observed vs registered, tránh kết luận toàn bộ data đã disposed chỉ vì số lỗi trong tập adapter biết tới bằng 0.

## 37. KPI và SLO vận hành deletion/retry

| Chỉ số | Giá trị quản trị | Giới hạn diễn giải |
| --- | --- | --- |
| Tỷ lệ cases VERIFIED_COMPLETE | Kết quả xuyên hệ thống | Cần biết phạm vi mandatory và exceptions |
| Số cases PARTIALLY_COMPLETED | Nghĩa vụ chưa xong | Không che trong thành công primary |
| Số UNKNOWN outcomes | Rủi ro trạng thái không rõ | Có thể cần reconciliation, không retry mù |
| Tuổi backlog retry | Mức tồn đọng | Cần chia theo severity/data class |
| Time to verify per adapter | Hiệu quả hệ thống | Vendor có phương thức xác minh khác nhau |
| Deadline risk cases | Nguy cơ không đáp ứng nghĩa vụ | Dựa deadline có thẩm quyền |
| Retry success after transient errors | Độ bền phục hồi | Tỷ lệ cao không chứng minh policy đúng |
| Permanent errors by class | Schema/IAM/mapping gaps | Không nên bị retry vô hạn |
| DLQ age và pending owner | Nợ xử lý lỗi | DLQ không phải closure |
| Duplicate command side effects | Chất lượng idempotency | Phải xem hậu quả, không chỉ số request |
| Resurrection incidents | Lỗi restore/replay | Cần containment nhanh |
| Wrong-tenant/wrong-subject attempts | Nguy cơ xóa nhầm | Chặn và điều tra |
| Vendor ACK-to-VERIFY lag | Gaps chuỗi processor | Cần contract và evidence |
| Backup expiry/restore tests | Vòng đời và bảo đảm | Không đại diện mọi bản sao |
| Unknown copy/adapter coverage | Blind spot | Zero findings không có nghĩa zero data |
| Số trường PII trong retry logs | Privacy of operations | Tránh lưu nội dung để đo |
| Legal hold conflicts unresolved | Governance gaps | Phải xem hold hợp lệ và review |
| Jobs blocked by circuit breaker | Dependency health | Không nên mất durable backlog |

### 37.1. Không chỉ đo tỷ lệ HTTP 2xx

Một hệ thống có 99,9% DELETE 204 nhưng vẫn còn search index và warehouse có thể không đáp ứng nghĩa vụ. Outcome cần dựa trên **đúng scope, đúng action, lineage và xác minh**.

### 37.2. Đặt ngưỡng phù hợp, không biến thành luật tưởng tượng

Retry delay, số lần thử và SLO phải tùy **độ trễ downstream, vendor contract, loại dữ liệu, nghĩa vụ theo luật và rủi ro**. Không coi “3 retries, 15 phút” là nghĩa vụ chung.

## 38. Retry scheduler cần ưu tiên gì?

Một scheduler không nên chỉ lấy message cũ nhất:

- **Deadline risk:** nghĩa vụ sắp tới hạn.
- **Sensitivity/impact:** dữ liệu trẻ em, sức khỏe, bản sao lộ rộng.
- **Current risk exposure:** còn khả năng truy cập/tiếp tục xử lý không?
- **Number of affected subjects:** số người liên quan.
- **Dependency health:** vendor đang outage?
- **Error class:** transient hay permanent?
- **Attempt history và next eligible retry time**.
- **Tenant fairness:** một tenant không chiếm toàn bộ worker.
- **Legal hold/review state:** không xử lý trái quyết định.
- **Manual escalation path:** owner chịu trách nhiệm.
- **Security incident containment:** tình huống cần hạn quyền sớm.

### 38.1. Ưu tiên không được làm mất bảo vệ người khác

Ví dụ nhiều job xóa của một enterprise chiếm toàn bộ quota vendor khiến các DSAR khác bị chậm. Dùng **fairness, per-recipient limits và quota reservations** theo chính sách.

### 38.2. Trường hợp khẩn cấp không có nghĩa bỏ preconditions

Một sự cố lộ dữ liệu nhạy cảm có thể cần **ngừng chia sẻ, revoke access, isolate snapshot** trước khi quyết định xóa. Không nên chỉ đặt priority MAX cho một DELETE chưa được xét quyền, legal hold và bằng chứng.

## 39. Pseudocode retry scheduler an toàn

~~~javascript
// Pseudocode đào tạo; nhiều hàm giả định và cần review trước production.
async function scheduleNextAttempt(task, outcome, context) {
  if (outcome.kind === "VERIFIED_COMPLETE") {
    return { action: "CLOSE_ADAPTER_TASK", evidence: outcome.evidenceRef };
  }

  if (outcome.kind === "UNKNOWN_REMOTE_STATE") {
    return {
      action: "RECONCILE_FIRST",
      operationRef: task.remoteOperationRef,
      owner: context.adapterOwner
    };
  }

  if (outcome.kind === "LEGAL_HOLD_OR_POLICY_CONFLICT") {
    return {
      action: "PAUSE_FOR_AUTHORIZED_REVIEW",
      owner: context.privacyLegalOwner
    };
  }

  if (!isTransientFailure(outcome.errorClass)) {
    return {
      action: "MANUAL_REMEDIATION",
      owner: context.adapterOwner,
      reason: outcome.errorClass
    };
  }

  const decision = await policyEngine.revalidate(task.decisionRef);
  if (!decision.validFor(task.scope, task.action)) {
    return {
      action: "PAUSE_FOR_AUTHORIZED_REVIEW",
      reason: "STALE_OR_INVALID_DECISION"
    };
  }

  if (task.attempt >= context.retryPolicy.maxAttempts) {
    return {
      action: "ESCALATE_RETRY_EXHAUSTED",
      owner: context.adapterOwner
    };
  }

  const delay = computeCappedBackoffWithJitter(
    task.attempt,
    context.retryPolicy
  );

  const nextAt = respectProviderRetryAfterAndDeadlines(
    context.clock,
    delay,
    outcome.retryAfter,
    decision.obligationDeadline
  );

  return {
    action: "RETRY_AT",
    nextAt,
    nextAttempt: task.attempt + 1,
    idempotencyKey: task.idempotencyKey,
    policyVersion: decision.policyVersion
  };
}
~~~

### 39.1. Cảnh báo về deadline

Hàm **respectProviderRetryAfterAndDeadlines** không thể tự ép vendor phải phục hồi trước hạn luật; nếu deadline và Retry-After xung đột, cần **escalate/alternative remediation**, không gửi quá quota hoặc xóa vượt scope.

### 39.2. Quan trọng nhất là phân loại outcome

Nếu một timeout sau commit bị phân loại “transient” và adapter không idempotent, retry tự động có thể tạo vấn đề. Với trạng thái không biết, **reconcile first**.

### 39.3. Lưu state bền vững

Retry scheduler cần persist **attempt count, next eligible time, decision scope, remote operation ID, error class và outcome**. Không phụ thuộc RAM của worker; sau crash/restart phải tiếp tục đúng.

## 40. Mẫu triển khai adapter theo contract và idempotency

~~~javascript
// Mẫu logic, KHÔNG phải implementation production hoàn chỉnh.
async function deleteInAdapter(task, adapter, context) {
  const scopedDecision = await context.authority.getCurrentDecision(
    task.decisionRef
  );

  if (!scopedDecision || !scopedDecision.allows(task)) {
    return { kind: "LEGAL_HOLD_OR_POLICY_CONFLICT" };
  }

  const existing = await context.outcomes.findByKey(task.idempotencyKey);

  if (existing?.kind === "VERIFIED_COMPLETE") {
    return existing;
  }

  if (existing?.kind === "UNKNOWN_REMOTE_STATE") {
    return {
      kind: "UNKNOWN_REMOTE_STATE",
      remoteOperationRef: existing.remoteOperationRef
    };
  }

  const callResult = await adapter.requestScopedDeletion({
    tenantRef: scopedDecision.tenantRef,
    subjectRef: scopedDecision.subjectRef,
    dataProduct: scopedDecision.dataProduct,
    dataGeneration: scopedDecision.dataGeneration,
    idempotencyKey: task.idempotencyKey
  });

  const normalized = adapter.normalizeResult(callResult);
  await context.outcomes.saveSanitizedOutcome(task, normalized);

  return normalized;
}
~~~

### 40.1. Không copy y nguyên vì thiếu nhiều chi tiết

Production cần thiết kế **authentication/authorization, transaction boundaries, schema validation, input signing, rate limiting, replay protections, backpressure, resilience, privacy-safe audit và test của từng adapter**.

### 40.2. Không tự dùng raw subject data làm idempotency token

Một idempotency token nên là reference/canonical hash có kiểm soát, không public **email, họ tên hoặc thông tin nhạy cảm** trên URLs/logs.

## 41. Ma trận kiểm thử xóa thất bại và retry

| Test ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| DEL-01 | DELETE thành công, worker crash trước ACK | Redelivery không gây tác dụng phụ |
| DEL-02 | Timeout sau khi vendor đã xóa | Reconcile bằng operation ID trước retry |
| DEL-03 | Vendor trả 202 Accepted | Không coi là verified ngay |
| DEL-04 | Vendor trả 429 Retry-After | Respect rate limit và retry policy |
| DEL-05 | Vendor trả 403 | Dừng/đánh giá quyền, không leo thang tự động |
| DEL-06 | Schema version không còn hỗ trợ | Manual remediation, không retry mù |
| DEL-07 | Primary DELETE 0 rows | Phân biệt already removed vs scope mismatch |
| DEL-08 | Tenant A/B có cùng numeric ID | Không xóa B khi yêu cầu A |
| DEL-09 | Record generation thay sau khi command tạo | Revalidate, không xóa record mới |
| DEL-10 | Hold hợp lệ được tạo khi job chờ | Không thực thi trái hold |
| DEL-11 | Hold service timeout | Không fail-open xóa; escalation |
| DEL-12 | Hold được tháo | Re-evaluate policy hiện hành |
| DEL-13 | Search index stale sau DB delete | Retry/remove/reindex và verify |
| DEL-14 | Replica lag | Không lặp DELETE primary vô ích |
| DEL-15 | Cache invalidation fails | Retain pending và retry đúng cache adapter |
| DEL-16 | CDN edge còn bản cũ | Kiểm chứng purge/TTL và scope |
| DEL-17 | Object delete marker còn versions | Version-aware lifecycle |
| DEL-18 | Preview/OCR còn sau xóa original | Trace derived copies |
| DEL-19 | Warehouse job submitted but pending | Poll job, không submit duplicate |
| DEL-20 | Materialized view chứa record cũ | Refresh/verify |
| DEL-21 | DLQ retention hết trong khi case còn pending | Nghĩa vụ không bị mất dấu |
| DEL-22 | Poison message schema sai | Quarantine/review chứ không loop vô hạn |
| DEL-23 | Retry storm sau vendor outage | Backoff/jitter/rate isolation |
| DEL-24 | Circuit breaker open | Durable backlog và alert |
| DEL-25 | DSAR nearing deadline | Escalation theo deadline thật |
| DEL-26 | Case có vendor ACK nhưng chưa executed | Không overall verified |
| DEL-27 | Vendor subprocessor còn dữ liệu | Follow-up theo chain/contract |
| DEL-28 | Backup snapshot trước khi record bị xóa | Restore reconciliation |
| DEL-29 | Restore vào staging có quyền rộng | Cô lập/quyền và cleanup |
| DEL-30 | Queue replay hồ sơ đã disposed | Không reintroduce |
| DEL-31 | Offline mobile sync hồ sơ cũ | Chặn hoặc xử lý theo policy hiện hành |
| DEL-32 | AI vector index còn chunk | Không xuất hiện trong retrieval test |
| DEL-33 | AI vendor không hỗ trợ subject delete trực tiếp | Ghi gap/legal remediation |
| DEL-34 | Logs chứa raw token trong retry diagnostics | Không copy secret |
| DEL-35 | Missing data copy inventory | Không overall PASS |
| DEL-36 | Adapter mất IAM permission | Correct owner/escalation, không admin bypass |
| DEL-37 | Policy version đổi giữa retries | Decision revalidation |
| DEL-38 | Command bị giao lặp 100 lần | Một outcome nghiệp vụ, không side effects |
| DEL-39 | Retry scheduler restart | Persisted state và đúng nextAt |
| DEL-40 | Backoff max reached | Escalate, case vẫn mở |
| DEL-41 | Invalid external subject mapping | Không xóa theo email đoán |
| DEL-42 | Controller/processor roles khác nhau | Đúng nghĩa vụ/chỉ dẫn từng bên |
| DEL-43 | File export từng được tải ngoài hệ thống | Ghi limitation và recipient workflow |
| DEL-44 | Legal hold được gắn sai quá rộng | Scope review, không giữ tất cả |
| DEL-45 | Data subject nhận thông báo "đã xóa" khi còn pending | Phản hồi không được nói sai |
| DEL-46 | Vendor API trả 404 do ID mapping sai | Không coi là verified tự động |
| DEL-47 | Exemption về retention có hiệu lực | Outcome phản ánh valid exception |
| DEL-48 | Một adapter trả SUCCESS nhưng verification lỗi | Giữ VERIFY_PENDING/UNKNOWN |
| DEL-49 | Warehouse chỉ xóa raw, derived table còn | Partial, không overall complete |
| DEL-50 | Tester không có quyền quét cloud account | COVERAGE_GAP, không PASS |

### 41.1. Vì sao cần cả test tích cực và tiêu cực?

Một hệ thống chỉ test “xóa thành công” sẽ không biết phản ứng khi **timeout sau commit, sai tenant, legal hold, vendor ACK, DLQ, restore**. Bài học cốt lõi của retry nằm ở **đường lỗi và ranh giới trạng thái**.

### 41.2. Dùng dữ liệu tổng hợp

Tạo **tenant A/B, fake identifiers, synthetic sensitive markers, fake vendors và snapshots thử**. Không xóa hoặc cố tình làm lộ hồ sơ người thật để thử failure injection.

## 42. Kiểm thử Given–When–Then cho những tình huống khó

### 42.1. Retry sau timeout mà vendor đã hoàn tất

~~~gherkin
Feature: Retried deletion remains safe

Scenario: Vendor executes deletion but response is lost
  Given a deletion decision is valid for synthetic subject A and tenant T
  And the vendor supports operation lookup by idempotency key
  When the first request is executed but its response is lost
  And the worker receives the same command again
  Then the worker reconciles the prior operation
  And no new deletion of a different subject is requested
  And the case records a verified outcome within its scope
~~~

### 42.2. Legal hold xuất hiện trước retry

~~~gherkin
Scenario: A valid new hold pauses a pending deletion task
  Given a deletion was authorized for synthetic data class X
  And the first attempt failed due to temporary network outage
  And a valid scoped legal hold becomes effective before retry
  When the retry worker evaluates the pending command
  Then the prohibited disposal is not executed
  And the case is marked for authorized hold review
  And unrelated data outside the hold scope is not retained merely because of it
~~~

### 42.3. Một adapter chưa xong không làm case đóng

~~~gherkin
Scenario: Partial deletion is not reported as full completion
  Given the primary DB outcome is verified removed
  And the search index outcome is verified removed
  And the external processor returns only accepted
  When the workflow calculates overall status
  Then the case remains partially completed or pending verification
  And the vendor task has a named owner and follow-up action
  And no response claims every relevant copy was verified deleted
~~~

### 42.4. DLQ không mất dấu nghĩa vụ

~~~gherkin
Scenario: Retry exhaustion leads to visible escalation
  Given a required adapter repeatedly returns a transient error
  And the bounded retry budget is exhausted
  When the worker moves the task to a controlled exception queue
  Then the deletion obligation remains open
  And its owner is notified with error class and case reference
  And raw personal data is not duplicated in the exception payload
~~~

### 42.5. Restore không làm sống lại record

~~~gherkin
Scenario: Restoring a backup cannot resurrect a disposed subject
  Given a synthetic subject was disposed under a valid decision
  And an older snapshot still contains the record
  When the snapshot is restored to an isolated environment
  Then the current privacy decision ledger is applied before service exposure
  And prohibited data is removed or restricted according to the decision
  And search, cache and event consumers are reconciled
~~~

## 43. Fault injection và chaos testing có trách nhiệm

Retry logic thường chỉ được chứng minh khi tạo lỗi có kiểm soát trong **test/staging**.

### 43.1. Những lỗi có thể mô phỏng

- Mất response sau khi adapter commit.
- Queue deliver trùng command.
- Worker crash ở nhiều checkpoint.
- Vendor HTTP 429/503 và Retry-After.
- DB deadlock/concurrency conflict.
- Search index lag.
- Object storage version cleanup thất bại.
- Partial batch execution.
- Policy/hold evaluator tạm mất khả dụng.
- External ID mapping trả ambiguous.
- Circuit breaker open.
- Hết retry budget.
- Feature flag thay giữa lúc chờ.
- Restore snapshot có dữ liệu đã disposed.
- Event replay từ schema cũ.
- Scanner không đủ quyền xác minh outcome.

### 43.2. Điểm đo khi test

- Đúng bản ghi/tenant nào bị ảnh hưởng?
- Có dữ liệu nào không đáng xóa bị mất?
- Có dữ liệu đã disposed bị tái xuất không?
- Có lệnh nào lặp tạo tác dụng phụ?
- Case status có trung thực?
- Evidence đủ trong phạm vi không?
- Retry có tôn trọng quota và deadline không?
- Logs có raw PII không?
- DLQ và owners có nhận task không?
- Recovery có làm hỏng backup/DR không?

### 43.3. Không phá hệ thống sản xuất để tạo kịch bản

Chỉ inject lỗi trong **môi trường và tài nguyên được phép**, dùng synthetic data, có rollback **của cấu hình thử** và kế hoạch bảo vệ hệ thống. Không mô phỏng bằng xóa thực tế dữ liệu người khác hoặc truy cập ngoài thẩm quyền.

## 44. Khi xóa thất bại trở thành sự cố quyền riêng tư

Không phải mọi lần retry là một **personal data breach**, nhưng một số lỗi có thể gây hậu quả rõ ràng cho cá nhân:

- Dữ liệu nhạy cảm tiếp tục hiển thị sau khi việc xử lý đáng lẽ phải bị hạn chế.
- Một bản export không được xóa và bị chia sẻ thêm cho người không có thẩm quyền.
- Search index trả hồ sơ đã disposed cho tenant khác.
- Backup restore khiến dữ liệu đã xóa bị phát lại tới vendor.
- Worker xóa nhầm chứng từ hoặc hồ sơ của người khác.
- Sai retention khiến logs chứa dữ liệu cá nhân còn lâu hơn được đánh giá.
- Queue chạy lại marketing event sau khi điều kiện xử lý thay đổi.
- Quy trình phản hồi quyền thông báo sai rằng yêu cầu đã hoàn tất.

### 44.1. Phân biệt các loại sự kiện

| Hiện tượng | Đánh giá ban đầu | Không được kết luận chỉ từ |
| --- | --- | --- |
| Timeout khi gọi DELETE | Reliability failure/unknown | HTTP timeout tự chứng minh dữ liệu còn hoặc mất |
| Vendor chậm xử lý yêu cầu | Rights/contract gap | “Vendor đang chậm” tự chứng minh có breach |
| Record vượt thời hạn giữ | Retention/privacy non-compliance risk | Chỉ có một timestamp không xét ngoại lệ |
| Record xóa nhầm | Integrity/availability/security risk | Không có tiết lộ nên “không nghiêm trọng” |
| Record bị public hoặc truy cập sai | Có thể là personal data breach theo luật áp dụng | Chỉ dựa trên label incident |
| Restore record đã disposed và tiếp tục chia sẻ | Có thể có xử lý trái phạm vi và sự cố | “Backup hợp lệ” tự loại trừ đánh giá |
| ACK nhưng không có proof | Evidence/verification gap | Chỉ từ ticket closed |

### 44.2. Luồng phản ứng

~~~mermaid
flowchart TD
    A[Deletion failure or unexpected outcome] --> B[Preserve safe minimal evidence]
    B --> C[Classify: transient/permanent/unknown/partial/wrong deletion]
    C --> D[Determine data, subject, tenant, copies and impact]
    D --> E[Contain active exposure or prevent unsafe retry]
    E --> F[Privacy/legal/security/owners evaluate obligations]
    F --> G[Repair root cause and reconcile all related copies]
    G --> H[Retest and verify]
    H --> I[Rights/customer/regulatory communication when required]
    I --> J[Close with limitations, evidence and prevention]
~~~

### 44.3. Đừng tự động xóa bằng chứng sự cố

Một log có thể cần lưu trong phạm vi điều tra/hold hợp lệ. Giảm số bản sao và bảo vệ quyền truy cập; **không phá chứng cứ** để “làm sạch KPI”.

### 44.4. Cần phân biệt containment với deletion

Thu hồi access token, tắt webhook, chặn index, cách ly bucket hoặc ngừng consumer có thể là hành động giảm rủi ro tức thời. Chúng **không tự chứng minh dữ liệu đã bị xóa**, nhưng có thể bảo vệ cá nhân trong khi remediation được thực hiện.

## 45. RACI: ai chịu trách nhiệm khi retry không thể tự khắc phục?

Một workflow deletion có thể liên quan nhiều người và pháp nhân. RACI dưới đây là **mẫu tham khảo**, không thay trách nhiệm pháp lý của controller/processor.

| Hoạt động | Data/business owner | Privacy/legal | Engineering/platform | Security/SRE | Vendor owner | Independent reviewer |
| --- | --- | --- | --- | --- | --- | --- |
| Xác định mục đích và phạm vi xóa | **A/R** | C/R | C | I | C | I |
| Xác minh yêu cầu quyền/ngoại lệ | C | **A/R** theo quy trình | C | C | C | I |
| Thiết kế adapter và retry | A cho năng lực | C | **R** | **R** | C | C |
| Legal hold evaluation | C | **A/R** theo thẩm quyền | R triển khai rule | C | C | I |
| Scoped command execution | A | C | **R** | R | C | I |
| Vendor request/escalation | A | C | C | C | **R** | I |
| Backup/restore reconciliation | A | C | **R** | **R** | C | C |
| Partial/unknown outcome review | A | C | **R** | R | R | C |
| Incident classification/notification | C | **R/A** theo vai trò | R | R | C | C |
| Per-system verification | A | C | **R** | R | R | C |
| Quyết định closure | **A** đúng thẩm quyền | C/R | C | C | C | C |
| Independent audit | I | C | C | C | C | **A/R** |

**A = Accountable, R = Responsible, C = Consulted, I = Informed.** Nếu một tình huống cần quyết định của controller, processor không thể tự thay vai trò pháp lý chỉ vì họ vận hành retry scheduler.

### 45.1. Không tự gán DPO là người bấm nút xóa

Trong trường hợp có DPO theo luật, cần tôn trọng vai trò tư vấn/giám sát và tính độc lập thích hợp. **Chủ thể có thẩm quyền quyết định và người thực thi kỹ thuật** phải được xác định theo quy trình.

### 45.2. SoD với thao tác rủi ro cao

Một operator không nên có đồng thời khả năng **tự phê duyệt thay scope, xóa dữ liệu production diện rộng và xóa dấu vết của mình** khi quy trình đòi kiểm tra độc lập. Có thể dùng **maker-checker, JIT, bounded approval và hậu kiểm** theo mức rủi ro.

### 45.3. Không cần người duyệt tay từng retry thông thường

Các retry của **một lệnh đã được phê duyệt, không đổi scope và có idempotency** có thể tự động nếu policy cho phép. Review thủ công dành cho **changed authorization, permanent errors, unknown effects, luật/hold conflict hoặc remediation không thể hoàn tác**.

## 46. Governance của retry policy và thay đổi hệ thống

Retry configuration là một phần của **privacy control plane**. Thay đổi từ 3 lần thử sang retry vô hạn có thể tạo rủi ro tải, retention backlog, duplicate side effects và đánh lừa monitoring.

### 46.1. Những thay đổi cần review

- Đổi phạm vi DELETE hoặc data product.
- Thay idempotency key computation.
- Thay policy evaluation/hold priority.
- Thêm vendor/adapter hoặc subprocessor.
- Đổi từ soft delete sang physical deletion.
- Bổ sung bulk-delete capability.
- Thay DB shard/tenant routing.
- Đổi queue retention/retry/DLQ rules.
- Đổi thời gian/điều kiện backoff và escalation.
- Đổi cách xác minh vendor/backup.
- Đổi backup retention hoặc restore workflow.
- Thêm AI index/feature store.
- Thêm field định danh hoặc free text vào command/log.
- Đổi policy effective date hoặc điều kiện legal hold.
- Đổi quyền operator/service account.
- Bật auto-replay cho DLQ cũ.
- Thêm location hoặc vùng xử lý bản sao.

### 46.2. CI/CD gate mẫu

~~~text
1. detect_deletion_scope_and_contract_changes()
2. validate_policy_and_role_dependencies()
3. compare_allowed_actions_against_prior_release()
4. verify_idempotency_and_dedupe_tests()
5. run_failure_injection_for_timeout_after_commit()
6. run_wrong_tenant_and_generation_tests()
7. run_hold_change_and_stale_decision_tests()
8. test_queue_DLQ_vendor_restore_paths()
9. confirm_sanitized_logging_and_monitoring()
10. bind_approval_to_build_and_policy_version()
11. block_release_on_unresolved_mandatory_failures()
~~~

### 46.3. Không tự nhận một CI PASS là bảo đảm pháp lý

CI kiểm thử các điều kiện đã được mô hình hóa. **Quyết định mục đích, căn cứ, ngoại lệ, quyền chủ thể và retention** vẫn cần người/đơn vị có thẩm quyền theo luật và quy trình.

## 47. Case study: nền tảng EduRelay xóa tài khoản nhưng còn các bản sao

### 47.1. Bối cảnh

**EduRelay** là nền tảng học đa tenant. Một khách hàng là trường **River Academy**. Giả định trong hoạt động quản lý học viên, River Academy quyết định một số mục đích và EduRelay xử lý theo chỉ dẫn; các hoạt động khác cần đánh giá role riêng.

Dữ liệu gồm:

- Profile, email, số điện thoại.
- Tiến độ học, điểm và bài nộp.
- Ticket hỗ trợ tiếp cận chứa nội dung có thể nhạy cảm.
- Logs và analytics events.
- Chứng chỉ, chứng từ thanh toán.
- AI gợi ý và chatbot.
- DSAR case records.

Hệ thống có primary PostgreSQL-like DB, read replica, Redis-like cache, search engine, event queue/DLQ, warehouse, object storage có versioning, vendor email, AI model provider và backup snapshots.

### 47.2. Yêu cầu thử

Một học viên được xác minh gửi yêu cầu xóa dữ liệu theo điều kiện được đánh giá. Quy trình quyết định **xóa một số nhóm dữ liệu và giữ có hạn chế một số nhóm khác do nghĩa vụ hợp lệ**, gắn với đúng tenant, subject và data products. Bài không giả định toàn bộ hồ sơ được phép/bắt buộc xóa ngay.

### 47.3. Kết quả lượt đầu

| Adapter | Hành vi | Outcome đúng |
| --- | --- | --- |
| Primary DB | Xóa thành công dữ liệu trong scope | VERIFIED_REMOVED nếu đã kiểm chứng |
| Read replica | Replication lag | PENDING_REPLICATION_VERIFY |
| Search | HTTP 503 | RETRY_SCHEDULED |
| Cache | Purge request accepted | ACKNOWLEDGED_PENDING_VERIFY |
| Object storage | Current object 404 nhưng old versions còn | PARTIAL_VERSION_LIFECYCLE |
| Warehouse | SQL job ID trả về, chưa hoàn tất | EXECUTING/VERIFY_PENDING |
| Email vendor | Connection timeout sau khi request gửi | UNKNOWN_REMOTE_STATE |
| AI index | Không có mapping từ source document | BLOCKED_MAPPING_REVIEW |
| Backup | Snapshot có dữ liệu cũ | MANAGED_BY_REVIEWED_LIFECYCLE |
| Finance archive | Nghĩa vụ lưu được xác minh | RETAINED_RESTRICTED_IF_VALID |
| Event DLQ | Một event cũ đang chờ replay | REPLAY_POLICY_CHECK_REQUIRED |

### 47.4. Sai lầm thiết kế ban đầu

API account-service nhận thành công từ primary, lập tức trả UI **“Đã xóa mọi dữ liệu của bạn”**. Retry worker được cài gọi lại mọi task lỗi mỗi 100ms; vendor bị throttle, DLQ tăng nhanh; một kỹ sư đổi service role thành admin để xóa warehouse; backup restore sau đó khiến profile hiện lại.

Từng sai lầm có bản chất khác:

- **Incorrect completion semantics**.
- **Retry storm/throttling**.
- **Authorization bypass**.
- **Missing copy lineage**.
- **Resurrection after restore**.
- **Insufficient evidence/rights communication**.

### 47.5. Thiết kế lại: decision rồi mới dispatch

~~~mermaid
flowchart TD
    A[Verified request and lawful review] --> B[Bounded disposition decision]
    B --> C[Copy graph and system obligations]
    C --> D[Durable outbox/commands]
    D --> E[Adapters with idempotent scoped operations]
    E --> F[Per-adapter outcomes]
    F --> G[Reconcile; retry transient only]
    G --> H[Legal/vendor review for blocks]
    H --> I[Verify; close or report accurate pending state]
    G --> I
~~~

### 47.6. Cách xử lý từng failure

**Search 503:** retry có giới hạn với jitter và test source/index document ID; sau khi phục hồi, kiểm tra index/query và rebuild path.

**Cache ACK:** không coi là đã purge; theo dõi propagation/TTL và tránh cache repopulate từ replica stale.

**Object versions:** kiểm tra delete markers, old versions, thumbnails, OCR/index, replication và retention lock; xử lý theo vòng đời/ngoại lệ đã đánh giá.

**Warehouse:** poll đúng job ID trước khi tạo job mới; xác minh raw/curated/views và khả năng backfill.

**Email vendor timeout:** tìm operation ID/idempotency key hoặc đối soát vendor; nếu không biết đã thực thi, đánh dấu unknown và dùng support escalation thay double-delete không an toàn.

**AI index mapping thiếu:** không xóa theo approximate name; xây source-to-vector mapping, hạn retrieval khi cần và remediation chuyên môn.

**Backup:** giữ theo lifecycle đã duyệt và kiểm tra restore reconcile; không delete all snapshots để đóng case.

**Finance:** không xóa nhầm record bắt buộc giữ, đồng thời giới hạn dùng ngoài nghĩa vụ.

**DLQ:** ngăn replay event trái điều kiện xử lý, có owner và deadline.

### 47.7. Cách báo trạng thái ra ngoài

Workflow quyền nên đưa **kết quả đúng luật và thực tế**, không chỉ phản ánh database chính. Một số bước có thể tiếp tục được theo dõi nội bộ, và nghĩa vụ phản hồi chính xác theo luật do controller/đơn vị có thẩm quyền quyết định.

### 47.8. Tiêu chí hoàn tất

- Mỗi **data class/subject/tenant/action** đã được quyết định hợp lệ.
- Các adapter trong scope có **verified outcome hoặc ngoại lệ hợp lệ**.
- Không có pending vendor operation bị che.
- Search/cache/warehouse không phục hồi dữ liệu trái policy.
- Backups được quản lý đúng vòng đời và đã thử restore.
- Logs/audit không chứa bản sao nhạy cảm thừa.
- Người dùng được phản hồi đúng điều kiện và thực tế.
- Unknown/limitations được ghi rõ với owner nếu chưa thể đóng.
- Có regression tests cho những failure đã xảy ra.

## 48. Case phụ: response vendor bị mất sau khi xóa

### 48.1. Tình huống

Email vendor nhận request xóa một contact; backend xóa thành công nhưng connection timeout trước khi response tới EduRelay. Worker ghi **TIMEOUT** và gửi lại một command không có idempotency key. Vendor lần hai hiểu là xóa contact ở namespace mới được cấp lại, gây sai lệch.

### 48.2. Phân tích

- **Outcome không xác định** sau request đầu, không phải đã xác minh fail.
- **External ID bị tái sử dụng** có thể làm duplicate request tác động record mới.
- **Không có operation lookup** khiến việc retry mù nguy hiểm.
- **Case status** phải phản ánh unknown và mở đường xác minh.

### 48.3. Giải pháp

1. Gắn scope immutable (tenant, subject generation, purpose, recipient).
2. Dùng vendor idempotency token hoặc operation ID khi hỗ trợ.
3. Khi timeout, query kết quả theo token trước retry.
4. Nếu API không hỗ trợ, thiết kế phương pháp verification/vendor coordination có quyền.
5. Không tự đổi lệnh thành xóa theo email hoặc tạo account admin.
6. Persist outcome và evidence.
7. Có escalation nếu chưa đủ thông tin trước mốc nghĩa vụ.

### 48.4. Bài học

**Timeout không cung cấp sự thật về dữ liệu ở đầu bên kia.** Kiểm tra trạng thái trước khi tạo một tác dụng phụ khác.

## 49. Case phụ: legal hold xuất hiện trong thời gian retry

### 49.1. Tình huống

Một dataset đã đủ điều kiện disposal. Worker xóa ở cache, nhưng primary bị timeout. Trong thời gian chờ, bộ phận pháp lý ban hành một **hold hợp lệ với phạm vi hẹp** đối với một bản ghi cần giữ. Retry worker chạy tiếp dưới decision cũ.

### 49.2. Hai nguy cơ đối nghịch

- **Xóa trái hold** nếu tiếp tục DELETE của record nằm trong phạm vi.
- **Giữ quá mức** nếu dừng toàn bộ việc xóa của mọi record không liên quan.

### 49.3. Thiết kế đúng

- Kiểm tra **decision/policy/hold version** trước retry action quan trọng.
- Dừng **đúng bản ghi trong hold scope** và ghi lý do.
- Cho những phần khác tiếp tục theo quyết định hợp lệ.
- Không cho operator tự override hold vì job quá hạn.
- Khi hold được giải phóng, re-evaluate và có thể tiếp tục disposal.
- Audit riêng những trường hợp đã xóa ở các adapter trước hold; legal/privacy đánh giá hậu quả nếu cần.
- Nếu cần phục hồi thông tin theo nghĩa vụ, không tự restore toàn bộ dataset ngoài scope.

### 49.4. Bài học

**Retry phải đi cùng quyền và thời điểm hợp lệ**, không chỉ giữ nguyên command và cố gắng làm xong.

## 50. Case phụ: xóa thành công rồi bị khôi phục từ snapshot

### 50.1. Tình huống

Một yêu cầu có outcome đã verified ở primary, search và vendor. Sau sự cố database, SRE restore snapshot cũ để khôi phục dịch vụ, nhưng không đưa privacy state ledger qua bước mở lại. Event bus phát **account.updated** vào analytics; người học nhận email từ hồ sơ đã disposed.

### 50.2. Chuỗi thất bại

~~~mermaid
flowchart TD
    A[Valid disposal completed] --> B[Backup predates disposal]
    B --> C[Restore directly to production]
    C --> D[Old data becomes queryable]
    D --> E[Event or CDC republished]
    E --> F[Search/analytics/vendor recreated copy]
    F --> G[Privacy incident review]
~~~

### 50.3. Hướng khắc phục

- Restore vào **isolated environment**.
- Nạp **privacy decisions/restrictions** còn hiệu lực từ nguồn được bảo vệ.
- Reconcile record/tenant/data generation trước khi mở truy cập.
- Kiểm tra **CDC, queue, search, cache, AI và vendor sync**.
- Áp policy để ngăn dùng lại dữ liệu trái điều kiện.
- Khi đã tái chia sẻ, đánh giá hậu quả và nghĩa vụ theo quy trình sự cố.
- Thêm test restore vào kế hoạch DR và retention.
- Có owner giữa privacy, SRE và data engineering.

### 50.4. Bài học

**Kết quả xóa chỉ bền vững nếu những đường tái tạo dữ liệu cũng tôn trọng nó**. Retry của DELETE không thay thế restore reconciliation.

## 51. Risk register tập trung vào failure/retry

| ID | Kịch bản | Hậu quả có thể với cá nhân | Kiểm soát chính |
| --- | --- | --- | --- |
| DR-01 | Timeout sau commit, command lặp không idempotent | Xóa nhầm hoặc tạo side effect | Idempotency + reconcile-first |
| DR-02 | Retry liên tục khi vendor 429 | Chậm nghĩa vụ của nhiều người | Backoff/jitter/fairness |
| DR-03 | Legal hold bị bypass | Mất chứng cứ hoặc nghĩa vụ | Versioned hold checks |
| DR-04 | Hold áp quá rộng | Dữ liệu bị giữ quá hạn | Scope/minimization/review |
| DR-05 | Sai external ID/tenant | Mất dữ liệu người khác | Identity/tenant binding |
| DR-06 | Primary xóa, search chưa xóa | Tiết lộ dữ liệu cũ | Copy graph/index adapter |
| DR-07 | DLQ không có owner | Nghĩa vụ bị quên | Durable case tracking/escalation |
| DR-08 | Vendor ACK bị tính là VERIFIED | Chủ thể bị thông báo sai | Outcome semantics |
| DR-09 | Backup restore hồi sinh record | Dữ liệu bị dùng/chia sẻ ngoài scope | Restore reconciliation |
| DR-10 | Snapshot xóa quá mức để xử lý DSAR | Mất dữ liệu cần giữ/DR | Backup policy/authorized review |
| DR-11 | Warehouse partition deletion sai | Mất hồ sơ tenant khác | Scoped query/generation checks |
| DR-12 | Queue replay marketing event cũ | Dùng dữ liệu sai điều kiện | Consumer purpose gate |
| DR-13 | AI vector chunk tồn tại sau xóa nguồn | Suy diễn/tiết lộ qua RAG | Source-linked vector deletion |
| DR-14 | Log retry chứa raw health_note | Tạo thêm bản sao nhạy cảm | Structured safe audit |
| DR-15 | Vendor thay API/retention | Delete request bỏ sót | Contract version/drift review |
| DR-16 | Không đủ coverage khi verify | Báo hoàn tất sai | Inventory and coverage gaps |
| DR-17 | Policy version thay nhưng task cũ chạy | Xóa/giữ sai điều kiện | Revalidation/version binding |
| DR-18 | Thao tác soft-delete không hết raw data | Dữ liệu tiếp tục xử lý | Physical/derived lifecycle |
| DR-19 | Người dùng nhận thông báo quá chắc chắn | Mất quyền kiểm soát, sai minh bạch | Accurate rights communication |
| DR-20 | Retry logic can thiệp legal hold | Mất bảo đảm pháp lý | SoD and legal exception handling |

### 51.1. Đánh giá hậu quả thay vì đếm exception

Một lỗi xóa **một record sức khỏe** trong hệ thống công khai có thể cần ưu tiên hơn một loạt task tổng hợp không có dữ liệu định danh. Xem **số người, mức nhạy cảm, khả năng truy cập, hậu quả, thời gian và khả năng thu hồi**.

### 51.2. Risk acceptance không thay luật

Nếu có nghĩa vụ xóa/hạn chế bắt buộc, một manager không thể chỉ ghi “risk accepted” để bỏ xử lý. Cần **remediation, biện pháp tạm và quyết định trong phạm vi thẩm quyền**, hoặc dừng hoạt động trái điều kiện.

## 52. Evidence package: chứng minh retry và xóa đã được xử lý

Một gói chứng cứ kỹ thuật/quản trị có thể gồm:

1. Case/decision reference.
2. Data product và nhóm chủ thể, không lưu raw profile.
3. Tenant và recipient scope.
4. Căn cứ/điều kiện và exception/hold evaluation ref.
5. Policy version và approval binding.
6. Copy graph/version đã dùng.
7. Các adapters bắt buộc và capability/limitations.
8. Command ID, idempotency key reference và attempts.
9. Error class và retry/exhaustion history.
10. Kết quả từng adapter: ACCEPTED, EXECUTED, VERIFIED, BLOCKED, UNKNOWN.
11. Bằng chứng read-after-delete/ledger/replication khi phù hợp.
12. Vendor confirmation và scope của bằng chứng.
13. Backup lifecycle/restore reconciliation result.
14. Hệ thống/copies chưa kiểm được, với owner.
15. Quyết định incident/rights communications khi cần.
16. Tình trạng remediation và regression tests.
17. Ngày giờ, môi trường và build/version.
18. Reviewer/approver theo thẩm quyền.
19. Hạn retention của chính evidence.
20. Trạng thái case cuối và giới hạn diễn giải.

### 52.1. Ví dụ YAML evidence không chứa raw PII

~~~yaml
deletion_case: synthetic-case-041
decision_ref: synthetic-approval-041
policy_version: 4
subject_scope_ref: protected_subject_mapping_041
tenant_ref: test_tenant_a
copy_inventory_ref: copygraph-v7
required_adapters:
  primary_db:
    state: VERIFIED_REMOVED
    evidence_ref: transaction_and_query_test_041
  search_index:
    state: VERIFIED_REMOVED
    attempts: 3
    last_error_class: TRANSIENT_DEPENDENCY_UNAVAILABLE
    evidence_ref: synthetic_index_query_041
  vendor_email:
    state: ACKNOWLEDGED_PENDING_EXECUTION
    attempts: 1
    operation_ref: protected_vendor_operation_041
  warehouse:
    state: VERIFIED_PURGED
  managed_backup:
    state: GOVERNED_BY_APPROVED_LIFECYCLE
    restore_reconciliation: TESTED_ON_SYNTHETIC_RECORDS
unknown_or_missing:
  - old_export_registry_pending_review
overall_state: PARTIALLY_COMPLETED
case_owner: privacy_operations
next_action: vendor_and_export_reconciliation
raw_personal_data_in_evidence: false
~~~

### 52.2. Không coi evidence_ref giả lập là chứng cứ thật

Trong hệ thống sản xuất, reference phải trỏ tới **log/report/config có thể kiểm tra và được bảo vệ**, không phải chuỗi placeholder.

### 52.3. Bằng chứng cũng có thể là dữ liệu cá nhân

Case ID, subject reference, người thao tác và ngày giờ có thể liên kết cá nhân. Cần **least privilege, data minimization, retention và audit** cho evidence store.

## 53. Checklist thiết kế cơ chế retry cho deletion workflow

### A. Quyết định và phạm vi

- [ ] Có nguồn xóa hợp lệ: retention, DSAR, vendor exit hoặc quyết định khác.
- [ ] Đã xác minh subject/thẩm quyền khi cần.
- [ ] Dữ liệu và mục đích được phân loại theo data class.
- [ ] Đã xét các nghĩa vụ giữ, hold và quyền hạn chế.
- [ ] Có exact scope: tenant, subject, data product, generation.
- [ ] Có owner và policy/decision version.
- [ ] Có copy inventory và adapter obligations.
- [ ] Có kết luận rõ trường hợp không xóa vì ngoại lệ hợp lệ.

### B. Retry safety

- [ ] Lỗi được phân loại transient/permanent/legal/unknown.
- [ ] Không retry mù khi response bị mất sau khả năng commit.
- [ ] Có idempotency key scoped, ổn định và được bảo vệ.
- [ ] Có durable state và dedupe/inbox hoặc tương đương.
- [ ] Có backoff, jitter, attempt cap và rate budget.
- [ ] Có Retry-After và quota handling phù hợp.
- [ ] Có circuit breaker và backlog không mất task.
- [ ] Có revalidation trước hành động rủi ro cao.
- [ ] Có policy version conflict handling.
- [ ] Có tenant fairness và escalation trước deadline risk.
- [ ] Không tự nâng quyền để vượt 403, hold hoặc version conflict.

### C. Xử lý phân tán

- [ ] Outbox/event publishing không mất lệnh sau crash.
- [ ] DLQ có owner, policy và retention riêng.
- [ ] Có partial outcome per adapter.
- [ ] Primary DB transaction và replica lag được xét.
- [ ] Cache/CDN purge và authorization đúng.
- [ ] Search/BI/materialized views đã được map.
- [ ] Object versions, previews và OCR copies được map.
- [ ] Queue/replay không tái tạo disposed record.
- [ ] AI vectors/chunks/features có source mapping.
- [ ] Vendor operation ID/status/limitations được ghi.
- [ ] Backup/restore reconcile privacy state.
- [ ] Dữ liệu local export/subprocessor gaps có owner.

### D. Verification và governance

- [ ] Accepted khác executed và verified.
- [ ] NOT_FOUND được diễn giải với đúng identity scope.
- [ ] Case không đóng khi còn mandatory adapter pending.
- [ ] Evidence tối thiểu không lưu raw hồ sơ/secret.
- [ ] Có monitoring deadline, DLQ, retry storm, unknown.
- [ ] Có coverage gaps và bản sao không đăng ký.
- [ ] Có incident/rights escalation và phản hồi chính xác.
- [ ] Có regression tests cho fail-after-commit, duplicate, hold, restore.
- [ ] Có policy review khi vendor/schema/region/retention đổi.
- [ ] Có owner và điều kiện đóng case được phê duyệt.

## 54. Những hiểu lầm cần tránh

| Hiểu lầm | Cách hiểu đúng |
| --- | --- |
| “HTTP DELETE trả 200 nghĩa là mọi bản sao đã được xóa.” | Có thể chỉ áp cho một endpoint/kho. |
| “Retry càng nhiều càng chắc thành công.” | Lỗi vĩnh viễn/hold không tự hết; retry storm làm tệ hơn. |
| “Timeout nghĩa là lệnh chưa đến bên nhận.” | Có thể đã commit nhưng response mất. |
| “HTTP 202 nghĩa là verified.” | Thường chỉ là accepted/asynchronous. |
| “HTTP 404 chắc chắn đã xóa đúng subject.” | Có thể sai ID/tenant/mapping. |
| “Mọi lỗi 409 đều nên retry.” | Có thể là legal hold/version conflict. |
| “HTTP 403 thì đổi sang admin token.” | Phải điều tra quyền, không bypass. |
| “Idempotency chỉ là retry DELETE cùng URL.” | Cần key và exact scope bất biến, ngữ nghĩa side effects. |
| “Một message queue đảm bảo exactly-once toàn hệ thống.” | DB/vendor và ACK windows vẫn tạo duplication. |
| “Đưa vào DLQ nghĩa là job đã kết thúc.” | Nghĩa vụ vẫn có thể còn. |
| “Xóa message DLQ là xử lý xong DSAR.” | DLQ không phải dữ liệu đích. |
| “Một cron job xóa DB đủ cho mọi data product.” | Cần copies, field/tenant policy và adapter. |
| “Soft delete bằng erasure.” | Raw data có thể còn và được truy cập. |
| “Dùng retry để vượt object retention lock.” | Cần đánh giá hold/nghĩa vụ và thẩm quyền. |
| “Nếu có legal hold thì giữ tất cả hồ sơ.” | Hold phải scope và có review. |
| “Xóa càng nhanh càng tốt dù mất backup.” | Cần đúng luật, an toàn và recovery. |
| “Backup không liên quan quyền xóa.” | Có thể hồi sinh dữ liệu nếu restore sai. |
| “Vừa restore thì cứ mở production rồi xóa sau.” | Cần reconciliation trước khi phục vụ khi cần. |
| “Vendor ACK đồng nghĩa đã xóa ở logs/backups.” | Yêu cầu evidence và scope rõ. |
| “GDPR yêu cầu mọi hệ thống xóa trong 24 giờ.” | Không có deadline chung như vậy cho mọi hoạt động. |
| “Một hash email là dữ liệu vô danh.” | Có thể liên kết/tái nhận dạng. |
| “Vectors không phải personal data nên bỏ qua.” | Embeddings/features có thể liên quan cá nhân. |
| “Xóa original thì thumbnail/index tự biến mất.” | Copies có lifecycle riêng. |
| “Xóa primary rồi rollback DB để sửa lỗi là được.” | Có thể hồi sinh dữ liệu đã disposed trái policy. |
| “Tăng quyền để sửa adapter nhanh là hợp lý.” | Nguy cơ xóa quá phạm vi và phá audit. |
| “Test happy path đủ.” | Retry cần fault injection, partial/unknown, restore. |
| “Test trên tài khoản thật sẽ thực tế hơn.” | Dùng synthetic data, không gây rủi ro người thật. |
| “Không còn trong UI nghĩa là không còn dữ liệu.” | Cache, warehouse, vendor có thể còn. |
| “Không thấy trong một query nghĩa là không còn.” | Cần đúng mapping, consistency và lineage. |
| “Mọi legal hold cần quyết định từ developer.” | Phải có thẩm quyền pháp lý/nghiệp vụ thích hợp. |
| “Một số adapter verified có thể báo toàn case complete.” | Overall phải dựa trên mọi obligation và ngoại lệ. |
| “Audit càng nhiều raw payload càng tốt.” | Tăng bản sao PII; ưu tiên metadata tối thiểu. |
| “Sự cố retry luôn là personal data breach.” | Cần đánh giá sự kiện và luật. |
| “Không có hacker thì không có rủi ro privacy.” | Sai retention, mục đích hoặc xóa nhầm vẫn gây hại. |
| “Một approval của tenant A áp được cho B.” | Quyền, contract, dữ liệu có thể khác. |
| “Policy version thay thì lệnh cũ tự đúng.” | Cần revalidation và version migration. |
| “Vô hiệu hóa circuit breaker sẽ hoàn thành nhanh hơn.” | Có thể làm vendor quá tải, backlog nặng hơn. |
| “Retry budget hết tức là xóa nghĩa vụ.” | Phải chuyển remediation/escalation có owner. |
| “Rút lựa chọn nghĩa là xóa mọi dữ liệu trong mọi trường hợp.” | Cần phân biệt purposes và obligations. |
| “Một vendor có DPA thì không cần test.” | Contract không chứng minh payload/outcome thực. |

## 55. Câu hỏi tự kiểm tra

**Câu 1.** Worker gọi vendor DELETE, vendor có thể đã xử lý nhưng response timeout. Bước tiếp theo?

**Gợi ý:** Chuyển UNKNOWN, tra operation/idempotency hoặc reconcile trước khi retry.

**Câu 2.** Vì sao exponential backoff cần jitter khi hàng nghìn jobs cùng lỗi?

**Gợi ý:** Phân tán request, tránh đồng loạt tạo retry storm.

**Câu 3.** Khi adapter trả 403, vì sao không nên đổi ngay sang admin token?

**Gợi ý:** Có thể vượt quyền/tenant/hold; cần phân loại nguyên nhân và thẩm quyền.

**Câu 4.** Một job xóa primary thành công nhưng index bị 503. Trạng thái tổng?

**Gợi ý:** Partial/pending cho tới khi index đúng scope được xử lý và verify.

**Câu 5.** DLQ chứa command xóa đã quá số lần retry. Có thể đánh dấu DSAR hoàn tất?

**Gợi ý:** Không. Đó là nghĩa vụ chưa được xác minh, cần owner/escalation.

**Câu 6.** Tại sao idempotency key chỉ gồm email không đủ?

**Gợi ý:** Email đổi/tái sử dụng, thiếu tenant/decision/action/generation, có dữ liệu cá nhân trong key.

**Câu 7.** HTTP 202 trong vendor API chứng minh điều gì?

**Gợi ý:** Thường là accepted, chưa chắc executed/verified; xem API contract.

**Câu 8.** Một legal hold được ban hành sau khi command tạo nhưng trước retry. Cần gì?

**Gợi ý:** Revalidate hold/policy và pause đúng scope.

**Câu 9.** Backup snapshot cũ chứa dữ liệu đã xóa. Có phải phải xóa tức thì toàn bộ snapshot?

**Gợi ý:** Phụ thuộc luật, công nghệ, approved backup lifecycle; cần restore reconciliation và quyền phù hợp.

**Câu 10.** Vì sao NOT_FOUND không luôn là success?

**Gợi ý:** Có thể sai ID mapping/tenant, record thật vẫn tồn tại.

**Câu 11.** Tại sao dùng transactional outbox giúp giảm mất deletion event?

**Gợi ý:** Business state và outbox được ghi cùng transaction khi thích hợp; publisher có retry.

**Câu 12.** Outbox có tự đảm bảo exactly-once end-to-end không?

**Gợi ý:** Không. Publish/redelivery/remote API có cửa sổ lặp; cần idempotent consumer.

**Câu 13.** Search index xóa document nhưng reindex từ raw archive đưa nó trở lại. Cần sửa gì?

**Gợi ý:** Privacy state ledger, source-aware ingestion và lineage; không chỉ retry index delete.

**Câu 14.** Một vendor trả ACK nhưng không trả proof, nên lưu outcome gì?

**Gợi ý:** Acknowledged/pending verification và rõ giới hạn.

**Câu 15.** Có thể đưa full hồ sơ vào DLQ để debug không?

**Gợi ý:** Không mặc định; làm tăng bản sao PII; dùng metadata/case refs tổng hợp.

**Câu 16.** Xóa tài khoản có làm chứng từ tài chính đang phải giữ hợp lệ tự được xóa không?

**Gợi ý:** Không. Xem các data classes, obligations và restriction.

**Câu 17.** Khi queue replay event sau thay đổi điều kiện xử lý, cần xem gì?

**Gợi ý:** Purpose/current rights/policy và consumer gate.

**Câu 18.** AI vector index không lưu email có cần xem xóa không?

**Gợi ý:** Có thể, nếu embeddings/chunks liên kết hoặc suy diễn cá nhân.

**Câu 19.** Tại sao test fault injection nên dùng tenant giả A/B?

**Gợi ý:** Thử cross-tenant và retry safety mà không gây hại dữ liệu người thật.

**Câu 20.** Một case còn một adapter UNKNOWN nhưng UI hiển thị COMPLETED có vấn đề gì?

**Gợi ý:** Sai semantics và thông tin; cần reconcile/escalation và phản hồi đúng luật.

**Câu 21.** Khi hết retry attempts, quy trình đúng là gì?

**Gợi ý:** Durable escalation/manual remediation, case còn mở và có deadline owner.

**Câu 22.** Vì sao không dùng cùng một retry policy cho mọi hệ thống?

**Gợi ý:** Rate limits, idempotency, consistency, deletion capability, nghĩa vụ và tác động khác nhau.

## 56. Bài tập tổng hợp: thiết kế DeleteRescue cho nền tảng CampusCloud

**Bối cảnh giả định:** **CampusCloud** phục vụ nhiều trường và doanh nghiệp; trong một nhóm hoạt động, trường được đánh giá là controller và CampusCloud xử lý theo chỉ dẫn. Các luồng khác cần đánh giá vai trò riêng. Dữ liệu gồm email, hồ sơ học viên, tiến độ, điểm, chứng chỉ, tài liệu bài nộp, hỗ trợ tiếp cận có thể nhạy cảm, ticket, analytics, AI gợi ý, security logs và chứng từ thanh toán.

Hệ thống có:

1. Profile service và relational DB chính.
2. Read replicas nhiều vùng.
3. Redis-like cache và CDN.
4. Search engine.
5. Object storage, versioning, thumbnails và OCR.
6. Queue/event bus, retry workers và DLQ.
7. Analytics warehouse và BI exports.
8. Model API, vector store và feature store.
9. Email provider và support SaaS.
10. Backup, PITR và DR environment.
11. IAM/authorization, policy registry, legal hold service.
12. DSAR/rights workflow và incident management.
13. Một vài controller/tenant có điều kiện luật/hợp đồng khác nhau.

### Các lỗi cần giải quyết

- Backend trả success ngay khi primary xóa xong.
- Vendor timeout sau khi nhận lệnh xóa nhưng không có operation lookup.
- Retry worker gửi lại không có idempotency key.
- Search xóa bất đồng bộ, UI còn thấy snippet.
- Replica lag và cache refresh từ replica cũ.
- Object delete marker còn nhiều versions/preview.
- DLQ giữ message xóa failed không có owner.
- Warehouse delete job cần compaction và materialized view refresh.
- AI vector index không có source-document IDs.
- Vendor chỉ trả “request accepted” qua email.
- Một queue replay dữ liệu đã disposed.
- Legal hold mới xuất hiện trong khi deletion job chờ.
- Một tenant khác có numeric ID trùng.
- Backup restore hồi sinh dữ liệu học viên.
- Incident log chứa raw email, support_note và access token giả.
- Finance records có nghĩa vụ giữ riêng.
- Thay policy v4 nhưng job cũ còn dùng version v3.
- Retry storm làm vendor rate limit.
- Một subprocessor mới lưu delivery history ngoài danh mục.
- Scanner không thấy một cloud account.
- DSAR case nearing statutory response deadline nhưng chưa có escalation.

### Nhiệm vụ

1. **Scope và role:** Xác định nguồn quyết định xóa, loại dữ liệu, controller/processor roles và thẩm quyền.
2. **Legal assessment:** Xác định các điều kiện và ngoại lệ cần kiểm tra, không tự đặt một deadline chung.
3. **Copy graph:** Vẽ các bản sao từ primary đến index, cache, queue, warehouse, AI, file, vendor và backup.
4. **Command contract:** Đề xuất schema gồm decision, action, tenant, subject, generation, policy version và idempotency.
5. **Idempotency:** Chứng minh cùng lệnh gọi lặp nhiều lần không gây side effects.
6. **Unknown remote state:** Thiết kế xử lý timeout sau commit khi vendor thiếu operation lookup.
7. **Error taxonomy:** Phân lớp transient, permanent, legal, authorization, unknown, partial và evidence gaps.
8. **Retry strategy:** Chọn backoff/jitter/rate cap/attempt limit theo những điều kiện đã cho, giải thích tradeoffs.
9. **Circuit breaker:** Xác định khi nào mở và cách giữ durable backlog.
10. **Outbox/inbox:** Thiết kế event publication và deduplication qua crash windows.
11. **DLQ:** Tạo owner, escalation, retention và safe replay policy.
12. **State machine:** Vẽ trạng thái cấp case và per-adapter.
13. **Primary & replica:** Xử lý concurrent update, DELETE 0 rows, replication lag.
14. **Search & cache:** Ngăn stale response và reindex từ source cũ.
15. **Object storage:** Xử lý object versions, thumbnail, OCR, CDN và backup.
16. **Warehouse:** Poll job, kiểm tra partition, views, backfill và exports.
17. **AI:** Dùng source-to-vector mapping, xử lý inference logs và vendor obligations.
18. **Vendor:** Xây quy trình ACK/executed/verified và processor/subprocessor follow-up.
19. **Backup:** Thiết kế restore isolation và reconciliation với privacy state ledger.
20. **Legal hold:** Dừng đúng scope khi hold mới xuất hiện, không giữ mọi data.
21. **DSAR:** Tách decision, execution, proof, rights response và deadline escalation.
22. **Evidence:** Tạo report không lưu raw PII và nêu unknown/limitations.
23. **Monitoring:** Chọn ít nhất mười KPI về retry backlog, outcomes, vendor delays, resurrection và coverage.
24. **Test plan:** Viết tối thiểu 25 test, có timeout-after-commit, duplicate, wrong tenant, version change, restore và DLQ.
25. **Fault injection:** Mô phỏng worker crash ở ba checkpoint và chứng minh không mất case.
26. **RACI:** Phân vai data owner, privacy/legal, platform, security, vendor và reviewer.
27. **Incident drill:** Đánh giá hồ sơ đã disposed bị restore rồi gửi sang email vendor.
28. **Go/no-go:** Xác định điều kiện chặn phát hành nếu retry không an toàn hoặc thiếu rights/hold controls.
29. **Recovery plan:** Khi vendor API không hỗ trợ verify, đề xuất phương án evidence/contract/remediation.
30. **Reflection:** Tại sao không thu/chia sẻ dữ liệu thừa ngay từ đầu làm retry deletion đơn giản hơn?

### Sản phẩm bàn giao gợi ý

- **Một sơ đồ sequence/failure workflow** từ trigger tới verification.
- **Một YAML/JSON deletion command contract** và định nghĩa idempotency key.
- **Một error classification và retry decision table**.
- **Một state machine** cho case và per-adapter.
- **Một ma trận copy–adapter–outcome–evidence**.
- **Một incident/runbook** cho timeout vendor và restore resurrection.
- **Một bộ kiểm thử Given–When–Then** với synthetic tenants.
- **Một dashboard KPI** chỉ chứa metadata an toàn.
- **Một RACI và risk register**.
- **Một kết luận Go/No-go** có owner, lý do và hạn chế.

### Tiêu chí đạt

Bài làm đạt khi một lệnh xóa **được quyết định hợp lệ, ràng buộc chính xác dữ liệu và tenant, thực thi an toàn khi lặp, có retry giới hạn và biết dừng khi lỗi không tự hồi phục**; các hệ thống liên quan có outcome đúng nghĩa, **ACK và UNKNOWN không bị gọi là VERIFIED**; legal hold/retention được tôn trọng; **replay/restore không làm tái xuất dữ liệu trái quyết định**; mọi nhiệm vụ chưa hoàn thành còn owner và escalation; bằng chứng đủ để giải trình nhưng không tạo thêm bản sao dữ liệu cá nhân thừa.

## 57. Ghi nhớ

**Xóa thất bại và cơ chế retry** không chỉ là kỹ thuật gửi lại HTTP request. Đó là một phần của quản trị **quyền riêng tư, vòng đời dữ liệu và độ tin cậy của hệ thống phân tán**. Cần biết **dữ liệu nào được xóa theo quyết định nào, tại những bản sao nào, với điều kiện gì và kết quả có được xác minh đúng phạm vi hay không**.

Cách tiếp cận quan trọng là **phân loại lỗi trước khi retry**: lỗi tạm thời có thể dùng backoff/jitter và giới hạn; lỗi pháp lý/quyền/schema cần review; timeout với kết quả không xác định cần **reconciliation trước thao tác lặp**. Mỗi deletion command cần **scope, policy/decision version, identity binding và idempotency**, được giao qua durable workflow với trạng thái per-adapter, DLQ có owner, monitoring deadline và evidence tối thiểu.

**Không đồng nhất request accepted với đã xóa; không coi NOT_FOUND là bằng chứng khi ID sai; không dùng retry để vượt legal hold; không tăng quyền để che lỗi; không xóa bừa backup hợp lệ; không để dữ liệu đã disposed hồi sinh từ restore hoặc replay.** Hãy xem primary, replica, cache, search, object versions, event queues, warehouse, AI, vendor/subprocessor và backup như một **đồ thị nghĩa vụ** cần được đối soát.

Đích đến không phải một nút “retry until green”, mà là **khả năng thực hiện đúng quyết định xóa, không gây thêm tổn hại khi có lỗi, và có bằng chứng minh bạch rằng tất cả những hệ thống thuộc phạm vi đã được xử lý phù hợp** — kể cả khi mạng, nhà cung cấp hoặc hạ tầng gặp sự cố.





