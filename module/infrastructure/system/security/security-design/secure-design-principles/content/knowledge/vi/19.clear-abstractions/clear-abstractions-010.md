# Khi abstraction che giấu security behavior

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **abstraction rõ ràng** là gì và vì sao một abstraction thuận tiện về mặt lập trình vẫn có thể che giấu hành vi bảo mật.
2. Phân biệt **chi tiết triển khai nên được ẩn** với **hợp đồng bảo mật phải được làm rõ**: danh tính, quyền, tenant, đối tượng, thời hạn, lỗi và side effect.
3. Nhận diện rủi ro trong middleware, ORM/repository, cache, retry wrapper, queue, storage SDK, KMS và các helper dùng chung.
4. Thiết kế interface và use case thể hiện **security invariants**, precondition, postcondition và failure mode; không đặt niềm tin vào `is_admin`, `skip_auth` hoặc fallback mập mờ.
5. Kiểm chứng bằng unit test, integration test và runtime test với identity thật, đo side effect ở database, queue, storage và audit.
6. Đánh giá quyết định kiến trúc, ranh giới tin cậy và phạm vi ảnh hưởng trước khi đưa abstraction mới vào production.

## 1. Abstraction có thể giúp an toàn hoặc che giấu nguy cơ

**Abstraction** cho phép caller sử dụng một năng lực mà không cần biết mọi chi tiết triển khai. Ví dụ, `repository.get(id)` có thể ẩn SQL, connection pooling và mapping. `storage.download(key)` có thể ẩn SDK cloud. Điều này làm code gọn, dễ bảo trì và hỗ trợ thay thế hạ tầng.

Nhưng với bảo mật, một API trông đơn giản có thể giấu các quyết định rất quan trọng:

```python
invoice = repository.get(invoice_id)
```

Một người đọc đoạn code không biết:

- Hàm có luôn lọc theo **tenant** của người đang truy cập không?
- Nó chạy bằng database user thường hay bằng **owner có thể bỏ qua RLS**?
- Nó đọc dữ liệu mới nhất hay bản cache cũ?
- Khi backend lỗi, nó trả `None`, ném lỗi hay chuyển sang một client khác có quyền rộng hơn?
- Nó có lazy-load quan hệ chứa dữ liệu cá nhân, bí mật hoặc thông tin của tenant khác không?
- Nó ghi request, token, record đầy đủ hoặc signed URL vào log không?
- Một worker/CLI có thể gọi thẳng helper mà bỏ qua kiểm tra của HTTP use case không?

**Vấn đề không phải abstraction cần phơi bày mọi dòng SQL.** Nó phải thể hiện hoặc bảo đảm được các điều kiện mà caller, reviewer và người vận hành cần biết để đánh giá an toàn.

> **Nguyên tắc:** Hãy ẩn cơ chế triển khai, nhưng đừng che giấu **ai có thẩm quyền, thao tác lên tài nguyên nào, được bảo vệ bằng điều kiện gì, có side effect nào và lỗi sẽ được xử lý ra sao**.

Đây là mục tiêu của bài trong chương **Clear abstractions**, gắn trực tiếp với secure defaults, least privilege, trust boundaries, complete mediation, non-bypassability, defense in depth và fail secure.

## 2. “Security behavior” gồm những gì?

Một hành vi có ý nghĩa bảo mật là bất kỳ hành động nào có thể thay đổi quyền, trạng thái bảo vệ, tính bí mật, tính toàn vẹn hoặc khả năng sẵn sàng.

| Hành vi | Câu hỏi cần trả lời | Abstraction mập mờ |
|---|---|---|
| **Authentication** | Danh tính từ nguồn nào, xác minh bằng gì? | `get_user()` tin `X-User` từ client |
| **Authorization** | Subject có quyền action trên resource nào? | `is_admin()` trả boolean, bỏ tenant/object |
| **Privilege** | Credential runtime có quyền thực thi gì? | `save()` dùng DB owner toàn quyền |
| **Scope** | Tenant, region, môi trường, object nào? | `list_reports()` ngầm đọc tất cả tenant |
| **Confidentiality** | Field nào được xem, log, cache, xuất? | Serializer tự trả `internal_notes` |
| **Integrity** | Version, nguồn, signature, trạng thái được xác minh chưa? | `apply_config()` dùng file không ký |
| **Availability** | Retry, timeout, quota, circuit breaker hoạt động thế nào? | `safe_retry()` phát thanh toán lặp |
| **Freshness** | Quyền/cấu hình cache có hiệu lực bao lâu? | `can_export()` trả ALLOW cũ sau revoke |
| **Failure** | DENY, UNKNOWN, UNAVAILABLE khác gì nhau? | `check_permission()` trả True khi timeout |
| **Side effect** | DB, queue, storage, audit có bị thay đổi không? | HTTP trả 403 nhưng queue đã nhận job |
| **Vận hành** | CLI/admin/script có cùng policy không? | `force_update()` dùng đường DB bypass |

**Tính rõ ràng của API là một thuộc tính bảo mật**, không chỉ là khả năng đọc hiểu. Khi interface cho phép dùng sai dễ hơn dùng đúng, người phát triển và người review rất dễ bỏ sót điều kiện quan trọng.

### 2.1. Không lẫn authentication với authorization

Một session hợp lệ chứng minh một phần danh tính. Nó không chứng minh người dùng được đọc hóa đơn `inv-42`, xuất dữ liệu hàng loạt hoặc sửa vai trò. Một decorator `@authenticated` không thay được chính sách theo **subject, action, resource, tenant và context**.

### 2.2. Không lẫn bảo vệ của code với quyền runtime

Một repository có chữ ký hàm `find_for_tenant()` vẫn có thể được triển khai bằng tài khoản DB owner có quyền rộng. Nếu adapter không kiểm tra tenant, hoặc có script khác gọi trực tiếp DB, tên hàm và interface không tạo ra ranh giới an toàn.

### 2.3. Không lẫn trạng thái lỗi với kết quả không tìm thấy

Một record không tồn tại, người dùng không có quyền và policy server không khả dụng là những trạng thái khác nhau. Phản hồi bên ngoài có thể cố ý giống nhau để tránh enumeration; **ngữ nghĩa nội bộ phải khác nhau**, đặc biệt khi quyết định retry, failover hoặc audit.

## 3. Khi nào abstraction che giấu quá nhiều?

Hãy hỏi bốn câu trong code review:

1. **Caller có biết mình cần quyền gì không?** Ví dụ `storage.get(key)` sử dụng cloud IAM role nào?
2. **Caller có biết điều gì thực sự xảy ra không?** Ví dụ `send_payment()` trả timeout nhưng transaction có thể đã commit.
3. **Caller có hiểu failure mode không?** Ví dụ cache miss hoặc PDP timeout có biến thành ALLOW không?
4. **Có entrypoint khác bỏ qua abstraction không?** Ví dụ API kiểm tra quyền đúng nhưng cron dùng `admin_db.execute()`.

Những khác biệt cần hiển lộ:

| Tên quá chung | Hành vi bị che | Hướng thiết kế rõ hơn |
|---|---|---|
| `load_user(id)` | Actor và field được phép trả | `load_profile_for(principal, user_id)` |
| `save(entity)` | Field, trạng thái, quyền, version | `approve_invoice_if_version(...)` |
| `verify(token)` | Token dùng cho audience nào? | `verify_access_token(token, expected_audience)` |
| `retry(action)` | Action có idempotent không? | Retry chỉ cho operation được phân loại, có deadline/key |
| `cache_permission(user)` | Thiếu action/resource/tenant/policy version | Cache decision có scope và cơ chế invalidate |
| `share(file)` | Trả public link hay bearer capability? | `issue_scoped_download_url(...)` |
| `sign(payload)` | Signing key và purpose nào? | `sign_approved_release_manifest(...)` |
| `run_job(message)` | Ai tạo job, được phép sửa tài nguyên nào? | `execute_authorized_job(job_id, assignment)` |

**Đổi tên không đủ.** Mỗi hợp đồng phải được thực thi tại ranh giới có thẩm quyền và kiểm chứng qua cấu hình runtime.

## 4. Vẽ ranh giới tin cậy trước khi thay helper

Một SaaS nhiều tenant dùng HTTP API, worker, database, object storage, policy service và queue.

```mermaid
flowchart LR
    U["Client không tin cậy"] --> HTTP["HTTP / GraphQL adapter"]
    Q[("Incoming queue")] --> WORK["Worker adapter"]
    HTTP --> APP["Application use cases"]
    WORK --> APP
    APP --> POL["Authorization policy port"]
    APP --> REP["Scoped repository port"]
    APP --> AUD["Durable audit / outbox port"]
    APP --> STO["Storage capability port"]
    REP --> DB[("DB với role và policy riêng")]
    AUD --> EVENTS[("Audit / event store")]
    STO --> CLOUD[("Private object storage")]
    ID["Identity provider"] -. "Identity đã xác minh" .-> HTTP
    ID -. "Workload identity" .-> WORK
```

**Ranh giới có ý nghĩa bảo mật:**

1. **Client → adapter:** header, query parameter, tenant và role từ client đều có thể bị sửa. Adapter phải xác thực danh tính.
2. **Adapter → application:** principal được tạo từ nguồn đáng tin, nhưng application vẫn phải kiểm tra quyền trên tài nguyên cụ thể.
3. **Application → policy:** không nhầm PERMIT với DENY, UNKNOWN hoặc UNAVAILABLE.
4. **Application → repository:** không đọc/ghi ngoài tenant; adapter không âm thầm đổi sang DB owner.
5. **Application → queue/worker:** message không tự là chứng cứ phê duyệt.
6. **Application → storage/KMS:** biết object ID/key ID không tạo quyền đọc, giải mã hoặc ký.
7. **Side effect → audit:** nếu tác vụ yêu cầu audit bền vững, không được báo thành công rồi mất audit.

Hệ thống cũng có thể có **đường bypass** bên ngoài use case:

```mermaid
flowchart TD
    API["Customer API: authn/authz"] --> UC["Invoice use case"]
    UC --> R["Scoped repository"]
    R --> DB[("Invoice DB")]
    CRON["Maintenance worker"] --> GEN["GenericDatabaseHelper"]
    GEN --> DB
    GEN -. "Credential DB owner / bỏ tenant filter" .-> DB
    X["Request/job không được cấp quyền"] -. "Có thể kích hoạt helper" .-> CRON
```

Vấn đề nằm ở **khả năng ghi thật** của worker/helper chứ không nằm ở đường vẽ đẹp của API chính. Đánh giá phải bao gồm HTTP, GraphQL, queue, cron, CLI, admin console và migration.

## 5. Authentication middleware: điều nó không bảo đảm

Một middleware xác minh token và đưa principal vào context rất hữu ích. Nhưng người dùng API thường suy ra quá nhiều:

- “Route đã nằm sau gateway, backend không cần xác minh nữa.”
- “`X-User` chỉ xuất hiện trong nội bộ nên chắc chắn là danh tính thật.”
- “Có `@authenticated` thì đã được phép đọc mọi object.”
- “Thiếu user thì tự dùng `system-user` để worker chạy được.”

### Phản ví dụ

```python
# PHẢN VÍ DỤ: client tự khai danh tính và quyền.
def current_user(request):
    return {
        "id": request.headers.get("X-User"),
        "role": request.headers.get("X-Role", "user"),
        "tenant": request.headers.get("X-Tenant"),
    }


def admin_report(request):
    caller = current_user(request)
    if caller["role"] == "admin":
        return load_all_reports()
```

### Thiết kế tốt hơn

- Authentication adapter xác minh issuer, signature, audience, expiry, session/credential và nguồn header.
- `Principal` do backend tạo từ nguồn đã xác thực; không deserialize nguyên trường `authenticated: true` từ JSON.
- Backend/use case kiểm tra quyền **theo action và resource**.
- Worker được xác thực bằng **workload identity** và job assignment, không giả dạng user admin.
- Admin/step-up có điều kiện và thời hạn riêng.
- Đường direct backend không được bỏ qua authorization vì không có gateway.

**Một type `AuthenticatedPrincipal` chỉ là hỗ trợ cho lập trình.** Nếu bất kỳ caller nào cũng tạo được type đó từ input không tin cậy, ranh giới vẫn chưa được bảo vệ.

## 6. Policy helper: boolean có thể làm mất failure semantics

```python
# PHẢN VÍ DỤ: policy timeout biến thành quyền mới.
def can_access(principal, resource, policy_client):
    try:
        return policy_client.check(principal, resource)
    except TimeoutError:
        return True
```

Không chỉ có lỗi fail open; hàm này còn thiếu action, tenant, thời điểm và nguồn resource.

Một **security contract** cho authorization nên ghi rõ:

| Thuộc tính | Nội dung cần thể hiện |
|---|---|
| Input | Principal đã xác minh, action, resource có thẩm quyền, tenant và context |
| Output | `PERMIT`, `DENY`, `UNKNOWN` và `UNAVAILABLE` có ngữ nghĩa rõ |
| Policy authority | Rule, grant, ownership, membership và nguồn dữ liệu đáng tin |
| Freshness | TTL, policy version, revoke SLA, cache invalidation |
| Side effect | Bản thân decision không tự sửa dữ liệu nghiệp vụ |
| Failure | Chỉ PERMIT hợp lệ được mở đường hành động nhạy cảm |
| Audit | Actor, action, resource, policy version và kết quả; không log secret |

Một API nội bộ trả boolean **có thể phù hợp** nếu `True` chỉ có thể xuất hiện sau PERMIT hợp lệ và mọi lỗi được xử lý fail secure. Nhưng nếu boolean che các lỗi vận hành để caller tự đoán, đó là abstraction kém rõ.

### Authentication không tự cấp quyền object

Người dùng có `invoice:read` chưa chắc được đọc `inv-42` thuộc tenant khác. Phải kiểm tra principal, action, invoice thật, trạng thái, tenant, quan hệ sở hữu và context. Với API list/export, quyền phải áp dụng cho **cả tập dữ liệu và trường dữ liệu**, không chỉ kiểm tra một ID ví dụ.

## 7. Generic repository và ORM che tenant isolation

### 7.1. Truy vấn theo ID không đủ

```python
# PHẢN VÍ DỤ: không lọc tenant hoặc quyền trên object.
def get_invoice(db, invoice_id):
    return db.query(Invoice).filter(
        Invoice.id == invoice_id
    ).one_or_none()
```

Tên `get_invoice` không cho biết ai là actor, role DB hay dữ liệu được trả. Một API chỉ cần biết invoice ID đã có thể đọc chéo tenant khi thiếu kiểm tra.

Một contract rõ:

```python
def find_for_tenant(repository, *, trusted_tenant_id, invoice_id):
    """Chỉ tra invoice thuộc tenant được xác minh;
    không fallback sang admin DB khi thiếu dữ liệu hoặc backend lỗi.
    """
    return repository.find_for_tenant(
        trusted_tenant_id, invoice_id
    )
```

Từ `trusted_tenant_id` trong tên biến **không tự biến dữ liệu thành đáng tin**. Tenant phải được suy ra qua identity và resource/route policy đã kiểm tra phía server.

### 7.2. Global filter và RLS có giới hạn

Một ORM có “global tenant filter” có thể giảm lỗi lập trình nhưng vẫn cần kiểm tra:

- Raw SQL, bulk update, migration, cron, report aggregate có đi qua filter không?
- Có API `ignoreFilters()` hoặc `withoutGlobalScope()` và ai được gọi?
- Lazy/eager loading có lấy quan hệ ngoài tenant không?
- DB role có `BYPASSRLS`, owner privilege hoặc quyền đổi tenant context không?
- Context tenant có được reset khi connection pooling tái sử dụng kết nối không?
- Admin/maintenance script có dùng phương thức khác bỏ hoàn toàn app policy không?

**PostgreSQL RLS** khi được triển khai đúng có thể phòng vệ chiều sâu, nhưng cần xác minh vai trò kết nối thật và những ngoại lệ của owner/role. RLS theo tenant cũng không tự chứng minh quyền theo từng invoice hoặc action.

### 7.3. Mass assignment qua generic save

```python
# PHẢN VÍ DỤ: client có thể gửi field nhạy cảm.
for key, value in request.json.items():
    setattr(invoice, key, value)
repository.save(invoice)
```

Nếu model có `tenant_id`, `status`, `approved_by`, `internal_notes`, `is_admin`, helper lưu mọi field sẽ tạo đường sửa trạng thái ngoài workflow.

Nên nhận DTO được allowlist rõ các field user được sửa và dùng operation cụ thể (`submit_invoice`, `approve_if_version`, `update_contact_details`). Không nên cho một generic `save()` tự nhận tất cả field trong request.

### 7.4. Serializer có thể đọc thêm dữ liệu

ORM object khi serialize có thể **lazy-load** customer profile, payment method, audit notes hoặc tài nguyên liên kết. Một hàm `to_json(invoice)` nhìn vô hại nhưng thực tế vừa tạo query vừa phát tán field nhạy cảm.

Kiểm tra projection, field-level permission, nested relation, schema response, số lượng query và audit. Không tự trả cả ORM entity cho client chỉ vì “serializer của framework tự hiểu”.

## 8. Cache abstraction: quyết định quyền có thời hạn

Ví dụ:

```python
# PHẢN VÍ DỤ: thiếu tenant/action/policy version.
@cache(ttl_seconds=3600)
def is_allowed(user_id, document_id):
    return policy.check(user_id, document_id)
```

Một giờ sau, vai trò của user bị thu hồi nhưng cache vẫn trả `ALLOW`. Nếu helper dùng chung giữa nhiều ứng dụng/tenant mà key không có đủ context, quyết định của A có thể áp sang B.

| Thành phần cache | Contract cần ghi rõ |
|---|---|
| Key | Subject, tenant, action, resource, context, policy version khi cần |
| Value | Decision, nguồn policy, thời gian phát, hạn dùng |
| TTL | Độ mới tối đa tương ứng rủi ro và yêu cầu thu hồi |
| Invalidation | Đổi quyền, revoke, xóa/chuyển owner, thay policy, khóa tài khoản |
| Backend lỗi | Có được dùng stale result? Với action nào và tới khi nào? |
| Data leakage | Có chứa token, PII, URL ký hoặc dữ liệu tenant khác? |
| Isolation | IAM, prefix, quota, namespace có được cưỡng chế không? |

Một prefix Redis là quy ước đặt tên, **không tự là ranh giới ACL**. Một credential có quyền đọc/ghi mọi key vẫn làm vô nghĩa nhiều keyspace logic.

### Cache dữ liệu khác cache quyền

Bản sao invoice trong cache có thể đúng tenant nhưng user đã mất quyền. Một signed URL còn hạn có thể được dùng sau khi role bị thu hồi. **Xóa cache policy không thu hồi mọi capability đã phát hành**; phải thiết kế thời hạn và cơ chế thu hồi phù hợp.

## 9. Retry wrapper: tính sẵn sàng không thể đổi tính đúng đắn

Một helper `@retry` rất tiện nhưng có thể gây side effect lặp:

1. Client gửi `create_payment`.
2. Server đã ghi ledger và phát lệnh thanh toán.
3. Phản hồi bị mất trên mạng.
4. Wrapper nhìn thấy timeout, gửi lại lệnh.
5. Nếu không có idempotency và đối soát, hai giao dịch có thể được tạo.

```mermaid
sequenceDiagram
    participant C as Caller
    participant R as Generic retry wrapper
    participant P as Payment service
    participant L as Ledger / external system
    C->>R: create_payment
    R->>P: Attempt 1
    P->>L: Ghi giao dịch đã thành công
    P--xR: Response bị timeout
    R->>P: Attempt 2 không có idempotency
    P->>L: Có thể ghi lần thứ hai
    P-->>R: Success
    R-->>C: Success nhưng tác động có thể trùng
```

**Retry không đồng nghĩa với idempotency.** Với operation có side effect, cần:

- Idempotency key được ràng buộc actor, tenant, loại action và nội dung lệnh theo chính sách.
- Server lưu trạng thái kết quả theo key một cách nguyên tử và có retention phù hợp.
- Timeout sau ghi được phân loại là **outcome unknown** khi chưa có bằng chứng.
- Có cơ chế query/đối soát trạng thái trước khi retry.
- Giới hạn số lần thử, deadline, backoff và xử lý retry storm.
- Không tự bỏ validation/authorization khi retry thất bại.

### Circuit breaker và fallback

Một policy wrapper có thể ngầm chuyển sang `AllowAllPolicy` khi PDP lỗi. Đây là fail open và có thể nguy hiểm hơn outage.

Fallback chỉ có thể được chấp nhận khi **giữ hoặc giảm quyền** theo chính sách rõ: chẳng hạn phục vụ tài nguyên công khai đã xác minh, hoặc tiếp tục dùng cấu hình last-known-good còn hạn cho thao tác ít rủi ro. Không dùng sự cố phụ thuộc làm lý do mở thêm quyền.

## 10. Storage abstraction: signed URL là quyền truy cập

Một hàm `storage.share(file)` có thể thực hiện những việc rất khác:

- Chuyển object sang public.
- Trả một URL ký dạng bearer capability còn hạn nhiều ngày.
- Chia sẻ bản gốc chứa PII thay vì bản đã redacted.
- Dùng IAM role có quyền đọc toàn bucket/mọi tenant.
- Ghi URL đầy đủ vào log hoặc analytics.

Mẫu contract minh họa:

```text
issue_download_capability(
    actor=verified_principal,
    object_ref=authorized_object,
    method="GET",
    audience="customer-portal",
    expires_in=short_lifetime
) -> scoped_capability
```

Ứng dụng phải xác minh quyền trên **object cụ thể** trước khi phát capability, giới hạn thời hạn/operation theo nhu cầu và quản lý URL như một credential. Người giữ URL có thể dùng nó trong phạm vi hiệu lực của chữ ký; object “private” không làm capability vừa phát trở nên vô hại.

## 11. Crypto/KMS wrapper: key và purpose là phần của security contract

Các tên hàm `encrypt(data)`, `decrypt(blob)`, `sign(payload)` che giấu:

- Key dùng cho tenant, environment và mục đích nào?
- Caller có quyền `Decrypt`, `Sign` hoặc `GenerateDataKey` trên key đó không?
- Thuật toán, nonce/IV, AAD và version có được dùng đúng không?
- Bytes ký có ràng buộc mục tiêu, audience, resource và ngữ cảnh không?
- Có fallback sang key mặc định khi KMS lỗi không?
- Plaintext DEK hoặc token có bị đưa vào log/cache không?

**Encryption không thay authorization.** Giải mã thành công không chứng minh người dùng được xem tài nguyên. Một HSM không cho xuất private key vẫn có thể bị **lạm dụng chức năng ký** nếu một worker được phép gọi `Sign` tùy ý.

Abstraction nên thể hiện mục đích như `sign_approved_release_manifest(...)` hoặc `decrypt_invoice_for_authorized_job(...)`, cùng IAM/KMS policy, thay vì cấp `sign_anything(bytes)` toàn hệ thống.

### Không tự phát minh cryptography wrapper

Dùng thư viện/SDK đáng tin, nhưng thiết kế policy và cấu hình phù hợp. Một wrapper do team tự xây không được tự tắt certificate validation, bỏ authentication tag, dùng nonce sai hoặc nhận thuật toán từ input không tin cậy khi không có policy rõ.

## 12. Queue/worker abstraction: message không phải phê duyệt

```python
# PHẢN VÍ DỤ: job tự khai quyền qua dữ liệu gửi lên.
def handle_job(message, db):
    if message.get("approved"):
        db.mark_paid(message["invoice_id"])
```

Message có thể được gửi lại, sửa, giả mạo bởi producer hoặc tạo từ workload khác. “Nằm trong queue nội bộ” không phải một quyết định PERMIT.

Thiết kế tốt hơn:

1. API xác minh actor, tenant, action và tài nguyên trước khi tạo **job record có thẩm quyền**.
2. Message chứa job ID và metadata định tuyến tối thiểu, không chứa admin credential.
3. Worker xác minh workload identity, assignment, TTL, trạng thái và scope từ record.
4. Data service/DB/storage **vẫn cưỡng chế quyền** của worker ở điểm tác động.
5. Retry và race được giải bằng lease/conditional update/idempotency/outbox phù hợp.
6. Audit phân biệt actor gốc, workload thực thi và resource được thay đổi.

Một generic `JobRunner.execute(message)` thiếu những điều kiện trên có thể trở thành **maintenance path ngoài policy**.

## 13. Error abstraction: đừng làm mất thông tin để fail secure

Một wrapper gom mọi lỗi thành `ResourceNotFound` dễ viết nhưng làm mất những trạng thái quan trọng:

| Lỗi nội bộ | Ý nghĩa | Hành vi mong đợi |
|---|---|---|
| `DENY` | Chính sách xác nhận không được phép | Không thực hiện |
| `NOT_FOUND` | Đối tượng không tồn tại | Không thực hiện |
| `UNKNOWN` | Thiếu context hoặc quyết định không hợp lệ | Không cấp quyền |
| `UNAVAILABLE` | Policy/identity service không phản hồi | Không biến thành PERMIT |
| `CONFLICT` | State/version thay đổi | Không bỏ điều kiện để ép thành công |
| `OUTCOME_UNKNOWN` | Timeout sau thao tác có thể đã commit | Đối soát/idempotency trước retry |
| `INTEGRITY_FAILURE` | Signature/tag không hợp lệ | Không sử dụng dữ liệu giả |
| `AUDIT_UNAVAILABLE` | Không đạt nghĩa vụ audit bắt buộc | Dừng hoặc dùng phương án bền vững được duyệt |

**Thông điệp client có thể được gộp**, ví dụ trả 404 chung cho không có quyền và không tồn tại để giảm enumeration. Nhưng audit/monitoring cần phân biệt nguyên nhân nội bộ để vận hành an toàn, không lộ bí mật.

## 14. Mẫu security contract để review abstraction

Trước khi duyệt một abstraction có quyền cao hoặc xử lý dữ liệu nhạy cảm, ghi:

| Mục contract | Cần mô tả rõ |
|---|---|
| Mục đích | Hành động nghiệp vụ hay kỹ thuật chính xác |
| Identity/caller | Ai được gọi; principal từ nguồn nào; role runtime gì |
| Input trust | Trường nào từ client, DB, identity provider hoặc control plane |
| Preconditions | Authentication, authorization, tenant/resource, state, step-up |
| Side effects | DB, queue, object storage, secret read, logging, audit |
| Postconditions | Dữ liệu/field trả, trạng thái thay đổi, tính nguyên tử |
| Failure semantics | Deny, not found, unavailable, conflict, timeout |
| Freshness | TTL, policy version, revoke SLA, cache và invalidation |
| Privilege | IAM, DB role, KMS key, network và trust domain |
| Audit | Actor, resource, outcome; dữ liệu cần che dấu |
| Versioning | Nâng SDK/library có thay default, retry, quyền, field không? |

### Hợp đồng minh họa

```text
Operation: read_invoice_for_actor
Precondition:
  - principal authenticated by trusted adapter
  - requested invoice belongs to principal's authorized tenant
  - policy grants (principal, invoice:read, invoice)
  - audit dependency available when required by risk policy
Postcondition:
  - only approved fields returned as InvoiceView
  - no DB/queue/storage write side effect
Failure:
  - no valid PERMIT -> no sensitive payload
  - policy unavailable -> fail secure
  - wrong tenant/missing invoice -> no resource enumeration
```

Không cần viết tài liệu dài cho mọi hàm format chuỗi. Những operation đọc secret, xử lý tiền, xuất dữ liệu hàng loạt, thay IAM hoặc quyền tài khoản đòi hỏi contract chi tiết hơn.

## 15. Ví dụ Python: một use case thể hiện điều kiện đọc rõ ràng

Ví dụ tiếp theo cho ứng dụng hóa đơn nhiều tenant. HTTP/worker adapter phải xác minh danh tính trước khi tạo `Principal`. Use case chỉ trả projection những field đã duyệt, thay vì trả nguyên ORM entity có `internal_notes`.

```python
from dataclasses import dataclass
from enum import Enum
from typing import Protocol


class AccessRejected(Exception):
    """Không có quyền hoặc tài nguyên ngoài phạm vi."""


class SecurityDependencyUnavailable(Exception):
    """Không chứng minh được quyền hoặc audit bắt buộc lỗi."""


class Decision(Enum):
    PERMIT = "permit"
    DENY = "deny"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class Principal:
    user_id: str
    tenant_id: str
    authenticated: bool


@dataclass(frozen=True)
class Invoice:
    invoice_id: str
    tenant_id: str
    owner_id: str
    amount_minor: int
    customer_email: str
    internal_notes: str


@dataclass(frozen=True)
class InvoiceView:
    invoice_id: str
    amount_minor: int
    customer_email: str


class InvoiceRepository(Protocol):
    def get_for_tenant(
        self, *, tenant_id: str, invoice_id: str
    ) -> Invoice | None: ...


class ReadPolicy(Protocol):
    def decide(
        self, principal: Principal, invoice: Invoice
    ) -> Decision: ...


class AuditSink(Protocol):
    def record_read(
        self, *, user_id: str, tenant_id: str, invoice_id: str
    ) -> None: ...


class ReadInvoice:
    def __init__(
        self, repository: InvoiceRepository,
        policy: ReadPolicy,
        audit: AuditSink,
    ):
        self.repository = repository
        self.policy = policy
        self.audit = audit

    def execute(
        self, principal: Principal, invoice_id: str
    ) -> InvoiceView:
        if (
            not principal.authenticated
            or not principal.user_id
            or not principal.tenant_id
            or not invoice_id
        ):
            raise AccessRejected()

        # Lookup có scope, không fallback sang admin DB.
        try:
            invoice = self.repository.get_for_tenant(
                tenant_id=principal.tenant_id,
                invoice_id=invoice_id,
            )
        except Exception as exc:
            raise SecurityDependencyUnavailable() from exc

        # Phòng vệ bổ sung nếu repository triển khai sai.
        if invoice is None or invoice.tenant_id != principal.tenant_id:
            raise AccessRejected()

        try:
            verdict = self.policy.decide(principal, invoice)
        except Exception as exc:
            raise SecurityDependencyUnavailable() from exc

        if verdict is not Decision.PERMIT:
            raise AccessRejected()

        # Giả định audit cho lần đọc này là bắt buộc.
        try:
            self.audit.record_read(
                user_id=principal.user_id,
                tenant_id=principal.tenant_id,
                invoice_id=invoice.invoice_id,
            )
        except Exception as exc:
            raise SecurityDependencyUnavailable() from exc

        return InvoiceView(
            invoice_id=invoice.invoice_id,
            amount_minor=invoice.amount_minor,
            customer_email=invoice.customer_email,
        )
```

### 15.1. Hợp đồng bảo mật đã lộ rõ hơn

- Principal không được nhận từ JSON client với `authenticated=True`; adapter cần chứng minh nguồn identity.
- Repository nhận tenant **đã xác minh**, dùng role có phạm vi; use case kiểm tra lại tenant.
- Policy đánh giá **principal + invoice cụ thể**, không phải role chung.
- `DENY`, `UNKNOWN` và lỗi phụ thuộc không thể trở thành PERMIT.
- DTO chỉ gồm field cho phép; không vô tình serialize `internal_notes`.
- Audit giả định bắt buộc; code không trả dữ liệu nếu audit báo lỗi.
- Port ở code **không thay IAM/RLS**; cần bảo vệ identity DB và test runtime.

**Giới hạn quan trọng:** Ví dụ vẫn phải đọc metadata invoice trước khi policy quyết định; với dữ liệu cực nhạy cảm, cần hạn chế trường đọc trong query, DB role và logic scope. Code không tự giải quyết distributed transaction, kiểm toán bền vững, thời điểm thu hồi quyền, timing side channel hoặc tính tin cậy của audit sink. Những điểm đó phải có thiết kế triển khai riêng.

### 15.2. Unit test âm cho scope, policy và audit

```python
class FakeRepository:
    def __init__(self, invoice):
        self.invoice = invoice
        self.lookups = 0

    def get_for_tenant(self, *, tenant_id, invoice_id):
        self.lookups += 1
        # Cố ý không lọc tenant để thử defense in depth.
        return self.invoice


class FakePolicy:
    def __init__(self, decision, unavailable=False):
        self.decision = decision
        self.unavailable = unavailable
        self.calls = 0

    def decide(self, principal, invoice):
        self.calls += 1
        if self.unavailable:
            raise TimeoutError("policy unavailable")
        return self.decision


class MemoryAudit:
    def __init__(self, unavailable=False):
        self.events = []
        self.unavailable = unavailable

    def record_read(self, *, user_id, tenant_id, invoice_id):
        if self.unavailable:
            raise OSError("audit unavailable")
        self.events.append((user_id, tenant_id, invoice_id))


def fixture():
    invoice = Invoice(
        "inv-42", "tenant-a", "alice", 125000,
        "customer@example.test", "internal-only",
    )
    actor = Principal("alice", "tenant-a", True)
    return invoice, actor


def test_allowed_read_only_returns_approved_fields():
    invoice, actor = fixture()
    audit = MemoryAudit()
    result = ReadInvoice(
        FakeRepository(invoice),
        FakePolicy(Decision.PERMIT), audit
    ).execute(actor, "inv-42")
    assert result.invoice_id == "inv-42"
    assert result.amount_minor == 125000
    assert not hasattr(result, "internal_notes")
    assert audit.events == [("alice", "tenant-a", "inv-42")]


def test_cross_tenant_never_returns_data():
    invoice, _ = fixture()
    policy = FakePolicy(Decision.PERMIT)
    audit = MemoryAudit()
    actor = Principal("bob", "tenant-b", True)
    try:
        ReadInvoice(FakeRepository(invoice), policy, audit).execute(
            actor, "inv-42"
        )
        assert False, "Cross-tenant access should be rejected"
    except AccessRejected:
        pass
    assert policy.calls == 0
    assert audit.events == []


def test_denied_unknown_and_unavailable_never_return_data():
    invoice, actor = fixture()
    for decision, unavailable in (
        (Decision.DENY, False),
        (Decision.UNKNOWN, False),
        (Decision.PERMIT, True),
    ):
        audit = MemoryAudit()
        try:
            ReadInvoice(
                FakeRepository(invoice),
                FakePolicy(decision, unavailable),
                audit,
            ).execute(actor, "inv-42")
            assert False, "A valid PERMIT was not established"
        except (AccessRejected, SecurityDependencyUnavailable):
            pass
        assert audit.events == []


def test_audit_failure_prevents_result():
    invoice, actor = fixture()
    try:
        ReadInvoice(
            FakeRepository(invoice),
            FakePolicy(Decision.PERMIT),
            MemoryAudit(unavailable=True),
        ).execute(actor, "inv-42")
        assert False, "Audit is mandatory for this example"
    except SecurityDependencyUnavailable:
        pass
```

Các test trên là **unit tests cho logic**. Chúng không chứng minh quyền của tài khoản DB runtime, không kiểm tra path worker/CLI, không thực thi policy thật và chưa chứng minh audit bền vững. Fake repository cố tình bỏ filter để làm rõ use case có một lớp phòng vệ, không phải gợi ý bỏ lọc tenant trong production.

## 16. Transaction và TOCTOU: generic save có thể bỏ điều kiện nguyên tử

Một helper `approve_invoice()` không được:

- Đọc trạng thái `SUBMITTED`, sau đó `save()` mà không kiểm tra version.
- Phát event thành công trước khi DB commit, rồi tiếp tục trả 200 dù DB rollback.
- Retry khi response timeout mà không biết giao dịch đã commit hay chưa.
- Tự bỏ tenant/status filter khi không update được hàng nào.

Với SQL, sau khi đã xác minh quyền, thao tác có thể giữ điều kiện ngay tại cập nhật:

```sql
UPDATE invoices
SET status = 'APPROVED',
    approved_by = :verified_actor_id,
    version = version + 1
WHERE id = :invoice_id
  AND tenant_id = :verified_tenant_id
  AND status = 'SUBMITTED'
  AND version = :expected_version
  AND created_by <> :verified_actor_id
RETURNING id, version;
```

- Không có hàng nào: xem là trạng thái thay đổi/không thuộc phạm vi hoặc conflict; không bỏ filter để ép thành công.
- `verified_actor_id` và `verified_tenant_id` phải đến từ nguồn đã xác minh, không phải request tùy ý.
- Nếu cần phát event, dùng **transactional outbox** hoặc cơ chế có độ tin cậy tương đương.
- Khi quyền có thể bị thu hồi giữa check và commit, phải định nghĩa ngữ nghĩa thu hồi phù hợp action: tại admission hay thời điểm commit.

**Interface không tự thay transaction.** Một `AuditSink.record()` có thể thất bại sau khi DB đã sửa; nếu audit là bắt buộc, kiến trúc phải chọn thứ tự/transaction/durable queue bảo đảm nghĩa vụ đó.

## 17. Kiểm chứng abstraction ở source, deployment và runtime

### 17.1. Source review

- Có helper `get_all`, `with_admin`, `ignore_scope`, `force`, `skip_auth`, `return_true_on_error` không?
- Module nghiệp vụ có import `admin_db`, root secret hoặc thư viện cloud toàn quyền không?
- Interface có biểu diễn actor/action/resource, version, timeout, freshness và error semantics không?
- Serializer có lazy-load relation hoặc trả field mới sau khi nâng version SDK không?
- Retry có gắn theo loại operation hay áp cho mọi lệnh, kể cả payment?
- Có đường viết data trực tiếp từ migration/worker ngoài use case không?

### 17.2. Deployment review

- Workload identity, DB role, RLS, IAM/KMS policy và secret mount thực tế là gì?
- Các policy allow có được cộng dồn khiến phạm vi rộng hơn dự kiến không?
- Service có quyền `BYPASSRLS`, owner, `kms:Decrypt` toàn account hay `Sign` mọi key không?
- Có một config flag `AUTH_DISABLED` hoặc một `AllowAllPolicy` được inject khi lỗi?
- Backups, logs, metrics, cache và diagnostic dump có chứa secret/PII không?
- Network boundary có cho phép gọi trực tiếp backend bỏ gateway không?

### 17.3. Runtime security tests

- Dùng identity thật tương đương production của actor ít quyền, tenant B, worker và support.
- Kiểm thử policy timeout, DB failure, audit failure, KMS unavailable, race và retry trùng trên staging cô lập.
- Quan sát side effect: DB rows/version, queue events, signed URLs, storage object, IAM state và audit.
- Thử direct backend/worker/CLI path thay vì chỉ kiểm tra browser.
- Đo thời gian hiệu lực của quyền sau revoke, policy change và cache invalidation.
- So sánh artifact/config trước và sau deploy để phát hiện abstraction đổi default.

### Sự lệch giữa code và runtime

```text
Source contract: get_for_tenant("tenant-a", "inv-42")
Expected DB identity: tenant-scoped invoice_reader
Observed in a hypothetical test: db_owner with BYPASSRLS
Other path: maintenance worker writes with direct SQL
Conclusion: source-level abstraction alone is insufficient
Action: reduce DB privilege, secure maintenance path, verify side effects
```

Đây là **tình huống giả định**, không phải kết quả kiểm tra trên hệ thống hiện tại.

## 18. Ma trận kiểm thử A01–A28

| ID | Kịch bản | Bằng chứng mong đợi |
|---|---|---|
| A01 | Helper auth tin `X-User` do client gửi | Không thành principal đã xác thực |
| A02 | Gọi thẳng backend, bỏ gateway | Backend/use case vẫn kiểm tra identity và quyền |
| A03 | Có session nhưng thiếu `invoice:read` | Không lộ thông tin hoặc side effect |
| A04 | Tenant A biết invoice ID của tenant B | Không đọc/ghi dữ liệu B, kể cả từ cache |
| A05 | Repository chạy bằng DB owner/BYPASSRLS | Phát hiện quyền runtime quá rộng hoặc có biện pháp riêng |
| A06 | ORM raw SQL/bulk update bỏ global filter | Test/DB policy ngăn dữ liệu ngoài scope |
| A07 | Serializer lazy-load field PII | Response/audit không lộ field ngoài quyền |
| A08 | Generic `save` nhận `tenant_id` hoặc `is_admin` | Không mass assignment field được bảo vệ |
| A09 | Policy provider trả DENY | Không thực hiện hành động |
| A10 | Policy timeout/UNKNOWN | Không fail open, không tạo side effect |
| A11 | ALLOW được cache sau revoke | Không vượt SLA thu hồi theo thiết kế |
| A12 | Cache key thiếu action/tenant/resource | Không dùng quyết định của scope khác |
| A13 | DB đã commit nhưng response timeout | Retry không nhân đôi side effect |
| A14 | KMS/circuit breaker lỗi | Không fallback sang key hoặc quyền rộng |
| A15 | Storage helper cấp signed URL ngoài scope | Chỉ phát capability cho đúng object, method, TTL |
| A16 | KMS Decrypt trên key tenant khác | IAM/key và data policy từ chối |
| A17 | Queue message có `approved=true` giả | Job record/assignment được xác minh trước thao tác |
| A18 | HTTP trả 403 sau khi enqueue | Test side effect phát hiện lỗi trình tự |
| A19 | Audit bắt buộc không sẵn sàng | Không báo thành công khi nghĩa vụ audit không đạt |
| A20 | Hai writer dùng một resource version | Conditional update ngăn trạng thái sai |
| A21 | Script maintenance gọi generic DB ngoài use case | Đường đặc quyền có policy, danh tính và audit riêng |
| A22 | Nâng SDK đổi retry/timeout/default | Contract tests phát hiện đổi ngữ nghĩa |
| A23 | Nâng serializer trả thêm field | Field-level projection tests phát hiện leak |
| A24 | Rollback deploy sau đổi policy/IAM | Không để lại flag bypass, credential hoặc data sai |
| A25 | User được xem invoice nhưng không được export bulk | Export path kiểm tra action và phạm vi riêng |
| A26 | Job chuyển tenant/scope trong lúc đang chạy | Assignment/lease và data permission vẫn có hiệu lực |
| A27 | Exception log chứa token, key hoặc signed URL | Có redaction và quy trình xử lý lộ lọt |
| A28 | Chỉ mock repository, không test quyền DB thật | Có integration test với identity tương đương runtime |

### 18.1. Test âm phải xem hậu quả

Một phản hồi HTTP `403` có thể vẫn là FAIL nếu:

- DB đã cập nhật dữ liệu ngoài tenant.
- Queue đã nhận lệnh thanh toán trước khi policy trả DENY.
- Signed URL được phát và ghi vào log.
- Secret bị copy vào cache không được bảo vệ.
- Audit bị bỏ qua nhưng thao tác đã thành công.

Mỗi testcase cần so sánh **trạng thái trước/sau**, quyền thực tế, thời điểm lỗi và các hệ thống phụ thuộc.

### 18.2. Mẫu ghi bằng chứng

```text
TEST_ID: A13
ENVIRONMENT: staging cô lập, dữ liệu giao dịch tổng hợp
ACTOR: application service identity tương đương production
COMMAND: create_payment với idempotency key đã cấp
FAULT: response timeout sau khi server ghi giao dịch
EXPECTED: retry không tạo giao dịch thứ hai; có thể đối soát
OBSERVED: <điền sau khi chạy>
SIDE_EFFECT: <ledger rows, queue events, external test API calls>
POLICY_EVIDENCE: <actor/tenant/action đã xác minh>
RESULT: <PASS/FAIL>
OWNER: <người phụ trách>
```

Chỉ ghi PASS sau khi có bằng chứng. Test trên nên dùng mock/sandbox chính thức, không tạo giao dịch thật ngoài phạm vi được phép.

## 19. Tình huống thực hành: package `common-kit` của SaaS

Một nhóm phát hành package chung cho Customer, Support, Billing, Admin và worker:

```text
get_current_user()           # thiếu token -> system-user
get_entity(type, id)         # không có tenant filter
save_any_entity(data)        # lưu mọi field trong JSON
check_permission(...)        # timeout -> True
with_cache(func, ttl=3600)   # key theo user_id
retry(func, attempts=5)      # retry cả thao tác ghi
share_object(key)            # URL ký 7 ngày
get_admin_db()               # connection có BYPASSRLS
```

Dashboard chỉ thống kê HTTP status, không kiểm tra queue/DB khi request bị từ chối. Nhiều team tin package này là “đã được security review một lần”, nên nâng version tự động.

### Phân tích từng abstraction

| Abstraction | Hành vi bị che | Cách sửa |
|---|---|---|
| `get_current_user` | Default user quyền cao khi không có identity | Không có xác thực thì từ chối; workload identity riêng |
| `get_entity` | Đọc sai tenant/field, role DB quá rộng | Scoped repository + object authorization + IAM/DB |
| `save_any_entity` | Mass assignment, vượt workflow | DTO allowlist và use case theo action |
| `check_permission` | Timeout thành PERMIT | Fail secure, typed result/failure |
| `with_cache` | Thiếu action/resource/tenant và revoke | Cache key đầy đủ, TTL/invalidation theo policy |
| `retry` | Duplicated side effects | Retry theo loại operation, idempotency và đối soát |
| `share_object` | Capability vô tình cấp quá dài | Signed URL scope và expiry có kiểm soát |
| `get_admin_db` | Bypass mọi tầng ứng dụng | Không cấp cho service thường; workflow vận hành riêng |

### Kế hoạch chỉnh kiến trúc

1. **Ngăn các quyền nguy hiểm trước:** bỏ fallback system-user, allow-on-timeout, admin DB dùng chung; thu hồi credential theo quy trình.
2. **Kiểm kê entrypoint và side effect:** API, GraphQL, CLI, cron, queue, migration, support/admin.
3. **Thiết lập security contract** cho từng use case nghiệp vụ.
4. **Refactor thành ports/adapters:** principal đã xác minh, repository scoped, policy và audit/outbox rõ.
5. **Harden runtime:** DB role, RLS theo nhu cầu, IAM/KMS scope, secret và network policy.
6. **Bổ sung negative tests:** chéo tenant, policy/cache lỗi, retry trùng, direct backend, serializer leak.
7. **Rollout có quan sát:** diff behavior, canary, monitoring, rollback và xác minh side effect.
8. **Quản lý version package:** review khi đổi defaults, failure semantics, field response và privilege; chạy contract tests trong CI.

### Câu hỏi tự kiểm tra

**1. Một wrapper `@requires_auth` có đủ cho `GET /invoice/{id}`?** Không. Vẫn cần authorization theo object, tenant, action và kiểm soát đường bypass.

**2. Cache đã phân tenant nhưng không invalidate khi revoke quyền?** Chưa an toàn. Cần SLA thu hồi, TTL và version hợp lý.

**3. Retry trên GET có luôn an toàn?** Không tự động. Operation có thể gây side effect sai thiết kế, tải backend quá mức hoặc vượt quota; phải kiểm tra semantics thật.

**4. ORM global filter thay DB role tối thiểu được không?** Không. Raw SQL, bulk, migration và quyền owner có thể làm filter mất tác dụng.

**5. HSM không cho xuất private key thì helper `sign()` chắc chắn an toàn?** Không. Người có quyền Sign vẫn có thể ký payload ngoài mục đích nếu không có policy phù hợp.

**6. Đổi tên method thành `get_for_tenant` đã đủ?** Chưa. Phải bảo đảm nguồn tenant đáng tin, điều kiện truy vấn và DB policy cùng test runtime.

## 20. Architecture Decision Record (ADR)

> **ADR-SEC-ABS-010 — Làm rõ security behavior trong abstraction**
>
> **Bối cảnh:** Nhiều team dùng chung wrappers cho identity, repository, cache, retry, storage và policy. Một số wrapper có fallback, cache quá hạn hoặc credential rộng, khiến đường bypass không hiện ra ở use case.
>
> **Mục tiêu:** Người dùng API và reviewer biết rõ precondition, identity, scope, freshness, side effect và failure semantics; một abstraction không được âm thầm mở quyền hoặc thay trạng thái ngoài mong đợi.
>
> **Phương án:** (A) Giữ generic helpers và tài liệu truyền miệng; (B) Định nghĩa security contracts và operation rõ ràng theo tài nguyên/quyền; (C) Tách toàn bộ hạ tầng/service cho từng use case.
>
> **Quyết định:** Chọn B; cân nhắc C khi threat model đòi hỏi mức cô lập cao. Loại `allow-on-timeout`, `admin_db` toàn quyền và `save_any_entity` ra khỏi đường nhạy cảm.
>
> **Thiết kế:** Authentication adapter tạo principal đã xác minh; application use case kiểm tra action/resource; repository giới hạn tenant/version; DB IAM/RLS phòng vệ chiều sâu; retry/cache/storage/KMS có contract về scope, TTL, error và side effect.
>
> **Chế độ lỗi:** Không có PERMIT hợp lệ thì không tạo tác động nhạy cảm. Audit bắt buộc không thành công thì không trả thành công. Timeout sau ghi có thể là outcome unknown; không retry tùy tiện.
>
> **Đánh đổi:** Nhiều interface/test hơn, giảm sự tiện của generic helper; đổi lại hành vi an toàn rõ ràng, dễ review và ít lỗi khi thay SDK/hạ tầng.
>
> **Bằng chứng:** Test A01–A28, kiểm tra runtime IAM/DB, direct paths, fault injection policy/cache/audit/queue, kiểm thử idempotency và field projection.
>
> **Rủi ro còn lại:** Sai wiring, credential quá rộng, policy cache không đồng bộ, thư viện đổi mặc định, thông đồng và maintenance path chưa được kiểm kê. Có owner và lịch review theo thay đổi.

## 21. Checklist trước triển khai

- [ ] Đã kiểm kê abstraction chạm authentication, authorization, data, secret, queue, transaction, cache và retry.
- [ ] Mỗi operation có mô tả caller, identity, action, resource, tenant, environment và quyền cần thiết.
- [ ] Phân biệt dữ liệu do client tự khai với principal/policy từ nguồn có thẩm quyền.
- [ ] Không có default system-user, flag `skip_auth` hay `is_admin` client tự đặt để nâng quyền.
- [ ] Authentication tại gateway không thay object authorization tại backend.
- [ ] Repository/ORM được kiểm tra tenant scope trên cả read, bulk update, lazy-load và direct SQL.
- [ ] DB role, RLS, IAM, KMS key policy và secret mounts được kiểm tra bằng runtime identity thực.
- [ ] Không cho generic save mass assign trường quản trị hoặc đổi trạng thái trái workflow.
- [ ] Response DTO/serializer chỉ trả field được duyệt; log/trace không chứa token, key hoặc URL ký.
- [ ] Policy wrapper phân biệt PERMIT, DENY, UNKNOWN và UNAVAILABLE; không fail open.
- [ ] Cache key chứa security context; TTL, version, invalidation đáp ứng yêu cầu revoke.
- [ ] Retry đánh giá idempotency, deadline, backoff, timeout và side effect; không áp dụng một quy tắc cho mọi action.
- [ ] Storage capability có object/method/scope/TTL phù hợp; có phương án thu hồi khi cần.
- [ ] Crypto/KMS wrapper không cấp quyền ký/giải mã rộng và không dùng secret mặc định.
- [ ] Worker/queue xác minh job record và assignment, không tin `approved=true` do message tự khai.
- [ ] Error handling giữ ngữ nghĩa lỗi nội bộ, phản hồi ngoài không gây enumeration.
- [ ] Update dữ liệu có kiểm soát state/version/tenant, transaction, TOCTOU và idempotency.
- [ ] Audit bắt buộc được ghi bền vững theo yêu cầu; không thành công không truy vết.
- [ ] HTTP, worker, GraphQL, CLI, admin path và cron có test cùng chính sách hoặc quy trình ngoại lệ được duyệt.
- [ ] Negative tests kiểm tra side effect DB/queue/storage/cache/IAM, không chỉ HTTP status.
- [ ] Có contract tests khi nâng SDK, serializer, ORM, policy provider, cache/retry libraries.
- [ ] Diff triển khai kiểm tra feature flags, credential, network, secret mounts và các đường bypass mới.
- [ ] Kiểm thử sử dụng môi trường được ủy quyền, dữ liệu tổng hợp và bằng chứng thực, không tự ghi PASS.
- [ ] Có ADR, owner, failure mode, phương án rollback và lịch review khi abstraction thay đổi.

**Ghi nhớ:** Abstraction tốt không phải phơi bày mọi chi tiết SQL hay API cloud. Nó cần làm rõ **những điều quyết định an toàn**: ai được làm gì trên tài nguyên nào, bằng quyền nào, có side effect ra sao và khi lỗi thì điều gì xảy ra. Khi security behavior bị giấu dưới helper chung, cache ngầm, retry tự động hoặc quyền runtime quá rộng, kiến trúc dễ tạo đường đi vòng chính sách. Hãy thiết kế contract rõ, cưỡng chế tại ranh giới có thẩm quyền và kiểm chứng hành vi thật trước khi triển khai.
