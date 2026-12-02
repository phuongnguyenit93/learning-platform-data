# Đã bật deny-by-default: Checklist production cho phân quyền mặc định từ chối

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích nguyên tắc **deny-by-default** (mặc định từ chối) và phân biệt nó với **explicit deny**, **deny-overrides**, xác thực danh tính và xử lý lỗi hệ thống.
2. Xác định ở đâu phải thực thi **default deny** trong hệ thống phân quyền theo `subject`, `action`, `resource`, `context`, gồm RBAC, ABAC, ACL theo đối tượng và tenant.
3. Thiết kế policy, PDP và PEP để một yêu cầu **chỉ được ALLOW khi có căn cứ cho phép hợp lệ**, kể cả khi thuộc tính thiếu, rule không khớp, cache mất hoặc policy chưa tải.
4. Chuẩn bị checklist và bằng chứng trước khi đưa hệ thống vào production, bao phủ HTTP API, GraphQL, service nội bộ, queue, worker, export, search và thao tác quản trị.
5. Viết kiểm thử âm tính, kiểm thử đối chứng ALLOW, kiểm thử lỗi phụ thuộc và kiểm thử hồi quy khi rollout/rollback policy.

## 1. Vì sao deny-by-default là điều kiện trước khi lên production?

Trong module `SECURITY_AUTHORIZATION_FUNDAMENTALS`, **authentication** xác nhận ai gửi yêu cầu; **authorization** trả lời người đó có được làm hành động cụ thể trên tài nguyên cụ thể trong ngữ cảnh hiện hành không. Một access token hợp lệ chỉ chứng minh một số thông tin danh tính đã được xác minh, **không tự cấp quyền** đọc dữ liệu hoặc thao tác quản trị.

**Deny-by-default** là nguyên tắc: **khi không có quy tắc cho phép hợp lệ và được xác minh, hệ thống không thực thi hành động được yêu cầu**. Mọi quyền cần được cấp **tường minh theo chính sách và phạm vi**; “chưa có rule”, “chưa biết tenant”, “không truy được role” hoặc “middleware không chạy” không được tự biến thành ALLOW.

Ví dụ: API `GET /api/invoices/inv-314` nhận request của user đã đăng nhập. Nếu policy cho phép `invoice.read` đối với hóa đơn thuộc tenant mà user là thành viên, nhưng bản ghi hóa đơn thuộc tenant khác, API phải từ chối. Việc user có role `billing.viewer` ở **một tenant khác** hoặc đoán đúng ID hóa đơn không thay đổi kết luận.

### Deny-by-default không đồng nghĩa chặn mọi yêu cầu

Một tài nguyên **công khai thật sự** vẫn có thể được phép đọc: phải có rule hoặc route classification cho phép `public.read` với điều kiện rõ, không dựa vào việc “route không có middleware”. Một thành viên hợp lệ vẫn phải ALLOW trên tài nguyên họ có quyền. Checklist production vì vậy phải kiểm cả **khả năng từ chối đúng** và **khả năng cho phép đúng**.

| Tình huống | Hành vi an toàn | Vì sao |
|---|---|---|
| Không có rule cho action/resource | DENY (default deny) | Không có căn cứ cấp quyền |
| Rule ALLOW tồn tại nhưng điều kiện tenant không khớp | DENY | Cấp role không vượt ranh giới tenant |
| Có ALLOW nhưng explicit DENY được ưu tiên theo policy | DENY | Phải tuân thủ thuật toán kết hợp rule |
| Không lấy được thuộc tính bắt buộc | Không ALLOW; phân loại thiếu dữ kiện hoặc lỗi | Không đoán giá trị giúp mở quyền |
| PDP timeout/không tải được policy | Không ALLOW, trả lỗi phụ thuộc theo hợp đồng | Lỗi hạ tầng không phải permission |
| Session chưa xác thực hoặc đã bị thu hồi | Chặn tại authentication/session layer | Không giả thành thiếu quyền nghiệp vụ |
| User có rule ALLOW hợp lệ, resource và context đúng | ALLOW | Nguyên tắc không làm hỏng nhu cầu hợp lệ |
| Tài nguyên công khai có policy public rõ ràng | ALLOW theo policy public | Công khai là một quyết định có chủ đích |

Một số policy engine trả các trạng thái trung gian như `NOT_APPLICABLE` hay `INDETERMINATE`; các engine khác chỉ trả Boolean hoặc lỗi. **PEP phải diễn giải nhất quán với thiết kế**, trong đó chỉ kết quả được xác nhận là ALLOW mới được thực thi. Không được bắt lỗi rồi trả `true` để “giữ uptime”.

## 2. Phân biệt bốn khái niệm dễ bị nhầm

### 2.1. Default deny

Không tìm thấy rule cấp quyền phù hợp thì kết quả không cho phép, ngay cả khi không có rule DENY tường minh. Ví dụ role thường không có `tenant.role.assign`: user không thể gán role admin.

### 2.2. Explicit deny

Chính sách có một rule từ chối rõ, ví dụ tài nguyên có `classification=restricted` không thể được xuất khi thiếu approval, dù user có quyền export cơ bản.

### 2.3. Thuật toán kết hợp rule

Một request có thể khớp nhiều rule. Với **deny-overrides**, rule DENY có hiệu lực sẽ thắng ALLOW liên quan. Với **first-applicable**, thứ tự rule có thể quyết định kết quả; với policy khác còn priority, obligations hoặc cách xử lý INDETERMINATE. **Không tự triển khai “gặp ALLOW đầu tiên thì dừng”** nếu semantics không cho phép.

### 2.4. Fail-safe khi đánh giá lỗi

Khi engine lỗi, một số ứng dụng trả `503 Service Unavailable` thay vì `403 Forbidden`, bởi user **không được chứng minh là thiếu quyền**, mà hệ thống **chưa thể kiểm tra quyền**. Tuy nhiên cả hai đường đều phải **không cấp quyền hoặc tạo side effect**. Lỗi policy không được che bằng một default ALLOW.

| Trạng thái nội bộ | Nguyên nhân | PEP có thực thi? | Phản hồi gợi ý |
|---|---|---|---|
| `ALLOW` | Rule hợp lệ cho phép theo thuật toán kết hợp | Có, trong scope được phép | 2xx theo nghiệp vụ |
| `DENY_NO_MATCH` | Không rule ALLOW phù hợp | Không | 403 hoặc 404 theo policy che object |
| `DENY_EXPLICIT` | Rule DENY có hiệu lực | Không | 403/404 phù hợp |
| `MISSING_REQUIRED_FACT` | Không đủ dữ kiện cần thiết | Không | 403/503 tùy nguyên nhân/hợp đồng; log reason rõ |
| `EVALUATION_ERROR` | PDP/PIP timeout, lỗi policy, không kiểm chứng được | Không | 503 hoặc lỗi phù hợp hợp đồng |
| `UNAUTHENTICATED` | Không có danh tính hợp lệ | Không | 401 |

Các mã nội bộ trên là **minh họa**, không phải chuẩn output bắt buộc của OPA hay mọi PDP. Lớp public response cần tránh tiết lộ owner, tenant, classification hoặc sự tồn tại của tài nguyên mà người gọi không được biết.

## 3. Kiến trúc thực thi: PDP không đủ nếu thiếu PEP

```mermaid
flowchart TD
    A["Client / API caller"] --> B["Authentication + session validation"]
    B --> C["Load resource and context from trusted server"]
    C --> D["PEP: construct authorization request"]
    D --> E["PDP: evaluate versioned policy"]
    E --> F{"Effect == ALLOW?"}
    F -->|No / error / unknown| G["Reject safely; no side effect"]
    F -->|Yes| H["PEP executes authorized action"]
    H --> I["Audit decision and enforcement"]
    G --> I
    J["PIP: roles, tenant membership, ACL, attributes"] --> E
    K["Policy registry / version"] --> E
```

**PDP (Policy Decision Point)** ra quyết định theo policy và facts. **PIP (Policy Information Point)** cung cấp thuộc tính người dùng, resource, ACL, membership, context. **PEP (Policy Enforcement Point)** **chặn hoặc thực hiện** action tại server. Nếu gateway có PDP nhưng worker truy cập database trực tiếp không kiểm tra, deny-by-default **chưa được bật cho đường worker**.

Một lần kiểm tra quyền cần biết:

| Thành phần | Ví dụ | Nguồn tin cậy |
|---|---|---|
| `subject` | `user-42`, trạng thái active, tenant membership, role | Session/IdP + hệ thống quyền có thẩm quyền |
| `action` | `invoice.read`, `invoice.export`, `role.assign` | Được xác định từ route/command server |
| `resource` | Invoice ID, tenant thật, owner, trạng thái, classification | DB/service quản lý resource |
| `context` | Time, approval, session, policy/grant version | Server/PIP hoặc nguồn xác minh độc lập |
| `decision` | ALLOW, DENY hoặc lỗi/không xác định | PDP với policy revision được chấp nhận |
| `enforcement` | Response, DB mutation, file export, queue/job | PEP tại đường thực thi cuối |

**Không** lấy `subject.roles` hoặc `resource.tenantId` trực tiếp từ JSON do client gửi rồi tin là dữ kiện thật. Một attacker chỉ cần thay `tenantId` hoặc `role` trong request để khiến policy “đúng logic” nhưng kết luận sai do input giả.

### Những ranh giới cần có PEP

- **REST/GraphQL:** endpoint, resolver và service command xử lý resource.
- **Object-level:** `GET /documents/:id`, `PATCH /documents/:id`, ACL, owner, share, transfer, export.
- **Collection/search:** list, filter, facet, snippet, count, pagination và file URL.
- **Background:** queue consumer, cron, export worker, retry/replay và webhook.
- **Privileged action:** grant role, thay policy, impersonation, break-glass, tạo API key.
- **Service-to-service:** service có credential mạnh cần vẫn giữ initiator/tenant/resource scope khi làm thay user.
- **Data/storage:** nơi DB, object storage, cache response hoặc CDN có thể trả dữ liệu riêng tư ngoài đường API chính.

Không thể chứng minh “đã bật deny-by-default” bằng cách cấu hình một middleware ở route duy nhất; cần **bản đồ mọi đường truy cập thực tế** và bằng chứng các đường đều có kiểm tra phù hợp.

## 4. Thực hiện default deny trong policy-as-code

Ví dụ **Rego v1** mô tả quyền đọc hóa đơn. Đây là policy minh họa cho bài học, không phải cấu hình hoàn chỉnh cho production:

```rego
package billing.authz

import rego.v1

default allow := false

allow if {
    input.subject.authenticated == true
    input.subject.active == true
    input.action == "invoice.read"
    input.resource.type == "invoice"
    input.resource.status == "active"
    is_string(input.subject.tenant_id)
    input.subject.tenant_id != ""
    input.subject.tenant_id == input.resource.tenant_id
    "billing.viewer" in input.subject.roles
}
```

Điểm quan trọng:

1. `default allow := false` bảo đảm không có rule `allow` khớp thì kết quả Boolean là `false`.
2. Yêu cầu xác thực và account active là điều kiện riêng, không chỉ kiểm “role tồn tại”.
3. Action phải khớp `invoice.read`; một role viewer không mặc nhiên có `invoice.export`.
4. Resource type và status phải hợp lệ; không ALLOW tài nguyên chưa nạp hoặc trạng thái không phù hợp.
5. Tenant của subject và resource phải được **server xác minh từ nguồn có thẩm quyền**, không phải trường tự khai từ client.
6. Role `billing.viewer` chỉ là một điều kiện trong ví dụ. Hệ thống thực còn có thể cần ACL theo object, classification, grant expiration, explicit deny, tenant status và giới hạn phiên.

### Decision table

| Subject/resource/context | `allow` kỳ vọng | Lý do |
|---|---|---|
| Viewer active tenant A, invoice active tenant A | `true` | Các điều kiện ALLOW đều thỏa |
| Viewer tenant A, invoice tenant B | `false` | Không khớp tenant |
| Member tenant A không có viewer role | `false` | Thiếu điều kiện role |
| Viewer tenant A, action `invoice.export` | `false` | Không có rule cho action |
| Viewer tenant A, invoice đã archived | `false` | Status không đúng |
| Subject thiếu tenant ID | `false` | Không đủ thuộc tính để chứng minh cùng tenant |
| Subject active=false | `false` | Không thỏa trạng thái tài khoản |

**Giới hạn quan trọng:** Chỉ có `default allow := false` không tự bảo đảm mọi ứng dụng an toàn. Nếu server không gọi policy cho một route, dùng dữ kiện giả, bỏ qua quyết định false, hoặc cache ALLOW sai subject/resource, kết quả vẫn có thể là lỗ hổng.

### Kiểm tra explicit deny và deny-overrides

Ví dụ trên không định nghĩa explicit deny, nên không được ghi log “matched explicit DENY” cho trường hợp không có ALLOW. Khi cần cả ALLOW và DENY, hãy thiết kế policy output và thuật toán kết hợp riêng, test đầy đủ cả xung đột. Ví dụ minh họa về **semantics**, không phải code Rego hoàn chỉnh:

```text
allow_candidate = role grants invoice.export trong đúng tenant
deny_candidate  = invoice.classification == restricted

if deny_candidate is applicable: DENY
else if allow_candidate is applicable: ALLOW
else: DENY (no applicable allow)
```

Không được lấy `allow_candidate` rồi bỏ `deny_candidate` chỉ vì rút ngắn thời gian đánh giá. Nếu có policy obligations như mask dữ liệu, không được trả ALLOW mà bỏ nghĩa vụ bảo vệ.

## 5. Mặc định chặn tại server: từ route tới thao tác dữ liệu

### 5.1. Chỉ định tất cả endpoint cần authorization

Một API production nên có một **danh mục action và tài nguyên**:

| Đường xử lý | Action nội bộ | Điều kiện tối thiểu |
|---|---|---|
| `GET /invoices/:id` | `invoice.read` | Principal hợp lệ, membership/ACL đúng invoice và tenant |
| `PATCH /invoices/:id` | `invoice.update` | Quyền sửa, trạng thái invoice và field-level policy |
| `POST /invoices/:id/export` | `invoice.export` | Quyền export, tenant, classification/approval và thời hạn grant |
| `POST /tenants/:id/roles` | `tenant.role.assign` | Quyền cấp role cụ thể, target, approval/SoD |
| `GET /search` | `resource.search` / item-level read | Không lộ object, snippet, count ngoài quyền |
| `POST /policies/publish` | `policy.publish` | Role đặc quyền, review, revision được duyệt |
| Queue consumer `ExportInvoice` | `invoice.export` | Kiểm quyền người khởi tạo tại thời điểm thực thi |
| Public health endpoint | `public.health.read` hoặc route ngoại lệ có kiểm soát | Chỉ lộ thông tin công khai đã phân loại |

**Quy tắc an toàn:** route/command mới mà **không có policy mapping hợp lệ** phải không được thực hiện. Có thể chọn framework có guard mặc định, khai báo action metadata bắt buộc hoặc kiểm tra coverage tại CI; nhưng không được để route mới “không gắn annotation thì mở”.

Ví dụ anti-pattern:

```ts
// KHÔNG AN TOÀN: route mới không khai báo permission sẽ bỏ qua check.
if (route.requiredPermission) {
  await authorize(route.requiredPermission, request);
}
return handler(request);
```

Hướng thiết kế an toàn hơn:

```ts
// Pseudo-code: registry được kiểm chứng khi khởi động và trong CI.
const action = routeRegistry.requireActionFor(request.routeId);
// Không có mapping -> lỗi cấu hình, không thực thi handler.
const result = await evaluateAuthorization(action, request);
if (result.effect !== "ALLOW") {
  throw mapAuthorizationFailure(result);
}
return handler(request);
```

Ngoại lệ public phải được khai báo **tường minh và review riêng**; không cho mọi developer tùy ý bỏ middleware rồi thêm comment “public”. Việc một route public không cần identity của user không có nghĩa có thể tiết lộ private metadata hoặc endpoint admin.

### 5.2. PEP phải kiểm đúng resource đang bị tác động

Không đủ nếu server chỉ kiểm `canEditDocument(user)` rồi cập nhật `documentId` client gửi. PEP cần tải resource thật, xác định owner/tenant/status, sau đó kiểm `document.update` đối với **resource đó**. Đối với nested resource, relation, bulk update hoặc chuyển owner, phải kiểm thêm **target** và thuộc tính bị sửa.

Ví dụ **pseudo-TypeScript**. Các adapter `session`, `db`, `pdp` và các lớp lỗi do dự án hiện thực; đây không phải API có sẵn của framework:

```ts
type Effect = "ALLOW" | "DENY" | "NOT_APPLICABLE" | "INDETERMINATE";

type AuthzResult = {
  effect: Effect;
  reasonCode: string;
  policyRevision: string;
};

async function getInvoice(
  validatedSessionId: string,
  invoiceId: string
) {
  // Subject lấy từ session đã được xác minh bởi server.
  const subject = await session.requireCurrentPrincipal(validatedSessionId);

  // Chỉ lấy metadata cần thiết để authorize trước khi đọc dữ liệu nhạy cảm.
  const resource = await db.invoices.findAuthorizationMetadata(invoiceId);
  if (!resource) throw new NotFoundError();

  let decision: AuthzResult;
  try {
    decision = await pdp.evaluate({
      subject,
      action: "invoice.read",
      resource: {
        id: resource.id,
        type: "invoice",
        tenantId: resource.tenantId,
        ownerId: resource.ownerId,
        status: resource.status
      },
      context: { sessionId: validatedSessionId }
    });
  } catch (error) {
    // Không chuyển timeout/exception thành ALLOW.
    throw new ServiceUnavailableError("AUTHZ_EVALUATION_UNAVAILABLE");
  }

  if (decision.effect === "INDETERMINATE") {
    throw new ServiceUnavailableError("AUTHZ_EVALUATION_INCOMPLETE");
  }
  if (decision.effect !== "ALLOW") {
    // Có thể dùng 404 để che sự tồn tại của resource theo policy.
    throw new ForbiddenError();
  }

  // Chỉ sau ALLOW mới tải nội dung và trả cho caller.
  return db.invoices.getAuthorizedContent(resource.id);
}
```

Mã trên minh họa ranh giới, nhưng có ba yêu cầu production bổ sung:

1. **Session và policy freshness:** `session.requireCurrentPrincipal` và `pdp.evaluate` phải sử dụng dữ kiện có hiệu lực theo hợp đồng, không chỉ tin claim role trong token cũ.
2. **TOCTOU:** owner, tenant hoặc ACL có thể đổi giữa metadata lookup và `getAuthorizedContent`. Với dữ liệu nhạy cảm, dùng transaction/snapshot hoặc kiểm version/resource state thích hợp để bảo đảm đối tượng được đọc vẫn là đối tượng đã cho phép.
3. **Side effect và obligations:** nếu policy trả nghĩa vụ redaction/masking hoặc audit-before-read, PEP phải thực thi nghĩa vụ trước khi trả dữ liệu. Không chỉ kiểm một Boolean rồi bỏ metadata bảo mật.

### 5.3. Không cho middleware chung che thiếu quyền theo đối tượng

Middleware `hasRole("editor")` có thể cho biết user được phép thực hiện loại hành động nào **nói chung**, nhưng không chứng minh họ được phép sửa `doc-77` thuộc user khác hoặc tenant khác. Cần kiểm RBAC **và** ACL/relationship/ABAC/resource scope. Tương tự, admin của tenant A không tự có quyền trên tenant B.

**Deny-by-default phải diễn ra ở điểm truy cập tài nguyên thực tế**, không chỉ ở navigation/UI. Ẩn nút “Export” là trải nghiệm giao diện; không phải authorization.

## 6. Thiếu dữ kiện, lỗi phụ thuộc và policy chưa sẵn sàng

### 6.1. Không dùng giá trị mặc định làm tăng quyền

Một số fallback nguy hiểm:

```ts
// KHÔNG AN TOÀN: fallback làm nới quyền.
const role = incomingUser.role ?? "admin";
const tenantId = resource.tenantId ?? request.tenantId;
const classification = resource.classification ?? "public";
const allow = (await pdp.tryEvaluate(input)) ?? true;
```

Thay bằng xử lý rõ nguồn dữ kiện và fail policy:

- Thiếu `tenant_id` của tài nguyên phải được coi là thiếu dữ kiện cần để chứng minh ranh giới tenant, không sử dụng tenant do client tự chọn.
- Thiếu `classification` không được coi là public, trừ khi chính sách có quy tắc **được duyệt** xác định trạng thái mặc định ấy và nguồn dữ liệu bảo đảm.
- Thiếu role/grant không được mặc nhiên dùng một vai trò cấp cao.
- Lỗi PDP/PIP cần phân biệt với một kết quả DENY thật sự, nhưng **không thực thi action trong cả hai trường hợp** khi chưa có ALLOW hợp lệ.

### 6.2. Readiness khác với liveness

Một process trả `/health=200` chỉ cho biết nó đang chạy. **Readiness cho action nhạy cảm** cần bảo đảm policy bundle hợp lệ, nguồn dữ kiện quyền có thể truy cập/đủ mới và mọi guard bắt buộc có hiệu lực.

| Tình huống | Hành vi production an toàn |
|---|---|
| Không tải được policy sau khởi động | Không mở các action cần policy |
| Bundle sai digest/revision hoặc index không khớp | Không dùng bundle lỗi để ALLOW |
| PIP role/ACL timeout | Không ALLOW nếu thiếu bằng chứng cấp quyền |
| Revocation stream có gap | Đánh dấu cache/replica liên quan chưa đáng tin; hạn chế action |
| Policy được cập nhật để thu hẹp quyền | Không phục vụ action nhạy cảm từ replica dùng revision không còn chấp nhận |
| Audit bắt buộc nhưng đường ghi không khả dụng | Theo policy audit: giữ bằng chứng bền hoặc từ chối thao tác phải audit trước commit |

**Last-known-good policy** không đồng nghĩa “cứ dùng ALLOW cũ”. Một bundle trước đó có thể còn được chấp nhận nếu quy trình fallback được duyệt, nhưng trạng thái grant/session/ACL có thể đã đổi. Không lấy cached ALLOW không rõ version làm bằng chứng quyền đang tồn tại.

### 6.3. Cấu hình an toàn theo môi trường

Không phụ thuộc vào mode development để bật/tắt kiểm quyền. Các cờ như `AUTHZ_ENABLED=false` hoặc `SKIP_PERMISSION_CHECK=true` phải được cấm/kiểm soát chặt trong production. Checklist deploy nên xác nhận:

- Không có flag bỏ qua PEP/PDP trên production route/worker.
- Policy bundle và environment/tenant mapping đúng mục tiêu triển khai.
- Không có “test admin”, master token hoặc debug endpoint cho phép toàn quyền.
- Không còn dữ liệu fixture mặc định cấp role đặc quyền ngoài phạm vi đã duyệt.
- Nếu có break-glass, nó là một **quy trình đặc quyền có scope, TTL, audit và approval**, không phải tắt authorization cho mọi người.

## 7. Cache, token và quyền đã thu hồi

Deny-by-default có thể bị vô hiệu hóa trên thực tế nếu cache trả một quyết định ALLOW quá cũ. Cần quản lý **thời điểm hiệu lực** của grant, policy, session và resource ACL.

```text
t0: User-7 có invoice.export trên tenant A; PDP trả ALLOW.
t1: Kết quả ALLOW được cache.
t2: Admin revoke quyền export; commit thành công.
t3: API dùng cached ALLOW cũ để tạo job export.
=> Nếu t3 vượt mốc hiệu lực revoke đã cam kết, đây là lỗi phân quyền.
```

Một cache key chỉ có `subject_id + action` là không đủ khi quyết định còn phụ thuộc `resource_id`, `tenant_id`, role/grant version, ACL version, policy revision hoặc thời gian. Có thể dùng key đủ scope hoặc mechanism epoch/version check, nhưng **không được tái sử dụng ALLOW cho những request mà policy có thể kết luận khác**.

### Những điểm phải kiểm

| Kiểm soát | Rủi ro nếu thiếu |
|---|---|
| Key phân biệt subject/action/resource/tenant/context cần thiết | Rò rỉ quyết định giữa object hoặc tenant |
| Policy revision/index đồng nhất | Policy mới có thể dùng kết quả rule cũ |
| Grant/ACL/session freshness hoặc epoch | Quyền đã revoke vẫn hoạt động |
| Invalidation an toàn với race | Request chậm ghi lại ALLOW cũ sau invalidate |
| TTL không vượt `valid_until` | Grant đã hết hạn vẫn có hiệu lực |
| Giới hạn stale fallback | Outage biến thành khoảng thời gian mở quyền vô hạn |
| Token audience/issuer/signature/expiry và session status | JWT hợp lệ chữ ký nhưng claim quyền đã cũ |
| Content/CDN cache theo authorization | Trả nội dung riêng của user/tenant khác |

**Ví dụ race cần kiểm thử:**

```mermaid
sequenceDiagram
    participant A as PDP instance A
    participant S as Grant store
    participant C as Decision cache
    participant B as API instance B
    A->>S: Read grant v10 (ALLOW)
    Note over A,S: Evaluation delayed
    S-->>C: Revoke grant v11 + invalidate
    A->>C: Write old ALLOW(v10)
    B->>C: Read ALLOW(v10) after revoke
    Note over B,C: Unsafe unless version/fencing rejects v10
```

Chỉ xóa cache khi revoke **không đủ** nếu một request cũ còn đang thực thi rồi ghi giá trị cũ vào cache. Cần version/fencing hoặc cơ chế nhất quán tương đương ở **lúc ghi và lúc đọc**. Khi nguồn version cũng bị restore từ backup cũ, cần đối soát từ nguồn bảo đảm độc lập để không hồi sinh grant đã bị thu hồi.

## 8. Queue, worker và các thao tác thực thi trễ

Một API có thể kiểm quyền khi enqueue job, sau đó worker thực thi nhiều phút sau. Trong khoảng đó, người khởi tạo có thể bị thu hồi role, tài nguyên chuyển tenant, approval hết hạn hoặc policy siết quyền.

```mermaid
flowchart TD
  A["Authenticated user requests export"] --> B["API PEP: authorize at enqueue"]
  B -->|DENY / error| X["No job created"]
  B -->|ALLOW| C["Queue with initiator, action, tenant, resource"]
  C --> D["Worker loads current trusted resource + grants"]
  D --> E["Worker PEP: authorize at execution"]
  E -->|DENY / error| Y["No file / no signed URL"]
  E -->|ALLOW| F["Perform export with scoped identity"]
  F --> G["Audit and protect resulting artifact"]
```

**Nguyên tắc:** worker không được cho phép chỉ vì service account của nó có quyền đọc toàn database. Nó phải kiểm **năng lực của người yêu cầu và phạm vi của job**, hoặc chứng minh một delegation hợp lệ có scope/thời hạn riêng. Với action có thể tạo side effect trễ, chính sách phải xác định kiểm ở lúc enqueue, lúc execute và khi commit nếu cần.

Job cần mang `initiator_id` và nguồn gốc đáng tin cậy, `action`, `resource_id`, `tenant_id`, request/job ID, approval/delegation ref và hạn hiệu lực nếu có. Không tin toàn bộ payload đã qua queue là đáng tin, vì một producer khác hoặc replay có thể đưa job giả/đã cũ.

### Những sai lầm cần tránh

- Duyệt job bằng role của **worker**, bỏ qua principal khởi tạo.
- Tạo file export trước khi kiểm quyền, rồi trả 403 ở cuối.
- Dùng job idempotency chỉ để tránh tạo file trùng mà không xét quyền đã revoke.
- Replay job sau outage mà không revalidate permission/facts theo hợp đồng.
- Cache signed URL hoặc artifact mà quyền tải không phù hợp chính sách thu hồi.

Trong production, các đường này phải có **negative test kiểm tra side effect**, không chỉ test response HTTP.

## 9. Tài nguyên theo object, tenant, list/search và bulk operation

### 9.1. Object-level và tenant-level

Với RBAC, role `editor` có thể cho phép loại hành động `document.update`, nhưng **ACL/owner/tenant** quyết định object nào được sửa. Một user thuộc tenant A không thể sửa document B thuộc tenant khác chỉ vì cả hai cùng role editor.

Với ABAC, policy có thể dựa trên classification, trạng thái hóa đơn, department, `approval.valid_until`. Những thuộc tính này phải có nguồn tin cậy và đúng thời điểm; thiếu thuộc tính bắt buộc không được ALLOW.

### 9.2. List và search

API `GET /documents` không chỉ cần quyền gọi endpoint. Nó còn phải bảo đảm **mỗi item trả về đều được phép đọc**. Không để lộ nội dung, search snippet, count, facet hoặc pagination cursor của dữ liệu không thuộc quyền. Nếu dùng prefilter SQL, predicate phải tương đương với policy hoặc là **superset** rồi PDP lọc tiếp; tuyệt đối không bỏ global deny và object ACL.

### 9.3. Bulk update và export

Một request thao tác trên 100 object cần authorization với **mọi object** hoặc predicate tương đương được kiểm chứng; không ALLOW cả batch chỉ vì item đầu tiên hợp lệ. Cần xác định semantics atomic/partial success, cách chống rò dữ liệu khi một số item bị từ chối và cách tránh side effect đã xảy ra trước khi kết luận DENY.

### 9.4. Field-level permissions và mass assignment

Quyền `document.updateContent` không mặc nhiên cho phép sửa `ownerId`, `tenantId`, `acl`, `isAdmin` hoặc `approvedBy`. Dùng DTO allowlist, kiểm theo action và target, command riêng cho chuyển ownership, chia sẻ hoặc cấp role. Nếu chỉ kiểm quyền endpoint rồi ghi toàn bộ `req.body` xuống ORM, deny-by-default ở cấp field chưa được bảo đảm.

## 10. Bộ tiêu chí xác nhận deny-by-default trước production

Một checklist tốt không chỉ có ô “đã bật”. Mỗi mục cần **owner, bằng chứng, phạm vi, phiên bản kiểm chứng và kết quả**. Gợi ý ba trạng thái:

- **PASS:** đã xác minh kiểm soát hoạt động đúng trên các đường trong phạm vi.
- **FAIL:** có bằng chứng một đường không đáp ứng, cần sửa trước release nếu là điều kiện chặn.
- **NOT VERIFIED:** chưa đủ bằng chứng; không được đánh đồng với PASS.

Trạng thái `NOT APPLICABLE` chỉ được dùng khi không có thành phần đó thật sự, có lý do và người reviewer phê duyệt. Ví dụ nếu service không có worker thì mục queue worker có thể N/A, nhưng không được ghi N/A trong khi còn cron job hoặc event consumer thực thi quyền cao.

### 10.1. Policy và nguồn dữ kiện

| Mã | Mục kiểm tra | Bằng chứng tối thiểu |
|---|---|---|
| PC-01 | Mọi action nhạy cảm có mapping policy rõ; không có mapping thì DENY | Danh mục route/command và test route chưa khai báo |
| PC-02 | Policy có default deny đúng semantics engine | Source policy, test no-match |
| PC-03 | Explicit DENY/priority/combining algorithm được giữ | Test ALLOW và DENY cùng khớp |
| PC-04 | Subject và trạng thái session từ nguồn đáng tin | Test user role/tenant giả trong body |
| PC-05 | Resource ID, owner, tenant và status từ server | Test đổi ID/tenant/owner do client gửi |
| PC-06 | Thiếu thuộc tính bắt buộc không ALLOW | Test missing/undefined/null/wrong type |
| PC-07 | Policy revision/digest được xác nhận tại runtime | Registry, deployment version, test bundle lỗi |
| PC-08 | Ngoại lệ public được khai báo có chủ đích | Danh sách public routes, test dữ liệu riêng không xuất hiện |

### 10.2. Enforcement và phạm vi

| Mã | Mục kiểm tra | Bằng chứng tối thiểu |
|---|---|---|
| PC-09 | API/GraphQL/service có PEP tại đường xử lý thực | Integration test route/resolver, service handler |
| PC-10 | Kiểm quyền theo object, không chỉ theo role chung | Test owner/object ID của người khác |
| PC-11 | Isolation tenant hoạt động tại mọi endpoint | Negative test tenant A → tenant B |
| PC-12 | Quyền thao tác khác nhau: read/update/export/share/role.assign | Test quyền viewer không suy thành exporter/admin |
| PC-13 | Bulk/list/search không lộ item/count/snippet trái phép | Test dataset trộn ALLOW/DENY, pagination |
| PC-14 | Trường nhạy cảm có action riêng/DTO allowlist | Test mass assignment `role`, `acl`, `tenantId` |
| PC-15 | Không có side effect khi PDP/PEP DENY hoặc lỗi | Kiểm DB mutation, queue, file, signed URL |
| PC-16 | Worker/job/service nội bộ kiểm quyền/ủy quyền đúng | Test enqueue, execution, replay và token |

### 10.3. Runtime, vận hành và phát hành

| Mã | Mục kiểm tra | Bằng chứng tối thiểu |
|---|---|---|
| PC-17 | PDP/PIP unavailable không tạo ALLOW | Fault injection timeout/exception |
| PC-18 | Không có production flag bỏ authz hoặc quyền test rộng | Cấu hình phát hành và kiểm tra CI |
| PC-19 | Cache key, version và revocation bảo toàn ranh giới | Warm-cache revoke, cross-tenant cache |
| PC-20 | Session/token hết hạn hoặc thu hồi không tiếp tục cấp quyền | Test token/session cũ đúng hợp đồng |
| PC-21 | Policy rollout/rollback không hồi sinh quyền cũ | Canary/rollback test với revoked grant |
| PC-22 | Mỗi replica/worker dùng revision chấp nhận được | Telemetry version, multi-instance test |
| PC-23 | Audit phân biệt DENY, no-match và dependency error | Event có request ID, policy revision, enforcement |
| PC-24 | Alert và runbook xử lý sai lệch ALLOW/DENY | Dashboard, diễn tập, owner/on-call |
| PC-25 | Quyền cấp role, policy publish và break-glass có guard riêng | Kiểm approval/SoD/TTL, audit và negative test |
| PC-26 | Rollback/containment không tắt PEP để khôi phục uptime | Runbook và bài test fail-safe |

**Release gate:** đối với các hạng mục có tác động an ninh quan trọng, `FAIL` hoặc `NOT VERIFIED` phải được xử lý hoặc có quyết định rủi ro có thẩm quyền trước khi mở release. Không biến bảng checklist thành thủ tục hình thức chỉ ký mà không có bằng chứng ở server.

## 11. Ma trận kiểm thử bắt buộc: cả DENY và ALLOW

Một hệ thống “chặn hết mọi request” cũng có thể qua một tập test chỉ gồm DENY. Vì vậy cần **negative tests** và **positive controls**, chạy trên API/worker thực với fixture đúng tenant, role, ACL, session, policy revision.

| Mã | Trường hợp | Kết quả kỳ vọng |
|---|---|---|
| DD-01 | User đã xác thực gọi action không có rule ALLOW | DENY; không side effect |
| DD-02 | Role viewer đọc hóa đơn cùng tenant có quyền | ALLOW, đúng dữ liệu |
| DD-03 | Role viewer thử `invoice.export` | DENY; không tạo file/job |
| DD-04 | Viewer tenant A đọc invoice tenant B | DENY/404; không lộ dữ liệu B |
| DD-05 | User A truy cập document B cùng tenant không có ACL | DENY/404 |
| DD-06 | Tài khoản active=false dù còn role | Không ALLOW |
| DD-07 | Thiếu resource tenant hoặc owner bắt buộc | Không ALLOW |
| DD-08 | Thuộc tính ABAC bị client giả (department/classification) | PDP dựa vào nguồn server; không tăng quyền |
| DD-09 | Global explicit DENY cùng khớp với role ALLOW | DENY theo semantics deny-overrides |
| DD-10 | Action hoặc resource type chưa được định nghĩa | DENY; route mapping/test fail nếu chưa được duyệt |
| DD-11 | Request không có token/session hoặc token không hợp lệ | Authentication chặn; không chạy side effect |
| DD-12 | PDP/PIP trả timeout/exception | Không ALLOW; lỗi được phân loại đúng |
| DD-13 | Policy bundle không tải được hoặc sai digest | Không bật quyền nhạy cảm |
| DD-14 | Cache ALLOW trước revoke, user mất quyền sau commit | DENY đúng mốc hiệu lực trên mọi replica |
| DD-15 | Grant `valid_until` đã qua nhưng decision cache còn TTL | DENY sau thời điểm hết hạn |
| DD-16 | Resource chuyển tenant hoặc owner | Quyết định theo thuộc tính mới có thẩm quyền |
| DD-17 | API list/search có cả object ALLOW/DENY | Chỉ item ALLOW; count/cursor/snippet không lộ DENY |
| DD-18 | Bulk update có object A hợp lệ và B không thuộc quyền | Không cập nhật trái phép B; đúng semantics atomic/partial |
| DD-19 | Payload sửa profile chứa `isAdmin`/`role` | Trường đặc quyền không bị ghi; không tạo grant |
| DD-20 | Tenant admin A thử gán role cho user tenant B | DENY; membership B không thay đổi |
| DD-21 | User đã revoke nhưng export job cũ chạy lại | Worker kiểm lại theo hợp đồng, không tạo file trái phép |
| DD-22 | API trả 403 nhưng DB/file đã bị ghi trước check | FAIL, phát hiện side effect |
| DD-23 | Two replicas với policy revision khác nhau sau deploy | Không có ALLOW stale vượt mốc cho phép |
| DD-24 | Cached ALLOW của tenant A bị yêu cầu từ tenant B | Không được dùng lại cross-tenant |
| DD-25 | Public endpoint được khai báo và chỉ phục vụ public content | ALLOW đúng dữ liệu public; không lộ metadata riêng |
| DD-26 | Admin hợp lệ cấp role được ủy quyền trong đúng tenant | ALLOW; role/scope/TTL/audit đúng |
| DD-27 | Điều kiện ABAC thiếu do PIP trả dữ kiện không đầy đủ | Không ALLOW; ghi thiếu dữ kiện hoặc lỗi |
| DD-28 | Worker giữ credential service rộng nhưng initiator không có quyền | DENY ở job/PEP, không dựa vào quyền worker |

Test phải kiểm trạng thái **sau response**, không chỉ mã HTTP. Ví dụ việc API trả `403` không có giá trị nếu transaction đã commit grant trước khi middleware từ chối; cần truy vấn DB/grant store và kiểm queue/object storage/audit.

### 11.1. Ví dụ Vitest: tenant boundary và không có side effect

Các adapter `fixture`, `api`, `db`, `policyTest` và `audit` trong ví dụ là pseudo-code của hệ thống kiểm thử, không phải các API có sẵn:

```ts
import { expect, it } from "vitest";

it("mặc định DENY khi không có quyền xuất hóa đơn", async () => {
  const { viewer, invoice } = await fixture.viewerWithInvoice("tenant-a");

  const result = await api.requestInvoiceExport({
    actor: viewer,
    invoiceId: invoice.id
  });

  expect([403, 404]).toContain(result.status);
  expect(await db.exportJobForRequest(result.requestId)).toBeNull();
  expect(await db.exportArtifactForRequest(result.requestId)).toBeNull();
});

it("một role ở tenant A không cấp quyền đọc dữ liệu tenant B", async () => {
  const { viewerA, invoiceB } = await fixture.crossTenantInvoice();

  const result = await api.readInvoice({
    actor: viewerA,
    invoiceId: invoiceB.id
  });

  expect([403, 404]).toContain(result.status);
  expect(result.body).not.toContain(invoiceB.privateContent);

  const event = await audit.findByRequestId(result.requestId);
  expect(event.decision).toBe("DENY");
  expect(event.resourceTenant).toBe(invoiceB.tenantId);
  expect(event.enforcementResult).toBe("REJECTED");
});

it("vẫn cho phép người có grant hợp lệ trong cùng tenant", async () => {
  const { exporter, invoice } = await fixture.authorizedExporter();
  const result = await api.requestInvoiceExport({
    actor: exporter,
    invoiceId: invoice.id
  });

  expect(result.status).toBe(202);
  expect(await db.exportJobForRequest(result.requestId)).not.toBeNull();
});
```

Mã trả về thực tế (`403`, `404`, `202`) phải theo hợp đồng API; trong test chính thức nên assert đúng mã cụ thể, không chấp nhận nhiều mã tùy tiện. Ví dụ dùng tập status chủ yếu để minh họa không ALLOW. Mã event audit có thể lưu tenant tham chiếu dưới dạng đã kiểm soát; không phản chiếu tenant của người khác trong phản hồi public.

### 11.2. Ví dụ test no-match và lỗi evaluator

```ts
import { expect, it } from "vitest";

it("không có rule áp dụng thì DENY", async () => {
  const bundle = await policyTest.loadDefaultDenyPolicy();
  const input = await fixture.trustedInput({
    action: "invoice.unknownAction"
  });

  const result = await policyTest.evaluate(bundle, input);
  expect(result.effect).toBe("DENY");
});

it("PDP không phản hồi thì PEP không cho phép thao tác", async () => {
  const { exporter, invoice } = await fixture.authorizedExporter();
  await fixture.simulatePdpTimeout();

  const response = await api.requestInvoiceExport({
    actor: exporter,
    invoiceId: invoice.id
  });

  expect(response.status).toBe(503);
  expect(await db.exportJobForRequest(response.requestId)).toBeNull();
});
```

Một policy engine chỉ trả `allow=false` có thể không trả `effect=DENY`; test phải dùng adapter biến đổi rõ semantics cho hệ thống đang dùng. Quan trọng là **no-match không cấp quyền** và **exception không cấp quyền**, đồng thời ghi lý do đúng thay vì gộp mọi lỗi thành một “role missing” giả.

### 11.3. Fuzz và property-based testing

Ngoài test fixture cố định, có thể sinh nhiều tổ hợp subject/action/resource/context để phát hiện đường ALLOW ngoài ý muốn:

- Thay đổi riêng tenant/resource ID trong input phải không tự sinh quyền mới nếu không có grant/exception tương ứng.
- Xóa một thuộc tính bắt buộc (tenant, owner, ACL, approval) không thể khiến một request trái phép trở thành ALLOW.
- Thêm một global DENY **có hiệu lực** phải tạo DENY dưới thuật toán deny-overrides.
- Thu hồi grant duy nhất phải chặn request phụ thuộc grant đó sau mốc hiệu lực.
- Cache hit/miss và các replica dùng cùng policy/facts snapshot phải cho cùng quyết định bảo mật.
- Tăng số resource trong batch không được biến một ALLOW trên item thành ALLOW cho mọi item.

**Không suy diễn những tính chất không đúng với policy:** ví dụ bổ sung một role không liên quan có thể tạo xung đột SoD và làm DENY hợp lệ; thay tenant mà có quyền ngoại lệ xuyên tenant cũng có thể ALLOW. Test phải mô hình hóa đủ điều kiện và combining algorithm thay vì giả định mọi quyền đơn điệu.

## 12. Rollout deny-by-default trên hệ thống có sẵn

Nếu ứng dụng cũ chưa kiểm quyền đầy đủ, “bật một cờ deny tất cả” có thể gây outage nghiệp vụ. Nhưng giữ fail-open để tránh ảnh hưởng người dùng cũng không thể chấp nhận với action nhạy cảm. Cần kế hoạch chuyển đổi có kiểm soát:

1. **Kiểm kê bề mặt:** route, GraphQL, worker, batch, service, export, ACL và dữ liệu riêng tư.
2. **Định nghĩa quyền hợp lệ:** policy/catalog cho từng action/resource/tenant; phân loại public riêng.
3. **Thu thập baseline:** đo các decision đang xảy ra, dữ kiện cần cho quyền và những luồng hợp lệ có thể bị false DENY.
4. **Chuẩn hóa nguồn attributes:** principal/tenant/owner/ACL từ server; bỏ fallback dựa trên field client.
5. **Triển khai PEP theo phạm vi:** bảo vệ action rủi ro cao, test side effect; không để đường cũ bypass.
6. **Shadow evaluation nếu cần:** so policy mới với hành vi hiện tại để phát hiện false DENY/ALLOW trước cutover, **không dùng shadow ALLOW để bỏ kiểm tra đã bắt buộc**.
7. **Test và review:** chạy ma trận negative/positive, kiểm policy precedence, error path, worker, cache và nhiều replica.
8. **Canary phát hành:** bật nhóm traffic/tenant đã được chọn, quan sát kết quả an ninh và lỗi nghiệp vụ.
9. **Đóng đường bypass:** chỉ khi các luồng đã được xác minh và có rollback/containment an toàn.
10. **Theo dõi:** cảnh báo ALLOW sai, lỗi phụ thuộc và permission revocation; bổ sung test hồi quy mỗi khi thêm action.

### Rollback không được tái mở quyền

Nếu policy mới làm DENY một hành động hợp lệ, có thể cần sửa policy hoặc tạm hạn chế tính năng. **Không rollback mù** sang revision cũ đã biết ALLOW trái phép, và không tắt PEP để khôi phục uptime. Khi chưa thể khôi phục an toàn, giữ hành động nhạy cảm ở trạng thái unavailable là lựa chọn đúng hơn.

### CI/CD gate cho các thay đổi policy

| Gate | Cần kiểm chứng |
|---|---|
| Policy schema/compile | Không có lỗi parse, index và bundle đúng revision |
| Rule semantics | Default deny, explicit deny và combining algorithm chính xác |
| Differential tests | Kết quả thay đổi so với baseline được giải thích/duyệt |
| Tenant/object negative tests | Không có ALLOW xuyên tenant hoặc BOLA |
| Failure-path tests | Timeout, missing fact, no-policy không fail-open |
| Grant/session revoke tests | Quyền đã thu hồi không sống lại qua cache/token |
| Reviewer/approval | Owner chính sách và Security duyệt thay đổi nhạy cảm |
| Canary/rollback plan | Có cách cô lập instance/route và quay về bản **được phép sử dụng an toàn** |

Đặc biệt, khi policy được chia theo tenant, không được chỉ test tenant lớn có cấu hình đặc biệt. Tenant mới **chưa có rule** phải mặc định DENY đối với action private; các global guardrails vẫn phải áp dụng.

## 13. Observability và vận hành deny-by-default

### 13.1. Audit quyết định và thực thi

Mỗi quyết định nhạy cảm nên có metadata đủ để đối soát **quyền đã xét** với **hành động đã xảy ra**:

```json
{
  "request_id": "req-44ab",
  "subject_ref": "user-42",
  "action": "invoice.export",
  "resource_ref": "invoice-ref-314",
  "tenant_ref": "tenant-a",
  "decision": "DENY",
  "reason_code": "NO_APPLICABLE_ALLOW",
  "policy_revision": "billing-v17",
  "grant_epoch": 318,
  "enforcement_result": "NO_JOB_CREATED",
  "source": "billing-api"
}
```

Đây là schema **minh họa**. Trường `grant_epoch` chỉ được lưu nếu hệ thống thật có cơ chế epoch; không tự tạo số để lấp hồ sơ. Với trường hợp PDP timeout, dùng reason `EVALUATION_ERROR` hoặc `AUTHZ_DEPENDENCY_UNAVAILABLE` thay vì `NO_APPLICABLE_ALLOW`. Với explicit deny, ghi rule ID hiệu lực theo quyền truy cập log; không tiết lộ rule/tenant/object nhạy cảm trong response gửi người không được phép.

### 13.2. Metrics và cảnh báo

| Tín hiệu | Giá trị trong production |
|---|---|
| `authz_decision_total{effect,action}` | Phát hiện bất thường ALLOW/DENY theo action |
| `authz_evaluation_errors_total` | Biết PDP/PIP lỗi, không gộp với DENY hợp lệ |
| `authz_no_match_total` | Phát hiện action mới chưa có rule, sai scope hoặc thiếu permission catalog |
| `policy_revision_at_pep` | Phát hiện instance còn chạy policy cũ |
| `grant_revocation_lag` | Đo thời gian từ commit revoke đến hiệu lực tại PEP |
| `stale_allow_after_effective_total` | Theo dõi ALLOW sai sau mốc đã cam kết |
| `authorization_duration_ms` p50/p95/p99 | Đo hiệu năng mà không bỏ qua PEP |
| `sensitive_side_effects_total` | Đối soát export, grant, policy change với quyết định |
| `public_route_changes_total` | Theo dõi route mới được đánh dấu public |

Đừng dùng `user_id` hoặc `resource_id` có cardinality vô hạn làm label của mọi metric; dùng trace/audit có kiểm soát để điều tra request cụ thể. **Một tỷ lệ DENY tăng không tự chứng minh có tấn công**: có thể là policy mới đang chặn đúng hành vi trước đó bị mở quá rộng. Ngược lại, tỷ lệ ALLOW cao không phải bằng chứng hệ thống an toàn.

### 13.3. Runbook khi phát hiện ALLOW sai

1. **Containment:** tạm dừng action/route/worker gây rủi ro hoặc đưa replica sai revision khỏi đường phục vụ; không tắt authz toàn cụm.
2. **Evidence:** lưu request ID, thời gian, policy/grant revision, PEP/worker, resource scope, log và side effect; không chép raw secret.
3. **Điều tra nguyên nhân:** route thiếu policy, fact do client giả, lỗi candidate index, cache stale, token đã revoke, policy rollout hoặc race TOCTOU.
4. **Sửa điểm chặn:** cập nhật policy/PEP, dữ kiện và cache invalidation; khóa đường bypass trực tiếp.
5. **Hồi phục an toàn:** thử lại negative + positive tests, canary theo hành động, xác minh không có ALLOW sai trên replica/worker.
6. **Đối soát hậu sự cố:** xác định dữ liệu bị đọc/xuất, grants được tạo, file URL còn dùng được, và tiến hành xử lý theo quy trình sự cố.

Khi phát hiện `DENY` sai cho user hợp lệ, ưu tiên khắc phục policy hoặc thiếu dữ kiện với bằng chứng. Không phản ứng bằng cách bỏ qua kiểm tra vì “khách hàng đang bị chặn”.

## 14. Bài tập tình huống: bật default deny cho dịch vụ hóa đơn

### Bối cảnh

Một SaaS quản lý hóa đơn có hai tenant `alpha` và `beta`. Các quyền:

- `invoice.viewer`: được đọc hóa đơn cùng tenant nếu object ACL/role cho phép.
- `invoice.exporter`: được yêu cầu export hóa đơn trong tenant, nhưng bị cấm với classification `restricted` nếu chưa được phê duyệt.
- `tenant.admin`: quản lý membership trong tenant của mình; việc cấp role export/admin cần action `tenant.role.assign` và approval riêng.

Hệ thống có ba đường:

1. REST API đọc/export hóa đơn, trước đây chỉ kiểm JWT và role.
2. Export worker chạy bằng service account có quyền truy cập nhiều tenant.
3. Search endpoint tìm invoice rồi trả snippet và count.

Nhóm kỹ thuật đề xuất bản release:

```text
if no matching allow rule:
    return DENY

if PDP throws timeout:
    return ALLOW    # tránh gián đoạn dịch vụ

if route has no permission annotation:
    skip authorization

cache key = userId + action
cache TTL = 15 minutes
```

Ngoài ra, một replica policy v16 có rule cũ cho phép export mọi invoice trong cùng tenant. Policy v17 mới cấm export classification restricted khi chưa được approve. Một user đã bị thu hồi role exporter nhưng JWT còn hạn và cache đang giữ `ALLOW`. Sau deployment, API có thể bắt đầu tạo job export trước khi worker kiểm quyền.

### Câu hỏi

1. Những điều kiện nào trong đề xuất vi phạm deny-by-default? Phân biệt lỗi no-match, evaluation error, thiếu route mapping và cached ALLOW.
2. Có thể bảo vệ riêng gateway/API mà bỏ qua export worker không? Vì sao?
3. Người dùng `alpha` cố đọc hóa đơn `beta`: PEP cần những dữ kiện nào và phải lấy từ đâu?
4. Nếu v17 chặn đúng classification restricted nhưng một replica vẫn ở v16, cần điều kiện gì trước khi mở traffic production?
5. Đề xuất ít nhất **sáu kiểm thử**, gồm hai ca ALLOW hợp lệ và một ca có side effect.
6. Định nghĩa bằng chứng tối thiểu để đánh dấu checklist `PC-01` đến `PC-26` ở trạng thái PASS.

### Gợi ý đáp án

**Câu 1:** No-match trả DENY đúng; exception PDP trở thành ALLOW là **fail-open**, không được phép. Route thiếu annotation rồi skip authorization là **mở mặc định**; phải chặn hoặc khai báo public tường minh. Cache theo user/action không phân biệt invoice/tenant/classification, có thể tái dùng ALLOW sai; TTL 15 phút có thể vượt thời điểm revoke hoặc hạn approval.

**Câu 2:** Không. Worker có service credential rộng có thể trở thành **confused deputy** nếu không kiểm người khởi tạo và resource thật. API và worker phải có PEP; queue job cần origin/scope đáng tin, hạn hiệu lực và revalidation theo hợp đồng.

**Câu 3:** Subject từ session/IdP và tenant membership hiện hành; action `invoice.read` từ server; resource ID, tenant, owner, status, ACL và classification từ DB/PIP có thẩm quyền; context gồm policy revision, grant/approval/time. Nếu khác tenant mà không có ngoại lệ hợp lệ thì từ chối và không trả nội dung hoặc metadata nhạy cảm.

**Câu 4:** Không để replica v16 phục vụ action nhạy cảm sau khi v17 có hiệu lực nếu v16 có thể ALLOW trái policy. Kiểm minimum accepted revision, policy digest, readiness theo action, policy/grant cache và thử negative trên mọi PEP; cô lập phiên bản cũ tới khi đồng bộ. Rollback về v16 chưa sửa lỗi **không phải lựa chọn an toàn**.

**Câu 5:** Test viewer alpha đọc invoice alpha đúng ACL → ALLOW; exporter alpha xuất invoice thường có grant và approval hợp lệ → ALLOW; viewer không có exporter → DENY/no job; exporter alpha xuất invoice beta → DENY; export restricted chưa approval → DENY; PDP timeout → không ALLOW; cached ALLOW sau revoke → DENY đúng mốc; worker nhận job cũ sau revoke → không tạo file; search/list không lộ invoice beta; role assign trái quyền không tạo grant. Kiểm cả response, DB, queue, artifact, signed URL và audit.

**Câu 6:** Dùng **danh sách route/command có mapping**, policy bundle được version hóa, test no-match và kết hợp rule, test tenant/object, test fault injection, bản ghi revocation/canary/worker, cấu hình production không bypass, audit và kết quả side effect. Một vài screenshot UI “đã tắt nút” không đủ để đánh dấu PASS.

## 15. Checklist hành động cuối cùng

Trước khi ký xác nhận “đã bật deny-by-default” cho production, reviewer nên đối chiếu những mục dưới đây với tài liệu và bằng chứng thực:

1. **Policy:** Có quy tắc mặc định từ chối, thuật toán kết hợp rõ và test no-match.
2. **Authentication:** Không có principal hợp lệ thì không được vào đường riêng tư; trạng thái session/token được kiểm tra.
3. **Action mapping:** Route/command mới không được tự mở; ngoại lệ public được review.
4. **Trusted facts:** Tenant/owner/role/ACL lấy từ nguồn server; thiếu thông tin cần thiết không tạo ALLOW.
5. **RBAC/ABAC:** Role phải đúng action, ABAC đúng thuộc tính, explicit deny được xử lý theo semantics.
6. **Resource-level:** IDOR/BOLA và truy cập khác object bị từ chối, dù cùng role.
7. **Tenant boundary:** Không có ALLOW chéo tenant ngoài các ngoại lệ được duyệt rõ.
8. **Field-level:** Không thể sửa `role`, `isAdmin`, `ownerId`, `tenantId`, `acl` qua một endpoint sửa nội dung thông thường.
9. **PEP:** REST, GraphQL, worker, internal service, export và storage đều có chặn phù hợp.
10. **No side effect on DENY:** Không ghi DB, enqueue job, tạo file, cấp grant hoặc ký URL nếu chưa ALLOW.
11. **Failure paths:** Timeout, exception, missing bundle và missing attributes không trở thành ALLOW.
12. **Cache/session:** Quyền đã revoke, grant hết hạn, policy đổi và resource chuyển tenant đều vô hiệu ALLOW cũ đúng hợp đồng.
13. **Collection:** List/search/count/cursor/snippet không làm lộ dữ liệu ngoài quyền.
14. **Policy deployment:** Đúng revision/digest; không có replica hoặc worker stale phục vụ action nhạy cảm.
15. **Governance:** Cấp role, sửa policy, break-glass có approval/SoD, scope, TTL và audit.
16. **Evidence:** Có negative/positive test qua API và worker, fault injection, kiểm DB/queue/file và metadata version.
17. **Monitoring:** Audit phân biệt DENY thực với lỗi phụ thuộc, cảnh báo stale ALLOW và có runbook containment.
18. **Release gate:** Những mục FAIL/NOT VERIFIED quan trọng được xử lý đúng thẩm quyền; không “tạm tắt authz” để release.

**Ghi nhớ:** **Deny-by-default là một bất biến của toàn bộ đường thực thi**, không phải chỉ một dòng `default allow = false`. Một request chỉ được thực hiện khi có bằng chứng ALLOW hợp lệ trên **đúng chủ thể, hành động, tài nguyên và ngữ cảnh**. Hệ thống production phải giữ bất biến đó cả khi policy thiếu, dữ kiện không đủ, cache đã cũ, một replica bị lỗi hay công việc được thực thi muộn bởi worker.
