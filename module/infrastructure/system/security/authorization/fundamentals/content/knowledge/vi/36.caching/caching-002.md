# Cache key đầy đủ context trong hệ thống phân quyền

## Mục tiêu bài học

Trong chương **Caching** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, bài này giải quyết một vấn đề dễ gây lộ dữ liệu: **hai yêu cầu nhìn giống nhau nhưng có ngữ cảnh phân quyền khác nhau lại dùng chung một khóa cache**. Phạm vi bài học gắn với mô hình cấp quyền theo **chủ thể (subject), hành động (action), tài nguyên (resource) và ngữ cảnh (context)**, kết hợp RBAC, ABAC, quyền cấp đối tượng và tenant, thực thi trên server và kiểm thử các lỗi truy cập.

Học xong bài này, bạn có thể:

- Nhận diện khi nào cache tạo nguy cơ **cross-user**, **cross-tenant**, **BOLA/IDOR** hoặc dùng lại quyết định cấp quyền đã hết hiệu lực.
- Xác định các thành phần bắt buộc của khóa cache cho **authorization decision**, phân biệt với khóa cache dữ liệu/response.
- Chuẩn hóa context có thể thay đổi theo tenant, actor, action, resource, policy, membership, delegation và điều kiện môi trường.
- Thiết kế chiến lược **cache key, TTL, invalidation và bypass** sao cho một quyết định `ALLOW` cũ không tự động sống mãi.
- Viết ví dụ mã, kế hoạch ghi log và bộ kiểm thử đảm bảo cache không làm mất ranh giới phân quyền.

## 1. Tại sao khóa cache thiếu context lại nguy hiểm?

Giả sử ứng dụng có API:

```http
GET /tenants/t-a/invoices/INV-42
Authorization: Bearer <access-token>
```

Alice là thành viên tenant `t-a`, được xem hóa đơn `INV-42`. Bob không có quyền xem hóa đơn này. Để tối ưu, đội phát triển cache kết quả kiểm tra bằng khóa chỉ có ID:

```typescript
// SAI: quyết định cho Alice bị tái sử dụng cho mọi user.
const key = "invoice:read:" + invoiceId;
const allowed = await authorizationCache.get(key);
if (allowed === true) return repository.findById(invoiceId);
```

Nếu Alice gọi trước và kết quả `ALLOW` được lưu, Bob có thể gọi sau, nhận cache hit và được đọc cùng bản ghi. Sai sót này có thể xảy ra **ngay cả khi lần kiểm tra quyền ban đầu chính xác**.

Một lỗi tương tự là dùng khóa `userId:resourceId` nhưng bỏ qua tenant, action hoặc phiên bản quyền. Khi Alice chuyển tenant, đổi role, bị thu hồi membership hoặc chỉ được xem một số field, khóa cũ vẫn có thể ánh xạ đến quyết định sai.

**Nguyên tắc:** Hai yêu cầu **chỉ được dùng chung một cache entry quyết định phân quyền** khi tất cả đầu vào **có thể ảnh hưởng đến quyết định** đều giống nhau, hoặc hệ thống có cơ chế khác bảo đảm những đầu vào không được ghi trong key vẫn có hiệu lực tương đương. Nếu không chứng minh được điều đó, **không nên cache quyết định**.

## 2. Phân biệt ba loại cache

| Loại cache | Lưu gì? | Ví dụ key sai | Điều cần bảo vệ |
| --- | --- | --- | --- |
| **Authorization decision cache** | Kết quả `ALLOW` / `DENY` cho một quyết định cụ thể | `authz:INV-42` | Subject, action, resource, tenant, policy và context ảnh hưởng quyết định |
| **Data/object cache** | Dữ liệu tài nguyên, có thể chưa được cá nhân hóa | `invoice:INV-42` | Phải kiểm tra phân quyền mỗi lần phục vụ; dữ liệu tenant/field có thể cần scope riêng |
| **HTTP/response cache** | Toàn bộ status, headers, body đã trả cho caller | `GET:/invoices/INV-42` | Dữ liệu cá nhân hóa, quyền theo user/tenant, field-level, header và chính sách shared cache |

Một **data cache dùng chung** có thể hợp lý nếu mỗi request đều được kiểm tra quyền hiện hành **trước khi** lấy dữ liệu và dữ liệu cache không chứa các trường vượt phạm vi được phép. Nhưng **authorization decision cache** trực tiếp ảnh hưởng đến việc cho phép/không cho phép, nên việc chia sẻ sai key có thể là lỗi phân quyền ngay lập tức.

Không suy ra quyền chỉ từ việc “resource đã có trong cache”. Một phản hồi `200` trong cache không phải bằng chứng caller hiện tại có quyền.

## 3. Thành phần của một authorization cache key

Một quyết định được mô hình hóa như sau:

```text
decision = authorize(
  subject, action, resource, context, policy
)
```

Do đó, thiết kế key phải bắt đầu từ **những dữ liệu mà chính sách thật sự sử dụng**, không bắt đầu từ danh sách tham số URL tiện lấy nhất.

| Nhóm | Thành phần có thể ảnh hưởng quyết định | Ví dụ |
| --- | --- | --- |
| **Subject** | Loại chủ thể, định danh ổn định, nhà phát hành danh tính | `user:alice`, `issuer=idp-a` |
| **Actor và delegation** | Ai thao tác, ai được đại diện, phiên ủy quyền | Admin Carol impersonate Bob; session `imp-73` |
| **Tenant/scope** | Tenant đã được xác minh, tổ chức/nhóm/dự án đang làm việc | `tenant=t-a`, `project=p-4` |
| **Action** | Thao tác chính xác theo chính sách | `invoice:read` khác `invoice:export` hoặc `invoice:update` |
| **Resource** | Loại, ID, tenant của tài nguyên, phạm vi owner/ACL | `invoice/INV-42` trong `t-a` |
| **Phiên bản quyền của subject** | Revision của membership, role, group hoặc grants trực tiếp | `subject_authz_rev=108` |
| **Phiên bản policy và thuộc tính tài nguyên** | Policy revision, ACL/owner/state version | `policy_rev=17`, `resource_authz_rev=9` |
| **Điều kiện ABAC động** | Mục đích, trạng thái bước phê duyệt, network zone, mức rủi ro, thời gian | `purpose=support`, `risk=low` |
| **Thông số đầu ra nếu policy phụ thuộc** | Danh sách field, mức che dữ liệu, chế độ export | `fields=id,amount` |

Đây là **danh sách các chiều có thể cần thiết**, không phải quy định phải nối tất cả vào mọi key. Ví dụ quyền xem hóa đơn không phụ thuộc network zone thì không cần network zone; ngược lại nếu policy phụ thuộc mức rủi ro thiết bị thì bỏ qua nó là lỗi bảo mật.

### 3.1. Subject và caller không luôn là một

Trong request người dùng trực tiếp, `actor` và `effective_subject` có thể đều là Alice. Nhưng khi `report-service` gọi `invoice-service` thay Alice, service nhận phải kiểm tra cả **quyền gọi API của workload** và **quyền của Alice trên hóa đơn**. Khóa cache chỉ gồm Alice có thể bỏ qua quyền của service gọi; chỉ gồm `report-service` thì bỏ qua quyền của Alice.

Trong thao tác **impersonation**, actor Carol, effective subject Bob và phiên ủy quyền `imp-73` có thể đều ảnh hưởng quyết định. Nếu đổi sang nhân viên khác hoặc hết phiên impersonation, quyết định cũ không được dùng lại.

Không lấy actor, effective subject hoặc tenant từ `X-User-Id` / `X-Tenant-Id` do client tự khai. Key chỉ được xây dựng **sau khi xác thực và chuẩn hóa ngữ cảnh tại server**.

### 3.2. Resource phải có định danh trong đúng phạm vi

Nếu ID hóa đơn chỉ duy nhất **trong một tenant**, key `invoice:INV-42` có thể trỏ đến hai hóa đơn khác nhau của tenant A/B. Dùng tuple `(resource_type, tenant_id, resource_id)` hoặc một global ID đã được bảo đảm là duy nhất.

Ngay cả với global ID, tenant và quyền của caller vẫn có thể ảnh hưởng quyết định. Định danh đúng tài nguyên **không thay thế** bối cảnh cấp quyền.

### 3.3. Policy, role và ACL đều thay đổi theo thời gian

Alice có role `billing-reader` lúc 09:00, bị gỡ role lúc 09:05. Khóa `alice:invoice:INV-42:read` không đổi, nên `ALLOW` đã cache có nguy cơ còn hiệu lực dù policy đúng đã chuyển thành `DENY`.

Có thể xử lý bằng một hoặc kết hợp:

- **Revision/epoch đáng tin cậy** của role/membership/grant và resource ACL; thay đổi quyền phải tăng revision và làm mất hiệu lực entry cũ.
- **Invalidation theo sự kiện** khi role, ownership, group, tenant hoặc policy thay đổi.
- **TTL giới hạn**, xét cả thời hạn phiên/token và thời điểm điều kiện ABAC hết hiệu lực.
- **Không cache** quyết định khi hệ thống không thể xác định hoặc duy trì hiệu lực của context.

Revision chỉ an toàn nếu được lấy từ nguồn có thẩm quyền và cập nhật nhất quán. Nếu giá trị revision cũng bị cache quá lâu, thêm revision vào key chỉ tạo ra **cảm giác an toàn giả**.

## 4. Xác định ranh giới context qua tình huống thực tế

Xét chính sách:

> Cho phép đọc hóa đơn khi caller service có `invoice:read`, user là thành viên tenant, có quyền `invoice:read:any` hoặc là owner và có `invoice:read:own`; hóa đơn chưa bị khóa bởi quy tắc bảo mật; phiên impersonation (nếu có) phải còn hiệu lực.

Hai yêu cầu có cùng `invoiceId` nhưng khác bất kỳ biến nào dưới đây có thể cho kết quả khác:

| A | B | Có thể dùng chung quyết định? |
| --- | --- | --- |
| Alice đọc `INV-42` | Bob đọc `INV-42` | **Không**, subject khác |
| Alice đọc `INV-42` ở tenant A | Alice đọc `INV-42` ở tenant B | **Không**, tenant khác; bản ghi thậm chí có thể khác |
| Alice đọc | Alice export | **Không**, action khác |
| Report Service gọi thay Alice | Notification Service gọi thay Alice | **Không**, quyền của workload có thể khác |
| Alice đang có `billing-admin` | Role vừa bị gỡ khỏi Alice | **Không**, quyền hiện hành khác |
| Hóa đơn thuộc Alice | Owner được chuyển sang Bob | **Không**, thuộc tính tài nguyên đã đổi |
| Alice đang trong phiên impersonation hợp lệ | Phiên impersonation hết hạn | **Không**, ngữ cảnh ủy quyền khác |
| Cùng mọi đầu vào và cùng phiên bản dữ liệu/policy | Cùng mọi đầu vào và cùng phiên bản dữ liệu/policy | **Có thể**, nếu TTL/invalidation cũng được đảm bảo |

Đối với policy phụ thuộc **thời gian chính xác**, IP, vị trí, device posture hay risk score thay đổi liên tục, key không nhất thiết phải chứa từng giá trị thô. Cần xác định **tương đương ngữ nghĩa**: hai context chỉ chia sẻ cache nếu policy chắc chắn cho cùng kết quả trong toàn bộ thời hạn entry. Nếu không chứng minh được, hãy **bypass cache** cho loại quyết định đó.

**Ví dụ giới hạn thời gian:** quyền chỉ hợp lệ đến 17:00. Entry được tạo lúc 16:59 không được có TTL 10 phút. TTL phải hết muộn nhất tại **mốc 17:00**, và khi mốc đó không chắc chắn, không cache.

## 5. Thiết kế khóa có cấu trúc và chuẩn hóa

Tránh nối chuỗi tự do như:

```typescript
// Dễ thiếu chiều, dễ mơ hồ giữa phần của các giá trị.
const key = userId + ":" + tenantId + ":" + resourceId;
```

Nếu đầu vào có dấu phân cách hoặc giá trị rỗng, hai tuple khác nhau có thể bị diễn giải thành cùng một chuỗi. Thay vào đó:

1. Xác định **schema version/namespace** của cache (ví dụ `authz:v4`), cùng môi trường/ứng dụng nếu chia sẻ hạ tầng Redis.
2. Tạo một **object có trường cố định, kiểu dữ liệu rõ ràng, thứ tự nhất quán** từ ngữ cảnh đã kiểm chứng.
3. Chuẩn hóa giá trị: ID canonical, enum đã biết, danh sách scope/permission được sắp xếp, giá trị vắng mặt có biểu diễn rõ.
4. Băm/HMAC payload đã chuẩn hóa để giới hạn kích thước và tránh hiện trực tiếp ID nhạy cảm trong key.
5. Kết hợp với **TTL và invalidation**; hash đúng không chứng minh context còn hợp lệ.

### Ví dụ TypeScript: tạo khóa decision cache

Ví dụ dưới đây chỉ minh họa **key builder**. `VerifiedContext` phải được middleware xác thực, còn revision quyền và tài nguyên phải được lấy từ nguồn có thẩm quyền. Hàm dùng cấu trúc JSON với thứ tự field cố định; những enum/danh sách được chuẩn hóa trước.

```typescript
import { createHmac } from "node:crypto";

type Principal = {
  kind: "user" | "service";
  issuer: string;
  id: string;
};

type VerifiedContext = {
  actor: Principal;
  effectiveSubject: Principal;
  callerService: Principal | null;
  delegationSessionId: string | null;
  tenantId: string;
  sessionId: string | null;
  verifiedScopes: string[];
};

type AuthzKeyInput = {
  identity: VerifiedContext;
  action: "invoice:read" | "invoice:export" | "invoice:update";
  resourceType: "invoice";
  resourceId: string;
  resourceTenantId: string;
  policyRevision: string;
  subjectGrantsRevision: string;
  resourceAclRevision: string;
  // Chỉ truyền các điều kiện ABAC đã xác thực mà policy dùng.
  riskTier: "low" | "medium" | "high";
};

function normalizePrincipal(principal: Principal | null) {
  return principal === null ? null : {
    kind: principal.kind,
    issuer: principal.issuer,
    id: principal.id
  };
}

function makeAuthzKey(input: AuthzKeyInput, secret: string): string {
  const normalized = {
    format: "authz-decision-key-v4",
    actor: normalizePrincipal(input.identity.actor),
    subject: normalizePrincipal(input.identity.effectiveSubject),
    caller: normalizePrincipal(input.identity.callerService),
    delegation: input.identity.delegationSessionId,
    tenant: input.identity.tenantId,
    session: input.identity.sessionId,
    scopes: [...new Set(input.identity.verifiedScopes)].sort(),
    action: input.action,
    resource: {
      type: input.resourceType,
      id: input.resourceId,
      tenant: input.resourceTenantId,
      aclRevision: input.resourceAclRevision
    },
    policyRevision: input.policyRevision,
    subjectGrantsRevision: input.subjectGrantsRevision,
    riskTier: input.riskTier
  };

  // Secret do server quản lý. HMAC giúp không lộ ID trực tiếp qua key.
  const digest = createHmac("sha256", secret)
    .update(JSON.stringify(normalized), "utf8")
    .digest("hex");
  return ["authz", "v4", digest].join(":");
}
```

Hàm trên **không tự bảo đảm** không có lỗi phân quyền: nếu người gọi tạo `subjectGrantsRevision` sai, bỏ một điều kiện ABAC mà policy sử dụng, hoặc dùng identity chưa xác thực, key vẫn sai. Trong production nên dùng **một kiểu ngữ cảnh chung đã chuẩn hóa** cho cả policy engine và key builder, đồng thời review lại key khi policy bổ sung đầu vào.

Nếu không muốn dùng HMAC, có thể dùng hàm hash ổn định thích hợp để định danh payload. Nhưng hash thông thường của các ID dễ đoán có thể bị dò qua từ điển nếu key bị lộ; **HMAC với secret ở server** giảm nguy cơ này. Dù vậy vẫn phải phân quyền đọc Redis và bảo vệ dữ liệu cache, vì quyết định ALLOW/DENY cũng nhạy cảm.

## 6. Một quy trình đọc cache có kiểm soát

```mermaid
flowchart TD
    A[Nhận request] --> B[Xác thực user hoặc workload]
    B --> C[Xác minh tenant và delegation]
    C --> D[Lấy các revision và ABAC context đáng tin]
    D --> E{Context ổn định để cache?}
    E -- Không --> P[Đánh giá policy trực tiếp]
    E -- Có --> K[Tạo key từ đầy đủ đầu vào]
    K --> H{Cache hit còn hiệu lực?}
    H -- Có --> R[Đọc quyết định]
    H -- Không --> P
    P --> F{Policy quyết định được?}
    F -- Không --> N[Từ chối mặc định]
    F -- Có --> T{Context và quyết định cacheable?}
    T -- Không --> R
    T -- Có --> S[Cache nếu TTL hợp lệ]
    S --> R
    R --> Z{ALLOW?}
    Z -- Không --> X[Từ chối theo chính sách]
    Z -- Có --> Y[Thực thi truy cập dữ liệu có kiểm soát]
```

Đường cache hit vẫn phải diễn ra **sau xác thực và kiểm chứng context hiện hành**. Không đi thẳng từ cache hit đến data access chỉ vì ID khớp.

Các điểm quan trọng khi triển khai:

- **Không cache quyết định `INDETERMINATE` thành `ALLOW`.** Khi policy hoặc dữ liệu bắt buộc không sẵn sàng, từ chối theo cơ chế *fail closed*.
- **Không cache vô thời hạn**: TTL còn hiệu lực phải phụ thuộc token/session, thời điểm kết thúc điều kiện ABAC và mức rủi ro thao tác.
- **Không tái sử dụng decision cho action khác**: `read`, `update`, `delete`, `export` có thể có chính sách hoàn toàn khác nhau.
- **Không dùng context do caller tự khai** để chứng minh role, tenant, actor hay mức rủi ro.
- **Không coi cache là cơ sở dữ liệu quyền có thẩm quyền**: không có quyết định hợp lệ thì đánh giá policy mới; nếu không đánh giá được, từ chối.

### TTL và hiệu lực quyền

Giả sử hệ thống cho phép cache quyết định trong tối đa 30 giây. Nếu access token/session hết hạn sau 9 giây hoặc điều kiện “chỉ đọc trước 17:00” hết hạn sau 4 giây, TTL không được vượt giới hạn sớm nhất:

```typescript
const ttlSeconds = Math.floor(
  Math.min(
    30_000,
    tokenExpiresAtMs - Date.now(),
    conditionExpiresAtMs - Date.now()
  ) / 1000
);
if (ttlSeconds > 0 && isCacheableDecision(decision)) {
  await cache.set(key, decision, { ttlSeconds });
}
```

Đây là tính toán minh họa. Cần tính cả hiệu lực session, credential, quyết định policy, quan hệ ủy quyền và freshness của revision. Nếu không có mốc giới hạn đáng tin cậy cho một điều kiện động, **không cache** quyết định liên quan.

**TTL nhỏ chỉ giới hạn thời gian stale tối đa**, không đảm bảo thu hồi quyền tức thời. Với hành động nhạy cảm, có thể cần invalidate đồng bộ hoặc luôn kiểm tra policy hiện hành.

## 7. Cache invalidation khi phân quyền thay đổi

Trong module này, sự thay đổi quyền có thể đến từ:

| Sự kiện | Key/entry nào có thể mất hiệu lực? | Hướng xử lý |
| --- | --- | --- |
| Gán/gỡ role của người dùng | Decision của subject và phạm vi role áp dụng | Tăng `subject_authz_revision` và invalidate theo subject/tenant |
| Thay đổi membership tenant | Decision chịu ảnh hưởng tenant đó | Invalidate tenant membership và subject-scope |
| Đổi owner hoặc ACL của resource | Decision trên tài nguyên | Tăng `resource_authz_revision` và invalidate theo resource |
| Đổi rule RBAC/ABAC | Decision chịu ảnh hưởng policy | Đổi `policy_revision` hoặc namespace, hủy entry cũ |
| Kết thúc phiên impersonation | Decision của phiên delegation | Invalidate theo delegation/session; không cho key cũ hit |
| Thay đổi trạng thái/risk/device/time | Decision phụ thuộc điều kiện động | Invalidate hoặc bypass, TTL không vượt mốc đổi trạng thái |
| Thu hồi token/session | Quyết định đã gắn với phiên/token đó | Đảm bảo xác thực phiên hiện hành trước mỗi cache lookup |

Không nhất thiết xóa tức thì mọi key Redis nếu key có version mới làm entry cũ không được truy cập và entry cũ sẽ hết hạn. Tuy nhiên phải đảm bảo **lần request kế tiếp nhận đúng revision mới**. Nếu hệ thống có nhiều vùng/replica và sự kiện invalidation đến trễ, phải ghi nhận thời gian lan truyền và mức rủi ro stale.

### Ví dụ timeline: role bị thu hồi

```text
09:00:00 Alice có invoice:read; policy ALLOW.
         Cache key dùng subjectAuthzRevision=41.
09:00:10 Admin thu hồi role billing-reader của Alice.
         DB commit, subjectAuthzRevision tăng thành 42.
09:00:11 Alice gọi lại GET /invoices/INV-42.
         Server đọc revision=42 từ nguồn đáng tin.
         Key mới khác key tại revision=41 -> cache miss.
         Policy đánh giá lại và trả DENY.
```

Nếu bước “server đọc revision=42” không được bảo đảm, mô hình này vẫn có lỗ hổng. Với hệ thống bắt buộc thu hồi tức thời, phải thiết kế luồng ghi, lan truyền và kiểm tra version theo yêu cầu, thay vì chỉ dựa vào sự kiện invalidation bất đồng bộ.

## 8. Cache dữ liệu và response: cùng nguyên tắc, cách áp dụng khác

### 8.1. Dữ liệu chung chỉ dùng sau khi kiểm tra quyền

Repository có thể cache bản ghi `invoice` để tránh truy vấn database. Tuy nhiên controller phải kiểm tra quyền đọc **cho từng request** trước khi trả dữ liệu cho caller:

```typescript
// Mô hình khái niệm:
const decision = await authorizeCurrentRequest(context);
if (decision !== "ALLOW") throw new ForbiddenError();

const invoice = await invoiceCacheOrDb.getByScopedId(
  context.resource.tenantId,
  context.resource.id
);
return projectFieldsAllowedFor(context, invoice);
```

`projectFieldsAllowedFor` phải dùng policy phù hợp và không được lọc trên dữ liệu sai tenant. Nếu dữ liệu trả về phụ thuộc quyền field-level, **response cache** cần đưa tập field/permission context vào key hoặc tắt cache. Trong kiến trúc nhất quán, data cache chung và per-request authorization có thể kết hợp, nhưng dữ liệu cached vẫn phải chịu các kiểm tra đúng scope và freshness.

### 8.2. Response cache cá nhân hóa

Phản hồi của `GET /me` hoặc `GET /invoices?tenant=t-a` thường khác giữa user, tenant, filter, field projection và quyền hiện hành. Không dùng chung khóa dựa trên URL mà bỏ qua danh tính và ngữ cảnh.

Với API nhạy cảm, có thể đặt:

```http
Cache-Control: private, no-store
```

Khi có CDN/reverse proxy hoặc shared cache, phải kiểm soát cấu hình cache của toàn bộ chuỗi. `Vary` có ích cho việc phân biệt một số header, nhưng **không thể tự bảo đảm an toàn** nếu policy phụ thuộc membership/ACL không hiện diện trong header; header `Authorization` cũng không tự thay thế phân quyền backend.

### 8.3. Negative cache và lỗi 403/404

Cache `DENY` hoặc `404` cũng có thể gây lỗi:

- Bob bị từ chối lúc 10:00, được cấp quyền lúc 10:01 nhưng cache `DENY` còn hiệu lực đến 10:10.
- Một record bị che giấu trả `404` cho Alice; nếu 404 được cache theo resource ID chung, Bob là owner có thể nhận 404 sai.
- API trả `403` khi record tồn tại nhưng `404` khi không tồn tại; response cache và metadata trở thành kênh dò sự tồn tại.

Nếu dùng negative caching, key phải tách chủ thể/tenant/context tương tự quyết định dương, TTL/invalidation phải phù hợp và phản hồi công khai phải tuân thủ chính sách không tiết lộ tài nguyên.

## 9. Một số anti-pattern hay gặp

| Anti-pattern | Vì sao sai | Cách sửa |
| --- | --- | --- |
| Key chỉ gồm `resourceId` | Chia sẻ quyết định giữa mọi subject/action | Bao gồm đúng subject, action, tenant, resource và context ảnh hưởng policy |
| Key gồm `userId` nhưng bỏ qua issuer | ID có thể trùng giữa identity provider | Dùng principal gồm kind, issuer, id |
| Key gồm role name nhưng bỏ qua phiên bản/membership | Role bị gỡ hoặc grant thay đổi vẫn cho cache hit | Dùng revision đáng tin và invalidation |
| Key theo URL nhưng tenant lấy từ header tự khai | Có thể bị thay tenant giả hoặc tạo cache poisoning | Xác thực scope tenant rồi mới tạo key |
| Key theo `serviceId`, bỏ qua effective user | Service dùng quyền rộng giúp caller vượt quyền | Ràng buộc cả actor, caller service, effective subject và delegation |
| Chỉ key theo user, thiếu resource owner/ACL revision | Đổi owner mà decision vẫn ALLOW | Ràng buộc resource và thuộc tính authorization hiện hành |
| Dùng `role=admin` làm bằng chứng | Role name không chứng minh scope/quyền đối tượng | Kiểm tra policy và nguồn grant hiện hành |
| Cho cache hit bỏ qua xác thực token | Phiên bị thu hồi vẫn truy cập được | Xác thực/kiểm tra phiên trước cache lookup |
| Cache decision của thao tác nhạy cảm lâu | Tạo khoảng trễ sau khi thu hồi quyền | Bypass hoặc TTL rất ngắn và invalidation có bảo đảm |
| Dùng hash nhưng bỏ context trong payload | Hash không cứu được một key sai dữ liệu | Audit mapping input của policy và key builder |

## 10. Logging và vận hành cache phân quyền

Giám sát cache để phát hiện lỗi sau deploy, nhưng tránh biến log thành nơi lộ ID/secret. Nên có số liệu:

- `authz_cache_hit`, `miss`, `bypass`, `invalidation` và `expired`, phân nhóm theo policy version hoặc service khi phù hợp.
- Tỷ lệ `ALLOW` / `DENY` đã được phục vụ từ cache và tỷ lệ policy-evaluation fallback.
- Độ trễ truyền revision, hàng đợi invalidation, cache entries cũ tồn tại và lỗi đồng bộ policy.
- Các sự kiện thay đổi quyền như role removal, tenant membership change, resource ownership transfer, policy deployment.

Audit cho thao tác nhạy cảm nên giữ được **actor, effective subject, action, resource reference, tenant, decision, policy version và nguồn quyết định (cache hay policy engine)**. “CACHE_HIT” là thông tin kỹ thuật, **không phải lý do để cho phép**. Không ghi raw access token, dữ liệu cá nhân thừa hoặc key chứa thông tin nhạy cảm; khi cần tương quan, dùng request ID, event ID và ID đã được kiểm soát truy cập.

Nếu cache không sẵn sàng, hệ thống có thể đánh giá policy trực tiếp. Nếu **không thể đánh giá quyền một cách đáng tin cậy**, phải từ chối mặc định; không cho phép chỉ vì cache backend lỗi hoặc cho rằng user trước đó đã được ALLOW.

## 11. Ma trận kiểm thử cache key đầy đủ context

Chuẩn bị Alice/Bob, tenant A/B, Invoice `INV-42` có ID trùng trong hai tenant, hai service `report-service`/`notification-service` và các role `billing-reader`/`billing-admin`.

| Tình huống | Kỳ vọng |
| --- | --- |
| Alice có quyền đọc `INV-42` tenant A; Bob không có quyền | Alice ALLOW không làm Bob ALLOW khi request cùng ID |
| Alice đổi từ tenant A sang B (ID trùng) | Cache không trả quyết định hoặc dữ liệu tenant A cho tenant B |
| Alice được `read` nhưng không có `export` | ALLOW của `read` không chuyển sang `export` |
| Report Service có quyền gọi API; Notification Service không có | Quyết định của service đầu không dùng cho service sau |
| Alice bị gỡ role `billing-reader` | Request sau thời điểm thu hồi theo SLA không dùng lại ALLOW cũ |
| Alice bị thu hồi membership tenant | Decision của scope tenant cũ không được tái sử dụng |
| Owner của `INV-42` đổi từ Alice sang Bob | Không dùng lại ACL/owner context cũ |
| Deploy policy mới giới hạn giờ truy cập | Quyết định trước deploy không vượt hiệu lực policy mới |
| Impersonation session của Carol hết hạn | Quyết định trong phiên cũ không hợp lệ cho request mới |
| Token hết hạn nhưng entry cache còn | Request bị từ chối ở bước xác thực trước cache |
| Field-level permission khác nhau giữa Alice và Bob | Response cache không trả các field ngoài quyền |
| `404` cho đối tượng bị che giấu của Alice | Không biến thành `404` cho Bob có quyền, không tiết lộ tồn tại qua cache |
| Có ABAC context động không biểu diễn an toàn trong key | Bypass cache và đánh giá trực tiếp |
| Policy service timeout và cache không hợp lệ | DENY/fail closed; không lấy ALLOW stale |
| Redis chia sẻ giữa staging và production | Namespace/env tách biệt, không đụng key của nhau |
| Hai danh sách scope cùng giá trị nhưng khác thứ tự | Canonical key tương đương; không tạo kết quả khác |

### Pseudocode kiểm thử quyết định theo principal và revision

```typescript
const invoice = { id: "INV-42", tenantId: "t-a" };

const alice = verifiedUser("alice", { tenantId: "t-a" });
const bob = verifiedUser("bob", { tenantId: "t-a" });

expect(await canRead(alice, invoice)).toBe(true);   // warm cache
expect(await canRead(bob, invoice)).toBe(false);    // không dùng key Alice

await revokeRole("alice", "billing-reader", "t-a");
await awaitRevocationVisibleUnderSla();

expect(await canRead(alice, invoice)).toBe(false);
expect(await canExport(alice, invoice)).toBe(false);

// Dùng tenant và resource trùng tên ID để phát hiện collision.
const tenantBInvoice = { id: "INV-42", tenantId: "t-b" };
expect(await canRead(alice, tenantBInvoice)).toBe(false);
```

Đây là pseudocode: `awaitRevocationVisibleUnderSla` biểu thị cơ chế xác nhận revision/invalidation đã có hiệu lực trong test, không phải hàm thư viện mặc định. Trong hệ thống yêu cầu thu hồi ngay, kiểm thử phải xác nhận quyền mới có hiệu lực **ngay ở request tiếp theo** theo thiết kế của hệ thống, không chờ một sleep tùy ý.

## 12. Bài tập vận dụng

Hệ thống SaaS có `Analytics Service` phục vụ dashboard doanh thu. Quyền xem báo cáo phụ thuộc tenant, dự án, role, nhãn phân loại dữ liệu và thời điểm truy cập. Hiện API dùng Redis với key:

```text
dashboard-access:{userId}:{dashboardId}
```

Mai thuộc tenant A có role `analyst`; Huy thuộc tenant B có user ID trùng do hai identity provider khác nhau. Mai vừa bị gỡ khỏi dự án `P-7`; dự án đó cũng chuyển sang nhãn `confidential`. Cache `ALLOW` trước đó còn TTL 15 phút.

Hãy trả lời:

1. Key hiện tại thiếu những thành phần nào liên quan đến subject, action, resource, tenant và context?
2. Nếu thêm policy revision và membership revision, ai chịu trách nhiệm cập nhật chúng và server phải lấy chúng từ đâu?
3. Khi nào nên **bypass** cache vì điều kiện ABAC động hoặc vì thao tác export nhạy cảm?
4. Phân biệt thiết kế cho **decision cache** và **response cache** của dashboard có các trường dữ liệu khác nhau theo role.
5. Viết ít nhất sáu test phát hiện cache leak giữa user/tenant, stale ALLOW sau role removal, ownership/classification change và token hết hạn.

**Ghi nhớ:** Cache phân quyền an toàn phải phản ánh **đầy đủ đầu vào quyết định** hoặc có cơ chế tương đương được chứng minh, đặc biệt là **subject, action, resource, tenant, delegation và phiên bản quyền/policy hiện hành**. Key đúng cần đi cùng **xác thực trước cache, thời gian sống phù hợp, invalidation đáng tin cậy, kiểm tra quyền tại server và kiểm thử xuyên tenant/đối tượng**. Khi context không thể duy trì an toàn trong cache, hãy đánh giá chính sách trực tiếp.
