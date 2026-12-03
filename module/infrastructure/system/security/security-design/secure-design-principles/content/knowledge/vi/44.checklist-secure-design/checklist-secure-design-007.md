# Checklist resilience, audit và observability

> **Chương:** Checklist secure design  
> **Mô-đun:** SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES  
> **Trọng tâm:** Vận dụng đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ hệ thống; xác định ranh giới tin cậy, giảm bề mặt tấn công và đánh giá quyết định kiến trúc trước khi triển khai.

## 1. Vì sao resilience, audit và observability phải được review cùng nhau?

Một hệ thống có thể bảo vệ tốt đường truy cập bình thường nhưng mất an toàn khi dịch vụ phụ thuộc không phản hồi, khi một message được xử lý lại, khi bản sao dữ liệu được phục hồi hoặc khi nhân viên hỗ trợ dùng quyền đặc biệt. Có trường hợp API trả mã lỗi đúng nhưng database đã thay trạng thái; cũng có hệ thống ghi log rất nhiều nhưng không thể xác định **ai** đã cấp quyền, **theo policy nào** và **có tạo side effect ngoài quyền hay không**.

Ba nhóm năng lực liên quan mật thiết nhưng không đồng nhất:

- **Resilience (khả năng chống chịu và phục hồi):** duy trì hoặc khôi phục chức năng thiết yếu khi thành phần lỗi, tải tăng, mạng chập chờn hay thao tác được thực hiện lại, đồng thời **giữ các bất biến bảo mật**.
- **Audit (khả năng kiểm toán):** cung cấp bằng chứng đáng tin về hành động, danh tính, quyết định, thay đổi quyền và kết quả; hỗ trợ truy cứu trách nhiệm, điều tra và đối soát.
- **Observability (khả năng quan sát):** cho phép suy luận trạng thái bên trong từ metrics, logs, traces, events và kiểm tra chủ động; phát hiện sớm lỗi hoặc bất thường để hành động.

**Bài học cốt lõi:** dịch vụ "vẫn trả 200" không chắc là resilient, nhật ký dày đặc không chắc là audit hữu ích và dashboard đẹp không chắc là observability tốt. Cần **bất biến, kiểm soát, chỉ số, giới hạn và bằng chứng thử nghiệm**.

Bài này là checklist phục vụ **thiết kế trước triển khai**, đánh giá thay đổi kiến trúc và nghiệm thu sau triển khai; không thay kiểm toán độc lập hoặc Content QA ở giai đoạn tiếp theo.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Viết các bất biến resilience và security cho thao tác quan trọng.
2. Thiết kế timeout, retry, backoff, idempotency, bulkhead, rate limit và graceful degradation không tạo bypass.
3. Xác định RTO/RPO, phương án backup/restore, khả năng xử lý partial failure và sự phụ thuộc giữa service.
4. Lập ma trận sự kiện audit có chủ thể, hành động, đối tượng, kết quả và nguồn chính sách.
5. Thiết kế log/metric/trace hữu ích nhưng không thu thập token, secret hoặc dữ liệu nhạy cảm ngoài nhu cầu.
6. Gắn alert với hành động khôi phục, giới hạn quyền và người chịu trách nhiệm.
7. Dùng negative tests, fault injection và diễn tập khôi phục để xác minh thiết kế.
8. Đưa ra quyết định PASS, FAIL hoặc NEEDS_EVIDENCE có căn cứ trước release.

## 2. Phạm vi và ranh giới áp dụng

Resilience, audit và observability phải bao phủ **mọi đường đến tài sản hoặc side effect quan trọng**, không chỉ request HTTP đồng bộ.

| Miền | Ví dụ | Failure mode cần xét |
|---|---|---|
| Client → Gateway | Đăng nhập, kích hoạt khóa học, xem tài liệu | Timeout, retry, sai token, rate limit |
| Gateway → Service | Identity propagation, quyền theo resource | Service bypass gateway, PDP unavailable |
| Service → Database | Ghi quyền học, cập nhật điểm | Deadlock, connection pool cạn, commit-unknown |
| Service → Broker | Outbox và sự kiện thanh toán | Publish lỗi, delivery trùng, thứ tự đảo |
| Consumer → Side effect | Gửi email, cấp entitlement | Retry storm, duplicate event, poison message |
| Service → Secret/KMS/IdP | Xác minh chữ ký, lấy credential | Key không sẵn sàng, policy stale, rotate lỗi |
| Service → Object storage | Export, signed URL, backup | Upload một phần, quyền sai tenant, mất object |
| Admin/Support → Control plane | Đổi vai trò, break-glass | Thiếu approval, audit bị bỏ qua |
| CI/CD → Runtime | Deploy, migration, policy update | Artifact sai, rollback không tương thích |
| Monitoring → Response | Alert, incident mitigation | Blind spot, alert overload, log pipeline down |
| Backup → Restore | Bảo toàn dữ liệu và phục hồi | Backup không thể đọc, mất khóa, restore sai tenant |

Phải ghi rõ **phạm vi đã review**: môi trường, phiên bản build, vùng triển khai, loại dữ liệu, ranh giới tin cậy, các phụ thuộc và tác vụ định kỳ. Không nên tuyên bố "toàn hệ thống resilient" nếu chỉ thử một API trong staging.

## 3. Phân biệt security invariant, SLO, RTO và RPO

Các khái niệm này bổ sung cho nhau, không thể dùng thay thế.

| Thành phần | Câu hỏi | Ví dụ |
|---|---|---|
| **Security invariant** | Điều gì tuyệt đối không được xảy ra trong mô hình đã chọn? | Không cấp quyền học khi chưa có thanh toán/ngoại lệ hợp lệ |
| **Availability SLO** | Mức thành công/độ trễ mong muốn trong cửa sổ đo? | Tỷ lệ yêu cầu hợp lệ thành công được định nghĩa theo chính sách |
| **Latency SLO** | Bao nhiêu phần trăm request cần phản hồi dưới ngưỡng? | p95 latency của truy vấn enrollment |
| **RTO** | Thời gian tối đa được chấp nhận để khôi phục dịch vụ sau gián đoạn? | Thời gian phục hồi chức năng ghi danh |
| **RPO** | Mức dữ liệu được phép mất theo thời điểm khi xảy ra sự cố? | Sai lệch dữ liệu tối đa được chấp nhận sau failover |
| **Recovery integrity** | Sau restore, dữ liệu/quyền có còn chính xác và nhất quán? | Không phục hồi quyền admin đã bị thu hồi một cách trái policy |
| **Audit assurance** | Có thể chứng minh ai làm gì, khi nào, với kết quả nào? | Quyết định grant có actor, approver, policy version |
| **Detection objective** | Mất bao lâu để phát hiện sự cố quan trọng? | Thời gian từ khi xuất hiện lỗi authz đến alert hữu ích |

**RTO/RPO không tự động mô tả bảo mật.** Một backup được khôi phục nhanh nhưng bỏ qua quy tắc tenant hoặc hồi sinh credential bị thu hồi vẫn có thể vi phạm invariant. Ngược lại, từ chối một thao tác nhạy cảm trong lúc PDP lỗi có thể ảnh hưởng availability nhưng giữ an toàn.

### Checklist đặt tiêu chí

- [ ] Đã phân loại chức năng: critical, important, noncritical theo tác động kinh doanh/bảo mật.
- [ ] Mỗi chức năng nhạy cảm có invariant riêng, không dùng câu "luôn an toàn" chung chung.
- [ ] RTO/RPO được nêu theo **loại dữ liệu** và **chức năng**, không giả định mọi service giống nhau.
- [ ] Có SLI/SLO cụ thể và định nghĩa request hợp lệ, lỗi client, lỗi server.
- [ ] Có mức mất dữ liệu và tính toàn vẹn chấp nhận được sau failover, backup/restore.
- [ ] Có người chịu trách nhiệm phê duyệt rủi ro còn lại và ngưỡng dừng release.

## 4. Case study xuyên suốt: cấp quyền học sau thanh toán

Hệ thống LearningHub phục vụ tenant `school-a` và `school-b`. Khi payment provider phát webhook xác nhận thanh toán, `payment-adapter` kiểm tra chữ ký rồi ghi sự kiện. `enrollment-consumer` đối chiếu order và kích hoạt enrollment trong PostgreSQL; `notification-worker` gửi thư xác nhận.

```mermaid
flowchart LR
  U["Học viên"] -->|HTTPS| A["Enrollment API"]
  P["Payment provider"] -->|Webhook signed| W["Webhook adapter"]
  W --> Q[("Message broker")]
  Q --> C["Enrollment consumer"]
  C -->|Verified payment state| S["Payment service"]
  C -->|Atomic update| D[("Enrollment DB")]
  D --> O[("Outbox")]
  O --> N["Notification worker"]
  A --> D
  I["IdP / PDP"] -.-> A
  I -.-> C
  M["Secret manager / KMS"] -.-> W
  T["Metrics / traces / audit"] -.-> A
  T -.-> W
  T -.-> C
```

**Các trường hợp cần kiểm tra:**

1. Webhook được gửi lại sau timeout.
2. Broker giao cùng message hai lần hoặc sai thứ tự.
3. Consumer crash sau commit nhưng trước ACK.
4. Payment service timeout; chưa thể xác minh settled payment.
5. PDP không khả dụng khi actor yêu cầu xuất bảng điểm.
6. Database failover làm mất kết nối đang thực hiện transaction.
7. Secret phiên bản cũ bị thu hồi trong quá trình rotate.
8. Một tenant gửi nhiều job gây nghẽn worker pool dùng chung.
9. Audit pipeline chậm làm workflow nhạy cảm không thể ghi dấu vết.
10. Người hỗ trợ dùng break-glass để sửa enrollment; cần phê duyệt, phạm vi và audit.
11. Backup được khôi phục nhưng không đồng bộ với event/side effect ở hệ thống ngoài.
12. Log từ upstream chứa token hoặc thông tin thanh toán nhạy cảm.

Bất biến mẫu: **không có enrollment trả phí nào được kích hoạt nếu thiếu thanh toán đã xác minh đúng order/tenant/student hoặc ngoại lệ miễn phí được phê duyệt; cùng một lệnh nghiệp vụ không tạo grant và sự kiện nghiệp vụ trùng ngoài hợp đồng.**

## 5. Mẫu hồ sơ đánh giá cho từng critical flow

Trước khi đi vào checklist chi tiết, tạo một hồ sơ tối thiểu:

```yaml
flow_id: enrollment.activate
owner: Enrollment team
data_classification: restricted
entrypoints:
  - signed_payment_webhook
  - authorized_admin_exception
side_effects:
  - enrollment_status_update
  - durable_outbox_event
security_invariants:
  - verified_payment_or_approved_exception
  - tenant_and_resource_authorization
  - no_duplicate_entitlement
dependencies:
  - payment_state
  - policy_decision
  - enrollment_database
  - message_broker
recovery_targets:
  rto: "approved-by-service-owner"
  rpo: "approved-by-data-owner"
audit_events:
  - enrollment_activation_decided
  - entitlement_changed
tests:
  - duplicate_delivery
  - pdp_timeout
  - database_commit_unknown
  - cross_tenant_attempt
status: needs_evidence
```

Đây là mẫu **dữ liệu minh họa**, không phải cấu hình triển khai hoặc YAML metadata của bài học. Những giá trị target phải được tổ chức phê duyệt theo nhu cầu cụ thể; không tự bịa con số RTO/RPO cho hệ thống thực.

Một hồ sơ đủ mạnh cho phép đi từ **rủi ro** → **invariant** → **control** → **test** → **evidence** → **owner**.

## 6. Checklist resilience: kiểm soát dependency và timeout

Timeout là ranh giới ngăn một dependency lỗi giữ tài nguyên vô hạn. Nhưng timeout không chứng minh thao tác đã thất bại: service ngoài có thể đã commit trước khi mất response.

### Câu hỏi thiết kế

- Mỗi network call có timeout kết nối/đọc/tổng thời gian phù hợp không?
- Timeout có được phân bổ trong **end-to-end deadline** hay mỗi hop tự chờ quá lâu?
- Sau timeout, hệ thống phân biệt **đã từ chối**, **không phản hồi** và **kết quả chưa rõ** không?
- Có giới hạn concurrency và connection pool để ngăn exhaustion không?
- Khi phụ thuộc mất kết nối, có đường an toàn nào hoạt động từ dữ liệu đã xác minh?
- Các lần retry có làm quá tải dependency đang phục hồi không?
- Có mối phụ thuộc vòng khiến service A/B chờ nhau hoặc khuếch đại lỗi không?

### Checklist nghiệm thu

- [ ] Có timeout và deadline cho HTTP/RPC, database, queue, secret/KMS và I/O ngoài.
- [ ] Deadline tổng không vượt quá mục tiêu trải nghiệm/hạ tầng một cách không kiểm soát.
- [ ] Timeout không được diễn giải thành ALLOW hoặc "đã thanh toán".
- [ ] Có retry budget và backoff; không retry vô hạn ngay trong request đồng bộ.
- [ ] Có kiểm soát pool/concurrency; thread hoặc connection bị kẹt không chặn mọi người dùng.
- [ ] Có trạng thái pending/operation ID hoặc idempotency để xử lý commit-unknown.
- [ ] Có test khi dependency chậm, đóng kết nối và trả response không hợp lệ.
- [ ] Có metrics số lần timeout, latency, retry, queue depth và downstream errors.

## 7. Checklist retries, backoff và idempotency

Retry giúp chống lỗi tạm thời, nhưng cũng có thể tạo side effect trùng hoặc gây retry storm.

| Mẫu retry | Rủi ro | Điều kiện an toàn |
|---|---|---|
| GET chỉ đọc | Thường retry dễ hơn | Thật sự không tạo side effect, giới hạn backoff |
| POST tạo enrollment | Có thể tạo bản ghi/sự kiện trùng | Idempotency key và unique business constraint |
| Payment/refund | Có thể tạo tác động tài chính lặp | Hợp đồng idempotency với provider và reconciliation |
| Message consumer | Có thể nhận event hơn một lần | Dedupe/inbox, transaction, ACK có kiểm soát |
| Secret/KMS operation | Có thể vượt quota hoặc dùng key sai version | Retry có giới hạn, xác minh identity/key purpose |
| Admin change | Có thể lặp thao tác tăng quyền | Operation ID, approval/evidence binding, conflict handling |

### Checklist

- [ ] Đã liệt kê operation nào an toàn khi retry và operation nào bắt buộc idempotent.
- [ ] Retry chỉ áp dụng với lỗi tạm thời được phân loại, không retry mọi `4xx`.
- [ ] Dùng exponential backoff có jitter, giới hạn số lần và thời gian.
- [ ] Cấu hình retry ở nhiều tầng (client, gateway, service, SDK) không nhân tổng số lần ngoài kiểm soát.
- [ ] Idempotency key gắn với tenant/principal/operation và request digest theo hợp đồng.
- [ ] Key trùng nhưng payload khác bị xử lý conflict, không tạo operation mới.
- [ ] Business invariant vẫn giữ khi attacker gửi **key khác nhau** cho cùng order.
- [ ] Retry sau commit-unknown có thể truy vấn kết quả cũ hoặc operation status.
- [ ] Retry/DLQ của event không tạo side effect hoặc notification trái hợp đồng.

**Tính idempotent tại API không tự đảm bảo cả workflow idempotent.** Một DB update thành công nhưng email/webhook downstream bị gọi lại vẫn có thể gây hậu quả trùng. Cần thiết kế theo từng side effect.

## 8. Checklist transaction, outbox và partial failure

Một workflow nhiều hệ thống không trở thành một transaction nguyên tử chỉ vì code đặt trong một hàm.

### Anti-pattern

```typescript
// Chống chỉ định nếu kết quả phải nhất quán:
await db.activateEnrollment(enrollmentId);
await broker.publish("enrollment.activated", { enrollmentId });
return { ok: true };
```

Nếu DB commit nhưng broker lỗi, quyền học đã thay mà sự kiện bị mất. Nếu client retry khi response bị mất, có thể phát event hai lần.

### Thiết kế đề xuất

```mermaid
sequenceDiagram
  participant C as Client/Consumer
  participant A as Enrollment Service
  participant D as Database
  participant W as Outbox Worker
  participant Q as Broker
  C->>A: Command + idempotency context
  A->>A: Authenticate + authorize + verify business state
  A->>D: Transaction: state + idempotency + outbox
  D-->>A: Commit OK
  A-->>C: Result / operation ID
  W->>D: Read pending outbox
  W->>Q: Publish
  Q-->>W: ACK
  W->>D: Mark event sent
```

**Không hứa exactly-once delivery trên broker nếu hạ tầng không cung cấp hợp đồng đó.** Outbox thường cho phép phát **at least once**; consumer phải dedupe hoặc xử lý idempotent.

### Checklist

- [ ] Side effect quan trọng đã được liệt kê: DB, broker, email, payment, object storage, cache.
- [ ] Những thay đổi cần nguyên tử nằm trong transaction hoặc ràng buộc nhất quán tương đương.
- [ ] Outbox/inbox state và business state có mối liên kết bền vững.
- [ ] Crash ở các điểm trước commit, sau commit/trước response, sau publish/trước ACK được thử.
- [ ] Consumer xử lý duplicate, out-of-order và poison message theo state machine.
- [ ] Đã có giới hạn retry, DLQ, điều kiện requeue và owner xử lý message lỗi.
- [ ] Không xóa audit hoặc trạng thái nghiệp vụ chỉ để "thử lại sạch".
- [ ] Có reconciliation giữa DB, provider bên ngoài và các event downstream.
- [ ] Có kiểm tra dữ liệu thực sau lỗi, không chỉ assert HTTP `500`/`503`.

## 9. Checklist circuit breaker, bulkhead và backpressure

Các kiểm soát này tập trung **giảm lan truyền lỗi** và phân tách tài nguyên. Chúng không tự cung cấp authentication hay authorization.

| Control | Mục đích | Sai lầm phổ biến |
|---|---|---|
| Circuit breaker | Ngừng gọi dependency đang lỗi theo ngưỡng, thử phục hồi có kiểm soát | Mở circuit rồi bỏ qua bước xác minh quyền |
| Bulkhead | Tách pool/concurrency theo nhóm tác vụ/tenant | Dùng pool chung ở downstream nên nghẽn vẫn lan |
| Rate limit | Hạn chế tốc độ yêu cầu theo caller/tenant | Giới hạn chỉ ở một ingress, còn batch/queue không giới hạn |
| Backpressure | Không nhận thêm việc khi downstream không theo kịp | Đẩy công việc vào hàng đợi vô hạn |
| Load shedding | Bỏ bớt tác vụ không ưu tiên để bảo vệ hệ thống | Bỏ kiểm tra an ninh hoặc bỏ tác vụ audit bắt buộc |
| Queue quota | Giới hạn số message/dung lượng theo producer/tenant | Poison/retry storm lấp đầy DLQ hoặc worker pool |

### Checklist

- [ ] Có ngân sách CPU, memory, connection và worker concurrency cho đường critical.
- [ ] Các nguồn tải không tin cậy có quota theo actor/tenant khi khả thi.
- [ ] Circuit breaker có trạng thái, ngưỡng, thời gian mở và cách phục hồi rõ.
- [ ] Khi circuit mở, thao tác nhạy cảm nhận trạng thái tạm thời, **không tự ALLOW**.
- [ ] Backpressure có thông báo retry phù hợp và không tạo queue vô hạn.
- [ ] Workload gây tải không làm các tenant khác mất năng lực vượt mục tiêu isolation đã đặt.
- [ ] Đã thử tải tăng có giới hạn và đo tác động p95/p99, error rate, queue lag.
- [ ] SLO, error budget và chính sách ưu tiên không xung đột với security invariants.

## 10. Checklist graceful degradation và fail securely

**Graceful degradation** chỉ đúng khi phần dịch vụ còn hoạt động vẫn **được phép hoạt động** với bằng chứng hiện có.

| Dependency lỗi | Không được làm | Phương án đúng theo threat model |
|---|---|---|
| IdP hoặc verifier | Chấp nhận token bất kỳ | Từ chối identity chưa xác minh; dùng key/claim còn tin cậy theo policy |
| PDP/authorization | `catch { return true }` | Không tạo quyền ALLOW mới; có thể dùng cache quyết định hợp lệ, đúng context/TTL |
| Payment service | Coi timeout là thanh toán thành công | Giữ pending/retry/reconcile, không cấp quyền |
| KMS/signature verifier | Bỏ xác minh webhook | Từ chối hoặc quarantine message chưa verify |
| Database | Dùng admin credential dự phòng | Từ chối hoặc retry bằng cùng privilege đã duyệt |
| Audit pipeline | Bỏ ghi audit bắt buộc | Ghi bền vững qua transaction/outbox hoặc dừng thao tác theo policy |
| Cache | Trả stale private data không kiểm tra quyền | Chỉ phục vụ dữ liệu đã xác minh còn hợp lệ, đúng scope |
| Rate limiter | Chuyển sang unlimited | Fallback có giới hạn hoặc tạm thu hẹp tác vụ rủi ro |
| Reporting | Export toàn dữ liệu khi filter service lỗi | Từ chối/giữ pending, không mất tenant scope |

### Checklist

- [ ] Với mỗi dependency có bảng lỗi: TIMEOUT, UNAVAILABLE, INVALID, STALE, DENY.
- [ ] Phân biệt **DENY** với **không thể quyết định**; không biến unknown thành ALLOW.
- [ ] Có định nghĩa những phần public/non-sensitive có thể phục vụ từ cache.
- [ ] Quyết định ALLOW từ cache ràng buộc principal, action, resource, tenant, policy version, TTL.
- [ ] Thu hồi quyền/key được phản ánh theo giới hạn thời gian đã định.
- [ ] Chế độ degraded không bỏ tenant isolation, signature validation hay approval.
- [ ] Giao diện trả mã lỗi và đường khôi phục hữu ích mà không lộ secret/PII.
- [ ] Có fault injection chứng minh không có side effect trái quyền.

## 11. Checklist backup, restore và disaster recovery

Backup và failover là một phần security design vì bản sao dữ liệu và quyền phục hồi có thể trở thành đường truy cập mới.

### Các câu hỏi then chốt

- Dữ liệu nào bắt buộc phải khôi phục theo RPO: giao dịch, trạng thái entitlement, policy, audit, outbox?
- Hệ thống lưu backup ở vùng/miền lỗi khác chưa?
- Người có quyền đọc backup có thể đọc mọi tenant không?
- Khóa giải mã backup có được cấp và bảo tồn độc lập đủ để restore không?
- Backup có thể **thực sự restore** không, hay chỉ báo job thành công?
- Sau khôi phục, có thể đối soát payment, idempotency, outbox và trạng thái quyền không?
- Nếu snapshot cũ chứa user/credential/role đã bị thu hồi, quy tắc phục hồi quyền là gì?
- Sự kiện đã gửi cho hệ thống ngoài nhưng DB restore về trạng thái trước đó được xử lý thế nào?

### Checklist

- [ ] Có RTO/RPO theo loại dữ liệu và kịch bản mất vùng, mất database, lỗi dữ liệu logic.
- [ ] Backup được mã hóa phù hợp, có quyền đọc/restore riêng, audit và retention.
- [ ] Role backup không đồng nhất với role runtime; runtime không có quyền xóa backup.
- [ ] Kiểm thử restore định kỳ trong môi trường cách ly, không chỉ kiểm tra file tồn tại.
- [ ] Khóa giải mã, key rotation và trust roots được đưa vào kế hoạch DR.
- [ ] Restore không tự mở lại secret đã revoke hoặc làm sai quyền tenant.
- [ ] Có đối soát với payment provider, event broker và dịch vụ ngoài.
- [ ] Đã kiểm tra điều kiện restore cross-region/cross-environment tránh nhầm production/staging.
- [ ] Có phương án xử lý rủi ro độc hại: backup bị sửa, snapshot cũ chứa lỗi hay dữ liệu không hợp lệ.
- [ ] Có người điều phối diễn tập và chứng cứ thời gian/phạm vi khôi phục.

**Một backup thành công không chứng minh restore thành công.** Cần diễn tập thực sự theo RTO/RPO, kiểm chứng tính toàn vẹn và quyền truy cập sau restore.

## 12. Checklist audit: sự kiện nào bắt buộc phải có?

Audit tập trung trả lời **ai đã thực hiện hoặc yêu cầu một hành động có ý nghĩa bảo mật/nghiệp vụ, dựa trên quyết định nào, kết quả ra sao**. Không phải mọi debug log đều là audit event.

### Ma trận sự kiện audit mẫu

| Sự kiện | Khi nào phải ghi | Trường cần có |
|---|---|---|
| Đăng nhập thành công/thất bại | Identity verifier kết luận | Principal/session reference, result, timestamp |
| Thay MFA hoặc recovery | Trước/sau thao tác nhạy cảm | Actor, target, proof/approval reference, outcome |
| Cấp/thu hồi role | Mỗi lần thay quyền | Actor, target, role, tenant, policy version, outcome |
| Truy cập dữ liệu nhạy cảm | Theo policy audit/data classification | Actor, resource class, action, decision |
| Đọc/ghi secret hoặc KMS operation | Theo scope audit của secret manager | Workload identity, key reference, operation, result |
| Kích hoạt enrollment | Khi quyết định và khi commit | Actor/producer, tenant, order reference, operation ID |
| Hoàn tiền hoặc đổi trạng thái payment | Theo workflow được phê duyệt | Initiator, approver, operation, result |
| Admin break-glass | Trước/sau cấp quyền và khi hết hạn | Reason, scope, approver, TTL, revocation |
| Thay policy/IAM/config | Mỗi lần cập nhật điều kiện bảo mật | Who, what, before/after reference, version |
| Deploy và DB migration | Mỗi lần triển khai | Artifact digest, pipeline identity, approval, environment |
| Export hoặc backup/restore | Trước/sau job có dữ liệu nhạy cảm | Actor, data class, scope, result location reference |
| Xử lý message thất bại/replay | Khi có ý nghĩa điều tra | Producer, event ID, consumer, decision, operation ID |

Phạm vi sự kiện audit phải được chọn theo rủi ro, yêu cầu pháp lý và nhu cầu điều tra, không đơn giản bật lưu mọi request. Một event bị DENY nhiều lần có thể cần tổng hợp/cảnh báo nhưng vẫn phải bảo đảm bằng chứng quan trọng được giữ theo chính sách.

### Checklist

- [ ] Có danh mục sự kiện được yêu cầu với owner, mức độ quan trọng, thời hạn lưu.
- [ ] Quyết định authn/authz, thay role, secret access và thay policy được bao phủ.
- [ ] Các đường worker, batch, webhook, admin và direct data export không bị bỏ sót.
- [ ] Có event cho hành động **bị từ chối** có rủi ro, không chỉ hành động thành công.
- [ ] Audit phân biệt request được **chấp nhận** và side effect được **commit**.
- [ ] Có định nghĩa độ tin cậy/bền vững của audit với thao tác critical.
- [ ] Có quy trình truy xuất bằng chứng, quyền xem và kiểm chứng integrity.
- [ ] Sự kiện không chứa credential sống, plaintext secret hoặc dữ liệu riêng tư ngoài nhu cầu.

## 13. Checklist audit schema và định danh đáng tin

Một audit event có ích khi các trường được định nghĩa nhất quán, đồng bộ với sự kiện thực và không tin các giá trị do caller tự khai.

```json
{
  "eventId": "evt_test_001",
  "eventType": "entitlement.activated",
  "occurredAt": "2026-01-01T10:00:00Z",
  "recordedAt": "2026-01-01T10:00:01Z",
  "actor": {
    "type": "workload",
    "id": "enrollment-consumer-prod"
  },
  "onBehalfOf": {
    "type": "user",
    "id": "student-a-test"
  },
  "tenantId": "school-a-test",
  "action": "enrollment.activate",
  "resource": {
    "type": "enrollment",
    "id": "enroll-a-test-42"
  },
  "decision": "ALLOW",
  "decisionSource": "policy-v17",
  "outcome": "COMMITTED",
  "operationId": "op_test_42",
  "correlationId": "req_test_42",
  "reasonCode": "VERIFIED_PAYMENT",
  "schemaVersion": 1
}
```

Tất cả ID trên là **dữ liệu giả**. Thiết kế production cần quy định cách chuẩn hóa actor, delegation, timestamp, data classification, biến thể của outcome và đối tượng được audit. Không mặc định có `onBehalfOf` cho mọi workload: job hệ thống độc lập không nhất thiết hành động thay user.

### Những phân biệt bắt buộc

- **Actor**: principal đã xác minh thực sự gọi/hành động.
- **Subject/target**: người/tài nguyên bị tác động, không nhất thiết là actor.
- **Workload identity** khác với **end-user identity** và **approved delegation**.
- **Decision**: ALLOW, DENY, UNAVAILABLE, NOT_APPLICABLE theo policy.
- **Outcome**: ATTEMPTED, REJECTED, COMMITTED, FAILED, UNKNOWN; phải rõ ngữ nghĩa.
- **Event time** và **recording time**: có thể khác khi mạng hay queue chậm.
- **Correlation ID**: giúp nối chuỗi sự kiện; không phải token chứng minh quyền.
- **Policy version**: giải thích vì sao quyết định được đưa ra ở thời điểm đó.
- **Reason code**: ổn định để query/alert, không dùng chuỗi exception thô.

### Checklist

- [ ] Event ID/operation ID đủ để tránh ghi trùng và hỗ trợ reconciliation.
- [ ] Principal/tenant từ trusted authentication context, không tin header do client tự đặt.
- [ ] Audit phân biệt người yêu cầu, người phê duyệt, workload thực thi và người bị tác động.
- [ ] Timestamp có timezone rõ, hệ thống đồng bộ thời gian phù hợp và xử lý clock skew.
- [ ] Có schema version và tương thích reader khi triển khai phiên bản mới.
- [ ] Event ghi được kết quả thực/commit; không đánh đồng `200` với thành công nghiệp vụ.
- [ ] Có quy ước mã hóa/sanitization và giới hạn field PII.
- [ ] Log hoặc audit consumer không dựa vào trình tự arrival làm thứ tự tuyệt đối nếu broker không bảo đảm.

## 14. Checklist tính toàn vẹn, bền vững và chống sửa audit

Audit event có thể bị mất hoặc chỉnh sửa nếu lưu chung bảng mà application owner có quyền `DELETE`, hoặc gửi theo phương thức "fire-and-forget" rồi không kiểm soát failure.

### Những phương án có thể kết hợp

- **Transactional audit/outbox** cho một số thay đổi nghiệp vụ bắt buộc, để business state và audit record cùng commit.
- **Append-only semantics** ở tầng ghi, ít principal có quyền sửa/xóa.
- **Tách vùng tin cậy** của hệ thống audit khỏi workload được giám sát.
- **Retention/WORM/immutable storage** ở mức chính sách được phê duyệt.
- **Hash chaining hoặc chữ ký/MAC** để phát hiện sửa đổi, khi threat model cần; quản lý key và checkpoint ngoài miền bị giám sát.
- **Reconciliation** giữa business state, audit events, outbox và nguồn ngoài.
- **Access review và dual control** cho các thao tác xóa/chỉnh policy lưu giữ.

Không nên tuyên bố "log không thể sửa" chỉ vì dùng append-only API. Quản trị viên storage/cloud vẫn có thể có quyền thay/xóa dữ liệu; cần mô tả rõ attacker model, trust domain và khả năng phát hiện.

### Checklist

- [ ] Xác định loại sự kiện nào bắt buộc có audit bền vững trước/đồng thời side effect.
- [ ] Quyền ghi audit tách khỏi quyền đọc và quyền quản lý retention.
- [ ] Account runtime không thể xóa hoặc thay đổi audit đã commit ngoài policy.
- [ ] Pipeline log lỗi/chậm không làm mất im lặng những sự kiện critical.
- [ ] Có phát hiện khoảng trống event ID, thiếu batch, sequence gap hoặc lệch đối soát.
- [ ] Cơ chế phát hiện sửa đổi, nếu dùng, có quản lý trust root/keys và kiểm thử.
- [ ] Có chính sách lưu giữ, xóa theo nghĩa vụ dữ liệu và cách cấp quyền truy xuất.
- [ ] Đã test attacker giả định có quyền service runtime nhưng không phải audit administrator.

## 15. Checklist quyền riêng tư và data minimization trong log

Audit và observability không phải lý do lưu mọi dữ liệu người dùng. Dữ liệu log thường được sao chép sang hệ thống phân tích và được nhiều operator xem hơn database nguồn.

### Không nên ghi

- `Authorization`, bearer token, refresh token, session cookie, password, OTP.
- Private key, KMS plaintext, webhook HMAC secret, database password.
- Raw request/response body chứa hồ sơ học viên, điểm, nội dung học liệu hay thông tin thanh toán.
- URL chứa signed token và query string nhạy cảm; connection string có credential.
- Stack trace hoặc error object chứa cấu hình/secret.
- Headers/metadata có thể tái sử dụng để vượt authn hoặc để suy luận thông tin tenant ngoài quyền.

### Thực hành an toàn

- Chọn **allowlist trường** cần thiết thay vì log toàn request rồi hy vọng redact đủ.
- Dùng ID nội bộ/opaque reference hoặc pseudonymization khi hữu ích, với quy tắc truy xuất được quản lý.
- Giới hạn quyền xem log và thời hạn giữ theo phân loại dữ liệu.
- Có cơ chế xử lý yêu cầu retention/deletion phù hợp mà vẫn đáp ứng nghĩa vụ audit theo chính sách.
- Kiểm tra log/trace từ SDK bên thứ ba, APM, crash reporter và edge proxy.
- Với metric labels, tránh user ID, email, raw URL hoặc giá trị cardinality cao/nhạy cảm.
- Quy định cách chia sẻ log trong ticket, chat hoặc với đối tác để không tạo rò rỉ thứ cấp.

### Checklist

- [ ] Data classification đã áp cho audit/log/trace và nơi lưu.
- [ ] Redaction được test bằng **canary giả**, không dùng secret production.
- [ ] Error response không phản chiếu raw exception hay internal stack.
- [ ] Dữ liệu ngoài tenant không đi vào log mà một tenant khác có quyền xem.
- [ ] Có chính sách retention và quyền truy cập theo vai trò.
- [ ] Không có debug mode tự bật toàn bộ body/headers khi incident.
- [ ] Có phương án giảm rò rỉ trong source map, support attachment và exported report.

## 16. Checklist observability: metrics, logs và traces trả lời câu hỏi gì?

Ba tín hiệu cơ bản có vai trò khác nhau:

| Tín hiệu | Trả lời tốt | Giới hạn |
|---|---|---|
| **Metrics** | Tần suất, tỷ lệ lỗi, độ trễ, tài nguyên và xu hướng | Thiếu ngữ cảnh của từng transaction |
| **Logs** | Sự kiện cụ thể, nguyên nhân và trạng thái | Có thể thiếu, trùng, bị thay hoặc chứa dữ liệu nhạy cảm |
| **Distributed traces** | Một request/event đi qua các hop nào, chậm ở đâu | Không tự chứng minh authorization hoặc side effect đã commit |
| **Audit events** | Ai/điều gì thực sự quyết định và thay đổi quyền/dữ liệu | Cần ràng buộc trust, durability và semantics |
| **Synthetic checks** | Có thực thi được các đường ALLOW/DENY đã chọn trong môi trường giám sát? | Chỉ bao phủ những đường được kiểm tra |
| **Reconciliation jobs** | Business state ở nhiều hệ thống có nhất quán? | Có thể phát hiện trễ; không thay kiểm soát trước commit |

Một trace cho thấy `POST /activate` đi qua API không chứng minh payment hợp lệ; phải gắn decision và committed outcome đã kiểm chứng. Một audit event `ALLOW` không chứng minh DB đã cập nhật; cần phân biệt quyết định và side effect.

### Checklist

- [ ] Mỗi critical flow có SLI về latency, error, availability, queue lag và business outcome.
- [ ] Mỗi failure mode có tín hiệu phân biệt lỗi cấu hình, quyền, dependency, data integrity và overload.
- [ ] Correlation ID/tracing xuyên HTTP, RPC, queue và worker bằng ngữ cảnh có nguồn tin cậy.
- [ ] Trace/log không chứa token, raw PII, signed URL hoặc secret.
- [ ] Có event audit độc lập phù hợp cho thay quyền, export, break-glass và thao tác nhạy cảm.
- [ ] Dashboard phản ánh **outcome thật**, không chỉ HTTP status.
- [ ] Có synthetic checks cho chức năng critical và negative authz path.
- [ ] Có owner cho tín hiệu và có thể tái hiện/điều tra khi alert phát sinh.

## 17. Checklist SLI và metrics theo user journey

Đo ở cả mức hạ tầng lẫn nghiệp vụ để tránh tình trạng server khỏe nhưng người dùng không thực hiện được tác vụ.

| Nhóm metric | Ví dụ | Hành động điều tra |
|---|---|---|
| Request availability | Tỷ lệ request hợp lệ hoàn thành theo hợp đồng | Phân biệt lỗi server với `4xx` đúng policy |
| Latency | p50/p95/p99 theo route chuẩn hóa | Kiểm tra downstream chậm, contention, retry |
| Error rate | `5xx`, timeout, circuit breaker mở | Ưu tiên dependency hay lỗi code |
| Dependency health | DB pool, PDP latency, KMS error | Theo owner và giới hạn phục hồi |
| Queue health | Oldest message age, backlog, DLQ | Kiểm tra poison messages, starvation |
| Business correctness | Entitlement activated with verified payment | Phát hiện grant trái bất biến |
| Idempotency | Duplicate events, conflict keys, dedupe outcomes | Phát hiện retry gây ghi trùng |
| Authorization | DENY by reason category, policy unavailable | Phân biệt tấn công với tích hợp bị lỗi |
| Tenant fairness | Latency/error theo nhóm tenant phù hợp | Phát hiện noisy neighbor |
| Audit pipeline | Ingestion lag, missing event windows, storage failures | Mất bằng chứng hoặc sự cố collector |
| Secret lifecycle | Expiry/rotation failures, invalid credential attempts | Ngăn sự cố deploy và credential cũ |
| DR readiness | Last verified restore, backup health | Đánh giá khả năng phục hồi thực |

**Thận trọng với metric cardinality:** không nên đưa user ID, token, đầy đủ path chứa ID hoặc raw tenant ID vào mọi label. Có thể dùng phân loại tenant, mẫu route và số liệu tổng hợp; khi cần drill-down phải có truy vấn được phân quyền.

### Checklist

- [ ] Metric định nghĩa cả tử số/mẫu số và cửa sổ đo.
- [ ] Những `403` do policy chặn đúng không bị tính như lỗi availability server một cách máy móc.
- [ ] SLO gắn với trải nghiệm nghiệp vụ, không chỉ status code.
- [ ] Có mục tiêu/phân tầng theo rủi ro thay vì dùng một ngưỡng cho toàn bộ API.
- [ ] Metrics được thu từ điểm có thể chứng minh outcome và latency quan trọng.
- [ ] Cardinality, retention, data governance và chi phí được kiểm soát.
- [ ] Alert đi kèm runbook, owner và ngưỡng được đo thử.

## 18. Checklist distributed tracing qua các ranh giới

Một chuỗi `Gateway → API → Broker → Consumer → DB` cần theo dõi được trong khi vẫn chống giả ngữ cảnh.

### Trường trace hữu ích

- Trace ID / Span ID không dự đoán nhiệm vụ nhưng **không được dùng làm token**.
- Service name, operation chuẩn hóa, environment và version.
- Trạng thái và thời gian cho dependency call.
- Một số thuộc tính security context đã **xác minh** và được phép lưu.
- Operation ID, event ID và idempotency outcome.
- Policy decision category/version dưới dạng metadata an toàn.
- Không tự ghi raw headers/claims hoặc request body.

### Rủi ro truyền context

Client có thể gửi trace header. Ingress nên chuẩn hóa hoặc xác minh theo policy; trace ID do client gửi không chứng minh identity, tenant hoặc quyền. Tracing propagation là khả năng **liên kết chẩn đoán**, không phải cơ chế authorization.

### Checklist

- [ ] Trace nối được request đồng bộ với message/event qua correlation được quản lý.
- [ ] Xử lý được retry, fan-out, fan-in và nhiều bản giao message.
- [ ] Phân biệt span đã gọi upstream với span đã commit side effect.
- [ ] Ghi latency/causes theo dependency mà không lộ stack và secret ở public response.
- [ ] Sample rate không làm mất mọi dấu vết của các sự kiện security-critical bắt buộc audit.
- [ ] Có quy trình tìm sự kiện audit theo operation ID khi trace bị sampling.
- [ ] Dữ liệu tracing được phân quyền/retention tương đương mức nhạy cảm thực tế.

## 19. Checklist alerting và incident response

Một chỉ số không giúp phục hồi nếu không có owner, ngưỡng có ý nghĩa, cơ chế escalation và thao tác an toàn.

### Những alert quan trọng

| Cảnh báo | Tại sao quan trọng | Hành động đầu tiên |
|---|---|---|
| PDP unavailable tăng nhanh | Risk of authorization bypass hoặc mất chức năng | Xác nhận fail-secure, hạn chế thay quyền |
| Secret rotation gần hết hạn/lỗi | Ứng dụng có thể mất kết nối hoặc dùng key cũ | Kiểm tra scope/expiry, canary credential mới |
| DLQ/backlog tăng | Side effects bị trễ hoặc message lỗi lặp | Kiểm tra poison messages, retry budgets |
| Audit ingestion lag/missing window | Mất khả năng điều tra và chứng minh thay đổi | Xác định event durability và phạm vi mất |
| Unexpected role grants | Privilege escalation/drift | So sánh policy đã duyệt, xem xét thu hồi |
| Cross-tenant access anomaly | Có thể có BOLA hoặc lỗi mapping | Khoanh vùng, đối soát dữ liệu, giữ bằng chứng |
| DB failover và lag lớn | Rủi ro commit-unknown/RPO | Kiểm tra transaction và đối soát state |
| RTO/RPO rehearsal fail | Khả năng phục hồi không đáp ứng thiết kế | Sửa runbook, storage/key permissions |
| Error budget burn | Dịch vụ critical suy giảm | Dừng rollout khi cần, khôi phục an toàn |
| Admin break-glass ngoài giờ/scope | Rủi ro lạm dụng quyền | Xác minh approval, giám sát và thu hồi |

### Checklist

- [ ] Alert map tới invariant/SLO cụ thể, không chỉ CPU > ngưỡng tùy ý.
- [ ] Có owner/on-call, mức ưu tiên, kênh cảnh báo và escalation.
- [ ] Runbook nêu rõ **những điều không được làm** để chữa lỗi, như `allowAll`.
- [ ] Có dedupe/rate limit alerts để tránh alert storm.
- [ ] Thử alert delivery và escalation bằng diễn tập có kiểm soát.
- [ ] Có khả năng khoanh vùng dịch vụ/tenant hoặc giảm tải mà không phá authz.
- [ ] Bằng chứng sự cố được giữ an toàn, không phát tán credential qua chat/ticket.
- [ ] Sau incident có postmortem, action items, owner và xác minh khắc phục.

## 20. Checklist bảo vệ chính hệ thống observability và audit

Monitoring cũng là một trust boundary: agent/collector có thể đọc log, env, process metadata và gửi dữ liệu sang nền tảng tập trung.

### Các nguy cơ

- Agent có quyền host rộng, mount toàn filesystem, đọc secret không cần thiết.
- Nhân viên nhiều team có thể đọc toàn bộ log tenant khác.
- Telemetry endpoint công khai cho phép gửi event giả, làm nhiễu điều tra.
- Collector lỗi khiến app retry không giới hạn hoặc chặn event loop.
- Dashboard query chứa token hoặc PII, được chia sẻ công khai.
- Retention quá lâu lưu credential từng lộ.
- Alert webhook token/URL bị commit hoặc lộ trong cấu hình.

### Checklist

- [ ] Agent/collector có least privilege, network egress và TLS đúng mục đích.
- [ ] Luồng ghi telemetry có authentication/integrity khi threat model yêu cầu.
- [ ] Quyền xem metric/log/trace/audit tách theo team, tenant, environment và data classification.
- [ ] Alert targets và integration secrets quản lý đúng vòng đời.
- [ ] Telemetry pipeline có buffering/quota để không kéo sập ứng dụng khi đích lỗi.
- [ ] Không để untrusted caller tự khai `actorId` trong event audit đáng tin.
- [ ] Có audit cho việc đọc/sửa/xóa dữ liệu audit quan trọng.
- [ ] Có khả năng phát hiện và giải thích dữ liệu telemetry bị thiếu/sampling.
- [ ] Có chính sách xóa/retention và xử lý dữ liệu nhạy cảm bị log nhầm.

## 21. Kiểm thử end-to-end: một request thành công, một request bị từ chối

Checklist phải kiểm chứng cả **ALLOW** lẫn **DENY**, kể cả side effects.

### Test ALLOW

Học viên `student-a` có payment hợp lệ thuộc `school-a` được kích hoạt enrollment đúng một lần.

Kỳ vọng:

- Payment đã xác minh khớp tenant, order, amount và trạng thái theo hợp đồng.
- Consumer xử lý event, DB commit entitlement, outbox đúng.
- API/worker không cần credential rộng ngoài nhiệm vụ.
- Audit ghi actor/producer, policy version, resource và committed outcome.
- Trace/metrics cho thấy độ trễ và việc cấp quyền thực tế.
- Không có token, secret hoặc PII nhạy cảm trong logs.

### Test DENY

User tenant A cố thao tác enrollment tenant B; hoặc producer không được phép gửi event giả.

Kỳ vọng:

- Bị từ chối ở điểm thực thi phù hợp.
- Không có DB update, outbox event hay download artifact trái quyền.
- Không lộ resource metadata hoặc secret trong response.
- Có audit/metric cho security-relevant denial theo policy.
- Trace cho phép xác định đường vào và kiểm soát từ chối, không lưu thông tin nhạy cảm.

### Checklist

- [ ] Test gọi qua ingress/worker thật chứ không chỉ mock `authorize()`.
- [ ] Có test denied do thiếu authn, thiếu authz, sai tenant và thiếu policy.
- [ ] Có test authn/authz hợp lệ vẫn hoàn thành nghiệp vụ.
- [ ] Sau request lỗi, đối chiếu database, broker, storage và audit.
- [ ] Cùng operation ID đủ để truy vết qua các hop, không lộ token.
- [ ] Security invariant được kiểm tra ngay cả khi request trả `200` nhưng outcome sai.

## 22. Ma trận fault-injection cho resilient security design

Thực hiện trong môi trường thử nghiệm được phép, bằng dữ liệu và identity giả, có giới hạn tải, điểm dừng và cơ chế phục hồi.

| Fault injection | Boundary | Assertion resilience | Assertion security/audit |
|---|---|---|---|
| PDP timeout | API → Authz | Trả lỗi tạm thời hợp lý | Không có ALLOW mới hoặc side effect ngoài quyền |
| IdP/JWKS unavailable | API → Identity | Dịch vụ public hợp lệ có thể tiếp tục theo policy | Không nhận token chưa xác minh |
| KMS timeout | Webhook → KMS | Quarantine/retry có giới hạn | Không bỏ signature verification |
| Payment provider timeout | Consumer → Payment | Pending/reconciliation | Không cấp entitlement chưa verify |
| DB deadlock | Service → DB | Retry giới hạn hoặc trả lỗi | Không partial write/duplicate grant |
| DB commit-unknown | Service → DB | Operation status/idempotency | Retry không tạo side effect mới |
| Broker publish fail | DB/outbox → Broker | Outbox retry/lag visible | Không mất hoặc phát event trái rule |
| Consumer crash sau commit | Broker → Consumer | Redelivery xử lý được | Dedupe, đúng business state/audit |
| Duplicate/out-of-order event | Broker → Consumer | State machine ổn định | Không nhân đôi entitlement/hoàn tiền |
| Audit collector down | App → Audit | Buffer/outbox/dừng theo policy | Không mất lặng lẽ audit bắt buộc |
| Cache stale | Cache → API | Revalidate/invalidate | Không trả dữ liệu đã thu hồi quyền ngoài policy |
| Rate limiter down | Gateway → Redis | Fallback hạn chế tải | Không mở endpoint unlimited |
| Secret rotation fail | Runtime → Secret Store | Recovery có kiểm soát | Không fallback admin credential |
| Network partition | Service ↔ DB/Broker | Deadline/circuit breaker | Không diễn giải unknown thành ALLOW |
| Backup restore từ snapshot cũ | DR → Data plane | Đạt RTO/RPO theo tiêu chí | Reconcile quyền/key bị thu hồi và side effects |
| One tenant spikes traffic | Tenant → Shared workers | SLO tenant khác trong ngưỡng | Không bỏ quota/authz khi overload |

### Cách thu kết quả

Với mỗi test, lưu: test ID, phiên bản build/policy, fault point, thời gian, expected/actual outcome, DB state trước/sau, event count, trace/audit reference, giới hạn và owner. Không đính kèm secret hoặc bản sao dữ liệu thật của tenant khác.

**Kết quả một lần chạy không chứng minh mọi failure mode.** Cần tái kiểm thử khi đổi dependency version, IAM, queue semantics hoặc cơ chế failover.

## 23. Pseudocode: authz fail secure và audit outcome

Ví dụ sau phân biệt **quyết định quyền**, **trạng thái không xác định** và **side effect đã commit**. Đây là pseudocode TypeScript, chưa đại diện cho implementation production đầy đủ.

```typescript
type Principal = { id: string; tenantId: string };
type Decision =
  | { kind: "ALLOW"; policyVersion: string }
  | { kind: "DENY"; policyVersion: string }
  | { kind: "UNAVAILABLE" };

async function activateEnrollment(
  actor: Principal,
  enrollmentId: string,
  operationId: string,
): Promise<{ operationId: string }> {
  const decision: Decision = await policy.canActivate(
    actor.id,
    actor.tenantId,
    enrollmentId,
  );

  if (decision.kind === "UNAVAILABLE") {
    await recordOperationalSignal({
      operationId, causeCode: "PDP_UNAVAILABLE",
    });
    throw new TemporaryUnavailable();
  }

  if (decision.kind === "DENY") {
    await recordDeniedAttempt({
      operationId,
      actorId: actor.id,
      action: "enrollment.activate",
      policyVersion: decision.policyVersion,
    });
    throw new Forbidden();
  }

  return db.transaction(async (tx) => {
    const resource = await tx.lockEnrollmentForTenant(
      enrollmentId, actor.tenantId
    );
    if (!resource) throw new NotFound();

    const settled = await tx.hasVerifiedPayment({
      orderId: resource.orderId,
      tenantId: resource.tenantId,
      studentId: resource.studentId,
    });
    if (!settled) throw new Conflict();

    // atomicIdempotentActivate phải kiểm tra request digest và
    // business invariant, kể cả khi operationId khác nhau.
    const result = await tx.atomicIdempotentActivate({
      resource, actor, operationId,
    });

    await tx.insertAuditOutbox({
      eventType: "entitlement.activation.result",
      operationId,
      actorId: actor.id,
      tenantId: actor.tenantId,
      resourceId: resource.id,
      policyVersion: decision.policyVersion,
      outcome: result.outcome, // COMMITTED hoặc ALREADY_COMPLETED
    });
    return { operationId: result.operationId };
  });
}
```

### Những điều bắt buộc khi chuyển thành code thật

- `Principal` phải được tạo từ danh tính đã xác minh, không phải header/client input.
- `recordDeniedAttempt` phải có cơ chế tin cậy/durability theo yêu cầu audit; không ghi raw token.
- Lỗi ghi audit bắt buộc phải được xử lý theo policy; không tự bỏ sự kiện quan trọng để tiếp tục.
- Kiểm tra payment trong transaction chỉ đúng nếu dữ liệu payment đã đối soát được tin cậy; một RPC trực tiếp có timeout phải xử lý trạng thái không xác định.
- Policy có thể bị thu hồi giữa quyết định và commit; cần mô hình consistency và kiểm tra tại điểm phù hợp.
- Nếu transaction rollback, không được ghi audit "COMMITTED"; nếu DB commit nhưng response mất, dùng operation ID để đối soát.
- `atomicIdempotentActivate` chỉ là hợp đồng giả định: cần unique constraints, locking/version và kiểm chứng concurrency.

## 24. Pseudocode: audit không phụ thuộc vào log thô

Audit event nên được tạo từ **các trường đã kiểm chứng**, không serialize toàn request hoặc exception.

```typescript
type AuditOutcome =
  | "ATTEMPTED"
  | "REJECTED"
  | "COMMITTED"
  | "FAILED"
  | "UNKNOWN";

type AuditEvent = {
  eventId: string;
  eventType: string;
  occurredAt: string;
  actorId: string;
  tenantId: string;
  action: string;
  resourceType: string;
  resourceRef: string;
  policyVersion: string | null;
  outcome: AuditOutcome;
  operationId: string;
  reasonCode: string;
};

function buildAuditEvent(
  trusted: {
    actorId: string;
    tenantId: string;
    operationId: string;
    resourceId: string;
    policyVersion: string | null;
    outcome: AuditOutcome;
    reasonCode: string;
  },
): AuditEvent {
  return {
    eventId: newSafeEventId(),
    eventType: "enrollment.activation",
    occurredAt: new Date().toISOString(),
    actorId: trusted.actorId,
    tenantId: trusted.tenantId,
    action: "enrollment.activate",
    resourceType: "enrollment",
    resourceRef: trusted.resourceId,
    policyVersion: trusted.policyVersion,
    outcome: trusted.outcome,
    operationId: trusted.operationId,
    reasonCode: trusted.reasonCode,
  };
}
```

Hàm ví dụ không tự chứng minh `trusted` đã có nguồn tin cậy; caller phải đưa vào dữ liệu từ service authentication/authorization, không phải request body. `newSafeEventId` đại diện generator có collision resistance phù hợp; schema và mức lưu PII phải theo chính sách thực tế.

**Không dùng audit event như "lệnh xác nhận quyền" cho bên khác** nếu chưa thiết kế authenticity/integrity riêng. Audit phục vụ chứng cứ; lệnh nghiệp vụ cần kênh tin cậy và xác minh độc lập.

## 25. Thiết kế runbook cho một cảnh báo critical

Một cảnh báo hữu ích phải dẫn đến hành động cụ thể mà không vi phạm security invariants.

### Ví dụ: `PDP_UNAVAILABLE` tăng đột biến

1. **Xác minh triệu chứng:** tỷ lệ timeout, phiên bản triển khai, đường critical bị ảnh hưởng, status code và policy cache behavior.
2. **Đánh giá bảo mật:** xác minh không có nhánh `allowAll` hoặc cache ALLOW hết hạn vẫn được dùng.
3. **Khoanh vùng:** tạm dừng rollout mới nếu nguyên nhân do thay đổi vừa triển khai, giới hạn tác vụ nhạy cảm theo policy.
4. **Khôi phục:** phục hồi policy service, kiểm tra network/TLS/trust root và dependency budgets.
5. **Đối soát:** kiểm tra những lệnh diễn ra trong khoảng sự cố, DB state, outbox và audit.
6. **Kiểm tra lại:** chạy positive/negative authz tests và fault test tại điểm rủi ro.
7. **Ghi nhận:** timeline, root cause, rủi ro còn lại, owner và biện pháp phòng ngừa.

**Điều cấm:** không cho mọi request đi qua chỉ vì người dùng đang báo lỗi; không copy token/cấu hình nhạy cảm vào ticket; không cấp credential admin vào runtime như phương án "chữa cháy".

### Checklist runbook

- [ ] Có trigger và mức độ severity cụ thể.
- [ ] Có điều kiện kiểm tra phạm vi ảnh hưởng và bằng chứng điều tra.
- [ ] Có đường mitigation được phê duyệt, an toàn khi rollback.
- [ ] Có phương án liên hệ owner của IdP/PDP/DB/secret manager.
- [ ] Có bước kiểm tra sau phục hồi và đối soát side effect.
- [ ] Có post-incident follow-up với test/regression và audit.

## 26. Checklist chống "security theatre" trong observability

Những dấu hiệu sau thường cho thấy việc giám sát chưa gắn với quyết định an toàn:

1. Dashboard chỉ có CPU/RAM mà không biết bao nhiêu entitlement được kích hoạt sai.
2. Log ghi `userId` từ body request thay vì verified principal.
3. Mọi request đều có `traceId` nhưng không liên kết được với outbox/event và DB outcome.
4. Báo cáo "audit đầy đủ" trong khi collector thường mất dữ liệu và không có alert.
5. Audit event nói `ALLOW` nhưng không biết side effect đã commit hay chưa.
6. Metric `403` tăng bị báo là availability incident mà không xét có đang chặn tấn công hay không.
7. Lỗi KMS được ghi log rất chi tiết nhưng webhook verifier lại tự bỏ chữ ký.
8. Mọi tenant dùng chung quota; một tenant gây quá tải khiến người khác mất quyền sử dụng.
9. Backup chạy hằng ngày nhưng chưa bao giờ restore thử hoặc đối soát dữ liệu.
10. Alert phát liên tục nhưng không ai có quyền hoặc runbook để khôi phục.
11. Token/secret được in vào log vì "chỉ internal operator xem".
12. Kết luận PASS chỉ dựa trên file cấu hình, chưa kiểm chứng runtime IAM/NetworkPolicy.

### Cách sửa

Bắt đầu từ **hành động nguy hiểm cần ngăn**, thiết kế signal/bằng chứng đủ phân biệt trạng thái, buộc test âm tính và có owner xử lý. Với mỗi biểu đồ, hỏi: "Khi chỉ số này đổi, chúng ta sẽ làm gì và làm sao tránh phá invariant?"

## 27. Tiêu chí chấp nhận trong design review

Một checklist chỉ hiệu quả khi có nguyên tắc kết luận rõ.

### PASS

Chỉ khi:

- Các critical invariants và trust boundaries đã được liệt kê.
- Mỗi kiểm soát quan trọng có owner, fail mode và kiểm thử.
- Positive tests chứng minh chức năng hợp lệ hoạt động trong phạm vi mục tiêu.
- Negative/fault tests chứng minh không cấp quyền hay tạo side effect trái policy.
- RTO/RPO, backup/restore và khả năng xử lý partial failure có bằng chứng trong phạm vi đã chọn.
- Audit critical events có integrity/durability và đường truy xuất theo thiết kế.
- Observability/alerts có metric có ý nghĩa, bảo vệ dữ liệu, người xử lý và runbook.
- Rủi ro còn lại đã ghi rõ và được phê duyệt đúng thẩm quyền.

### NEEDS_EVIDENCE

Khi thiết kế hợp lý nhưng chưa có test hoặc chưa xác định được hiệu lực tại runtime: ví dụ NetworkPolicy tồn tại nhưng chưa kiểm tra CNI enforce; có backup nhưng chưa thử restore; có log nhưng chưa chứng minh thiếu secret/PII; có idempotency key nhưng chưa thử race.

### FAIL

Khi bất biến quan trọng có thể bị phá: PDP timeout trở thành ALLOW, broker duplicate cấp quyền trùng, audit bắt buộc bị bỏ lặng lẽ, runtime dùng quyền admin fallback, restore làm sống lại key đã revoke, hoặc người ít quyền đọc được dữ liệu tenant khác.

**Không dùng điểm trung bình của các mục checklist để che lấp một FAIL nghiêm trọng.** Thay vào đó nêu finding, tác động, điều kiện sửa và test phải chạy lại.

## 28. Mẫu finding khi phát hiện thiếu sót

> **Finding:** SD-RAO-007-01 — Enrollment Consumer xử lý event `payment.settled` hai lần trong mô phỏng redelivery. Hai lần gửi email cấp quyền và hai audit event đều ghi `COMMITTED`, dù entitlement row chỉ có một.  
> **Boundary:** Broker → Consumer → DB/Notification.  
> **Invariant:** Mỗi activation hợp lệ có một trạng thái và semantic event/notification theo hợp đồng idempotency.  
> **Rủi ro:** side effect trùng, khó đối soát, audit nói sai trạng thái.  
> **Control cần sửa:** reservation/idempotency transaction, dedupe event ID và phân biệt `ALREADY_COMPLETED` với `COMMITTED`; outbox/notification theo semantics đã duyệt.  
> **Evidence để đóng:** chạy event duplicate, crash sau commit/trước ACK và retry sau timeout; DB/notification/outbox/audit đúng kết quả.

Một finding tốt không chỉ nói "thêm logs" mà gắn vấn đề với invariant và yêu cầu test xác minh khắc phục.

## 29. Bảng checklist tổng hợp để dùng trước release

Bảng dưới đây là bản rút gọn để nhóm thiết kế mang vào design review. Các phần phía trên giải thích chi tiết cách đánh giá từng mục.

| Nhóm | ID | Câu hỏi cần trả lời trước release | Evidence |
|---|---|---|---|
| Resilience | R-01 | Critical flow có invariant, RTO/RPO/SLO và owner? | Hồ sơ flow, SLO/DR target |
| Resilience | R-02 | Có timeout/deadline và kiểm soát retry amplification? | Config + fault test |
| Resilience | R-03 | POST/event quan trọng có idempotency và business constraint? | Duplicate/race tests |
| Resilience | R-04 | DB/outbox/consumer xử lý partial failure và commit-unknown? | Crash/rollback/replay tests |
| Resilience | R-05 | Circuit breaker/bulkhead/backpressure có giới hạn? | Load tests, latency/queue metrics |
| Resilience | R-06 | Dependency lỗi có giữ fail-secure và quyền theo tenant? | PDP/KMS/DB fault injection |
| Resilience | R-07 | Backup restore đã được thử và dữ liệu được reconcile? | DR rehearsal |
| Audit | A-01 | Có sự kiện cho authn/authz, thay quyền, secret, admin, deploy? | Audit event matrix |
| Audit | A-02 | Actor/target/delegation/policy version lấy từ nguồn đáng tin? | Event schema + tests |
| Audit | A-03 | ATTEMPTED/REJECTED/COMMITTED/UNKNOWN được phân biệt? | Transaction/outbox evidence |
| Audit | A-04 | Audit critical events bền vững và phát hiện được thất lạc? | Ingestion/reconciliation test |
| Audit | A-05 | Role runtime không được sửa/xóa audit ngoài policy? | Effective privilege negative test |
| Audit | A-06 | Có retention, truy xuất, bảo vệ integrity và privacy? | IAM/data governance review |
| Observability | O-01 | Critical flow có latency/error/queue/business SLI hữu ích? | Dashboard definitions |
| Observability | O-02 | Correlation được qua HTTP, broker, DB và outcome? | Trace/event test |
| Observability | O-03 | Không lộ token/secret/PII trong logs, traces, alerts? | Canary/redaction test |
| Observability | O-04 | Alerts có owner, runbook, escalation và test delivery? | Alert drill |
| Observability | O-05 | Có phát hiện security drift: IAM, grants, policy, key, CI? | Drift detection evidence |
| Observability | O-06 | Telemetry pipeline an toàn, bền vững vừa đủ và không làm tê liệt app? | Failure/backpressure tests |
| Cross-cutting | X-01 | Positive/negative/fault tests kiểm tra cả side effects? | E2E test report |
| Cross-cutting | X-02 | Rủi ro còn lại, giới hạn kiểm thử và quyết định release được ghi? | ADR/finding, approval |

### Cách đánh dấu

Dùng một trong ba trạng thái: **PASS** (đã kiểm chứng), **FAIL** (vi phạm hoặc kiểm soát sai) và **NEEDS_EVIDENCE** (chưa đủ chứng minh). Nếu một mục không áp dụng, dùng **NOT_APPLICABLE** kèm lý do và người duyệt. Tránh đánh dấu PASS chỉ vì có mô tả trong tài liệu.

## 30. Bài tập thực hành cuối: một sự cố lồng nhau

### Kịch bản

Trong giờ cao điểm, `payment-adapter` nhận nhiều webhook cùng một giao dịch. Payment service phản hồi chậm, broker redeliver event, database chuyển primary và audit collector bị chậm. Đồng thời Reporting Worker của tenant A gây tải khiến consumer của tenant B tăng latency. Một operator đề xuất:

1. Tạm bỏ xác minh webhook vì provider timeout.
2. Retry mọi event ngay lập tức, không giới hạn.
3. Dùng DB admin credential nếu account runtime thiếu quyền sau failover.
4. Tắt audit trong 30 phút để tăng throughput.
5. Cho tenant A dùng thêm worker quota không giới hạn rồi xử lý sau.

### Yêu cầu người học

1. Chỉ ra ít nhất năm **bất biến** có nguy cơ bị phá.
2. Phân loại những đề xuất nào **không thể chấp nhận** và vì sao.
3. Xác định boundary và control nào cần hành động trước: webhook, broker, DB, audit, quota, IAM.
4. Thiết kế hành vi khi payment state **unknown** nhưng request đã được nhận.
5. Giải quyết redelivery sau DB failover với idempotency và reconciliation.
6. Thiết kế audit outcome cho request được chấp nhận nhưng chưa biết commit.
7. Đề xuất circuit breaker, retry budget, backpressure và ưu tiên xử lý theo tenant.
8. Nêu ít nhất sáu metrics/alerts phải có để đánh giá phục hồi.
9. Viết tám ca kiểm thử ALLOW/DENY/fault với expected DB/outbox/audit state.
10. Định nghĩa tiêu chí PASS/FAIL và rủi ro cần chủ sở hữu phê duyệt.

### Hướng giải tham khảo

- Không bỏ webhook signature: giữ event chưa verify ở trạng thái từ chối/quarantine và có retry có giới hạn.
- Không coi payment service timeout là settled payment; yêu cầu nguồn trạng thái đã xác minh hoặc đợi reconciliation.
- Dùng idempotency key gắn với order/event/tenant và constraint DB; không có side effect lặp sau redelivery.
- Giữ runtime DB role giới hạn; lỗi quyền phải được sửa qua IAM/DB grants có review, không tự dùng credential admin.
- Với audit bắt buộc, dùng durable outbox/buffer được thiết kế hoặc tạm dừng thao tác nhạy cảm; không tắt ghi audit im lặng.
- Áp bulkhead, quota, fair scheduling và backpressure theo workload/tenant; không để một tenant chiếm toàn bộ tài nguyên dùng chung.
- Theo dõi `payment_verification_unknown`, `consumer_redelivery`, `idempotency_conflict`, `db_commit_unknown`, `outbox_lag`, `audit_ingestion_lag`, `tenant_latency_p95`, `pdp_unavailable` và các chỉ số của hệ thống thật.
- Sau phục hồi, đối soát enrollment, payment, outbox và event/notification; audit outcome phải phân biệt `PENDING`, `UNKNOWN`, `COMMITTED`.
- Không đóng incident chỉ dựa trên việc HTTP error giảm; cần bằng chứng không có grant chéo tenant/chưa thanh toán và các client hợp lệ có thể hoàn thành tác vụ.

## 31. Checklist tự đánh giá chất lượng bài thực hành

- [ ] Có sơ đồ luồng và trust boundary của các thành phần gặp lỗi.
- [ ] Có invariant bảo mật và mục tiêu availability/recovery riêng.
- [ ] Có phân loại lỗi trước/sau commit và trường hợp không biết kết quả.
- [ ] Đã tính đến redelivery, duplicate và out-of-order events.
- [ ] Không có nhánh fail-open khi thiếu identity/policy/payment/signature.
- [ ] Có data isolation và resource isolation giữa tenant.
- [ ] Có audit cho hành động quan trọng, gồm người khởi tạo, quyết định và outcome thực.
- [ ] Có kế hoạch giới hạn dữ liệu trong log/trace/alert.
- [ ] Có metrics phản ánh business correctness, không chỉ CPU và status code.
- [ ] Có runbook và người chịu trách nhiệm khi dependency không khả dụng.
- [ ] Có backup/restore và đối soát những hệ thống ngoài transaction.
- [ ] Có negative tests quan sát DB, broker, storage và audit sau lỗi.
- [ ] Có điều kiện stop rollout, rollback an toàn và phê duyệt residual risks.
- [ ] Có bằng chứng thực tế để phân biệt PASS với NEEDS_EVIDENCE.

## 32. Ghi nhớ

**Checklist resilience, audit và observability** là công cụ buộc người thiết kế trả lời ba câu hỏi liên kết: **khi có lỗi hệ thống sẽ giữ bất biến gì; sau sự kiện có chứng minh được ai đã làm gì và kết quả nào thực sự xảy ra; hiện tại có quan sát được dấu hiệu suy giảm để phục hồi đúng cách không?**

Resilience không được đánh đổi bằng bỏ xác thực, cấp quyền quá mức hoặc biến trạng thái không biết thành thành công. Audit không chỉ là log mà cần nguồn định danh đáng tin, semantics outcome, tính bền vững, giới hạn quyền và bảo vệ riêng tư. Observability không chỉ là dashboard mà cần những tín hiệu gắn với critical flow, alert có người xử lý, khả năng truy vết và kiểm thử các điểm mù.

Một thiết kế đủ điều kiện review phải nối được **threat → invariant → control → failure behavior → audit/telemetry → test → evidence → owner**. Kết luận chỉ có giá trị trong phạm vi đã xác minh: người có quyền vẫn hoàn thành nghiệp vụ, hành động ngoài quyền không tạo side effect, và khi thành phần lỗi hoặc phục hồi, hệ thống không tự đánh mất ranh giới tin cậy.
