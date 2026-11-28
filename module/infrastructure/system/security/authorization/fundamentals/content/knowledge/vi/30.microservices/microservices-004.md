# Audience restriction: Giới hạn token đúng dịch vụ nhận trong microservices

## 1. Audience restriction là gì và giải quyết vấn đề nào?

**Audience restriction** là nguyên tắc giới hạn một credential/token cho **bên nhận được chỉ định** (*intended audience*). Trong hệ thống microservices, mỗi API bảo vệ cần xác minh rằng access token được phát **cho chính resource server/API đó**, chứ không chỉ là token có chữ ký hợp lệ từ một issuer được tin cậy.

Trong JSON Web Token (JWT), claim **`aud` (audience)** biểu diễn một hoặc nhiều định danh bên nhận. Ví dụ token phát cho dịch vụ báo cáo:

```json
{
  "iss": "https://identity.example.test/",
  "sub": "user-18",
  "aud": "urn:service:reports-api",
  "scope": "report:read",
  "exp": 1795855200
}
```

`reports-api` có thể nhận token trên **sau khi** xác minh chữ ký, issuer, audience, thời hạn, loại token, subject và các điều kiện khác. Nhưng `billing-api` **phải từ chối** token nếu audience của nó chỉ là `urn:service:reports-api`, ngay cả khi token còn hạn và issuer là một IdP chung.

> **Ý chính:** Một access token hợp lệ về mật mã **không đồng nghĩa** hợp lệ tại mọi API. `aud` hạn chế **nơi credential được dùng**, còn chính sách nghiệp vụ quyết định **ai được làm gì trên tài nguyên nào**.

Đây là nội dung thuộc chương **Microservices** trong module **SECURITY_AUTHORIZATION_FUNDAMENTALS**. Mục tiêu rộng hơn của module là phân quyền theo **subject – action – resource – context**, kết hợp RBAC/ABAC, quyền theo object/tenant, quyết định ở server, quản lý policy, kiểm toán và kiểm thử lỗ hổng truy cập.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt audience, issuer, subject, scope, client, token type và resource owner.
2. Giải thích cách **token substitution/confused deputy** xảy ra nếu một service bỏ qua `aud`.
3. Thiết kế **định danh audience chính xác** cho từng API và kiểm tra tại resource server.
4. Chọn cách xử lý chuỗi gọi **Browser → BFF/Gateway → Service A → Service B**.
5. Phân biệt **token relay**, **token exchange/downscoping**, **client credentials** và **on-behalf-of**.
6. Tránh nhầm lẫn **ID token**, access token, opaque token và JWT đa audience.
7. Tách audience restriction với **role/scope/tenant/object/field authorization**.
8. Thiết kế triển khai TypeScript, policy kiểm tra tại PEP/PDP, observability và negative tests.

## 2. Các khái niệm không được đánh đồng

| Thuộc tính | Câu hỏi trả lời | Ví dụ | Không tự chứng minh |
| --- | --- | --- | --- |
| `iss` (*issuer*) | Ai phát hành token? | `https://identity.example.test/` | Token được phát cho API hiện tại |
| `aud` (*audience*) | Token dành cho ai? | `urn:service:billing-api` | User có quyền xem invoice cụ thể |
| `sub` (*subject*) | Token nói tới chủ thể nào? | `user-18` hoặc service principal | Chủ thể là người thực sự gọi nếu thiếu binding |
| `scope`/permissions | Token tuyên bố phạm vi hành động nào? | `invoice:read` | API nhận đúng audience; ACL object hợp lệ |
| `client_id` / `azp` | Client nào được liên kết theo profile phát hành? | `web-bff` | Client là resource server đích |
| `exp`, `nbf`, `iat` | Token có hiệu lực khi nào? | Unix timestamp | Quyền chưa bị revoke theo policy |
| `jti` | Định danh token | `tok-91` | Token chỉ dùng được một lần |
| `cnf` | Thông tin ràng buộc khóa/holder (nếu profile hỗ trợ) | JWK thumbprint, cert binding | Business permission trên object |
| Tenant claim | Token nói tới tenant/scope nào? | `T1` | Object không thuộc tenant khác |
| Resource ID | Đối tượng đang được yêu cầu | `INV-42` | Caller có quyền trên đối tượng đó |

**Audience không phải role.** Một user có role `editor@T1` nhưng token `aud=reports-api` không được dùng ở `billing-api`. Ngược lại, token `aud=billing-api` chưa đủ để đọc `INV-90@T2` chỉ vì audience khớp.

### Access token khác ID token

- **ID token** của OpenID Connect chủ yếu dành cho **OAuth/OIDC client** (relying party) để xác nhận sự kiện xác thực và thông tin user theo profile; `aud` thường là **client ID**.
- **Access token** dành cho **resource server** được cấp quyền truy cập; `aud` chỉ resource API hoặc resource identifier mà authorization server đã phát cho token đó.
- Một ID token có chữ ký hợp lệ và user subject **không được dùng thay access token** để gọi backend chỉ vì cùng issuer.
- Với **opaque access token**, `aud` có thể không đọc được trực tiếp; resource server phải dùng **introspection/validation ở nguồn đáng tin**, kiểm intended audience và trạng thái token theo hợp đồng issuer.

Các hệ thống có profile token riêng; không đoán loại token chỉ bằng việc nó “có ba đoạn dấu chấm” hay chứa `sub`. Hãy dùng profile/metadata đáng tin và giới hạn những loại credential được API chấp nhận.

## 3. Tình huống: token Reports bị tái sử dụng ở Billing

Giả sử có ba service:

```text
Browser / BFF
    |
    | Access token T_REPORTS: aud=urn:service:reports-api
    v
Reports API
    |
    | Gọi nội bộ Billing API để lấy invoice summary
    v
Billing API
```

Nếu Reports API **chuyển nguyên** `Authorization: Bearer T_REPORTS` sang Billing, một Billing API chỉ xác minh chữ ký và `iss` có thể chấp nhận token **không dành cho mình**. Billing lúc đó bị **token substitution**: một token được cấp theo phạm vi tin cậy thấp hơn bị dùng như credential của resource server khác.

```mermaid
sequenceDiagram
    actor U as User / Browser
    participant R as Reports API
    participant B as Billing API
    participant I as Identity/STS
    U->>R: Bearer T_REPORTS (aud=reports-api)
    R->>R: Check iss, aud, expiry, scope, object
    R->>B: Bearer T_REPORTS (sai audience)
    B-->>R: 401 invalid_token / wrong_audience
    R->>I: Token exchange có kiểm soát (nếu được phép)
    I-->>R: T_BILLING, aud=billing-api, scope hẹp
    R->>B: Bearer T_BILLING (đúng audience)
    B->>B: Check token + quyền invoice/object/tenant
    B-->>R: Dữ liệu đúng phạm vi hoặc DENY
```

**Không phải cứ có lỗi wrong audience là service được phép đổi token.** Việc exchange cần policy cho Reports được gọi Billing, kiểm issuer, actor/delegation, target audience, requested scope và quyền nguồn; nếu policy không cho, dừng tại đó.

## 4. Audience restriction và nguyên tắc least privilege

Xét ba câu hỏi:

```text
Tôi tin ai phát hành token?
  → issuer trust, key/metadata, token type

Token được phát cho tôi không?
  → audience restriction

Hành động trên tài nguyên này có được phép?
  → RBAC/ABAC/object/tenant/SoD/context authorization
```

Audience restriction là **rào chắn giữa các service**, còn business authorization là **rào chắn giữa action/resource bên trong service**. Chúng bổ sung, không loại trừ nhau.

| Kiểm tra | Token Reports tại Reports | Token Reports tại Billing |
| --- | --- | --- |
| Signature và trusted issuer | Có thể hợp lệ | Có thể hợp lệ |
| Token chưa hết hạn | Có thể hợp lệ | Có thể hợp lệ |
| `aud` đúng service | **Đúng** | **Sai** |
| `scope` cho business action | Còn phải xét | Không cần cho đi tiếp sau audience mismatch |
| Tenant/object authorization | Bắt buộc | Không được chạy action nếu audience sai |

**Không thiết kế** một audience toàn hệ thống như `aud=all-services` chỉ để mọi service dễ nhận cùng token. Nó làm rộng blast radius khi credential bị lộ hoặc một service bị chiếm. Nếu có nhu cầu dùng token đa audience, phải có **lý do, issuer policy, trust boundary và kiểm soát cụ thể** — không là mặc định.

## 5. Định danh audience: ai quyết định và cách so sánh

Audience identifier có thể là URI hoặc chuỗi định danh có tính duy nhất trong hệ thống:

```text
urn:service:catalog-api
urn:service:billing-api
https://api.example.test/reports
api://payments-resource
```

Không có quy tắc mọi audience bắt buộc phải là URL gọi được. Điều quan trọng là **authorization server và từng resource server thống nhất một định danh exact**, được quản trị như cấu hình bảo mật.

### Quy tắc xác minh

1. API có **danh sách audience được cấu hình đáng tin**, không lấy từ request.
2. Kiểm `aud` theo **đúng ngữ nghĩa profile**: JWT cho phép string hoặc array các string.
3. Không dùng `startsWith`, substring, glob hoặc regex quá rộng để quyết định “gần giống”.
4. Không tự chuẩn hóa URI bằng cách bỏ path, domain suffix hoặc slash tùy tiện; nếu profile có normalization, thực hiện **nhất quán và được review**.
5. Không thay expected audience bằng `Host`, `Origin`, `X-Forwarded-Host` hoặc URL client tự khai.
6. Token thiếu `aud` không được mặc nhiên chấp nhận ở API yêu cầu audience restriction.

Ví dụ sai:

```ts
// SAI: billing-api dễ nhận token cho billing-api-admin/backup.
if (token.aud.toString().includes("billing-api")) {
  allow();
}
```

Ví dụ mô hình đúng:

```ts
const BILLING_AUDIENCE = "urn:service:billing-api";

function audienceMatches(
  aud: unknown,
  expected: string,
): boolean {
  if (typeof aud === "string") return aud === expected;
  if (Array.isArray(aud)) {
    return aud.length > 0 &&
      aud.every(v => typeof v === "string") &&
      aud.includes(expected);
  }
  return false;
}
```

Đây là **chỉ một helper so sánh audience**, không là bộ xác minh JWT an toàn. Production cần kiểm signature/issuer/algorithm/token type/time và các claim khác bằng thư viện chuẩn.

### Trường hợp `aud` là mảng

Một JWT có thể mang `aud: ["urn:service:billing-api","urn:service:reports-api"]`; khi đó cả hai nằm trong tập intended recipients về mặt claim. Tuy nhiên, **API chỉ nên chấp nhận multi-audience theo policy phát hành đã phê duyệt**. Với endpoint nhạy cảm, có thể yêu cầu audience đơn lẻ cho API đó để hạn chế tái sử dụng token.

Không lấy `aud` của **ID token** (thường là client ID) làm bằng chứng nó đã được phát cho Billing API.

## 6. Claim `scope` và audience là hai chiều độc lập

Một token có thể có:

```json
{
  "iss": "https://identity.example.test/",
  "aud": "urn:service:billing-api",
  "scope": "invoice:read invoice:export"
}
```

Trong OAuth 2.0, `scope` biểu diễn phạm vi được cấp theo thỏa thuận giữa authorization server/client/resource server; tên scope và cách diễn giải phụ thuộc API. **`scope` không tự định danh service nhận**. Ngược lại, `aud` không có nghĩa tất cả actions trong API đều được phép.

Một policy ví dụ:

```text
canExportInvoice =
  validAccessToken
  AND trustedIssuer
  AND audContains("urn:service:billing-api")
  AND hasScope("invoice:export")
  AND membershipActive(subject, verifiedTenant)
  AND invoice.tenantId == verifiedTenant
  AND invoice.status == approved
  AND objectACLAllowsExport(subject, invoice)
  AND noMandatoryDeny
```

Nhiều hệ thống có RBAC/permissions riêng thay cho `scope`; điều cần giữ là **audience đúng** và **business decision đúng**. Nếu JWT có claim `"scope":"admin"` nhưng Billing không định nghĩa scope đó hoặc không cho hành động này, phải không cấp quyền vì một chuỗi lạ.

## 7. Actor, workload và tài nguyên trong service-to-service calls

Một request nội bộ không chỉ có “một user ID”. Cần tách:

| Khái niệm | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| User/root actor | `user-18` | Người yêu cầu hành động |
| Calling service | `reports-api` | Workload thực sự thiết lập kết nối |
| Receiving service | `billing-api` | Audience cần kiểm |
| Delegation/on-behalf-of | Quyền Reports thực hiện một bước thay user | Có policy/scope/time riêng |
| Effective subject | User hoặc service principal theo use case | Đầu vào PDP đã được xác minh |
| Resource | `INV-42@T1` | Đối tượng nghiệp vụ trong Billing |

Đừng đổi `sub=user-18` thành `sub=reports-api` rồi cho rằng token vẫn chứng minh cùng quyền của user. Cũng không thể chỉ đưa `X-User-ID: user-18` do service gửi rồi dùng làm credential nếu header không được ràng buộc bằng trust/provenance đáng tin.

### Hai kiểu gọi service phổ biến

**User-delegated/on-behalf-of:** Reports cần Billing đọc dữ liệu cho user-18; STS cấp token audience Billing theo policy, có thể chứa actor/delegation context hoặc reference đáng tin. Billing vẫn xét quyền user-18 với invoice thực.

**Machine-to-machine:** Scheduler service thực hiện một tác vụ hệ thống được cấp riêng, dùng client credentials/capability với `sub` hoặc client principal của workload và `aud=billing-api`. Không giả đây là user-18 nếu tác vụ không do user đó yêu cầu; policy automation/SoD phải riêng.

## 8. Token forwarding: vì sao nguy hiểm?

**Token forwarding** là việc Service A gửi nguyên access token nó nhận tới Service B. Nó có thể được thiết kế hợp lệ **chỉ khi** token thực sự được phát cho các audience liên quan và mô hình trust/delegation cho phép. Với token `aud=A` duy nhất, chuyển tiếp nó sang B là sai.

```mermaid
flowchart LR
    U["User / BFF"] -->|"Token aud=A"| A["Service A"]
    A -.->|"Forward token aud=A"| B["Service B"]
    B -->|"Check aud=B: DENY"| D["No business action"]
    A -->|"Trusted exchange / STS"| I["Issuer / STS"]
    I -->|"Token aud=B, scope hẹp"| A
    A -->|"Token aud=B"| B
```

**Hệ quả khi bỏ audience restriction:**

- Token bị lộ từ Service A có thể được thử ở các service khác chung issuer.
- Service A bị chiếm có thể truy cập B dưới danh tính user dù user không định gửi token cho B.
- Chính sách scope/tenant của một API có thể bị diễn giải nhầm tại API khác.
- Một gateway kiểm token chung có thể tạo **confused deputy** khi gọi service nội bộ quyền rộng.
- Audit không còn rõ “token thực sự được phát cho resource nào” và đường trao quyền nào hợp lệ.

Không dùng token **có nhiều scope** như một “vé đi mọi service”; phạm vi scope và resource audience phải được thiết kế cùng nhau.

## 9. Trust boundary qua gateway, BFF và service mesh

Một sơ đồ phổ biến:

```text
Browser
  │
  ▼
Web BFF / API Gateway
  │
  ├──> Catalog API
  │        └──> Pricing API
  │
  └──> Billing API
           └──> Payments API
```

**API Gateway** có thể xác minh token ngay tại edge, nhưng nếu backend cũng có đường gọi nội bộ hoặc gateway cấu hình sai, resource server không được ngầm coi “qua gateway là có quyền”. Có thể có hệ thống trust gateway theo hợp đồng rõ (token exchange, mTLS và signed forwarded identity), nhưng vẫn phải kiểm audience/identity/scope theo **điểm trust** đã thiết kế và bảo vệ nghiệp vụ tại domain boundary.

**Service mesh mTLS** chứng minh workload nào mở kết nối (khi mesh identity được cấu hình đúng), không tự chứng minh token user được phát cho Billing, càng không chứng minh quyền đọc `INV-42`. mTLS và audience restriction là hai lớp khác nhau.

| Lớp | Chứng minh | Vẫn cần |
| --- | --- | --- |
| Browser login / BFF session | User đã xác thực với web app | Business authorization |
| Gateway JWT validation | Token hợp lệ cho audience được gateway cấu hình | Chính sách của downstream và scope forwarding |
| Mesh mTLS | Calling workload/service identity | User delegation, token audience nếu có, object permission |
| Billing JWT validator | Token được phát cho Billing | Role/tenant/invoice/field/SoD |
| Database/owner PEP | Action được cấp trên object thực | State/field/version tại commit |

### BFF không nên trả access token rộng về browser

Một BFF có thể giữ token/refresh credential ở server và dùng session cookie bảo vệ cho browser. Khi BFF gọi Billing hoặc Reports, nó xin **token đúng audience** và chỉ chuyển dữ liệu được phép về browser. Cookie session của BFF không phải access token dành cho mọi microservice.

## 10. Khi cần token exchange và downscoping

Đối với luồng nhiều service, một **Security Token Service (STS)** có thể cấp credential mới giới hạn audience và scope. OAuth 2.0 Token Exchange (RFC 8693) mô tả một cơ chế chuẩn để trao đổi token khi authorization server và profile hỗ trợ; OAuth 2.0 Resource Indicators (RFC 8707) có thể hỗ trợ client chỉ rõ resource API mong muốn.

Ví dụ khái niệm:

```http
POST /oauth2/token
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-auth-placeholder>

grant_type=urn:ietf:params:oauth:grant-type:token-exchange&
subject_token=<T_REPORTS_PLACEHOLDER>&
subject_token_type=urn:ietf:params:oauth:token-type:access_token&
audience=urn:service:billing-api&
scope=invoice:read
```

**Đây chỉ là ví dụ protocol**: hỗ trợ tham số, client authentication, loại subject/actor token và policy cụ thể tùy authorization server. Client **không tự được phép** yêu cầu `audience=billing-api`; STS phải xác minh client/requester, token nguồn, delegation, phạm vi mới và chính sách của resource đích.

### Không được mở rộng quyền qua exchange

```text
Nguồn: T_REPORTS cho Reports, quyền đọc báo cáo.
Yêu cầu: một token Billing có invoice:delete, payment:release.

Nếu không có delegation/trust policy tường minh:
  => STS từ chối. Không biến scope rộng hơn thành hợp lệ.
```

Đôi khi token nguồn không chứa trực tiếp scope của B (ví dụ Reports có một entitlement tổng hợp `report:read` nhưng Billing cần `invoice:summary:read`). Khi đó STS phải có **mapping/ủy quyền được review** để cấp scope B; không chỉ làm phép so sánh chuỗi scope đơn giản rồi tự thêm quyền.

### Token mới cần có audience đích

```json
{
  "iss": "https://identity.example.test/",
  "sub": "user-18",
  "aud": "urn:service:billing-api",
  "scope": "invoice:summary:read",
  "exp": 1795855500,
  "act": {"sub": "urn:service:reports-api"}
}
```

`act` ở đây là **minh họa actor claim** trong một profile có hỗ trợ; việc có một claim này không tự chứng minh toàn bộ chain hay SoD. Billing cần kiểm issuer phát hành đáng tin, token profile, audience, scope, impersonation/delegation constraints, tenant/object. Không cho client tự tạo JSON chứa `act` rồi coi là bằng chứng.

## 11. Client credentials và “service token” không đại diện user

Khi cron/worker cần thực hiện một công việc độc lập, nó có thể dùng OAuth client credentials hoặc workload identity để lấy access token **audience của API cần gọi**. Ví dụ:

```text
scheduled-reconciliation (workload)
    ├── credential: workload identity đã xác thực
    ├── request token: aud=urn:service:billing-api
    └── scope: reconciliation:read (được cấp riêng)
```

Không có lý do gì token máy này được `invoice:approve` chỉ vì service chạy ở cluster tin cậy. Business policy phải có hạn chế tenant, batch, object, purpose, approval và audit khi cần.

| Trường hợp | Cách cấp quyền hợp lệ | Sai lầm |
| --- | --- | --- |
| User xem invoice qua Reports | User-delegated token cho Billing với scope hẹp | Forward token aud=Reports |
| Worker đối soát định kỳ | Service principal + policy automation | Giả `sub=user-admin` |
| Support impersonate user | Impersonation credential được kiểm tra riêng | Tin `X-Impersonate-User` tự gửi |
| Gateway gọi Pricing cho Catalog | Workload audience Pricing và nghiệp vụ phù hợp | Dùng một token toàn cluster |

## 12. Audience restriction không thay tenant, object và field authorization

Giả sử Billing đã xác minh `aud=urn:service:billing-api`, nhưng request:

```http
GET /tenants/T2/invoices/INV-90
Authorization: Bearer <valid-token-for-billing>
```

Actor chỉ có `finance_viewer@T1`. Audience đúng vẫn **không được** trả invoice T2. API cần đối chiếu **tenant membership đang hiệu lực**, invoice thực, object ACL, state, field permissions và context; một token có scope `invoice:read` cũng không tự cho quyền trên mọi invoice.

| Kiểm soát | Ví dụ |
| --- | --- |
| Audience | Token chỉ dành cho Billing API |
| Function | `invoice:read`, không tự có `invoice:export` |
| Tenant | Role@T1 không dùng trên object@T2 |
| Object | Chỉ invoice được owner/team/ACL chia sẻ |
| Field | Không tự xuất `bankAccount`, `internalNotes` |
| SoD | Creator không tự approve theo policy |
| Context | MFA, purpose, session validity và policy revision |

**BOLA/IDOR** vẫn xảy ra nếu service nhận token đúng audience nhưng chỉ query theo `invoiceId`, bỏ tenant/owner. **BFLA** vẫn xảy ra nếu token đúng audience và API chỉ check login trước khi gọi `payment:release`.

## 13. Thiết kế audience catalog cho hệ thống microservices

Một catalog giúp service owner và IdP thống nhất audience theo **resource server**, không phụ thuộc tên endpoint ngẫu nhiên:

| Resource server | Audience ID gợi ý | Nhóm hành động (minh họa) |
| --- | --- | --- |
| Catalog API | `urn:service:catalog-api` | `product:read`, `product:update` |
| Reports API | `urn:service:reports-api` | `report:read`, `report:export` |
| Billing API | `urn:service:billing-api` | `invoice:read`, `invoice:approve` |
| Payments API | `urn:service:payments-api` | `payment:read`, `payment:release` |
| Identity Administration API | `urn:service:identity-admin-api` | `role:grant`, `policy:manage` |

**Không được dùng một token có audience Reports để gọi Billing chỉ vì cùng tenant hoặc cùng namespace.** Bảo mật token giữa service không tự động tăng chỉ vì chia mỗi endpoint thành một audience; chọn mức phân tách có ý nghĩa theo **trust boundary, issuer policy, scope và blast radius**.

### API gateway và microservices nằm trong cùng một resource boundary?

Trong một số kiến trúc, gateway là resource server OAuth duy nhất, còn backend nhận **identity assertion ngắn hạn** hoặc workload token từ gateway. Khi đó audit và PEP phải chứng minh:

1. Gateway kiểm token audience **của gateway** theo issuer contract.
2. Gateway phát credential nội bộ **chỉ cho service đích**, với issuer/trust/key và TTL được kiểm soát.
3. Backend không nhận header actor/tenant do client internet tự đặt; network path và workload identity được khóa.
4. Backend áp **business authorization** trên action/object/tenant/field, không chỉ tin là gateway đã đăng nhập.
5. Nếu một backend nhận trực tiếp external access token, backend vẫn kiểm token **đúng audience của nó** theo profile.

Không khẳng định “mọi backend phải so aud=backend-name” nếu hệ thống có **một resource server logic** với trust boundary khác đã thiết kế. Nhưng cần tài liệu rõ credential nào được chấp nhận ở mỗi boundary và vì sao.

## 14. Multi-audience tokens và những đánh đổi

JWT `aud` có thể là string hoặc mảng. Việc dùng nhiều audience không tự sai cú pháp, nhưng làm một token có thể được trình tại nhiều nơi:

```json
{
  "iss": "https://identity.example.test/",
  "sub": "user-18",
  "aud": [
    "urn:service:reports-api",
    "urn:service:billing-api"
  ],
  "scope": "report:read invoice:summary:read"
}
```

| Thiết kế | Ưu điểm | Rủi ro |
| --- | --- | --- |
| Token có **một audience** mỗi API | Cô lập nơi token dùng; rõ quyền | Cần exchange/credential management khi gọi nhiều API |
| Token nhiều audience có chủ ý | Giảm số lần xin credential ở một số luồng | Token lộ tại A có thể dùng tại B trong phạm vi phát hành |
| Token có một audience tổng hợp cho trust boundary chung | Phù hợp gateway như một resource server logic | Cần bảo vệ downstream bằng credential/policy độc lập |
| Audience cực rộng kiểu `any`/wildcard | Dễ cấu hình ban đầu | Tăng blast radius, khó audit và hạn chế |

Nếu chọn multi-audience, cần **issuer consent/policy**, scope tách bạch, lifetime ngắn phù hợp, downstream checking, sender-constrained token nếu threat model yêu cầu, và test token từ A trên B. Đừng để B nhận `aud` chỉ chứa A hoặc tự coi một scope chung `api:access` đủ để làm mọi hành động.

### Chính sách “một audience duy nhất” trên API nhạy cảm

Một Billing API có thể yêu cầu:

```text
aud phải chính xác "urn:service:billing-api"
hoặc array chỉ gồm đúng một giá trị đó;
những array có thêm audience khác bị từ chối.
```

Đây là **policy tăng cường** tùy kiến trúc và issuer contract, không phải yêu cầu của mọi JWT. Nếu issuer có phát token mảng hợp lệ, resource server phải phối hợp thay đổi policy, không tùy tiện chặn toàn hệ thống không đánh giá tác động.

## 15. JWT validation pipeline ở resource server

Một API không được chỉ `decode` JWT rồi kiểm `aud`. Quy trình tham chiếu:

```mermaid
flowchart TD
    A["Bearer token từ client"] --> B{"Token format/profile được chấp nhận?"}
    B -->|Không| X["Không thực thi action"]
    B -->|Có| C["Verify cryptographic signature + trusted key/algorithm"]
    C --> D["Check issuer, exp, nbf và token profile"]
    D --> E{"Audience đúng resource server?"}
    E -->|Không| X
    E -->|Có| F["Validate subject/client/delegation context"]
    F --> G["Check scope/function permission"]
    G --> H["Load tenant/object/ACL/state từ nguồn tin cậy"]
    H --> I{"PDP PERMIT cuối?"}
    I -->|Không| X
    I -->|Có| J["PEP thực thi, chặn field/TOCTOU"]
```

Các điều kiện có thể được thực hiện ở middleware/STS/PDP và thứ tự triển khai tùy framework, nhưng **không được công bố dữ liệu hay tạo side effect trước khi có quyết định cuối hợp lệ**.

### Danh sách kiểm tra JWT cụ thể

- **Signature/algorithm:** Chỉ chấp nhận algorithms được issuer profile duyệt; không accept `alg:none` hoặc thuật toán ngoài allowlist.
- **Key trust:** Resolve public keys từ JWKS endpoint đã cấu hình cho issuer tin cậy; không để token tự chỉ định arbitrary key URL để verifier đi lấy.
- **Issuer:** Kiểm `iss` đúng issuer trust; đừng chấp nhận mọi issuer có khóa hợp lệ.
- **Audience:** Kiểm chính xác `aud` theo resource server và policy về multi-audience.
- **Token type:** Ngăn ID token hoặc token issuer/profile khác bị dùng như access token; kiểm `typ`/metadata khi hợp đồng yêu cầu.
- **Time:** Kiểm `exp`, `nbf` và lifetime/clock skew theo profile; yêu cầu `exp` khi API cần.
- **Subject/client:** Xác minh `sub`, caller, `client_id`, delegation/actor claims theo use case; không coi các trường đó là tự chứng thực ngoài issuer contract.
- **Sender constraint:** Nếu token dùng DPoP hoặc mTLS certificate binding, phải verify holder và proof cho request hiện tại.
- **Status/revocation:** JWT tự chứa không tự bị thu hồi khi role hoặc session đổi; cần chính sách freshness/introspection/epoch.
- **Business policy:** Xác minh scope, tenant, object, ACL, state, field, SoD, MFA và context ở đúng điểm.

## 16. TypeScript: kiểm JWT bằng thư viện thay vì parse thủ công

Ví dụ TypeScript dùng thư viện `jose` để trình bày **access token JWT profile** có `typ=at+jwt`, chữ ký RS256, issuer và một audience của Billing. Đây là **mẫu minh họa cần điều chỉnh theo issuer thực tế**, không thay chứng nhận an toàn cho production.

```ts
import { createRemoteJWKSet, jwtVerify } from "jose";
import type { JWTPayload } from "jose";

const ISSUER = "https://identity.example.test/";
const EXPECTED_AUDIENCE = "urn:service:billing-api";

// URL cố định trong cấu hình tin cậy; KHÔNG lấy từ header/payload JWT.
const jwks = createRemoteJWKSet(
  new URL("https://identity.example.test/.well-known/jwks.json")
);

type VerifiedBillingToken = {
  subjectId: string;
  issuer: string;
  audience: string;
  scopes: ReadonlySet<string>;
  tokenExpiresAt: number;
};

function requireSingleAudience(
  aud: JWTPayload["aud"],
): void {
  if (typeof aud === "string") {
    if (aud !== EXPECTED_AUDIENCE) throw new Error("wrong-audience");
    return;
  }
  if (Array.isArray(aud) && aud.length === 1 &&
      aud[0] === EXPECTED_AUDIENCE) {
    return;
  }
  throw new Error("wrong-or-multiple-audiences");
}

async function verifyBillingAccessToken(
  rawToken: string,
): Promise<VerifiedBillingToken> {
  const { payload, protectedHeader } = await jwtVerify(rawToken, jwks, {
    issuer: ISSUER,
    audience: EXPECTED_AUDIENCE,
    algorithms: ["RS256"],
    clockTolerance: 10, // giây; chỉ khi policy cho phép skew này.
  });

  // Profile minh họa yêu cầu typ; phải thống nhất với STS phát token.
  if (protectedHeader.typ !== "at+jwt") {
    throw new Error("unexpected-token-type");
  }
  requireSingleAudience(payload.aud);

  if (typeof payload.sub !== "string" || payload.sub.length === 0 ||
      typeof payload.exp !== "number" || !Number.isFinite(payload.exp)) {
    throw new Error("missing-required-access-token-claims");
  }
  if (typeof payload.scope !== "string") {
    throw new Error("invalid-scope-claim");
  }
  const scopes = new Set(payload.scope.split(" ").filter(Boolean));
  return {
    subjectId: payload.sub,
    issuer: ISSUER,
    audience: EXPECTED_AUDIENCE,
    scopes,
    tokenExpiresAt: payload.exp,
  };
}
```

**Giới hạn của ví dụ:**

1. Cần kiểm code/chức năng với phiên bản `jose` dự kiến và metadata thực từ IdP; đây không phải khẳng định mọi OAuth access token dùng RS256 hay `typ=at+jwt`.
2. JWKS URL/issuer là **cấu hình được pin**, triển khai HTTPS và key rotation, kiểm phép chọn issuer/JWKS trong môi trường multi-issuer.
3. Code không tự xác minh `client_id`, `act`, DPoP/mTLS, delegation hoặc tenant claim; nếu policy cần, bổ sung từ các nguồn có thẩm quyền.
4. `scope` cần được map sang **action được handler xác định**, không nhận action từ request body.
5. Một JWT hợp lệ có thể vẫn bị từ chối khi session/grant/membership đã revoke.
6. Nếu profile cho `aud` nhiều recipient, không dùng `requireSingleAudience` mà phải xây chính sách multi-audience có kiểm soát. **Không bỏ toàn bộ audience checking** để hỗ trợ mảng.

### Tại sao `decodeJwt` không đủ?

```ts
// SAI: chỉ decode payload không xác minh nguồn/chữ ký.
const payload = JSON.parse(
  Buffer.from(rawToken.split(".")[1], "base64url").toString("utf8")
);
if (payload.aud === EXPECTED_AUDIENCE) allow();
```

Attacker có thể tự tạo payload với `aud` mong muốn nếu chữ ký không được xác minh. Đừng triển khai JWT verifier bằng regex/base64 tự viết; dùng thư viện trưởng thành, cấu hình đúng issuer/keys/profile.

## 17. TypeScript: PEP tại handler sau khi xác minh audience

Giả sử `verifyBillingAccessToken` được gọi ở auth middleware, action do route thực xác định:

```ts
type BusinessAction = "invoice:read" | "invoice:export";

type VerifiedTenantContext = {
  actorId: string;
  tenantId: string;
  active: boolean;
  permittedActions: ReadonlySet<BusinessAction>;
};

type Invoice = {
  id: string;
  tenantId: string;
  status: "draft" | "approved" | "deleted";
  classification: "internal" | "restricted";
};

function decideBillingAction(
  token: VerifiedBillingToken,
  tenant: VerifiedTenantContext,
  action: BusinessAction,
  invoice: Invoice | null,
): "PERMIT" | "DENY" {
  if (tenant.actorId !== token.subjectId ||
      tenant.active !== true ||
      !token.scopes.has(action) ||
      !tenant.permittedActions.has(action) ||
      !invoice || invoice.tenantId !== tenant.tenantId ||
      invoice.status === "deleted") return "DENY";

  if (invoice.classification !== "internal") return "DENY";
  if (action === "invoice:export" &&
      invoice.status !== "approved") return "DENY";

  return "PERMIT";
}

async function handleInvoiceRoute(request: Request) {
  const route = getMatchedBillingRouteFromTrustedRouter(request);
  const rawToken = extractSingleBearerToken(request);
  const token = await verifyBillingAccessToken(rawToken);
  const tenant = await loadVerifiedTenantEntitlement(
    token.subjectId, route.requestedTenantId
  );
  const invoice = await loadInvoiceByTenantAndId(
    tenant.tenantId, route.invoiceId
  );
  // Action đến từ route registry, KHÔNG từ body hoặc token.scope tự chọn.
  const action: BusinessAction = route.businessAction;
  if (decideBillingAction(token, tenant, action, invoice) !== "PERMIT") {
    throw new ForbiddenOrNotFoundError();
  }
  return executeBillingRouteWithFieldAndStateGuards(
    route, token, tenant, invoice
  );
}
```

`getMatchedBillingRouteFromTrustedRouter`, `extractSingleBearerToken`, `loadVerifiedTenantEntitlement`, `loadInvoiceByTenantAndId`, `executeBillingRouteWithFieldAndStateGuards` là **adapter/pseudocode cần triển khai**. Mọi `401`/`403`/`404`/`503` phải được xử lý theo API contract mà **không chạy side effect**. Nếu service thực sự dùng `client_credentials` không có user subject, cần evaluator riêng cho **workload principal**; không tự cấp role user cho subject máy.

### Field và write guard còn bắt buộc

Ví dụ `invoice:read` được `PERMIT` nhưng response không được tự trả toàn bộ ORM entity chứa số tài khoản. Với `invoice:export`, cần kiểm loại file, recipient, TTL, ACL và state ở điểm công bố. Nếu đã authorize lúc read nhưng invoice đổi status trước commit, phải có **state/version precondition** hoặc consistency contract rõ.

## 18. Opaque token và introspection

Không phải access token nào cũng là JWT mà resource server có thể verify cục bộ. Với **opaque reference token**, API có thể gọi **authorization server introspection** (RFC 7662) hoặc endpoint xác minh tương đương:

```text
Billing → trusted token introspection (authenticated caller)
       ← active=true,
         issuer/context hợp lệ,
         aud=urn:service:billing-api,
         scope=invoice:read,
         sub=user-18,
         exp=...
```

**Không chỉ kiểm `active=true`**. Cần kiểm audience/resource server, token type, issuer/provider trust, expiry và các claim bắt buộc từ phản hồi đáng tin. Không chấp nhận introspection response do client tự gửi hoặc qua HTTP không được bảo vệ.

### Cache introspection

| Cách cache | Rủi ro | Yêu cầu |
| --- | --- | --- |
| Cache `active=true` vô thời hạn | Token đã revoke vẫn dùng | TTL/freshness hoặc kiểm tại use theo SLA |
| Cache chỉ theo `sub` | Quyền dùng lẫn token/audience | Bind token identity, audience, issuer, scope/tenant khi cần |
| Cache kết quả API chung nhiều service | `aud=A` bị dùng tại B | Audience restriction ở mỗi verifier |
| Không cache đối với action nhạy cảm | Tăng round trip nhưng giảm stale | Tính sẵn sàng/fail-closed cần được thiết kế |

Nếu introspection/PIP timeout, không biến lỗi thành `PERMIT`. Có thể trả lỗi tạm thời và retry an toàn, tùy use case; không giả rằng token từng hợp lệ mãi hợp lệ.

## 19. Token type confusion và cross-JWT confusion

Một issuer có thể phát **nhiều loại JWT**: ID token, access token, service assertion, refresh token dạng khác hoặc credential cho event. Nếu resource server chỉ thấy “JWT đúng chữ ký” mà không kiểm đúng **mục đích và profile**, token loại này có thể bị dùng sai chỗ.

| Credential | Intended recipient | Rủi ro nếu nhầm |
| --- | --- | --- |
| OIDC ID token | Client/Relying Party | API nhận ID token như access token |
| OAuth access token Billing | Billing API | Dùng tại Reports hoặc Payments |
| Client assertion | Authorization server/token endpoint | API nhận assertion như user token |
| Signed event payload | Event consumer được định nghĩa | API coi event như grant quyền |
| Password reset token | Reset endpoint | Trình cho API business action |

**Cross-JWT confusion** có thể xảy ra khi các token dùng chung issuer/keys/claims nhưng khác profile. Hạn chế bằng `aud` đúng đích, `typ`/token-use claim theo hợp đồng, issuer trust phù hợp và validation rules **phân biệt** từng loại. Đừng dựa vào `kid` hoặc tên file JWKS để suy token tự động là access token.

## 20. Audience và sender-constrained tokens

Audience restriction giới hạn **resource server nhận**, nhưng token bearer vẫn có thể bị ai đó chiếm và sử dụng **ở chính audience hợp lệ**. Khi threat model yêu cầu chống token replay/credential theft, có thể dùng **sender-constrained tokens**:

- **Mutual TLS (mTLS) access tokens:** token gắn với chứng chỉ client; receiving API xác minh chứng chỉ của kết nối theo profile.
- **DPoP:** client tạo proof gắn với method/URL/thời điểm/nonce/holder key khi profile hỗ trợ; API kiểm proof và binding tới token.

```text
Audience check:
  Token này có dành cho Billing?

Sender constraint check:
  Người trình token có thực sự sở hữu khóa mà token được ràng buộc?

Business check:
  Caller/actor có quyền invoice:export INV-42@T1 không?
```

Ba điều kiện bổ sung, không thay nhau. DPoP/mTLS cần triển khai đầy đủ issuer/holder binding, time/replay controls và gateway forwarding; chỉ nhìn thấy claim `cnf` trong JSON không đủ xác minh holder.

## 21. Audience restriction và quyền ở service mesh

Một service mesh có thể dùng service identity và policy như “reports-api workload được gọi Billing read endpoint”. Đây là **workload authorization** hữu ích, nhưng chưa thay user/business permission.

```text
Workload policy:
  allow(src=reports-api, dst=billing-api, operation=invoice-summary)

User/business policy:
  allow(user-18, invoice:read, INV-42@T1, context)
```

Không nên kết hợp hai câu hỏi theo `OR`:

```text
SAI: allow if workloadAllowed OR userAllowed
ĐÚNG theo ví dụ: workloadAllowed AND user/business policy hợp lệ
```

Với workload automation không có user, thay `userAllowed` bằng **service-specific business policy** được review; không bỏ business PEP. Nếu gateway/mesh ủy quyền authn cho proxy, phải bảo đảm backend không thể được gọi qua một đường đi bỏ qua proxy policy hoặc chấp nhận fake forwarded headers.

## 22. Token exchange: mapping quyền và actor chain

Khi Reports yêu cầu STS cấp token Billing, cần kiểm ít nhất:

| Câu hỏi | Bằng chứng cần có |
| --- | --- |
| Reports có phải client/workload được phép exchange? | Client authn, workload IAM, trust policy |
| Token nguồn hợp lệ cho issuer/profile và ràng buộc nào? | Signature/introspection, expiry, audience nguồn, holder |
| Resource `billing-api` có được phép làm audience đích không? | Allowed target audiences và delegation contract |
| Requested Billing action nằm trong thẩm quyền nguồn đã ủy quyền? | Mapping policy, scope attenuation, entitlement |
| Actor thật và acting service được biểu diễn ra sao? | `sub`, actor claim/ref và chain được STS bảo đảm |
| Có tenant/object giới hạn không? | Grant/resource binding và PIP |
| Token downstream có expiry, audience, issuer đúng không? | Token issuance và recipient validation |
| Revoke/từ chối exchange có được áp không? | Grant status, policy version, audit |

**Không nên coi token exchange là “chuyển chuỗi aud”**. Đó là một **quyết định cấp credential mới**. Nếu token nguồn không có quyền Billing thì STS phải từ chối, trừ trường hợp có trust mapping/ủy quyền hợp lệ được định nghĩa.

### Downscoping và giới hạn thời hạn

```text
Input context: actor u18, Reports scope=report:read,
  delegated permission = xem invoice summary của chính report T1
  expiry = 10:15

Issued Billing token:
  aud = billing-api
  scope = invoice:summary:read
  tenant = T1 (có kiểm chứng)
  expiry <= 10:15
  actor/provenance được giữ theo issuer contract
```

Nếu token Billing cho `invoice:delete`, `tenant:grant-role` hoặc cho tenant T2, issuance không còn đúng attenuation/trust mapping. `exp` của token con không nên vượt thời hạn của thẩm quyền ủy quyền nguồn nếu policy không có grant độc lập.

## 23. Audience policy ở cấu hình resource server

Mỗi service nên có một chính sách **phát hành và xác minh token** tường minh, được quản trị theo phiên bản. Ví dụ policy-as-data dạng pseudocode:

```yaml
policyId: billing-access-token
version: 7
resourceServer: billing-api
trustedIssuer: https://identity.example.test/
acceptedTokenTypes: [oauth-access-token-jwt]
acceptedAlgorithms: [RS256]
trustedJwksUri: https://identity.example.test/.well-known/jwks.json
acceptedAudience:
  values: [urn:service:billing-api]
  requireSingleAudience: true
requireClaims: [iss, aud, sub, exp]
clockSkewSeconds: 10
onUnknownIssuer: DENY
onAudienceMismatch: DENY
onMissingTokenProfile: DENY
onValidationError: DO_NOT_PERMIT

routeActions:
  invoice.details.get: invoice:read
  invoice.export.post: invoice:export
  invoice.approve.post: invoice:approve
```

Đây **không phải cú pháp thực thi của một engine cụ thể**. Bản production cần phân biệt `typ`, access-token format, KID/key rotation, token-binding, OAuth client policy, `scope`/permissions và audience của endpoint phụ. Việc đổi `acceptedAudience` là **thay đổi ranh giới tin cậy**, phải được review như một thay đổi bảo mật.

### Cấu hình kiểm audience bằng request là lỗ hổng

Không viết:

```ts
// SAI: client có thể gửi Host hoặc header để tự chọn expected audience.
const expectedAud = request.headers.get("X-Expected-Audience")!;
verifyJwt(token, { audience: expectedAud });
```

Hoặc:

```ts
// SAI: dùng aud token để làm expected audience -> kiểm tra vô nghĩa.
const expectedAud = decodeJwt(token).aud;
verifyJwt(token, { audience: expectedAud });
```

`expectedAudience` phải đến từ **resource-server configuration/route policy đã được phê duyệt**, không từ token chưa xác minh hoặc route param tự do.

## 24. Một token cho nhiều tenant không tự cấp quyền cho mọi tenant

Token `aud=billing-api` có thể có subject được phép làm việc ở nhiều tenant. Audience chỉ định **API**, không định danh object tenant cụ thể.

```text
JWT: iss=IdP, aud=billing-api, sub=user-18, scope=invoice:read
IAM: user-18 chỉ có finance_viewer@T1
Request: GET /tenants/T2/invoices/INV-90

Kết quả:
  token audience hợp lệ
  tenant/object permission không hợp lệ
  => Không công bố INV-90
```

Nếu product đặt tenant trong token claim, cần phân biệt **tenant được issuer xác minh** với **tenant được user chọn trong path**; tại điểm hành động phải kiểm membership và resource owner theo mô hình hiệu lực. Không tin header `X-Tenant-ID` hay subdomain caller khai nếu không có canonical resolver đã được xác minh.

### SQL chặn object-level và tenant-level bypass

```sql
-- :verified_actor_id và :verified_tenant_id đến từ trusted context,
-- không phải body tenantId; :invoice_id là đầu vào phải kiểm scope.
SELECT i.id, i.tenant_id, i.status, i.version
FROM invoices AS i
JOIN tenant_memberships AS m
  ON m.tenant_id = i.tenant_id
 AND m.subject_id = :verified_actor_id
 AND m.active = TRUE
WHERE i.id = :invoice_id
  AND i.tenant_id = :verified_tenant_id
  AND m.can_read_invoices = TRUE;
```

Chỉ truy vấn trên **chưa thay thế object ACL** khi có ownership/team restrictions; và nó không tự chứng minh **JWT đúng audience** — tầng API PEP phải kiểm token trước. Nếu membership từ IAM ở database khác, cần consistency model theo role revoke và giao dịch nhạy cảm.

## 25. Service routing, API aliases và audience confusion

Một API có thể chạy qua nhiều hostname, gateway, vùng triển khai hoặc phiên bản:

```text
https://api.example.test/billing
https://billing.internal.example.test
https://billing-v2.internal.example.test
```

**Địa chỉ mạng không tự là audience.** Một **resource server logic** có thể dùng cùng audience ở nhiều hostname/vùng nếu policy thống nhất; cũng có thể tách audience cho admin/public interfaces nếu trust boundary khác nhau.

### Những câu hỏi khi thiết kế

1. Billing v1 và v2 có cùng resource boundary, issuer và scope semantics không?
2. Gateway có rewrite path từ `/api/invoices` sang backend nào? Backend nhận token gì?
3. `Host`/`X-Forwarded-Host` do reverse proxy tin cậy đặt hay client có thể giả?
4. Blue-green deployment có cùng audience hợp lệ không, có policy rollback an toàn không?
5. Admin endpoint được tách audience/issuer hoặc permission riêng chưa?
6. Có đường bypass proxy tới pod/service mà không áp audience guard không?
7. Nếu API gateway và service mesh cùng validate JWT, chúng có **cấu hình audience/policy tương thích** không?

**Không xây allowlist bằng cách match chuỗi hostname bất kỳ**. Thay đổi aliases cần đối chiếu **resource server logical ID** và contract phát hành token. Việc backend tự chấp nhận mọi audience của cùng issuer chỉ để “hỗ trợ migration” là một **mở rộng quyền ngầm**.

## 26. Multi-issuer và key rotation không được làm yếu audience

Một nền tảng có thể chấp nhận nhiều IdP do doanh nghiệp liên kết. Mỗi issuer cần **cặp trust configuration** gồm issuer identity, JWKS/validation method, token profile, accepted audiences và mapping subject/tenant. Không lấy `iss` từ token chưa xác minh làm URL tùy ý để tải key.

| Rủi ro | Thiết kế kiểm soát |
| --- | --- |
| Issuer A phát token aud=Billing nhưng tenant mapping khác Issuer B | Ràng buộc issuer → tenant/subject mapping đã review |
| `kid` trùng giữa hai issuer | Lookup key trong trust set **của issuer đã cho phép**, không toàn cục |
| Key rotation làm verifier dùng key cũ | JWKS cache/rotation plan, expiry và audit |
| Token có `jku`/`x5u` trỏ key do attacker kiểm soát | Không tải key URL theo header không đáng tin |
| Token A và token B dùng cùng `sub` chuỗi | Định danh principal theo **issuer + subject** khi cần |
| Mở thêm issuer nhưng quên audience policy | Cấu hình issuer–audience theo resource server |

### Các tình huống nhạy cảm

Đối với `sub=user-18` từ hai issuer khác nhau, không được mặc định đây là cùng người. Phải có subject linking/tenant provisioning đáng tin. Tương tự, một JWKS key rotation thành công không cho phép service chấp nhận access token với audience Reports thay vì Billing.

## 27. Revocation, cache và vòng đời token

`exp` giới hạn thời điểm cuối token được chấp nhận theo issuer profile, **không phải toàn bộ chính sách thu hồi**. User có thể mất role giữa lúc token được phát và lúc gọi API:

```text
10:00 Token aud=billing-api còn hạn đến 10:15.
10:05 Admin thu hồi finance_approver@T1.
10:07 User gọi POST /invoice/approve.

Audience đúng nhưng quyền đã revoke:
  nếu policy yêu cầu quyền hiện tại -> DENY.
```

Một service chỉ kiểm `aud`/`scope` từ JWT cũ có thể tiếp tục cấp quyền đã bị rút. Cần mô hình hiệu lực rõ:

- Quyền nhạy cảm: truy vấn entitlement/PIP hiện hành hoặc token/capability có thời hạn ngắn + revocation policy tương ứng.
- Session/grant revoke: introspection/denylist/epoch hoặc cơ chế đồng bộ theo SLA.
- Token cache: key theo token fingerprint/issuer/audience/client/subject/context có liên quan và không vượt expiry/freshness contract.
- Decision cache: key thêm action, verified tenant, object ID/state/ACL version, policy revision, MFA/delegation.
- Scope token và object state: không lấy một `PERMIT` của invoice A để cho invoice B.

### Key cache được thiết kế theo điều kiện quyết định

```text
TokenValidationCacheKey:
  tokenFingerprint + issuer + expectedAudience + tokenProfile

BusinessDecisionCacheKey:
  authenticatedPrincipal + effectiveActor + verifiedTenant
  + action + resourceId + policyVersion
  + entitlementRevision + objectRevision + context
```

Đây là **mô hình khái niệm**. Không lưu raw bearer token trong log hoặc key hiển thị công khai. Cache TTL phải bị giới hạn bởi thời hạn token/entitlement/condition và cam kết revoke; khi không có freshness đủ tin cậy thì không reuse `PERMIT`.

### Audience validation không được bị cache sai khi token đi qua nhiều API

Nếu Service A ghi cache `{tokenHash => signatureValid}` rồi Service B sử dụng cờ đó như **đã xác minh token cho B**, audience restriction đã bị bypass. **Signature valid** và **valid-for-audience-B** là hai kết quả khác nhau.

## 28. Queue, event và background worker

Một request hợp lệ có thể tạo job được xử lý **sau khi token access hết hạn**. Không nên nhét raw bearer token của user vào message rồi replay sau vài phút/giờ:

```json
{
  "jobId": "JOB-42",
  "tenantId": "T1",
  "invoiceId": "INV-42",
  "requestedByActorId": "user-18",
  "requestedAction": "invoice:export"
}
```

Đây là **metadata**, không phải quyền tự chứng thực. Worker phải tra authoritative job, xác minh issuer/provenance và một trong các mô hình:

1. **Authorize-at-use:** kiểm quyền actor và object khi xử lý; nếu role revoked/hết hạn thì không thực hiện.
2. **Scoped capability:** STS hoặc domain service đã cấp một quyền độc lập cho job/worker với audience, scope, TTL, recipient và revocation rõ.
3. **Event committed fact:** consumer xử lý fact đã được owner service commit; nếu tạo **action mới** vẫn cần quyền riêng.

### Audience cho worker khi gọi downstream

`export-worker` có thể dùng service credential `aud=urn:service:billing-api` để gọi Billing, nhưng đây **chỉ là xác thực workload tại đúng API**. Billing vẫn cần biết **job/actor/tenant/object authority** được phép, không dùng `svc-export-worker` có DB role rộng làm giấy phép xuất mọi invoice.

**Không lưu access token/refresh token trong queue, log, DLQ hoặc job table** như một cách thực hiện delegation dài hạn trừ khi có thiết kế credential handling riêng rất chặt và được review. Dùng tham chiếu job và credential phù hợp được cấp tại lúc xử lý.

## 29. Audience restriction với impersonation và delegation

Một nhân viên support có thể thao tác thay người dùng qua phiên impersonation; một service cũng có thể nhận delegation có thời hạn để gọi Billing.

```text
realActorId = support-7
effectiveSubject = user-18
impersonationId = IMP-91
targetAudience = urn:service:billing-api
allowedActions = {invoice:read}
targetTenant = T1
```

Token audience Billing đúng nhưng action `invoice:approve` vẫn phải bị từ chối nếu impersonation chỉ cho read. Khi IMP-91 `STOPPED` hoặc hết hạn, token mới không được tiếp tục tạo `PERMIT` ngoài revocation contract.

Với **delegation chain**, token exchange phải xét:

- Root authority và nguồn ủy quyền đáng tin.
- Caller/actor hiện tại, từng grant/hop, quyền subdelegate.
- Action/resource/tenant subset và giới hạn context.
- Audience của **mỗi credential tại mỗi service**.
- Expiry, revoke, policy changes và SoD.

Một token nhiều audience **không tự cung cấp delegation chain**. Claim `act` hoặc `delegated=true` cũng không tự chứng minh quyền nguồn nếu không được issuer/STS có thẩm quyền xác minh.

## 30. Khóa quyền ở thời điểm commit: TOCTOU vẫn tồn tại

Ngay cả khi access token audience Billing đúng và PDP đã trả `PERMIT`, object có thể đổi trạng thái hoặc membership bị thu hồi trước khi update:

```text
10:00:00 Billing kiểm token aud=Billing và invoice:approve.
10:00:01 Người khác hủy invoice hoặc revoke role.
10:00:02 Billing thử ghi approval.
```

Để chặn TOCTOU ở object/state, dùng conditional write/transaction:

```sql
UPDATE invoices AS i
SET status = 'approved',
    approved_by = :verified_actor_id,
    approved_at = CURRENT_TIMESTAMP,
    version = i.version + 1
WHERE i.id = :invoice_id
  AND i.tenant_id = :verified_tenant_id
  AND i.status = 'submitted'
  AND i.created_by <> :verified_actor_id
  AND i.version = :expected_version
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    WHERE m.tenant_id = :verified_tenant_id
      AND m.subject_id = :verified_actor_id
      AND m.role = 'finance_approver'
      AND m.active = TRUE
  )
RETURNING i.id, i.version;
```

SQL này là **ví dụ object/tenant/state/SoD guard**, không kiểm audience hay MFA trong DB. Phải xác minh token trước khi vào domain action; những điều kiện MFA, quota, amount limit và policy được thực thi ở điểm đáng tin. Nếu IAM nằm ngoài DB, `EXISTS` trên bảng local có thể stale; cần revocation/consistency model theo yêu cầu.

`UPDATE ... RETURNING` không có row thì **không được báo approval thành công**; nếu có event/job phát hành sau action, nên dùng outbox cùng transaction để không phát event trái quyền.

## 31. Lỗi đánh giá, response và fail closed

| Lỗi hoặc điều kiện | Phân loại | Hành động của PEP |
| --- | --- | --- |
| Không có token trên endpoint yêu cầu Bearer | Authentication thiếu | `401`/không thực thi |
| Chữ ký hoặc issuer không đáng tin | Credential invalid | `401`/không thực thi |
| Token là ID token thay vì access token | Sai mục đích credential | `401`/không thực thi |
| `aud=reports-api`, API đích Billing | Wrong audience | `401 invalid_token` thường phù hợp |
| Token hết hạn hoặc chưa tới `nbf` | Token không hợp lệ theo thời gian | Không thực thi |
| Audience đúng, thiếu permission `invoice:export` | Authorization deny | `403` hoặc response phù hợp |
| Token đúng, invoice thuộc tenant T2, actor chỉ T1 | Object/tenant denial | `403`/`404`, không lộ object |
| JWKS/introspection/PIP timeout | Không thể đánh giá | `500`/`503` tùy API, không thực thi |
| Key rotation chưa đồng bộ | Chưa thể xác minh credential | Không chấp nhận tạm; xử lý vận hành |
| Policy version thiếu hoặc không được phát hành | Không có policy tin cậy | Không thực thi |
| Object đổi state/version trước commit | Conflict/precondition fail | `409` hoặc lỗi nghiệp vụ phù hợp |

**Fail closed** nghĩa **không công bố dữ liệu hoặc tạo side effect khi thiếu `PERMIT` cuối hợp lệ**. Không phải mọi lỗi đều trả `403`; lỗi xác thực, lỗi hệ thống và conflict có thể khác nhau. Tránh trả nội dung token, thông tin JWKS nội bộ hoặc sự tồn tại invoice T2 trong error message.

### Sai lầm fallback sau lỗi token exchange

```ts
// SAI: không đổi được token Billing nên forward token Reports.
try {
  return await exchangeForBillingToken(reportsToken);
} catch {
  return reportsToken;
}
```

Nếu không thể lấy credential đúng audience, **không gọi Billing bằng token sai**. `try/catch` lỗi STS phải giữ nguyên nguyên tắc từ chối; có thể retry khi an toàn và theo timeout policy, không nới quyền.

## 32. Audit và giám sát audience restriction

Một access decision cần truy ngược được **token/issuer dùng cho resource nào**, caller/actor là ai và business outcome:

```json
{
  "event": "authorization.resource_server_decision",
  "requestId": "req-821",
  "receivingService": "billing-api",
  "tokenIssuer": "https://identity.example.test/",
  "expectedAudience": "urn:service:billing-api",
  "presentedAudienceCategory": "wrong-audience",
  "callerWorkload": "reports-api",
  "action": "invoice:read",
  "verifiedTenantId": "T1",
  "resourceType": "invoice",
  "resourceId": "INV-42",
  "decision": "DENY",
  "reasonCode": "token-audience-mismatch",
  "executionResult": "NOT_EXECUTED"
}
```

Đây là schema minh họa. Khi token invalid và chưa chứng minh được actor, **không log `sub` như danh tính đã xác minh**. Có thể log **token fingerprint không đảo ngược** khi được policy cho phép, correlation ID và reason code đã chuẩn hóa; **không ghi raw access/refresh token, DPoP proof chứa secrets, cookie, JWT payload nhạy cảm** hoặc số tài khoản vào log.

### Chỉ số theo dõi

| Metric | Ý nghĩa |
| --- | --- |
| Wrong audience theo caller/source/service | Phát hiện misconfiguration hoặc token substitution |
| Token type confusion rejects | Kiểm tra API không nhận ID token sai chỗ |
| STS exchange denied theo target audience/scope | Phát hiện request vượt trust mapping |
| Unknown issuer/JWKS failures | Theo dõi trust/rotation |
| `PERMIT`/`DENY` theo business action | Phân biệt token hợp lệ với quyền nghiệp vụ |
| Latency JWT verify/introspection | Đánh giá độ trễ và rủi ro fail-open |
| Revoke-to-enforcement latency | Xác nhận cam kết quyền hiện hành |
| Cross-tenant/object denial | Phát hiện BOLA còn trong luồng |

Không suy mọi wrong-audience attempt là tấn công: một deploy cấu hình sai có thể tạo nhiều lỗi. Nhưng nếu xuất hiện ở endpoint payment/admin, cần điều tra route, token source và trust policy tương ứng.

## 33. Anti-pattern và kiểu tấn công cần nhận diện

| Anti-pattern | Hậu quả | Kiểm soát |
| --- | --- | --- |
| Chỉ verify chữ ký JWT, không kiểm `aud` | Token A được dùng tại B | Exact audience validation mỗi trust boundary |
| Chấp nhận mọi audience của trusted issuer | Token substitution giữa service | Allowlist riêng từng resource server |
| So `aud.includes("billing")` | Nhận token cho `billing-admin`/`fake-billing` | Exact string/array membership |
| Lấy expected audience từ `Host` | Client/proxy header spoofing | Trusted route/service configuration |
| Lấy expected audience từ chính token | Kiểm tra trở thành tautology | Config cố định, quản lý có review |
| Dùng ID token tại API | Cross-token type confusion | Validate access-token profile/typ |
| Tin `scope` đúng thì bỏ qua `aud` | Action ở API khác được dùng nhầm | Scope và audience là hai trục |
| Dùng `aud` đúng thì bỏ qua `scope` | BFLA trong API | Business action permission |
| Một JWT cho mọi service không lý do | Credential blast radius rộng | Token từng service/downscope |
| Forward token `aud=Reports` sang Billing | Wrong recipient | STS exchange nếu policy cho |
| STS đổi aud nhưng tự thêm admin scope | Privilege escalation | Mapping/attenuation và issuance policy |
| Client gửi `act`/`X-User-ID` rồi được tin | Actor impersonation | Provenance/issuer/delegation verification |
| Service mesh mTLS được coi là user permission | Confused deputy | Workload AND business authz |
| API gateway check aud, backend bypass đường nội bộ | Route bypass | Enforce ở trust boundary/domain owner |
| `azp`/`client_id` được coi là API audience | Client/resource confusion | `aud` cho resource; client check riêng |
| Verify JWT bằng decode/base64 thủ công | Accept forged claims | JWT library + key/alg/issuer validation |
| JWKS URL lấy từ header `jku` tự do | Trust attacker key | Pinned issuer JWKS/allowlist |
| Chấp nhận `alg:none` hoặc symmetric/asymmetric confusion | Bypass chữ ký | Algorithm allowlist và key typing |
| Multi-issuer mapping chỉ theo `sub` | Account collision | Issuer + subject binding |
| Chỉ kiểm `active=true` từ introspection | Token của resource khác được nhận | Check audience/type/issuer/scope |
| Cache `{tokenHash: valid}` dùng xuyên APIs | Wrong audience được tái dùng | Cache key chứa expected audience |
| Role revoked nhưng JWT scope cũ còn được tin mãi | Stale authorization | PIP/revocation/epoch theo policy |
| Token bị copy vào queue/DLQ | Credential leak và replay | Job reference + scoped credential khi xử lý |
| Service account admin được dùng thay actor | Tenant/SoD bypass | Domain business PEP, actor provenance |
| Object DB query chỉ theo ID | BOLA cross-tenant | Tenant/ACL/state predicates |
| Public `GET /health` nhận token rồi dùng làm business context | Credential confusion | Public route độc lập, không suy quyền |
| Error STS fallback sang token nguồn | Wrong recipient | Fail closed, không forward |
| Log raw JWT/Authorization header | Credential exposure | Redact + correlation/fingerprint policy |

### Ví dụ token substitution khác cross-tenant

- **Token substitution:** user có token `aud=Reports`, đưa sang Billing và Billing nhận do bỏ audience check.
- **Cross-tenant/BOLA:** user có token đúng `aud=Billing`, đổi invoice ID sang tenant T2 và Billing không kiểm tenant.
- **BFLA:** token đúng `aud=Billing` với quyền read bị dùng gọi `invoice:approve` do API thiếu function policy.
- **Confused deputy:** Reports có credential mạnh cho Billing, nhận payload chưa kiểm từ user rồi dùng nó để gọi Billing vượt quyền actor.

Một hệ thống có thể mắc **nhiều lỗi cùng lúc**. Thêm `aud` không tự sửa truy vấn object thiếu tenant; thêm object ACL không sửa việc nhận ID token sai mục đích.

## 34. Ma trận kiểm thử Audience restriction

Kiểm thử cả **service-to-service, gateway, middleware, token exchange, business PEP, cache và job nền**. Các fixture phải dùng **keys/issuer/token test của chính môi trường kiểm thử**, không dùng token sản xuất. Những bài test bị từ chối cần kiểm **không trả dữ liệu và không tạo side effect**.

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| AU01 | Access token `aud=Billing` đúng issuer/signature và read scope | Qua xác minh token, xét quyền business tiếp |
| AU02 | Token `aud=Reports` gọi Billing | Reject wrong audience |
| AU03 | Token `aud=Payments` gọi Billing | Reject wrong audience |
| AU04 | Token không có `aud` ở Billing yêu cầu audience | Reject |
| AU05 | `aud=""` | Reject |
| AU06 | `aud` có kiểu number/object/null | Reject |
| AU07 | `aud=["Billing"]` đúng cấu hình cho single audience | Có thể qua audience check |
| AU08 | `aud=["Billing","Reports"]`, Billing yêu cầu single audience | Reject theo policy mẫu |
| AU09 | `aud=["Reports","Payments"]` | Reject Billing |
| AU10 | `aud="urn:service:billing-api-admin"` | Không match Billing bằng substring |
| AU11 | `aud="not-urn:service:billing-api"` | Không match bằng substring |
| AU12 | `aud="urn:service:billing-api/"` | Reject nếu issuer contract yêu cầu exact identifier không slash |
| AU13 | `aud` chỉ khác chữ hoa/thường | Reject nếu cấu hình exact |
| AU14 | Token Reports có `scope="invoice:read"` | Vẫn reject Billing vì aud sai |
| AU15 | Token Billing có `scope="report:read"` | Không tự cấp invoice action |
| AU16 | Token Billing có `scope="invoice:read"`, gọi export | DENY function permission |
| AU17 | Token Billing đúng scope, actor chỉ T1 gọi invoice T2 | Không lộ object T2 |
| AU18 | Token Billing đúng scope, role vừa revoke | Không PERMIT ngoài revocation policy |
| AU19 | Token Billing đúng scope, invoice đổi state trước commit | Conditional write chặn theo policy |
| AU20 | Token Billing đúng scope, object restricted | Không xuất field/asset khi chưa có policy |
| AU21 | JWT signature bị sửa | Reject cryptographic validation |
| AU22 | JWT `alg=none` | Reject |
| AU23 | JWT algorithm ngoài allowlist | Reject |
| AU24 | Token ký bằng key khác issuer JWKS đã tin | Reject |
| AU25 | Token có `jku` trỏ attacker-controlled URL | Không fetch key URL tùy ý |
| AU26 | Token có `kid` không tồn tại trong JWKS đúng issuer | Reject hoặc validation unavailable; không allow |
| AU27 | Key rotation issuer đúng, key mới được publish hợp lệ | Validation theo cấu hình/key rotation |
| AU28 | `iss` là issuer khác nhưng chữ ký trong một trust set khác | Không accept nếu không thuộc policy |
| AU29 | Multi-issuer: `sub` trùng nhưng khác issuer | Không ghép principal tùy ý |
| AU30 | JWT hết `exp` | Reject |
| AU31 | JWT chưa tới `nbf` | Reject |
| AU32 | JWT thiếu claim `exp` khi profile yêu cầu | Reject |
| AU33 | JWT có `typ` của ID token (hoặc không phải access token profile) | Reject tại Billing |
| AU34 | OIDC ID token có `aud=web-client-id` | Không dùng ở Billing API |
| AU35 | Access token đúng aud nhưng claims được client tự chỉnh không có chữ ký hợp lệ | Reject |
| AU36 | Opaque token introspection `active=true`, `aud=Reports` | Reject Billing |
| AU37 | Opaque token introspection đúng aud/type nhưng scope thiếu | Không cấp business action |
| AU38 | Introspection timeout | Không thực thi |
| AU39 | JWKS endpoint timeout, không có key tin cậy đủ dùng | Không thực thi |
| AU40 | Client gửi `X-Expected-Audience: Reports` khi gọi Billing | Không thay expected Billing audience |
| AU41 | Client giả `Host`/`X-Forwarded-Host` | Không đổi audience config |
| AU42 | Route alias/rewrite v2 tới Billing | Vẫn kiểm đúng Billing audience |
| AU43 | Gateway check JWT nhưng backend có direct internal route | Không bypass trust/authorization policy |
| AU44 | Service mesh mTLS thành công nhưng token aud sai | Không xem mTLS là audience hợp lệ |
| AU45 | Reports forward nguyên token `aud=Reports` sang Billing | Billing reject |
| AU46 | STS exchange hợp lệ phát token `aud=Billing` scope hẹp | Billing chỉ xét tiếp trong scope |
| AU47 | STS exchange với target audience không nằm trong allowlist | STS deny |
| AU48 | STS exchange yêu cầu `payment:release` không thuộc authority | STS deny |
| AU49 | Client tự gửi `act` claim chưa có nguồn xác minh | Không tạo ủy quyền |
| AU50 | Workload client credentials có aud Billing nhưng thiếu business policy | Không cấp hành động nhạy cảm |
| AU51 | Worker token aud Billing gọi Payments | Payments reject |
| AU52 | User-delegated token Billing dùng tại Reports | Reports reject |
| AU53 | Cache token signature-valid của Reports dùng ở Billing | Không cho valid-for-Billing từ cache |
| AU54 | Cache PERMIT cũ sau khi object ACL đổi | Không reuse sai quyền |
| AU55 | BFF browser cookie đưa thẳng sang Billing như access token | Không accept sai credential type |
| AU56 | Token Billing có DPoP binding nhưng thiếu/mismatch proof | Reject theo issuer profile |
| AU57 | mTLS-bound token trên kết nối không có cert đúng | Reject holder |
| AU58 | Token Billing hợp lệ nhưng subject user khác actor đã claim | Không tin header user tự khai |
| AU59 | User có finance approver role nhưng là creator invoice | SoD chặn approve |
| AU60 | Public health route | Không tự cho token trở thành quyền business |
| AU61 | Queue chứa raw token Reports, worker dùng gọi Billing | Token sai audience không được dùng |
| AU62 | Job hết hạn, service token Billing vẫn còn hạn | Không bỏ hạn dùng job |
| AU63 | Impersonation STOPPED, token descendant còn JWT valid | Không dùng authority ngoài revocation contract |
| AU64 | Token exchange actor chain thiếu ancestor grant | Không cấp PERMIT cho delegated action |
| AU65 | Policy audience của Billing bị thay bằng wildcard | CI/config review phải phát hiện |
| AU66 | API trả 401 nhưng SQL update đã commit | Test FAIL: side effect trái quyền |
| AU67 | API trả 403 nhưng file vẫn xuất | Test FAIL: data exfiltration |
| AU68 | Logged invalid token có `sub` giả | Không ghi sub chưa xác minh như actor tin cậy |
| AU69 | Role đúng nhưng tenant claim tự khai trong body | Không đổi verified tenant |
| AU70 | Token nhiều audience được issuer phát, service chỉ cho single aud | Reject đúng policy |
| AU71 | Token đúng audience nhưng HTTP method/route action khác | Enforce action thực, không dựa vào scope tự khai |
| AU72 | Token hợp lệ, external payment attempt thất bại sau PERMIT | Audit phân biệt decision và outcome |
| AU73 | JWKS key có cùng `kid` giữa hai issuer | Lookup theo issuer trust riêng |
| AU74 | `azp=Billing` nhưng `aud=Reports` | Không coi azp là intended resource |
| AU75 | Token có audience Billing nhưng token type là service assertion | Không dùng thay access token |

### Bất biến kiểm thử

```text
service.expectedAudience không nằm trong token.validatedAudiences
  => Không có business action hoặc protected response.

Token đúng audience nhưng action/object/tenant/context không hợp lệ
  => Không có PERMIT business.

Token được phát cho service A
  => Không mặc nhiên có quyền tại service B.

STS cấp token mới cho B
  => Phải có issuance/delegation policy và phạm vi được phép.

JWT/opaque token không xác minh được theo issuer/profile
  => Không được cấp quyền bằng fallback.

Authz DENY/INDETERMINATE/validation error
  => Không commit DB, file, payment hoặc event trái quyền.
```

Khi chạy những bài test, kiểm **response body, headers, database state, outbox, file, queue và audit outcome**. Một request có `401` nhưng invoice bị sửa vẫn là lỗ hổng; một JWT đúng audience nhưng field riêng tư bị lộ vẫn chưa đạt yêu cầu.

## 35. Ví dụ integration test cho audience và side effect

Mẫu dưới dùng token do **issuer test đáng tin** của môi trường test phát, không phải tự sửa token sản xuất. Các helper `testIssuer`, `testApi`, `testDb`, `testFiles`, `fixtures` chỉ là pseudocode, không đại diện cho thư viện có sẵn.

```ts
describe("Billing audience restriction", () => {
  test("reject Reports access token at Billing", async () => {
    const token = await testIssuer.issueAccessToken({
      subject: "user-18",
      audience: "urn:service:reports-api",
      scopes: ["invoice:read"],
    });
    const response = await testApi.get(
      "/tenants/T1/invoices/INV-42",
      { bearerToken: token, targetService: "billing-api" }
    );
    expect(response.status).toBe(401);
    expect(await response.text()).not.toContain("INVOICE_PRIVATE_MARKER");
  });

  test("correct Billing audience does not bypass tenant", async () => {
    const token = await testIssuer.issueAccessToken({
      subject: "user-18",
      audience: "urn:service:billing-api",
      scopes: ["invoice:read"],
    });
    const response = await testApi.get(
      "/tenants/T2/invoices/INV-90",
      { bearerToken: token, targetService: "billing-api" }
    );
    expect([403, 404]).toContain(response.status);
    expect(await response.text()).not.toContain("TENANT_T2_SECRET");
  });

  test("wrong audience cannot cause a write", async () => {
    const token = await testIssuer.issueAccessToken({
      subject: "reviewer-18",
      audience: "urn:service:reports-api",
      scopes: ["invoice:approve"],
    });
    const before = await testDb.invoiceSnapshot("INV-42");
    const outboxBefore = await testDb.outboxCountFor("INV-42");
    const response = await testApi.post(
      "/tenants/T1/invoices/INV-42/approve",
      { bearerToken: token, targetService: "billing-api" }
    );
    expect(response.status).toBe(401);
    expect(await testDb.invoiceSnapshot("INV-42")).toEqual(before);
    expect(await testDb.outboxCountFor("INV-42")).toBe(outboxBefore);
  });

  test("STS cannot enlarge target audience and scope", async () => {
    const source = await testIssuer.issueAccessToken({
      subject: "user-18",
      audience: "urn:service:reports-api",
      scopes: ["report:read"],
    });
    const response = await testSts.exchange({
      sourceToken: source,
      callingClient: "reports-api",
      requestedAudience: "urn:service:payments-api",
      requestedScopes: ["payment:release"],
    });
    expect(response.effect).toBe("DENY");
    expect(response.accessToken).toBeUndefined();
  });
});
```

Để test thực sự chứng minh audience restriction, cần một **positive test** với token đúng Billing audience/issuer/profile và quyền object thực, tránh việc API từ chối tất cả mà vẫn vượt negative tests. Các fixture phải độc lập, có `INV-42` đúng state, role, MFA và policy đã định. Đối với test `invoice:approve`, nếu resource chưa ở `submitted` hoặc reviewer thiếu role, một `401` có thể được gây ra bởi tầng khác; hãy xác minh **reason code wrong-audience ở nguồn audit** và DB chưa bị ghi.

### Kiểm thử trực tiếp service và qua gateway

```text
Browser → Gateway → Billing
Reports → Billing (internal)
Worker → Billing
RPC / gRPC → Billing
```

Tất cả đường thực sự chấp nhận credential cần test **đúng token contract**. Nếu backend chỉ nhận identity assertion nội bộ thay JWT bên ngoài, test đúng nội bộ assertion issuer/audience/trust boundary và bảo đảm không có đường chấp nhận external token sai profile.

## 36. Bài tập thực hành: Gateway, Reports, Billing và Payments

Một nền tảng bán hàng có tenant A và B:

```text
Identity Provider: https://id.example.test/

Microservices:
  web-bff      (session browser)
  reports-api  (aud=urn:service:reports-api)
  billing-api  (aud=urn:service:billing-api)
  payments-api (aud=urn:service:payments-api)

Business actions:
  report:read
  invoice:read
  invoice:export
  payment:release

User:
  Lan: viewer@A, không có quyền payment:release
  Minh: finance_approver@A, có MFA và hạn mức
  Phúc: viewer@B, không có membership A
```

Lan mở `/reports/monthly` và Reports cần lấy invoice summary của tenant A; Billing gọi Payments để lấy trạng thái thanh toán (không cần quyền release). Có một worker batch xuất báo cáo sau 15 phút. Cả Reports/Billing/Payments đều dùng JWT access token cùng issuer; một service mesh cung cấp mTLS workload identity.

**Nhiệm vụ:**

1. Lập bảng mỗi service với **expected audience**, trusted issuer, token type, allowed algorithms và scope.
2. Vẽ luồng `browser → BFF → Reports → Billing → Payments` ghi **audience của credential tại từng hop**.
3. Chỉ rõ BFF nên dùng session cookie cho browser và credential gì khi gọi Reports.
4. Phân biệt `sub=Lan` với calling workload `reports-api`; đề xuất cách giữ actor/provenance hợp lệ.
5. Mô tả khi nào Reports phải xin token mới cho Billing, và vì sao không được forward token Reports.
6. Viết policy STS để chỉ cho Reports xin `invoice:summary:read` tại Billing, không được xin `payment:release`.
7. Thiết kế một trường hợp dùng client credentials cho scheduler, tách với user-delegated flow.
8. Giải thích vì sao token `aud=Payments` với scope `payment:read` không được release payment.
9. Thiết kế tenant resolver để Phúc ở B không đọc invoice A chỉ nhờ token `aud=Billing`.
10. Phân biệt `invoice:read`, `invoice:export`, `payment:release` theo action nghiệp vụ và object state.
11. Nêu cách xử lý JWT `aud` mảng và chính sách có/không cho multi-audience ở Payments.
12. Đề xuất kiểm token ID vs access token khi UI muốn gọi Billing trực tiếp.
13. Thiết kế kiểm mTLS/DPoP (nếu dùng) bổ sung audience và business PEP.
14. Xử lý JWKS key rotation khi đang deploy Billing v2, không làm tạm thời accept mọi issuer/audience.
15. Chọn cơ chế giải quyết role của Minh bị revoke trong khi access token chưa hết hạn.
16. Đề xuất quyền cho worker chạy job sau 15 phút: authorize-at-use hoặc scoped capability đúng audience/TTL.
17. Viết lệnh SQL `UPDATE` có tenant/state/owner/SoD/version; phân biệt chỗ SQL chưa thể kiểm JWT audience.
18. Viết tối thiểu 20 negative tests: wrong audience, wrong type, spoofed Host, wildcard audience, key mismatch, cross-tenant, token exchange escalation, role revoke, queue token, actor spoof.
19. Định nghĩa audit decision và execution outcome để phát hiện `401` nhưng DB vẫn thay đổi.
20. Mô tả phương án rollback khi một policy audience quá rộng vô tình được phát hành.

**Gợi ý đối chiếu:** Mỗi resource server cần một cách tin cậy để biết token hoặc identity assertion được **phát cho chính mình**; `iss` và chữ ký hợp lệ chưa đủ. Một token Billing đúng audience vẫn không cho Lan release payment hay cho Phúc đọc tenant A. STS không phải nơi “nâng cấp token” tùy ý; nó cấp quyền mới theo **trust, delegation, scope và audience policy được duyệt**.

## 37. Checklist triển khai Audience restriction

- [ ] Liệt kê các resource servers, logical audience IDs, issuer/trust boundaries.
- [ ] Phân biệt ID token, access token, service assertion, opaque token và capability.
- [ ] `iss` được validate theo trusted issuer; JWKS/key sources được pin/allowlist.
- [ ] Algorithm JWT được allowlist; không chấp nhận `alg:none` hoặc algorithm/key confusion.
- [ ] Kiểm `aud` là exact intended audience (string/array theo profile).
- [ ] Không dùng substring, prefix, wildcard hoặc Host/client input để chọn expected audience.
- [ ] Thiếu `aud` hoặc token sai type/profile không đi qua resource-server PEP.
- [ ] Định nghĩa có/không chấp nhận multi-audience và issuer contract tương ứng.
- [ ] ID token của web client không được dùng như API access token.
- [ ] `scope`/permission được kiểm riêng, đúng action thực từ route/handler.
- [ ] `azp`/`client_id` và `sub` được dùng theo profile, không thay `aud`.
- [ ] `exp`, `nbf`, TTL và clock skew được kiểm theo policy.
- [ ] Opaque token introspection kiểm `active`, audience, type, scope, issuer/context tin cậy.
- [ ] DPoP/mTLS-bound token (nếu dùng) xác minh holder, không chỉ nhìn claim `cnf`.
- [ ] API gateway/BFF/mesh/downstream có trust boundary và token contract được tài liệu hóa.
- [ ] Backend không tin forwarded identity/tenant headers từ caller chưa được bảo vệ.
- [ ] Không forward token aud=A sang B; xin token mới qua STS khi được phép.
- [ ] Token exchange có client authorization, target-audience allowlist, mapping/downscoping.
- [ ] Actor thật, workload identity và delegation/impersonation được giữ riêng.
- [ ] Không coi service account admin là bằng chứng user có quyền trên object.
- [ ] RBAC/ABAC, tenant, ACL/object, field filtering, SoD/MFA vẫn chạy sau audience check.
- [ ] Write nhạy cảm có state/version precondition và xử lý revocation/TOCTOU theo contract.
- [ ] Token/decision cache xét issuer, expected audience, type, action/object/tenant/context.
- [ ] Role/session/grant revoke có chính sách freshness/introspection/epoch hoặc TTL đã chấp thuận.
- [ ] Queue/DLQ/job không trở thành nơi chuyển raw bearer token dài hạn.
- [ ] Mỗi alias, API version, gRPC, worker và internal route dùng đúng credential contract.
- [ ] Unknown issuer/token profile, JWKS failure, STS outage và PDP/PIP errors đều không fail-open.
- [ ] Audit tách validated actor, caller workload, issuer, expected audience, action, decision và outcome.
- [ ] Không log raw JWT/cookie/proof/secret hoặc metadata tenant không cần thiết.
- [ ] Test có cả token đúng audience/permission và token wrong audience/bad signature/bad type.
- [ ] Negative tests chứng minh **không công bố dữ liệu và không có side effect**.
- [ ] Audience policy thay đổi có code review, owner, version, rollout và rollback.

## 38. Ghi nhớ

**Audience restriction trả lời câu hỏi: “Token này có thực sự dành cho dịch vụ đang nhận không?”** Trong microservices, xác minh issuer và chữ ký **không đủ**: mỗi resource server hoặc trust boundary phải kiểm **intended audience, token type/profile, thời hạn và cách sử dụng token**. Token `aud=A` không mặc nhiên hợp lệ ở B; khi cần gọi downstream phải xin credential phù hợp qua **token exchange/delegation hoặc workload policy được phê duyệt**, không forward token sai audience hoặc mở rộng scope ngầm. Sau khi kiểm audience, vẫn phải áp **RBAC/ABAC, action, tenant, object, field, SoD, context và điều kiện tại commit**. Khi không thể chứng minh `PERMIT` cuối hợp lệ, API/worker **không được công bố dữ liệu hoặc thực hiện side effect bảo vệ**.
