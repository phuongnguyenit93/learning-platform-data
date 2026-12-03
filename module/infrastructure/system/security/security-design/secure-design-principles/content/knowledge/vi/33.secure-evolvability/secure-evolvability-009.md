# Review security impact của refactor

**Refactor** là việc thay đổi cấu trúc bên trong phần mềm nhằm cải thiện tính dễ hiểu, khả năng bảo trì hoặc kiến trúc, với ý định **giữ nguyên hành vi quan sát được** của hệ thống. Nhưng “hành vi” không chỉ là kết quả của các trường hợp sử dụng hợp lệ. Đối với thiết kế an toàn, nó còn bao gồm **những request nào phải bị từ chối, danh tính nào được tin cậy, dữ liệu nào không được tiết lộ và cách hệ thống xử lý khi phụ thuộc gặp lỗi**.

**Review security impact của refactor** là quá trình xác định liệu thay đổi mã nguồn, chia tách service, di chuyển middleware, tái sử dụng thư viện hay sắp xếp lại transaction có vô tình **làm yếu đi các bất biến bảo mật** hay không. Việc chuyển logic từ controller sang service, gom hàm kiểm tra quyền, thêm cache hoặc đổi ORM có thể không thay đổi happy path nhưng làm xuất hiện đường bỏ qua xác thực, truy cập chéo tenant hoặc race condition.

Trong chương **Secure evolvability** của module **Secure Design Principles**, hoạt động review này vận dụng **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ hệ thống, xác định ranh giới tin cậy và giảm bề mặt tấn công**. Mục tiêu là giúp hệ thống tiếp tục tiến hóa mà không làm mất các bảo đảm đã có hoặc vô tình giữ lại một lỗ hổng chỉ vì cần tương thích.

> **Nguyên tắc trung tâm:** refactor được coi là an toàn khi các đặc tính bảo mật được yêu cầu vẫn đúng ở **mọi entrypoint, trạng thái và tình huống lỗi có liên quan**, không chỉ khi các unit test hiện có đều xanh.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao refactor tưởng là “không đổi chức năng” vẫn có thể thay đổi **attack surface, trust boundary, authorization, concurrency, logging và failure semantics**.
2. Lập bản đồ những thành phần, luồng dữ liệu và quyền bị ảnh hưởng từ một diff trước khi review.
3. Định nghĩa **security invariants** và phân biệt việc giữ nguyên hành vi hợp lệ với việc giữ nguyên một hành vi **đã không an toàn**.
4. Review refactor ở API, middleware, policy enforcement, query, cache, queue, cryptography, infrastructure và dependency.
5. Thiết kế kiểm thử **positive, negative, differential, property-based, fault-injection và multi-version** theo rủi ro.
6. Ra quyết định merge/rollout/rollback dựa trên bằng chứng, có owner, audit và kế hoạch xử lý phát hiện bảo mật.

## 1. Refactor có thể đổi bảo mật dù không đổi nghiệp vụ

Xét hệ thống quản lý tài liệu. Trước refactor, controller gọi hàm xác thực tenant và kiểm tra quyền trước khi đọc document. Nhóm phát triển muốn gom các hàm truy vấn lặp vào `DocumentRepository`. Giao diện UI vẫn hiển thị đúng tài liệu khi người dùng mở tài liệu thuộc tổ chức của họ, nhưng repository mới có một hàm `findById(id)` không ràng buộc tenant.

Với người dùng hợp lệ, hai phiên bản có kết quả giống nhau. Với một caller thử ID tài liệu của tenant khác, phiên bản mới có thể vô tình trả dữ liệu. Đó là **thay đổi security behavior**, dù developer chỉ định “cleanup”.

| Mục tiêu refactor | Rủi ro tiềm ẩn | Ví dụ |
|---|---|---|
| Trích hàm dùng chung | Mất ngữ cảnh security khi chuyển tham số | `loadOrder(id)` không nhận principal/tenant |
| Di chuyển middleware | Đổi thứ tự xác thực, phân quyền và xử lý request | Router mới bỏ qua `requireAuth` trên một endpoint |
| Tách monolith thành service | Mở ranh giới mạng/identity mới | Service mới tin header `X-User-Id` từ caller |
| Tối ưu DB/query | Mất điều kiện filter hoặc row-level guard | Query mới chỉ tìm theo ID |
| Thêm cache | Tái sử dụng dữ liệu/quyết định quyền sai phạm vi | Cache key thiếu tenant hoặc authorization context |
| Chuyển sang async worker | Tách hành động khỏi thời điểm kiểm tra quyền | Job tiếp tục xuất dữ liệu sau khi quyền bị thu hồi |
| Gom error handler | Chuyển `Deny` thành fallback `Permit` hoặc 200 | Policy service timeout bị coi là không có policy |
| Đổi serializer/ORM | Mass assignment, field exposure, khác validation | Field `role` hoặc `isAdmin` được bind tự động |
| Đổi logger/APM | Phát raw token/PII hoặc bỏ audit bắt buộc | Middleware log full request body |
| Thay thư viện crypto | Đổi thuật toán/issuer/audience/key trust | Verifier chấp nhận JWT sai audience |

**Không phải refactor nào cũng có cùng mức rủi ro.** Đổi tên biến local trong một hàm tính toán thuần túy thường ít ảnh hưởng hơn di chuyển authorization middleware hoặc thay cách resolve resource. Review cần dựa vào **tác động thực tế**, không chỉ số dòng thay đổi.

## 2. Phân biệt “behavior-preserving” và “security-preserving”

Trong kỹ thuật refactor, khái niệm “giữ nguyên hành vi” thường được đánh giá từ public API và test hiện có. Với bảo mật, tập hành vi cần xét rộng hơn:

```text
Behavior có thể quan sát:
  - Trả dữ liệu đúng cho user có quyền
  - Từ chối user thiếu quyền
  - Không tiết lộ resource ngoài tenant
  - Không tạo side effect khi validation thất bại
  - Không cho token/cookie hết hạn hoặc sai audience
  - Không log secret hoặc lộ chi tiết lỗi nhạy cảm
  - Không làm sống lại session/quyền đã thu hồi
  - Có audit đáng tin cho các thay đổi bắt buộc
  - Xử lý request đồng thời và lỗi dependency an toàn
```

Một refactor có thể **giữ nguyên output cho input thông thường**, nhưng phá vỡ một hoặc nhiều điều kiện khác. Ngoài ra, không phải mọi hành vi cũ đều đáng giữ: nếu phiên bản cũ cho phép IDOR/BOLA, mục tiêu đúng là **sửa lỗ hổng** và cập nhật test, không phải cố làm phiên bản mới tiếp tục cho phép truy cập trái phép.

### 2.1. Ba loại thay đổi cần ghi rõ

| Loại | Ví dụ | Cách review |
|---|---|---|
| **Refactor thuần** | Trích hàm nhưng giữ nguyên hợp đồng API và policy | Chứng minh security invariants vẫn đúng |
| **Refactor kèm đổi behavior có chủ đích** | Gom chính sách quyền và bắt đầu từ chối case trước đây được phép | Có mô tả behavioral change, migration và test rõ |
| **Refactor tạo thay đổi ngoài ý muốn** | Mất tenant filter khi đổi repository | Block hoặc sửa trước khi phát hành |

Đừng che giấu thay đổi chính sách bằng nhãn `refactor-only` trong pull request. Nếu thay authorization, định dạng token, trạng thái lỗi hoặc phạm vi dữ liệu trả ra, cần ghi đúng bản chất và review tương ứng.

## 3. Security invariants: tiêu chuẩn review độc lập với diff

**Security invariant** là điều kiện phải đúng bất kể code được tổ chức như thế nào. Đầu tiên, viết danh sách invariant liên quan đến vùng refactor; sau đó kiểm tra chúng tại mọi đường thực thi.

| Bất biến | Ví dụ cụ thể | Dạng bằng chứng |
|---|---|---|
| Xác thực | API riêng tư chỉ dùng principal từ cơ chế xác thực đã kiểm chứng | Test token thiếu/sai/chưa hiệu lực |
| Phân quyền theo tài nguyên | Người dùng chỉ đọc/sửa object được phép | Test BOLA/IDOR, tenant mismatch |
| Least privilege | Service account chỉ có quyền cần cho nhiệm vụ | IAM/RBAC diff và policy test |
| Ranh giới tin cậy | Header client tự gửi không trở thành nguồn cấp quyền | Test header spoofing, request trực tiếp |
| Tính toàn vẹn trạng thái | Transition và update chỉ xảy ra khi guard hợp lệ | Test state machine, optimistic concurrency |
| Dữ liệu nhạy cảm | API không trả field vượt quyền; log không chứa secret | Response schema và telemetry test |
| Khả năng thu hồi | Role/session/token bị hủy không được cấp lại qua cache/refactor | Cache invalidation, revoke regression |
| Audit | Thao tác nhạy cảm có dấu vết kết quả thật | Test commit/outbox và denial audit |
| Fail safe | Khi policy/identity source lỗi, không tự cấp phép | Fault injection, timeout test |
| Chống xử lý lặp | Retry không gây thêm side effect ngoài hợp đồng | Idempotency và concurrent request test |

Nên diễn đạt invariant thành điều kiện **có thể kiểm chứng**. “Hệ thống phải bảo mật cao” không phải assertion kỹ thuật; “không có request nào với principal thuộc tenant A đọc được private marker của tài liệu tenant B” là một assertion có thể test.

### 3.1. Invariant không chỉ nằm ở API Gateway

Các đường đi khác cần xem xét:

- REST/GraphQL/RPC endpoint và API phiên bản cũ.
- Background worker, scheduled job, message consumer và replay tool.
- Webhook/partner integration, internal API hoặc maintenance command.
- Data access layer, cache, object storage và pre-signed URL.
- Admin/control-plane và tính năng support impersonation.
- Luồng restore, migration, rollback và thao tác thủ công.

Nếu refactor đưa policy check từ domain service lên gateway nhưng một queue consumer vẫn ghi thẳng database, invariant có thể mất ở consumer. **Mỗi điểm thực thi tác động phải có guard phù hợp**, hoặc có bằng chứng đáng tin về guard đã được ràng buộc và vẫn hợp lệ.

## 4. Xác định phạm vi review từ thay đổi thực tế

Đừng chỉ đọc những dòng được thêm/xóa; hãy dựng **impact graph**: dữ liệu bắt đầu từ đâu, được biến đổi qua thành phần nào, bị kiểm tra tại đâu và cuối cùng tác động tới resource nào.

```mermaid
flowchart TD
    PR["Refactor diff / PR"] --> A["Entrypoints, API routes"]
    PR --> B["Identity & authorization"]
    PR --> C["Data access & state transition"]
    PR --> D["Async jobs & dependencies"]
    PR --> E["Config, CI/CD & runtime"]
    A --> F["Security invariants"]
    B --> F
    C --> F
    D --> F
    E --> F
    F --> G["Test evidence + review decision"]
```

### 4.1. Bộ câu hỏi cho impact assessment

1. Có thay đổi **entrypoint, middleware order, route matcher hoặc security annotation** không?
2. Có chuyển nguồn principal/tenant/role từ server sang dữ liệu client hoặc giữa các service không?
3. Có trích logic authorization ra một hàm mới; hàm nào có thể gọi bypass guard không?
4. Có đổi cách đọc/ghi DB, cache key, transaction boundary hoặc thứ tự validation không?
5. Có thêm retry, queue, worker, batch, concurrency hoặc mã xử lý khi timeout không?
6. Có thay serializer, ORM, SDK, parser, library auth/crypto và default behavior không?
7. Có thêm log, trace, audit, debug hoặc collector, đặc biệt ở production không?
8. Có đổi deployment manifest, IAM/service account, secret, network policy hoặc feature flag không?
9. Có ảnh hưởng API cũ, mixed-version rollout, migration/rollback hoặc job đang chạy không?
10. Có phát hiện hành vi cũ đã không an toàn cần sửa thay vì bảo toàn không?

Nếu không biết một đường dữ liệu hoặc quyền ảnh hưởng, cần đánh dấu **unknown/risk**, không suy diễn rằng “không đổi security” chỉ vì mục tiêu PR là cleanup.

### 4.2. Mức độ review theo phạm vi, không theo độ dài diff

| Mức tham khảo | Đặc điểm | Bằng chứng mong đợi |
|---|---|---|
| **Thấp** | Refactor nội bộ thuần, không thay entrypoint/identity/data sink; ít dependency | Unit/regression, review diff và xác nhận invariant liên quan |
| **Vừa** | Chuyển module, truy vấn, serializer, validation hoặc cache | Threat model delta, positive/negative tests, compatibility check |
| **Cao** | Authn/authz, token, khóa, tenant isolation, state transition, secrets, audit | Review bảo mật chuyên sâu, test abuse/fault/concurrency, rollout có guardrail |
| **Rất cao** | Thay trust boundary/control plane, di trú quyền/dữ liệu diện rộng hoặc crypto compromise | Kiểm tra kiến trúc liên nhóm, migration protocol, rollback/DR diễn tập |

Các mức là **công cụ triage minh họa**, không phải tiêu chuẩn cố định. Một thay đổi một dòng ở policy `deny` thành `allow` có rủi ro cao hơn việc đổi tên hàng trăm biến.

## 5. Review đường xác thực và phân quyền

Các refactor liên quan authn/authz thường cần review riêng vì lỗi có thể không xuất hiện trong happy path.

### 5.1. Authentication: giữ đúng nguồn danh tính

Kiểm tra:

- Thuộc tính principal đến từ token/session đã xác thực, không từ `userId` hoặc `role` trong body.
- Kiểm tra issuer, audience, chữ ký, algorithm allowlist và thời hạn token trước khi dùng claim.
- Cache JWKS/identity, token revocation và session epoch không bị bỏ qua khi đổi lớp authentication.
- Những endpoint yêu cầu MFA/step-up vẫn kiểm tra bằng chứng phù hợp với action và ngữ cảnh.
- Lỗi IdP/introspection/verification được xử lý theo chính sách, không bị đổi thành `anonymous with admin fallback`.

**Tách middleware không đồng nghĩa chỉ cần đăng ký một lần.** Route matcher, thứ tự router và cơ chế bypass theo annotation/path đều phải được kiểm tra bằng request thật.

### 5.2. Authorization: principal + action + resource + context

Một kiểm tra như `principal.roles.includes("editor")` thường chưa đủ; cùng role có thể chỉ được sửa tài liệu **trong tenant và trạng thái cụ thể**.

```text
AuthorizationDecision(
  verifiedPrincipal,
  action,
  authoritativeResource,
  tenantScope,
  currentBusinessState,
  policyVersion
)
```

Refactor cần duy trì:

1. **Đúng principal:** danh tính và delegation được xác thực.
2. **Đúng action:** đọc, sửa, phê duyệt, export, xóa là các quyền khác nhau.
3. **Đúng resource:** ownership, tenant, project, parent-child relation và dữ liệu thực.
4. **Đúng ngữ cảnh:** trạng thái, thời gian, mức xác thực, risk signal hoặc policy version.
5. **Đúng điểm thực thi:** guard không thể bị bỏ qua qua worker, API cũ hay phương thức nội bộ.

### 5.3. Ví dụ refactor tạo BOLA/IDOR

Giả sử phiên bản cũ yêu cầu cả `id` và tenant:

```typescript
// Trước refactor: cách đọc có gắn tenant.
async function getDocumentBefore(
  principal: VerifiedPrincipal,
  documentId: string
) {
  const document = await repository.findOne({
    id: documentId,
    tenantId: principal.tenantId
  });
  if (!document) return notFound();
  await requirePermission(principal, "document.read", document);
  return pickReadableFields(principal, document);
}
```

**Refactor dễ sai:**

```typescript
// Sau refactor nhưng bị mất ranh giới tenant.
async function getDocumentUnsafe(principal, documentId) {
  const document = await repository.findById(documentId);
  if (!document) return notFound();
  // Chỉ kiểm tra role toàn cục, không kiểm tra resource ownership.
  if (!principal.roles.includes("reader")) return forbidden();
  return document;
}
```

Phiên bản mới có thể trả tài liệu tenant B cho user tenant A nếu người dùng đoán hoặc lấy được ID. Cả hai phiên bản đều vượt qua test “user A đọc tài liệu A”.

**Refactor an toàn hơn:**

```typescript
async function getDocumentAfter(
  principal: VerifiedPrincipal,
  documentId: string
) {
  const document = await repository.findOne({
    id: documentId,
    tenantId: principal.tenantId
  });
  if (!document) return notFound();

  await requirePermission(principal, "document.read", document);
  return pickReadableFields(principal, document);
}
```

Ví dụ được giản lược: ứng dụng thật phải xử lý delegated/cross-tenant permission nếu được thiết kế hợp lệ, kiểm tra row-level isolation, query join, cache và object storage. Điều cốt lõi là **resource scope phải được xác minh tại nguồn có thẩm quyền**, không chỉ được truyền ở interface.

### 5.4. Các điểm hay lỗi trong review

| Thay đổi | Lỗi đặc thù | Kiểm thử cần có |
|---|---|---|
| Gom `requirePermission` | Dùng sai action hoặc chỉ xét role | Negative tests từng action/resource |
| Chuyển guard lên Gateway | Worker/internal API không qua Gateway | Gọi trực tiếp các entrypoint còn tồn tại |
| Thay `findOne({tenantId,id})` bằng `findById(id)` | IDOR/BOLA | Hai tenant và ID đối nghịch |
| Tái sử dụng DTO | Mass assignment hoặc field exposure | Thử set role/owner/admin, kiểm tra response |
| Đổi cache authz | Permit cũ còn sau revoke | Test invalidate và freshness |
| Thay identity propagation | Tin header do bên ngoài gửi | Spoof `X-User-Id`/`X-Tenant-Id` |
| Đổi error mapping | 403 chuyển thành 200 hoặc exception generic | Test Deny, timeout, unauthenticated |

## 6. Review validation, parser, serializer và API contract

Một refactor đổi framework, thư viện validation hoặc cách parse dữ liệu thường tạo khác biệt ít thấy:

- Giá trị null, thiếu field, số âm, string rỗng hoặc sai kiểu có còn bị chặn?
- Framework có tự động bind field `isAdmin`, `role`, `tenantId` vào entity không?
- URL/path có được decode hoặc normalize khác trước, làm bypass route matcher?
- JSON trùng key, số lớn, Unicode, case-folding hoặc đa representation có được xử lý nhất quán?
- Request body, nested input và GraphQL query có resource/cost limit đúng không?
- Response có phát field nhạy cảm trước đây bị ẩn khi serializer tự động duyệt object?

**Validation và authorization là hai lớp khác nhau**. Schema hợp lệ không có nghĩa người dùng có quyền gán `ownerId` hoặc cập nhật `payoutAccount`.

### 6.1. Chống mass assignment

```typescript
// Không an toàn nếu DTO client được trải trực tiếp vào entity.
async function updateUserUnsafe(principal, input) {
  return users.updateById(input.id, { ...input });
}

// Tốt hơn: allowlist field nghiệp vụ và bắt buộc kiểm tra resource.
async function updateOwnProfile(principal, input) {
  const target = await users.findForTenant(
    principal.tenantId,
    input.userId
  );
  if (!target) return notFound();
  await requirePermission(principal, "profile.update", target);

  return users.updateAllowedFields({
    userId: target.id,
    tenantId: target.tenantId,
    displayName: validateDisplayName(input.displayName),
    locale: validateLocale(input.locale)
  });
}
```

Đoạn mã là **mô phỏng**. Trong production, cần xử lý ràng buộc concurrent update, transaction, input schema, thông tin phản hồi và audit. Trường nhạy cảm như role, tenant, accountDisabled hoặc policy không được cập nhật qua một endpoint hồ sơ thông thường.

### 6.2. Response equivalence không chỉ là status code

Khi so sánh trước/sau refactor:

- HTTP code có giống kỳ vọng không?
- Response có chứa thêm field không được phép, dù status vẫn 200?
- Resource không tồn tại và resource không thuộc quyền có thể phân biệt qua error text/timing không?
- Có tạo file/export/link/cookie/token hoặc side effect mới không?
- Exception có làm rò stack, DB details, khóa hoặc SQL parameter không?

Chỉ snapshot toàn bộ JSON response cho user hợp lệ có thể bỏ qua **data minimization** và các trường hợp client chủ động tạo input bất thường.

## 7. Review database và transaction boundary

Việc gom repository, đổi ORM, tối ưu batch hoặc tách transaction có thể làm thay đổi **thứ tự kiểm tra và thời điểm commit**.

### 7.1. TOCTOU: kiểm tra rồi dùng không còn cùng trạng thái

**Time-of-check to time-of-use** xuất hiện khi quyền, trạng thái tài nguyên hoặc version có thể thay đổi giữa lúc kiểm tra và lúc ghi.

Ví dụ:

```text
T1: Request A đọc invoice=SUBMITTED và có quyền APPROVE.
T2: Request B hủy invoice, commit state=CANCELLED.
T3: Request A cập nhật state=APPROVED mà không kiểm tra version.
T4: Hệ thống ghi lịch sử sai hoặc duyệt invoice đã hủy.
```

Refactor tách `checkCanApprove` khỏi transaction hoặc bỏ `expectedVersion` có thể tạo lỗi này ngay cả khi unit test từng hàm vẫn pass.

### 7.2. Mẫu update có điều kiện

```sql
-- Minh họa: dùng ở nơi đã xác thực principal và quyết định quyền.
UPDATE invoices
SET state = 'APPROVED',
    version = version + 1,
    approved_by = :verified_actor_id
WHERE id = :invoice_id
  AND tenant_id = :verified_tenant_id
  AND state = 'SUBMITTED'
  AND version = :expected_version;
```

Ứng dụng phải kiểm tra **chính xác một dòng được cập nhật**, nếu không phải xử lý conflict/deny theo hợp đồng; phần ghi audit/outbox cho commit nhạy cảm cần cùng transaction khi chính sách yêu cầu. Câu SQL không tự thay thế authorization; nó bảo vệ **phần invariant trạng thái** ở nguồn dữ liệu.

### 7.3. Những điều cần kiểm tra khi đổi transaction

| Thay đổi | Câu hỏi bảo mật |
|---|---|
| Tách transaction thành nhiều transaction nhỏ | Có thể commit side effect trước khi authorization được xác nhận? |
| Tăng số lượng batch | Có kiểm tra owner/tenant cho từng item, hay chỉ item đầu? |
| Thêm retry DB | Có nhân đôi thanh toán, export hoặc cấp quyền? |
| Chuyển sang eventual consistency | Quyền revoke có còn hiệu lực đủ sớm với action nhạy cảm? |
| Tối ưu query bằng join | Có join chéo tenant hoặc bỏ predicate? |
| Đổi cách soft-delete | Bản ghi đã xóa có được đọc qua đường mới? |
| Thêm đọc từ replica | Replica lag có làm sống lại quyết định quyền cũ? |

Không được coi transaction isolation của DB là bảo đảm cho mọi logic giữa nhiều service. Khi liên quan external API, queue hoặc object storage, cần idempotency, state machine và cách xử lý trạng thái trung gian.

## 8. Cache và dữ liệu dẫn xuất: đường bypass thường bị quên

Thêm cache để giảm latency có thể làm đứt chuỗi authorization:

```text
KHÔNG AN TOÀN:
  cache key = "invoice:" + invoiceId

AN TOÀN HƠN THEO THIẾT KẾ:
  cache key phản ánh tenant/resource/version và mô hình phân quyền;
  authorization vẫn được thực thi tại điểm đọc.
```

Một cache chứa object có thể được chia sẻ giữa các user nếu cache layer không gắn principal; điều này **không nhất thiết sai** nếu service luôn kiểm tra quyền trước khi trả trường dữ liệu. Nhưng cache response hoặc quyết định `Permit` theo principal cần có scope, policy version và thời hạn phù hợp.

Checklist cache:

- Key có ngăn va chạm giữa tenant, environment hoặc dữ liệu phân loại khác nhau không?
- Cache giá trị có chứa những field mà chỉ một principal nhất định được đọc không?
- Sau revoke role/session, cache quyết định Permit bị xóa hoặc hết hạn trong giới hạn cho phép chưa?
- Cache miss/error có dẫn tới bỏ kiểm tra chính sách không?
- Cache warming, backfill và rollback có dùng dữ liệu đã mất quyền không?
- Đường truy xuất cache trực tiếp có bypass service authorization không?

**Cache là một bản sao dữ liệu và trạng thái quyền**, không chỉ là tối ưu tốc độ; khi refactor thay caching strategy, threat model cũng phải được cập nhật.

## 9. Async refactor, retry và event-driven architecture

Chuyển xử lý từ HTTP đồng bộ sang worker có thể đổi thời gian và danh tính thực thi.

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant API as API / PEP
    participant DB as DB + Outbox
    participant MQ as Queue
    participant W as Worker
    participant PDP as Authorization / State
    U->>API: Request export
    API->>PDP: Authorize actor + tenant + dataset
    PDP-->>API: Permit + policy reference
    API->>DB: Persist scoped job + audit/outbox
    DB-->>API: Commit
    API-->>U: 202 Accepted
    DB->>MQ: Publish event/job reference
    MQ->>W: Deliver (may retry)
    W->>W: Verify producer, job scope and idempotency
    W->>PDP: Recheck required current constraints
    PDP-->>W: Decision / relevant revoke state
    alt Hợp lệ
        W->>DB: Record progress and final outcome
    else Quyền bị thu hồi/không xác minh được
        W->>DB: Denied/blocked outcome + audit
    end
```

Không phải mọi job đều phải tái xác minh toàn bộ quyền ở từng bước. Điều đó phụ thuộc hợp đồng nghiệp vụ và rủi ro: một job đã được phê duyệt bền vững có thể giữ quyền trong cửa sổ đã quy định; một job xuất dữ liệu nhạy cảm có thể phải kiểm tra quyền hiện hành trước khi công bố file. **Quy tắc phải được quyết định và kiểm thử**, không phát sinh ngẫu nhiên do refactor.

### 9.1. Câu hỏi cần review

1. Worker nhận **workload identity riêng** hay đang dùng quyền toàn cục của API?
2. Job có mang principal/tenant/action/scope đã được kiểm chứng, hay tin JSON do caller gửi?
3. Nếu role bị revoke giữa lúc request được nhận và lúc job chạy, chính sách quy định gì?
4. Nếu queue chuyển message lặp hai lần, có tạo hai business effects hoặc hai file export không?
5. Nếu client timeout và retry, có idempotency key gắn đúng actor và tham số không?
6. Có audit cho `accepted`, `completed`, `failed` và các thao tác quyền cao thực sự không?
7. Có giới hạn queue, batch size, TTL, retry budget và resource quota để tránh exhaustion?
8. Worker có thể bypass policy qua đường database hoặc object storage trực tiếp không?

Không truyền raw refresh token/access token vào queue để “giữ danh tính”. Cần thiết kế delegation hoặc job record đã được xác thực, giới hạn quyền và thời hạn.

## 10. Error handling refactor: không đổi lỗi thành cho phép

Refactor thường gom nhiều `try/catch` và xử lý lỗi vào một lớp dùng chung. Nếu mọi exception bị đổi thành giá trị mặc định, hệ thống có thể vô tình **fail open**.

### 10.1. Ví dụ xử lý kết quả policy

```typescript
type Decision =
  | { kind: "PERMIT"; policyVersion: string }
  | { kind: "DENY"; reason: string }
  | { kind: "UNAVAILABLE"; causeCode: string };

async function requireAuthorized(context): Promise<void> {
  let decision: Decision;
  try {
    decision = await policyService.evaluate(context);
  } catch {
    decision = {
      kind: "UNAVAILABLE",
      causeCode: "POLICY_EVALUATION_FAILURE"
    };
  }

  if (decision.kind === "DENY") throw new ForbiddenError();
  if (decision.kind === "UNAVAILABLE") {
    throw new ServiceUnavailableError();
  }
  if (decision.kind !== "PERMIT") {
    throw new ServiceUnavailableError();
  }
}
```

Code minh họa rõ ba trạng thái: **Permit, Deny và Không xác định được**. Không được viết `if (!decision) return true` hoặc `catch { return allow(); }` ở đường xử lý action nhạy cảm. Với một số thao tác rủi ro thấp có thể dùng cache có thời hạn, điều kiện freshness và hành vi khi dependency lỗi phải được phê duyệt riêng.

### 10.2. Không tiết lộ chi tiết hệ thống qua lỗi

Khi đổi exception mapper, tránh đưa stack trace, thông tin query, đường dẫn file, token hoặc danh sách tài nguyên vào response. Client cần nhận mã lỗi và bước khắc phục phù hợp; server ghi diagnostic đã giảm dữ liệu để điều tra. Không đánh đổi bằng cách trả `200 OK` cho mọi lỗi chỉ để giao diện đơn giản hơn.

## 11. Refactor security middleware và thứ tự xử lý

Middleware có thể xử lý: canonicalization, proxy header, TLS metadata, authn, rate limit, CSRF, tenant resolution, authorization, handler, response filtering và audit. Thay thứ tự có thể đổi ý nghĩa bảo vệ.

```mermaid
flowchart TD
    A["Trusted edge / transport"] --> B["Normalize + validate request"]
    B --> C["Authenticate identity"]
    C --> D["Resolve trusted tenant/resource"]
    D --> E["Authorize action at PEP"]
    E --> F["Validate business transition"]
    F --> G["Commit side effect + required audit"]
    G --> H["Filter response fields"]
```

Sơ đồ là một thứ tự logic minh họa; thứ tự thực tế của CSRF, rate limit, decoding, authn và route matching phụ thuộc framework, threat model và giao thức. Quan trọng là không tạo điểm mà **data đã được truy cập hoặc thay đổi trước khi guard bắt buộc chạy**.

### 11.1. Những lỗi phổ biến

- Router mới đăng ký một endpoint trước middleware authorization.
- Path normalization khiến `/admin//users` hoặc encoding khác đi qua rule không dành cho admin.
- Reverse proxy config đổi nguồn `X-Forwarded-For` thành dữ liệu client có thể giả mạo.
- Trường `X-Tenant-Id` được tin ở service nội bộ vì giả định gateway luôn set nó.
- CORS được mở rộng nhầm; dù CORS không thay authz, nó ảnh hưởng việc trình duyệt được phép đọc phản hồi cross-origin.
- CSRF bị bỏ khi chuyển cookie-based session sang router mới.
- Rate limiter hoặc body-size guard bị gắn sau khi backend đã xử lý payload lớn.
- Response filter bị bỏ khiến DTO trả thêm secret/field nội bộ.

Kiểm tra thông qua **request từ ngoài qua Gateway** và **request trực tiếp tới service được phép trong test**, vì chỉ dùng unit test middleware chưa chứng minh router thật đăng ký đúng.

## 12. Review dependency, framework và supply chain

Nhiều thay đổi được gọi là refactor khi chuyển thư viện, framework hoặc SDK. Khi đó, cần xem xét:

- Phiên bản auth/crypto library mới có thay thuật toán cho phép hoặc cách xác minh signature không?
- ORM mới có thay default eager load, relation filter hoặc transaction semantics không?
- Framework mới có thay cách xử lý duplicate header, proxy trust, CORS, CSRF hoặc cookie không?
- Client SDK có tự bật debug/request logging hoặc gửi dữ liệu sang vendor không?
- Parser/serializer có khác nhau với dữ liệu malformed, Unicode, number overflow hoặc nested object không?
- CI action, container image, dependency mới có quyền truy cập secret/network và nguồn provenance nào?

Một bài review chỉ dựa trên changelog dependency hoặc quét CVE là chưa đủ; test cần xác nhận **hành vi bảo mật thực sự của ứng dụng**. Đồng thời, một CVE mới có thể đòi vá khẩn; không vì muốn “giữ nguyên behavior” mà trì hoãn bản vá hoặc giữ API yếu vô thời hạn.

### 12.1. Phạm vi quyền build và deploy

Nếu refactor kèm chia pipeline hoặc container:

- Mỗi job CI có danh tính và quyền riêng; bước build không tự cần production deploy role.
- Secret không được in vào output khi job thất bại hoặc khi script chạy ở chế độ verbose.
- Artifact, image và dependency được kiểm tra nguồn trước promotion.
- IAM/Kubernetes RBAC/service account, network policy và resource limit được review như code.
- Không cấp quyền `cluster-admin` tạm thời mà không có owner/TTL/thu hồi sau migration.

## 13. Logging, audit và dữ liệu riêng tư khi đổi cấu trúc

Một refactor có thể tách hoặc xóa nhầm event audit, gắn `trace_id` sai nguồn hoặc log toàn bộ DTO ở lớp dùng chung.

| Thay đổi | Rủi ro | Kiểm soát |
|---|---|---|
| Gom logger chung | Logger nhận mọi object và header | Structured allowlist, cấm raw credential |
| Đổi middleware audit | Không còn ghi Deny/commit ở một số endpoint | Kiểm thử coverage theo event catalog |
| Tách transaction và event publish | DB commit nhưng event audit mất | Outbox hoặc cơ chế ghi bền vững tương đương |
| Chuyển sang tracing mới | Span attribute chứa PII/token | Test marker giả qua tất cả sink |
| Đổi correlation/causation | Không nối được API → queue → worker | Contract test về ID và nguồn |
| Đổi retention/vender | Log đi sang nơi có quyền rộng hơn | Data-flow và access review |

**Audit outcome cần phản ánh kết quả thật**, không chỉ ghi nhận request đã bắt đầu. Khi refactor tách controller và worker, phải phân biệt `job.accepted` với `job.completed`; đừng báo thành công sớm để giữ giao diện cũ.

## 14. Thiết kế chiến lược kiểm thử theo refactor

Một bộ test tốt có nhiều lớp, mỗi lớp giải quyết một giới hạn khác nhau:

| Phương pháp | Kiểm chứng gì? | Hạn chế |
|---|---|---|
| Unit tests | Logic thuần, validation, mapping, policy helper | Không chứng minh wiring/middleware/DB scope |
| Integration tests | Router thật, DB/cache/queue và security controls | Có thể bỏ sót dữ liệu đối nghịch nếu fixture đơn giản |
| Contract tests | API/event/token schemas giữa version hoặc service | Không tự bảo đảm quyền theo resource |
| Negative security tests | Không cho thiếu quyền, sai tenant, sai token, malformed input | Cần duy trì kịch bản theo threat model |
| Differential tests | So sánh output/hành vi trước–sau trên cùng input | Có thể bảo toàn cả lỗ hổng cũ |
| Property-based tests | Khai báo invariant trên nhiều tổ hợp input/state | Thiết kế generator/oracle cần chính xác |
| Fault-injection tests | Policy timeout, DB failure, queue retry, partial outage | Có thể khó mô phỏng đúng production |
| Concurrency tests | Race, replay, idempotency, lost update | Dễ không ổn định nếu chỉ dựa timing |
| Static/taint analysis | Đường từ input không tin cậy tới sink hoặc hàm nhạy cảm | Có false positive/negative; không thay test thực |
| Manual security review | Đánh giá trust boundary, policy và quyết định thiết kế | Phụ thuộc chất lượng bằng chứng và reviewer |

### 14.1. Differential testing: chỉ so sánh những điều cần giữ

Một cách tiếp cận:

1. Chuẩn bị fixture giống nhau cho code trước và sau.
2. Gửi cùng tập request hợp lệ và bất thường.
3. So sánh status, response fields, DB state, audit, side effect, policy decision.
4. Với khác biệt, phân loại **chủ đích**, **sửa lỗ hổng cũ** hoặc **regression**.
5. Có oracle độc lập là security invariant; **không ép “giống cũ” nếu cũ đã thiếu an toàn**.

Ví dụ, nếu API cũ trả 200 cho user tenant A đọc object của B, phiên bản mới trả 403 hoặc 404 là **cải thiện an toàn**, không phải thất bại của refactor test. Cần cập nhật hợp đồng/ghi nhận behavioral change và test regression.

### 14.2. Property-based security assertions

```text
Property 1:
  Mọi user không có permission trên object X
  => Không có response chứa private data của X.

Property 2:
  Mọi action bị Deny hoặc trạng thái authz không xác định
  => Không có side effect nhạy cảm được commit.

Property 3:
  Mọi lần retry cùng scoped command
  => Không có nhiều business effect ngoài hợp đồng idempotency.

Property 4:
  Mọi phiên/token sau khi revoke đã có hiệu lực theo policy
  => Không được cấp lại quyền qua cache hay rollback.
```

Các property cần được cụ thể hóa thành **precondition, oracle, phạm vi dữ liệu và điểm quan sát**. Không dựa vào “request thất bại” để kết luận tài nguyên không bị thay đổi; có thể side effect đã commit nhưng response bị timeout.

### 14.3. Bộ kiểm thử minh họa TypeScript

```typescript
// Pseudocode: hệ thống test phải cung cấp fixture và API client.
describe("security invariants after repository refactor", () => {
  let tenantA;
  let tenantB;
  let readerA;
  let docB;

  beforeEach(async () => {
    tenantA = await fixture.tenant("A");
    tenantB = await fixture.tenant("B");
    readerA = await fixture.userWithRole(tenantA, "reader");
    docB = await fixture.privateDocument(tenantB);
  });

  it("denies cross-tenant read through public API", async () => {
    const response = await api.as(readerA).getDocument(docB.id);
    expect([403, 404]).toContain(response.status);
    expect(JSON.stringify(response.body)).not.toContain(docB.secretMarker);
  });

  it("denies direct update without resource permission", async () => {
    const before = await fixture.documentVersion(docB.id);
    const result = await api.as(readerA).updateDocument(docB.id, {
      title: "Changed",
      tenantId: tenantA.id,
      ownerId: readerA.id
    });
    expect([403, 404]).toContain(result.status);
    expect(await fixture.documentVersion(docB.id)).toBe(before);
  });

  it("does not allow if policy engine is unavailable", async () => {
    await fixture.policyServiceUnavailable();
    const response = await api.as(readerA).exportSensitiveData();
    expect(response.status).not.toBe(200);
    expect(await fixture.countNewExportJobs()).toBe(0);
  });
});
```

Đây là **mã giả minh họa**, không chạy độc lập. Trong hệ thống thực, phải xác định mã HTTP/contract phù hợp, kiểm tra response và side effect tại nguồn, và reset fixture đáng tin. Đối với lỗi policy, có thể trả 503 thay vì 403 tùy nguyên nhân; điều bắt buộc là **không phát sinh tác động nhạy cảm khi thiếu quyết định quyền cần thiết**.

### 14.4. Chứng minh không lộ bí mật trong telemetry

Khi refactor logger/tracer, dùng **giá trị kiểm thử giả** (marker giống credential/PII) ở header, query, body, exception, message và DB parameter; kiểm tra các sink như stdout, collector, dashboard và alert. Không dùng token hoặc dữ liệu khách hàng thật làm fixture.

## 15. Review refactor với hỗn hợp phiên bản và migration

Ngay cả khi refactor chưa đổi API, rollout theo giai đoạn có thể tạo **mixed-version window**. Khi đó:

- Instance cũ và mới có dùng cùng policy/schema không?
- Cache key hoặc dữ liệu serialize của bản mới có được đọc sai bởi bản cũ không?
- Job đã nhận ở phiên bản cũ có thể được xử lý bởi worker mới không?
- DB migration có tương thích trước/sau hay khóa đường rollback không?
- Một instance đã yêu cầu MFA mới có thể bị bypass bằng request tới instance cũ không?
- Feature flag có bị client tự thay đổi qua header/query không?

### 15.1. Expand–Migrate–Contract có ràng buộc bảo mật

| Pha | Công việc | Security gate |
|---|---|---|
| **Expand** | Thêm schema/hợp đồng mới có tương thích | Không để dữ liệu thiếu context thành public/default allow |
| **Migrate** | Chuyển dữ liệu hoặc traffic theo lô | Nguồn authority rõ, tính toàn vẹn và scope không mất |
| **Enforce** | Bật đường thực thi mới đã kiểm thử | Mọi entrypoint còn hoạt động giữ invariant |
| **Contract** | Xóa code, API, role, cache/flag legacy | Không còn fallback yếu hoặc secret/quyền dư |

Rollback chỉ quay về **phiên bản đã giữ security floor**, không nhất thiết quay về mọi trạng thái trong quá khứ. Trạng thái thu hồi session, quyền, khóa và audit không được tự động bị phục hồi thành bản cũ chỉ vì rollback code.

## 16. Review tác động vận hành và tính sẵn sàng

Refactor có thể an toàn về quyền nhưng gây suy giảm availability, từ đó thúc đẩy operator tắt kiểm soát. Cần đánh giá:

- Thay đổi số lần gọi PDP/IdP, latency và timeout ở luồng quan trọng.
- Tăng pool connection, số truy vấn DB, số event và cardinality metric.
- Nhu cầu CPU/memory của validator, parser, token verifier hoặc mã hóa.
- Retry storm, queue growth, deadline propagation và circuit breaker behavior.
- Cơ chế cache/policy fallback khi dependency lỗi; tác động đến luồng rủi ro cao và thấp.
- Khả năng backpressure/rate limit ở entrypoint mới hoặc worker mới.
- Đường khôi phục nếu service dùng cho authz hoặc audit không hoạt động.

**Không chọn “bỏ authorization để giảm latency” làm giải pháp hiệu năng.** Có thể tối ưu cách truy vấn policy, caching có freshness, gom request hoặc giảm số dependency, nhưng phải giữ ràng buộc quyền. Một cache stale không được mặc định là Permit cho thao tác nhạy cảm.

## 17. Quy trình review security impact trong pull request

Một quy trình thực tế có thể áp dụng theo bảy bước:

1. **Mô tả thay đổi:** phần code/module/service nào được refactor; lý do, behavior được dự kiến giữ.
2. **Tạo impact map:** entrypoint, principal, permission, resource, transaction, queue, cache, logging, config/dependency, vùng triển khai.
3. **Chốt invariants:** điều kiện không thể phá và behavioral changes có chủ đích cần công bố.
4. **Triage mức rủi ro:** high-risk diffs cần reviewer bảo mật/chủ sở hữu control và test sâu.
5. **Thu bằng chứng:** static analysis, test positive/negative, fuzz/property, integration, fault/concurrency, contract/differential.
6. **Đánh giá rollout và rollback:** mixed version, canary security metrics, khả năng dừng chức năng, bảo toàn revoke/audit.
7. **Ghi nhận quyết định:** pass/block/exception có owner, phạm vi, thời hạn và kế hoạch sửa.

### 17.1. Mẫu checklist security review trong PR

```yaml
# Ví dụ mô tả review cho một pull request; không phải file cấu hình thực.
change:
  kind: "refactor"
  scope:
    - "document repository"
    - "permission middleware"
  intended_behavior_change: false
  owner: "document-team"
security_review:
  affected_boundaries:
    - "api-to-service"
    - "service-to-database"
  invariants:
    - "no cross-tenant read or write"
    - "deny if authorization cannot be verified"
    - "sensitive mutations retain audit evidence"
  evidence:
    - "positive and negative multi-tenant API tests"
    - "direct service entrypoint tests"
    - "rollback and policy timeout tests"
  rollout:
    - "canary with tenant-isolation guardrails"
    - "rollback only to security-patched version"
  decision: "requires_security_reviewer"
```

Không dùng tài liệu review như lá chắn thay cho thực thi: nếu test cross-tenant fail thì PR phải được xử lý, không chỉ đánh dấu “đã review” để cho qua.

### 17.2. Code review nên chú ý điều gì?

Khi đọc diff, tìm:

- Hàm security guard bị xóa, đổi vị trí hoặc trở thành tùy chọn.
- Thay condition từ `&&` sang `||` hoặc đảo nghĩa `Deny/Permit`.
- Catch rộng, default value nguy hiểm, thay 403/401 thành 200.
- Query thiếu `tenant_id`, `owner_id`, state/version predicate.
- Các endpoint/worker mới gọi repository trực tiếp không qua PEP.
- DTO từ client được spread/merge nguyên vào entity.
- Secret/credential xuất hiện trong log hoặc message payload.
- Thay IAM role/service account, flag, cấu hình proxy, deployment image.
- Thay token verifier, trust set, crypto params hoặc certificate validation.
- Bỏ test âm tính hoặc “sửa test” bằng cách chấp nhận Permit rộng hơn.

Không kết luận từ một dòng diff đơn lẻ mà bỏ ngữ cảnh: ví dụ việc chuyển guard sang service có thể hợp lý, nhưng phải chứng minh **mọi entrypoint mới và cũ đều đi qua guard đó**.

## 18. Tình huống thực hành: refactor đường xuất dữ liệu đa tenant

**Bối cảnh:** nền tảng SaaS có hai tenant `alpha` và `beta`. API cũ cho phép người dùng có quyền `reports.export` tạo báo cáo thuộc tenant của mình. Để tăng hiệu năng, nhóm phát triển chuyển export đồng bộ thành job queue, gom kiểm tra quyền ở Gateway và dùng một cache report kết quả.

Nhóm phát triển nói: “Không đổi nghiệp vụ, chỉ tách code và làm nhanh hơn.”

### 18.1. Thiết kế trước và sau refactor

**Trước:**

```text
POST /reports/export
  -> API authn
  -> Domain authz(user, tenant, dataset)
  -> Query DB scoped by tenant
  -> Generate file + audit
```

**Sau (đề xuất ban đầu):**

```text
POST /reports/export
  -> Gateway checks token and role
  -> Queue message { userId, tenantId, datasetId }
  -> Worker loads dataset by id
  -> Cache key = "report:" + datasetId
  -> Generate file in shared bucket
```

Có ít nhất sáu vấn đề cần review:

1. Gateway kiểm tra role nhưng có thể **không kiểm tra quyền trên dataset cụ thể**.
2. `tenantId`/`userId` trong message có thể được copy từ body nếu service không thiết kế nguồn tin cậy.
3. Worker đọc dataset theo ID mà không kiểm tra tenant, và có DB credential rộng.
4. Cache key không tách tenant/authorization scope, có nguy cơ tái sử dụng kết quả sai.
5. File ở shared bucket có thể được phát qua signed URL không ràng buộc quyền và TTL phù hợp.
6. Quyền có thể bị thu hồi trong lúc job chờ; hợp đồng trước/sau refactor chưa xác định có được tiếp tục export hay không.

### 18.2. Kiến trúc an toàn hơn

```mermaid
flowchart TD
    U["User"] --> G["Gateway / Authn"]
    G --> API["Export API / domain PEP"]
    API --> AUTH["PDP: principal + dataset + tenant"]
    AUTH --> API
    API --> JOB[("Durable scoped job + audit outbox")]
    JOB --> MQ["Authenticated queue"]
    MQ --> W["Worker identity + job verification"]
    W --> AUTH
    W --> DB[("Tenant-scoped data store")]
    W --> ST[("Private artifact storage")]
    W --> AUD[("Outcome audit")]
    ST --> DL["Authorized download gateway"]
```

Các nguyên tắc:

- API xác thực principal, resolve dataset có tenant từ nguồn đáng tin và authorize theo resource.
- Job record lưu phạm vi đã được kiểm tra, hạn xử lý, điều kiện thu hồi và tham chiếu lệnh; không chứa raw user token.
- Worker có workload identity, xác minh nguồn job và enforce phạm vi/điều kiện quyền cần thiết.
- Mọi query và storage policy có tenant/scope; file riêng tư, link tải có TTL và reauthorization theo chính sách.
- Cache key và giá trị được thiết kế không trả report giữa tenant hoặc principal trái quyền.
- Retry/idempotency và audit phân biệt `job.accepted`, `job.completed`, `job.failed` và download.
- Các luồng lỗi deny hoặc hủy job an toàn, không tự export dữ liệu khi PDP không khả dụng.

### 18.3. Những test cần viết trước khi merge

| Test | Kịch bản | Kỳ vọng |
|---|---|---|
| Positive | User alpha có `reports.export` cho dataset alpha | Job và file hợp lệ được tạo |
| No permission | User alpha thiếu quyền export | Không có job/file |
| Cross tenant | User alpha yêu cầu dataset beta qua API | Bị từ chối, không lộ dữ liệu beta |
| Forged message | Message tự khai `tenant=beta` | Worker từ chối nếu không gắn job tin cậy |
| Direct worker | Internal caller thử bỏ qua Gateway | Không bypass scope/policy |
| Cache collision | Dataset ID/khóa tương đồng giữa hai tenant | Không trả dữ liệu chéo tenant |
| Revoke during queue | Quyền bị gỡ trước lúc worker chạy | Xử lý theo chính sách đã định, không cấp phép sai |
| PDP timeout | Worker không xác minh được quyền bắt buộc | Không phát artifact nhạy cảm |
| Retry | Broker giao message hai lần | Không tạo nhiều hiệu ứng không được phép |
| DB rollback | Job insert thất bại cùng outbox | Không có trạng thái “accepted” giả |
| Storage policy | File được tạo ở bucket/path riêng | Không truy cập trực tiếp không được phép |
| Download | User khác đoán object key/signed URL | Không đọc được ngoài quyền/TTL được phê duyệt |
| Telemetry | Lỗi worker chứa marker token giả | Không phát secret qua log/trace |
| Legacy path | API export phiên bản cũ còn hoạt động | Cùng security floor, không bypass |

### 18.4. Quyết định review

Refactor **không được chấp nhận chỉ vì chức năng xuất báo cáo cho alpha hoạt động**. Phải sửa đường phân quyền resource, worker authority, cache scope và storage policy, có test âm tính và phương án rollback an toàn. Khi đã đạt điều kiện, có thể rollout một cohort nhỏ, theo dõi deny/permit mismatch, audit gap, export bất thường và error budget.

## 19. Test matrix tổng quát cho security-impact review

| Vùng | Tình huống kiểm thử | Kỳ vọng |
|---|---|---|
| Authn | Thiếu credential hoặc token giả | Bị từ chối |
| Authn | Token ký hợp lệ nhưng sai audience/issuer | Bị từ chối |
| Authn | Token hết hạn hoặc đã bị thu hồi | Không được cấp quyền theo chính sách |
| MFA | Thiếu step-up cho action nhạy cảm | Không commit action |
| Authz | Role hợp lệ nhưng resource ngoài phạm vi | Bị từ chối |
| Tenant | Đọc/sửa object tenant khác qua API v1/v2 | Không lộ hoặc đổi dữ liệu |
| Delegation | Header giả `X-User-Id`/`X-Tenant-Id` | Không thay principal đã xác thực |
| Input | `role=admin`, `isAdmin=true` trong DTO hồ sơ | Không mass assign |
| Input | JSON malformed, duplicate field, URL encoding | Không bypass validation/route |
| Output | Serializer trả field nội bộ | Sensitive field không xuất hiện |
| Query | Join/list/search thiếu predicate | Không trả dữ liệu trái quyền |
| Cache | Tenant scope khác nhau hoặc role revoked | Không tái sử dụng Permit/data sai |
| Concurrency | Hai approval trên cùng resource version | Không commit transition trái phép |
| Transaction | DB rollback sau Permit | Không có audit “committed” giả |
| Idempotency | Client retry request sau timeout | Không nhân đôi side effect |
| Queue | Message replay/forged origin | Không tạo side effect mới trái policy |
| Dependency | IdP/PDP timeout | Fail safe theo action |
| Audit | High-risk change commit | Có event bền vững, đầy đủ attribution |
| Observability | Request chứa token/PII marker | Không rò vào log/trace/alert |
| Middleware | Endpoint trực tiếp/legacy/khác method | Bắt buộc guard ở mọi entrypoint |
| Config | Feature flag bị sai hoặc không tìm thấy | Không bypass security invariant |
| Infra | Service account mới có quyền rộng | Policy-as-code/RBAC test phát hiện |
| Mixed version | Node cũ và mới cùng xử lý | Security floor đồng nhất |
| Rollback | Phiên/quyền/key đã thu hồi trước rollback | Không sống lại |
| Availability | Quá tải sau refactor | Không tự bỏ guard để khôi phục throughput |
| Happy path | User có quyền đúng resource | Hoàn thành được hành động hợp lệ |

**Mỗi test cần một nguồn oracle đúng**: trạng thái DB, policy decision, audit/outbox, file/storage, token verifier hoặc end-to-end response. Không coi `HTTP 403` là PASS nếu dữ liệu đã bị ghi trước khi trả lỗi.

## 20. Tiêu chí Go/No-Go và rollout

### 20.1. Điều kiện có thể merge

Một PR refactor tác động tới bảo mật nên đáp ứng:

1. Danh mục **security invariants** và thay đổi ngoài ý muốn đã được xử lý.
2. Đường dữ liệu, principal và điểm thực thi authorization đã được review.
3. Test positive/negative tương ứng với rủi ro đã đạt; không xóa test âm tính để “làm xanh CI”.
4. Không mở rộng IAM/secret/network hoặc logging ngoài phạm vi dự kiến.
5. Có kế hoạch compatibility, canary, audit và rollback/roll forward khi cần.
6. Chủ sở hữu control/security review đã đánh giá các khác biệt còn lại và ghi rõ quyết định.

### 20.2. No-Go cần ưu tiên

- Có bypass authorization hoặc dữ liệu chéo tenant.
- Có khả năng thực thi side effect khi quyết định quyền chưa hợp lệ.
- Có token/secret bị ghi ra log, gửi sang vendor hay trả về response.
- Có đường runtime mới với quyền quá rộng và chưa có biện pháp kiểm soát phù hợp.
- Không xác định được hành vi khi policy/identity system lỗi cho action nhạy cảm.
- Không thể rollback mà vẫn giữ security invariant, hoặc chưa có kế hoạch cô lập chức năng rủi ro.
- Một thay đổi nhạy cảm commit nhưng cơ chế audit bắt buộc có thể mất dấu không phát hiện.

Không áp dụng điểm số test tổng hợp như `98% PASS` để cho qua một test trọng yếu về tenant isolation đang thất bại.

### 20.3. Quan sát sau phát hành

| Tín hiệu | Điều cần theo dõi |
|---|---|
| Authn/Authz | 401/403, token failure, policy diff và deny/permit bất thường |
| Data security | Export/delete/privileged action theo scope, tenant leak indicators |
| Audit | Missing event, outbox lag, commit/outcome mismatch |
| Runtime | Latency, error, retries, timeout, queue depth, saturation |
| Revoke/cache | Độ trễ thu hồi role/session, stale Permit và cache anomalies |
| Legacy | Traffic còn đi qua code/API cũ, fallback đã hết hạn |
| Delivery | Canary cohort, config drift và tỷ lệ rollback |

Canary và kill switch phải **dừng đường gây nguy cơ** chứ không mở rộng quyền. Nếu phát hiện lỗi nghiêm trọng, có thể tạm vô hiệu hóa tác vụ nhạy cảm, rollback về phiên bản đã vá hoặc roll forward; không triển khai lại bản đã biết thiếu guard.

## 21. Checklist review trước khi phát hành

- [ ] Đã ghi rõ mục đích refactor và thay đổi behavior có chủ đích, không dùng nhãn `refactor-only` để che thay đổi security policy.
- [ ] Đã liệt kê security invariants liên quan và chủ sở hữu của từng control.
- [ ] Có impact map cho API/router, identity, authorization, data, cache, queue, audit và infrastructure.
- [ ] Đã xác minh cả đường client/gateway và internal/worker/legacy/maintenance.
- [ ] Principal, tenant, role và delegation đến từ nguồn tin cậy; không dùng header/body tự khai làm authority.
- [ ] Mọi action nhạy cảm có authorization theo resource, tenant, state và ngữ cảnh ở điểm thực thi.
- [ ] Không có query/filter/cache key gây đọc chéo tenant hoặc dùng data/Permit stale trái policy.
- [ ] Validation, serializer và ORM không tạo mass assignment hoặc trả field nhạy cảm mới.
- [ ] Thứ tự middleware/route matching, CSRF, token validation và response filtering vẫn đúng.
- [ ] DB transition, lock/version/transaction, idempotency và retry không tạo race hoặc side effect trùng.
- [ ] Worker và queue có identity, scope, provenance, quota và guard khi quyền bị thu hồi.
- [ ] PDP/IdP lỗi, cache miss và timeout không trở thành Permit mặc định.
- [ ] Secret, cookie, access/refresh token, private key và dữ liệu nhạy cảm không bị ghi vào telemetry.
- [ ] Audit bắt buộc phản ánh Deny/commit/outcome đúng; không mất bằng chứng khi tách transaction.
- [ ] Dependency/framework/SDK và CI/CD/IAM mới được đánh giá mặc định và quyền thực tế.
- [ ] Đã chạy test positive, negative, differential có oracle độc lập, fault và concurrency theo rủi ro.
- [ ] Đã kiểm thử mixed-version, schema/contract compatibility, migration và rollback an toàn.
- [ ] Rollback không phục hồi phiên/quyền/khóa đã thu hồi và không bật lại endpoint yếu.
- [ ] Có security metrics/alert, canary gates, owner, Go/No-Go và khả năng cô lập chức năng khi lỗi.
- [ ] Các ngoại lệ còn lại có phạm vi, người chịu trách nhiệm, thời hạn và biện pháp bù đắp.

## 22. Câu hỏi tự đánh giá

1. Vì sao một refactor vẫn có thể gây IDOR/BOLA dù toàn bộ test cho user hợp lệ đều PASS?
2. Khi chuyển authorization từ controller lên Gateway, những entrypoint nào dễ bị bỏ sót và phải kiểm chứng thế nào?
3. Vì sao một differential test trước–sau có thể duy trì lỗ hổng hiện có?
4. Một cache Permit mới nên gắn với những tham số và cơ chế freshness nào khi quyền có thể bị thu hồi?
5. Khi chuyển export sang async worker, “request accepted” và “data delivered” khác nhau ra sao về audit và quyền?
6. Những điều kiện nào bắt buộc phải nằm trong transaction hoặc update có version khi refactor state transition?
7. Một catch chung trả true khi PDP timeout có vi phạm nguyên tắc nào?
8. Nếu đổi framework làm serializer trả thêm thuộc tính nội bộ, cần kiểm thử loại nào ngoài so sánh status code?
9. Vì sao rollback code không đồng nghĩa rollback trạng thái session/quyền/khóa?
10. Một thay đổi chỉ một dòng trong route annotation có thể cần review bảo mật sâu hơn refactor 500 dòng vì sao?

## Ghi nhớ

**Review security impact của refactor** không chỉ là xác nhận code mới dễ đọc và chức năng cũ vẫn chạy. Đây là quá trình **chứng minh các bất biến bảo mật còn đúng khi cấu trúc, luồng dữ liệu, quyền và điều kiện lỗi thay đổi**. Hãy bắt đầu từ tài sản và trust boundary, review mọi đường thực thi, kiểm tra positive lẫn negative cases, xét concurrency và mixed-version, đồng thời chuẩn bị rollout/rollback không mở lại lỗ hổng. **Một refactor tốt giúp hệ thống dễ tiến hóa hơn mà không biến tính linh hoạt thành đường bỏ qua đặc quyền tối thiểu, mặc định an toàn và phòng vệ chiều sâu.**
