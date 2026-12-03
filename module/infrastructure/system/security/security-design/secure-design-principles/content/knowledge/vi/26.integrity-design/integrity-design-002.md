# Chống sửa dữ liệu trái phép

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **tính toàn vẹn dữ liệu (integrity)** với **tính bí mật (confidentiality)** và **tính sẵn sàng (availability)**; nhận diện sửa đổi trái phép dù dữ liệu vẫn được truyền qua TLS và mã hóa khi lưu.
2. Xác định **ai có quyền thay đổi trường nào, trên tài nguyên nào, ở trạng thái nào và bằng đường nào**, từ browser/API đến worker, cơ sở dữ liệu, bản sao và backup.
3. Thiết kế **security invariants**, state machine, object-level authorization, field allowlist, separation of duties và kiểm soát ranh giới tin cậy để ngăn mass assignment, BOLA/IDOR, ghi chéo tenant và bypass workflow.
4. Áp dụng **transaction, conditional update, optimistic locking, unique constraint, database role/RLS, audit và transactional outbox** để không dùng một lần kiểm tra quyền ở tầng ngoài thay cho bảo vệ tại điểm ghi.
5. Phân biệt **hash/checksum**, **HMAC**, **chữ ký số**, **AEAD**, **TLS/mTLS** và **tamper-evident log**; chọn phương án phát hiện sửa đổi có đối thủ thay vì chỉ bắt lỗi bit.
6. Thiết kế bảo vệ bản ghi, message, artifact, cấu hình, audit trail và backup trước tấn công sửa, thay thế, phát lại hoặc rollback một dữ liệu cũ từng hợp lệ.
7. Kiểm chứng các failure mode như policy timeout, DB conflict, race giữa revoke và commit, lộ khóa, broker redelivery, admin bypass, failover và stale snapshot bằng kiểm thử có quan sát **side effect thật**.
8. Lập quyết định kiến trúc (ADR) và checklist trước triển khai phù hợp với nguyên tắc **least privilege, secure defaults, defense in depth và fail secure**.

## 1. “Sửa dữ liệu trái phép” cụ thể là gì?

Một dữ liệu có **integrity** khi trạng thái của nó phản ánh đúng những thay đổi **được phép** theo quy tắc nghiệp vụ, thẩm quyền và trình tự của hệ thống. Không chỉ là “file không bị hỏng” hay “hash còn khớp”.

Ví dụ SaaS quản lý thanh toán:

- Nhân viên tenant A sửa số tài khoản ngân hàng của nhà cung cấp tenant B.
- Người dùng thường gửi `{"role": "admin"}` tới API cập nhật hồ sơ và một generic serializer lưu nguyên trường này.
- Một worker có credential database owner cập nhật hóa đơn trực tiếp, bỏ qua bước phê duyệt hai người.
- Kẻ tấn công gửi lại lệnh thanh toán **đã có chữ ký hợp lệ**, gây ghi nhận giao dịch lần thứ hai.
- Một người quản trị có quyền thay file audit và tính lại hash của toàn bộ nhật ký để che hành động.
- Một snapshot database cũ từng hợp lệ được phục hồi mà không kiểm tra epoch, khiến quyền đã thu hồi xuất hiện lại.

Điểm chung là **trạng thái hệ thống bị thay đổi hoặc bị chấp nhận như đúng** khi không có quyền hợp lệ trong thời điểm và bối cảnh thực hiện.

> **Bất biến:** Không có chủ thể nào được làm thay đổi tài nguyên nhạy cảm ngoài **đúng action, đối tượng, tenant, trường, trạng thái và thẩm quyền đã được chứng minh**; mọi đường ghi đều phải chịu kiểm soát tương đương, và lỗi xác minh không được biến thành PERMIT.

Trong chương **Integrity design**, bảo vệ tính toàn vẹn là một quyết định kiến trúc xuyên suốt nhiều lớp, không phải chỉ thêm một hàm `sha256()` vào model.

### 1.1. Phân biệt ba thuộc tính bảo mật

| Thuộc tính | Câu hỏi | Ví dụ vi phạm |
|---|---|---|
| **Confidentiality** | Ai được xem dữ liệu? | Đọc hóa đơn của tenant khác |
| **Integrity** | Ai được thay đổi dữ liệu, bằng điều kiện nào? | Sửa `payee_account` ngoài quy trình |
| **Availability** | Hệ thống có tiếp tục phục vụ đúng thời điểm không? | Khóa toàn bộ bảng hoặc làm queue ngừng chạy |

Một sự cố có thể tác động cả ba thuộc tính. Ví dụ attacker chiếm credential DB owner có thể đọc hồ sơ (confidentiality), sửa số dư (integrity) và xóa bảng (availability).

### 1.2. Phân biệt integrity “bit-level” và integrity “business-level”

Một checksum giúp phát hiện bytes của file thay đổi do lỗi truyền hoặc lưu. Nhưng nếu người có quyền ghi thay file rồi **tính checksum mới**, hệ thống chỉ so checksum mới với file mới sẽ không phát hiện thao túng.

Tương tự, database vẫn nhất quán về kiểu dữ liệu, khóa ngoại và transaction sau khi một nhân viên **thay người nhận tiền trái quy trình**. Business integrity cần có **authorization, workflow state và nguồn sự thật đáng tin**.

## 2. Các khái niệm quan trọng

| Khái niệm | Vai trò trong integrity | Giới hạn |
|---|---|---|
| **Authentication** | Biết actor/workload nào đang yêu cầu | Danh tính hợp lệ không chứng minh có quyền sửa object |
| **Authorization** | Xác định action/resource/tenant được phép | Chỉ kiểm tra tại UI có thể bị bypass |
| **Field allowlist / DTO** | Chỉ nhận trường client được sửa | Không thay kiểm tra state, version, owner |
| **State machine** | Chỉ chấp nhận chuyển trạng thái hợp lệ | Một service có quyền DB cao vẫn có thể bypass |
| **Database constraint** | Chặn một số trạng thái không hợp lệ, duplicate | Không tự biết consent, approval hoặc policy bên ngoài |
| **Transaction** | Gộp nhiều cập nhật thành commit/rollback nhất quán | Không bao trùm API ngoài DB nếu không có protocol riêng |
| **Optimistic concurrency** | Phát hiện cập nhật dựa trên version đã cũ | Không tự giải quyết quyền, double-spend xuyên hệ thống |
| **HMAC** | Xác thực integrity message bằng khóa bí mật chung | Hai bên biết cùng key; không chống replay nếu thiếu state |
| **Digital signature** | Xác minh dữ liệu được ký bởi private key được phép | Không tự bảo đảm người ký **được phép** ký nội dung này |
| **AEAD** | Encryption có xác thực dữ liệu liên kết | Không tự bảo đảm business authorization hoặc anti-replay |
| **Tamper-evident log** | Phát hiện thay đổi bản ghi sau khi neo trusted digest | Không tự chống sửa/xóa nếu cùng actor kiểm soát cả log và anchor |
| **Tamper-resistant / immutable storage** | Tăng khó khăn cho sửa/xóa tùy kiến trúc | Cần IAM, retention, legal hold, recovery và kiểm thử thật |
| **Idempotency** | Không tạo side effect lặp khi gửi lại cùng operation | Không chứng minh request ban đầu có thẩm quyền |
| **Integrity provenance** | Biết nguồn/phiên bản/quy trình tạo dữ liệu | Nguồn được xác minh vẫn có thể đưa dữ liệu nghiệp vụ sai |

**Không có một công cụ đơn lẻ thay thế toàn bộ các lớp này.** HMAC dùng đúng nhưng worker được cấp `UPDATE` trên mọi bảng vẫn có thể phá integrity qua đường DB.

## 3. Threat model: dữ liệu có thể bị sửa ở những điểm nào?

Giả sử một nền tảng nhiều tenant tiếp nhận yêu cầu cập nhật người nhận thanh toán và xử lý theo job.

```mermaid
flowchart LR
    B["Browser / API client chưa tin"] --> G["Gateway / authentication"]
    G --> UC["Use case + object authorization"]
    UC --> IN[("Durable job / inbox")]
    IN --> W["Worker identity riêng"]
    W --> DB[("Payment DB")]
    UC --> DB
    DB --> O[("Transactional outbox")]
    O --> P["Payment partner adapter"]
    UC --> A[("Audit / tamper-evident trail")]
    W --> A
    ADM["Admin / maintenance / migration"] -. "Đường có quyền cao" .-> DB
    BK[("Backup / snapshot")] -. "Restore" .-> DB
```

Các trust boundaries cần kiểm soát:

1. **Client → gateway:** JSON, headers, IDs, `tenant_id`, `approved=true`, `version` đều có thể bị sửa. TLS không khiến payload của client trở nên đáng tin.
2. **Gateway → use case:** principal phải đến từ authentication adapter; **object authorization** vẫn cần kiểm tra tại application.
3. **Use case → database:** repository/DB role phải giảm quyền; áp điều kiện tenant, trạng thái, version và field tại điểm ghi.
4. **Use case → queue:** một message mang `job_id` không tự chứng minh ai đã duyệt; queue có thể giao lại hoặc bị một workload khác ghi vào.
5. **Worker → database/partner:** workload identity không đồng nghĩa business permission; cần job assignment, grant, state và idempotency.
6. **Application → audit:** bên thực hiện thay đổi không được tự chỉnh/sửa lịch sử để che dấu.
7. **Admin/maintenance → database:** script, migration và break-glass không được là backdoor ngoài policy.
8. **Backup/snapshot → hệ thống chạy:** khôi phục dữ liệu cũ có thể làm hồi sinh quyền hoặc trạng thái đã thu hồi; cần version/epoch/reconciliation.

### 3.1. Attacker có thể là ai?

- Người dùng đã đăng nhập nhưng chỉ có quyền trên vài đối tượng.
- Tenant admin cố sửa dữ liệu ngoài tenant của họ.
- Một partner gửi payload hợp lệ về mặt TLS nhưng sai nội dung.
- Workload bị chiếm hoặc có quyền IAM/DB quá rộng.
- Người nội bộ có quyền vận hành một phần hệ thống.
- Kẻ lấy được secret, token, message, snapshot hoặc build artifact cũ.
- Một lỗi code, race condition hoặc retry vô ý cũng có thể tạo **hậu quả giống một cuộc tấn công**.

### 3.2. Tài sản cần bảo vệ

- Số dư, tài khoản người nhận, trạng thái thanh toán, giới hạn chuyển tiền.
- Identity/role/ACL, policy, consent và approval records.
- Hóa đơn, chứng từ, dữ liệu cá nhân và phân loại dữ liệu.
- Bản ghi tác vụ/job, transaction ledger, event stream và outbox.
- Audit logs, signing keys, trust store, config và artifacts triển khai.
- Backup, dữ liệu phục hồi, replication watermark và sequence/epoch.

### 3.3. Xác định mức tin cậy của mỗi nguồn

| Nguồn | Có thể giả định gì? | Không nên giả định gì? |
|---|---|---|
| Browser hoặc external API | Có input cần parse/validate | User/tenant/role/approval do input tự khai là thật |
| Identity provider đáng tin | Identity/claims sau xác minh đúng issuer/audience | Actor có quyền sửa mọi resource |
| Internal queue | Có message được broker chuyển tới | Sender nghiệp vụ đã được phê duyệt |
| Internal service | Có workload identity sau mTLS/STS | Có quyền dùng DB owner hoặc đại diện mọi user |
| Database | Có dữ liệu đã lưu và constraints | Mọi bản ghi đã qua đúng workflow nếu có đường bypass |
| Audit log cùng DB | Có nhật ký hoạt động | Không thể bị cùng DB owner thay |
| Signed artifact | Chữ ký/chain có thể xác minh | Phiên bản không bị downgrade hoặc signer có quyền phát hành bất kỳ release |
| Backup | Có snapshot để phục hồi | Snapshot mới nhất và đã có quyền sử dụng sau revoke |

## 4. Xác định security invariants trước khi viết API

Một **security invariant** là điều bắt buộc đúng ở mọi đường truy cập, mọi trạng thái và mọi lỗi được thiết kế.

Ví dụ quy trình phê duyệt chi tiền (`payout`):

| ID | Bất biến | Chủ thể cưỡng chế |
|---|---|---|
| I01 | Payout chỉ tồn tại trong một tenant có thẩm quyền | API, repository, DB scope |
| I02 | Chỉ role được cấp `payout:approve` được thực hiện | PDP/PEP, DB quyền hạn |
| I03 | Người lập payout **không tự duyệt** chính khoản chi | Use case + conditional UPDATE |
| I04 | Chỉ chuyển `PENDING_APPROVAL → APPROVED` | State machine + DB guard |
| I05 | Số tiền, tiền tệ và payee không được thay trong bước duyệt | DTO cho từng action, immutable columns/workflow |
| I06 | Cập nhật dùng `expected_version`, không ghi đè thay đổi mới | Transaction / CAS |
| I07 | Một operation ID không tạo hai lần duyệt/chi | Unique constraint / inbox / partner idempotency |
| I08 | Chỉ phát event thành công **sau commit** hoặc cùng durable outbox | Transaction / outbox |
| I09 | Audit ghi real actor, target, before/after state và decision | Durable audit/trace |
| I10 | Khi PDP/DB/audit bắt buộc lỗi, không báo PERMIT/success sai | Fail secure |
| I11 | Không có đường worker/admin bypass policy thường quy | IAM/DB role, SoD, maintenance policy |
| I12 | Không thể rollback về policy/grant đã bị vô hiệu mà không phát hiện | Epoch/version + recovery |

### 4.1. Integrity phải được định nghĩa theo tác vụ

Ví dụ `update_profile` có thể cho phép user sửa `display_name` nhưng không được sửa `tenant_id`, `account_status`, `mfa_enabled` hoặc `risk_score`.

Cùng một HTTP method `PATCH` có thể chứa các field có mức nhạy cảm khác nhau. Phải phân biệt **trường tự quản lý** và **trường chỉ cập nhật qua một workflow riêng**.

### 4.2. “Luôn hợp lệ” và “chỉ hợp lệ khi có thẩm quyền”

Một cơ sở dữ liệu có thể đặt:

```sql
CHECK (amount_minor > 0)
```

để ngăn số tiền âm, nhưng không biết user nào có quyền duyệt. Ngược lại, PDP trả PERMIT không chứng minh tiền tệ, trạng thái hoặc số tiền có hợp lệ. **Business constraints và authorization là hai tuyến phòng vệ bổ sung**.

## 5. Input validation và mass assignment: chỉ nhận những field được phép

### 5.1. Phản ví dụ từ JSON

```python
# PHẢN VÍ DỤ: dữ liệu client có thể sửa mọi thuộc tính model.
def patch_payout(request, payout, repository):
    for field, value in request.json.items():
        setattr(payout, field, value)
    repository.save(payout)
```

Một user có quyền sửa ghi chú có thể gửi:

```json
{
  "description": "Chi phí dịch vụ tháng 11",
  "status": "APPROVED",
  "approved_by": "admin",
  "payee_bank_account": "attacker-controlled-account",
  "tenant_id": "another-tenant",
  "amount_minor": 99999999
}
```

Framework serializer, ORM `update(**payload)` hoặc thư viện mapping có thể âm thầm nhận các trường **không xuất hiện trên giao diện**. Ẩn nút trên frontend không bảo vệ backend.

### 5.2. Thiết kế command theo nhiệm vụ

Thay vì `save_any_entity(payload)`, tách các use cases:

- `update_payout_description(actor, payout_id, description, expected_version)`
- `submit_payout(actor, payout_id, expected_version)`
- `approve_payout(actor, payout_id, expected_version)`
- `change_payee_account(actor, payout_id, account_ref, approval_ref, expected_version)`
- `cancel_payout(actor, payout_id, reason, expected_version)`

Mỗi command có **field allowlist**, actor/tenant/resource scope, state transitions và policy khác nhau.

### 5.3. Bản ghi không được tin chỉ vì đã được parse

JSON schema có thể xác nhận `status` là một enum hợp lệ, nhưng user vẫn không được quyền thay field `status`. **Validation** kiểm tra định dạng/phạm vi dữ liệu; **authorization** kiểm tra thẩm quyền. Cần cả hai.

### 5.4. Kiểu dữ liệu và biến đổi parser

- Giới hạn request size, nesting depth và số field.
- Định nghĩa cách xử lý duplicate JSON keys; tốt nhất từ chối payload mơ hồ ở đường nhạy cảm.
- Không tự đổi `true`, `"true"`, `1` thành cùng giá trị quyền nếu protocol không quy định.
- Kiểm soát Unicode normalization, số thập phân và rounding trong tiền tệ.
- Dùng minor units nguyên phù hợp hoặc numeric decimal chính xác, không dùng float cho số tiền tài chính.
- Không để frontend quyết định actor, approver, `created_at` hay `policy_version`.
- Từ chối trường thừa khi contract nhạy cảm, thay vì âm thầm lưu.

## 6. Object-level authorization: chống sửa chéo đối tượng/tenant

Một request có token hợp lệ:

```http
PATCH /api/invoices/inv-42
Authorization: Bearer <token>
Content-Type: application/json

{"description":"Đã thanh toán"}
```

Không có bảo đảm `inv-42` thuộc tenant hoặc phạm vi user. Nếu backend chỉ kiểm tra `user.is_authenticated`, attacker có thể sửa object bằng cách thay ID.

### 6.1. Kiểm tra đúng năm yếu tố

**Subject + action + resource + tenant + context.**

| Yếu tố | Ví dụ | Nguồn tin |
|---|---|---|
| Subject | User `alice`, workload `billing-worker` | Authentication adapter |
| Action | `invoice:edit_description` | Route/use case phía server |
| Resource | Invoice `inv-42` và owner/ACL | Resource repository có tenant scope |
| Tenant | `tenant-a` thuộc session và resource | Identity/tenant authority + data |
| Context | Step-up, purpose, support grant, state/version | Policy/trusted state |

Từ `tenant_id` do client gửi chỉ là **đầu vào cần đối chiếu**, không phải bằng chứng.

### 6.2. Chính sách role không thay resource policy

Một account có role `accountant` trong tenant A không được sửa invoice của tenant B chỉ vì role tên giống nhau. Ngay trong tenant A, khoản chi của người khác có thể yêu cầu separation of duties hoặc phê duyệt bổ sung.

Một policy tổng quát `allow if role == accountant` không đủ cho object nhạy cảm.

### 6.3. Khi resource chưa tồn tại

Với create, hệ thống phải kiểm tra quyền **tạo dưới tenant/container nào** và giá trị khởi tạo hợp lệ. Không cho client tự đặt `id`, `tenant_id`, `owner_id`, `approved_at` hoặc `is_system=true` nếu các trường đó phải do server quyết định.

### 6.4. Field-level integrity

Có những trường user được sửa và những trường chỉ thay khi event có thẩm quyền:

| Trường | Đường hợp lệ | Đường phải từ chối |
|---|---|---|
| `display_name` | User cập nhật qua profile API | Worker bulk update theo input trái phép |
| `payee_account` | Workflow duyệt thay thông tin ngân hàng | Generic PATCH profile/payout |
| `approved_by` | Server lấy từ principal đã xác thực khi approval hợp lệ | Client tự gửi trong JSON |
| `tenant_id` | Tạo từ tenant authority và mapping resource | User tự chuyển tenant để lấy dữ liệu |
| `created_at` | Server/DB authority | Client lùi thời gian nhằm bypass policy |
| `risk_classification` | Risk engine hoặc admin policy có thẩm quyền | User tự giảm classification |
| `role/permissions` | IAM workflow, SoD, audit | API cập nhật hồ sơ chung |

## 7. State machine: không cho nhảy trạng thái

Một khoản chi có thể có state machine:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: maker submit
    SUBMITTED --> PENDING_APPROVAL: validate / risk checks
    PENDING_APPROVAL --> APPROVED: approver khác maker
    PENDING_APPROVAL --> REJECTED: approver reject
    APPROVED --> DISPATCHED: authorized worker + idempotency
    DISPATCHED --> SETTLED: trusted settlement event
    DISPATCHED --> FAILED: trusted failure
    REJECTED --> [*]
    SETTLED --> [*]
    FAILED --> [*]
```

Các chuyển trạng thái phải gắn với:

- **Actor/workload** có thẩm quyền cho transition.
- **Precondition**: trạng thái hiện tại, expected version, business rules.
- **Resource scope**: tenant, owner, payee và giới hạn số tiền.
- **Side effects**: ghi audit/outbox, lệnh external và báo cáo.
- **Failure semantics**: nếu một bước không hoàn tất, có còn ở trạng thái cũ không?

### 7.1. Không cho caller chọn trạng thái đích tùy ý

```python
# PHẢN VÍ DỤ:
repository.set_status(payout_id, request.json["status"])
```

Một API tổng quát dùng cho cả submit, approve, settle và cancel tạo nhiều đường bypass. Nên dùng method theo transition (`approve_pending_payout`, `mark_settled_from_verified_provider_event`) thay vì `set_status_any`.

### 7.2. Side effect phải tương thích với transition

Không phát lệnh ngân hàng khi còn `PENDING_APPROVAL`. Không tự đánh dấu `SETTLED` chỉ vì gửi lệnh tới partner thành công: outcome có thể vẫn pending hoặc unknown. Cần đối soát và event settlement có nguồn tin cậy, business idempotency.

## 8. TOCTOU: kiểm tra đúng nhưng ghi sai vì trạng thái đổi

**Time-of-check/time-of-use**: lúc kiểm tra, điều kiện đúng; lúc thực thi, điều kiện đã thay.

Ví dụ:

1. Alice tải payout `P-7` với `status=PENDING_APPROVAL`, `version=8`.
2. Bob sửa payee account, version tăng lên 9.
3. Alice vẫn dùng form cũ để approve.
4. Một generic `save(payout)` ghi đè version 9 hoặc phê duyệt người nhận mới **không được Alice xem**.

Nếu chỉ kiểm tra policy trước rồi ghi theo ID không điều kiện, hệ thống có thể tạo hành vi không được người phê duyệt dự kiến.

### 8.1. Optimistic concurrency

Một cách giữ tính toàn vẹn là **compare-and-swap** theo trạng thái/version:

```sql
UPDATE payouts
SET status = 'APPROVED',
    approved_by = :verified_actor_id,
    version = version + 1,
    approved_at = CURRENT_TIMESTAMP
WHERE id = :payout_id
  AND tenant_id = :verified_tenant_id
  AND status = 'PENDING_APPROVAL'
  AND version = :expected_version
  AND created_by <> :verified_actor_id
RETURNING id, version;
```

- `:verified_actor_id`, `:verified_tenant_id` phải đến từ identity/policy phía server.
- `expected_version` có thể bắt đầu từ client nhưng **phải đối chiếu với DB hiện tại**, không tự được xem là quyền.
- `status` và `created_by` giữ state machine/SoD tại điểm ghi.
- Không có row cập nhật nghĩa là **conflict, sai scope hoặc state đã đổi**; không bỏ điều kiện để ép thành công.
- Các thông tin mà approver đã xem (amount/payee) phải được giữ nguyên trong phiên bản đã duyệt, hoặc yêu cầu phê duyệt lại khi thay.

### 8.2. Tách business authorization khỏi DB condition

Một SQL query không tự gọi PDP khi quyền dựa trên nhóm, risk policy hoặc consent bên ngoài. Use case phải quyết định action với principal, tenant, payout, approval state và policy. SQL là **phòng vệ chiều sâu** giúp bảo đảm các preconditions không bị thay giữa check và commit.

### 8.3. Transaction isolation là quyết định kiến trúc

Các chế độ isolation có trade-off khác nhau về performance và anomaly. Với workflow có nhiều bản ghi liên quan (số dư, hạn mức, 2 approvals), có thể cần row locking, unique constraint, constraint trên tổng, serializable transaction hoặc một mô hình ledger phù hợp. Không dựa vào optimistic version của **một hàng** để chứng minh mọi invariant xuyên nhiều hàng.

### 8.4. Quyền bị thu hồi trong khoảng check–commit

Nếu user mất quyền sau khi PDP trả PERMIT nhưng trước commit, cần định nghĩa **điểm hiệu lực thu hồi**:

- Với thao tác ít rủi ro, có thể chấp nhận quyền tại lúc admission trong một phiên rất ngắn theo policy.
- Với cấp IAM, chuyển tiền, đổi khóa hoặc dữ liệu đặc biệt nhạy cảm, có thể cần kiểm tra grant/version ở transaction/commit boundary hoặc cơ chế authority chặt hơn.

**Không gọi một race chưa giải quyết là “đã được bảo vệ” chỉ vì UI/API trước đó kiểm tra quyền.**

## 9. Database integrity: constraints, role và RLS

Database là điểm chặn quan trọng, nhưng chỉ hữu ích khi app/worker **không có quyền bỏ qua tất cả kiểm soát**.

### 9.1. Chọn database constraints theo invariant

Một số ví dụ schema:

```sql
CREATE TABLE payouts (
    id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    created_by TEXT NOT NULL,
    amount_minor BIGINT NOT NULL CHECK (amount_minor > 0),
    currency CHAR(3) NOT NULL,
    payee_ref TEXT NOT NULL,
    status TEXT NOT NULL CHECK (
        status IN (
            'DRAFT', 'SUBMITTED', 'PENDING_APPROVAL',
            'APPROVED', 'DISPATCHED', 'SETTLED',
            'FAILED', 'REJECTED'
        )
    ),
    version BIGINT NOT NULL CHECK (version >= 1),
    approved_by TEXT,
    approved_at TIMESTAMPTZ,
    CHECK (
        (status IN ('APPROVED', 'DISPATCHED', 'SETTLED')
         AND approved_by IS NOT NULL)
        OR status NOT IN ('APPROVED', 'DISPATCHED', 'SETTLED')
    )
);
```

**Không sử dụng schema minh họa nguyên xi cho production.** Nó không thể bảo vệ mọi state transition, multi-currency rules hoặc SoD. `approved_by` có thể được gán bởi app có quyền ghi rộng, nên cần role/transaction/workflow kiểm soát.

### 9.2. Role theo chức năng

- Customer-facing API chỉ được thao tác những bảng/column cần thiết.
- Payout approval service có thể gọi stored procedure hoặc statement với điều kiện hẹp.
- Settlement worker không có quyền tự sửa `approved_by`, `amount_minor` hoặc `payee_ref`.
- Reporting job đọc projection theo scope, không có `UPDATE` trên ledger.
- Migration/restore role là đường vận hành đặc quyền riêng, yêu cầu approval/JIT/audit.
- Không dùng DB owner hoặc superuser làm tài khoản runtime mặc định.

Đặc quyền tối thiểu là lớp phòng vệ nếu application code hoặc JSON parser bị khai thác.

### 9.3. PostgreSQL RLS và giới hạn

PostgreSQL Row-Level Security có thể giới hạn hàng theo tenant ở DB nếu cấu hình đúng. Nhưng **owner, superuser và role có quyền BYPASSRLS** có các ngoại lệ; stored function/role switching, pool context và migration cũng phải được review. RLS **không tự hiểu tất cả approval workflow**.

Một mẫu ý tưởng cho kết nối trong transaction:

```sql
BEGIN;
SET LOCAL app.tenant_id = :verified_tenant_id;

-- Các statement dùng database role có RLS đúng.
UPDATE payouts
SET status = 'APPROVED'
WHERE id = :payout_id
  AND tenant_id = current_setting('app.tenant_id', true)
  AND status = 'PENDING_APPROVAL'
  AND version = :expected_version;

COMMIT;
```

Chỉ sử dụng tenant context khi **được thiết lập từ principal đã xác minh** và role DB không có đường tự đổi tenant tùy ý để vượt policy. Nếu caller có thể tự `SET app.tenant_id` thành tenant khác và policy không kiểm soát, biến session context không còn là ranh giới tin cậy. Thực tế cần kiểm tra role, cách set/reset khi connection pooling, tenant authorization ở application và những ngoại lệ RLS.

### 9.4. Column-level integrity

Không phải mọi trường đều có thể sửa bởi cùng service. Có thể dùng column privileges, stored procedures, views và domain boundaries để một worker chỉ được cập nhật `settlement_status` theo event đã xác thực. Một service có quyền `UPDATE payouts` toàn bảng có thể bypass nhiều bất biến application nếu bị chiếm.

### 9.5. Rà soát đường SQL trực tiếp

Cần tìm và thử:

- Raw SQL/bulk update bỏ ORM hooks/global filters.
- Admin console trực tiếp sửa bảng.
- Data migration/hotfix/recovery scripts.
- Stored procedure chạy với quyền definer cao.
- Triggers, materialized views, replication consumers.
- Support tooling và debug endpoint.
- ORM `save()` hàng loạt sau khi deserialize request.

**Nguồn quyền nguy hiểm nhất thường là những đường ít được review**, không phải route HTTP chính.

## 10. Atomicity, outbox và audit khi một hành động tạo nhiều tác động

Một hành động duyệt payout có thể yêu cầu:

1. Chuyển trạng thái trong DB.
2. Ghi audit không sửa được tùy ý.
3. Phát event để worker gửi lệnh thanh toán.
4. Gửi thông báo cho người tạo.

Phản ví dụ:

```python
# PHẢN VÍ DỤ: gửi lệnh trước rồi mới lưu DB.
partner.send_transfer(payout)
database.mark_approved(payout.id)  # Có thể thất bại.
```

Nếu partner xử lý thành công nhưng DB rollback, hệ thống có thể tạo khoản chuyển tiền ngoài quy trình.

### 10.1. Transactional outbox

```mermaid
sequenceDiagram
    participant U as User đã xác thực
    participant APP as Approval use case
    participant DB as DB transaction
    participant OUT as Outbox dispatcher
    participant W as Settlement worker
    participant EXT as Payment partner
    U->>APP: Approve payout P-7 (expected version)
    APP->>APP: Authn + authz + SoD + business rules
    APP->>DB: Conditional state update + audit + outbox
    alt Cập nhật/thỏa invariant
        DB-->>APP: COMMIT success
        APP-->>U: APPROVED (không phải đã chuyển tiền)
        OUT->>DB: Claim pending outbox event
        OUT->>W: Deliver event (có thể trùng)
        W->>W: Verify job identity/scope/idempotency
        W->>EXT: Transfer với business idempotency key
        EXT-->>W: Outcome / pending / unknown
    else Conflict / dependency failure
        DB-->>APP: ROLLBACK hoặc conflict
        APP-->>U: Không báo approval thành công
    end
```

Một transaction DB **không kéo dài qua** remote payment API. Outbox giúp lưu ý định phát event cùng business state; downstream vẫn có thể nhận event trùng và phải có idempotency.

### 10.2. Không ghi audit thành công trước khi commit

Nếu audit “approved” được gửi trước rồi DB rollback, audit sai về outcome. Nếu DB commit rồi process crash trước khi gọi logger, có thể **mất audit bắt buộc**. Với thao tác nhạy cảm, cần chọn một cơ chế như:

- Ghi audit record/outbox trong cùng transaction với state change.
- Gửi audit tới sink bền vững có receipt và xử lý failure đã được review.
- Có correlation giữa intent, committed state và external outcome.

Không khẳng định **mọi audit phải cùng một DB transaction** nếu kiến trúc phân tán không cho phép; bất biến là **không đánh dấu thành công khi nghĩa vụ audit thiết yếu chưa được bảo đảm**.

### 10.3. Audit và business state khác nhau

`APPROVED` là kết quả phê duyệt; `DISPATCHED` là đã phát lệnh; `SETTLED` là đối tác/hệ thống có thẩm quyền xác nhận thanh toán. Không dùng một `success=true` cho cả ba trạng thái; làm vậy khiến sự cố retry hoặc phát lại event bị che giấu.

## 11. Idempotency, replay và duplicate modification

Một message có HMAC hợp lệ có thể bị gửi lại. Một HTTP request có token hợp lệ có thể được retry sau timeout. **Integrity** yêu cầu lặp cùng operation không tạo trạng thái trái ý định.

### 11.1. Các ID cần phân biệt

| ID | Định danh | Điều cần bảo vệ |
|---|---|---|
| Request ID | Một lần HTTP delivery/trace | Logging/correlation, không tự chống double payment |
| Idempotency key | Một operation logic của actor/tenant | Không áp cùng key cho payload khác, retention/uniqueness |
| Event ID | Một event được producer phát | Durable inbox chống xử lý lại |
| Transaction/payment ID | Khoản tiền nghiệp vụ | Unique constraint/ledger, không duplicate settlement |
| Job ID | Một tác vụ bất đồng bộ đã cấp | Job lease/assignment và retry |
| Nonce | Một authenticated delivery | Atomic anti-replay ledger trong scope |
| Version/epoch | Trạng thái/thứ tự đã được xác thực | Chống rollback/stale transitions |

Không nên đổi event ID khi signer rotate key, rồi xem cùng payment như event mới. Tương tự, thêm `request_id` mới cho mỗi retry không thay thế một **business idempotency key ổn định**.

### 11.2. Durable inbox và unique constraint

Một thiết kế có thể dùng:

```sql
CREATE TABLE inbound_events (
    trusted_sender TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    payload_digest TEXT NOT NULL,
    status TEXT NOT NULL,
    result_ref TEXT,
    PRIMARY KEY (trusted_sender, tenant_id, event_id)
);
```

- `trusted_sender` phải được xác minh qua signature/identity, không chỉ là string client tự khai.
- Same event ID với **digest khác** → conflict cần audit, không coi là retry bình thường.
- Same event ID đã `COMPLETED` → trả outcome cũ/ACK phù hợp, không thực hiện lần hai.
- Same event ID đang xử lý → lease/claim protocol, không chạy song song.
- Crash trước commit và sau commit cần được test riêng.

### 11.3. Exactly-once có phạm vi

Broker hoặc database có thể cung cấp một số guarantee **trong phạm vi riêng**, nhưng không mặc nhiên làm external API/email/payment chỉ thực thi một lần. Cần idempotency ở điểm side effect, state machine và reconciliation.

### 11.4. Replay một trạng thái cũ từng hợp lệ

Một lệnh `grant-role(user=alice, role=admin)` ký hợp lệ vào tháng trước không được tự thực thi lại sau khi role bị thu hồi. Signature bảo vệ authenticity của lệnh gốc, không chứng minh lệnh vẫn còn hiệu lực hôm nay.

Với config/policy/identity state, cần `sequence`, `epoch`, phiên bản policy hoặc authorization hiện tại để ngăn **rollback/replay of previously valid state**.

## 12. Hash, HMAC, chữ ký số và AEAD: dùng đúng mục đích

| Cơ chế | Cần bí mật gì? | Chứng minh điều gì? | Không chứng minh điều gì? |
|---|---|---|---|
| Checksum/CRC | Không | Phát hiện nhiều lỗi ngẫu nhiên trong truyền/lưu | Chống attacker chủ động sửa dữ liệu |
| SHA-256 hash | Không | Hai chuỗi bytes có digest tương ứng; đối chiếu khi digest đáng tin | Ai đã tạo bytes; attacker không thể tính lại hash |
| HMAC-SHA-256 | Shared secret | Integrity/authenticity giữa bên giữ cùng secret | Bên nào trong hai bên tạo message, quyền nghiệp vụ, freshness |
| Digital signature | Private key ở signer, public key trusted ở verifier | Signature được tạo bởi key hợp lệ cho bytes/canonical message | Signer được phép phát hành mọi policy/action, chống replay |
| AEAD | Khóa mã hóa/xác thực, nonce đúng | Confidentiality và integrity ciphertext/AAD theo algorithm | Dữ liệu không bị gửi lại, actor được phép cập nhật DB |
| TLS/mTLS | Khóa phiên, identity certificates phù hợp | Bảo vệ kết nối/peer trên từng hop | Tính toàn vẹn business state sau TLS termination |
| Authenticated log chain | Hash/signature/key + anchor ngoài quyền sửa | Phát hiện sửa lịch sử nếu verifier có anchor đáng tin | Tự chặn xóa log hoặc bảo đảm mọi event đều được ghi |

### 12.1. Vì sao hash của file không đủ chống người sửa có chủ đích?

```text
file.csv        = bản dữ liệu đã bị sửa
file.sha256     = SHA-256 do cùng attacker tính lại
```

Verifier thấy hash khớp nhưng không biết **manifest/hash được phép** đến từ đâu. Một digest chỉ là chứng cứ mạnh khi **digest hoặc manifest nằm trong một kênh có integrity/trust riêng** (chữ ký số, HMAC, signed release manifest, kho metadata chỉ owner có thể cập nhật...).

### 12.2. HMAC có gì hơn hash?

HMAC dùng một khóa bí mật chung. Nếu attacker chỉ sửa payload mà không biết key, họ không tạo được MAC đúng cho payload mới. Nhưng:

- Ai có secret HMAC đều có thể tạo thông điệp có MAC hợp lệ.
- Phải giới hạn key theo **sender, purpose, môi trường**.
- Một HMAC hợp lệ không chứng minh action còn được phép hoặc message chưa bị replay.
- Key rotation/revocation phải kiểm tra cả các bản sao message đã ký cũ.

### 12.3. Chữ ký số và trust anchor

Một phần mềm cập nhật có thể nhận gói đã ký bằng private key của release service. Client phải biết **public key/trust anchor** từ nguồn được kiểm tra trước, xác minh signer, release channel và phiên bản.

Nếu attacker có quyền thay **cả artifact lẫn trust store**, chữ ký của artifact không còn là phòng vệ đủ. Bảo vệ quyền thay trust anchor cũng là integrity design.

### 12.4. AEAD và encryption

AEAD có thể phát hiện ciphertext/tag bị sửa khi key/nonce/AAD dùng đúng; nhưng ứng dụng vẫn có thể giải mã và chấp nhận **ciphertext hợp lệ cũ** nhiều lần. Với dữ liệu có thứ tự/phiên bản, cần chống replay/rollback ở tầng ứng dụng.

**Không tự xây crypto scheme.** Dùng thư viện/protocol đáng tin, thiết kế key custody, purpose, nonce lifecycle, issuer policy và error handling rõ.

## 13. Bảo vệ thông điệp giữa các service

Một worker nhận message:

```json
{
  "sender": "billing-api",
  "tenant_id": "tenant-a",
  "job_id": "job-17",
  "payout_id": "p-7",
  "approved": true,
  "amount_minor": 250000
}
```

Dù đi qua một queue “nội bộ”, `approved=true` không đủ để chi tiền. Message có thể được phát từ workload khác, redeliver, sửa bởi actor có quyền broker hoặc tồn tại sau grant revoke.

### 13.1. Thiết kế thay thế

- Message mang **job ID và routing metadata tối thiểu**, không phải root credential/approval tự khai.
- Worker có workload identity riêng, được phép nhận đúng queue/loại job.
- Worker tra **job record có thẩm quyền**, trạng thái, tenant, payout/resource, signer/grant/version.
- Kiểm tra business policy tại execution khi yêu cầu.
- Chỉ dùng partner capability/credential scoped do adapter có thẩm quyền cấp.
- Dùng lease/idempotency/unique constraint; không phát tác động trùng.
- Audit real actor, approver, workload và job/transaction ID.

### 13.2. Khi cần ký message

Đối tác hoặc control-plane message có thể cần chữ ký/HMAC trên:

- Issuer/sender và target audience.
- Tenant, action, resource/job ID, purpose.
- Canonical method/path hoặc event type.
- Body digest tính từ bytes thực sự.
- `issued_at`, expiry, nonce/event ID/sequence.
- Key ID được đối chiếu trong **trusted registry**.

**Không ký mỗi body rồi để attacker đổi tenant/action trong header.** Không tự tải public key do message gắn URL rồi dùng nó làm trust anchor.

### 13.3. Canonicalization

Chữ ký cần định nghĩa **bytes được ký chính xác**. JSON có thể thay thứ tự field, duplicate keys, encoding, Unicode, số học và whitespace. Một signer ký raw bytes nhưng verifier parse rồi serialize lại khác cách có thể tạo lỗi sai chữ ký hoặc xử lý một nội dung **khác với nội dung đã xác minh**.

Cần giao thức canonicalization có kiểm soát, parser strict, byte limits và kiểm thử JSON/header ambiguity. Đối với dữ liệu nhạy cảm, từ chối duplicate keys hoặc dạng nhập mơ hồ theo contract.

### 13.4. Không biến kiểm tra signature thành PERMIT

Chữ ký đúng chứng minh nguồn và bytes theo key, **không tự chứng minh quyền hành động**. Một operator có quyền phát event “report ready” không đương nhiên có quyền phát event “payout settled” hoặc “grant admin role”.

## 14. Fail secure: khi không thể chứng minh integrity

| Tình huống lỗi | Phản ứng nguy hiểm | Phản ứng an toàn |
|---|---|---|
| PDP timeout | `except: approve()` | Không chuyển trạng thái nhạy cảm |
| DB version mismatch | Bỏ version check và update lại | Conflict/reload/approval lại khi cần |
| Chữ ký webhook sai | Tin vì nguồn IP nằm trong allowlist | Từ chối và audit metadata |
| HMAC key service lỗi | Chấp nhận message không MAC “tạm” | Dừng/defer, không tạo tác động |
| Audit bắt buộc không ghi được | Commit rồi báo thành công, mất dấu vết | Durable audit trong transaction hoặc policy failure |
| Outbox dispatcher lỗi | Phát external API trực tiếp không kiểm soát | Retry idempotent từ durable outbox |
| Redis/inbox lỗi | Coi event chưa từng xử lý | Không tự cho double processing; dùng authority khác đã chứng minh |
| RLS/DB tenant scope lỗi | Chuyển sang DB owner | Không bypass; khôi phục dependency |
| Partner timeout sau transfer | Gửi lại lệnh không key | Outcome unknown → query/reconcile/idempotency |
| Restore snapshot cũ | Chấp nhận grant/epoch cũ | Kiểm tra integrity/epoch, recovery theo policy |
| Build signature không hợp lệ | Deploy vì checksum khớp | Từ chối/rollback bằng artifact đã xác minh |
| Root key bị nghi lộ | Tiếp tục tin signature từ key cũ | Rotate/revoke/recovery trust anchor, audit phạm vi |
| Phản hồi 403 sau khi ghi DB | Chỉ nhìn HTTP status và coi an toàn | Fail test vì side effect đã xảy ra |

**Không có PERMIT hoặc chứng cứ integrity phù hợp không phải là lý do mở rộng quyền.** Một hệ thống có thể tiếp tục phục vụ tính năng public/đọc ít rủi ro theo policy, nhưng không thực hiện thao tác tài chính, IAM hoặc quản trị khi không chứng minh được thẩm quyền.

## 15. Tamper-evident audit: phát hiện sửa lịch sử, không chỉ ghi log

Một hệ thống tài chính có thể ghi:

```text
2026-12-03T09:00Z actor=agent-7 action=payout:approve id=p-7
```

Nhưng nếu cùng credential DB được quyền sửa cả bảng payout và bảng audit, attacker có thể **sửa payout rồi xóa dòng log**. Một audit record nằm cạnh dữ liệu không tự bảo vệ trước cùng failure domain.

### 15.1. Phân biệt ba yêu cầu

1. **Audit completeness:** sự kiện bắt buộc có được ghi không? Có mất event khi service crash?
2. **Audit immutability/tamper resistance:** người thao tác có thể xóa, sửa hay rút ngắn retention không?
3. **Tamper evidence:** nếu có sửa, một verifier độc lập có phát hiện không?

Một hash chain **chủ yếu giải quyết phát hiện thay đổi**, không tự ngăn việc xóa file, tính lại cả chuỗi hoặc bỏ ghi event ngay từ đầu.

### 15.2. Hash chain có điểm neo tin cậy

Với các sự kiện được serialize **theo một canonical format duy nhất**, có thể xây:

```text
H0 = trusted_genesis_digest
Hi = SHA256(domain_tag || sequence_i || H(i-1) || canonical(event_i))
```

- `sequence_i` tăng đơn điệu và gắn với stream/tenant.
- `domain_tag` tách mục đích, tránh dùng digest giữa các protocol nhầm lẫn.
- `H(i-1)` liên kết sự kiện với lịch sử trước đó.
- `event_i` được canonicalize đúng, chống JSON/parser ambiguity.
- Một **head digest định kỳ** cần được ký hoặc neo ở nơi nằm ngoài quyền sửa của actor đang vận hành hệ thống chính.

```mermaid
flowchart LR
    G["Genesis H0"] --> E1["Event 1 / H1"]
    E1 --> E2["Event 2 / H2"]
    E2 --> E3["Event 3 / H3"]
    E3 --> E4["Event 4 / H4"]
    E4 --> AN[("Independent signed anchor / WORM")]
    AUD["Independent verifier"] -->|"Compare head + sequence + completeness"| AN
```

**Nếu attacker được sửa mọi event và tính lại mọi digest, rồi tự thay anchor**, verifier có thể không phát hiện. Vì vậy anchor/khóa ký phải có IAM và failure domain tách biệt.

### 15.3. Bằng chứng chống cắt cụt

Hash chain thuần không ngăn attacker **xóa toàn bộ các event cuối** rồi trình ra một prefix hợp lệ. Cần một **expected latest sequence/head** từ hệ thống độc lập, checkpoint ký theo epoch, monitoring ingestion gap hoặc một cơ chế append-only có quyền xóa bị hạn chế.

### 15.4. Merkle tree và signed checkpoint

Khi số event lớn, một Merkle tree có thể hỗ trợ chứng minh một record thuộc tập log theo signed root/checkpoint. Nhưng chữ ký root cũng cần issuer authority, phiên bản, timestamp/provenance và checkpoint continuity để phát hiện **log bị thay toàn bộ hoặc lịch sử bị rollback**.

### 15.5. Vận hành audit

- Audit sink dùng workload identity riêng và quyền write-only/append-only khi nền tảng hỗ trợ.
- Người thực hiện operation không có quyền xóa hoặc đổi retention của audit liên quan.
- Dữ liệu audit hạn chế PII/secret: actor, action, object, tenant, decision, result, version, correlation đủ cho truy vết.
- Có kiểm tra định kỳ từ verifier độc lập trên **cả chain integrity lẫn event coverage**.
- Phân loại sự cố khi audit sink down; không gán `SUCCESS` nếu nghĩa vụ audit bắt buộc không có bằng chứng durable.
- Ngăn operator tự backdate/sửa clock để làm audit sai trình tự.

## 16. Backup, restore, replication: integrity không chỉ ở bản chính

Một bản sao được mã hóa vẫn có thể chứa **dữ liệu cũ, bị sửa hoặc thiếu sự kiện**.

### 16.1. Nguy cơ của snapshot rollback

Giả sử lúc 10:00 user `bob` bị thu hồi quyền admin và policy epoch tăng từ 101 lên 102. Bản backup lúc 09:00 chứa epoch 101. Nếu restore backup mà hệ thống chấp nhận epoch cũ, Bob có thể được cấp lại quyền **từng hợp lệ trong quá khứ**.

Cần:

- Phân biệt backup dữ liệu và **authority/epoch** của quyền đang hiện hành.
- Định nghĩa nguồn version có thẩm quyền nằm ngoài bản restore có thể bị rollback.
- Kiểm tra backup manifest/digest/signature từ nguồn tin cậy.
- Đối chiếu transaction sequence, CDC offsets, audit checkpoints và những business events sau snapshot.
- Có phương án restore tới một **recovery environment cô lập** trước khi chuyển traffic.
- Không cho phục hồi snapshot kéo theo quyền DB owner, root key hoặc security flags cũ mà không review.

### 16.2. Integrity của backup và quyền xóa

| Control | Mục đích | Lưu ý |
|---|---|---|
| Encrypted backup | Bảo vệ confidentiality của bản sao | Encryption không chứng minh snapshot mới nhất |
| Signed manifest/hash từ nguồn độc lập | Phát hiện sửa bytes | Nếu attacker ký lại thì mất giá trị |
| Versioning/Object Lock/WORM | Giảm xóa/ghi đè trái phép | IAM, retention, bypass privileges phải được test |
| Backup role tách restore role | Giảm blast radius | Không để app runtime tự xóa cả bản chính và backup |
| Offline/immutable copy | Kháng ransomware hoặc admin compromise | Cần quy trình cập nhật và kiểm thử khả năng phục hồi |
| Restore rehearsal | Chứng minh thực sự phục hồi được | Test RBAC/epoch/audit sau restore |
| Monotonic checkpoint | Phát hiện rollback state | Checkpoint phải có authority tách biệt |

### 16.3. Replication không tự sửa dữ liệu sai

Nếu app ghi một bản cập nhật trái phép ở primary, replication có thể **nhân bản lỗi đó rất nhanh**. Multi-AZ/replica tăng availability chứ không tự xác minh business integrity. Cần version/history, audit, constraints và quy trình khôi phục có xác thực.

### 16.4. Kịch bản split-brain

Hai leader có thể cùng chấp nhận một lệnh không idempotent trong network partition. Với tiền và quyền IAM, cần **single-writer/consensus/quorum hoặc uniqueness có thẩm quyền** trong phạm vi nghiệp vụ, không chỉ kỳ vọng eventual consistency sẽ hợp nhất trạng thái đúng.

## 17. Cấu hình, bản build và dữ liệu pipeline cũng cần bảo vệ integrity

### 17.1. Signed release không thay authorization phát hành

Một artifact có chữ ký hợp lệ của key CI/CD không tự an toàn nếu:

- Một pipeline ít quyền được phép sử dụng cùng signing key với pipeline release.
- Attacker thay `deployment_manifest` nhưng chữ ký chỉ bao phủ binary.
- Registry tag `latest` trỏ sang artifact khác dù digest chưa được pin.
- Một release cũ đã bị thu hồi được deploy lại.
- Build chạy trên runner bị chiếm và ký artifact độc hại.

Thiết kế cần **provenance**, artifact digest, issuer purpose, signer IAM, approval, artifact identity/target environment và anti-rollback khi phù hợp.

### 17.2. Đường kiểm chứng khi deploy

```mermaid
flowchart LR
    SRC["Source đã review"] --> CI["Build identity có scope"]
    CI --> ART["Artifact digest + provenance"]
    ART --> SIGN["Signing service theo release policy"]
    SIGN --> REG[("Registry có quyền giới hạn")]
    REG --> DEP["Deployment verifier"]
    DEP --> RULE{"Signature + issuer + digest + environment + version?"}
    RULE -- "Không" --> REJ["Reject deployment"]
    RULE -- "Có" --> RUN["Deploy identity có kiểm soát"]
    RUN --> MON["Runtime config/drift monitoring"]
```

Không chỉ kiểm tra checksum do chính registry không tin cung cấp. Verifier cần anchor/policy đáng tin độc lập, và không được tự tắt signature verification khi gặp lỗi.

### 17.3. Data pipeline: ETL và CDC

Một quá trình ingest dữ liệu bên ngoài cần phân biệt:

- **Nguồn dữ liệu đã xác thực:** partner/file source/service nào?
- **Dữ liệu đã được kiểm tra cấu trúc:** schema, encoding, size, field/currency.
- **Dữ liệu có quyền cập nhật:** nguồn này được sửa record/tenant nào?
- **Sequence/version:** bản mới có đè bản mới hơn hay không?
- **Tính đầy đủ:** có event bị mất, tái phát hoặc đến sai thứ tự không?
- **Bằng chứng:** raw artifact digest, ingest job ID, parser version, business decision và audit.

Một file CSV có HMAC hợp lệ của partner vẫn không thể được dùng để thay bảng role admin nếu mục đích ký chỉ là đối soát thanh toán.

### 17.4. Configuration drift

Khi một operator đổi config runtime trực tiếp ngoài IaC/review path, source code vẫn an toàn nhưng production có thể khác. Giám sát thay đổi IAM, DB roles, webhook secret mapping, feature flag và security policy. Đường khôi phục cấu hình phải giữ **approved desired state** thay vì chấp nhận “last saved state” vô điều kiện.

## 18. Khóa, credential và quyền vận hành ảnh hưởng tới integrity

Một message được ký bằng HMAC không thể chống sửa nếu mọi worker đều được đọc secret và tự tạo message hợp lệ.

### 18.1. Key/secret phải có chủ sở hữu và purpose

| Key/credential | Người/đường được dùng | Phạm vi không được mở |
|---|---|---|
| Payment webhook HMAC key | Verifier/sender cụ thể | Không dùng để ký IAM command |
| CI release signing key | Signer kiểm tra approval release | Worker dev không ký production release |
| Database writer role | API cụ thể với grants/columns giới hạn | Không dùng owner/superuser mọi tầng |
| KMS Decrypt key | Workload và object/purpose được phép | Không giải mã mọi tenant |
| Audit checkpoint signing key | Audit integrity service được kiểm soát độc lập | Actor thay payout không có Sign quyền này |
| Backup restore identity | Quy trình khôi phục JIT có review | Runtime app không tự restore/drop database |
| Partner API credential | Adapter được phép với scope | Không đưa vào queue/common package |

### 18.2. KMS/HSM không thay policy

Private key không thể export khỏi HSM vẫn có thể bị **lạm dụng chức năng ký** nếu một workload được gọi `Sign` tùy ý. Cần kiểm tra purpose, request signer, approval, allowed key, audience và audit. Với các lệnh rủi ro cao, nên đóng API thành operation nghiệp vụ như `sign_approved_release_manifest(...)`, không cấp `sign_anything(bytes)` rộng cho mọi client.

### 18.3. Rotating key không được reset history

- Khi đổi HMAC key A→B, cùng event ID không trở thành event mới.
- Khi đổi signing key release, một artifact cũ bị revoke không tự được tin lại.
- Khi revoke DB/IAM credential, cả pooled sessions, jobs, workers và replicas phải tuân thủ propagation SLA.
- Key mới cần được phân phối qua trust boundary đã xác minh, không từ message chưa tin cậy.

### 18.4. Quy trình break-glass

Một trường hợp khẩn cấp có thể cần can thiệp dữ liệu trực tiếp. Đây phải là **workflow có danh tính cá nhân, lý do, approval phù hợp, TTL/JIT, phạm vi, audit và hậu kiểm**, không phải một backdoor vĩnh viễn `FORCE_UPDATE=true` hoặc `db_owner` chia sẻ.

## 19. Security contract cho thao tác phê duyệt payout

Trước khi viết code, định nghĩa hợp đồng:

| Thành phần | Yêu cầu |
|---|---|
| **Operation** | `payout:approve` trên chính `payout_id` |
| **Caller** | Principal đã xác minh, tenant và phiên/step-up phù hợp |
| **Resource** | Payout thật do repository scoped trả, có amount, payee, maker, status, version |
| **Policy** | PDP trả PERMIT rõ; actor có quyền approver tại tenant và không phải maker |
| **State** | Chỉ `PENDING_APPROVAL`; amount/payee/tenant không đổi trong bước duyệt |
| **Concurrency** | `expected_version` và snapshot được đối chiếu ở DB transaction |
| **Side effect** | Cập nhật trạng thái/approver + audit + outbox nguyên tử |
| **External effect** | Worker sau commit, idempotency/settlement reconciliation riêng |
| **Failure** | DENY, UNKNOWN, dependency failure, state conflict không thành success |
| **Audit** | Real actor, payout, tenant, phiên bản, policy, operation ID và outcome |
| **Privileges** | API/worker role tối thiểu; không có đường owner bypass |
| **Rollback/recovery** | Không hồi sinh grant cũ, không nhân đôi external transfer |

### 19.1. Đường đi của một PERMIT hợp lệ

```mermaid
flowchart TD
    R["Request: actor + payout ID + expected version"] --> AUTH{"Actor authenticated / step-up valid?"}
    AUTH -- "Không" --> STOP["Reject / no sensitive side effect"]
    AUTH -- "Có" --> READ["Scoped resource lookup"]
    READ --> SCOPE{"Tenant, state, maker, version, fields valid?"}
    SCOPE -- "Không" --> STOP
    SCOPE -- "Có" --> PDP{"PDP returns exact PERMIT?"}
    PDP -- "Không hoặc unavailable" --> STOP
    PDP -- "Có" --> TX["DB transaction: conditional update + audit + outbox"]
    TX --> COMMIT{"Commit success?"}
    COMMIT -- "Không" --> STOP
    COMMIT -- "Có" --> DONE["Approved, external settlement later"]
```

**Một lần PERMIT không tự làm request idempotent**, và một commit thành công không chứng minh partner đã chuyển tiền. Kiến trúc phải giữ các trạng thái này tách biệt.

## 20. Ví dụ Python: phê duyệt có điều kiện, không nhận state từ client

Đây là **mã minh họa kiến trúc**, không kết nối DB thật. Authentication adapter phải tạo `VerifiedActor` từ identity đã kiểm chứng. Repository phải đảm bảo update, audit và outbox trong **một transaction bền vững**. Mọi dữ kiện như role, tenant, expected payout version được xác minh ở đúng nguồn.

### 20.1. Data model, policy và repository port

```python
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from enum import Enum
from threading import Lock
from typing import Protocol


class AccessDenied(Exception):
    pass


class ApprovalConflict(Exception):
    pass


class SecurityDependencyUnavailable(Exception):
    pass


class Decision(Enum):
    PERMIT = "permit"
    DENY = "deny"
    UNKNOWN = "unknown"


class CommitOutcome(Enum):
    APPLIED = "applied"
    CONFLICT = "conflict"
    DUPLICATE = "duplicate"


@dataclass(frozen=True)
class VerifiedActor:
    actor_id: str
    tenant_id: str
    authenticated: bool
    step_up_until: datetime


@dataclass(frozen=True)
class Payout:
    payout_id: str
    tenant_id: str
    created_by: str
    status: str
    version: int
    amount_minor: int
    currency: str
    payee_ref: str
    approved_by: str | None = None


class PayoutRepository(Protocol):
    def get_for_tenant(
        self, *, payout_id: str, tenant_id: str
    ) -> Payout | None: ...

    def approve_with_audit_outbox(
        self, *,
        payout_id: str, tenant_id: str, actor_id: str,
        expected_version: int, expected_amount_minor: int,
        expected_currency: str, expected_payee_ref: str,
        operation_id: str,
    ) -> CommitOutcome: ...
    # Hợp đồng triển khai thực:
    # - conditional update với đúng tenant/state/version/maker/fields
    # - unique operation_id trong namespace nghiệp vụ
    # - audit + outbox trong cùng một DB transaction
    # - nếu audit/outbox lỗi -> rollback toàn bộ
    # - không gọi partner trước khi commit


class PayoutPolicy(Protocol):
    def decide(
        self, *, actor: VerifiedActor, payout: Payout,
        action: str
    ) -> Decision: ...


class ApprovePayout:
    ACTION = "payout:approve"

    def __init__(
        self, repository: PayoutRepository, policy: PayoutPolicy
    ):
        self.repository = repository
        self.policy = policy

    def execute(
        self,
        actor: VerifiedActor,
        *,
        payout_id: str,
        expected_version: int,
        operation_id: str,
        now: datetime,
    ) -> None:
        # Actor phải được xác minh tại authentication boundary.
        if (
            not actor.authenticated
            or not actor.actor_id
            or not actor.tenant_id
            or actor.step_up_until.tzinfo is None
            or now.tzinfo is None
            or now >= actor.step_up_until
            or not payout_id
            or type(expected_version) is not int
            or expected_version < 1
            or not operation_id
            or len(operation_id) > 128
        ):
            raise AccessDenied()

        try:
            payout = self.repository.get_for_tenant(
                payout_id=payout_id, tenant_id=actor.tenant_id
            )
        except Exception as exc:
            raise SecurityDependencyUnavailable() from exc

        if (
            payout is None
            or payout.payout_id != payout_id
            or payout.tenant_id != actor.tenant_id
            or payout.created_by == actor.actor_id
            or payout.status != "PENDING_APPROVAL"
            or payout.version != expected_version
            or payout.amount_minor <= 0
            or not payout.currency or not payout.payee_ref
        ):
            raise AccessDenied()

        try:
            decision = self.policy.decide(
                actor=actor, payout=payout, action=self.ACTION
            )
        except Exception as exc:
            raise SecurityDependencyUnavailable() from exc
        if decision is not Decision.PERMIT:
            raise AccessDenied()

        # Atomic CAS phải kiểm tra lại các field trong transaction,
        # vì dữ liệu có thể đổi sau lúc PDP cấp PERMIT.
        try:
            result = self.repository.approve_with_audit_outbox(
                payout_id=payout.payout_id,
                tenant_id=payout.tenant_id,
                actor_id=actor.actor_id,
                expected_version=payout.version,
                expected_amount_minor=payout.amount_minor,
                expected_currency=payout.currency,
                expected_payee_ref=payout.payee_ref,
                operation_id=operation_id,
            )
        except Exception as exc:
            raise SecurityDependencyUnavailable() from exc

        if result is not CommitOutcome.APPLIED:
            # Duplicate/conflict không phát thêm side effect.
            raise ApprovalConflict()
        # Thành công nghĩa là trạng thái và audit/outbox commit,
        # KHÔNG có nghĩa tiền đã được partner chuyển.
```

### 20.2. Những điều use case bảo đảm — và chưa bảo đảm

- Request **không chứa `status="APPROVED"` hoặc `approved_by` để backend tin**; server quyết định state/actor.
- Tenant, payout ID, maker, state, version, amount và payee đều được kiểm tra trước policy.
- Policy chỉ cho phép khi trả đúng `Decision.PERMIT`; `UNKNOWN` và timeout không trở thành quyền.
- Repository port yêu cầu **conditional update + audit + outbox** trong một transaction.
- Version và các field quan trọng được đối chiếu lại ở DB, giúp ngăn duyệt dữ liệu **đã đổi sau khi người duyệt xem**.
- Duplicate/conflict không bị ép thành success và không tự gọi partner.
- Authentication/step-up được xác minh **ở tầng ngoài**; Python dataclass không ngăn caller tự dựng actor giả nếu API wiring sai.
- Demo chưa giải quyết đầy đủ **revoke giữa PDP check và commit**; yêu cầu production phải thêm grant/policy version check ở điểm có thẩm quyền nếu SLA bắt buộc.
- Demo chỉ mô tả atomic DB side effects. Settlement worker cần identity, idempotency và reconciliation riêng.
- Một generic app role có quyền UPDATE mọi column vẫn có thể đi vòng guard này nếu bị chiếm; IAM/DB permission phải giới hạn.

### 20.3. SQL transaction mẫu cho repository

Một implementation có thể dùng sequence sau trong **một transaction**:

```sql
BEGIN;

-- Kiểm tra/tạo operation ID idempotent, có unique key với scope.
-- Nhánh duplicate cần trả outcome cũ hoặc CONFLICT theo contract,
-- không được thực thi lại phần chuyển trạng thái.

UPDATE payouts
SET status = 'APPROVED',
    approved_by = :verified_actor_id,
    approved_at = CURRENT_TIMESTAMP,
    version = version + 1
WHERE id = :payout_id
  AND tenant_id = :verified_tenant_id
  AND status = 'PENDING_APPROVAL'
  AND version = :expected_version
  AND created_by <> :verified_actor_id
  AND amount_minor = :expected_amount_minor
  AND currency = :expected_currency
  AND payee_ref = :expected_payee_ref
RETURNING id, tenant_id, version;

-- Nếu không có đúng một hàng, ROLLBACK và báo conflict.
-- Chỉ khi update thành công:
INSERT INTO integrity_audit (
    operation_id, actor_id, tenant_id, resource_id,
    action, outcome
) VALUES (
    :operation_id, :verified_actor_id, :verified_tenant_id,
    :payout_id, 'payout:approve', 'APPLIED'
);

INSERT INTO outbox_events (
    operation_id, tenant_id, event_type, resource_id
) VALUES (
    :operation_id, :verified_tenant_id,
    'payout.approved', :payout_id
);

COMMIT;
```

**Đoạn SQL thể hiện contract, không phải script chạy ngay:** Cần thiết kế schema/unique constraint cho `operation_id`, thực thi nhánh duplicate atomically, kiểm tra số row, rollback khi audit/outbox lỗi, chọn isolation và xử lý retry theo database cụ thể. Một transaction không tự bao phủ payment provider. Việc dùng raw SQL này cũng cần **verified identity, DB role/RLS và policy** phía application.

## 21. Unit test âm cho use case integrity

Fake sau chỉ mô phỏng hợp đồng atomic commit. Nó **không thay database integration test**, không chứng minh IAM/RLS hay transaction trên các dịch vụ thật.

```python
class FakeRepository:
    def __init__(self, payout):
        self.payout = payout
        self.calls = 0
        self.audit = []
        self.outbox = []
        self.seen_operations = set()
        self.fail_audit = False
        self.fail_read = False
        self._lock = Lock()

    def get_for_tenant(self, *, payout_id, tenant_id):
        if self.fail_read:
            raise TimeoutError("DB unavailable")
        # Cố ý trả cả payout sai tenant để thử defense in depth.
        return self.payout

    def approve_with_audit_outbox(
        self, *, payout_id, tenant_id, actor_id,
        expected_version, expected_amount_minor,
        expected_currency, expected_payee_ref, operation_id
    ):
        with self._lock:
            self.calls += 1
            current = self.payout
            if operation_id in self.seen_operations:
                return CommitOutcome.DUPLICATE
            if (
                current.payout_id != payout_id
                or current.tenant_id != tenant_id
                or current.created_by == actor_id
                or current.status != "PENDING_APPROVAL"
                or current.version != expected_version
                or current.amount_minor != expected_amount_minor
                or current.currency != expected_currency
                or current.payee_ref != expected_payee_ref
            ):
                return CommitOutcome.CONFLICT

            # Trong DB thật: audit/outbox + update cùng transaction.
            if self.fail_audit:
                raise OSError("durable audit unavailable")
            self.payout = replace(
                current,
                status="APPROVED",
                approved_by=actor_id,
                version=current.version + 1,
            )
            self.audit.append((operation_id, actor_id, payout_id))
            self.outbox.append((operation_id, "payout.approved"))
            self.seen_operations.add(operation_id)
            return CommitOutcome.APPLIED


class FakePolicy:
    def __init__(self, decision=Decision.PERMIT, fail=False):
        self.decision = decision
        self.fail = fail
        self.calls = 0

    def decide(self, *, actor, payout, action):
        self.calls += 1
        assert action == "payout:approve"
        if self.fail:
            raise TimeoutError("policy unavailable")
        return self.decision


def fixture():
    now = datetime(2026, 12, 3, 9, 0, tzinfo=timezone.utc)
    actor = VerifiedActor(
        actor_id="approver-bob",
        tenant_id="tenant-a",
        authenticated=True,
        step_up_until=now + timedelta(minutes=5),
    )
    payout = Payout(
        payout_id="p-7",
        tenant_id="tenant-a",
        created_by="maker-alice",
        status="PENDING_APPROVAL",
        version=8,
        amount_minor=250000,
        currency="VND",
        payee_ref="payee-18",
    )
    repository = FakeRepository(payout)
    policy = FakePolicy()
    return now, actor, repository, policy


def call(service, actor, now, *, version=8, op="approve-op-1"):
    return service.execute(
        actor,
        payout_id="p-7",
        expected_version=version,
        operation_id=op,
        now=now,
    )


def must_reject(fn):
    try:
        fn()
        assert False, "Unauthorized or conflicting write succeeded"
    except (
        AccessDenied, ApprovalConflict,
        SecurityDependencyUnavailable,
    ):
        pass


def test_authorized_approval_commits_once_with_audit_outbox():
    now, actor, repo, policy = fixture()
    call(ApprovePayout(repo, policy), actor, now)
    assert repo.payout.status == "APPROVED"
    assert repo.payout.version == 9
    assert repo.payout.approved_by == "approver-bob"
    assert repo.audit == [("approve-op-1", "approver-bob", "p-7")]
    assert repo.outbox == [("approve-op-1", "payout.approved")]


def test_cross_tenant_request_never_writes():
    now, actor, repo, policy = fixture()
    attacker = replace(actor, tenant_id="tenant-b")
    must_reject(lambda: call(ApprovePayout(repo, policy), attacker, now))
    assert repo.calls == 0 and repo.audit == []


def test_maker_cannot_approve_own_payout():
    now, actor, repo, policy = fixture()
    maker = replace(actor, actor_id="maker-alice")
    must_reject(lambda: call(ApprovePayout(repo, policy), maker, now))
    assert repo.calls == 0 and repo.payout.status == "PENDING_APPROVAL"


def test_policy_deny_and_unknown_have_no_side_effect():
    for decision in (Decision.DENY, Decision.UNKNOWN):
        now, actor, repo, policy = fixture()
        policy.decision = decision
        must_reject(lambda: call(ApprovePayout(repo, policy), actor, now))
        assert repo.calls == 0
        assert repo.audit == [] and repo.outbox == []


def test_policy_unavailable_never_falls_back_to_permit():
    now, actor, repo, policy = fixture()
    policy.fail = True
    must_reject(lambda: call(ApprovePayout(repo, policy), actor, now))
    assert repo.calls == 0 and repo.outbox == []


def test_changed_amount_or_payee_rejects_before_commit():
    now, actor, repo, policy = fixture()
    repo.payout = replace(repo.payout, amount_minor=0)
    must_reject(lambda: call(ApprovePayout(repo, policy), actor, now))
    assert repo.calls == 0
    now, actor, repo, policy = fixture()
    repo.payout = replace(repo.payout, payee_ref="")
    must_reject(lambda: call(ApprovePayout(repo, policy), actor, now))
    assert repo.calls == 0


def test_optimistic_lock_prevents_stale_version():
    now, actor, repo, policy = fixture()
    must_reject(lambda: call(
        ApprovePayout(repo, policy), actor, now, version=7
    ))
    assert repo.calls == 0 and repo.audit == []


def test_atomic_commit_rechecks_changed_resource_snapshot():
    now, actor, repo, policy = fixture()

    class ChangingPolicy(FakePolicy):
        def decide(self, *, actor, payout, action):
            # Mô phỏng ghi đồng thời sau khi use case đọc.
            repo.payout = replace(
                repo.payout, payee_ref="payee-changed", version=9
            )
            return Decision.PERMIT

    must_reject(lambda: call(
        ApprovePayout(repo, ChangingPolicy()), actor, now
    ))
    assert repo.calls == 1
    assert repo.audit == [] and repo.outbox == []


def test_audit_failure_does_not_leave_approved_state():
    now, actor, repo, policy = fixture()
    repo.fail_audit = True
    must_reject(lambda: call(ApprovePayout(repo, policy), actor, now))
    assert repo.payout.status == "PENDING_APPROVAL"
    assert repo.audit == [] and repo.outbox == []


def test_retry_after_commit_does_not_add_event():
    now, actor, repo, policy = fixture()
    service = ApprovePayout(repo, policy)
    call(service, actor, now)
    # Lần hai gặp conflict/stale status; không tạo side effect thứ hai.
    must_reject(lambda: call(service, actor, now))
    assert len(repo.audit) == 1 and len(repo.outbox) == 1


def test_step_up_expired_and_unauthenticated_rejected():
    now, actor, repo, policy = fixture()
    must_reject(lambda: call(
        ApprovePayout(repo, policy),
        replace(actor, authenticated=False), now
    ))
    must_reject(lambda: call(
        ApprovePayout(repo, policy),
        replace(actor, step_up_until=now), now
    ))
    assert repo.calls == 0
```

### 21.1. Các test âm cần bổ sung ở mức tích hợp

- Test **hai transaction song song** cùng version: đúng một update được commit.
- Test **real DB role** không được `UPDATE` trực tiếp các field/bảng trái scope.
- Test RLS/tenant context qua connection pool, raw SQL, stored procedure và bulk update.
- Test policy/grant bị thu hồi **giữa** PDP và DB commit theo SLA thực.
- Test audit/outbox failure **sau khi câu UPDATE đã chạy nhưng trước COMMIT**: toàn transaction rollback.
- Test crash sau DB commit nhưng trước HTTP response: retry không tạo event/transfer mới.
- Test webhook settlement phát lại, signature sai, sai tenant, account hoặc amount.
- Test external partner timeout sau transfer và idempotency/reconciliation.
- Test backup restore làm không hồi sinh grant cũ, audit anchor và expected version.
- Test direct admin/CLI path, không chỉ API normal request.

**Không khẳng định các test minh họa đã được thực thi.** Theo quy trình Step 4, đây là nội dung học thuật để người học triển khai và kiểm tra; đánh giá chuyên môn/tính đầy đủ sẽ được thực hiện ở giai đoạn QA riêng.

## 22. Ví dụ HMAC để phát hiện message bị sửa

Đoạn code sau cho thấy cách HMAC có thể phát hiện **bytes bị thay đổi** giữa signer/verifier, nhưng **không thực hiện authorization hoặc chống replay**.

```python
import hashlib
import hmac
import json


def canonical_command_bytes(
    *,
    sender: str, audience: str, action: str,
    tenant_id: str, resource_id: str, body: bytes,
) -> bytes:
    fields = {
        "protocol": "integrity-command-v1",
        "sender": sender,
        "audience": audience,
        "action": action,
        "tenant_id": tenant_id,
        "resource_id": resource_id,
        "body_sha256": hashlib.sha256(body).hexdigest(),
    }
    return json.dumps(
        fields, sort_keys=True, separators=(",", ":"),
        ensure_ascii=True,
    ).encode("ascii")


def sign_command(secret: bytes, canonical: bytes) -> str:
    return hmac.new(
        secret, canonical, hashlib.sha256
    ).hexdigest()


def verify_command(
    *,
    trusted_key: bytes,
    canonical: bytes,
    signature_hex: str,
) -> bool:
    if (
        not isinstance(signature_hex, str)
        or len(signature_hex) != 64
        or any(c not in "0123456789abcdef" for c in signature_hex)
    ):
        return False
    expected = sign_command(trusted_key, canonical)
    return hmac.compare_digest(expected, signature_hex)


def test_hmac_detects_body_change():
    secret = b"only-a-synthetic-education-secret"
    original = canonical_command_bytes(
        sender="billing", audience="settlement-worker",
        action="payout:dispatch", tenant_id="tenant-a",
        resource_id="p-7", body=b'{"amount_minor":250000}',
    )
    altered = canonical_command_bytes(
        sender="billing", audience="settlement-worker",
        action="payout:dispatch", tenant_id="tenant-a",
        resource_id="p-7", body=b'{"amount_minor":999999}',
    )
    signature = sign_command(secret, original)
    assert verify_command(
        trusted_key=secret, canonical=original,
        signature_hex=signature,
    )
    assert not verify_command(
        trusted_key=secret, canonical=altered,
        signature_hex=signature,
    )
```

### 22.1. Không biến code thành một giao thức tự chế

Mã này chỉ mô tả **một phần**:

- Cần issuer/key registry đáng tin, scope theo sender/environment/purpose, hạn dùng và key rotation.
- Receiver phải tự tính `body_sha256` từ **raw bytes nhận thật**, không tin digest do caller tự đưa vào.
- Parser phải giới hạn size, duplicate fields, canonical path/metadata ambiguity.
- Cần thêm `issued_at/expiry`, nonce, event ID hoặc sequence và **anti-replay store** nếu message có tác động.
- Cần xác minh tenant, action, resource, workload identity, job/approval record và state tại điểm thực thi.
- HMAC dùng shared secret; cả hai bên biết key có thể tạo MAC. Với yêu cầu non-repudiation/độc lập signer, cân nhắc digital signature và key custody phù hợp.
- Không log secret, raw payload nhạy cảm hoặc toàn bộ signed URL/token.

**Một signature đúng không phải một quyết định PERMIT.** Resource server vẫn có nhiệm vụ chặn hành động sai quyền.

## 23. Ma trận kiểm thử integrity IT01–IT36

| ID | Kịch bản | Bằng chứng mong đợi |
|---|---|---|
| IT01 | User thường gửi `status=APPROVED` qua generic profile PATCH | Field bị từ chối, state không đổi |
| IT02 | JSON chứa `tenant_id` khác tenant đã xác minh | Không cập nhật chéo tenant |
| IT03 | User A sửa payout ID của user B trong cùng tenant | Object-level policy từ chối nếu ngoài quyền |
| IT04 | Client tự gửi `approved_by=admin` | Backend lấy approver từ verified principal |
| IT05 | User tạo payout với `created_at`/`risk_score` tự chọn | Server/authority tạo field theo policy |
| IT06 | Maker tự duyệt khoản chi của mình | Separation of duties chặn |
| IT07 | Chuyển `DRAFT` thẳng sang `SETTLED` | State transition bị từ chối |
| IT08 | Approve payout đúng role nhưng sai tenant | DB/PEP không tạo side effect |
| IT09 | Payout bị đổi payee giữa check và commit | Expected fields/version conflict |
| IT10 | Hai approver đồng thời cập nhật cùng version | Chỉ một commit hợp lệ |
| IT11 | Payout đổi owner/state sau khi PDP PERMIT | Conditional DB guard ngăn ghi sai |
| IT12 | Grant bị revoke trước commit | Xử lý đúng revoke-at-commit policy/SLA |
| IT13 | PDP trả DENY/UNKNOWN hoặc timeout | Không phê duyệt, không enqueue payout |
| IT14 | DB conflict/unique violation | Không bypass predicate để force update |
| IT15 | Audit bắt buộc lỗi sau UPDATE nhưng trước COMMIT | Transaction rollback, không báo success |
| IT16 | Outbox insert lỗi | Không để payout APPROVED thiếu outbox bắt buộc |
| IT17 | HTTP response mất sau commit | Retry không tạo audit/outbox/payment trùng |
| IT18 | Broker giao cùng event hai lần | Durable inbox/idempotency chặn double effect |
| IT19 | Settlement webhook có HMAC sai hoặc body bị sửa | Không cập nhật trạng thái |
| IT20 | Signed message của tenant A phát lại ở tenant B | Sai scope/audience/permission bị từ chối |
| IT21 | Message đúng HMAC nhưng đã hết hạn hoặc nonce trùng | Anti-replay policy ngăn sử dụng |
| IT22 | HMAC key xoay A→B, cùng event ID | Business idempotency không reset |
| IT23 | User có DB role read-only thử UPDATE payout | Database từ chối |
| IT24 | Worker thử sửa payee/amount hoặc IAM role | Column/role policy chặn |
| IT25 | Dùng DB owner/BYPASSRLS từ app thường | Test/deployment review phát hiện |
| IT26 | ORM bulk update/raw SQL bỏ filter tenant | DB guard/RLS hoặc contract test ngăn |
| IT27 | Support CLI gọi thẳng DB không qua approval | Maintenance policy/JIT/audit được cưỡng chế |
| IT28 | Attacker sửa event audit và tính lại local hash chain | Independent anchor/verifier phát hiện |
| IT29 | Attacker cắt bỏ một đoạn cuối audit log | Signed sequence/checkpoint phát hiện |
| IT30 | Snapshot backup bị thay, manifest/hash cũng bị thay | Trusted signature/anchor từ nguồn độc lập từ chối |
| IT31 | Restore grant/policy epoch cũ | Anti-rollback/reconciliation chặn |
| IT32 | Artifact build bị sửa nhưng digest thay theo | Signed provenance/release policy từ chối |
| IT33 | Đổi trust anchor/issuer ngoài quy trình | IAM/review/monitoring phát hiện |
| IT34 | Region A/B cùng chấp nhận lệnh ghi ngoài quorum | Uniqueness/authority consistency ngăn double commit |
| IT35 | JSON/header chứa duplicate fields hoặc encoding mơ hồ | Parser/canonicalization từ chối hoặc xử lý xác định |
| IT36 | API trả 403 nhưng DB/queue/storage đã thay đổi | Test FAIL dù HTTP status trông đúng |

### 23.1. Test phải đo **hậu quả**, không chỉ status code

Một request trả `403` vẫn là lỗi integrity nếu:

- Database đã đổi số tiền hoặc tài khoản ngân hàng.
- Worker đã nhận lệnh chuyển khoản trong queue.
- Audit phát event “approved” trước khi transaction rollback.
- Signed URL được phát làm lộ file hoặc cho phép tải bản bị thay.
- Redis/cache có trạng thái PERMIT hoặc `approved=true` không có authority.
- Một region khác đã commit cùng operation.

Các phép kiểm tra cần so sánh **trước/sau** ở DB, queue, outbox, audit, external provider sandbox và những kho quyền liên quan. Không chỉ gọi API và đọc response.

### 23.2. Bằng chứng mẫu

```text
TEST_ID: IT15
ENVIRONMENT: staging cô lập với payout tổng hợp
ACTOR: approver-bob / tenant-a, session có step-up hợp lệ
RESOURCE: payout p-7, version 8, amount_minor=250000
ACTION: payout:approve
FAULT: audit/outbox insert thất bại sau conditional UPDATE
EXPECTED:
  - transaction rollback, payout vẫn PENDING_APPROVAL/version 8
  - không có outbox event thanh toán
  - không có external payment call
  - có metric/error để điều tra
OBSERVED: <ghi sau khi chạy>
DB_STATE_BEFORE_AFTER: <snapshot/diff đã lọc>
OUTBOX_AND_AUDIT: <record counts / correlation>
RESULT: <PASS/FAIL>
OWNER: <người thực hiện>
```

Không ghi PASS nếu chưa chạy. Dùng sandbox/credential/data test đã được ủy quyền, không kích hoạt chuyển tiền thật hoặc sửa IAM production để thử.

## 24. Case study: sửa người nhận thanh toán trong SaaS nhiều tenant

### 24.1. Kiến trúc ban đầu

Công ty SaaS cho doanh nghiệp quản lý nhà cung cấp, hóa đơn và giải ngân. Kiến trúc hiện có:

- Frontend ẩn `payee_bank_account`, nhưng API `PATCH /payouts/{id}` nhận **mọi field từ JSON**.
- API chỉ kiểm tra role `accountant`, không kiểm tra **tenant, payout owner hoặc trạng thái**.
- Worker và API dùng chung **DB owner password**.
- `approve()` đọc payout, sau đó `repository.save()` không có expected version.
- Approval ghi `approved_by` từ request body.
- Message trong queue có `approved=true` và số tiền, worker tin trực tiếp.
- Payment partner call được thực hiện **trước database commit**.
- Khi audit service timeout, API trả success và bỏ qua log.
- Redis dedup dựa trên request ID thay đổi mỗi retry, không dựa trên payment ID.
- Webhook partner dùng HMAC trên body nhưng không ràng buộc action, tenant hoặc event ID; không chống replay.
- Một operator có quyền sửa audit table và tải backup cũ trực tiếp vào production.
- CI/CD deploy theo tag image, không xác minh đúng digest/issuer/release approval.
- Team chỉ có test happy path và HTTP response, không kiểm tra side effect.

### 24.2. Đường tấn công giả định

1. Kẻ có tài khoản accountant tenant A biết payout ID của tenant B.
2. Gửi PATCH với `tenant_id=tenant-b`, `payee_bank_account` của attacker và `approved_by=manager-b`.
3. API chỉ kiểm tra role, serializer lưu mọi field và DB owner không ngăn tenant bypass.
4. Worker nhận `approved=true`, phát lệnh thanh toán trước commit.
5. Nếu API/DB xảy ra lỗi, request bị trả `500` nhưng payment có thể đã được gửi.
6. Retry với request ID mới gây thêm lệnh thanh toán.
7. Operator có quyền audit xóa dấu vết; bản backup lỗi được dùng làm bằng chứng “dữ liệu vẫn đúng”.

Tình huống này là **mô phỏng để phân tích kiến trúc**, không phải kết quả kiểm tra hệ thống thật.

### 24.3. Bảng phân tích nguyên nhân

| Điểm yếu | Security invariant bị vi phạm | Biện pháp cải thiện |
|---|---|---|
| Generic PATCH mọi field | Chỉ field được phép thay | DTO allowlist, command theo action |
| Chỉ kiểm tra role | Tenant/resource/action policy | Object-level authorization và tenant-scoped repository |
| DB owner chung | Least privilege và defense in depth | DB role/column privilege/RLS đúng scope |
| Save không version | Không ghi đè bản cập nhật mới | CAS/expected version và transaction guard |
| Client tự khai approver | Real actor được xác minh | Lấy actor từ authentication context |
| Message `approved=true` | Queue không là authority | Job record/grant được xác minh tại worker |
| External call trước commit | Tác động chỉ sau durable approval | Transactional outbox và idempotent adapter |
| Audit lỗi vẫn success | Audit obligation phải đạt | Atomic audit/outbox hoặc fail secure |
| Request ID cho duplicate | Operation/payout ID duy nhất | Business idempotency key + inbox/ledger |
| HMAC không bound scope/nonce | Chống tampering/replay/context swapping | Ký metadata, nonce/TTL, event ID, authz |
| Operator sửa audit/backup | Tamper evidence/provenance | WORM/independent anchor/IAM/recovery |
| CI deploy theo mutable tag | Artifact integrity | Digest pinning, issuer/signed provenance |
| Test chỉ status | No unauthorized side effect | Fault injection và before/after evidence |

### 24.4. Kiến trúc cải tiến

```mermaid
flowchart LR
    U["Authenticated accountant"] --> APP["Scoped payout use cases"]
    APP --> P["Policy: actor, action, tenant, payout, SoD"]
    APP --> D[("DB role hẹp + CAS + constraints")]
    D --> AU[("Transactional audit + outbox")]
    AU --> W["Worker identity riêng + job verification"]
    W --> EXT["Partner adapter: idempotency key"]
    EXT --> REC["Reconciliation / verified settlement"]
    AU --> TAMP[("Append-only audit + independent signed anchor")]
    BK[("Signed, versioned backup")] -. "Verified restore / anti-rollback" .-> D
    CI["Signed release/provenance"] -. "Controlled deployment" .-> APP
```

Các nguyên tắc chi phối:

1. Mỗi operation có **contract field/action/resource/state**.
2. Identity và tenant được xác minh ở boundary; policy thực thi trên object thật.
3. Tài khoản DB của runtime không được bỏ qua mọi integrity guard.
4. Transaction giữ approval, audit và outbox đồng bộ.
5. Worker không tự tin message từ queue; external effects idempotent.
6. Log và backup có trust anchor/quyền độc lập phù hợp.
7. Deployment pipeline không mở đường sửa policy hoặc release artifact ngoài approval.
8. Có test negative, race, failover, restore và hậu kiểm theo side effect.

### 24.5. Kế hoạch migration an toàn

1. **Inventory** dữ liệu, schema, writer roles và mọi entrypoint có thể UPDATE payout, role, ACL, audit.
2. **Phân loại dữ liệu/trường:** field thường, tài chính, IAM/secret, audit.
3. **Vô hiệu hóa nguy cơ cao:** chặn mass assignment, bỏ `approved=true` do caller tự khai, không dùng shared DB owner.
4. **Thiết kế use case/DTO và state machine** với các transitions được phép.
5. **Thêm uniqueness/version/constraints** và kiểm tra DB role/RLS runtime.
6. **Đưa audit + outbox vào transaction**, cấu hình idempotency cho worker/partner.
7. **Bảo vệ message signatures** bằng key scope, audience, event ID, expiration và anti-replay.
8. **Tách IAM cho signing/audit/backup/restore**, triển khai checkpoint độc lập nếu risk policy yêu cầu.
9. **Tích hợp deployment provenance** và anti-rollback với config/IAM.
10. **Chạy IT01–IT36**, ưu tiên concurrency, direct SQL, audit failure, timeout sau external commit và restore.
11. **Canary/monitor** conflict rate, unauthorized update attempts, audit gaps, duplicate events, integrity verification failures.
12. **Rollback có kiểm soát** về trạng thái đã xác minh, không bật `SKIP_AUTH` hay phục hồi grant/release bị thu hồi.

## 25. Architecture Decision Record (ADR)

> **ADR-SEC-INT-002 — Chống sửa dữ liệu trái phép xuyên API, DB, queue và vận hành**
>
> **Bối cảnh:** SaaS nhiều tenant xử lý payout, có HTTP API, workers, DB, partner và backup. Một số generic update và tài khoản runtime quyền rộng tạo nguy cơ ghi chéo tenant, bỏ SoD, replay và che audit.
>
> **Mục tiêu:** Chỉ actor có thẩm quyền mới thay đổi đúng action/resource/field/state, với optimistic concurrency, audit và external effects không nhân đôi. Dữ liệu/artefact/backup bị sửa hoặc rollback sai phải có khả năng phát hiện theo policy.
>
> **Phương án:** (A) Dựa vào frontend, role và DB transaction mặc định; (B) Use-case authorization + field allowlist + conditional update + DB permissions; (C) B kết hợp audit/outbox, message verification/idempotency, key isolation, tamper evidence và backup/release provenance.
>
> **Quyết định:** Chọn C cho payout/IAM-sensitive flows. Mỗi writer có workload identity/DB role tối thiểu; không dùng generic `save_any` ở đường nhạy cảm. Use case kiểm tra actor/action/tenant/resource và state, DB recheck theo version/conditions; business state + audit + outbox được commit nhất quán.
>
> **Trust boundaries:** Client JSON không được tin cho actor/role/tenant/approval; broker không là nguồn PERMIT; worker phải xác minh job/grant; partner message cần signature/purpose/replay controls; admin/restore là đường đặc quyền riêng có phê duyệt.
>
> **Integrity evidence:** Hash/checksum chỉ hữu ích khi manifest đáng tin; HMAC/signature bảo vệ message/artifact đúng scope; audit chain được neo vào trust domain độc lập; backup/restore có signed manifest, epoch và recovery testing.
>
> **Failure:** Policy/DB/audit/KMS/untrusted manifest lỗi → không ghi hoặc không công bố success khi thiếu bằng chứng. Version conflict không bỏ điều kiện. Timeout external API dùng reconciliation/idempotency; không retry mù.
>
> **Đánh đổi:** Tăng độ phức tạp schema, transaction, outbox, key management, audit, versioning, reconciliation và negative testing; đổi lại giảm blast radius, khả năng sửa trái phép và khó khăn điều tra.
>
> **Bằng chứng:** Ma trận IT01–IT36, thử role/RLS thật, SQL races, audit/outbox rollback, duplicate settlement, message tampering, signed artifact, backup restore/rollback và kiểm chứng side effects.
>
> **Rủi ro còn lại:** Workload/CA/KMS bị chiếm; cùng actor kiểm soát data và audit anchors; policy grant stale; split-brain; operator có privilege ngoài kiểm soát; partner không hỗ trợ idempotency. Có owner, runbook và lịch review.

## 26. Checklist trước khi triển khai

- [ ] Đã liệt kê tài sản integrity: payout, ledger, role/ACL, config, keys, event, audit, artifact và backup.
- [ ] Đã xác định data owner, business invariants, allowed transitions và mức ảnh hưởng của sửa trái phép.
- [ ] Có sơ đồ trust boundaries từ browser/gateway tới API, worker, DB, partner, audit và backup.
- [ ] Identity actor/tenant/workload đến từ nguồn xác minh; không tin header/JSON tự khai.
- [ ] Mỗi action có object-level authorization theo actor, action, resource, tenant và context.
- [ ] UI/read-only flags không thay authorization ở backend và direct API.
- [ ] Chỉ nhận DTO/field allowlist; không mass assignment `status`, `approved_by`, `tenant_id`, `role` hoặc secret.
- [ ] Có input schema, size bounds, strict parsing, xử lý duplicate fields và giá trị tiền tệ chính xác.
- [ ] State machine xác định rõ ai được chuyển trạng thái, tại thời điểm nào và với điều kiện nào.
- [ ] Tách người tạo/người duyệt khi policy yêu cầu SoD; có step-up/approval cho thao tác nhạy cảm.
- [ ] Transaction/optimistic concurrency kiểm tra state, version, actor/tenant và các field quan trọng ở điểm ghi.
- [ ] Không bỏ điều kiện khi UPDATE không có row, conflict hoặc permission error.
- [ ] DB role/column privileges, RLS khi thích hợp và quyền connection pool được kiểm thử bằng runtime identity.
- [ ] Admin, CLI, migration, restore, scheduled worker không có đường bypass ngoài policy.
- [ ] Business state, audit bắt buộc và outbox có cơ chế commit/rollback nhất quán.
- [ ] Side effects external chỉ theo state đã commit, có idempotency và reconciliation.
- [ ] Broker message không tự là approval; worker xác minh job/assignment, scope và workload identity.
- [ ] HMAC/chữ ký có trusted issuer, audience, action, resource, tenant, canonical body, thời hạn và key policy phù hợp.
- [ ] Message replay/duplicate/out-of-order được xử lý bằng nonce/event ID/sequence/inbox theo nhu cầu.
- [ ] Raw bearer, refresh token, private key và partner secret không nằm trong queue/log/trace.
- [ ] Hash/checksum không được coi là chống attacker nếu manifest cũng có thể bị thay.
- [ ] Có phân quyền và bảo vệ trust anchor/signing keys; HSM/KMS Sign/Decrypt quyền được giới hạn theo purpose.
- [ ] Audit ghi real actor, action, resource, outcome và timestamp, không cho cùng writer tự xóa/sửa dễ dàng.
- [ ] Nếu cần tamper evidence, log hash chain/Merkle checkpoints có anchor đáng tin **ngoài phạm vi quyền sửa chính**.
- [ ] Có cách phát hiện cắt cụt audit và missing events, không chỉ so từng hash hiện có.
- [ ] Backup có signed manifest/version, IAM/retention phù hợp, restore rehearsal và kiểm soát epoch/rollback.
- [ ] Replication/failover được kiểm tra conflict, split-brain, stale snapshot và authority state.
- [ ] Artifact/config deploy có digest/signature/provenance với signer authority và chống rollback khi cần.
- [ ] Outage PDP, audit, key service, DB, broker hoặc partner không tạo `allow-on-error` hoặc force update.
- [ ] Ma trận IT01–IT36 có negative tests, races, role bypass, HMAC tamper, replay, restore và audit edits.
- [ ] Test kiểm tra **DB rows/version, queue/outbox, external sandbox, audit, storage và IAM**, không chỉ HTTP status.
- [ ] Có ADR, owner, approved exception workflow, incident runbook, rollback và lịch review security invariants.

## 27. Bài tập và câu hỏi tự kiểm tra

### 27.1. Bài tập kiến trúc

**Bài 1 — Vẽ điểm ghi.** Liệt kê mọi thành phần có khả năng sửa `payouts`, `user_roles`, `audit_log` và `backup_manifest`. Vẽ ranh giới quyền IAM/DB giữa chúng, đánh dấu đường có thể gọi DB mà không qua use case.

**Bài 2 — Thiết kế DTO.** Một tài khoản kế toán được phép sửa `description` của payout ở trạng thái DRAFT. Viết danh sách field allowlist và các phản hồi khi client gửi `approved_by`, `tenant_id`, `amount_minor` hoặc `status`.

**Bài 3 — Race.** Alice xem payout version 8, người khác thay payee và version thành 9. Viết SQL conditional update từ version 8 và mô tả bằng chứng để không duyệt thông tin mới mà Alice chưa xem.

**Bài 4 — Audit tamper.** Giả định DBA có quyền sửa cả `payouts` và `audit_events`. Thiết kế checkpoint hash chain hoặc Merkle root được neo tại nguồn độc lập, rồi mô tả cách phát hiện xóa một đoạn cuối log.

**Bài 5 — External transfer.** Worker gọi đối tác chuyển tiền, đối tác có thể đã xử lý nhưng response timeout. Thiết kế idempotency key, job state và reconciliation để không gửi lần hai mù quáng.

**Bài 6 — Restore.** Backup cũ có quyền admin vừa bị revoke và một policy yếu hơn. Mô tả nguồn version/epoch có thẩm quyền, cách kiểm tra snapshot và quy trình kiểm thử trước khi mở traffic.

**Bài 7 — Message signature.** HMAC chỉ bao phủ body, tenant nằm ở header. Nêu rủi ro cross-context replay, các trường cần ký và vì sao HMAC đúng vẫn cần kiểm tra quyền.

### 27.2. Câu hỏi tự kiểm tra

**1. SHA-256 của file khớp với `.sha256` đi kèm có chống được attacker sửa cả hai?** Không. Phải xác minh digest/manifest từ một nguồn trust độc lập hoặc chữ ký có authority phù hợp.

**2. TLS và mTLS có ngăn một user đã đăng nhập sửa payout của tenant khác?** Không. TLS xác thực/bảo vệ kênh; object authorization và DB scope mới kiểm soát quyền tài nguyên.

**3. Database transaction có tự bảo đảm một payout không bị phê duyệt sai?** Không. Nó giữ commit/rollback nguyên tử theo statement; application/DB phải biểu diễn đủ invariant như actor, state, tenant, SoD và version.

**4. Kiểm tra `if status == PENDING` rồi gọi `save()` có an toàn trước race?** Không. Cần so trạng thái/version và những field có ý nghĩa ngay tại điểm commit.

**5. Audit nằm trong cùng DB có tự là immutable?** Không. Người giữ DB owner có thể sửa/xóa. Cần IAM tách biệt, retention/WORM khi thích hợp, checkpoint độc lập và kiểm tra tính đầy đủ.

**6. HMAC đúng có nghĩa sender được phép chuyển tiền cho bất kỳ tenant nào?** Không. HMAC chứng minh key/bytes, còn quyền action/tenant/resource phải được đánh giá riêng.

**7. Khóa HSM không export được có nghĩa service không thể ký lệnh trái phép?** Không. Quyền gọi Sign nếu quá rộng vẫn có thể bị lạm dụng.

**8. Backup mã hóa có tự chống rollback quyền đã thu hồi?** Không. Phải kiểm tra snapshot provenance, state epoch và revocation authority khi restore.

**9. HTTP 403 có chứng minh DB chưa đổi?** Không. Test cần kiểm tra side effects ở mọi điểm liên quan.

**10. Khi audit hoặc PDP lỗi, có nên chuyển sang root credential để duy trì availability?** Không. Đó là fail open và mở rộng quyền; phải dừng hoặc defer thao tác nhạy cảm và có runbook recovery.

**Ghi nhớ:** Chống sửa dữ liệu trái phép không phải chỉ xác minh checksum. Integrity đến từ **thẩm quyền đúng trên hành động đúng**, state machine rõ, transaction và DB privilege tối thiểu, message có nguồn/tính mới, audit/backup có bằng chứng độc lập và quy trình khôi phục an toàn. Hash/chữ ký giúp phát hiện thay đổi, nhưng không thay authorization; PERMIT của ứng dụng không thay điều kiện ở DB; transaction không thay idempotency của API bên ngoài. Thiết kế đúng là thiết kế mà **một đường bị bỏ qua, một service bị chiếm hoặc một dependency bị lỗi không đủ để âm thầm thay đổi dữ liệu nhạy cảm ngoài chính sách**.
