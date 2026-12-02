# API resource server

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **API resource server** là gì, phân biệt với **authorization server**, identity provider, OAuth client và API gateway.
2. Thiết kế một resource server chỉ nhận **access token** hợp lệ cho đúng **issuer, audience, loại token, thời hạn và điều kiện ràng buộc**, không nhầm xác minh token với quyết định cấp quyền.
3. Kết hợp **OAuth scope** với quyền nghiệp vụ tại API: **subject – action – resource – context**, RBAC, ABAC, ACL/ownership, field-level và tenant isolation.
4. Thực thi authorization ở **server** bằng PEP/PDP/PIP, từ việc ánh xạ HTTP route thành action đến truy vấn tài nguyên, quyết định và cưỡng chế kết quả.
5. Xử lý các ranh giới tin cậy qua gateway, microservice, token exchange, service account, cache, tác vụ nền; chọn fail-closed và audit thích hợp.
6. Vận dụng ví dụ TypeScript, sơ đồ luồng, ma trận kiểm thử và bài tập để phát hiện BOLA/IDOR, BFLA, cross-tenant và lỗi kiểm tra access token.

## 1. API resource server là gì?

**Resource server (RS)** là thành phần **lưu giữ hoặc phục vụ tài nguyên được bảo vệ** và xử lý những request có yêu cầu truy cập tài nguyên ấy. Trong OAuth, RS có thể là một HTTP API nhận **access token** do một **authorization server (AS)** đáng tin cấp. Một ứng dụng có thể vừa có nhiều RS, vừa có các thành phần nội bộ khác; khái niệm RS nói về **trách nhiệm**, không bắt buộc là một máy chủ vật lý riêng.

Ví dụ hệ thống quản lý báo cáo cho nhiều tổ chức:

```text
Tenant North
  report R17: owner=user:lan, status=active
  member Lan: editor@North
  member Bình: viewer@North

Tenant South
  report R77: owner=user:hoa
  member Hòa: editor@South

GET /tenants/North/reports/R17
Authorization: Bearer <access-token>
```

**RS phải giải hai câu hỏi độc lập:**

- **Thông tin xác thực trình lên có đáng tin không?** Token có chữ ký/introspection hợp lệ, đúng AS, đúng audience API báo cáo, còn hạn và đủ điều kiện xác nhận caller hay không?
- **Caller có được thực hiện action với R17 ở North không?** Role đang active tại North, ACL/owner, trạng thái R17, chính sách field và ngữ cảnh có cho phép không?

Token `valid` **không đồng nghĩa** được đọc mọi report; scope `reports.read` **không đồng nghĩa** có quyền đọc report thuộc tenant khác.

## 2. Các vai trò trong OAuth và ranh giới trách nhiệm

| Thành phần | Chức năng chính | Không nên mặc định |
| --- | --- | --- |
| **Resource owner** | Chủ thể có liên hệ với quyền truy cập tài nguyên theo mô hình OAuth | Cùng nghĩa với `ownerId` của mọi bản ghi DB |
| **OAuth client** | Ứng dụng yêu cầu access token để gọi API | Được tin cậy chỉ vì biết client ID |
| **Authorization server** | Xác thực/ủy quyền theo quy trình OAuth, phát hành token cho client/scope/resource thích hợp | Quyết định tất cả quyền đối tượng trong DB của từng API |
| **Identity provider (IdP)** | Xác minh danh tính và cung cấp thông tin phiên/định danh | Mọi claim của IdP đều là quyền nghiệp vụ cuối cùng |
| **Resource server** | Xác minh token đúng ngữ cảnh, xác định actor và **cưỡng chế** quyền trên API/resource | Có thể bỏ qua kiểm tra sau gateway |
| **API gateway** | Routing, TLS, rate limit, có thể xác minh token/áp policy thô | Thay toàn bộ object/tenant/field checks trong business service |
| **Policy decision point (PDP)** | Đưa ra `PERMIT/DENY` cho action/resource/context cụ thể | Làm nhiệm vụ tự thực thi ghi/xóa trong DB |
| **Policy enforcement point (PEP)** | Dừng hoặc cho đi tiếp đúng theo quyết định policy | Tin header actor/role từ Internet |
| **Policy information point (PIP)** | Cung cấp role, membership, trạng thái object/tenant, thuộc tính ngữ cảnh | Coi body/URL của client là facts đáng tin |

```mermaid
flowchart LR
    U[User / Client] -->|Đăng nhập và xin quyền| AS[Authorization server / IdP]
    AS -->|Access token đúng audience| U
    U -->|API request + token| GW[Gateway]
    GW --> RS[Resource server / PEP]
    RS --> V[Token validation / trusted AS]
    RS --> PIP[PIP: membership, object, tenant]
    V --> PDP[PDP: subject-action-resource-context]
    PIP --> PDP
    PDP -->|PERMIT/DENY| RS
    RS -->|Chỉ nếu PERMIT| DB[(Resource DB)]
    RS -->|Response hoặc lỗi an toàn| U
```

Tùy kiến trúc, token validation có thể nằm trong resource server hoặc một proxy tin cậy. Nhưng **quyết định cuối** cho tài nguyên cụ thể vẫn phải dựa trên facts có thẩm quyền và có điểm thực thi thực sự chặn được lời gọi không được phép.

## 3. Authentication khác authorization: một token có thể đúng nhưng request vẫn sai

Giả sử Bình có token hợp lệ với scope `reports.read`, issuer và audience đúng. Các request:

| Request | Token hợp lệ? | Authorization nghiệp vụ |
| --- | --- | --- |
| Bình đọc report R17 đã share tại North | Có | Có thể `PERMIT` sau ACL/membership |
| Bình đọc R18 private của Lan | Có | `DENY` nếu không có owner/ACL |
| Bình đọc R77 thuộc South | Có | `DENY` nếu không có membership/quyền South |
| Bình PATCH R17 | Có | `DENY` nếu chỉ có scope/read permission |
| Bình tải CSV trường lương | Có | `DENY` nếu thiếu export/field permission |
| Token cho `billing-api` gọi `reports-api` | Không đúng audience | Reject **trước** business authorization |

**OAuth scopes** là điều kiện về **nhóm khả năng API**, thường tương đối thô. Quyền nghiệp vụ cần xét **đối tượng và tenant thực tế**. Một số hệ thống phát hành access token có claims role/tenant; chúng có thể là tín hiệu có ích khi **đã xác minh và còn mới theo policy**, nhưng vẫn phải liên hệ với membership/ACL và không dùng claim stale để phá tenant isolation.

## 4. Một request nên đi qua các bước nào?

```mermaid
sequenceDiagram
    actor C as Client Bình
    participant RS as Reports API / PEP
    participant TV as Token verifier / AS
    participant PIP as Role + Resource PIP
    participant PDP as PDP
    participant DB as Reports DB
    C->>RS: GET /tenants/North/reports/R17 + Bearer token
    RS->>TV: Xác minh token, issuer, audience, expiry, scope
    alt Token không hợp lệ
        TV-->>RS: INVALID
        RS-->>C: 401 + lỗi tối thiểu
    else Token hợp lệ
        TV-->>RS: Trusted principal + token capabilities
        RS->>PIP: Membership Bình@North, report R17@North
        PIP-->>RS: Trusted facts
        RS->>PDP: report:read(Bình, R17, North, context)
        alt Không PERMIT
            PDP-->>RS: DENY
            RS-->>C: 403/404; không đọc dữ liệu trái quyền
        else PERMIT
            PDP-->>RS: PERMIT + obligations
            RS->>DB: Read scoped projection + guard
            DB-->>RS: Field được phép
            RS-->>C: 200 + authorized response
        end
    end
```

**Thứ tự quan trọng:** Không nên đọc/xuất dữ liệu nhạy cảm, tạo event hoặc cập nhật DB **trước** khi có quyết định và cưỡng chế phù hợp. Với hệ thống có nhiều bước, cần kiểm tra lại các điều kiện có thể thay đổi ở **điểm sử dụng/commit**.

## 5. Access token là gì? Không nhầm với ID token

Access token là thông tin mà client trình cho resource server để chứng minh **một khả năng truy cập API có giới hạn**. Nó có thể ở dạng **JWT tự chứa** hoặc **opaque token** (chuỗi mà RS phải introspect/tra cứu qua kênh tin cậy). Đừng dựa vào dấu chấm hoặc hình thức chuỗi để tự quyết định mô hình bảo mật; RS cần cấu hình rõ kiểu token được chấp nhận.

**ID token** của OpenID Connect nhằm diễn đạt thông tin xác thực cho **client**, không phải giấy phép gọi mọi resource server. Resource server **không** chấp nhận ID token thay access token chỉ vì cả hai có claim `sub` hoặc chữ ký hợp lệ.

### Access token thường mang gì?

Một access token JWT **minh họa**, sau khi được xác minh, có thể chứa:

```json
{
  "iss": "https://auth.example.test",
  "sub": "user:binh",
  "aud": "reports-api",
  "exp": 1800000900,
  "iat": 1800000000,
  "client_id": "dashboard-web",
  "scope": "reports.read",
  "jti": "at-17"
}
```

Đây là payload **ví dụ**, không phải bằng chứng token thật đã được cấp hay một cấu trúc bắt buộc cho mọi hệ thống. Quyết định trust chỉ xảy ra **sau khi verifier kiểm chữ ký hoặc introspection, issuer, audience, thời gian, loại token và các điều kiện bổ sung**.

**Claims không phải policy:** `sub=user:binh` xác định subject trong namespace issuer, `aud=reports-api` ràng buộc nơi sử dụng, `scope` giới hạn năng lực thô. Không trường nào trong đó tự khẳng định Bình đang là owner R17 hay có membership South.

## 6. Xác minh JWT access token đúng cách

Khi RS chấp nhận JWT, verifier cần ít nhất:

1. **Định nghĩa issuer đáng tin**: yêu cầu `iss` khớp đúng issuer đã cấu hình cho API/environment. Không nhận issuer tùy ý từ token.
2. **Chữ ký hợp lệ, thuật toán trong allowlist**: dùng thư viện JWT có kiểm chứng bảo mật, không tự viết cryptography. Không nhận token unsigned/`alg=none` hoặc thuật toán không được policy cho phép.
3. **Khóa xác minh từ nguồn đã tin**: JWK/JWKS của issuer cấu hình sẵn, xử lý `kid`/key rotation có kiểm soát. Không tùy tiện fetch URL `jku`/`x5u` do token header khai.
4. **Audience đúng resource server**: `aud` phải chỉ rõ API được bảo vệ. Token cho API A không được dùng ở API B.
5. **Loại token và profile phù hợp**: kiểm token là **access token**, không phải ID token, refresh token hoặc token dành cho workflow khác; áp dụng `typ`/token-type rules theo profile hệ thống.
6. **Thời gian hợp lệ**: `exp`, `nbf`, `iat` nếu được yêu cầu; xử lý clock skew giới hạn và nhất quán, không chấp nhận token đã hết hạn.
7. **Claims bắt buộc đúng kiểu**: `sub`, `client_id`, `scope`/`scp` theo hợp đồng; issuer-subject namespace, authorized party/binding nếu profile yêu cầu. Thiếu claim cần thiết → không xác lập principal.
8. **Sender constraint** nếu sử dụng DPoP/mTLS: xác minh proof/binding với sender của **request thực**; không coi một claim `cnf` tồn tại là đã kiểm proof.
9. **Chính sách thu hồi/tình trạng phiên** theo yêu cầu rủi ro: JWT đã ký vẫn có thể chứa scope/role cũ. Nếu cần revoke ngay, dùng introspection, epoch/revocation checks hoặc cơ chế có bảo đảm tương ứng.

### Những lỗi xác minh nguy hiểm

| Cách làm sai | Hậu quả | Cách sửa |
| --- | --- | --- |
| Decode JWT bằng Base64 rồi tin claims | Ai cũng giả `sub=admin`, `scope=*` | Chỉ dùng kết quả từ verifier đã kiểm chữ ký và claims |
| Không kiểm `aud` | Token của API khác được dùng ở reports API | Exact audience binding |
| Nhận mọi `iss` có chữ ký của một key bất kỳ | Issuer confusion/trust expansion | Cấu hình issuer/JWKS trust cụ thể |
| Tin `jku` URL trong header | Key confusion/SSRF trong verifier kém an toàn | Key resolver từ issuer cấu hình, không fetch tùy ý |
| Nhận ID token như access token | Token substitution/cross-protocol confusion | Phân loại token và verify profile rõ |
| Lỗi JWK lookup → “tạm cho qua” | Fail-open khi key rotation/network lỗi | Không PERMIT, trả lỗi phù hợp |
| Không kiểm `exp/nbf` | Token chưa có hiệu lực/hết hạn vẫn dùng được | Token temporal validation |
| Chỉ thấy `scope=reports.read` rồi cho mọi report | BOLA/cross-tenant | Object/tenant PDP sau token validation |

**Lưu ý:** JWKS cache giúp khả dụng khi AS tạm gián đoạn, nhưng cache key/issuer, thời hạn sử dụng, rotation và revocation phải theo **hợp đồng tin cậy**, không lưu một public key vô hạn hay tải key từ claim không xác minh.

## 7. Opaque token và token introspection

Nếu client trình **opaque access token**, RS không suy ra quyền từ chuỗi token. Nó gọi **introspection endpoint của AS đáng tin** bằng kết nối xác thực và được phép, nhận metadata đã xác minh (ví dụ `active`, `sub`, `client_id`, `aud`, `scope`, `exp`) rồi áp **cùng chính sách audience, token type và quyền nghiệp vụ**.

```mermaid
flowchart LR
    C[Client] -->|Opaque token| RS[Reports resource server]
    RS -->|Introspect qua kênh được xác thực| AS[Trusted authorization server]
    AS -->|active + metadata| RS
    RS -->|Token check PERMIT?| B{Valid token?}
    B -->|Không| D[Reject]
    B -->|Có| P[Load tenant / report / ACL]
    P --> PDP[PDP + PEP]
    PDP --> DB[(Scoped data access)]
```

**`active=true` chưa phải business authorization.** Nó chỉ là một phần của bằng chứng token còn hợp lệ tại thời điểm AS đánh giá; phải kiểm audience/client/subject theo profile, role membership và quyền trên object.

### Khi AS/introspection lỗi thì sao?

- Nếu token không thể xác minh và không có bằng chứng cached được phép theo **chính sách độ mới**, **không** chuyển thành `PERMIT`.
- Có thể trả `503` với logging/monitoring hợp lý thay vì đánh dấu tất cả token là sai vĩnh viễn; phân biệt **token invalid** với **verifier unavailable** trong hệ thống nội bộ.
- Cache introspection phải giới hạn theo token fingerprint và issuer/client/audience/expiry, tránh lưu raw token vào log hoặc dùng cache “active=true” vô thời hạn.
- Nếu yêu cầu revoke tức thời, một cache introspection còn hiệu lực 10 phút có thể phá yêu cầu đó; cần làm rõ consistency/TTL/invalidation.

**Đánh đổi:** JWT offline giảm phụ thuộc AS ở mỗi request nhưng khó revoke tức thì hơn; introspection cho phép trạng thái tập trung, đổi lại có latency/availability dependency. Không có lựa chọn nào loại bỏ resource-level authorization.

## 8. Scope là “trần” API, không phải giấy phép dữ liệu

Thiết kế phân tầng:

```text
Token hợp lệ cho reports-api
  AND token có capability reports.read
  AND caller có membership active đúng tenant
  AND caller có role/ACL/owner cho report R17
  AND report active; context phù hợp
  AND requested fields/projection nằm trong policy
  = mới có thể PERMIT report:read R17
```

Một grant OAuth scope `reports.write` **không tự cho** thay owner, role, billing hay các field nhạy cảm. Nếu chức năng `report:share`/`report:export` có rủi ro khác, hãy tạo **action/permission riêng**.

### Chọn scope granularity

| Scope/token capability | Hành động API tương ứng | Còn cần kiểm |
| --- | --- | --- |
| `reports.read` | `report:read`, `report:list` theo contract | Tenant, object/ACL, projection, search/filter |
| `reports.write` | `report:update` | Role, owner/ACL, field allowlist, version |
| `reports.export` | `report:export` | Export-specific permission, row/field scope, destination, quota |
| `reports.share` | `report:share` | Quyền chia sẻ, grantee, delegation ceiling |
| `reports.admin` | Một số endpoint quản trị báo cáo | Scope tenant và action cụ thể, không global admin |

Không có bảng nào được coi là mặc định của OAuth; đó là **thiết kế scope của sản phẩm**. Server không suy quyền từ tên scope gần giống nhau theo substring, chẳng hạn `reports.readall` không tự khớp `reports.read`. Parser scope phải rõ semantics, delimiter và duplicate handling.

## 9. Resource server ánh xạ HTTP thành action phía server

**Không để client gửi một trường `action=report:read` rồi tin rằng request thực đang đọc**. Action phải được ánh xạ từ route/method hoặc operation của service:

| Entry point | Method/operation | Action do server chọn | Quyền cần xét |
| --- | --- | --- | --- |
| `/tenants/{t}/reports/{id}` | GET | `report:read` | `reports.read` và object read |
| `/tenants/{t}/reports/{id}` | PATCH | `report:update` | `reports.write` và object write |
| `/tenants/{t}/reports` | GET | `report:list` | `reports.read` và per-row scope |
| `/tenants/{t}/reports/{id}/export` | POST | `report:export` | `reports.export` + export policy |
| `/tenants/{t}/reports/{id}/share` | POST | `report:share` | `reports.share` + share ceiling |
| `/tenants/{t}/reports/{id}/owner` | PATCH | `report:owner:transfer` | Workflow riêng, **không** dùng `report:update` |
| GraphQL `report(id:)` | Query resolver | `report:read` | Cùng object/field policy |
| GraphQL `updateReport` | Mutation resolver | `report:update` | Cùng policy và transaction |
| gRPC `Reports/GetReport` | RPC method | `report:read` | Metadata identity + resource check |
| Queue job export | Worker operation | `report:export` | Workload + job/delegation + scope còn hiệu lực |

Một scope có thể được phép vào endpoint nhưng **không mở** mọi chức năng con. Field-level có thể buộc `report:update` chỉ sửa `title/summary`; không được sửa `tenantId`, `ownerId` hoặc `classification` qua generic PATCH.

**BFLA (Broken Function Level Authorization)** xảy ra khi caller chạm được action không được phép, chẳng hạn GET hợp lệ nhưng POST export không check permission. **BOLA/IDOR** xảy ra khi chức năng được phép nhưng tài nguyên ID bị thay sang object khác. **Field-level bypass** xảy ra khi object đúng nhưng response/patch có field trái quyền. Resource server phải xử lý cả ba.

## 10. Facts để PDP quyết định theo subject – action – resource – context

Chúng ta dùng policy báo cáo tại hai tenant North và South:

```text
Subject: Bình (viewer@North)
Action: report:read
Resource: R17@North, owner=Lan, ACL read gồm Bình
Context: token audience=reports-api, reports.read,
         session/account active, tenant active
Decision: có thể PERMIT đọc projection cho phép
```

### Phân biệt input từ client và facts đáng tin

| Fact | Lấy từ đâu? | Không lấy từ đâu? |
| --- | --- | --- |
| Actor/user ID | Token đã verify hoặc introspection đúng profile | `body.userId`, header `X-User` ngoài trust boundary |
| Client identity | Verified token + client registration/binding | `client_id` do frontend tự khai |
| Tenant đích | URL/route như **selector**, sau đó đối chiếu membership | Coi tenant ID trong URL là quyền |
| Role/membership | PIP/IAM, theo **actor + tenant** | Claim role tự viết trong JSON body |
| Owner và ACL | Database tại resource cụ thể | `body.ownerId` hoặc đoán từ ID |
| Resource tenant/status | Database có điều kiện `id + tenantId` | Query không scope tenant |
| OAuth scope/audience | Trusted verifier result | JWT payload chưa verify |
| MFA/device/context | Session/IdP hoặc PIP xác thực | `mfaVerified=true`, `deviceTrusted=true` trong body |
| Action | Server route/gRPC method/resolver | `body.action` |
| Time/expiry | Đồng hồ server và token verifier | Đồng hồ client |

**PDP** đánh giá trên facts; **PEP** là chỗ từ chối hay thực thi. Nếu facts không đủ độ tin cậy hoặc không còn mới theo policy, quyết định an toàn là **không PERMIT**. Một policy engine có `INDETERMINATE`/`NOT_APPLICABLE` không được chuyển mặc định sang `PERMIT`.

## 11. Policy minh họa cho báo cáo riêng tư đa tenant

Định nghĩa tập resource:

```text
R17: tenant=North, owner=Lan, status=active
     readers=[Bình], editors=[]
R18: tenant=North, owner=Lan, status=active
     readers=[], editors=[]
R77: tenant=South, owner=Hòa, status=active
     readers=[], editors=[]
```

Các actor:

| Actor | Scope membership | Quan hệ object | Kỳ vọng |
| --- | --- | --- | --- |
| Lan | editor@North | Owner R17 và R18 | Đọc/sửa report mình sở hữu nếu token có scope |
| Bình | viewer@North | Reader ACL của R17 | Đọc R17, không đọc R18 |
| Minh | editor@North | Không có owner/ACL R17 | Không sửa R17 chỉ nhờ role editor |
| Hòa | editor@South | Owner R77 | Không đọc R17 bằng quyền South |
| `client:batch` | Workload riêng | Không có human membership | Không dùng human route nếu policy không cấp machine permission |

Policy trong bài:

- `report:read`: yêu cầu scope `reports.read`, membership active cùng tenant; actor là **owner hoặc nằm trong readers/editors ACL**.
- `report:update`: yêu cầu scope `reports.write`, role `editor`, actor là **owner hoặc nằm trong editors ACL**, chỉ update `title/summary`.
- `report:export`: **không** suy quyền từ `report:read`; có action, scope, field policy, MFA và approval riêng.
- `report:owner:transfer` và `report:share`: workflow riêng; API PATCH metadata thông thường không thể dùng để đổi ownership.
- Report bị `archived`, tenant suspended hoặc account disabled: không cho action thường theo policy ví dụ.

**Cấu trúc role và ACL là ví dụ học tập**, không phải quy tắc chung bắt buộc của OAuth hoặc mọi sản phẩm báo cáo. Điều quan trọng là resource server có policy tường minh, kiểm thử được, và không cho quyền lớn hơn nguồn tin cậy xác nhận.

## 12. TypeScript: dữ kiện đã xác minh và các loại quyết định

Code dưới đây là **pseudocode TypeScript** minh họa resource server. Các hàm mạng, database, verifier, HTTP handler và transaction là interface cần triển khai; **không** dùng code này như một thư viện xác minh JWT tự viết.

```ts
type Effect = "PERMIT" | "DENY";
type ReportAction = "report:read" | "report:update";
type TenantRole = "viewer" | "editor";
type TokenPrincipalType = "user" | "client";

// Chỉ được dựng bởi tầng verifier tin cậy sau JWT/introspection.
type VerifiedAccessToken = {
  issuer: string;
  audience: string;
  tokenType: "access";
  subjectId: string;
  principalType: TokenPrincipalType;
  clientId: string;
  scopes: readonly string[];
  issuedAtMs: number;
  expiresAtMs: number;
  senderBindingVerified: boolean; // True nếu policy yêu cầu và PEP đã verify.
};
type VerifiedSubject = {
  id: string;
  accountActive: boolean;
};
type TenantMembership = {
  subjectId: string;
  tenantId: string;
  role: TenantRole;
  active: boolean;
  expiresAtMs: number;
  version: number;
};
type Tenant = {
  id: string;
  status: "active" | "suspended";
};
type Report = {
  id: string;
  tenantId: string;
  ownerId: string;
  readers: readonly string[];
  editors: readonly string[];
  status: "active" | "archived";
  version: number;
};
type TrustedContext = {
  requestedTenantId: string;
  routeAction: ReportAction;
  reportId: string;
  nowMs: number;
  expectedAudience: "reports-api";
};
type AuthorizationFacts = {
  token: VerifiedAccessToken | null;
  subject: VerifiedSubject | null;
  membership: TenantMembership | null;
  tenant: Tenant | null;
  report: Report | null;
  context: TrustedContext | null;
};
type Decision = {
  effect: Effect;
  reason: string;
  policyVersion: string;
};

const POLICY_VERSION = "reports-resource-server-v1";
const TRUSTED_ISSUER = "https://auth.example.test";

function decide(effect: Effect, reason: string): Decision {
  return { effect, reason, policyVersion: POLICY_VERSION };
}
function safeTime(n: unknown): n is number {
  return typeof n === "number" &&
    Number.isSafeInteger(n) && n >= 0;
}
function hasExactScope(
  token: VerifiedAccessToken, required: string
): boolean {
  return Array.isArray(token.scopes) &&
    token.scopes.every(s => typeof s === "string") &&
    token.scopes.includes(required);
}
```

**Trust boundary:** `VerifiedAccessToken` phải chỉ được khởi tạo từ **kết quả của thư viện verifier/AS đáng tin**, không từ JSON do client gửi hoặc `JSON.parse(Buffer.from(tokenPart,"base64"))`. Dù type tên là `Verified`, TypeScript không tự chứng minh điều đó; API contract và runtime verification mới quan trọng.

## 13. PDP TypeScript: tách token capability khỏi business policy

```ts
function authorizeReport(f: AuthorizationFacts): Decision {
  const { token: t, subject: s, membership: m,
    tenant, report: r, context: c } = f;

  if (!c ||
      (c.routeAction !== "report:read" &&
       c.routeAction !== "report:update") ||
      !safeTime(c.nowMs) ||
      typeof c.requestedTenantId !== "string" ||
      !c.requestedTenantId ||
      typeof c.reportId !== "string" || !c.reportId ||
      c.expectedAudience !== "reports-api") {
    return decide("DENY", "INVALID_CONTEXT_OR_ACTION");
  }

  // Đây là defense-in-depth sau verifier, không thay chữ ký/JWKS.
  if (!t || t.issuer !== TRUSTED_ISSUER ||
      t.audience !== c.expectedAudience ||
      t.tokenType !== "access" ||
      t.principalType !== "user" ||
      typeof t.subjectId !== "string" || !t.subjectId ||
      typeof t.clientId !== "string" || !t.clientId ||
      !safeTime(t.issuedAtMs) ||
      !safeTime(t.expiresAtMs) ||
      t.issuedAtMs > c.nowMs ||
      t.expiresAtMs <= c.nowMs) {
    return decide("DENY", "TOKEN_CONTEXT_NOT_ACCEPTABLE");
  }
  // senderBindingVerified chỉ có ý nghĩa sau PEP verify proof.
  // Nếu API bắt buộc DPoP/mTLS thì thêm điều kiện mandatory ở đây.
  const requiredScope =
    c.routeAction === "report:read" ? "reports.read" : "reports.write";
  if (!hasExactScope(t, requiredScope)) {
    return decide("DENY", "TOKEN_SCOPE_INSUFFICIENT");
  }

  if (!s || s.accountActive !== true ||
      s.id !== t.subjectId) {
    return decide("DENY", "INVALID_OR_INACTIVE_SUBJECT");
  }
  if (!tenant ||
      tenant.id !== c.requestedTenantId ||
      tenant.status !== "active") {
    return decide("DENY", "INVALID_TENANT");
  }
  if (!m || m.active !== true ||
      m.subjectId !== s.id ||
      m.tenantId !== tenant.id ||
      (m.role !== "viewer" && m.role !== "editor") ||
      !safeTime(m.expiresAtMs) ||
      m.expiresAtMs <= c.nowMs ||
      !safeTime(m.version)) {
    return decide("DENY", "MEMBERSHIP_INVALID_OR_OTHER_TENANT");
  }
  if (!r || r.id !== c.reportId ||
      r.tenantId !== tenant.id ||
      typeof r.ownerId !== "string" || !r.ownerId ||
      r.status !== "active" ||
      !safeTime(r.version) ||
      !Array.isArray(r.readers) || !Array.isArray(r.editors) ||
      !r.readers.every(id => typeof id === "string") ||
      !r.editors.every(id => typeof id === "string")) {
    return decide("DENY", "REPORT_NOT_ACCESSIBLE");
  }

  const owner = r.ownerId === s.id;
  const reader = r.readers.includes(s.id);
  const editor = r.editors.includes(s.id);

  if (c.routeAction === "report:read" &&
      (owner || reader || editor)) {
    return decide("PERMIT", "REPORT_READ_ALLOWED");
  }
  if (c.routeAction === "report:update" &&
      m.role === "editor" && (owner || editor)) {
    return decide("PERMIT", "REPORT_UPDATE_ALLOWED");
  }
  return decide("DENY", "OBJECT_ACTION_NOT_GRANTED");
}
```

### Điểm cần hiểu khi đọc PDP

- **Token trước, quyền dữ liệu sau:** Token sai audience/expiry/scope không được tới bước cho phép object; token đúng vẫn cần membership và ACL/owner.
- **Role có tenant scope:** Editor North không được sửa R77 South, dù có `reports.write`.
- **Object permission là cụ thể:** Minh có editor@North không tự được sửa R17 do Lan sở hữu.
- **Read khác write:** Bình có reader ACL R17 nhưng role viewer không được PATCH.
- **Denied by default:** Unknown action, missing facts, archived report, account disabled hoặc tenant mismatch đều không có `PERMIT`.

**Không thay thế verifier:** PDP trên không kiểm chữ ký, issuer metadata/JWKS, JWT `nbf`, DPoP proof, revocation hoặc token binding; **PEP/verifier thực sự** phải làm trước khi tạo `VerifiedAccessToken`. Nếu token profile cho phép nhiều issuer/audience, chính sách phải xử lý **cặp issuer–audience** được cấu hình cụ thể, không nới điều kiện theo wildcard.

**Không suy ra phân quyền cấp field:** `REPORT_READ_ALLOWED` trong policy chỉ cấp quyền vào handler đọc đúng **projection được định nghĩa**. Nếu serializer trả `salaryAmount` hoặc filter theo dữ liệu nhạy cảm, cần field/search policy bổ sung chứ không được cho phép chỉ từ kết quả `report:read`.

## 14. Adapter xác minh access token: ranh giới bắt buộc của PEP

PEP không tự `decodeJWT` để trả về principal. Nó gọi một adapter **đã được cấu hình nguồn tin cậy**:

```ts
type TokenVerification =
  | { ok: true; value: VerifiedAccessToken }
  | { ok: false; kind: "invalid" | "unavailable" };

// Hợp đồng: helper sử dụng thư viện/token introspection đã được
// cấu hình sẵn; không viết JWT crypto hoặc fetch key từ token header.
async function verifyAccessTokenForReportsAPI(
  authorizationHeader: string | undefined,
  requestProof: unknown
): Promise<TokenVerification> {
  // PSEUDOCODE ADAPTER CONTRACT — implementation omitted:
  // 1. Parse đúng scheme Bearer/DPoP theo config; reject token ở URL.
  // 2. Verifier: signature/issuer/audience/type/exp/nbf/alg/key.
  //    Opaque: introspection AS đáng tin + active + metadata.
  // 3. Nếu yêu cầu sender-constrained: verify mTLS/DPoP proof,
  //    key binding, HTTP method/URL, nonce/jti/replay rules.
  // 4. Normalize sub/clientId/scopes/time với runtime schema.
  // 5. Mapping principalType user/client từ token profile;
  //    never infer it from unverified caller-provided data.
  // 6. Return immutable normalized VERIFIED facts, or invalid/
  //    unavailable. Không fail-open khi AS/JWKS lỗi.
  return trustedAuthLibrary.verifyForResourceServer({
    authorizationHeader, requestProof,
    expectedIssuer: TRUSTED_ISSUER,
    expectedAudience: "reports-api",
    acceptedTokenType: "access",
  });
}
```

**Tên `trustedAuthLibrary` trong ví dụ là placeholder giao diện**, không khẳng định có thư viện tên này. Một triển khai thật cần dùng bộ xác minh OAuth/OIDC/JWT uy tín tương thích profile token của AS, kiểm thử token substitution và key rotation. Không cho client gọi trực tiếp `verifyForResourceServer` với `expectedIssuer` hoặc `expectedAudience` tùy ý.

Phản hồi cho token:

| Kết quả verifier | API nên làm |
| --- | --- |
| Token thiếu/sai scheme | `401`, không tạo principal |
| Chữ ký, issuer, audience, type hoặc thời gian không hợp lệ | `401`; không chạy business logic |
| Token hợp lệ nhưng thiếu scope | Thường `403`; không đọc resource trái quyền |
| Verifier/introspection không khả dụng, không có bằng chứng hợp lệ | `503` hoặc lỗi dịch vụ tương đương, **không `PERMIT`** |
| Token hợp lệ, scope đủ | Tiếp tục nạp facts và gọi PDP, **chưa kết luận `PERMIT`** |

Với OAuth bearer API, `WWW-Authenticate` có thể truyền lỗi `invalid_token` hoặc `insufficient_scope` theo giao thức, nhưng không để lộ nguyên văn token, thông tin khách hàng, ID resource nhạy cảm hoặc cấu hình nội bộ.

## 15. PEP đọc báo cáo: chỉ trả projection được phê duyệt

Một endpoint:

```http
GET /tenants/North/reports/R17 HTTP/1.1
Authorization: Bearer <access-token-for-reports-api>
```

Luồng PEP:

1. Verify token và xây dựng principal đã được xác thực.
2. Parse path, xác định action `report:read` từ handler.
3. Nạp trạng thái user, membership của user **trong North**, tenant North và resource **R17@North**.
4. Đánh giá PDP từ facts tin cậy.
5. Nếu `PERMIT`, chỉ đọc và serialize field được phép, giữ scope tenant, object và guard trạng thái/version/ACL tại điểm truy xuất.
6. Audit decision và outcome. Không xuất report trước khi hoàn tất kiểm tra.

```ts
// PSEUDOCODE: tất cả helpers phải được hiện thực ở server.
async function getReportHandler(request) {
  const auth = await verifyAccessTokenForReportsAPI(
    request.headers.authorization,
    request.verifiedSenderProof
  );
  if (!auth.ok) {
    return auth.kind === "invalid" ? http(401) : http(503);
  }
  const path = parseReportPathStrict(request.params);
  if (!path.ok) return http(422);
  const { tenantId, reportId } = path.value;
  const token = auth.value;

  let subject: VerifiedSubject | null;
  let membership: TenantMembership | null;
  let tenant: Tenant | null;
  let report: Report | null;
  try {
    subject = await identityStore.loadUser(token.subjectId);
    membership = await pip.loadMembership(token.subjectId, tenantId);
    tenant = await db.tenants.findById(tenantId);
    report = await db.reports.findFirst({
      where: { id: reportId, tenantId },
      select: {
        id: true, tenantId: true, ownerId: true,
        readers: true, editors: true, status: true, version: true,
      },
    });
  } catch {
    auditDependencyFailureSafely({
      subjectId: token.subjectId, tenantId, action: "report:read",
    });
    return http(503);
  }
  if (!report) return http(404);

  const facts: AuthorizationFacts = {
    token, subject, membership, tenant, report,
    context: {
      requestedTenantId: tenantId,
      reportId,
      routeAction: "report:read", // Server-fixed action.
      nowMs: trustedServerNowMs(),
      expectedAudience: "reports-api",
    },
  };
  let policy: Decision;
  try {
    policy = authorizeReport(facts);
  } catch {
    return http(503);
  }
  if (policy.effect !== "PERMIT") {
    auditAuthorizationDeniedSafely({
      actorId: token.subjectId, tenantId, reportId,
      action: "report:read", reason: policy.reason,
    });
    return http(403);
  }

  try {
    const response = await readAuthorizedReportProjection({
      tenantId, reportId,
      verifiedActorId: token.subjectId,
      verifiedAccessContext: token, // Facts đã verify, không phải raw Bearer.
      expectedReportVersion: report.version,
      expectedMembershipVersion: membership!.version,
      fields: ["id", "title", "summary"],
      revalidateAtRead: true,
    });
    auditAuthorizationOutcomeSafely({
      actorId: token.subjectId, tenantId, reportId,
      action: "report:read", outcome: "returned",
      policyVersion: policy.policyVersion,
    });
    return http(200, response);
  } catch (error) {
    return safeReadError(error); // 403/404/409/503.
  }
}
```

**Cần hiện thực `readAuthorizedReportProjection` thật**, với SQL projection/key mapping phía server, tenant scope và điều kiện version/ACL tương ứng. Nó không được trả nguyên ORM entity chứa PII, token hoặc các field bị ẩn. Với truy cập nhạy cảm, audit nên được thiết kế để không làm rơi mất dấu vết khi response/transaction lỗi; pseudo-call `auditAuthorizationOutcomeSafely` chưa tự chứng minh độ bền của audit.

**Một vấn đề TOCTOU:** Token hoặc membership có thể bị thu hồi sau PDP `PERMIT`. Việc truyền `expectedMembershipVersion` mới chỉ là một phần; nếu trạng thái quyền ở service khác DB, cần authz epoch/revalidation hoặc giao thức consistency rõ ràng. Không khẳng định một số `version` bất kỳ tự ngăn mọi race.

## 16. PEP ghi báo cáo: không spread body vào database

Một PATCH an toàn chỉ cho thay **`title` và `summary`** theo policy ví dụ. Client không được thay `tenantId`, `ownerId`, `readers`, `editors`, `classification` hoặc `version` bằng mass assignment.

```http
PATCH /tenants/North/reports/R17 HTTP/1.1
Authorization: Bearer <access-token-with-reports.write>
Content-Type: application/json
If-Match: "v7"

{"title":"Báo cáo cập nhật"}
```

```ts
// PSEUDOCODE: parse, DB, audit và transaction cần hiện thực.
async function patchReportHandler(request) {
  const auth = await verifyAccessTokenForReportsAPI(
    request.headers.authorization, request.verifiedSenderProof
  );
  if (!auth.ok) {
    return auth.kind === "invalid" ? http(401) : http(503);
  }
  const path = parseReportPathStrict(request.params);
  const body = parseReportPatchStrict(request.body);
  const version = parseIfMatchVersion(request.headers["if-match"]);
  if (!path.ok || !body.ok || !version.ok) return http(422);
  const { tenantId, reportId } = path.value;
  const token = auth.value;

  let subject: VerifiedSubject | null;
  let membership: TenantMembership | null;
  let tenant: Tenant | null;
  let report: Report | null;
  try {
    subject = await identityStore.loadUser(token.subjectId);
    membership = await pip.loadMembership(token.subjectId, tenantId);
    tenant = await db.tenants.findById(tenantId);
    report = await db.reports.findFirst({
      where: { id: reportId, tenantId },
      select: {
        id: true, tenantId: true, ownerId: true,
        readers: true, editors: true, status: true, version: true,
      },
    });
  } catch {
    return http(503);
  }
  if (!report) return http(404);

  let policy: Decision;
  try {
    policy = authorizeReport({
      token, subject, membership, tenant, report,
      context: {
        requestedTenantId: tenantId, reportId,
        routeAction: "report:update",
        nowMs: trustedServerNowMs(),
        expectedAudience: "reports-api",
      },
    });
  } catch {
    return http(503); // PDP lỗi không được trở thành PERMIT.
  }
  if (policy.effect !== "PERMIT") {
    auditAuthorizationDeniedSafely({
      actorId: token.subjectId, tenantId, reportId,
      action: "report:update", reason: policy.reason,
    });
    return http(403);
  }
  if (version.value !== report.version) {
    return http(409); // If-Match không khớp snapshot đã kiểm.
  }

  try {
    // Helper phải reauthorize tại commit (role, ACL, tenant,
    // token/session freshness, status), kiểm CAS/version.
    // Chỉ các trường đã parse/allowlist được ghi; atomic reject.
    const saved = await updateReportTransactionally({
      tenantId, reportId,
      verifiedActorId: token.subjectId,
      verifiedAccessContext: token, // Chỉ nhận từ PEP/verifier tin cậy.
      action: "report:update",
      expectedVersion: version.value,
      expectedReportVersion: report.version,
      expectedMembershipVersion: membership!.version,
      authorizedPatch: body.value,
      reauthorizeAtCommit: true,
      policyVersion: policy.policyVersion,
    });
    return http(200, serializeSafeReportReceipt(saved));
  } catch (error) {
    return safeWriteError(error); // 403/404/409/503.
  }
}
```

**Schema strict** nên reject unknown field, duplicate keys nếu parser có thể chấp nhận chúng, JSON Patch path ngoài allowlist, nested object lạ và giá trị không hợp lệ. Một PATCH chứa **một field hợp lệ và một field cấm** phải không ghi dở một phần khi semantics yêu cầu atomic.

### SQL minh họa ràng buộc tenant và phiên bản

```sql
-- Pseudocode PostgreSQL sau khi PEP/PDP đã cho phép sửa title.
UPDATE reports
SET title = :validated_title,
    version = version + 1
WHERE id = :report_id
  AND tenant_id = :authorized_tenant_id
  AND status = 'active'
  AND version = :expected_version
RETURNING id, tenant_id, version;
```

SQL chỉ đảm bảo **scope và CAS** ở cột đã hiển thị; nó **không tự xác minh token, role hoặc ACL**. Mọi quyền khác cần được recheck trong transaction/giao thức nhất quán. Nếu update trả 0 dòng, không trả `200` và không phát event “updated” giả.

## 17. Tenant isolation: token claim và path không phải grant

Giả sử token có `tenant=North`, hoặc một token có danh sách tenant người dùng đã từng tham gia. Đây vẫn chỉ là **claim được phát hành tại một thời điểm**; resource server phải kiểm tra membership hiện hành trong **tenant được yêu cầu** và resource thực sự thuộc tenant đó.

Một query dễ sai:

```sql
-- SAI: biết report ID là đọc được, thiếu tenant scope.
SELECT * FROM reports WHERE id = :id;
```

Một query tốt hơn ở lớp dữ liệu:

```sql
SELECT id, tenant_id, owner_id, status, version
FROM reports
WHERE id = :report_id
  AND tenant_id = :authorized_tenant_id;
```

Sau đó PEP/PDP còn phải kiểm tra **subject có quyền action trên đúng row**. RLS trong DB có thể là lớp bảo vệ bổ sung nếu session tenant context được cấu hình đúng mỗi request/transaction và không bị rò từ connection pool. Nó không thay object ACL hoặc field-level checks.

### Những lỗi tenant phổ biến

| Tình huống | Phản ứng |
| --- | --- |
| Token của Bình ở North gọi `/tenants/South/reports/R77` | Không mượn scope North; kiểm membership South và ACL R77 |
| Path North, report ID thuộc South | Không truy xuất nhầm, `404`/deny |
| Body PATCH thêm `tenantId=South` | Reject field cấm, không chuyển object |
| Gateway đưa `X-Tenant-Id=North` nhưng request target South | Từ chối nếu mismatch theo hợp đồng xác thực |
| Cache key chỉ `reportId`, không có tenant/principal | Có thể rò cross-tenant; phải bảo vệ/partition |
| Search/report list không lọc tenant trước query | Có thể lộ row/count/aggregate của tenant khác |

**Đừng nhầm selector với permission:** URL path nói caller **muốn** thao tác ở tenant nào; IAM/PIP và policy mới cho biết caller **được phép** ở tenant đó không.

## 18. Field-level authorization, list và export trên resource server

Ngay cả GET detail đã kiểm object vẫn có thể tiết lộ field nếu serializer trả raw entity:

```ts
// SAI: report ORM có thể chứa salary, privateNotes, tenant keys.
return http(200, reportRow);

// ĐÚNG HƯỚNG: DTO/server projection giới hạn và field policy.
return serializeReportProjection(
  authorizedReportRow,
  ["id", "title", "summary"]
);
```

**Các kênh phải được bảo vệ**:

- **GET detail:** chỉ projection được cấp; tham số `?fields=*` không được mở toàn bộ trường.
- **List/search:** mỗi row có owner/ACL khác nhau; không dùng quyền R17 để trả R18. Filter/sort/count/aggregate có thể tiết lộ field nhạy cảm.
- **PATCH/PUT:** allowlist field; không mass assign `ownerId` hoặc `tenantId`.
- **Export:** cần action `report:export`, scope `reports.export` và policy field/row/destination, có thể thêm MFA/approval.
- **GraphQL/gRPC:** kiểm từng operation/resolver, nested field và field masks, không chỉ middleware REST.
- **Errors/logs/events:** không echo raw token, toàn bộ entity hoặc field bí mật trong exception/trace/outbox.
- **Download URLs:** object storage signed URL có scope và TTL riêng; không dùng quyền GET report làm quyền tải mọi file.

Nếu `report:read` chỉ cấp xem metadata, một field dẫn xuất (từ doanh thu/lương) vẫn có thể lộ giá trị bị cấm. Hãy quản lý quyền theo **ngữ nghĩa dữ liệu**, không chỉ tên field.

## 19. Gateway và microservice: ai được tin, ai phải kiểm lại?

Một hệ thống có thể có:

```text
Internet -> Gateway -> Reports API -> Report metadata service
                        |          -> Authorization/PIP service
                        |          -> Export worker
                        |          -> Object storage
```

Gateway có thể xác minh access token trước, nhưng **Reports API vẫn phải có trust boundary và policy**. Những câu hỏi cần trả lời:

1. Gateway có bị **bypass** qua một cổng nội bộ/direct service URL không?
2. Identity của client được truyền đến API bằng gì: token gốc, **downstream token đã exchange** hay header xác thực qua mTLS/mesh?
3. API có xác minh **nguồn của identity context** không? Một request trực tiếp có thể gửi `X-User-Id: admin` hay `X-Roles: owner` giả được không?
4. Khi Reports API gọi Export Service, downstream service có biết **actor gốc, client/workload identity, audience và action** hay chỉ thấy một service account quyền rất mạnh?
5. Token hoặc permission context cho service A có được vô ý tái sử dụng ở service B không?

### Hai mô hình truyền identity thường gặp

| Mô hình | Cách làm | Điều kiện bảo vệ |
| --- | --- | --- |
| **Mỗi service verify token** | Mỗi API tự xác minh access token đúng audience | Token thích hợp từng service; không pass-through sai audience |
| **Gateway verify + context nội bộ** | Gateway đưa identity đã verify qua kênh bảo vệ | Chỉ nhận header từ gateway được xác thực, strip header từ client, chống bypass; resource policy vẫn ở service |

Một biến thể là **token exchange/on-behalf-of**, trong đó service trung gian xin token khác có audience/scope phù hợp cho downstream. Downstream **không** nên nhận token cho gateway/reports-api nếu `aud` không bao gồm downstream service.

**Không dùng `trusted network` hoặc mTLS một mình như business authorization.** mTLS có thể xác thực **workload** gọi service, nhưng dữ liệu nào worker được đọc còn tùy tenant, action, job scope và quyền được ủy quyền.

### Cẩn thận với metadata header

Các header `X-Authenticated-User`, `X-Tenant-Id`, `X-Scopes` hữu ích khi gateway là nguồn tin cậy được xác thực. Nhưng nếu API nằm trên mạng có thể truy cập trực tiếp, kẻ tấn công có thể **tự gửi** header như vậy. Gateway phải xóa/ghi đè header đầu vào, downstream phải chỉ chấp nhận từ peer/mesh tin cậy và kiểm tra nội dung được ký/bind khi cần.

## 20. User token, client credentials và on-behalf-of không giống nhau

Các principal khác nhau cần policy khác:

| Loại token/request | Subject đại diện | Quyền phù hợp |
| --- | --- | --- |
| User delegated access token | Người dùng đã xác thực trong một luồng client thích hợp | Scope + role/membership/ACL/tenant của user |
| Client credentials access token | Ứng dụng/service identity, **không có user đang tương tác** | Service permissions và tenant/resource allowlist riêng |
| Token exchange / OBO | Caller cuối và service được ràng buộc theo profile | Downstream kiểm workload và delegated scope/actor chain |
| Scheduled system job | Workload principal và job record đáng tin | Action/tenant/resource/TTL từ scheduler/PAP |
| Support impersonation | Actor hỗ trợ thật + target user + approval/session | Workflow riêng, không đổi `sub` bằng body/header |

Code PDP minh họa ở phần 13 cố ý yêu cầu `principalType="user"`. **Client credentials token sẽ bị từ chối** cho hai handler của user, dù service account có scope `reports.read`. Nếu sản phẩm cần service đọc báo cáo:

- Tạo route/permission dành cho workload rõ ràng (ví dụ `report:read:service`), không cho client token tự giả `sub=user:lan`.
- Xác minh client ID/workload identity, audience, token binding và grant tenant/resource đã cấp từ nguồn server.
- Nếu service hành động **thay một user**, cần chứng minh delegation/OBO hoặc job request còn hợp lệ; quyền kỹ thuật service **không khuếch đại** quyền của user.
- Ghi audit **initiating user + executing workload**, không đánh tráo danh tính.

### Confused deputy

Giả sử Bình chỉ đọc được R17, nhưng Reports API có service credential đọc mọi báo cáo North. Nếu Bình đổi parameter thành R18 và API dùng service credential gọi DB mà **không** check ACL R18, API đã trở thành **confused deputy**: sử dụng quyền mạnh của service để làm việc ngoài quyền của Bình.

Phòng vệ là **authorization tại service có facts của người khởi tạo và đúng target resource**, không chỉ xác thực service-to-service.

## 21. Bearer token, DPoP, mTLS và chống replay

**Bearer access token** được sử dụng theo nguyên tắc “ai giữ token hợp lệ có thể trình token” trong giới hạn áp dụng. Token bị lộ qua log, URL, local storage, browser extension hoặc proxy có thể bị dùng lại khi còn hiệu lực.

Các biện pháp có thể kết hợp:

- **TLS** cho kênh truyền; không gửi access token trong URL/query string.
- **Token TTL ngắn**, rotate/refresh đúng client flow và giới hạn scope/audience.
- **Sender-constrained token**, ví dụ DPoP hoặc certificate-bound token theo mTLS, để việc sở hữu token đơn lẻ chưa đủ. Resource server phải verify **proof của request**, binding với token, method/URL và replay controls theo profile.
- **Revocation/introspection** khi cần trạng thái tức thời; token expired/revoked không được tiếp tục cho phép.
- **Audit/rate limit/detection** theo actor, client, token fingerprint, tenant, resource/action; không log raw token.

### DPoP hoặc certificate-bound token không thay quyền dữ liệu

Ngay cả khi request đã chứng minh sở hữu khóa của DPoP token, API vẫn phải kiểm tra Bình được đọc R17 không. Chứng minh **sender** trả lời “ai trình token” theo profile, **không trả lời** “ai sở hữu report R17”.

Tương tự, mTLS giữa hai service chứng minh identity/kênh của workload, không thay thế user role, ACL hoặc tenant. DPoP/mTLS cũng không tự giải quyết XSS, phishing, permission stale hoặc các lỗi BOLA.

## 22. Thiết kế lỗi và fail-closed behavior

| Sự kiện | Quyết định | Hành vi gợi ý |
| --- | --- | --- |
| Không có access token | Chưa xác thực | `401` |
| Token sai issuer/audience/type/signature/expired | Invalid credential | `401`, không chạy nghiệp vụ |
| JWT key lookup/introspection timeout | Không xác minh được | `503` hoặc lỗi an toàn, không `PERMIT` |
| Token hợp lệ nhưng thiếu scope | Không có capability action | `403` + giao thức OAuth thích hợp |
| Có scope nhưng thiếu membership North | Không có quyền tenant | `403`/`404`, không lộ object |
| Có role nhưng report không thuộc ACL/owner | Không có quyền đối tượng | `403`/`404` |
| Report archived/tenant suspended | Không đáp ứng policy | `403`/`409` theo nghiệp vụ, không thao tác |
| DB/PIP/PDP không khả dụng | `INDETERMINATE` | Lỗi dịch vụ an toàn, không fallback allow |
| Permission bị revoke giữa check và commit | Không dùng quyết định stale | Revalidate/CAS/conflict, rollback |
| Input body chứa field cấm | Không đủ quyền field | Reject trước ghi; không partial side effect |
| Export job còn queue khi user bị gỡ quyền | Không tự kế thừa quyền cũ vô hạn | Reauthorize khi execute hoặc dùng grant job có TTL tường minh |

**401 và 403 không phải “bằng chứng duy nhất” của an toàn.** Một handler trả 403 sau khi đã ghi DB, tạo export hoặc gửi event là **thất bại authorization**. Kiểm thử cần khẳng định **không có side effect**.

### Giảm rò rỉ qua phản hồi lỗi

- Với resource khác tenant, trả 404 khi hợp đồng cần chống enumeration, nhưng nhất quán theo action.
- Không echo `Authorization` header, access token, secret, DB row hoặc policy expression trong message.
- `WWW-Authenticate` chỉ cung cấp lỗi/capability cần thiết cho client, tránh tiết lộ object ID hoặc thông tin tenant không được phép.
- Giới hạn rate cho những request liên tục thử ID khác nhau; đây là biện pháp **bổ trợ**, không thay ACL.

## 23. Cache, thu hồi quyền và consistency

Resource server thường cache:

1. **JWKS/verification keys** theo issuer và rotation policy.
2. **Introspection result** theo token + issuer/audience, `exp` và revocation contract.
3. **Membership/ACL** theo actor, tenant, resource, permission version.
4. **Policy decisions** theo actor, action, resource, context, policyVersion, expiry.
5. **API response** theo projection/tenant/actor hoặc theo cơ chế cache shared an toàn tương đương.

Một key nguy hiểm là:

```text
cache key = reportId
value = fullReportJSON fetched with HR/admin rights
```

Bình có thể được trả response được cache sau request của Lan/HR. Một thiết kế an toàn không chỉ thêm `tenantId` vào key; với dữ liệu phân quyền theo owner/ACL và field, còn cần **principal, action, projection và độ mới grant** hoặc không cache chia sẻ kiểu đó.

### Thay đổi quyền giữa các bước

```mermaid
sequenceDiagram
    actor C as Client Bình
    participant API as Resource server
    participant PDP as PDP
    participant PIP as Membership/ACL store
    participant DB as Reports DB
    C->>API: PATCH R17
    API->>PIP: Bình editor@North, R17 editor ACL
    API->>PDP: report:update(R17)
    PDP-->>API: PERMIT tại T1
    PIP-->>API: Admin thu hồi editor ACL ở T2
    API->>DB: Conditional update / reauthorize T3
    alt Grant còn hợp lệ theo consistency contract
        DB-->>API: Commit + audit/outbox
        API-->>C: Thành công
    else Quyền hoặc version đã thay đổi
        DB-->>API: Rollback / conflict
        API-->>C: 403/409; không ghi
    end
```

**TOCTOU**: time of check khác time of use. Một token hợp lệ trong 10 phút không bảo đảm membership/ACL vẫn như cũ. Nếu yêu cầu **revoke tức thời**, phải có đồng bộ epoch/invalidation/online check/lock hoặc giao thức tương ứng tại điểm hiệu lực. TTL cache dài là một lựa chọn có cửa sổ stale, không được gọi đó là “tức thời”.

### Không ép mọi hệ thống thành fully synchronous

Một thiết kế eventual consistency có thể hợp lệ cho dữ liệu rủi ro thấp **nếu công bố và kiểm soát cửa sổ stale**, đặt TTL ngắn/monitor và không dùng cache cho operation nhạy cảm. Với hành động thay quyền, chuyển tiền, export PII hay admin, nên có consistency guarantee chặt hơn.

## 24. Audit và quan sát quyết định của resource server

Audit hữu ích cần phân biệt **token validation**, **policy decision** và **execution outcome**:

| Trường audit | Ví dụ | Vì sao |
| --- | --- | --- |
| `requestId` / `traceId` | `req-17` | Nối gateway, API, DB, worker |
| `actorId` / `principalType` | `user:binh` / user | Ai thực hiện |
| `clientId` | `dashboard-web` | OAuth client gọi API |
| `tokenFingerprint` | Hash/ID rút gọn | Nối sự kiện không log raw token |
| `issuer` / `audience` | AS và reports-api | Phân tích token confusion |
| `tenantId` / `reportId` | North / R17 | Scope tài nguyên |
| `action` | `report:read` | Operation thực |
| `decision` / `reason` | DENY / OBJECT_ACTION_NOT_GRANTED | Vì sao bị chặn |
| `policyVersion` | `reports-resource-server-v1` | Truy xuất rule đã áp |
| `membership/ACL version` | 12 / 7 | Hỗ trợ điều tra stale grants |
| `executionOutcome` | `blocked` / `returned` / `committed` | Phân biệt PERMIT với thành công |
| `occurredAt` | UTC server | Diễn biến thời gian |

Ví dụ audit:

```json
{
  "requestId": "req-17",
  "actorId": "user:binh",
  "principalType": "user",
  "clientId": "dashboard-web",
  "tenantId": "North",
  "resourceType": "report",
  "resourceId": "R18",
  "action": "report:read",
  "decision": "DENY",
  "reason": "OBJECT_ACTION_NOT_GRANTED",
  "policyVersion": "reports-resource-server-v1",
  "executionOutcome": "blocked"
}
```

**Không ghi** raw Bearer/DPoP token, cookie, password, MFA secret, report content hay PII ngoài nhu cầu kiểm toán. Những trường như policy reason có thể nhạy cảm; audit viewer cũng phải có role, tenant và field-level access riêng.

### Khi hành động thành công

Nếu GET thực sự trả projection, outcome có thể là `returned`. Nếu PATCH commit 1 hàng và outbox cùng transaction, outcome là `committed`. Nếu PDP `PERMIT` nhưng DB conflict, phải ghi outcome `conflict`, **không** là “updated”. Với export bất đồng bộ, `job created` khác với `file delivered`.

**Security monitoring:** theo dõi audience mismatch, token type confusion, PIP timeout, repeated 403 theo nhiều ID, cross-tenant attempts, revoked token use, permission spikes và hàng đợi audit/outbox, nhưng tránh logging thông tin bí mật.

## 25. Anti-pattern phổ biến trong API resource server

| Anti-pattern | Lỗ hổng | Cách sửa |
| --- | --- | --- |
| `JWT.decode` trả `sub` rồi tin ngay | Giả mạo identity/role | Verify signature/issuer/audience/expiry/type từ nguồn tin cậy |
| Xác minh chữ ký nhưng không kiểm `aud` | Token dành cho API khác được chấp nhận | Ràng buộc resource audience |
| Accept `id_token` như `access_token` | Token substitution | Token type/profile rõ |
| Cho `alg=none`/algorithm không có allowlist | Bypass crypto verification | Algorithm và key policy cấu hình sẵn |
| Lấy key bằng `jku` client tự khai | Key confusion/SSRF | JWKS từ trusted issuer configuration |
| Introspection `active=true` là PERMIT | Không kiểm business object/tenant | Tiếp tục PDP với membership/ACL/resource |
| `scope.includes("read")` | Substring/alias confusion | Parse scope thành tập, exact match |
| `reports.read` cấp đọc mọi tenant | BOLA/cross-tenant | Object/tenant policy ở resource server |
| `role=admin` của body/header tạo quyền | Privilege escalation | Role từ PIP/JWT verified claims được policy cho phép |
| `if loggedIn then report:export` | BFLA | Action + scope + export permission |
| GET verify auth, PATCH quên middleware | Function-level bypass | PEP mọi method/route |
| Gateway verify rồi backend tin request trực tiếp | Gateway bypass | Internal authentication và service PEP |
| Gateway chuyển `X-User-Id` từ client không xóa | Header spoofing | Strip/overwrite headers, trusted channel |
| Pass-through token `aud=reports-api` cho payments-api | Token audience confusion | Token exchange hoặc token đúng audience |
| Service account dùng quyền root thay user | Confused deputy | OBO/job grant + workload permission, tenant ACL |
| ORM `where: { id }` không có tenant | Cross-tenant object access | Tenant-scoped query, composite constraints/RLS tùy thiết kế |
| PATCH `data: request.body` | Mass assignment owner/tenant/role | Strict schema + field allowlist |
| Serializer `return reportRow` | Field-level data leak | Authorized projection, nested/derived field policy |
| Cache `reportId -> full JSON` | Reuse dữ liệu người quyền cao | Partition by tenant/actor/action/projection/version |
| JWT/chứng nhận còn hạn nghĩa là role vẫn active | Quyền stale sau revoke | Membership/current policy check hoặc authz epoch |
| Worker tin queue message action/tenant/client | Data export trái quyền | Trusted job record + revalidation lúc thực thi |
| PIP/JWKS lỗi → fallback `allow` | Fail-open | Deny/unavailable, audit/monitor |
| Trả 403 sau khi đã INSERT outbox/update | Unauthorized side effects | Authorize trước, transaction/rollback, verify outcome |
| Audit ghi raw `Authorization` | Rò bearer token | Fingerprint/metadata tối thiểu |

**Nguyên tắc kiểm tra nhanh:** Nếu chỉ thay `reportId`, `tenantId`, HTTP method, GraphQL selection hoặc token audience mà API vẫn trả dữ liệu, hãy kiểm tra xem server có đang chỉ làm “token validation” thay vì authorization thật hay không.

## 26. Ma trận kiểm thử API resource server

**Fixture cố định:** Reports API chỉ tin issuer `https://auth.example.test`, audience `reports-api` và **access token** đúng profile. Lan active, `editor@North`, owner R17/R18. Bình active, `viewer@North`, reader ACL R17, không có ACL R18. Minh active, `editor@North` nhưng không có owner/ACL R17. Hòa active, `editor@South`, owner R77. Tenant North/South active; R17/R18/R77 active trừ khi case nói khác. Report fields `id/title/summary` được phép theo read API; `ownerId/tenantId` không sửa qua PATCH. Token test là token hợp lệ với scope tương ứng trừ khi từng trường hợp ghi khác.

| Ca | Đầu vào hoặc tình huống | Kỳ vọng |
| --- | --- | --- |
| 1 | Bình dùng access token đúng issuer/aud/scope đọc R17 | `PERMIT` nếu ACL/tenant/resource hiện hành đúng |
| 2 | Bình đọc R18 cùng North bằng cách đổi ID | `DENY`, không lộ R18 (BOLA/IDOR) |
| 3 | Bình đọc R77 ở South | `DENY` nếu Bình không có quyền South |
| 4 | Lan đọc R17 với `reports.read`, role editor North | `PERMIT` theo owner policy |
| 5 | Minh có editor North nhưng không owner/ACL R17, thử PATCH | `DENY` |
| 6 | Bình chỉ có `reports.read`, thử PATCH R17 | `DENY` do thiếu scope/write permission |
| 7 | Bình có `reports.write` nhưng role viewer, thử PATCH R17 | `DENY` do business policy |
| 8 | Lan có `reports.write`, PATCH `title` R17 | Có thể `PERMIT`, chỉ title đổi |
| 9 | Lan PATCH `ownerId` qua generic update | Reject field cấm, owner không đổi |
| 10 | Lan PATCH `tenantId=South` | Reject, không chuyển tenant |
| 11 | Lan PATCH `title + ownerId` trong một atomic request | Toàn bộ patch bị từ chối, title không đổi |
| 12 | Client gửi token **thiếu** | `401`, không chạy PDP nghiệp vụ |
| 13 | Token sai chữ ký | `401`, không tin `sub/scope` |
| 14 | JWT `alg=none` | Reject |
| 15 | Token issuer khác `TRUSTED_ISSUER` | Reject |
| 16 | Token aud `billing-api` dùng Reports API | Reject, không bỏ qua audience |
| 17 | Token dành cho `reports-api` được gọi ở payments-api | Payments API phải reject nếu audience không khớp |
| 18 | ID token OIDC dùng làm access token | Reject token type/profile |
| 19 | Refresh token được gửi trong Authorization header | Reject, không dùng như access token |
| 20 | Token expired tại đúng `exp` | Reject (`now >= exp`) |
| 21 | Token có `nbf` ở tương lai | Reject token chưa hiệu lực |
| 22 | Token `iat` vô lý/claim bắt buộc sai kiểu | Reject theo token profile |
| 23 | JWT header `jku` trỏ key server do client điều khiển | Không fetch trust key tùy ý |
| 24 | Token ký đúng nhưng `scope=reports.readall` | Không khớp `reports.read` bằng substring |
| 25 | Token thiếu `reports.read`, resource thuộc ACL | `DENY` |
| 26 | Token có `reports.read`, account Bình bị disabled | `DENY` |
| 27 | Token có scope đúng, membership Bình@North hết hạn | `DENY` |
| 28 | Membership Bình chuyển sang South, token claim vẫn North | Không dùng claim stale làm quyền North |
| 29 | Tenant North suspended | `DENY` theo policy |
| 30 | Report R17 archived | `DENY` cho action thường |
| 31 | R17 owner/ACL thay đổi giữa PDP và read | Guard/revalidation bảo vệ theo consistency contract |
| 32 | PATCH R17 version stale | Conflict/rollback, không lost update |
| 33 | GET path North nhưng R77 thuộc South | `404`/deny, query không chạm dữ liệu South |
| 34 | Client gửi `X-User-Id: user:lan` | Không giả mạo actor; header không trusted |
| 35 | Client gửi `X-Tenant-Id: South` để ghi R17 North | Không đổi tenant resource, check mismatch |
| 36 | Client credentials token dùng cho user-only report handler | `DENY` theo PDP minh họa |
| 37 | Worker có service credential mạnh, user Bình yêu cầu export R18 | Không export nếu thiếu job grant/ACL tương ứng |
| 38 | Token cho reports-api được pass-through tới downstream khác audience | Downstream reject hoặc dùng token exchange đúng |
| 39 | GraphQL resolver `report(id:R18)` bỏ qua ACL REST | Không đạt; cần PEP tại resolver/service |
| 40 | gRPC GetReport bỏ qua token audience validation | Không đạt, service authz không tương đương |
| 41 | GraphQL alias/nested field mở secret không qua projection | Không đạt, field-level bypass |
| 42 | GET `?fields=*` trả raw ORM entity | Không đạt, chỉ authorized projection |
| 43 | List trả R17 và R18 cho Bình sau khi kiểm R17 | Không đạt; quyền object theo từng hàng |
| 44 | Sort/filter theo field lương bị cấm | Không được suy thông tin trái quyền |
| 45 | CSV export đi qua scope `reports.read` thay vì `reports.export` | Không đạt, BFLA/export bypass |
| 46 | Cache response admin của R17 được trả cho Bình | Không đạt, cache partition/projection đúng |
| 47 | Introspection trả `active=false` | Reject token, không tiếp tục dùng |
| 48 | Introspection timeout/JWKS unavailable | Không PERMIT nếu không có bằng chứng hợp lệ theo freshness contract |
| 49 | DPoP token có `cnf` đúng nhưng proof request sai | Reject khi sender-bound token được yêu cầu |
| 50 | Replay DPoP proof `jti` trong replay window | Reject theo DPoP replay policy |
| 51 | Token bị revoke nhưng JWT `exp` còn lâu | Không tiếp tục cho phép sau mốc revoke theo hợp đồng |
| 52 | Resource server cache role editor North và dùng ở South | Không đạt; role binding theo tenant |
| 53 | PATCH trả `403` nhưng DB title đã đổi | Không đạt; side effect trái quyền |
| 54 | POST export trả `403` nhưng file CSV đã tạo | Không đạt; worker/storage cũng phải guard |
| 55 | Audit log chứa raw Bearer token | Không đạt; secret leak |
| 56 | Audit `PERMIT` nhưng DB transaction rollback | Không ghi outcome `committed`; phân biệt decision/execution |
| 57 | Tenant admin North đọc mọi private report không có ACL | Không tự PERMIT nếu policy không cho override |
| 58 | User đổi `body.action=report:read` trong PATCH | Route vẫn xác định `report:update` |
| 59 | User trực tiếp gọi backend bỏ qua gateway | Backend phải reject nếu thiếu trust/token và object PEP |
| 60 | Worker xử lý job export sau khi user bị revoke | Revalidate khi execute hoặc grant job còn hạn theo policy |

### Test ở tầng nào?

1. **Token-verifier tests:** issuer, audience, signature, key rotation/kid, `exp/nbf/iat`, token type, JWT vs opaque, introspection inactive/unavailable, sender-binding/replay nếu có.
2. **PDP unit tests:** actor active, scope/action, role theo tenant, owner/ACL, report status, unknown action, thiếu facts và thứ tự deny.
3. **API integration:** request thật bằng token fixture, path/method/body khác nhau, token substitution, route mismatch, field-level response.
4. **DB/transaction:** tenant-scoped query, CAS/version, revoked ACL tại commit, atomic PATCH, không update/outbox nếu deny.
5. **Microservice/worker:** gateway bypass, service tokens, OBO, token exchange, queue job spoof, export/download rights.
6. **Cache/audit/privacy:** cache poisoning giữa principal/tenant, log raw token, missing audit/outbox và policy version.
7. **Failure injection:** JWKS/introspection timeout, PIP outage, PDP exception, DB conflict, event relay fail, token rotation.

**Kiểm thử âm tính phải xem hậu quả thực tế**: response JSON/headers, DB state, outbox, queue, file export, cache và audit. Nếu response `403` nhưng dữ liệu hoặc tác vụ đã được phát, authorization vẫn thất bại.

## 27. Property-based tests và những bất biến cần giữ

### 27.1. Một số oracle độc lập với PDP

```ts
// PSEUDOCODE: fixtures được tạo từ yêu cầu nghiệp vụ độc lập.
const cases = [
  { actor: "binh", tenant: "North", report: "R17",
    action: "report:read", expected: "PERMIT" },
  { actor: "binh", tenant: "North", report: "R18",
    action: "report:read", expected: "DENY" },
  { actor: "minh", tenant: "North", report: "R17",
    action: "report:update", expected: "DENY" },
  { actor: "lan", tenant: "North", report: "R17",
    action: "report:update", expected: "PERMIT" },
  { actor: "hoa", tenant: "South", report: "R17",
    action: "report:read", expected: "DENY" },
] as const;

for (const tc of cases) {
  const facts = loadTrustedReportFactsFixture(tc);
  const decision = authorizeReport(facts);
  assertEqual(decision.effect, tc.expected);
}
```

**Lưu ý:** `loadTrustedReportFactsFixture` và `assertEqual` là helper minh họa của test framework. Unit PDP này **không kiểm** chữ ký JWT thật hay transaction; integration test phải gọi gateway/resource server với verifier và DB test cụ thể.

### 27.2. Các bất biến mạnh

- **Audience binding:** Thay `aud` thành API khác không bao giờ biến `DENY` thành `PERMIT` ở reports-api.
- **Scope attenuation:** Bớt required scope từ token hợp lệ phải làm action tương ứng không còn `PERMIT`.
- **Tenant isolation:** Thay `tenantId` hoặc resource.tenantId thành tenant khác không tạo `PERMIT`.
- **Object isolation:** Thay report R17 sang R18 không thể giữ `PERMIT` khi actor không sở hữu/có ACL R18.
- **Method/action isolation:** Đổi GET thành PATCH/POST export không giữ quyền read nếu thiếu write/export policy.
- **No write-on-deny:** Nếu PDP reject hoặc schema có field cấm, toàn bộ write transaction không tạo side effect trái phép.
- **Fail closed:** Mọi nguồn facts không xác minh được, parser lỗi, verifier/PIP/PDP unavailable không được auto-PERMIT.
- **Revocation:** Sau mốc revoke đã được hệ thống bảo đảm, không có commit mới dựa vào permission đã bị thu hồi.
- **Projection integrity:** Thêm field mới vào ORM/GraphQL không làm API trả field không có policy.
- **Audit correctness:** `PERMIT` khác `committed`/`returned`; event phản ánh đúng thực thi.

Fuzz token claim types, multiple audiences, token `scope` encoding, malformed JWT, unknown `kid`, duplicate JSON keys, route encodings, UUID/opaque IDs, HTTP method override, nested GraphQL fields và CAS concurrency. **Không** dùng fuzz payload chưa kiểm soát vào dữ liệu production; fixture bảo mật nên là dữ liệu tổng hợp.

## 28. Bài tập tình huống

Một API báo cáo đa tenant nhận OAuth access token. Hệ thống có North và South. Bình là `viewer@North`, được đọc R17 qua ACL nhưng không có quyền R18; Lan là `editor@North` và owner R17/R18; Hòa là `editor@South` và owner R77. Access token dùng cho Reports API phải do AS đáng tin cấp, có audience `reports-api` và scope phù hợp. API thực thi business authorization phía server.

**Hãy xác định cho phép hay từ chối, kiểm tra nào chịu trách nhiệm, và chứng cứ cần tìm khi test:**

1. Bình có token hợp lệ `reports.read`, đọc R17.
2. Bình dùng token ấy đọc R18 bằng cách đổi `/reports/R17` thành `/reports/R18`.
3. Bình gửi ID token đăng nhập có `sub=user:binh` thay cho access token.
4. Lan có `reports.write` và owner R17; PATCH `{"title":"V2","tenantId":"South"}`.
5. Một token cho `billing-api` có `reports.read`, được gửi tới Reports API.
6. Reports API gọi Worker API bằng service credential mạnh để export R18 thay Bình, nhưng Bình chỉ được đọc R17.
7. JWT còn hạn, chữ ký đúng, nhưng membership Bình tại North vừa bị thu hồi.
8. Gateway đã verify token, nhưng Reports API cho phép request trực tiếp với `X-User-Id: user:lan` mà không có kênh xác thực gateway.
9. Response GET chỉ hiển thị `title`, nhưng search cho phép Bình filter theo `salaryAmount`.
10. PDP cho Lan `PERMIT report:update` nhưng trước commit R17 đổi owner; API vẫn update và log “success”.
11. Resource server introspect opaque token và nhận `active=true`. Có thể bỏ qua ACL không?
12. Một service gửi token `client_credentials` để gọi endpoint chỉ dành cho user; token đúng audience và có `reports.read`.

**Đáp án tham khảo:**

| Câu | Kết luận | Vì sao |
| --- | --- | --- |
| 1 | Có thể `PERMIT` | Token đúng + Bình active@North + reader ACL R17 + resource active |
| 2 | `DENY` | BOLA/IDOR: token/scope không mở ACL R18 |
| 3 | Reject `401` | ID token không thay access token của RS |
| 4 | Reject atomic PATCH | `tenantId` không thuộc write allowlist; không commit title |
| 5 | Reject token | Audience sai, bất kể scope giống |
| 6 | Không export | Confused deputy, service quyền mạnh không thay delegated user policy |
| 7 | `DENY` sau revoke có hiệu lực | Phải kiểm membership/authorization epoch thay vì chỉ token `exp` |
| 8 | Bypass nguy hiểm | Header identity giả; bảo vệ gateway trust boundary và service PEP |
| 9 | Không đạt | Filter/search cũng là cách suy field trái quyền |
| 10 | Không đạt | TOCTOU; cần reauthorize/CAS, audit đúng outcome |
| 11 | **Không** | `active=true` chỉ xác minh token còn hoạt động; object/tenant PDP vẫn bắt buộc |
| 12 | `DENY` theo policy ví dụ | Client credentials đại diện workload, không phải human user |

### Bài tập mở rộng

Thiết kế API `POST /tenants/{t}/reports/{id}/export` với các ràng buộc: chỉ export `id/title/summary`; user phải có scope `reports.export`, role `editor` ở đúng tenant, permission đối tượng, MFA trong 5 phút; request export được worker xử lý không muộn hơn 10 phút; file tải về có TTL và quyền riêng. Hãy nêu:

- Action tại API và worker, facts PIP/PDP cần nạp tại mỗi bước.
- Cách bind job record với actor, tenant, resource, field set, TTL và policyVersion.
- Cách tránh dùng service account xuất file cho user đã bị thu hồi quyền.
- Các trường audit khác nhau cho `job accepted`, `export committed` và `file downloaded`.
- Ca kiểm thử cross-tenant, queue redelivery, revoke, expired job và CSV chứa field bị cấm.

## 29. Checklist triển khai resource server

- [ ] Phân biệt **AS/IdP, OAuth client, resource server và gateway**.
- [ ] Chỉ nhận **access token đúng profile**, không dùng ID token/refresh token cho API.
- [ ] JWT verifier kiểm **issuer, signature/alg/key, audience, type, exp/nbf**, claims cần thiết; không tự decode để tin quyền.
- [ ] JWKS/trust configuration cố định theo issuer; xử lý rotation và key lookup fail closed.
- [ ] Opaque token đi qua introspection tin cậy; `active=true` không thay business authorization.
- [ ] Nếu DPoP/mTLS sender-constrained, xác minh proof/certificate binding ở request thực.
- [ ] Scope được parse chính xác và ánh xạ thành **action do server xác định**.
- [ ] Tất cả REST/GraphQL/gRPC/worker có **PEP**; không chỉ chặn UI hoặc gateway.
- [ ] PDP xét **subject – action – resource – context**, kết hợp RBAC, ABAC, owner/ACL, tenant và field.
- [ ] Membership, owner/ACL, trạng thái tenant/report được nạp từ nguồn có thẩm quyền, không tin body/header client.
- [ ] Query/UPDATE luôn ràng buộc **tenant và object**, dùng transaction/CAS/revalidation khi cần.
- [ ] Role admin hoặc access scope không mặc nhiên cho đọc/sửa mọi object, export hoặc thay owner.
- [ ] POST/PATCH dùng strict schema, field allowlist và atomic reject.
- [ ] List/search/filter/sort/aggregate/export/download không có đường rò rỉ field/tenant phụ.
- [ ] Service token được xử lý theo workload policy; OBO giữ nguồn gốc user và action scope.
- [ ] Cơ chế cache có tenant/principal/action/projection/version/expiry hoặc biện pháp tách biệt tương đương.
- [ ] Thu hồi token/membership/ACL có **hợp đồng độ mới** và điểm hiệu lực rõ, không hứa revoke tức thời khi không bảo đảm.
- [ ] Lỗi verifier, PIP, PDP, DB tạo **không PERMIT**, logging tối thiểu và monitoring.
- [ ] Audit có actor/client/tenant/resource/action, decision, policyVersion và execution outcome **khác nhau**.
- [ ] Không log Bearer/DPoP token, secret, PII hoặc raw ORM entity ngoài scope.
- [ ] Negative tests xác minh **response + DB + event/outbox + file/cache + audit**, không chỉ HTTP status.

## 30. Ghi nhớ

**API resource server là nơi bảo vệ và cưỡng chế quyền truy cập tài nguyên của API.** Authorization server phát hành token, nhưng resource server phải **xác minh token đúng issuer, audience, loại token, thời hạn, scope và ràng buộc sender** trước khi xác lập principal. Token hợp lệ **chưa đủ để `PERMIT` một request**: API còn phải kiểm **subject – action – resource – context**, RBAC/ABAC, tenant, owner/ACL, field và những điều kiện còn hiệu lực. PEP phía server phải thực thi trên **mọi đường vào**, dùng facts tin cậy từ PIP/PDP, truy vấn có tenant scope, projection đúng quyền và transaction/guard khi ghi. Gateway, mTLS, scope hay service account không tự thay business authorization. Khi kiểm thử, hãy cố ý thay **ID, tenant, method, token audience, scope, token type và context**; chỉ coi an toàn khi không có dữ liệu hoặc side effect trái quyền, kể cả qua worker, cache và audit.
