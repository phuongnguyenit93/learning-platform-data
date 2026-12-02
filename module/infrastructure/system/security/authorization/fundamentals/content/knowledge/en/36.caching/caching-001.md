# Authorization decision cache: Bộ nhớ đệm quyết định phân quyền

Trong một ứng dụng có nhiều API, mỗi request có thể cần trả lời câu hỏi: **chủ thể này có được thực hiện hành động này trên tài nguyên này, trong ngữ cảnh hiện tại hay không?** Nếu quyết định dựa vào nhiều bảng vai trò, quyền theo đối tượng, quan hệ tenant và chính sách ABAC, việc tính toán lặp lại có thể tạo độ trễ và tải lớn. **Authorization decision cache** lưu tạm một kết quả đánh giá phân quyền để dùng lại trong những điều kiện tương đương.

Bài thuộc chương **Caching** của `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Trong phạm vi module phân quyền theo **chủ thể – hành động – tài nguyên – ngữ cảnh**, nội dung kết nối RBAC, ABAC, quyền cấp đối tượng/tenant, thực thi phía server, quản lý policy, audit và kiểm thử lỗ hổng truy cập.

Điểm cốt lõi: kết quả `allow` chỉ có thể được tái sử dụng khi **toàn bộ dữ kiện có thể làm đổi quyết định vẫn còn đúng**. Cache giúp tăng tốc một phép kiểm tra; nó không thay thế nguồn sự thật về quyền và không tự làm quyền có hiệu lực.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt cache quyết định phân quyền với cache session xác thực, quyền hiệu lực và dữ liệu tài nguyên.
2. Xác định đầy đủ các yếu tố tạo nên một cache key an toàn cho RBAC, ABAC, quyền theo đối tượng và hệ thống đa tenant.
3. Chọn khi nào được cache, thời hạn TTL và chiến lược invalidation theo yêu cầu nhất quán của hệ thống.
4. Thiết kế luồng kiểm tra ở server có khả năng xử lý cache miss, thay đổi quyền, lỗi cache và yêu cầu có độ nhạy cao.
5. Kiểm thử các lỗi phổ biến như truy cập chéo tenant, BOLA/IDOR, quyền đã thu hồi nhưng cache vẫn cho phép và cache poisoning.

## 1. Cache quyết định gì và ở đâu?

Hàm phân quyền có dạng khái niệm:

```text
authorize(subject, action, resource, context, policyState)
  -> ALLOW | DENY
```

Ví dụ:

```text
subject    = user:u_42 (tenant=t_alpha)
action     = document:update
resource   = document:doc_17 (tenant=t_alpha, owner=u_42)
context    = MFA đã xác minh, giờ làm việc, trạng thái tài liệu=draft
policy     = phiên bản v12
decision   = ALLOW
```

Nếu người dùng `u_42` gửi request thứ hai với cùng điều kiện, có thể cân nhắc sử dụng lại `ALLOW`. Nhưng nếu tài liệu chuyển sang `locked`, tài khoản bị thu hồi vai trò hoặc thời gian chuyển ra ngoài giờ làm việc, kết quả cũ có thể sai.

| Loại cache | Dữ liệu được lưu | Câu hỏi cần chú ý |
| --- | --- | --- |
| Cache xác thực/session | Danh tính hoặc phiên đăng nhập đã được xác minh | Phiên còn hợp lệ không? Token có bị thu hồi không? |
| Cache role/membership | Danh sách vai trò, nhóm, quyền gắn với chủ thể | Quan hệ thành viên hoặc phạm vi quyền đã thay đổi chưa? |
| Cache dữ liệu tài nguyên | Chủ sở hữu, tenant, trạng thái, quan hệ cha-con | Metadata ảnh hưởng policy đã thay đổi chưa? |
| **Cache quyết định phân quyền** | Kết quả `allow/deny` cho một bộ đầu vào | **Tất cả dữ kiện đã dùng để quyết định còn tương đương không?** |

Không nên suy ra rằng **đã xác thực** đồng nghĩa với **được phép**. Cache của `GET /documents/doc_17` cũng không tự chứng minh người đang gọi API được xem nội dung: server vẫn phải thực thi chính sách phân quyền.

### 1.1. Các lớp cache thường gặp

- **Trong một request (request-scoped memoization):** dùng lại quyết định khi cùng thao tác bị kiểm tra nhiều lần trong quá trình xử lý một request. Phạm vi sống ngắn, dễ kiểm soát; vẫn phải bảo đảm dữ kiện không bị thay đổi giữa các lần dùng.
- **Trong một tiến trình (in-memory cache):** tiết kiệm round-trip nhưng mỗi instance có cache riêng. Khi thay đổi quyền, việc vô hiệu hóa trên mọi instance là một bài toán phân tán.
- **Cache chia sẻ (Redis hoặc hệ thống tương đương):** nhiều instance dùng chung, thuận lợi cho TTL và điều phối invalidation; vẫn phải xử lý lỗi mạng, điều kiện tranh chấp và chính sách nhất quán.
- **Cache tại gateway/edge:** chỉ phù hợp khi gateway có đủ thông tin tin cậy và cùng policy với server. Không dùng cache phản hồi HTTP công khai để lưu quyết định cá nhân hóa nếu không kiểm soát khóa, header và phạm vi người dùng.

Một luồng chuẩn:

```mermaid
flowchart TD
    A[Request đến server] --> B[Xác thực phiên và xác định tenant tin cậy]
    B --> C[Nạp dữ kiện phân quyền, phiên bản liên quan]
    C --> D{Đầu vào an toàn để cache?}
    D -- Không --> E[Policy engine đánh giá trực tiếp]
    D -- Có --> F[Tạo cache key đầy đủ]
    F --> G{Cache hit còn hợp lệ?}
    G -- Có --> H[Áp dụng quyết định đã lưu]
    G -- Không --> E
    E --> I[Áp dụng quyết định]
    I --> J{Kết quả đủ điều kiện lưu?}
    J -- Có --> K[Lưu ngắn hạn với TTL phù hợp]
    J -- Không --> L[Không cache]
```

## 2. Thế nào là một quyết định có thể dùng lại?

Kết quả không chỉ phụ thuộc vào role của user. Có thể xem decision như:

```text
D = f(principal, action, resource, tenant, scope,
      memberships, roleBindings, resourceAttributes,
      environment, policyVersion, authenticationContext)
```

Để cache hit chính xác, mọi thành phần mà `f` thực sự dùng phải **không đổi về ý nghĩa**. Điều này có hai chiều:

- **Không được dùng nhầm cho đối tượng khác:** `allow` của `u_42` không được cấp cho `u_43`; quyền tại `t_alpha` không được dùng ở `t_beta`.
- **Không được dùng sau khi dữ kiện phụ thuộc đổi:** khi role bị thu hồi, chủ sở hữu tài liệu đổi, chính sách cập nhật hoặc điều kiện ABAC hết hiệu lực, quyết định cũ phải được đánh giá lại theo yêu cầu nhất quán.

Ví dụ `project_editor` được phép `document:update` **chỉ khi** tài liệu nằm trong dự án mà người đó được cấp role và `status=draft`. Cache theo cặp `(userId, action)` sẽ cho phép sửa mọi tài liệu, vì nó bỏ qua `projectId`, `documentId` và `status`. Cache theo `(userId, roleId)` còn thiếu cả hành động.

### 2.1. Chọn trường cho cache key

| Nhóm | Trường cần phân biệt trong khóa hoặc điều kiện cache | Lỗi nếu bỏ qua |
| --- | --- | --- |
| Chủ thể | `principalId`, loại principal, tenant, thông tin ủy quyền nếu có | Quyền user/service này dùng cho user/service khác |
| Hành động | `action` đã chuẩn hóa (ví dụ `document:read`, `document:update`) | Quyền đọc bị dùng cho quyền sửa/xóa |
| Tài nguyên | Loại tài nguyên, ID định danh nội bộ, tenant, scope/hierarchy liên quan | BOLA/IDOR: quyền của đối tượng A dùng cho B |
| Chính sách | Phiên bản hoặc revision tương ứng của policy/role definition | Cho phép theo policy cũ sau khi policy đổi |
| Gán quyền | Revision đáng tin cậy của role membership, group hoặc ACL | Thu hồi quyền nhưng cache vẫn còn `ALLOW` |
| Thuộc tính tài nguyên | Revision của owner, status, classification, project membership... | Tài liệu bị khóa/đổi chủ nhưng vẫn cho sửa |
| Ngữ cảnh động | MFA, network zone, device trust, thời gian, trạng thái phiên... nếu ảnh hưởng policy | Cache được tái dùng khi điều kiện ABAC không còn thỏa |

**Không phải mọi chính sách đều có thể cache** bằng một khóa cố định. Chỉ cần thiếu một dependency quan trọng là nên đánh giá trực tiếp.

Một khóa *không an toàn*:

```text
authz:user:u_42:document:update  # Thiếu tenant và resource
```

Ví dụ cấu trúc key tốt hơn cho một chính sách dùng role, tenant và phiên bản trạng thái tài nguyên:

```json
{
  "schema": 3,
  "tenantId": "t_alpha",
  "principalType": "user",
  "principalId": "u_42",
  "action": "document:update",
  "resourceType": "document",
  "resourceId": "doc_17",
  "scopeId": "project_9",
  "principalAuthorizationRevision": 81,
  "resourceAuthorizationRevision": 24,
  "policyRevision": "v12",
  "authContext": { "assurance": "mfa_verified" }
}
```

Trong thực tế, chuẩn hóa cấu trúc (thứ tự field ổn định) rồi băm key, chẳng hạn `authz:v3:<sha256(canonical-json)>`, để giới hạn độ dài và tránh phơi ID trong tên key. Hash chỉ giúp định danh/giấu bớt dữ liệu trên khóa; **không thay thế phân quyền đọc/ghi cache**. Không đưa trực tiếp password, access token, JWT, session cookie hoặc dữ liệu bí mật vào key.

Nếu policy dựa vào khu vực mạng, thời gian, mức độ rủi ro, nhãn dữ liệu hay số lần truy cập, phải đưa điều kiện đó vào key hoặc **không cache**. Với `time < 18:00`, việc chỉ ghi `hour=17` vẫn có thể sai ngay khi đồng hồ chuyển sang 18:00; TTL phải kết thúc trước ranh giới thời gian theo chính sách.

### 2.2. Quyết định phức tạp hơn `true/false`

Policy engine có thể trả về:

```json
{
  "effect": "allow",
  "reason": "project_editor_can_update_draft",
  "policyRevision": "v12",
  "obligations": [],
  "validUntil": "2026-11-28T11:00:00Z",
  "cacheable": true
}
```

`obligations` là những việc phải thực hiện kèm quyết định: yêu cầu xác thực mạnh thêm, che một số trường, giới hạn xuất dữ liệu, ghi nhận phê duyệt, v.v. Nếu ứng dụng chỉ cache `allow=true` và bỏ qua obligations, nó có thể vô hiệu hóa chính sách. Cách bảo thủ là **không cache quyết định có obligations hoặc phụ thuộc tác dụng phụ**, trừ khi cơ chế cache lưu và thực hiện chính xác toàn bộ nghĩa vụ mỗi lần dùng.

## 3. TTL, phiên bản và cơ chế vô hiệu hóa cache

**TTL (time to live)** là thời gian tối đa một entry được giữ, không phải cam kết rằng decision vẫn đúng cho đến cuối TTL. Nếu policy yêu cầu thu hồi quyền có hiệu lực tức thì, TTL vài giây vẫn có thể gây vi phạm.

### 3.1. Những sự kiện phải xem xét invalidation

- Cấp, thu hồi hoặc sửa **role assignment** của user, nhóm hoặc service account.
- Thay đổi **định nghĩa role**, quyền trong role, chính sách RBAC/ABAC hoặc ràng buộc ủy quyền.
- Chuyển user giữa tenant, thay đổi membership/group hoặc vô hiệu hóa tài khoản/phiên.
- Đổi tenant/scope, owner, classification, trạng thái tài nguyên, quan hệ dự án/đối tượng cha.
- Thay đổi ngữ cảnh mà policy dùng: thời hạn MFA, mức độ tin cậy thiết bị, vùng mạng, thời điểm bắt đầu/kết thúc quyền tạm thời.

Trong thiết kế dùng **revision**, mỗi thay đổi ảnh hưởng quyền làm tăng số phiên bản tương ứng. Cache key có revision cũ sẽ không còn match với request sử dụng revision mới. Có thể kết hợp xóa key cũ để giải phóng bộ nhớ và TTL để dọn rác.

**Điều kiện quan trọng:** revision phải được lấy từ nguồn đáng tin cậy, đủ mức nhất quán so với thao tác thay đổi quyền. Nếu instance đọc revision cũ từ replica trễ đồng bộ hoặc nhận sự kiện invalidation muộn, hệ thống vẫn có thể gặp stale `ALLOW`. Chỉ dùng revision trong key **không tự bảo đảm** thu hồi tức thì.

### 3.2. Các chiến lược thường dùng

| Chiến lược | Cách hoạt động | Giới hạn |
| --- | --- | --- |
| TTL ngắn | Entry tự hết hạn sau thời gian định trước | Trong TTL vẫn có cửa sổ cho phép sai khi quyền đổi |
| Evict theo sự kiện | Role/ACL/policy đổi thì phát event xóa key liên quan | Event trễ, mất, xử lý sai thứ tự; khó biết đủ các key phụ thuộc |
| Versioned key | Dùng revision của principal, resource và policy trong key | Mỗi lần kiểm tra phải có revision tin cậy, đủ mới |
| Không cache thao tác nhạy cảm | Luôn hỏi nguồn quyền khi cấp role, xóa hàng loạt, truy cập dữ liệu quan trọng | Độ trễ tăng, nhưng giảm nguy cơ stale `ALLOW` |
| Request-scoped memoization | Chỉ lưu trong request hiện tại | Không giảm chi phí giữa nhiều request |

Trong hệ thống thông thường, có thể phối hợp **TTL ngắn + invalidation + revision**. Trong hệ thống yêu cầu **thu hồi ngay lập tức**, đường ra quyết định cần đọc trạng thái quyền đủ nhất quán ở thời điểm request, hoặc dùng một cơ chế xác minh revision đáng tin cậy trên mọi cache hit. Không thể hứa mức nhất quán mạnh chỉ bằng pub/sub hay TTL.

**Ví dụ cửa sổ rủi ro:** API cache `ALLOW` trong 60 giây lúc 10:00:00. Admin thu hồi role lúc 10:00:10. Nếu không có invalidation đáng tin cậy, user có thể tiếp tục truy cập đến gần 10:01:00. Với dữ liệu nhạy cảm, đây có thể là hành vi không chấp nhận được.

### 3.3. Khi nào không nên cache?

Hãy tính trực tiếp nếu quyết định phụ thuộc vào dữ liệu biến động liên tục như số dư, hạn mức, quota, tình trạng khóa đối tượng, phê duyệt dùng một lần, độ tin cậy thiết bị thời gian thực hoặc điều kiện rủi ro thay đổi nhanh. Tương tự, ưu tiên kiểm tra trực tiếp cho các hành động đặc quyền: `role_assignment.grant`, `role_assignment.revoke`, thay đổi policy, đổi quyền quản trị tenant, xuất dữ liệu nhạy cảm và thao tác có hậu quả lớn.

Các kết quả `DENY` cũng có thể bị stale: sau khi admin cấp role, user vẫn bị từ chối vì negative cache chưa hết hạn. Vì vậy, **cache cả allow lẫn deny đều cần xem xét invalidation**. Không cache lỗi kỹ thuật (timeout policy engine, DB unreachable) thành `DENY` mang vẻ như quyết định chính sách; trả lỗi hệ thống hoặc xử lý theo chính sách fail closed, đồng thời giám sát lỗi.

## 4. Luồng hiện thực ở server

Đoạn TypeScript sau là **mã minh họa** về việc kiểm tra quyền tại server. Các hàm nạp dữ liệu, policy và cache tùy thuộc stack thực tế:

```ts
type Effect = "allow" | "deny";
type Decision = {
  effect: Effect;
  cacheable: boolean;
  obligations: string[];
  validUntilMs: number;
};

async function authorize(
  authenticated: AuthenticatedContext,
  action: string,
  ref: ResourceRef
): Promise<Decision> {
  // Đã xác thực trước khi dùng cache; không tin tenant do client tự khai.
  const input = await loadTrustedAuthzInput(authenticated, action, ref);
  // Hàm trên xác minh resource/tenant/scope, lấy dữ liệu và các revision
  // đủ nhất quán theo yêu cầu của thao tác. Không trả dữ liệu tenant khác.

  if (input.requiresFreshDecision || !input.dependenciesKnown) {
    return policyEngine.evaluate(input);
  }

  const keyMaterial = {
    keySchema: 3,
    tenantId: input.tenantId,
    principalId: input.principalId,
    principalType: input.principalType,
    action: input.action,
    resourceType: input.resource.type,
    resourceId: input.resource.id,
    scope: input.resource.scope,
    principalAuthzRevision: input.principalAuthzRevision,
    resourceAuthzRevision: input.resourceAuthzRevision,
    policyRevision: input.policyRevision,
    decisionContext: input.relevantContext, // Đã chuẩn hóa, không có secret.
  };
  const key = "authz:v3:" + sha256(canonicalJson(keyMaterial));
  const now = Date.now();

  // Cache lỗi thì đánh giá trực tiếp; không tự động ALLOW.
  let hit: { decision: Decision; expiresAtMs: number } | null = null;
  try {
    hit = await cache.get(key);
  } catch (error) {
    metrics.increment("authz_cache_read_error");
  }
  if (hit && hit.expiresAtMs > now) {
    return hit.decision;
  }

  const decision = await policyEngine.evaluate(input);
  const maxTtlMs = 3_000; // Giá trị minh họa; cần chọn theo policy/rủi ro.
  const ttlMs = Math.min(maxTtlMs, decision.validUntilMs - Date.now());

  if (decision.cacheable && decision.obligations.length === 0 && ttlMs > 0) {
    try {
      await cache.set(
        key,
        { decision, expiresAtMs: Date.now() + ttlMs },
        { ttlMs }
      );
    } catch (error) {
      metrics.increment("authz_cache_write_error");
      // Policy engine đã đưa ra quyết định; bỏ qua lỗi cache.
    }
  }

  return decision;
}
```

Mã trên giả định `loadTrustedAuthzInput` đã giải quyết vấn đề then chốt: xác minh principal và resource cùng tenant, nạp đủ thuộc tính ABAC, lấy revision có mức nhất quán cần thiết. Nếu revision được lấy từ một snapshot không đồng bộ với dữ liệu mà policy engine đánh giá, khóa có thể đại diện cho **phiên bản sai**. Ở hệ thống yêu cầu mạnh, cần dùng snapshot/transaction hợp lệ hoặc bỏ qua cache cho thao tác đó.

Các quy tắc thực thi:

1. **Xác thực trên mỗi request** trước khi tra cache; không dùng cache để bỏ qua kiểm tra phiên hết hạn, token bị thu hồi hoặc tenant hiện tại.
2. **Xây dựng input tin cậy tại server**; không cho client cung cấp `policyRevision`, `isAdmin`, `resourceOwner` hay cache key đã ký sẵn như bằng chứng quyền.
3. **Cô lập tenant và resource** cả trong truy vấn metadata lẫn cache key; trước khi trả resource thật vẫn phải qua quyết định phân quyền.
4. **Có chính sách fallback:** cache không sẵn sàng thì đánh giá trực tiếp nếu nguồn quyền hoạt động; nếu không thể đưa ra quyết định đáng tin cậy thì từ chối hoặc trả lỗi theo chính sách, tuyệt đối không mặc định allow.
5. **Không bỏ sót nghĩa vụ của policy:** `allow` có điều kiện có thể cần kiểm tra MFA, giới hạn số lần hoặc lọc dữ liệu trong từng request.
6. **Giữ audit độc lập:** log/cache metrics nên ghi cache hit/miss cùng `request_id`; sự kiện quản trị cấp/thu hồi role phải được audit tại nguồn thay đổi, không bị bỏ qua do dùng cache.

### 4.1. Tính nhất quán khi thay đổi quyền

Giả sử người quản trị thu hồi `project_editor` của `u_42`:

```text
T0: authorize(u_42, update, doc_17) -> ALLOW (revision=81)
T1: Admin revoke role (commit; principalAuthzRevision tăng lên 82)
T2: authorize(u_42, update, doc_17)
    -> lấy revision 82 từ nguồn đủ mới
    -> cache key mới, miss
    -> policy đánh giá DENY
T3: worker xóa dần key revision 81 / TTL tự hết hạn
```

Nếu `T2` vẫn đọc revision 81, cache hit có thể gây truy cập sai. Với quyền nhạy cảm, yêu cầu kiểm tra revision phải được định nghĩa như một phần của cam kết nhất quán và đối chiếu trực tiếp với nguồn có thẩm quyền khi cần.

Đối với invalidation theo event, nên phát sau khi transaction thay đổi role/ACL/policy đã commit, ví dụ từ transactional outbox. Consumer xử lý lặp an toàn; nếu thứ tự không được bảo đảm, dùng revision tăng đơn điệu để tránh ghi đè phiên bản mới bằng thông tin cũ. Giám sát backlog, dead-letter và độ trễ phát sự kiện; mất tín hiệu invalidation là một vấn đề bảo mật, không chỉ là vấn đề hiệu năng.

### 4.2. Hiệu năng và độ tin cậy

Cache quyết định chỉ có ích khi lợi ích lớn hơn chi phí **nạp dependencies, xây key, đọc cache và duy trì nhất quán**. Nếu phải đọc tất cả role/ACL/resource từ DB mỗi lần để tính revision, đường cache có thể tốn gần bằng gọi policy engine. Khi đó cân nhắc:

- Cache role/membership hoặc metadata tài nguyên theo cơ chế phiên bản phù hợp.
- Gom nhiều kiểm tra quyền trong một lần truy vấn/batch evaluation.
- Sử dụng memoization trong request hoặc triển khai policy engine gần dữ liệu.
- Giới hạn TTL và kích thước cache, giảm cache stampede trên key nóng.
- Bỏ cache ở những endpoint dễ gây nhầm quyền hoặc có policy thay đổi quá nhanh.

Khi giới hạn dung lượng cache, eviction sớm chỉ gây thêm cache miss; **không được coi eviction là cơ chế bảo vệ quyền**. Kiểm soát truy cập kho cache, mã hóa đường truyền và tách namespace tenant/ứng dụng phù hợp.

## 5. Những lỗi bảo mật thường gặp

| Lỗi | Kịch bản | Cách phòng tránh |
| --- | --- | --- |
| Key thiếu tenant | User có cùng ID cục bộ ở hai tenant, decision dùng chung | Tenant tin cậy luôn thuộc key và dữ kiện kiểm tra |
| Key thiếu resource | User sửa được tài liệu A rồi sửa trái phép tài liệu B | Phân biệt tài nguyên, scope và quan hệ cấp đối tượng |
| Key thiếu action | `document:read` bị tái dùng cho `document:delete` | Action chuẩn hóa bắt buộc thuộc key |
| Cache role lâu sau revoke | Quyền đã thu hồi nhưng quyết định `allow` còn hiệu lực | Revision/invalidation, TTL theo rủi ro, đường kiểm tra nhất quán |
| Cache ABAC mà thiếu context | MFA hết hạn hoặc tài liệu chuyển trạng thái `locked` | Đưa dependency vào key/revision hoặc không cache |
| Cache kết quả lỗi | Timeout được hiểu nhầm thành chính sách `deny` hoặc `allow` | Phân biệt lỗi kỹ thuật, fail closed theo chính sách |
| Bỏ qua bước thực thi ở server | Giao diện ẩn nút nhưng API chấp nhận request | Server luôn kiểm tra quyền trước khi thực hiện hành động |
| Bỏ qua obligations | Policy yêu cầu bước xác minh bổ sung, cached `allow` bỏ qua | Không cache hoặc tái thực thi đúng toàn bộ obligations |
| Cache poisoning | Client kiểm soát role, tenant hoặc key trong đầu vào | Nạp thuộc tính và revision từ nguồn tin cậy, canonicalize key |

## 6. Kiểm thử authorization decision cache

Cần kiểm thử **kết quả quyền** cùng **trạng thái cache**, đặc biệt các chuyển đổi grant/revoke. Bảng gợi ý cho integration và security test:

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Cùng principal/action/resource/scope và policy không đổi | Lần thứ hai có thể cache hit và giữ đúng quyết định |
| Cùng principal nhưng khác resource | Không dùng nhầm `allow` của đối tượng thứ nhất |
| Khác tenant, cùng ID cục bộ | Không có cache hit chéo tenant hoặc truy vấn metadata chéo tenant |
| Role bị thu hồi | Request sau khi revoke có hiệu lực theo cam kết nhất quán phải `deny`, dù trước đó đã hit `allow` |
| Role vừa được cấp | Không bị giữ `deny` quá thời gian/điều kiện đã cam kết |
| Policy hoặc role definition thay đổi | Revision mới buộc đánh giá lại |
| Resource đổi owner/status/classification | Quyết định cũ không được tái dùng sai |
| MFA hết hạn hoặc session bị vô hiệu hóa | Cache không vượt qua kiểm tra xác thực và điều kiện ABAC |
| Thay đổi quyền đồng thời với cache hit/miss | Không làm lộ stale `allow` ngoài mức nhất quán đã thiết kế |
| Redis/cache mất kết nối | Nếu policy engine hoạt động, đánh giá trực tiếp; không mặc định `allow` |
| Event invalidation bị trễ, gửi lặp, sai thứ tự | Revision/TTL/fallback vẫn bảo vệ yêu cầu nhất quán |
| Policy trả `allow` kèm obligations | Mọi obligations vẫn được thực hiện hoặc quyết định không cache |

Trong test, dùng dữ liệu thực tế với user, tenant, resource và policy nhiều cấp; xác nhận cả response API lẫn tài nguyên có bị sửa/xem trái phép hay không. Không chỉ kiểm tra mock cache đã được gọi. Các biến thể tấn công quan trọng gồm **BOLA/IDOR**, bỏ qua ranh giới tenant, sửa action, cập nhật owner giữa hai request, thử tự cấp role và yêu cầu trực tiếp endpoint khi UI ẩn thao tác.

### 6.1. Theo dõi vận hành

Những số liệu nên có: `hit_rate`, `miss_rate`, độ trễ `authorize` (p50/p95/p99), số lần đánh giá policy, `cache_read_error`, `cache_write_error`, độ trễ invalidation và số lượng quyết định bị phát hiện stale khi đối chiếu mẫu. Có thể giám sát có chọn lọc bằng cách đánh giá lại quyết định trong chế độ quan sát để so sánh với cache, nhưng phải kiểm soát chi phí và dữ liệu log.

Để điều tra sự cố, nên liên kết `request_id`, `tenant_id`, `policyRevision` và nguồn quyết định (`cache_hit` hoặc `policy_evaluation`) vào log phù hợp. Tránh log raw token, thông tin bí mật và dữ liệu cá nhân không cần thiết. Khi phát hiện lỗi key hoặc invalidation, nên có khả năng vô hiệu hóa toàn bộ decision cache an toàn hoặc nâng phiên bản namespace theo phạm vi ảnh hưởng.

## 7. Bài tập thực hành

Giả sử ứng dụng SaaS có hai tenant `t_alpha`, `t_beta`. Trong `t_alpha`, `u_21` có role `project_editor` tại `p_5`; tài liệu `doc_A` thuộc `p_5` đang `draft`. `doc_B` thuộc `p_9` và `doc_C` thuộc `t_beta`.

Chính sách: `document:update` được `allow` khi user là editor của dự án chứa tài liệu, tài liệu đang `draft` và phiên xác thực còn hợp lệ.

Xem xét chuỗi sự kiện:

1. `u_21` sửa `doc_A` hai lần trong cùng trạng thái.
2. `u_21` thử sửa `doc_B`, rồi thử sửa `doc_C`.
3. Admin thu hồi `project_editor` của `u_21` tại `p_5`.
4. User tiếp tục sửa `doc_A`; sau đó admin cấp role lại nhưng `doc_A` đã chuyển `locked`.

Hãy xác định decision ở từng bước, đề xuất key và cách invalidation tương ứng, cùng ba test bắt buộc.

**Gợi ý đáp án:** Bước 1 có thể `allow` và cache hit lần thứ hai nếu input giữ nguyên. Bước 2 phải `deny` vì khác scope hoặc tenant, dù trước đó có cached `allow` cho `doc_A`. Bước 3 tăng revision role assignment và phát invalidation sau commit. Ở bước 4, theo cam kết thu hồi của hệ thống, request mới phải `deny`; sau khi cấp lại role, trạng thái `locked` cũng phải dẫn đến `deny`. Các test quan trọng: chéo tenant; revoke khi còn cached `allow`; thay đổi resource status ngay trước cache hit.

## 8. Ghi nhớ

Authorization decision cache phải duy trì cùng **ranh giới chủ thể, hành động, tài nguyên, ngữ cảnh và tenant** như policy engine. Khóa cache phải biểu diễn các dependency thực sự ảnh hưởng quyết định; TTL chỉ giới hạn thời gian sống của dữ liệu; revision và invalidation có hiệu lực khi chúng cung cấp độ mới đáp ứng yêu cầu nghiệp vụ. Với quyền nhạy cảm hoặc điều kiện biến động liên tục, đánh giá trực tiếp tại server thường là lựa chọn an toàn hơn. Cache được xem là tối ưu hóa sau khi đã chứng minh **đúng quyền**, **đúng thời điểm** và **đúng phạm vi**.
