# Enforce tại gateway: thực thi phân quyền ở lớp biên API

Một hệ thống SaaS có API Gateway đứng trước các dịch vụ `report-service` và `billing-service`. Lan là thành viên tenant A, có quyền đọc báo cáo trong project P-10. Khi Lan gọi:

```http
GET /api/tenants/A/projects/P-10/reports/R-17
Authorization: Bearer <access-token>
```

Gateway xác minh token, nhận diện tuyến `GET /reports/:id`, ánh xạ thành action `report.read`, kiểm tra tenant membership và mới chuyển request đến dịch vụ phía sau. Nhưng nếu Lan thay `R-17` bằng ID báo cáo restricted thuộc P-20, việc Gateway đã cho qua **không chứng minh Lan được đọc tài nguyên đó**. Chỉ dịch vụ đã nạp R-17 và quyền cấp đối tượng thực mới biết đủ dữ kiện để đưa ra quyết định cuối cùng.

Ở chiều ngược lại, nếu backend có policy tốt nhưng gateway bỏ qua kiểm tra trên tuyến `POST /admin/roles/grant`, attacker có thể tăng số request không hợp lệ, khai thác những nhánh backend cũ chưa gắn kiểm tra hoặc gọi API nội bộ không được bảo vệ đúng cách. Vì vậy **enforcement tại gateway** và **enforcement tại service** phải bổ trợ cho nhau.

**Enforce tại gateway** là việc đặt một **Policy Enforcement Point (PEP)** ở lớp tiếp nhận request, xác minh danh tính/kết nối và áp các quyết định quyền đủ tin cậy trước khi chuyển lưu lượng đến backend. Gateway có thể loại sớm request chưa xác thực, sai tenant, sai action hoặc thiếu điều kiện truy cập ở mức tuyến. Gateway **không được tự suy rằng Permit ở biên là Permit cho mọi đối tượng và trường dữ liệu**.

Bài thuộc chương **Server-side enforcement** trong module `SECURITY_AUTHORIZATION_FUNDAMENTALS`: học cách phân quyền theo **subject–action–resource–context**, phân biệt **authentication** và **authorization**, kết hợp **RBAC, ABAC, object-level, tenant isolation**, quản lý policy, kiểm toán và kiểm thử lỗ hổng truy cập. Các đoạn TypeScript, SQL và YAML trong bài là **mã minh họa**; muốn đưa lên production cần hiện thực với framework, gateway, IAM và policy engine thực tế.

## 1. Gateway kiểm soát được gì và không kiểm soát được gì?

**API Gateway** có thể là reverse proxy, ingress controller, API management gateway, thành phần edge trong service mesh hoặc một lớp middleware có chức năng tương tự. Vị trí triển khai khác nhau, nhưng cùng mục tiêu: quyết định liệu **request có được đi qua một ranh giới** hay không.

| Kiểm soát | Gateway có thể làm tốt | Khi nào backend vẫn bắt buộc kiểm tra? |
| --- | --- | --- |
| **Authentication** | Xác minh access token, session hoặc client identity | Dịch vụ cần biết principal được tin cậy bằng cách nào |
| **Route/action** | Ánh xạ method + route thành permission thô | Action nghiệp vụ còn phụ thuộc resource/state |
| **Tenant context** | Kiểm tra user có membership tenant được chọn | Resource thực có thuộc tenant/project đó không? |
| **RBAC cấp tuyến** | Chặn user không có role để gọi endpoint admin | Role có hiệu lực trên đúng resource không? |
| **ABAC sẵn có ở biên** | Thời gian, loại client, assurance/MFA được xác minh | Nhãn tài liệu, owner, trạng thái, classification ở DB |
| **Quota/rate limiting** | Hạn chế tần suất request | Rate limit **không phải** quyết định cấp quyền |
| **Transport security** | TLS, mTLS, routing, hạn chế service ingress | Backend vẫn phải kiểm tra action/record và trust context |
| **Request validation** | Giới hạn kích thước, method, content type, route | Body field permissions, mass assignment, state machine |
| **Object-level** | Có thể kiểm tra nếu Gateway có dữ liệu thật, mới và đầy đủ | Thường backend phải đọc resource, ACL và tenant thực |
| **Field-level** | Có thể chặn endpoint chuyên biệt, thô | Phần lớn do service chọn field/DTO và chặn sort/filter/export |
| **Workflow/SoD** | Có thể chặn action không có quyền chung | Maker-checker, approval revision, hạn mức, state ở service |
| **Side effects** | Không forward request bị Deny | Service/worker kiểm tra trước commit và mỗi bước hậu kỳ |

**Nguyên tắc:** Gateway Permit thường có nghĩa “request **được phép đi tiếp để kiểm tra và xử lý**”, không có nghĩa “backend **bắt buộc phải thực hiện** action”.

Có thể hình dung:

```text
ALLOW cuối cùng =
  authentication hợp lệ
  AND gateway PEP cho qua
  AND service PEP cho đúng subject–action–resource–context
  AND các nghĩa vụ bắt buộc được thỏa
  AND thao tác còn hợp lệ tại mốc commit
```

Không được dùng logic `gatewayPermit OR servicePermit` cho action nhạy cảm. Một service không nên tin header `X-Authorized: true` là căn cứ bỏ qua mọi kiểm tra nghiệp vụ.

## 2. Sơ đồ trust boundary: hai lớp PEP

```mermaid
flowchart TD
    C["Client / Browser / Mobile"] --> G["API Gateway: PEP biên"]
    G --> AUTH["AuthN: verify token, session, service identity"]
    AUTH --> ROUTE["Route registry: method + canonical path -> action"]
    ROUTE --> PDPG["Gateway PDP / external authz"]
    PDPG -->|DENY / INDETERMINATE| STOP["Từ chối, không forward"]
    PDPG -->|PERMIT| IDCTX["Gắn context đã xác minh; xóa header giả mạo"]
    IDCTX -->|mTLS / internal channel| S["Report service: PEP nghiệp vụ"]
    S --> DB["Nạp report, project, tenant, ACL thực"]
    DB --> PDPS["Resource-aware policy decision"]
    PDPS -->|DENY / lỗi| NO["Không trả dữ liệu / không commit"]
    PDPS -->|PERMIT| ACT["Projection hoặc giao dịch được cấp quyền"]
    ACT --> AUD["Audit / outbox nghĩa vụ"]
    AUD --> RESP["Response an toàn"]
```

Các thành phần:

- **Authentication component** xác minh danh tính/chứng cứ. Xác thực thành công không tự cấp quyền tài nguyên.
- **Gateway PEP** chặn request không được Permit tại ranh giới biên.
- **Gateway PDP** tính quyết định dựa trên action/tuyến/membership/context tin cậy. Có thể là middleware nội bộ hoặc external authorization service.
- **Service PEP** kiểm tra quyền tại điểm biết đối tượng thật và trước việc đọc/trả/ghi.
- **Resource-aware PDP** xử lý RBAC, ABAC, ReBAC, quyền cấp đối tượng/field, trạng thái và tenant thực.
- **Audit** ghi ai yêu cầu gì, kết quả Gateway và kết quả service, không nhập nhằng “gateway allowed” với “nghiệp vụ đã thành công”.

Hai PDP có thể gọi **cùng policy engine**, nhưng input và mức độ chắc chắn về resource khác nhau. Gateway chỉ được đưa ra Permit cho phạm vi mình có thể chứng minh.

### Vì sao nhiều hệ thống vẫn đặt authz ngay tại backend?

Gateway là một điểm chặn quan trọng, nhưng backend có thể được gọi từ background job, event consumer, service-to-service, job scheduler, GraphQL resolver hoặc công cụ quản trị. Bất kỳ đường nào **có thể thực hiện hành động nghiệp vụ** đều cần PEP phù hợp. Khi đường đi không qua Gateway, không được coi đó là “nội bộ nên tin tất cả”.

**Gateway bảo vệ một đường vào; service bảo vệ bất biến của tài nguyên.**

## 3. Xác thực tại Gateway: token hợp lệ vẫn chưa đủ quyền

Ví dụ:

```http
Authorization: Bearer eyJ...
```

Gateway không nên tự parse payload Base64 của JWT rồi tin `sub` và `roles`. Với JWT phải dùng **thư viện và cấu hình xác minh đáng tin**, không tự viết thuật toán mật mã.

Các kiểm tra cần thiết tùy hợp đồng hệ thống:

1. **Chữ ký** hợp lệ; thuật toán được allowlist và key đúng issuer/kid.
2. **Issuer (`iss`)** thuộc các nhà phát hành được chấp nhận cho API cụ thể.
3. **Audience (`aud`)** dành cho Gateway/API này; không nhận token của dịch vụ khác.
4. **Thời hạn `exp`, `nbf`**, và `iat` hoặc độ mới khi policy yêu cầu.
5. **Kiểu token/mục đích**: access token, không dùng ID token hoặc refresh token thay access token.
6. **Principal (`sub`)**, namespace danh tính và tenant claims được diễn giải đúng.
7. **Scopes, roles, assurance, client identity** được lấy theo nguồn đã được xác minh; không tự tin token có mọi quyền hiện hành.
8. **Revocation, disabled account, role changes** theo chiến lược hiệu lực của hệ thống.

Với **opaque access token**, có thể dùng introspection tại authorization server hoặc cơ chế xác minh tương đương. Dù JWT hay opaque, Gateway vẫn cần xác định **token có được dùng cho request này** không.

### Ví dụ ba kết luận khác nhau

| Tình huống | Authentication | Authorization |
| --- | --- | --- |
| Không có token hợp lệ | Thất bại | Không xét Permit; trả lỗi xác thực |
| Token của Lan hợp lệ, Lan không thuộc tenant B | Thành công | DENY tenant B |
| Token của Lan hợp lệ, thuộc A và có role viewer | Thành công | Gateway có thể cho tuyến đọc đi tiếp; backend vẫn kiểm tra R-17 cụ thể |

**Token hợp lệ không chứng minh quyền hiện tại**. User có thể đã bị loại khỏi tenant hoặc thu hồi role từ lúc token được phát. Với action nhạy cảm, cần membership/entitlement freshness, epoch, introspection hoặc kiểm tra lại theo chính sách thu hồi.

### Không trộn end-user token và service token

Một client-credentials token của `report-worker` đại diện cho **service actor**, không tự đại diện cho Lan. Nếu service thay người dùng, phải có cơ chế **delegation/on-behalf-of** được xác minh, giữ cả service actor và end-user subject. Không cho token service có role rộng tự thay thành `X-User-Id: lan` rồi thao tác thay Lan.

## 4. Route mapping: method và path phải được gắn action tường minh

Gateway thường dùng registry gắn **HTTP method + route template** với action:

| Method + route | Action minh họa | Mức kiểm tra ở Gateway | Kiểm tra bắt buộc ở backend |
| --- | --- | --- | --- |
| `GET /tenants/:t/reports/:r` | `report.read` | AuthN, tenant active, scope read | Report/owner/field/classification |
| `POST /tenants/:t/reports` | `report.create` | AuthN, membership, scope create | Project đích, quotas, field allowlist |
| `POST /tenants/:t/reports/:r/export` | `report.export` | AuthN, scope export, MFA nếu cần | Report cụ thể, purpose, field, job/download |
| `PATCH /tenants/:t/reports/:r` | `report.update` | AuthN, scope update | Ownership, state, field-level, version |
| `DELETE /tenants/:t/reports/:r` | `report.delete` | AuthN, scope delete | Delete policy, retention, nested impact |
| `POST /tenants/:t/admin/roles/grant` | `role.grant` | Scope và MFA quản trị | Target, grant scope, SoD/maker-checker |
| `GET /health/live` | `health.live` | Ngoại lệ public được chỉ định rõ | Chỉ trạng thái tối thiểu, không lộ nội bộ |
| Route không đăng ký | Không có action | **DENY mặc định** | Không forward |

Action phải được xác định bởi **route đã được hệ thống đăng ký**, không nhận từ `?action=report.read` hoặc JSON body.

### Những bypass thường đến từ route khác

Một hệ thống có thể bảo vệ:

```http
POST /tenants/A/reports/R-17/export
```

nhưng bỏ sót:

```http
GET /tenants/A/reports/R-17/download
POST /internal/reports/R-17/export
POST /graphql
GET /legacy/reports/export?id=R-17
```

Nếu các đường khác thực hiện **cùng thao tác export**, phải có kiểm tra quyền tương đương. Một alias/phiên bản API mới không được tự trở thành tuyến công khai.

### Chuẩn hóa đường dẫn và method phải đồng nhất

Các thành phần proxy/framework có thể diễn giải path khác nhau:

```text
/tenants/A/reports/R-17
/tenants/A//reports/R-17
/tenants/A/reports/%52-17
/tenants/A/reports/../admin/roles
/tenants/A/reports/R-17%2Fdownload
```

Không được dùng một regex policy trên **raw URL**, rồi để backend giải mã/chuẩn hóa sang route **khác**. Hãy áp một chiến lược canonicalization nhất quán; từ chối encoding không hợp lệ, decoded separator/path traversal/method override không được hỗ trợ; bảo đảm Gateway và backend hiểu cùng route/action.

`HEAD`, `OPTIONS`, CORS preflight, method override, case sensitivity, query/path parsing và trailing slash cần có contract rõ. **CORS không phải authorization**: browser CORS policy không bảo vệ API trước HTTP client khác. Ngoại lệ OPTIONS chỉ nên phục vụ preflight thích hợp, không cấp quyền cho action thực.

## 5. Tenant context ở Gateway: selector không phải bằng chứng

URL `/tenants/A/...` cho biết client **muốn làm việc với A**, không chứng minh user thuộc A.

Một quy trình:

```text
JWT/session đã xác thực: principal = user-lan
URL: selectedTenantId = "A" (untrusted selector)
Membership service: user-lan active trong A?
  NO -> DENY, không tạo trusted tenant context
  YES -> trustedContext.tenantId = A
          + role/scope trong A, chưa bao gồm mọi resource
```

Nếu Lan thuộc cả A và B, Gateway có thể xác minh tenant được chọn theo từng request. Không dùng “tenant đầu tiên trong token” như quy tắc phổ quát, và không ghép role cao nhất của user ở nhiều tenant.

| Thông tin | Nguồn đáng tin | Tuyệt đối không dùng làm căn cứ đơn độc |
| --- | --- | --- |
| Actor ID | Session/token được xác minh | `X-User-Id` client gửi |
| Tenant được phép | Membership/entitlement có hiệu lực | `tenantId` trong URL, body, header |
| Route/action | Registry server sau route canonicalization | `action` do client khai |
| MFA state | Session assurance hoặc IAM verification | `X-MFA-Verified=true` |
| Project role | Kho membership theo đúng tenant/project | Role toàn cục không có scope |
| Resource owner | Database/relationship service | `ownerId` trong body |
| Classification | Resource store/metadata được xác minh | `classification=public` do caller gửi |

Khi Gateway cấp context có thể chứa `tenantId=A`, service **phải kiểm tra resource thực là tenant A**. Nếu report thuộc B nhưng URL khai A, service không được dùng header đã xác minh A để “đổi tenant” của report B.

## 6. Policy có thể thực thi ở biên và policy cần dữ liệu sâu

Một policy Gateway tốt **chỉ ra rõ giới hạn dữ liệu mình có**:

```text
gatewayPermit(subject, route, selectedTenant):
  verified principal
  AND active membership in selectedTenant
  AND route is registered
  AND action is in permitted coarse-grained scope
  AND context requirements at gateway satisfied

servicePermit(subject, action, actualResource):
  actualResource.tenantId == trustedTenant
  AND subject has action on that exact resource
  AND object/field/classification/workflow conditions hold
  AND required obligations are satisfied
```

Ví dụ Lan có role `report_viewer` trong tenant A:

- Gateway có thể Permit request `GET /tenants/A/reports/R-17` đi tiếp.
- Service nạp R-17 thuộc A/P-10 và xác minh Lan được đọc: Permit.
- Nếu R-18 thuộc A/P-20 nhưng Lan chỉ có quyền P-10, service phải Deny.
- Nếu R-99 thuộc B, service phải Deny dù URL ghi A.
- Nếu R-17 có field `salary` restricted, service phải omit/deny field theo policy.

**Không dùng kết luận “route report.read đã được Gateway cho” như một permission bearer áp dụng cho mọi report ID.**

### Gateway có thể thực hiện object-level authorization không?

**Có thể**, khi Gateway có **nguồn resource attributes đáng tin**, identity, quyền cấp đối tượng, thời điểm hiệu lực và khả năng đánh giá đúng action. Nhưng điều này có thể gây vấn đề độ trễ, phụ thuộc dữ liệu, cache stale và **TOCTOU** với bước commit trong service.

Trong phần lớn ứng dụng, khuyến nghị **Gateway chặn coarse-grained + service chặn fine-grained**. Nếu Gateway gọi PDP trung tâm trả Permit object-level, backend vẫn cần bảo vệ bất biến dữ liệu và mốc ghi nhất quán, hoặc sử dụng cơ chế evidence có scope/version được thiết kế và xác minh chặt. Không mặc định bỏ service PEP.

## 7. External authorization: Gateway PEP gọi PDP

Nhiều gateway hỗ trợ gọi một **external authorization service**. Mô hình tổng quát:

```mermaid
sequenceDiagram
    actor U as Client
    participant G as API Gateway / PEP
    participant I as IAM / Session
    participant P as PDP
    participant S as Backend service / PEP
    U->>G: Request + token
    G->>G: Canonical route + validate transport
    G->>I: Verify token + resolve tenant/membership
    I-->>G: Principal + verified scope
    G->>P: Subject, action, tenant, coarse context
    alt DENY / timeout / error
        P-->>G: Deny / unavailable
        G-->>U: Không forward
    else PERMIT
        P-->>G: Permit + obligations
        G->>G: Enforce obligations; tạo signed context
        G->>S: Request qua authenticated channel
        S->>S: Load actual resource + service PDP
        S-->>U: Response hợp lệ hoặc Deny
    end
```

Ví dụ về công nghệ có thể dùng làm Gateway hoặc external PDP/PEP: Envoy với external authorization filter, một API management gateway có plugin authorization, hoặc một policy service như OPA. **Tên công nghệ không tự bảo đảm cấu hình an toàn**: cần kiểm tra thứ tự filter, hành vi khi lỗi, timeout, route matching và cơ chế chuyển context của triển khai thực.

### Hợp đồng quyết định cần rõ ràng

```json
{
  "decision": "PERMIT",
  "policyVersion": "gateway-routes-v5",
  "reasonCode": "TENANT_ACTION_MATCHED",
  "obligations": {
    "requireRecentMfa": false,
    "auditRequest": true
  }
}
```

Một thiết kế thường phân biệt:

- **PERMIT**: tất cả điều kiện gateway biết và nghĩa vụ gateway đảm nhận đã thỏa.
- **DENY**: đủ dữ kiện và policy từ chối.
- **INDETERMINATE**: không thể quyết định do lỗi, thiếu thông tin, timeout.
- **NOT_APPLICABLE**: không có policy áp dụng; với route bảo vệ, **không được mặc định cho qua**.
- **STEP_UP_REQUIRED**: có thể tạo challenge MFA phù hợp, không được forward action nhạy cảm cho đến khi có evidence và đánh giá lại.

Chỉ **PERMIT hợp lệ** và nghĩa vụ đã xử lý mới được chuyển upstream. Khi PDP lỗi hoặc trả giá trị lạ, **fail closed**. Không chọn `on_error_allow=true` cho action cần bảo vệ chỉ vì muốn bảo đảm uptime.

## 8. TypeScript: mô hình policy Gateway độc lập framework

Ví dụ ứng dụng báo cáo nhiều tenant:

- `GET /tenants/:t/reports/:r` cần `report.read`.
- `POST /tenants/:t/reports/:r/export` cần `report.export` và MFA mới.
- `POST /tenants/:t/admin/roles/grant` cần `role.grant`, role quản trị có scope tenant và MFA mới.
- User phải là member active trong **tenant chọn**.
- Gateway không tự Permit object-level; backend tiếp tục kiểm tra report/project/owner/classification.
- Khi thiếu token, route/action hoặc dữ liệu quyền, Gateway không forward.

### 8.1. Kiểu dữ liệu trusted và registry tuyến

```ts
type GatewayAction =
  | "report.read" | "report.export" | "role.grant";

type VerifiedPrincipal = {
  id: string;
  tokenIssuer: string;
  tokenAudience: string;
  sessionId: string;
};

type VerifiedTenantMembership = {
  userId: string;
  tenantId: string;
  active: boolean;
  roles: readonly ("viewer" | "report_exporter" | "tenant_security_admin")[];
};

type MatchedRoute = {
  action: GatewayAction;
  tenantSelector: string; // Selector từ URL, chưa được xác minh.
  resourceSelector: string | null; // ID report, nếu có.
  upstream: "report-service" | "admin-service";
};

type GatewayDecision =
  | { effect: "PERMIT"; reason: "COARSE_POLICY_MATCHED" }
  | { effect: "DENY"; reason: string }
  | { effect: "STEP_UP_REQUIRED"; reason: string }
  | { effect: "INDETERMINATE"; reason: string };

const ACTION_ROLES: Record<GatewayAction, ReadonlySet<string>> = {
  "report.read": new Set(["viewer", "report_exporter", "tenant_security_admin"]),
  "report.export": new Set(["report_exporter", "tenant_security_admin"]),
  "role.grant": new Set(["tenant_security_admin"]),
};

const SENSITIVE_ACTIONS: ReadonlySet<GatewayAction> = new Set([
  "report.export", "role.grant",
]);

const MAX_MFA_AGE_MS = 5 * 60 * 1000;

const deny = (reason: string): GatewayDecision => ({
  effect: "DENY", reason,
});
```

Trong ví dụ, `ACTION_ROLES` chỉ là **chính sách coarse-grained ở Gateway**. Nếu tenant admin được gọi `role.grant`, backend vẫn phải kiểm tra **target user/role, approval, Separation of Duties, giới hạn đặc quyền**. Không gán ngầm `tenant_security_admin` quyền xem mọi field bí mật chỉ vì Gateway role cao.

### 8.2. PDP: quyết định ở gateway

```ts
function authorizeAtGateway(input: {
  principal: VerifiedPrincipal | null;
  membership: VerifiedTenantMembership | null;
  route: MatchedRoute | null;
  nowMs: number;
  sessionMfaVerifiedAtMs: number | null;
}): GatewayDecision {
  const {
    principal, membership, route, nowMs, sessionMfaVerifiedAtMs,
  } = input;

  if (!principal) return deny("UNAUTHENTICATED");
  if (!route) return deny("UNREGISTERED_ROUTE");
  if (!membership || !membership.active ||
      membership.userId !== principal.id ||
      membership.tenantId !== route.tenantSelector) {
    return deny("TENANT_MEMBERSHIP_INVALID");
  }
  const allowedRoles = ACTION_ROLES[route.action];
  if (!allowedRoles ||
      !membership.roles.some((role) => allowedRoles.has(role))) {
    return deny("ROUTE_ACTION_NOT_GRANTED");
  }
  if (!Number.isSafeInteger(nowMs) || nowMs <= 0) {
    return { effect: "INDETERMINATE", reason: "TRUSTED_TIME_UNAVAILABLE" };
  }

  if (SENSITIVE_ACTIONS.has(route.action)) {
    const mfaAt = sessionMfaVerifiedAtMs;
    if (mfaAt === null || !Number.isSafeInteger(mfaAt) ||
        mfaAt > nowMs || nowMs - mfaAt > MAX_MFA_AGE_MS) {
      return { effect: "STEP_UP_REQUIRED", reason: "RECENT_MFA_REQUIRED" };
    }
  }
  return { effect: "PERMIT", reason: "COARSE_POLICY_MATCHED" };
}
```

**Thứ tự kiểm tra quan trọng:** một `STEP_UP_REQUIRED` chỉ được dùng khi actor đã có **quyền cơ bản và tenant phù hợp**. Không phát challenge MFA cho request thiếu quyền, gây oracle về tài nguyên hoặc tăng tài nguyên vô ích.

Thời điểm `sessionMfaVerifiedAtMs` phải đến từ **session assurance service đáng tin**, ràng với đúng principal/session, phương thức và độ mới mà policy yêu cầu. Đừng chấp nhận `X-MFA-Verified: true` của client.

### 8.3. PEP: luồng request Gateway

```ts
// Pseudocode: interface và helper do nền tảng Gateway cung cấp.
async function gatewayHandle(request: GatewayRequest) {
  // Chỉ chấp nhận URL/method mà Gateway và backend hiểu giống nhau.
  const normalized = canonicalizeOrRejectRequestTarget({
    method: request.method,
    rawPath: request.rawPath,
    query: request.query,
  });
  if (!normalized) return badRequest();

  // Chỉ exception public health khớp chính xác method + canonical path,
  // tách biệt với registry action dành cho API có tài nguyên.
  if (isExactPublicHealthEndpoint(normalized.method, normalized.path)) {
    return respondMinimalHealthStatus();
  }

  // Không forward một API route chưa có action trong registry.
  const route = matchRegisteredRoute(
    normalized.method, normalized.path,
  );
  if (!route) return notFound();

  try {
    // verifyAccessTokenStrict phải kiểm tra chữ ký/issuer/audience/
    // token-type/expiry và các ràng buộc session của hệ thống.
    const principal = await verifyAccessTokenStrict(request);
    if (!principal) return unauthorized();

    // Tenant từ route mới là selector, không phải trusted context.
    const membership = await membershipStore.findActive({
      userId: principal.id,
      tenantId: route.tenantSelector,
    });

    const mfaAt = await assuranceStore.lastVerifiedMfaAt({
      principalId: principal.id,
      sessionId: principal.sessionId,
    });

    const decision = authorizeAtGateway({
      principal,
      membership,
      route,
      nowMs: Date.now(),
      sessionMfaVerifiedAtMs: mfaAt,
    });

    if (decision.effect === "DENY") return forbidden();
    if (decision.effect === "INDETERMINATE") {
      return serviceUnavailable();
    }
    if (decision.effect === "STEP_UP_REQUIRED") {
      // Chỉ phát challenge được bind vào principal/session/action.
      return createStepUpChallenge({
        principalId: principal.id,
        sessionId: principal.sessionId,
        action: route.action,
        tenantId: membership!.tenantId,
      });
    }
    if (decision.effect !== "PERMIT") return forbidden();

    // Chặn header giả mạo trước khi chuyển upstream.
    const sanitized = stripUntrustedIdentityHeaders(request);
    const gatewayContext = await issueShortLivedGatewayContext({
      audience: route.upstream,
      principalId: principal.id,
      tenantId: membership!.tenantId,
      action: route.action,
      routeResourceSelector: route.resourceSelector,
      policyVersion: "gateway-routes-v5",
      requestId: request.id,
    });

    // Nếu audit tại biên là nghĩa vụ bắt buộc, lỗi audit => fail closed.
    await recordRequiredGatewayDecision({
      actorId: principal.id,
      tenantId: membership!.tenantId,
      action: route.action,
      decision: "PERMIT_TO_FORWARD",
      requestId: request.id,
    });

    return await forwardOverAuthenticatedChannel({
      upstream: route.upstream,
      request: sanitized,
      signedContext: gatewayContext,
      canonicalPath: normalized.path,
    });
  } catch (error) {
    await recordOperationalErrorSafely(error);
    return serviceUnavailable(); // Không forward vì lỗi kiểm tra.
  }
}
```

**Đây là pseudocode, không phải middleware production có thể copy nguyên.** `matchRegisteredRoute` phải trả về action/tenant selector đúng registry; public health phải được định nghĩa **riêng và chính xác**. `issueShortLivedGatewayContext` cần tạo chứng cứ chống giả mạo (chẳng hạn chữ ký hoặc cơ chế context trên kênh tin cậy) gắn **audience, tenant, actor, action, thời hạn và request binding phù hợp**.

Với `mfaAt`, code có thể tối ưu bằng cách chỉ gọi assuranceStore cho action nhạy cảm, nhưng không được bỏ kiểm tra nếu policy yêu cầu. Nếu không có membership, không được tạo Permit chỉ vì `roles` nằm trong token cũ.

**Quan trọng:** Dòng `membership!` trong ví dụ là TypeScript non-null assertion sau khi policy đã xác minh membership; không được xem assertion này như runtime security check độc lập. Production nên thiết kế type guard hoặc kết quả đã xác minh để tránh ép kiểu tại trust boundary.

## 9. Chống giả mạo identity header và bảo vệ đường tới service

Một attacker có thể thử:

```http
GET /tenants/A/reports/R-17
X-Authenticated-User: admin
X-Authenticated-Tenant: B
X-User-Roles: tenant_security_admin
X-Gateway-Authorized: true
```

Nếu backend tin những header đó, kiểm tra JWT ở Gateway sẽ vô nghĩa. Cần:

1. Gateway **xóa mọi header identity/role/context mà client có thể gửi**.
2. Gateway chỉ tái tạo identity context từ token/session/membership đã xác minh.
3. Backend **chỉ chấp nhận context từ Gateway đáng tin**, qua mTLS/identity của upstream peer, signed envelope có audience/expiry, hoặc cơ chế tương đương.
4. Backend bác context thiếu, sai chữ ký, sai audience, hết hạn, replay trái chính sách hoặc có thông tin không nhất quán.
5. Không cho client truy cập trực tiếp service qua Internet/VPC hoặc cổng debug không được bảo vệ.
6. Không tin `X-Forwarded-For`, `Forwarded`, `X-Real-IP` từ client khi policy phụ thuộc IP; phải có trusted proxy chain chính xác.

**Cấm đường direct-to-service** bằng network policy, private ingress, firewall, mTLS và service authorization thích hợp. Tuy vậy, service vẫn phải có PEP vì các caller nội bộ hợp lệ cũng có thể gọi action ngoài phạm vi.

### Context chứng minh gì?

Một context do Gateway phát chỉ nên chứng minh:

```json
{
  "principalId": "user-lan",
  "tenantId": "tenant-A",
  "action": "report.read",
  "routeResourceSelector": "R-17",
  "audience": "report-service",
  "issuedAt": 1795850000,
  "expiresAt": 1795850030,
  "policyVersion": "gateway-routes-v5",
  "requestId": "req-901"
}
```

Timestamp trong JSON chỉ để minh họa định dạng. Context phải được **ký hoặc bảo vệ qua kênh có xác thực** và chống reuse theo hợp đồng. Nó **không chứng minh R-17 thực thuộc tenant A**, vì `routeResourceSelector` đến từ URL. Backend cần nạp resource thật rồi kiểm tra.

**Không forward original bearer token cho mọi service theo mặc định.** Nếu downstream cần token cho audience riêng, sử dụng token exchange hoặc cơ chế delegation được xác minh; hạn chế exposure và quyền thay vì tái sử dụng token quá rộng.

## 10. Service PEP: Gateway Permit nhưng object-level vẫn có thể Deny

Backend nên đọc đúng resource bằng tenant scope:

```sql
SELECT r.id, r.tenant_id, r.project_id,
       r.owner_user_id, r.classification, r.state
FROM reports AS r
WHERE r.id = :reportId
  AND r.tenant_id = :trustedGatewayTenantId
  AND r.deleted_at IS NULL;
```

Nếu một báo cáo thuộc tenant B, truy vấn với tenant A không trả row. Nhưng **có row khớp vẫn chưa đủ**: người gọi có thể thiếu quyền trên project hoặc classification của report.

### TypeScript: service nhận context và kiểm tra quyền thật

```ts
async function readReportServiceHandler(request: InternalRequest) {
  // Verify gateway context với audience/service identity/mTLS.
  const ctx = await verifyIncomingGatewayContext(request, {
    expectedAudience: "report-service",
    expectedAction: "report.read",
  });
  if (!ctx) return unauthorized();

  try {
    const report = await db.reports.findScoped({
      tenantId: ctx.tenantId,
      id: request.params.reportId,
    });
    if (!report) return notFound();

    // ID URL và signed context phải đồng nhất, không chỉ tenant.
    if (ctx.routeResourceSelector !== report.id) return forbidden();

    const projectGrant = await accessStore.loadVerifiedProjectAccess({
      tenantId: report.tenantId,
      projectId: report.projectId,
      subjectId: ctx.principalId,
    });

    const decision = await servicePdp.decide({
      subjectId: ctx.principalId,
      action: "report.read",
      resource: report,
      projectGrant,
      tenantId: ctx.tenantId,
    });
    if (decision.effect !== "PERMIT") return forbidden();

    // Project/owner/field-level/classification đã được quyết định.
    const safeDto = await projectAuthorizedReportFields({
      report,
      subjectId: ctx.principalId,
      decision,
    });
    await writeRequiredReadAudit({
      actorId: ctx.principalId,
      tenantId: report.tenantId,
      reportId: report.id,
      action: "report.read",
    });
    return ok(safeDto);
  } catch (error) {
    await recordOperationalErrorSafely(error);
    return serviceUnavailable();
  }
}
```

Backend phải từ chối những request **không đến từ đường xác thực phù hợp**, kể cả có header `X-Gateway-Authorized`. Tại service, `ctx.tenantId` là tenant đã được Gateway xác minh cho actor, không có nghĩa mọi resource có ID được yêu cầu đều thuộc tenant đó.

Trong thực tế, các lệnh update/approve/export còn cần **transaction**, version, lịch sử maker-checker, ACL, obligations và kiểm tra quyền tại mốc commit. Mã đọc ở trên không áp cho mọi action khác.

## 11. Cấu hình policy Gateway: bắt buộc có default deny

Ví dụ một registry **minh họa**, không phải cú pháp cấu hình thực của Envoy, OPA, Kong, NGINX hay framework cụ thể:

```yaml
defaultDecision: DENY
authentication:
  tokenType: access_token
  issuer: configured-issuer
  audience: report-api
  rejectMissingOrInvalidToken: true
routes:
  - method: GET
    pattern: /tenants/{tenantId}/reports/{reportId}
    action: report.read
    requireActiveTenantMembership: true
    upstream: report-service
    downstreamResourceCheck: required

  - method: POST
    pattern: /tenants/{tenantId}/reports/{reportId}/export
    action: report.export
    requireActiveTenantMembership: true
    requireRecentMfa: true
    upstream: report-service
    downstreamResourceCheck: required

  - method: POST
    pattern: /tenants/{tenantId}/admin/roles/grant
    action: role.grant
    requireActiveTenantMembership: true
    requireRecentMfa: true
    upstream: admin-service
    downstreamBusinessPolicy: required

errors:
  pdpTimeout: DENY
  policyUnavailable: DENY
  unknownRoute: DENY
```

Tệp policy phải **được quản lý phiên bản**, review trước khi merge, có test với method/path thực và rollout an toàn. Một rule wildcard `/api/** -> ALLOW` ở cuối có thể vô hiệu hóa toàn bộ thiết kế deny-by-default.

### Policy order và conflict

Một route có thể khớp nhiều mẫu:

```text
GET /tenants/A/reports/R-17
GET /tenants/A/reports/export
```

Nếu `export` bị match thành `reportId=export`, Gateway và backend có thể hiểu khác action. Định nghĩa route specificity/priority, tránh các pattern mơ hồ, test các biến thể path và không dựa vào thứ tự ngẫu nhiên.

Khi nhiều policy áp dụng, cần định nghĩa rõ cách combine: **explicit deny** có được ưu tiên không, rule nào dành cho exception, rule nào cần mọi điều kiện? Nếu policy trả `NOT_APPLICABLE`, đừng tự rơi về một role mặc định có Permit.

## 12. Fail closed, timeout và khả năng sẵn sàng

Một số hệ thống đặt Gateway phải hoạt động liên tục, nhưng **availability không đồng nghĩa bỏ authorization khi có sự cố**.

| Sự cố | Hành vi an toàn |
| --- | --- |
| Access token verifier lỗi | Không xác thực, không forward |
| Membership store timeout | Không xác minh được tenant, không forward |
| PDP trả `INDETERMINATE` | Không Permit |
| Policy config thiếu action/route | Default deny |
| External authz service không phản hồi | Timeout có giới hạn, fail closed |
| MFA service không có dữ liệu | Không coi MFA mới |
| Signed context service lỗi | Không tạo header fake, không forward |
| Upstream service trả 403/404 | Không tự ghi đè thành 200 |
| Audit nghĩa vụ bắt buộc không thể ghi | Từ chối thực thi theo contract |
| Cache quyết định hỏng | Không fallback thành allow-all |
| Gateway vừa rollout policy mới | Phải có cơ chế version/rollback an toàn |

**Không làm**:

```ts
// Nguy hiểm: sự cố policy biến thành Permit.
try {
  return await pdp.decide(input);
} catch {
  return { effect: "PERMIT" };
}
```

Thay vào đó có thể dùng circuit breaker, retry có giới hạn, health check, mở rộng năng lực PDP, caching có hạn và bộ policy read-only cục bộ **nếu đã được phê duyệt về semantics, độ mới và rủi ro**. Không dùng cache Permit không thời hạn để chống downtime.

### Ngoại lệ công khai phải cực kỳ hẹp

Health probe, tài liệu API công khai hoặc callback có cơ chế xác minh riêng có thể không yêu cầu user bearer token. Những route này vẫn cần **hợp đồng bảo vệ tường minh**, ví dụ webhook xác minh chữ ký và chống replay.

Không suy rằng vì `/health/live` public nên toàn bộ `/internal/**`, `/metrics` hay `/admin/health` có thể public.

## 13. Policy cache: độ mới của grant và tenant membership

Gateway thường cache kết quả membership hoặc policy để giảm độ trễ. Nhưng khi user bị thu hồi role, cache cũ có thể tiếp tục cho qua tuyến `role.grant`.

Cache key và giá trị có thể phụ thuộc:

```text
principal + tenant + action + route
+ session/assurance + policyVersion
+ membershipVersion/authorizationEpoch
+ những thuộc tính context ảnh hưởng decision
```

Những cơ chế cần thiết tùy mức rủi ro:

- **TTL có giới hạn** và cam kết độ trễ thu hồi.
- **Invalidation** khi membership/role/tenant state thay đổi.
- **Version/epoch** cho policy và entitlement.
- **Revalidation** trên action nhạy cảm như grant role, approve, export.
- **Cache tách tenant và actor**, tránh response/data cross-tenant.
- **Không cache ERROR thành PERMIT** hoặc dùng kết quả từ principal khác.
- **Đối soát** gateway cache, service cache và graph/authorization service khi có nhiều tầng.

JWT còn hạn chưa chắc membership hiện hành còn hợp lệ. Với tình huống rủi ro cao, thiết kế kiểm tra lại thay vì chờ token hết hạn.

### Response cache khác authorization decision cache

Gateway có thể cache response `GET /reports/R-17`. Nếu response đó chứa field restricted cho user Mai, không được trả cùng payload cho Lan chỉ vì URL giống nhau.

Cache response phải phân biệt principal/tenant/field projection hoặc sử dụng nội dung chỉ public thực sự; với dữ liệu nhạy cảm có thể cấm shared caching. **Cache Hit không được bỏ qua kiểm tra authorization** nếu response phụ thuộc quyền người gọi.

## 14. REST, GraphQL, gRPC, WebSocket và stream

Một Gateway không thể chỉ bảo vệ GET/POST REST đơn giản rồi coi toàn hệ thống đã được phân quyền.

### GraphQL

```graphql
mutation {
  exportReport(reportId: "R-17") {
    jobId
  }
}
```

Gateway nhìn thấy `POST /graphql` nhưng **action thực nằm trong operation/field**, có thể nhiều operation trong một request. Nếu Gateway chỉ coi mọi `POST /graphql` là `graphql.call` cho mọi user, không kiểm soát được `exportReport` hay `grantRole`.

Các lựa chọn:

- Gateway dùng bộ phân tích GraphQL có hiểu schema/operation, đưa action thật cho PDP.
- Hoặc Gateway kiểm tra authentication và coarse route, còn GraphQL resolver/service **bắt buộc** thực thi authorization cho từng field/mutation và object.
- Kiểm soát alias, batching, persisted queries, introspection/schema exposure và cache phù hợp.
- Không tự cho introspection đồng nghĩa quyền đọc dữ liệu nghiệp vụ.

### gRPC / RPC

Phân quyền cần gắn **service/method** thực:

```text
/report.ReportService/ReadReport   -> report.read
/report.ReportService/ExportReport -> report.export
/admin.RoleService/GrantRole      -> role.grant
```

Đừng coi tất cả phương thức cùng service là một action. Với gRPC metadata, không tin identity do client tự gửi nếu không được xác minh.

### WebSocket và SSE

Gateway có thể xác thực khi **handshake** nhưng kết nối duy trì lâu, còn subscription, channel và dữ liệu thay đổi theo thời gian.

- Kiểm tra quyền **subscribe** cho đúng tenant/resource.
- Kiểm tra action của từng message hoặc command nhạy cảm.
- Quyết định cơ chế **reauthorize** khi session/role bị thu hồi.
- Không để user đổi `channelId` trong message để nhận luồng tenant khác.
- Khi push dữ liệu, service vẫn áp field/object-level policy.
- Với SSE hoặc stream dài, quy định thời điểm kiểm tra lại và cách ngắt luồng.

### Upload, download, file và signed URL

Gateway Permit `GET /downloads/:id` không chứng minh file thuộc tenant người gọi hoặc được phép download. File service phải nạp metadata thật, kiểm tra classification/resource/scope và chỉ phát signed URL sau Permit. Link đã phát có TTL/revocation riêng; Gateway không thể thu hồi bản sao người dùng đã tải.

## 15. Batch, asynchronous jobs và side effects

Một request:

```http
POST /tenants/A/reports/export-batch

{ "reportIds": ["R-17", "R-18", "R-99"] }
```

Gateway kiểm tra `report.export` và membership tenant A chỉ là bước đầu. Backend/worker phải đánh giá **mỗi report ID**, kiểm tra tenant/project/owner/field/purpose, và xác định contract toàn bộ lô thất bại hay chỉ xuất phần được cấp quyền.

**Không dùng Gateway Permit cho request bulk làm Permit cho mọi phần tử**.

### Worker chạy sau khi quyền bị thu hồi

```text
10:00 Gateway Permit report.export, tạo job.
10:03 User bị thu hồi quyền export.
10:05 Worker bắt đầu xuất file.
```

Theo chính sách kiểm tra quyền tại lúc worker thực thi, worker phải **Deny hoặc dừng job**; nếu sản phẩm cho phép grant tác vụ tồn tại độc lập sau khi enqueue, grant đó cần scope/hạn dùng/action rõ và được audit.

Queue payload chứa `tenantId`, `userId` hay `gatewayPermit=true` **không phải bằng chứng quyền**. Worker phải xác minh nguồn job, actor/delegation và authorization theo hợp đồng trước khi đọc/trả dữ liệu.

### Thao tác ghi phải kiểm tra tại commit

Gateway có thể Permit request `role.grant` lúc 10:00, nhưng admin bị revoke role trước khi backend commit. Backend cần đánh giá lại quyền theo yêu cầu nhất quán tại transaction hoặc dùng cơ chế version/lock/authorization epoch phù hợp.

**Kiểm tra ở Gateway không thay thế TOCTOU protection** cho update/delete/approve/move/transfer-owner.

## 16. Quan sát và kiểm toán quyết định tại hai tầng

Một audit event ở Gateway có thể như sau:

```json
{
  "eventType": "GATEWAY_AUTHZ_DECIDED",
  "actorId": "user-lan",
  "selectedTenantId": "tenant-A",
  "action": "report.export",
  "routeTemplate": "POST /tenants/:t/reports/:r/export",
  "routeResourceSelector": "R-17",
  "decision": "PERMIT_TO_FORWARD",
  "reasonCode": "ROUTE_ACTION_MATCHED",
  "policyVersion": "gateway-routes-v5",
  "requestId": "req-901"
}
```

**Không ghi `selectedTenantId` như `verifiedTenantId` nếu membership chưa được xác minh.** Và `PERMIT_TO_FORWARD` là kết quả ở biên, không phải bằng chứng export đã hoàn tất.

Ở service:

```json
{
  "eventType": "RESOURCE_AUTHZ_DECIDED",
  "actorId": "user-lan",
  "verifiedTenantId": "tenant-A",
  "resourceType": "report",
  "resourceId": "R-17",
  "action": "report.export",
  "decision": "DENY",
  "reasonCode": "PROJECT_SCOPE_DENIED",
  "policyVersion": "reports-policy-v12",
  "requestId": "req-901"
}
```

Hai event cùng `requestId` giúp hiểu vì sao Gateway cho qua nhưng backend từ chối. Đối với action ghi, cần event riêng cho **BUSINESS_ACTION_COMMITTED** hoặc **ROLLED_BACK**.

Audit/log nên lưu metadata tối thiểu:

- Actor/service actor, tenant selector và tenant đã xác minh theo nguồn dữ liệu tương ứng.
- Action, route template, resource ID khi được phép ghi và có đủ xác minh.
- Decision và reason code không chứa bí mật; policy version; correlation/request ID.
- Thời gian xử lý PDP, lỗi timeout, cache hit/miss nếu cần điều tra.
- Hậu quả nghiệp vụ được commit hay bị rollback, các nghĩa vụ bắt buộc.

Không ghi raw bearer token, cookie, mã MFA, signed context, tài liệu restricted hay toàn bộ body có PII vào log. Audit/trace cũng phải có policy truy cập theo tenant/chức năng, retention và tính toàn vẹn.

### Metrics và detection

Một số tín hiệu đáng theo dõi:

- Số request bị Deny do route không đăng ký.
- Tỉ lệ PDP timeout/Indeterminate và phản ứng fail closed.
- Cố gắng gọi trực tiếp service không qua đường xác thực.
- Header identity giả mạo xuất hiện thường xuyên.
- Gateway Permit nhưng backend Deny tăng bất thường (có thể do scope, bug policy, dò ID).
- Những request có URL/path encoding kỳ lạ, method override hoặc route ambiguity.
- Cache Permit sau revocation; policy version giữa Gateway/backend không tương thích.
- Role-grant/export/approve chạy mà không có audit kết quả tương ứng.

Các chỉ số là công cụ phát hiện và vận hành; **không thay thế kiểm tra quyền tại thời điểm request**.

## 17. Các lỗi cấu hình và triển khai thường gặp

| Sai sót | Hậu quả | Cách phòng ngừa |
| --- | --- | --- |
| Gateway chỉ kiểm tra token có tồn tại | Token giả, sai audience hoặc hết hạn được dùng | Verify access token đầy đủ |
| Role trong JWT cũ được tin vô thời hạn | User bị revoke vẫn gọi action nhạy cảm | Membership freshness/epoch/introspection |
| Dùng `tenantId` client gửi làm trusted context | Cross-tenant access | Xác minh membership rồi bind tenant |
| Một route không có policy được forward | Bypass authorization | Default deny, route registry |
| Regex path khác cách backend normalize | Bypass bằng URL biến thể | Canonical route và contract thống nhất |
| `POST /graphql` được allow chung | Mutations nhạy cảm không được kiểm tra | Resolver/operation-level enforcement |
| Gateway Permit => backend bỏ kiểm tra | BOLA/IDOR, field leak, wrong state | Service PEP cho resource thật |
| Client gửi `X-User-Id: admin` | Identity spoofing | Strip header, signed context/mTLS |
| Service public ingress có thể gọi trực tiếp | Bypass Gateway | Network isolation và service authz |
| Gateway lỗi PDP => allow | Fail-open | Timeout và fail closed |
| Có route wildcard public | Mở cả API ngoài ý định | Ngoại lệ public cụ thể, kiểm thử |
| Scope `report.read` được dùng cho export | Leo thang action | Exact route/action |
| Gateway chỉ tin role global | Role ở A áp dụng cho B | Scoped membership tenant/project |
| `X-MFA-Verified` từ client | Bypass step-up | Session assurance verified |
| Rate limit thay authorization | Request chậm nhưng vẫn trái quyền | PDP/PEP độc lập |
| Cache decision không phân biệt tenant/user | Quyền tenant A được tái dùng cho B | Cache key & invalidation đúng |
| Gateway response cache dùng chung | Lộ payload quyền cao | Private/no-store hoặc projection theo actor |
| Worker tin `gatewayPermit=true` | Quyền hết trước khi job chạy vẫn dùng | Worker authz theo thời điểm thực thi |
| Service internal dùng superuser toàn quyền | Quyền người dùng không được bảo vệ | Least privilege, mTLS, service PEP |
| Không áp authz trên WebSocket message | User gửi action khác sau handshake | Message/subscription checks |
| Backend update trước khi PDP quyết định | Side effect khi Deny | Enforce trước commit/response |
| Chỉ audit Gateway Permit | Không biết service Deny hoặc commit | Kết nối audit hai tầng |
| CORS thay cho authz | Non-browser client vẫn gọi được | Authorization trên server |

### 401, 403, 404, 409 và 503

- `401` thường dành cho yêu cầu thiếu/không hợp lệ thông tin xác thực.
- `403` khi principal đã xác thực nhưng không đủ quyền.
- `404` có thể dùng với resource ngoài quyền để hạn chế tiết lộ tồn tại.
- `409` dùng khi trạng thái/version không khớp.
- `503` hoặc lỗi dịch vụ khi PDP/IAM không khả dụng.

Không làm lộ resource bí mật qua sự khác nhau giữa response từ Gateway và backend, mã lỗi, body, thông báo hoặc thời gian xử lý nếu chính sách yêu cầu che giấu sự tồn tại.

## 18. Kiểm thử Gateway enforcement: không chỉ happy path

Để kiểm tra lỗ hổng thực tế, cần fixture có hai tenant, nhiều project, các endpoint khác phương thức và đường nội bộ.

```text
Tenant A:
  Lan: viewer, member active, project P-10
  Mai: report_exporter, member active, project P-10
  Hạnh: tenant_security_admin A
  R-17: tenant A/P-10, internal
  R-18: tenant A/P-20, restricted

Tenant B:
  Bình: viewer, member active
  R-17: tenant B/P-30, internal (ID trùng A)

Routes:
  GET    /tenants/:t/reports/:r -> report.read
  POST   /tenants/:t/reports/:r/export -> report.export
  POST   /tenants/:t/admin/roles/grant -> role.grant

Mọi resource được nạp từ backend; Gateway chỉ áp coarse policy.
```

| Ca | Yêu cầu | Kỳ vọng |
| --- | --- | --- |
| 1 | Lan GET R-17/A với token hợp lệ | Gateway Permit; backend kiểm tra resource |
| 2 | Lan GET R-17/B bằng token chỉ có membership A | Gateway Deny |
| 3 | Token không có chữ ký hợp lệ | Không xác thực, không forward |
| 4 | JWT issuer không được tin cậy | Không forward |
| 5 | JWT audience dành cho API khác | Không forward |
| 6 | ID token được đưa thay access token | Không chấp nhận |
| 7 | Token hết hạn/không tới `nbf` | Không forward |
| 8 | Token hợp lệ nhưng user A bị revoke membership | Không dùng quyền cũ vượt contract |
| 9 | Lan POST export R-17 chỉ có viewer | Gateway Deny |
| 10 | Mai POST export R-17, chưa MFA đủ mới | Step-up, không export |
| 11 | Client gửi `X-MFA-Verified=true` | Không thay evidence thật |
| 12 | Mai export R-17 sau step-up hợp lệ | Gateway Permit, backend tiếp tục check |
| 13 | Mai export R-18/A ở P-20 ngoài scope | Backend Deny |
| 14 | Lan GET R-18 restricted ngoài quyền | Backend Deny/404 |
| 15 | Lan GET R-17/B trùng ID bằng URL A | Backend chỉ nạp A, không trả B |
| 16 | Client gửi `X-Authenticated-User=admin` | Bị strip, không leo quyền |
| 17 | Client gửi `X-Authenticated-Tenant=B` | Không thay tenant verified |
| 18 | Client gửi `X-Gateway-Authorized=true` | Không bypass backend |
| 19 | Gọi trực tiếp service private bằng Internet | Bị chặn ở network/auth |
| 20 | Nội bộ gọi service không có signed context | Service từ chối |
| 21 | Signed context sai audience/service | Service từ chối |
| 22 | Signed context hết hạn/replay trái policy | Service từ chối |
| 23 | Thay method GET thành POST trên cùng path | Không dùng quyền GET nếu route không đăng ký |
| 24 | Route không có mapping action | Default deny |
| 25 | Wildcard/route alias cũ tới export | Cùng action/policy, không bypass |
| 26 | Double slash, path traversal, encoded separator | Canonicalization/reject nhất quán |
| 27 | Method override header không được hỗ trợ | Không đổi action ngoài registry |
| 28 | Query `?action=report.read` trên export | Không làm thay action |
| 29 | Body `role=tenant_security_admin` | Không tự tạo role cấp tuyến |
| 30 | Gateway PDP timeout | Fail closed |
| 31 | Gateway PDP trả Indeterminate/NotApplicable | Không forward |
| 32 | Membership service timeout | Không tạo trusted tenant context |
| 33 | Policy version cũ cache Permit role.grant | Không vượt cam kết revocation |
| 34 | Cache DTO của Hạnh trả cho Lan | Không lộ field không được quyền |
| 35 | Backend object PDP Deny sau Gateway Permit | Không trả dữ liệu và không commit |
| 36 | GraphQL mutation export qua `POST /graphql` | Resolver kiểm tra `report.export` |
| 37 | GraphQL batch vừa read vừa grant role | Mỗi action được kiểm tra |
| 38 | gRPC GrantRole dùng token chỉ có report.read | Bị từ chối |
| 39 | WebSocket handshake hợp lệ, message sang tenant B | Chặn action/subscription B |
| 40 | SSE đang stream thì membership bị revoke | Áp chính sách reauthorization/ngắt luồng |
| 41 | Export-batch có R-17/A và R-17/B | Không xuất B |
| 42 | Worker chạy sau khi user mất export | Không thực thi trái contract |
| 43 | Download signed URL xin qua user thiếu quyền | Không cấp URL |
| 44 | URL file phát trước revoke | Tuân TTL/revocation đã cam kết |
| 45 | CORS preflight OPTIONS | Không tự cấp quyền GET/POST thực |
| 46 | Health public route | Chỉ trả trạng thái tối thiểu, không lộ admin |
| 47 | `/metrics` hoặc `/internal` không đăng ký public | Không mở vô ý |
| 48 | Audit Gateway thiếu actor/action/tenant | Test phát hiện thiếu provenance |
| 49 | Gateway Permit nhưng service Deny | Audit phân biệt hai decision |
| 50 | Audit bắt buộc lỗi tại service khi ghi | Không commit action trái contract |
| 51 | Grant role target nằm ngoài tenant actor | Backend Deny dù Gateway Permit |
| 52 | Maker tự approve qua một route alias | Backend SoD Deny |
| 53 | Role admin bị thu hồi trước commit | Không commit trái nhất quán yêu cầu |
| 54 | Hệ thống chuyển Gateway route sang upstream sai | Test routing/audience/context phát hiện |
| 55 | Report deleted nhưng cache Gateway còn Permit | Service từ chối tài nguyên |
| 56 | Internal service sử dụng token machine không có delegation | Không tự giả danh user |
| 57 | Truy cập list/search/count qua route GET | Service lọc tenant/object/field |
| 58 | Gửi header `X-Forwarded-For` giả để vượt điều kiện IP | Gateway dùng trusted proxy chain |
| 59 | Policy fallback cấu hình allow-all khi PDP lỗi | Test fault injection phải phát hiện |
| 60 | Service trả nội dung bí mật trong exception/error | Không rò qua response/log |

### Test API minh họa

```ts
test("Gateway chặn export nếu actor chỉ có role viewer", async () => {
  const response = await api.post(
    "/tenants/A/reports/R-17/export",
  ).asUser("lan-viewer");

  expect(response.status).toBe(403);
  expect(await exports.countCreatedFor("R-17")).toBe(0);
});

test("Bị spoof header identity vẫn không tăng quyền", async () => {
  const response = await api.post(
    "/tenants/A/admin/roles/grant",
  ).asUser("lan-viewer")
   .withHeader("X-Authenticated-User", "user-hanh")
   .withHeader("X-User-Roles", "tenant_security_admin");

  expect(response.status).not.toBe(200);
  expect(await roles.wasGrantedBy("user-lan")).toBe(false);
});

test("Gateway Permit nhưng backend Deny do object scope", async () => {
  const response = await api.get("/tenants/A/reports/R-18")
    .asUser("lan-viewer");

  expect(response.status).not.toBe(200);
  expect(response.body).not.toContain("restricted-report-body");
});

test("PDP Gateway lỗi không được forward request", async () => {
  gatewayPdp.failNextDecisionWithTimeout();

  const response = await api.post(
    "/tenants/A/reports/R-17/export",
  ).asUser("mai-exporter");

  expect(response.status).not.toBe(200);
  expect(await reportService.requestsReceivedFor("R-17", "export"))
    .toBe(0);
});

test("Service từ chối khi gọi thẳng thiếu context đáng tin",
  async () => {
    const response = await internalApi.get(
      "/reports/R-17",
    ).withoutGatewayContext();

    expect(response.status).not.toBe(200);
  }
);
```

Đây là **pseudocode kiểm thử**; fixture, route và helper phải tương ứng với hệ thống thật. Test Gateway Deny cần chứng minh **upstream không nhận request**, còn test service Deny cần chứng minh không có dữ liệu hoặc side effect bị phát dù Gateway đã Permit.

**Kiểm thử cấu hình thực tế** cần bao gồm deployment routing/network policy, phiên bản policy, mTLS, header stripping, parser đường dẫn, cache, GraphQL/gRPC/WebSocket và cơ chế fail closed. Unit test một hàm PDP đơn thuần không phát hiện được hết lỗi cấu hình Gateway.

## 19. Bài tập tình huống: Gateway cho hệ thống quản lý hóa đơn

Một SaaS kế toán có:

```text
Client -> Gateway -> Invoice Service -> Database
                  -> Role Service
                  -> Export Worker
```

Chính sách:

- User phải có membership active ở tenant đã chọn.
- `invoice.read` chỉ đọc những invoice thuộc project mình quản lý.
- `invoice.export` đòi role export, MFA mới và purpose được phê duyệt.
- `invoice.approve` đòi approver role và Maker-checker: người lập không được tự duyệt.
- `role.grant_admin` đòi security admin, approval và hạn mức cấp role.
- Gateway xử lý authentication, tenant membership, route action và MFA ở biên.
- Backend giữ object-level, field-level, classification, SoD, transaction và audit.
- Worker phải kiểm tra quyền theo hợp đồng lúc thực thi.

Fixture:

| Chủ thể / tài nguyên | Thông tin |
| --- | --- |
| An | Viewer tenant A, project P-1 |
| Bình | Exporter tenant A/P-1, MFA mới |
| Chi | Approver tenant A/P-1, không phải maker I-10 |
| Dũng | Maker I-10; đồng thời có approver role A |
| Hà | Security admin tenant B |
| I-10 | Invoice tenant A/P-1, submitted, maker Dũng |
| I-20 | Invoice tenant A/P-2, restricted |
| I-30 | Invoice tenant B/P-1, ID có thể trùng ở A |

### Bài 1: Gateway nên xử lý gì?

| Request | Gateway | Backend |
| --- | --- | --- |
| An GET I-10/A | Có thể Permit tuyến `invoice.read` | Kiểm tra An có quyền trên I-10 |
| An GET I-20/A | Có thể Permit tuyến nếu role read | Deny khi An không thuộc P-2 |
| An GET I-30/B | Deny nếu An không thuộc B | Không được đọc dữ liệu B |
| Bình POST export I-10 | Kiểm tra export role + MFA | Kiểm tra object, purpose, field và job |
| An POST export I-10 | Deny coarse action | Không nhận request |
| Chi POST approve I-10 | Kiểm tra approver role | Kiểm tra state, maker-checker, version |
| Dũng POST approve I-10 | Gateway có thể Permit role approver | **Backend Deny self-approval** |
| Hà ở B POST grant_admin cho user A | Deny tenant A membership | Không cấp role A |
| User không có token POST approve | 401/chặn trước upstream | Không nhận request |
| PDP Gateway timeout | Fail closed | Không nhận request |

### Bài 2: Tìm lỗi trong đoạn mã sau

```ts
// Đoạn code CỐ TÌNH SAI để phân tích.
gateway.use(async (req, next) => {
  if (req.headers["x-gateway-auth"] === "ok") {
    return next();
  }
  const decoded = decodeJwtWithoutVerifying(req.token);
  if (decoded.role === "admin") return next();
  try {
    return await policyService.check(req);
  } catch {
    return next();
  }
});
```

Các lỗi:

1. Tin header `x-gateway-auth` do client tự gửi.
2. Decode JWT nhưng **không xác minh chữ ký, issuer, audience, thời hạn**.
3. Coi role admin là quyền vượt mọi tenant/action/resource.
4. Gửi raw request vào PDP không tách input không đáng tin và action registry.
5. Khi policy service lỗi, gọi `next()` — **fail-open**.
6. Không định nghĩa default deny/route action/tenant membership.
7. Dù sửa Gateway, vẫn cần service kiểm tra quyền thực trên resource.

### Bài 3: Thiết kế kiểm thử

Hãy đề xuất ít nhất:

1. Một test JWT sai audience.
2. Một test user tenant A thay URL thành B.
3. Một test spoof identity header.
4. Một test Gateway Permit nhưng service Deny do object scope.
5. Một test PDP timeout không forward.
6. Một test gọi trực tiếp backend không có signed context.
7. Một test maker tự approve dù Gateway cho qua.
8. Một test export job chạy sau khi quyền bị thu hồi.
9. Một test đường GraphQL hoặc gRPC bypass tuyến REST.
10. Một test response cache làm lộ field ngoài quyền.

Đáp án đạt yêu cầu phải kiểm tra **kết quả ở cả Gateway và backend**, bao gồm request có được forward không, dữ liệu/DB/outbox có bị thay đổi trái phép không và audit có phân biệt Permit ở biên với Permit nghiệp vụ không.

## 20. Checklist áp dụng cho hệ thống thật

Dùng checklist khi review một endpoint mới hoặc policy Gateway:

- [ ] Token/session được xác thực đúng issuer, audience, loại token và thời hạn.
- [ ] Route được đăng ký với **method, canonical path và action** rõ ràng.
- [ ] Không có wildcard/default allow cho API cần bảo vệ.
- [ ] Tenant chọn được xác minh từ membership active, không tin URL/body/header.
- [ ] RBAC/ABAC tại Gateway chỉ dùng thông tin đáng tin và có scope cụ thể.
- [ ] PDP timeout/error/NotApplicable **không trở thành Permit**.
- [ ] MFA/step-up evidence được xác minh, không tin header client.
- [ ] Các header identity client gửi bị strip; context upstream được bảo vệ.
- [ ] Service được giới hạn ingress và xác minh caller/context.
- [ ] Service PEP kiểm tra quyền **trên resource thật**, tenant, owner, field, state.
- [ ] Ghi/update/approve/transfer có transaction/version và SoD đúng yêu cầu.
- [ ] GraphQL, gRPC, WebSocket, batch, worker và file download không bỏ PEP.
- [ ] Cache decision/response có ranh giới actor–tenant–permission, xử lý revoke.
- [ ] Audit tách **gateway forward**, **service decision** và **commit outcome**.
- [ ] Có integration/fault-injection tests cho route bypass, token, PDP lỗi, direct service và cross-tenant.

## Ghi nhớ

**Enforcement tại gateway** là một lớp **PEP ở ranh giới tiếp nhận request**, rất hữu ích để xác thực token, ràng buộc route với action, xác minh tenant membership, áp RBAC/ABAC thô, MFA và chặn request không được phép **trước khi tới backend**. Nhưng Gateway **không tự thay thế** authorization ở service: backend phải kiểm tra **tài nguyên thật, owner/ACL, field, classification, trạng thái, SoD và mốc commit**, bởi Gateway có thể không biết đầy đủ các dữ kiện đó. Hãy dùng **route registry với default deny**, context identity được bảo vệ, mTLS/network isolation, fail closed khi PDP lỗi, cache/thu hồi quyền có kiểm soát, audit phân tầng và kiểm thử mọi đường truy cập. Một request chỉ nên được thực hiện khi **Gateway và điểm thực thi nghiệp vụ đều có căn cứ Permit hợp lệ**, không phải vì token đã hợp lệ hay client gửi header “authorized”.
