# Hidden endpoint — Vì sao API bị ẩn vẫn phải kiểm tra quyền chức năng?

Trong học phần **SECURITY_AUTHORIZATION_FUNDAMENTALS**, phân quyền phải quyết định liệu **subject** có được thực hiện một **action** trên **resource** cụ thể, trong **context** hiện tại hay không. Bài **Hidden endpoint** của chương **Function-level** tập trung vào một sai lầm nguy hiểm: cho rằng một chức năng API an toàn chỉ vì nó **không xuất hiện trên giao diện**, **không ghi trong tài liệu công khai** hoặc **chỉ định dùng nội bộ**.

Một route như `POST /internal/tenants/{id}/reindex` có thể được dùng bởi công cụ vận hành. Nếu API đã triển khai và nhận request nhưng không có kiểm tra quyền ở server, bất kỳ caller nào tới được route cũng có thể kích hoạt chức năng ngoài thẩm quyền — dù không nhìn thấy nút “Reindex” trong ứng dụng.

**Nguyên tắc cốt lõi:** *Ẩn đường dẫn không phải là phân quyền*. Quyền truy cập phải được thực thi tại **Policy Enforcement Point (PEP)** cho từng function/action, với định danh và phạm vi thực tế do server xác minh. Việc giảm khả năng khám phá endpoint có thể hỗ trợ phòng thủ, nhưng không được thay thế authentication, authorization và kiểm soát mạng.

## 1. Hidden endpoint là gì?

**Hidden endpoint** là một điểm gọi API hoặc đường thực thi có thật nhưng **không hiển thị công khai trong UI hoặc tài liệu dành cho người dùng thông thường**. Ví dụ:

| Loại endpoint | Ví dụ minh họa | Vì sao dễ bị bỏ sót |
| --- | --- | --- |
| **Admin route ẩn khỏi UI** | `POST /admin/users/{id}/suspend` | UI ẩn nút với user thường, nhưng server vẫn có route |
| **API nội bộ** | `POST /internal/tenants/{id}/reindex` | Developer tin chỉ mạng nội bộ mới gọi được |
| **Route chưa công bố** | `POST /beta/invoices/{id}/approve` | Feature flag chỉ kiểm soát giao diện, không chặn API |
| **API phiên bản cũ** | `POST /v1/members/{id}/roles` | `v2` đã có authz nhưng `v1` còn chạy |
| **Alias hoặc HTTP method phụ** | `DELETE /items/{id}` hoặc `POST /items/{id}/delete` | Chỉ một đường gọi được bảo vệ |
| **Debug/maintenance function** | `POST /ops/cache/flush` | Được tạo khi kiểm thử/vận hành rồi quên gỡ |
| **GraphQL mutation/RPC** | `grantRole`, `AdminService.GrantRole` | Không nhìn thấy như một URL REST riêng |
| **Background job trigger** | `POST /jobs/export-all` | Worker/job có đặc quyền cao, ít được rà soát |

Một endpoint “ẩn” không nhất thiết là lỗ hổng. Nó trở thành vấn đề khi **quyền của chức năng chưa được định nghĩa hoặc enforcement không đủ**, khiến caller chưa được cấp quyền vẫn thực thi được action.

### Endpoint không được liệt kê vẫn có thể được gọi

Không nên dựa vào các giả định:

- “Không có link hoặc nút bấm nên người dùng không thể vào.”
- “Không có trong OpenAPI/Swagger nên không ai biết đường dẫn.”
- “Tên route khó đoán, dài hoặc có từ `internal`.”
- “Frontend kiểm tra `isAdmin` rồi mới gửi request.”
- “Chỉ bản build thử nghiệm có chức năng này.”
- “Gateway có chặn một vài URL quen thuộc nên các URL khác an toàn.”

Client không phải ranh giới tin cậy. Caller có thể dùng công cụ HTTP, SDK, chương trình riêng, mobile app cũ, một client bị chỉnh sửa hoặc một tích hợp nội bộ. Vì thế **server phải tự kiểm tra quyền**, không suy từ việc client có hiển thị tính năng.

## 2. Hidden endpoint và Broken Function Level Authorization (BFLA)

**Broken Function Level Authorization (BFLA)** xảy ra khi một chức năng hoặc endpoint không kiểm soát đúng **ai được gọi hành động đó**. Ví dụ một user với role `viewer` gọi trực tiếp một function quản trị để cấp role, xóa bản ghi, chạy export toàn tenant hoặc sửa cấu hình chính sách.

Phân biệt BFLA với BOLA:

| Kiểu lỗi | Câu hỏi hệ thống bỏ quên | Ví dụ |
| --- | --- | --- |
| **BFLA — cấp chức năng** | Subject có được gọi **action này** không? | Viewer gọi `member:grant-admin` qua một route ẩn |
| **BOLA — cấp đối tượng** | Subject có quyền trên **object đích** không? | Editor sửa tài liệu của người khác bằng cách đổi ID |
| **Lộ thuộc tính nhạy cảm** | Sau `Permit`, response có trả field vượt quyền không? | API đọc summary trả luôn ACL và `ownerEmail` |

Một request có thể mắc **cả BFLA và BOLA**. Chẳng hạn người gọi được phép quản lý member của tenant A, nhưng thực hiện `grant-role` ở tenant B qua route `/internal` mà không kiểm tra action và tenant đích.

**Authentication khác authorization:** Access token/JWT hợp lệ chỉ giúp nhận diện principal sau khi xác minh; nó không chứng minh principal được thực thi một function đặc quyền. Quyền `document:read` cũng không tự suy ra `document:delete` hay `document:share`.

## 3. Mối đe dọa: một chức năng bị ẩn nhưng vẫn hoạt động

Giả sử ứng dụng có ba tuyến:

```text
GET  /documents/{id}                 -> document:read
POST /documents/{id}/share           -> document:share
POST /internal/documents/{id}/purge  -> document:purge
```

UI chỉ hiển thị nút “Purge” cho nhân viên vận hành. Tuy nhiên:

```ts
// SAI: ẩn UI nhưng không có authorization tại server.
router.post("/internal/documents/:id/purge", async (req, res) => {
  await purgeDocumentPermanently(req.params.id);
  res.status(204).send();
});
```

Khi endpoint này đã được công khai qua ingress hoặc có thể được truy cập từ một vùng mạng không đáng tin, bất kỳ caller nào thỏa điều kiện mạng đó đều có thể thử gọi trực tiếp. Tên `internal` không tự tạo bộ lọc permission.

Ngay cả khi endpoint chỉ mở ở mạng nội bộ, hệ thống vẫn cần xét **workload identity**, quyền chức năng, phạm vi tenant và kiểm soát side effect. Mạng nội bộ có thể bị cấu hình sai, bị truy cập thông qua một dịch vụ trung gian hoặc tồn tại tài khoản nội bộ có quyền quá rộng.

### Những lớp kiểm soát bị bỏ quên

```mermaid
flowchart TD
    A[Caller gửi request trực tiếp] --> B[Gateway / ingress]
    B --> C[API route đã triển khai]
    C --> D{Xác thực principal?}
    D -->|Không| E[401 / dừng]
    D -->|Có| F{Được gọi action này?}
    F -->|Không| G[403 hoặc 404 an toàn / dừng]
    F -->|Có| H{Được thao tác resource và tenant?}
    H -->|Không| G
    H -->|Có| I{Context, nghĩa vụ và guard hợp lệ?}
    I -->|Không| G
    I -->|Có| J[Thực hiện nghiệp vụ]
    J --> K[Audit outcome và response]
```

**Không được để luồng thực tế bỏ qua F hoặc H** chỉ vì route được đặt sau `/internal`, nằm ở service ít người biết, hoặc giao diện đã tắt tính năng.

## 4. Phân loại chức năng trước khi định nghĩa policy

Mỗi route/function cần một **action chuẩn hóa** và phạm vi quyền tương ứng. Ví dụ một sản phẩm quản lý tài liệu và tenant:

| Function | Action trong PDP | Phạm vi bắt buộc | Principal có thể được phép |
| --- | --- | --- | --- |
| Xem document | `document:read` | Đúng document/tenant | Viewer có quyền trên object |
| Xóa document vĩnh viễn | `document:purge` | Đúng document/tenant, điều kiện retention | Vai trò bảo trì được ủy quyền |
| Mời member | `member:invite` | Tenant đích | Tenant admin được cấp quyền |
| Cấp quyền admin | `member:grant-admin` | Tenant đích + người nhận | Admin có quyền nâng vai trò theo policy |
| Chạy reindex | `search:rebuild-index` | Tenant đích hoặc tập resource có kiểm soát | Workload vận hành hoặc operator được ủy quyền |
| Xuất toàn bộ dữ liệu | `tenant:export` | Tenant đích, giới hạn dữ liệu | Principal có quyền export rõ ràng |
| Đọc audit log | `audit:read` | Tenant và loại log | Auditor hoặc operator phù hợp |
| Sửa policy | `authorization-policy:update` | Policy ID + scope | Policy admin có quy trình phê duyệt |

**Đừng gộp những function khác nhau thành `admin=true` hoặc `canManage=true`.** Những action như export, purge, grant role và sửa policy có tác động khác nhau; nguyên tắc least privilege yêu cầu cấp quyền **đúng chức năng**, trong phạm vi và điều kiện cần thiết.

### Hệ thống cho public endpoint thì sao?

Public endpoint vẫn cần **policy rõ ràng**: có thể cho unauthenticated caller gọi một số action chỉ đọc dữ liệu công khai, kèm rate limit, validate input và phạm vi công bố. **Không** nên triển khai mô hình “route nào không khai báo authz thì tự public”.

Đối với ứng dụng nhạy cảm, có thể quản lý registry:

```text
route/method -> action -> authn requirement -> scope loader -> policy

GET  /public/catalog                -> catalog:read-public -> anonymous
GET  /documents/:id                 -> document:read       -> authenticated + object
POST /admin/tenants/:id/exports     -> tenant:export       -> authenticated + tenant
POST /internal/tenants/:id/reindex  -> search:rebuild-index-> workload/operator + tenant
```

Việc được đánh dấu `public` là một **quyết định explicit được review**, không phải nhánh fallback khi dev quên map permission.

## 5. Route inventory: kiểm soát cả endpoint chưa được công bố

**Route inventory** là danh mục các điểm gọi thực sự được triển khai, bao gồm:

- HTTP method + route template, ví dụ `POST /v2/tenants/{tenantId}/exports`.
- GraphQL operation hoặc mutation/resolver có side effect.
- gRPC service/method; worker trigger, message consumer hoặc event handler đặc quyền.
- Route alias, endpoint phiên bản cũ, đường dẫn debug/diagnostic và health/status.
- Principal được phép, action, kiểu resource, phạm vi tenant, feature flag và chủ sở hữu code.
- Cách kiểm tra: gateway, PEP trong service, PDP/policy version; hướng audit và test.
- Trạng thái lifecycle: active, beta, disabled, deprecated, scheduled-for-removal.

Ví dụ bảng kiểm kê:

| Entry | Method / function | Bảo vệ cần có | Trạng thái |
| --- | --- | --- | --- |
| R-01 | `GET /documents/:id` | `document:read` + object tenant | Active |
| R-02 | `POST /admin/members/:id/grant-role` | `member:grant-role` + tenant + cấp quyền không vượt trần | Active |
| R-03 | `POST /internal/reindex/:tenantId` | `search:rebuild-index` + workload/operator scope | Internal |
| R-04 | `POST /v1/documents/:id/purge` | `document:purge` hoặc loại bỏ route cũ | Deprecated |
| R-05 | `Mutation.grantRole` | `member:grant-role` + target tenant | Active |

**OpenAPI/Swagger là nguồn hỗ trợ, không chắc là nguồn đầy đủ**: route được đăng ký theo điều kiện, plugin, RPC, GraphQL hoặc một server khác có thể không nằm trong spec. Khi kiểm tra, nên **đối chiếu route registry/runtime build** với tài liệu chính thức và các policy tương ứng. Không quét bừa hệ thống bên ngoài; với hệ thống do mình sở hữu, ưu tiên kiểm kê từ source code, framework và cấu hình deploy.

### Mỗi đường vào cần có một chủ sở hữu bảo mật

Với một function nhạy cảm, cần biết **team nào duy trì**, ai chịu trách nhiệm policy, khi nào đã kiểm thử, có môi trường nào còn route, và khi deprecate có bản nào vẫn nhận traffic. Một tài liệu “API này chỉ dành cho nội bộ” không thay thế được cấu hình triển khai thực tế.

## 6. Feature flag, beta route và endpoint đã bị tắt

Feature flag thường dùng để **điều khiển rollout**, không tự đảm bảo phân quyền:

```ts
// SAI: flag ở client chỉ ẩn chức năng.
if (userFeatures.canSeeAdminButton) {
  renderPurgeButton();
}
// API /purge vẫn cần authn và authz ở server!
```

Quy tắc server-side:

1. **Feature không được bật:** không cho action chạy; có thể trả `404`/`403` hoặc lỗi tính năng chưa mở theo hợp đồng, không tiết lộ nội bộ.
2. **Feature được bật:** vẫn phải kiểm tra **subject, action, resource, tenant và context**; bật flag không cấp quyền.
3. **Feature flag không tải được:** đối với function được bảo vệ bởi flag, cần hành vi fail-safe; không tự suy `enabled=true`.
4. **Giai đoạn beta:** role tester hoặc danh sách beta chỉ là điều kiện đầu vào, không thay cho object/action permission.
5. **Tắt lâu dài:** nếu không còn dùng, tốt nhất loại bỏ route và quyền deploy liên quan, không chỉ ẩn ở frontend.

Những route thừa trong build cũ, canary, staging được nối tới mạng thật hoặc một vùng triển khai ít được kiểm soát vẫn phải được đưa vào inventory và đánh giá rủi ro.

## 7. Gateway và service: hai lớp bổ trợ, không thay thế nhau

**API gateway/ingress** có thể:

- Chặn truy cập từ vùng mạng không được phép.
- Xác minh authentication phù hợp và điều kiện token cơ bản.
- Áp dụng rate limiting, quotas hoặc cấu hình chỉ công bố một số route.
- Yêu cầu mTLS cho workload, kiểm soát nguồn gọi, theo dõi trace.

**Service/PEP** vẫn cần:

- Xác định **action thực tế** của function đang gọi.
- Chọn subject/workload đã xác minh, không lấy identity từ header không đáng tin.
- Kiểm tra **scope**, tenant đích và object thật.
- Tải policy/attribute đủ mới rồi từ chối nếu không có `Permit`.
- Ngăn side effect trước enforcement và phát response an toàn.

Đây là **defense in depth**. Nếu gateway chỉ nhận diện `/admin/*` mà route nội bộ nằm ở `/ops/*`, có thể xuất hiện lỗ hổng. Nếu service chỉ tin header `X-Internal-User` không được gateway ký/xác minh, việc gắn tên header “internal” không làm nó đáng tin.

### Internal endpoint cần workload identity

Đối với service-to-service, nên dùng cơ chế **machine identity** phù hợp như mTLS, token có issuer/audience/scope đã được xác minh, hoặc giải pháp định danh workload theo hạ tầng. Cần phân biệt:

- **Workload nào** đang gọi, và nó có permission gọi function đó không?
- Nó đang xử lý **tenant/job/resource nào**, có vượt phạm vi đã được cấp không?
- Nếu gọi thay mặt người dùng, **actor gốc** và giới hạn ủy quyền đã được kiểm tra chưa?

Một service account có thể có quyền `search:rebuild-index` trên tenant A mà không có quyền trên tenant B. Không được mặc định mọi request “từ mạng nội bộ” là một platform admin.

## 8. PEP, PDP, PIP và việc xử lý quyết định

Khi endpoint được gọi, **PEP** ở server cần yêu cầu quyết định từ **PDP**, dựa trên subject/action/resource/context và thuộc tính đáng tin do **PIP** cung cấp. Chính sách được quản lý/phê duyệt tại **PAP**.

```mermaid
sequenceDiagram
    participant C as Client hoặc workload
    participant G as Gateway
    participant E as PEP / API
    participant I as PIP / Repository
    participant D as PDP
    participant B as Business / Job
    C->>G: POST /internal/tenants/T/reindex
    G->>G: Kiểm tra kết nối và xác thực tầng biên
    G->>E: Principal đã xác minh hoặc credential cần kiểm tra
    E->>E: Xác thực và map action cố định
    E->>I: Tải tenant/resource và scope của principal
    I-->>E: Thuộc tính nguồn tin cậy
    E->>D: subject + search:rebuild-index + tenant + context
    D-->>E: Permit / Deny / NotApplicable / Indeterminate
    alt Permit và guard hợp lệ
      E->>B: Ghi job với scope có kiểm soát
      B-->>E: Accepted / committed
      E-->>C: 202 hoặc kết quả thực tế
    else Không Permit
      E-->>C: Không thực thi, lỗi an toàn
    end
```

| Kết quả PDP | Ý nghĩa | PEP xử lý |
| --- | --- | --- |
| `Permit` | Policy cho phép theo các thuộc tính đã chứng minh | Thực hiện nếu obligations/guard khác đã đạt |
| `Deny` | Có rule từ chối | Chặn; không tạo job, không ghi resource |
| `NotApplicable` | Không có policy phù hợp theo ngữ nghĩa engine | Chặn theo **deny-by-default** |
| `Indeterminate` | Không đánh giá được do thiếu thuộc tính/lỗi PIP/PDP | **Không cấp quyền**; trả lỗi an toàn |

**Fail closed** liên quan đến **quyền được thực thi**, không bắt buộc mọi lỗi phải trả `403`. Với dependency lỗi có thể trả `503`, nhưng tuyệt đối không xử lý như `Permit`.

## 9. Ví dụ TypeScript: bảo vệ một hidden maintenance endpoint

Giả sử có endpoint nội bộ `POST /internal/tenants/:tenantId/reindex`. Nó không được xuất hiện trong UI người dùng thường nhưng vẫn có thể nhận request trong môi trường chạy. Chính sách minh họa:

1. Chỉ principal đã được xác thực. Với user, cần được cấp permission `search:rebuild-index` trong tenant đích; với service, workload identity phải có grant cùng action/scope.
2. Tenant đích phải được xác minh tồn tại và ở trạng thái hỗ trợ action. ID client gửi chỉ là **tham số yêu cầu**, không phải thẩm quyền.
3. Feature phải được bật theo cấu hình **server-side**, nhưng flag không thay thế permission.
4. PDP chỉ trả `Permit` khi scope phù hợp; `Deny`, `NotApplicable`, `Indeterminate` và lỗi PIP đều không được enqueue.
5. Job được tạo phải mang **phạm vi tenant đã xác minh**, không dùng tham số tùy ý trong payload để chạy trên mọi tenant.
6. Worker cần bảo vệ lại phạm vi và chính sách khi chạy, theo quy tắc thời điểm thực thi của hệ thống.

### Các kiểu dữ liệu minh họa

```ts
type Action = "search:rebuild-index";
type Effect = "Permit" | "Deny" | "NotApplicable" | "Indeterminate";

type Principal = {
  id: string;
  kind: "user" | "workload";
  status: "active" | "disabled";
};

type Tenant = {
  id: string;
  status: "active" | "suspended";
  authzVersion: number;
};

type Decision =
  | { effect: "Permit"; policyVersion: string }
  | { effect: "Deny"; reasonCode: string; policyVersion: string }
  | { effect: "NotApplicable"; policyVersion: string }
  | { effect: "Indeterminate"; reasonCode: string; policyVersion?: string };

type AuthorizedJobInput = {
  action: Action;
  tenantId: string;
  requestedBy: { id: string; kind: Principal["kind"] };
  authorizationPolicyVersion: string;
  tenantAuthzVersion: number;
};
```

Một DTO job có thông tin phiên bản không phải là **quyền vĩnh viễn**: worker cần kiểm tra lại quyền hoặc capability theo chính sách khi thực thi. `authzVersion` giúp phát hiện thay đổi, nhưng chỉ version tenant không đủ nếu grant/membership của principal đổi độc lập.

### Handler server với action cố định

```ts
// Giả mã kiểu Express: Request/Response và các dependency do app định nghĩa.
async function reindexTenant(request: Request, reply: Reply) {
  const requestId = createTrustedRequestId();
  const principal = await authenticateUserOrWorkload(request);
  if (!principal || principal.status !== "active") {
    return reply.status(401).send({
      error: "UNAUTHENTICATED", requestId
    });
  }

  const requestedTenantId = parseTenantId(request.params.tenantId);
  if (!requestedTenantId) {
    return reply.status(404).send({ error: "NOT_FOUND", requestId });
  }

  // Mọi thuộc tính đích từ repository server; không tin body.isAdmin.
  let tenant: Tenant | null;
  let enabled: boolean;
  try {
    tenant = await tenantRepository.loadById(requestedTenantId);
    if (!tenant) {
      return reply.status(404).send({ error: "NOT_FOUND", requestId });
    }
    enabled = await trustedFeatureFlags.isEnabled(
      "search-reindex", tenant.id
    );
  } catch {
    return reply.status(503).send({
      error: "SERVICE_UNAVAILABLE", requestId
    });
  }

  if (!enabled || !tenant || tenant.status !== "active") {
    // Không cho thực thi; chính sách che giấu tùy API contract.
    return reply.status(404).send({ error: "NOT_FOUND", requestId });
  }

  // Action cố định ở server; request.body.action không có thẩm quyền.
  const action: Action = "search:rebuild-index";
  let decision: Decision;
  try {
    decision = await policyDecisionPoint.evaluate({
      subjectId: principal.id,
      principalKind: principal.kind,
      action,
      resourceType: "tenant",
      resourceId: tenant.id,
      resourceAuthzVersion: tenant.authzVersion,
      context: trustedRequestContext(request)
    });
  } catch {
    decision = {
      effect: "Indeterminate", reasonCode: "PDP_UNAVAILABLE"
    };
  }

  await auditDecision({
    requestId, actorId: principal.id,
    action, tenantId: tenant.id,
    effect: decision.effect
  });

  if (decision.effect !== "Permit") {
    const status = decision.effect === "Indeterminate" ? 503 : 403;
    return reply.status(status).send({
      error: "ACCESS_NOT_GRANTED", requestId
    });
  }

  // Chỉ enqueue sau Permit; API và worker cùng áp dụng guard.
  const intent: AuthorizedJobInput = {
    action,
    tenantId: tenant.id,
    requestedBy: { id: principal.id, kind: principal.kind },
    authorizationPolicyVersion: decision.policyVersion,
    tenantAuthzVersion: tenant.authzVersion
  };
  const job = await maintenanceJobs.enqueueWithGuards(intent);
  return reply.status(202).send({
    data: { jobId: job.id, status: "queued" }, requestId
  });
}
```

**Đây là giả mã kiến trúc**, không phải file TypeScript chạy độc lập. `Request`, `Reply`, repository, feature flags, PDP, audit, queue và các hàm parser là điểm tích hợp cần triển khai thật. Phải bảo vệ lỗi audit/enqueue theo mức yêu cầu độ bền, xử lý retry/idempotency và không cho response `202` nếu job chưa được chấp nhận/ghi bền theo contract. `await auditDecision(...)` có thể thất bại; với action đặc quyền cao, chính sách có thể yêu cầu từ chối thay vì thực thi không có bằng chứng bắt buộc.

### Vì sao đoạn code này an toàn hơn ví dụ ban đầu?

- Có **authentication** rõ ràng, nhưng vẫn đánh giá **authorization** trên action nhạy cảm.
- Không dùng `/internal`, network origin hay feature flag như một permission.
- Chọn `action` **cố định từ route**, không lấy action tùy ý từ request body.
- Dùng `tenant.id` lấy từ repository thay vì tự coi ID URL là grant.
- Chỉ `Permit` mới tới đoạn enqueue; lỗi PDP/PIP không biến thành success.
- Job nhận đúng tenant/action/principal và version cần kiểm tra khi thực thi.

**Cần bổ sung khi triển khai:** xác minh workload identity/claims và token audience, kiểm tra capability của worker, quota/job rate limit, audit outcome, hạn chế quyền đọc trạng thái job, xử lý việc tenant/grant bị thu hồi giữa enqueue và execute. Nếu endpoint muốn che giấu sự tồn tại khỏi caller chưa có quyền, có thể dùng `404` nhất quán cho deny; `403` như ví dụ chỉ là lựa chọn hợp đồng minh họa.

## 10. Function-level và object-level phải đi cùng nhau

Một route đặc quyền có thể đã được bảo vệ bởi `requireRole("admin")` nhưng vẫn sai nếu role lấy từ tenant khác:

```ts
// SAI: role không có scope và không xét object đích.
if (principal.roles.includes("tenant_admin")) {
  await grantRole(request.params.memberId, "admin");
}
```

Điều kiện đúng hơn về mặt khái niệm:

```text
Permit member:grant-admin khi:
  actor được xác thực và active
  AND actor có quyền cấp role admin tại targetTenant
  AND targetMember thuộc phạm vi được quản lý hợp lệ
  AND requestedRole thuộc loại actor được phép cấp
  AND không vi phạm nguyên tắc separation of duties / approval
  AND policy/context hiện hành cho phép
```

**BFLA** là thiếu kiểm tra action `member:grant-admin`; **BOLA** là dùng chức năng đúng nhưng trên member/tenant khác. Phải đánh giá **cả hai**, không chỉ chọn một.

### “Superadmin” không được cấp ngầm

Nếu sản phẩm có platform operator thật sự được phép quản lý nhiều tenant, quyền đó cần policy, scope, lý do sử dụng, điều kiện xác thực mạnh, kiểm toán và quy trình cấp/thu hồi rõ ràng. Không suy rằng `principal.kind="workload"` hoặc `role="admin"` có thể bỏ qua mọi tenant/object permission.

## 11. Các biến thể đường gọi thường bị thiếu kiểm tra

Một function có thể xuất hiện dưới nhiều đường thực thi:

| Biến thể | Ví dụ | Nguy cơ |
| --- | --- | --- |
| HTTP method khác | `GET /reports/export` và `POST /reports/export` | Chỉ một method có middleware quyền |
| Route alias | `/admin/reindex` và `/ops/reindex` | Alias quên đăng ký PEP |
| Phiên bản API | `/v1/members/grant` vs `/v2/members/grant` | V1 còn logic cấp quyền cũ |
| GraphQL mutation | `Mutation.grantAdmin` | REST bảo vệ nhưng resolver bỏ qua |
| gRPC method | `RoleService.GrantRole` | HTTP gateway được bảo vệ nhưng RPC nội bộ không |
| Background consumer | `RoleGrantRequested` message | Worker tin dữ liệu event và thực thi không kiểm tra scope |
| Batch endpoint | `POST /documents/bulk-delete` | Chỉ kiểm tra quyền trên item đầu tiên |
| Export/download | `/jobs/{id}/download` | Job ID được xem như capability không thời hạn |
| Debug/maintenance | `/debug/reset-cache` | Route chỉ dự kiến ở dev nhưng vẫn deploy |

### Những lưu ý giao thức

- **CORS không phải authorization.** Nó hạn chế việc một số trình duyệt đọc response xuyên origin; không chặn HTTP client trực tiếp.
- `HEAD` và conditional request có thể tiết lộ metadata; cần kiểm tra quyền xem đối tượng tương ứng. `OPTIONS`/CORS preflight có ngữ nghĩa riêng và không được dùng làm bằng chứng rằng actual request đã được phép.
- Với **GraphQL**, kiểm tra ở mutation/resolver, bao gồm field lồng nhau; HTTP `200` không chứng minh mutation đã được cấp quyền.
- Với **gRPC**, một service/method “internal” vẫn cần xác minh principal và scope, không tin mạng nội bộ theo mặc định.
- Với **message queue**, việc message đến từ queue tin cậy không tự chứng minh actor gốc có quyền; phải có nguồn phát tin đáng tin, kiểm tra phạm vi và chính sách delegation.

Tốt nhất các route thực hiện **cùng một action** nên dùng một dịch vụ/policy thực thi chung hoặc kiểm thử tính tương đương, tránh trường hợp sửa lỗi ở HTTP controller nhưng quên worker và RPC.

## 12. Endpoint cũ, debug route và cơ chế loại bỏ an toàn

Một endpoint không còn được dùng có thể tồn tại qua:

1. Mã cũ vẫn đăng ký route trong build mới.
2. Một service deployment chưa cập nhật hoặc rollback.
3. Gateway vẫn định tuyến đến backend cũ.
4. Mobile app/SDK đời trước tiếp tục gọi phiên bản cũ.
5. Plugin/module tùy chọn đăng ký đường gọi khi bật cấu hình.

**Quy trình deprecation nên gồm:** kiểm kê, đo traffic/consumer hợp lệ, thiết kế phương án thay thế, thông báo thay đổi, đặt hạn loại bỏ, vô hiệu hóa route ở server/gateway, xác minh không còn đường đi khác và kiểm thử bảo mật sau release. Không chỉ xóa đường dẫn khỏi tài liệu và coi chức năng đã biến mất.

### Health, metrics và debug

Không phải mọi `/health` đều cần đăng nhập: một health check chỉ trả trạng thái tối giản có thể được cấu hình cho infrastructure mà không tiết lộ bí mật. Nhưng endpoint diagnostics hiển thị cấu hình, dump bộ nhớ, cache entries, feature flags hoặc điều khiển vận hành là **function nhạy cảm**; cần chính sách và kiểm soát mạng/identity phù hợp.

Nếu debug route không cần thiết trong production, tốt nhất **không đóng gói/đăng ký** nó. Đừng mặc định rằng đặt dưới `/debug` hoặc dùng một URL bí mật là đủ an toàn.

## 13. Lỗi phân quyền: phản hồi an toàn, không side effect

Đối với hidden endpoint:

| Tình huống | Response thường phù hợp | Điều kiện bảo mật |
| --- | --- | --- |
| Chưa xác thực | `401 Unauthorized` | Có challenge đúng scheme khi dùng HTTP auth |
| Xác thực nhưng thiếu quyền action | `403 Forbidden` | Không thực thi; không lộ rule/role nhạy cảm |
| Muốn che giấu route/resource riêng tư | `404 Not Found` | Cần nhất quán với hợp đồng che giấu, tránh enumeration |
| Feature disabled | `404` hoặc lỗi tính năng theo contract | Không cho thực thi; flag không là permission |
| PDP/PIP lỗi, không xác định quyền | `503` hoặc lỗi phù hợp | **Không tự cho phép** khi thiếu bằng chứng |
| Được phép, job đã được chấp nhận | `202 Accepted` | Không báo job đã hoàn tất; bảo vệ status/download |
| Được phép nhưng transaction conflict | `409` hoặc `412` khi áp dụng | Không báo `200/204` thành công giả |

**Mã response không phải kiểm soát phân quyền.** Một handler trả `403` **sau khi** tạo grant hoặc xóa tài liệu vẫn đã gây thiệt hại. Kiểm tra action/resource/tenant phải diễn ra **trước side effect**; thao tác ghi rủi ro cao cần guard/transaction để ngăn quyền thay đổi giữa lúc kiểm tra và commit (**TOCTOU**).

Response công khai không nên chứa danh sách role còn thiếu, owner/tenant bí mật, policy rules, stack trace hoặc token. Chi tiết nên thuộc audit ở server theo quyền xem và thời hạn lưu đã định.

## 14. Tự động hóa kiểm kê route và kiểm tra “default protected”

Một chiến lược hữu ích là **yêu cầu mỗi route phải khai báo security contract** khi đăng ký:

```ts
// Giả mã khai báo cấu hình; không phải thư viện cụ thể.
const routeSecurity = [
  {
    method: "GET",
    path: "/public/catalog",
    access: "public",
    action: "catalog:read-public",
    approvedReason: "Public catalogue"
  },
  {
    method: "POST",
    path: "/internal/tenants/:tenantId/reindex",
    access: "authenticated",
    action: "search:rebuild-index",
    resourceLoader: "loadTenantFromServer"
  }
];

// CI nên FAIL nếu route đăng ký nhưng không có security declaration.
// Đối chiếu method+route template trong registry và contract,
// không chỉ so những route được viết trong OpenAPI.
```

Trong code production, registry này phải có **liên kết thực sự đến middleware/PEP**; tạo một mảng metadata nhưng không thực thi không giải quyết BFLA. Các route không được khai báo cần **bị chặn khi đăng ký/chạy hoặc khiến build/test thất bại**, không rơi vào chế độ public.

### Các kiểm soát CI/CD gợi ý

- So sánh danh mục route từ framework với danh sách có authn/authz policy, flag và owner.
- Kiểm tra route alias/method/phân nhánh có middleware/PEP tương đương.
- Đặt negative test cho action đặc quyền với principal thiếu quyền; test **side effect bằng 0**.
- Kiểm tra rule của gateway/ingress và security group sau deploy; route production không được mở chỉ vì staging khác.
- Xác minh route deprecated đã ngừng xử lý request thay vì chỉ bị ẩn khỏi spec.
- Review khi thêm function mới: action name, scope, tenant, policy, audit, rate limit và threat model.
- Dùng unit/integration test cho `Deny`, `NotApplicable`, `Indeterminate` và lỗi dependency.

SAST/linters hoặc framework test có thể giúp phát hiện thiếu decorator, nhưng không đủ thay cho kiểm tra **semantics**: một route có `@Authenticated` chưa chắc đã kiểm tra `search:rebuild-index` trên tenant thực tế.

## 15. Cache, session, job và thay đổi quyền

Quyền chức năng có thể thay đổi sau khi user đăng nhập:

- Actor được nâng hoặc hạ role.
- Quyền `search:rebuild-index` bị thu hồi.
- Tenant bị suspend hoặc chuyển ownership.
- Policy version thay đổi.
- Tính năng beta bị tắt.
- Job được enqueue khi có quyền nhưng thực thi sau khi quyền hết hiệu lực.

**Decision cache** phải cân nhắc principal, action, resource/tenant, policy version, role/grant version và context. Không tái sử dụng `Permit` của `tenant:A` cho `tenant:B` hoặc của `document:read` cho `document:purge`.

Nếu một job đã được chấp nhận, worker cần policy rõ ràng để **tái đánh giá quyền lúc execute** hoặc dùng capability đã được cấp phạm vi/thời hạn với khả năng thu hồi theo yêu cầu. `202 Accepted` không tự có nghĩa user có quyền vĩnh viễn. Endpoint `GET /jobs/{id}` và `/download` cũng phải kiểm tra quyền đọc metadata và kết quả.

Với function ghi, permission tại thời điểm đầu request có thể không còn đúng lúc commit; dùng transaction, version, khóa hoặc revalidation tùy độ nhạy cảm và yêu cầu consistency. Audit cần phân biệt **quyết định Permit** với **job thực tế hoàn tất/rollback**.

## 16. Logging, audit và quan sát hoạt động hidden endpoint

Một sự kiện audit tối thiểu có thể gồm:

```json
{
  "requestId": "req_9001",
  "actorId": "svc_reindexer",
  "principalType": "workload",
  "action": "search:rebuild-index",
  "resourceType": "tenant",
  "resourceId": "org_a",
  "decisionEffect": "Deny",
  "reasonCode": "SCOPE_NOT_GRANTED",
  "policyVersion": "maintenance-v3",
  "enforcementOutcome": "BLOCKED",
  "timestamp": "2026-11-28T08:00:00Z"
}
```

Đây là dữ liệu **minh họa**, không phải audit event thật. Các trường có thể thay đổi theo mô hình dữ liệu; lưu tối thiểu vừa đủ để điều tra, và phân quyền người xem log.

Không ghi nguyên access token, cookie, API key, secret, body nhạy cảm hoặc thông tin chéo tenant không cần thiết. `requestId` phải được server tạo hoặc kiểm chứng. Response lỗi công khai chỉ nên có mã ổn định, thông điệp trung tính và request ID khi phù hợp.

Một số tín hiệu hữu ích:

- Tần suất gọi route admin/maintenance từ principal không được phép.
- Số `Deny`/`Indeterminate` của các action đặc quyền và thay đổi sau deploy.
- Route cũ vẫn nhận traffic dù đã thông báo deprecation.
- Có request tới function đáng lẽ **disabled**.
- Số job được enqueue khi PDP không có `Permit` (phải bằng **0**).
- Sự khác nhau giữa route inventory của API, gateway và deployment.

Giám sát giúp phát hiện sai lệch, nhưng **không** thay thế kiểm tra quyền tại server.

## 17. Ma trận kiểm thử hidden endpoint

Kiểm thử trên hệ thống sở hữu hoặc môi trường kiểm thử được phê duyệt, bằng principal có quyền rõ ràng. Mục tiêu là chứng minh **không có đường thực thi đặc quyền nào bỏ qua enforcement**.

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| User chưa đăng nhập gọi route maintenance | `401`/challenge phù hợp, không side effect |
| Viewer biết URL admin nhưng gọi trực tiếp | `Deny`; không cấp role/xóa dữ liệu/tạo job |
| Actor có `document:read` gọi `document:purge` | Không suy quyền purge từ read |
| Actor `tenant_admin@org_a` gọi route reindex org_b | `Deny`, không dùng role org_a cho org_b |
| Workload có scope reindex org_a gọi org_a | Có thể `Permit` khi các điều kiện khác hợp lệ |
| Workload reindex org_a gọi org_b | `Deny` |
| Client gửi `isAdmin=true`/`X-Internal-User` giả | Không được coi là thông tin cấp quyền |
| Endpoint không có trong OpenAPI nhưng đã đăng ký | Được phát hiện trong inventory; có authz contract |
| Nút admin bị ẩn bằng UI flag | API vẫn yêu cầu permission tại server |
| Feature flag disabled nhưng actor có role admin | Không thực thi action |
| Feature flag service timeout | Không mặc định enabled=true |
| V1 không có trong UI, V2 đã bảo vệ | V1 vẫn phải bảo vệ hoặc loại bỏ |
| Route alias hoặc method phụ | Không bỏ qua PEP |
| GraphQL mutation của cùng chức năng | Kiểm tra quyền tương đương REST |
| gRPC service gọi function trực tiếp | Kiểm tra workload/user scope |
| Worker nhận event nội bộ với tenant giả | Không chạy ngoài scope đã xác minh |
| Batch delete có item trái quyền | Không xóa trái quyền, đúng policy atomic/per-item |
| PDP trả `NotApplicable` | Không `Permit` |
| PDP/PIP timeout hoặc `Indeterminate` | Không có side effect, lỗi an toàn |
| ACL/role bị thu hồi nhưng cache còn `Permit` | Không vi phạm giới hạn thu hồi đã cam kết |
| Job enqueue khi có quyền, worker chạy sau khi bị thu hồi | Xử lý theo policy recheck/ủy quyền có thời hạn |
| Người khác đoán `jobId` để tải kết quả | Không truy cập nếu thiếu quyền `job:read-output` |
| Route admin mới thiếu security declaration | Build/test fail hoặc mặc định chặn |
| Endpoint đã loại bỏ nhưng gateway còn route đến service cũ | Test phát hiện route còn hoạt động |
| Policy cho phép nhưng transaction rollback | Không trả thành công giả; audit outcome đúng |
| Request bị deny vẫn phát queue event | Test thất bại: side effect phải bằng 0 |
| Response `403/404` chứa policy/tenant/owner bí mật | Test phát hiện rò rỉ thông tin |
| Gọi từ IP “nội bộ” nhưng principal không có grant | `Deny`, không tin IP như permission |

### Bài tập tình huống

**Tình huống A — Nút bị ẩn.** Developer dùng `if (user.isAdmin)` để ẩn/hiện nút “Xóa vĩnh viễn”. Backend `DELETE /internal/documents/{id}` không có authorization. Có vấn đề gì?

**Trả lời:** Có BFLA và có thể BOLA. Người dùng có thể gọi trực tiếp endpoint; backend phải kiểm tra `document:purge` và quyền trên object/tenant trước khi xóa.

**Tình huống B — Chỉ cho phép IP văn phòng.** Gateway giới hạn một route trong dải IP nội bộ nhưng không xác minh principal. Đã đủ chưa?

**Trả lời:** Chưa. IP là một rào chắn mạng, không chứng minh actor có quyền. Cần authentication/workload identity và scope action/tenant tại PEP.

**Tình huống C — Flag tắt tính năng.** UI không có nút export vì feature flag off, nhưng `POST /beta/export-all` vẫn enqueue job khi gọi trực tiếp. Sai ở đâu?

**Trả lời:** Flag chỉ kiểm soát hiển thị. Server phải chặn khi tính năng tắt, đồng thời đánh giá riêng permission `tenant:export` và scope dữ liệu.

**Tình huống D — API v1 bị quên.** `POST /v2/members/grant-role` đã có policy, trong khi `/v1/members/grant-role` vẫn dùng code cũ không check. Cách khắc phục?

**Trả lời:** Bảo vệ v1 bằng cùng policy hoặc loại bỏ route/định tuyến sau quy trình deprecation. Kiểm kê runtime, không chỉ tài liệu v2, và thêm test hồi quy cho cả hai.

**Tình huống E — Workload đặc quyền.** Reindex service được cấp quyền trên org_a. Caller đổi `tenantId` thành org_b trong body và worker làm theo. Vấn đề?

**Trả lời:** Bỏ qua phạm vi cấp quyền. Cần bind job vào tenant đã xác minh và kiểm tra workload grant, tenant/resource, policy tại lúc nhận và thực thi theo yêu cầu.

**Tình huống F — PDP không trả quyết định.** Policy service timeout; handler catch rồi gọi `enqueueReindex` để tránh ảnh hưởng vận hành. Có an toàn không?

**Trả lời:** Không. Đây là fail-open. Khi không thể xác minh `Permit`, PEP không được tạo job; trả lỗi an toàn và ghi audit phù hợp.

## 18. Checklist triển khai và kết luận

- [ ] Có inventory **mọi route/method/mutation/RPC/job trigger** được triển khai, kể cả hidden/beta/legacy?
- [ ] Mỗi function có action name riêng, scope loader và policy owner rõ ràng?
- [ ] Public route là ngoại lệ được khai báo và review tường minh, không do quên authz?
- [ ] Gateway bảo vệ mạng/xác thực tầng biên nhưng service vẫn enforce đúng action?
- [ ] Client/frontend flag chỉ điều khiển UX; server bảo vệ route kể cả khi gọi trực tiếp?
- [ ] Worker/service account có identity và grant theo tenant/job, không được “admin mọi nơi” ngầm?
- [ ] `Permit` chỉ được dùng khi subject/action/resource/context hợp lệ; `Deny`/`NotApplicable`/`Indeterminate` đều không thực thi?
- [ ] Side effect, queue job và ghi DB xảy ra sau authorization, có guard chống TOCTOU?
- [ ] API v1, alias, alternate methods, GraphQL, gRPC và async worker có kiểm tra tương đương?
- [ ] Feature disabled, lỗi config hoặc PIP/PDP timeout không dẫn tới fallback cấp quyền?
- [ ] Cache/refresh/revoke không tái sử dụng `Permit` vượt scope và thời hạn?
- [ ] Response lỗi không tiết lộ secret/policy/tenant; audit có decision và outcome tách biệt?
- [ ] CI/test phát hiện route thiếu security contract và kiểm thử truy cập đặc quyền thất bại?
- [ ] Endpoint debug/deprecated không còn cần được **gỡ khỏi production**, không chỉ ẩn khỏi UI/spec?

**Kết luận:** Hidden endpoint là một minh họa điển hình cho nguy cơ **Broken Function Level Authorization**: đường dẫn ít người biết không làm cho chức năng trở nên an toàn. Muốn bảo vệ đúng, cần kiểm kê tất cả điểm gọi thực tế, đặt **action rõ ràng** cho từng chức năng, xác minh principal/workload, kiểm tra **quyền trên đúng resource và tenant** tại server, dùng deny-by-default/fail-closed và kiểm thử các đường gọi trực tiếp. Kết hợp RBAC, ABAC, phân quyền theo đối tượng, kiểm toán và quản lý vòng đời endpoint sẽ giảm nguy cơ một chức năng bị ẩn trở thành đường leo thang đặc quyền.
