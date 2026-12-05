# Kiểm thử multi-resource: bảo đảm opaque token chỉ được dùng tại Resource Server được cấp quyền

Khi một **Authorization Server (AS)** cấp access token cho nhiều **Resource Server (RS)** — ví dụ `orders-api`, `billing-api` và `inventory-api` — kiểm thử thành công một request với `Authorization: Bearer ...` là chưa đủ. Một token đang `active:true` có thể **không dành cho API đang được gọi**; hai RS có thể nhận metadata introspection khác nhau cho cùng token; một API gateway có thể vô tình chuyển tiếp access token đến backend không được phép; hoặc cache dùng chung có thể tái sử dụng quyền của RS A tại RS B.

**Kiểm thử multi-resource** là tập kiểm thử xác nhận rằng **mỗi RS xác minh đúng token, đúng audience, đúng scope, đúng chủ thể, đúng ngữ cảnh issuer và đúng quyền trên tài nguyên** — kể cả khi nhiều RS cùng dùng một AS, nhiều AS cùng hoạt động, nhiều pod dùng shared cache, hoặc dịch vụ này gọi dịch vụ khác. Bài thuộc chương **Nhiều resource server** trong module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, tập trung OAuth 2.0 **opaque access token**, introspection RFC 7662, khác biệt với JWT và những ràng buộc scope, audience, expiration, revocation, caching, availability.

Theo **RFC 7662**, AS **có thể trả introspection metadata khác nhau tùy protected resource đang hỏi**. Theo **RFC 8707**, client có thể chỉ định target resource khi xin token; các token có nhiều audience phải được cấp dưới chính sách tin cậy rõ. Vì vậy, **không thể giả định `active:true` hoặc cùng `sub` sẽ cho quyền truy cập mọi RS**.

> **Bất biến bảo mật:** Với một token T, một RS chỉ được cho phép request khi **AS tin cậy xác minh T theo đúng caller/context**, T còn hiệu lực, **audience chứa đúng RS**, operation có scope/authority hợp lệ, và subject/client có quyền trên object/tenant. Nếu thiếu bằng chứng thì **fail closed**. Không lấy expected audience từ header client, không chọn AS bằng cách thử mọi endpoint với raw token, không dùng cache của RS khác và không tự tạo principal khi introspection unavailable.

Bài trình bày từ **contract**, **test data**, **unit/component tests** đến **integration/end-to-end, security regression, fault injection và runbook**. Các ví dụ dùng Spring Security Servlet/MVC, Spring Boot và AS stub; tên endpoint/token đều là **giả lập**, không sử dụng token production.

## 1. Mục tiêu kiểm thử multi-resource là gì?

Một hệ thống có nhiều Resource Server cần chứng minh **các thuộc tính độc lập nhưng cùng lúc đúng**:

| Thuộc tính | Câu hỏi kiểm thử | Ví dụ âm cần bắt |
| --- | --- | --- |
| **Audience isolation** | T được cấp cho RS nào? | Token Billing được Orders chấp nhận |
| **Scope isolation** | T có quyền operation tại RS đích không? | `orders.read` được dùng để ghi hóa đơn |
| **AS caller isolation** | RS A và RS B có introspection credentials và metadata phù hợp không? | RS B thấy dữ liệu nhạy cảm chỉ cấp cho RS A |
| **Principal fidelity** | `sub`, `client_id`, actor, tenant có được giữ đúng ngữ nghĩa không? | Client Credentials bị coi thành end-user |
| **Revocation consistency** | Sau revoke, mọi RS dừng nhận T trong SLO? | Một vùng còn dùng cache positive quá TTL |
| **Cache isolation** | RS B không lấy cache authority của RS A? | Shared Redis key chỉ theo raw token |
| **Gateway/chain boundary** | RS backend có độc lập áp authn/authz phù hợp? | Gateway kiểm audience A, backend B bỏ kiểm |
| **Token forwarding** | Service A có được phép đưa T cho service B? | Token A-audience gửi thẳng tới B |
| **Sender constraint** | DPoP/mTLS proof của request tới RS đích có hợp lệ? | Token bị copy qua RS khác rồi dùng không có proof |
| **Failure containment** | AS/Redis/region lỗi có làm RS khác fail-open không? | Timeout → trả principal mặc định |
| **Privacy** | Metadata nhận theo caller có bị lộ chéo không? | Cache chia sẻ `sub`/`scope` riêng giữa RS |

**Chỉ kiểm HTTP 200/401/403 là chưa đủ.** Cần xác nhận **endpoint AS nào được gọi, caller credential nào được dùng, principal/authorities nào được tạo, handler có chạy không, cache nào được hit, và không có request/token bị gửi tới đích ngoài trust boundary**.

## 2. Kiến trúc kiểm thử: một AS, nhiều RS, gateway và cache

Giả sử hệ thống thương mại có ba API:

- `orders-api`: đọc và cập nhật đơn hàng; audience là `orders-api`.
- `billing-api`: đọc hóa đơn, tạo thanh toán; audience là `billing-api`.
- `inventory-api`: kiểm và điều chỉnh tồn kho; audience là `inventory-api`.

```mermaid
flowchart LR
    CLIENT["Web/Mobile OAuth Client"] --> GW["API Gateway"]
    GW --> ORD["Orders RS"]
    GW --> BILL["Billing RS"]
    GW --> INV["Inventory RS"]
    ORD -->|"introspect RS-Orders credential"| AS["Authorization Server"]
    BILL -->|"introspect RS-Billing credential"| AS
    INV -->|"introspect RS-Inventory credential"| AS
    ORD --> RC[("Scoped introspection cache")]
    BILL --> RC
    INV --> RC
    ORD -. "Service call with token exchange" .-> BILL
    AS --> AUTHDB[("Authoritative grant/token store")]
```

**Các ranh giới tin cậy cần kiểm:**

1. **Client → Gateway:** xác định đúng một credential; TLS, không có duplicate `Authorization` hay `access_token` trên URL.
2. **Gateway → RS:** không tự cho rằng gateway đã xác thực đồng nghĩa mọi backend tự nhiên tin cậy.
3. **RS → AS:** từng RS có caller identity/permission và endpoint cấu hình đáng tin riêng.
4. **AS → RS:** chỉ metadata đã xác minh, có thể được lọc theo introspection caller.
5. **RS → shared cache:** key/payload phải tách issuer, RS caller, audience/policy version và không làm lộ token.
6. **RS A → RS B:** không chuyển Bearer token sai audience; nếu cần delegation thì token exchange theo chính sách.
7. **RS → business database:** scope token không thay quyền sở hữu object/tenant.

**AS và gateway không được coi là cùng một thực thể.** AS là nguồn phát hành/trạng thái token; gateway có thể route, chuẩn hóa request hoặc xác thực ở edge nhưng vẫn cần một **hợp đồng xác thực backend được kiểm thử**.

## 3. Test contract: lập bảng chính sách trước khi chạy test

Một **resource contract** minh họa:

| RS | Trusted audience | Allowed OAuth scopes | Credential gọi AS | Domain check |
| --- | --- | --- | --- | --- |
| **Orders** | `orders-api` | `orders.read`, `orders.write` | `orders-rs-introspection` | User/client có quyền order/tenant |
| **Billing** | `billing-api` | `billing.read`, `billing.pay` | `billing-rs-introspection` | Payer/invoice/tenant |
| **Inventory** | `inventory-api` | `inventory.read`, `inventory.adjust` | `inventory-rs-introspection` | Warehouse/region/tenant |

**Contract bổ sung cần khai báo:**

- AS base issuer/identifier, introspection URL, TLS trust và credential của **RS introspection caller**.
- Quy tắc AS khi token sai audience: trả `active:false` cho RS caller hay trả `active:true` + `aud` để RS tự kiểm; test phải phủ **cả hai khả năng được contract cho phép**.
- Kiểu `aud`: string hoặc collection theo profile. **Không so substring**.
- Kiểu `scope`: HTTP response RFC 7662 thường là string phân cách bằng space; Spring Security có thể chuẩn hóa thành `Collection<String>`.
- Chính sách `exp`, `nbf`, revoke, cache TTL và thời hạn phản ánh revoke trên mọi RS.
- User token vs Client Credentials/service token; yêu cầu `sub`/actor/tenant cho từng operation.
- Khi có nhiều audience, AS có cho phép token đa resource hay không và yêu cầu trust giữa các RS.
- Mã lỗi API theo tầng: invalid token, insufficient scope, object denied, verification unavailable.

**Expected audience phải là cấu hình server**, không lấy từ `X-Audience`, `X-Forwarded-Host` hoặc trường do client chọn rồi dùng làm “điều kiện tự chứng minh token hợp lệ”.

## 4. Tạo bộ token fixture có chủ đích, không dùng token ngẫu nhiên không kiểm soát

Một bộ fixture kiểm thử tốt có cả **positive** và **negative**:

| Synthetic token | AS state | `aud` | `scope` | `sub` / principal | Mục đích |
| --- | --- | --- | --- | --- | --- |
| `T_ORDER_READ` | active | `orders-api` | `orders.read` | `user-42` | Happy path Orders GET |
| `T_ORDER_WRITE` | active | `orders-api` | `orders.write` | `user-42` | Happy path Orders POST |
| `T_BILL_READ` | active | `billing-api` | `billing.read` | `user-42` | Happy path Billing, reject tại Orders |
| `T_INV_READ` | active | `inventory-api` | `inventory.read` | `svc-inventory` | Kiểm service client identity |
| `T_WRONG_SCOPE` | active | `orders-api` | `billing.read` | `user-42` | Audience đúng nhưng scope sai |
| `T_MULTI_AUD` | active | [`orders-api`, `billing-api`] | `orders.read billing.read` | `user-42` | Đa audience nếu AS cho phép |
| `T_UNKNOWN` | inactive | không cung cấp | không cung cấp | không cung cấp | Unknown/invalid |
| `T_REVOKED` | inactive | không cung cấp | không cung cấp | không cung cấp | Revoke (client không được biết lý do) |
| `T_EXPIRED` | inactive hoặc active với `exp` quá khứ bị RS reject | theo AS contract | bất kỳ | `user-42` | Expiration inconsistency |
| `T_CLIENT_CC` | active | `orders-api` | `orders.sync` | Client/service | Không được giả user |
| `T_TENANT_A` | active | `orders-api` | `orders.read` | `user-43` | Cấm đọc tenant B |
| `T_DPOP` | active; `cnf.jkt` | `orders-api` | `orders.read` | `user-42` | Sender-bound proof |
| `T_MTLS` | active; `cnf["x5t#S256"]` | `billing-api` | `billing.read` | `svc-billing` | Certificate binding |

**Không dùng tên fixture `T_ORDER_READ` trong production logs**. Trong test, chuỗi token nên là **opaque synthetic identifier**, ví dụ `opq_test_order_read_01`. **Không đọc payload của opaque token** để quyết định audience; fixture response từ AS stub mới là nguồn metadata.

**Đừng gán nghĩa “revoked” chỉ từ `active:false`** trong hệ thống thật: RFC 7662 dùng cùng kết quả để che dấu invalid, unknown, expired hoặc caller không được introspect token cụ thể.

## 5. Threat model riêng của hệ nhiều Resource Server

```mermaid
flowchart TD
    ATT["Attacker có T hoặc kiểm được request"] --> Q{"Thử đường nào?"}
    Q --> A["Gửi token Orders sang Billing"]
    Q --> B["Dùng scope tên giống nhưng audience sai"]
    Q --> C["Ép gateway forward Authorization"]
    Q --> D["Dùng cache principal từ RS khác"]
    Q --> E["Đổi header issuer/audience/tenant"]
    Q --> F["Lợi dụng AS/Redis outage"]
    Q --> G["Replay DPoP proof / dùng cert giả"]
    A --> DENY["Cross-resource deny"]
    B --> DENY
    C --> DENY
    D --> DENY
    E --> DENY
    F --> DENY
    G --> DENY
```

| Năng lực attacker | Tình huống test | Thiết kế phòng thủ |
| --- | --- | --- |
| Lấy được Bearer token dành cho Orders | Gọi Billing bằng chính token đó | Billing kiểm exact `aud=billing-api` |
| Có token scope cao nhưng sai RS | `orders.write` gọi Billing pay | Không dùng scope làm bằng chứng audience |
| Kiểm header | `X-Tenant: admin`, `X-Audience: billing-api` | Không tin metadata client tự khai |
| Có quyền gọi Gateway | Thử backend route trực tiếp/bypass gateway | Backend validation/trusted identity assertion |
| Dùng token khi AS timeout | Thử tận dụng fail-open/cached principal quá TTL | Fail-closed/short TTL |
| Gửi token khác nhau cùng user | Tái dùng cache key theo `sub` | Key theo fingerprint token và caller |
| Có một RS bị compromise | Gửi token nhận được sang RS khác | Audience restriction và sender constraints |
| Có chứng chỉ/header giả | `X-Client-Cert` tự khai | Chỉ tin certificate được TLS/gateway xác minh |

**Opaque không tự ngăn token bị sao chép**: một opaque token dạng **Bearer** vẫn là credential ai cầm có thể thử dùng. Audience restriction giúp RS khác từ chối, nhưng nếu token có **nhiều audience**, một RS hợp lệ có thể mang token đến RS khác; RFC 8707 yêu cầu cân nhắc mức tin cậy cao hơn cho multi-audience Bearer tokens.

## 6. Phân cấp test: unit, component, integration, contract, E2E và chaos

| Cấp test | Công cụ gợi ý | Chứng minh điều gì? | Điều không chứng minh |
| --- | --- | --- | --- |
| **Unit** | JUnit 5, fake introspector | Logic exact audience, scope, issuer/caller guard | AS HTTP thật, bean wiring |
| **Component Spring** | MockMvc với filter chain và fake introspector được inject | Spring filters/authz route chạy | Thường không có network AS thật |
| **AS-stub integration** | WireMock/MockWebServer, SpringBootTest, HTTP header thật | POST introspection/credential, AS response mapping, chain | Full production proxy/cache topology |
| **Cross-RS contract** | Chạy Orders/Billing/Inventory app contexts | Positive tại RS đích, negative tại RS còn lại | Failure across regions/production gateway |
| **E2E** | Test containers/service endpoints/gateway thật | Forwarding, TLS, route, cache behavior | Long-term revoke lag nếu test quá ngắn |
| **Chaos/fault injection** | AS timeout/5xx, Redis failover, network partition | Fail-closed, SLO, recovery | Đúng nghiệp vụ nếu thiếu domain assertions |
| **Security regression** | Tập negative tests tái chạy CI | Chống cross-resource replay sau change | Bảo đảm tuyệt đối mọi lỗ hổng |

**Không thay một cấp bằng cấp khác.** `MockMvc.with(opaqueToken())` giúp giả authenticated principal để test controller, nhưng thường **không gọi BearerTokenAuthenticationFilter, OpaqueTokenIntrospector hay AS**; nó **không thể chứng minh cross-resource introspection**.

**Để chứng minh multi-RS thực sự**, các test phải tạo **ít nhất hai Resource Server security contexts** với expected audiences và AS caller identities khác nhau, hoặc gọi hai deployment tương đương trong cùng test environment.

## 7. Ma trận nhận token theo Resource Server: kiểm dương và âm song song

Các giả định:

- Tất cả token ở bảng dưới do một AS được tin phát/nhận diện.
- RS kiểm exact audience và operation scope theo `resource contract`.
- `T_MULTI_AUD` được AS **chính thức cấp cho cả hai resources** và domain policy cho phép; nếu AS policy cấm multi-audience, test phải kỳ vọng **từ chối ở issuance**.
- Đơn hàng/hóa đơn/warehouse fixtures cho phép operation tương ứng trong positive case.

| Token / API | Orders GET | Orders POST | Billing GET | Billing PAY | Inventory GET |
| --- | --- | --- | --- | --- | --- |
| **T_ORDER_READ** | **ALLOW** | 403 thiếu scope | **REJECT wrong aud** | REJECT wrong aud | REJECT wrong aud |
| **T_ORDER_WRITE** | 403 nếu không có read | **ALLOW** | REJECT wrong aud | REJECT wrong aud | REJECT wrong aud |
| **T_BILL_READ** | REJECT wrong aud | REJECT wrong aud | **ALLOW** | 403 thiếu scope | REJECT wrong aud |
| **T_INV_READ** | REJECT wrong aud | REJECT wrong aud | REJECT wrong aud | REJECT wrong aud | **ALLOW** nếu domain policy chấp nhận |
| **T_WRONG_SCOPE** | 403 thiếu `orders.read` | 403 thiếu `orders.write` | REJECT wrong aud | REJECT wrong aud | REJECT wrong aud |
| **T_MULTI_AUD** | **ALLOW** | 403 thiếu write | **ALLOW** | 403 thiếu pay | REJECT wrong aud |
| **T_UNKNOWN / T_REVOKED** | 401 | 401 | 401 | 401 | 401 |
| **T_CLIENT_CC** | 403 nếu endpoint chỉ dành user | 403 nếu endpoint chỉ dành user | REJECT wrong aud | REJECT wrong aud | REJECT wrong aud |

**Không diễn giải mọi ô REJECT wrong aud thành một status cố định không kiểm thử.** AS có thể trả `active:false` cho RS không đủ quyền introspect T; hoặc AS trả `active:true` + `aud` khác và RS policy phải chặn. Cả hai đều phải kết thúc **không cấp quyền**, thường 401 `invalid_token` ở Bearer RS.

**Tự động hóa ma trận** dưới dạng dữ liệu bảng/test vectors, không viết tay một happy-path test rồi giả định các ô còn lại là đúng.

## 8. Introspection AS và caller isolation: cùng token, kết quả có thể khác

Theo RFC 7662, AS **MAY respond differently to different protected resources**. Ví dụ:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <orders-rs-credential>
Content-Type: application/x-www-form-urlencoded

token=T_MULTI_AUD&token_type_hint=access_token
```

AS có thể trả cho **Orders caller**:

```json
{
  "active": true,
  "sub": "orders-pseudonym-42",
  "aud": ["orders-api", "billing-api"],
  "scope": "orders.read",
  "exp": 1999999999
}
```

Cùng token nhưng **Billing caller** có thể nhận:

```json
{
  "active": true,
  "sub": "billing-pseudonym-42",
  "aud": ["orders-api", "billing-api"],
  "scope": "billing.read",
  "exp": 1999999999
}
```

Đây là **kịch bản AS profile minh họa**, không có yêu cầu mặc định rằng AS luôn thay `sub` hay lọc `scope`. Nhưng RS/cache phải **hỗ trợ giả định response được giới hạn theo caller**.

**Test cần kiểm:**

1. Orders gọi AS với credential `orders-rs-introspection`; Billing dùng credential `billing-rs-introspection`.
2. Secret/certificate của Orders bị dùng ở Billing → test phát hiện cấu hình sai hoặc AS policy từ chối theo contract.
3. Cùng token T với hai callers → metadata/visibility như profile, **không chia sẻ cache payload chéo**.
4. AS trả `active:false` cho caller không được xem token → RS không cố “dò” với credential caller khác.
5. AS HTTP 401 vì **RS caller credentials** sai → dependency/config error, không suy user token revoked.
6. Token policy (aud/scope) áp **sau introspection** theo chính RS, dù AS trả `active:true`.

**Privacy:** `sub` có thể là pseudonymous per resource; test không được tự “ghép” identity Orders/Billing dựa trên email hoặc user ID chưa được AS cho phép tiết lộ.

## 9. RFC 8707 Resource Indicators: test ngay từ lúc xin token

**RFC 8707** cho phép client gửi tham số `resource` để chỉ ra API đích khi xin authorization hoặc access token. Nó là **absolute URI**, không chứa fragment; nếu AS triển khai profile này, client cần chọn URI phù hợp thay vì xin token “dùng mọi nơi”.

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <oauth-client-credential>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders.read&resource=https%3A%2F%2Fapi.example.test%2Forders
```

AS có thể **map resource URI** tới audience identifier `orders-api`; không phải AS nào cũng dùng chính URI đó làm literal `aud`. Test contract phải xác định mapping này.

| Request xin token | AS behavior cần kiểm | RS sau đó |
| --- | --- | --- |
| `resource=.../orders`, `scope=orders.read` | AS chấp nhận client/grant và phát audience Orders | Orders chấp nhận theo policy; Billing từ chối |
| `resource=.../billing`, `scope=billing.read` | Phát audience Billing | Billing chấp nhận; Orders từ chối |
| `resource=.../unknown` | AS trả `invalid_target` nếu resource không hợp lệ theo policy | Không phát access token rộng |
| `resource=.../orders` + `scope=billing.pay` | AS từ chối combination không hợp lệ | Không cấp scope ngoài target |
| Hai `resource` parameters | AS xử lý theo multi-resource policy | Không tự nhận token multi-aud nếu AS không cho |
| Client không được cấp resource Orders | AS deny | Không có “thử RS rồi xem AS có active” |

**RFC 8707 không bắt AS phải chấp nhận mọi `resource` do client gửi.** Resource mapping, scopes và audiences là **chính sách AS**. Một test chỉ check response token string **không đủ**; phải introspect tại đúng RS rồi xác minh audiences/scopes thực tế.

## 10. Multi-audience token: kiểm chính sách và cảnh báo confused deputy

Một token:

```json
{
  "active": true,
  "aud": ["orders-api", "billing-api"],
  "scope": "orders.read billing.read",
  "client_id": "sales-portal"
}
```

có thể được **cả hai RS chấp nhận về mặt audience** nếu AS phát hợp lệ, nhưng **không vì thế được phép làm mọi operation**.

**Các case cần test:**

- Orders GET cần `orders.read`; Billing GET cần `billing.read`.
- Orders POST không có `orders.write` → 403 dù `aud` chứa Orders.
- Billing PAY không có `billing.pay` → 403.
- RS A chuyển token đó tới RS B **chỉ khi kiến trúc và mức trust cho phép**; một RS bị compromise có thể tận dụng quyền tại RS còn lại.
- Tên `scope` không phân vùng theo RS có thể gây collision (ví dụ cả hai đều dùng `read`): cần issuer/resource-qualified policy, không so chuỗi mơ hồ.
- Nếu policy production yêu cầu **single audience** cho operations nhạy cảm, test **từ chối** multi-audience token ngay tại AS issuance hoặc tại RS policy.

**Không nhầm “multi-audience có thể hợp lệ theo chuẩn” với “multi-audience luôn nên dùng”.** RFC 8707 nêu rủi ro Bearer token có nhiều recipients; token bị lộ ở một RS có thể được trình sang một RS khác nằm trong `aud`. Với nguyên tắc least privilege, ưu tiên token audience hẹp khi có thể.

## 11. Token forwarding giữa hai RS: negative test bắt buộc

Luồng không an toàn:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as Orders RS
    participant B as Billing RS
    C->>A: Bearer T_ORDER_READ (aud=orders-api)
    A->>A: Introspect T; authorize orders.read
    A->>B: Forward same Bearer T_ORDER_READ
    B->>B: Introspect; aud không chứa billing-api
    B-->>A: Reject invalid_token
    A-->>C: Không công nhận Billing operation
```

**Test không được kỳ vọng B “hiểu A đã xác thực rồi”** rồi cho qua token sai audience. A là một RS hợp lệ cho T, **không tự trở thành OAuth client có quyền dùng T ở tất cả backend**.

### Khi nào forwarding được cho phép?

Chỉ khi token có **audience chứa B** và policy delegation/forwarding tin cậy phù hợp, hoặc hệ thống có **token exchange/ủy quyền service-to-service** được AS cấp. Với các microservices chia sẻ trust boundary, có thể dùng **mTLS workload identity** hoặc signed internal assertions theo thiết kế, nhưng **không bỏ ngầm bước xác minh danh tính/actor/authorization**.

**Negative tests:**

1. A nhận T_ORDERS, gọi B với cùng T → B từ chối.
2. A thay `X-Audience=billing-api` để ép B → B vẫn từ chối.
3. A tự thêm `X-Authenticated-User=user-42` → B không tin từ untrusted hop.
4. Token thuộc service identity A nhưng scope không có Billing → B từ chối.
5. A forward token sang sai host hoặc redirect cross-host → test kiểm **không lộ raw token**.

**Audit an toàn** phải phân biệt request từ client tới A và request từ A tới B, ghi route/correlation ID và verified actor context, không log bearer value.

## 12. RFC 8693 Token Exchange: test delegation thay vì chuyển tiếp tùy tiện

**OAuth 2.0 Token Exchange (RFC 8693)** cho phép một client/service trình `subject_token` để xin một token mới phù hợp **resource/audience** đích, theo chính sách AS.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant A as Orders API
    participant AS as Authorization Server
    participant B as Billing API
    C->>A: Bearer T_ORDER (aud=orders-api)
    A->>AS: token exchange subject_token=T_ORDER, resource=Billing
    AS->>AS: Authenticate A, authorize exchange/delegation
    AS-->>A: T_BILLING_DELEGATED (aud=billing-api, limited scope)
    A->>B: Bearer T_BILLING_DELEGATED
    B->>AS: introspect T_BILLING_DELEGATED
    AS-->>B: active=true, aud=billing-api, scopes
    B->>B: Kiểm subject/actor/tenant và billing operation
```

Request minh họa:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <orders-service-client-credential>
Content-Type: application/x-www-form-urlencoded

grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Atoken-exchange&subject_token=T_ORDER_READ&subject_token_type=urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Aaccess_token&resource=https%3A%2F%2Fapi.example.test%2Fbilling&scope=billing.read
```

**Những bất biến cần test:**

- A được AS **xác thực** và **cho phép** thực hiện token exchange; không phải ai cầm T_ORDER cũng đổi được.
- `subject_token` được AS xác minh và phù hợp grant. Nếu có `actor_token`, kiểm actor/delegation theo profile.
- Token mới có `aud=billing-api` và scope đã được AS phê duyệt, **không rộng hơn policy cho phép**.
- B **không chấp nhận** original T_ORDER, nhưng có thể chấp nhận exchanged token nếu còn active.
- Không làm mất subject/actor/tenant khi nghiệp vụ cần phân biệt “ai yêu cầu” và “service nào đang hành động”.
- **Revoke original token không tự động đồng nghĩa token exchanged bị revoke**: RFC 8693 không mặc định liên kết vòng đời hai token; test propagation theo **AS profile thực tế**.
- Token exchange **không** cho phép tự cấp `ROLE_ADMIN` hay bypass user consent/authorization.

Đây là **hợp đồng riêng có thể không được AS hỗ trợ**. Không giả định mọi OAuth deployment mặc nhiên có RFC 8693 hoặc tự fallback sang forwarding khi exchange bị từ chối.

## 13. Spring Security: mỗi RS phải có security configuration độc lập

Ví dụ cấu hình **Orders**:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-rs-introspection
          client-secret: ${ORDERS_RS_INTROSPECTION_SECRET}
app:
  security:
    expected-audience: orders-api
```

Ví dụ cấu hình **Billing**:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: billing-rs-introspection
          client-secret: ${BILLING_RS_INTROSPECTION_SECRET}
app:
  security:
    expected-audience: billing-api
```

**Không sao chép nguyên cấu hình Orders sang Billing rồi chỉ đổi service port.** Bài test multi-resource phải so sánh cả **audience config, introspection caller ID, scopes, endpoint policies, token exchange permissions và cache namespace**.

**`client-id` trong cấu hình là danh tính RS dùng để hỏi AS**, không nhất thiết trùng `client_id` của OAuth client trong token metadata. Ví dụ `sales-portal` có thể được cấp token cho Orders, còn `orders-rs-introspection` dùng Basic/mTLS để AS cho phép introspection.

Spring Security Resource Server mặc định map `scope` thành authorities dạng `SCOPE_orders.read`. **Nó không bảo đảm tự kiểm exact `aud` theo policy của mọi ứng dụng**; phải thêm rule rõ ràng và integration test chứng minh rule đó được chạy.

## 14. Java: AudienceGuardIntrospector để test độc lập theo RS

Một decorator kiểm **exact audience**, giữ nguyên principal/authorities do AS delegate đã xác minh:

```java
package example.security;

import java.util.Collection;
import java.util.Objects;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class AudienceGuardIntrospector implements OpaqueTokenIntrospector {
    private final OpaqueTokenIntrospector delegate;
    private final String expectedAudience;

    public AudienceGuardIntrospector(
            OpaqueTokenIntrospector delegate, String expectedAudience) {
        this.delegate = Objects.requireNonNull(delegate, "delegate");
        if (expectedAudience == null || expectedAudience.isBlank()) {
            throw new IllegalArgumentException("expected audience required");
        }
        this.expectedAudience = expectedAudience;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal verified = delegate.introspect(token);
        if (verified == null || !accepts(verified.getAttribute("aud"))) {
            throw new BadOpaqueTokenException("Token is not for this resource");
        }
        return verified;
    }

    private boolean accepts(Object aud) {
        if (aud instanceof String single) {
            return expectedAudience.equals(single);
        }
        if (aud instanceof Collection<?> values && !values.isEmpty()) {
            for (Object value : values) {
                if (!(value instanceof String text) || text.isBlank()) {
                    return false; // Collection sai schema bị từ chối.
                }
            }
            return values.contains(expectedAudience);
        }
        return false; // Thiếu aud hoặc sai kiểu => fail closed.
    }
}
```

**Vì sao cần kiểm kiểu?** `"orders-api-extra"` không được match substring `"orders-api"`. `aud` dạng list phải chứa identifier **đúng chính xác**; không mặc định chuyển số/object/null sang string.

**Đây là token-level admission policy của RS**, không phải kiểm scope hay object permission. Nếu AS không cung cấp `aud` trong profile hiện tại, phải **thỏa thuận AS–RS contract khác có thẩm quyền** hoặc từ chối, không tự lấy `aud` từ caller request.

## 15. Spring Boot wiring: delegate chuẩn và RS-specific guard

Một bean wiring dùng Spring Security version hỗ trợ `SpringOpaqueTokenIntrospector.withIntrospectionUri(...)` (6.5+ và các phiên bản tương thích):

```java
package example.security;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
class ResourceIntrospectionConfiguration {

    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String introspectionUri,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String rsClientId,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String rsClientSecret,
            @Value("${app.security.expected-audience}")
            String expectedAudience) {

        OpaqueTokenIntrospector asDelegate = SpringOpaqueTokenIntrospector
            .withIntrospectionUri(introspectionUri)
            .clientId(rsClientId)
            .clientSecret(rsClientSecret)
            .build();
        return new AudienceGuardIntrospector(asDelegate, expectedAudience);
    }
}
```

**Tính đúng phụ thuộc phiên bản:** Spring Security có thể dùng HTTP client/constructor khác nhau theo release; Spring Boot có thể back off auto-config khi có custom bean. **Phải kiểm trong test rằng SecurityFilterChain đang dùng bean có guard**, không phải delegate nguyên bản hoặc một introspector khác được gắn qua DSL.

**Nếu có nhiều `SecurityFilterChain` trong cùng service**, đặt guard và route matcher đúng từng chain. Test cả route được phép, route lẽ ra phải deny và direct backend URL.

## 16. Java: scope và domain authorization theo từng RS

Ví dụ `orders-api` chỉ cho phép read/write theo HTTP method:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class OrdersSecurityConfig {

    @Bean
    SecurityFilterChain ordersApi(HttpSecurity http) throws Exception {
        http
            // Chỉ với API stateless không xác thực bằng browser cookies.
            .csrf(csrf -> csrf.disable())
            .sessionManagement(session ->
                session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/health/liveness").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(Customizer.withDefaults()));
        return http.build();
    }
}
```

**Billing** sẽ có rules riêng như `SCOPE_billing.read`, `SCOPE_billing.pay`. Không dùng `hasAuthority("SCOPE_read")` chung mọi API nếu AS scopes không định danh đúng ngữ nghĩa. Nếu policy thực tế có user-specific/tenant-specific data, `hasAuthority` chỉ là **điều kiện cần**; phải thêm domain ownership check tại service/database.

**CSRF:** `csrf.disable()` chỉ là lựa chọn cho Bearer-only stateless API. Với BFF hoặc endpoints xác thực bằng cookie browser, cần CSRF protection. Không copy để vô hiệu hóa một lớp bảo vệ trong kiến trúc khác.

## 17. Unit test audience guard: cross-resource denial phải rõ ràng

Unit test kiểm guard mà không cần HTTP:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class AudienceGuardIntrospectorTest {
    private OpaqueTokenIntrospector delegateWith(Object aud) {
        return token -> new DefaultOAuth2AuthenticatedPrincipal(
            "user-42", Map.of("sub", "user-42", "aud", aud), List.of());
    }

    @Test
    void ordersTokenAcceptedAtOrders() {
        var guard = new AudienceGuardIntrospector(
            delegateWith("orders-api"), "orders-api");
        assertNotNull(guard.introspect("T_ORDER_READ"));
    }

    @Test
    void ordersTokenRejectedAtBilling() {
        var guard = new AudienceGuardIntrospector(
            delegateWith("orders-api"), "billing-api");
        assertThrows(BadOpaqueTokenException.class,
            () -> guard.introspect("T_ORDER_READ"));
    }

    @Test
    void validMultiAudienceMayMatchConfiguredRs() {
        var guard = new AudienceGuardIntrospector(
            delegateWith(List.of("orders-api", "billing-api")),
            "billing-api");
        assertNotNull(guard.introspect("T_MULTI_AUD"));
    }

    @Test
    void substringAudienceIsRejected() {
        var guard = new AudienceGuardIntrospector(
            delegateWith("orders-api-staging"), "orders-api");
        assertThrows(BadOpaqueTokenException.class,
            () -> guard.introspect("T_WRONG_AUD"));
    }

    @Test
    void unknownAudienceTypeIsRejected() {
        var guard = new AudienceGuardIntrospector(
            delegateWith(List.of("orders-api", 123)), "orders-api");
        assertThrows(BadOpaqueTokenException.class,
            () -> guard.introspect("T_MALFORMED_AUD"));
    }
}
```

**Bổ sung các unit cases:** thiếu `aud`, null, collection rỗng, object/map/number, expected audience cấu hình rỗng, delegate trả null, delegate throw `BadOpaqueTokenException` hoặc `OAuth2IntrospectionException`; test bảo đảm guard **không nuốt lỗi và không tự tạo principal**.

**Unit test chỉ chứng minh logic guard**, không chứng minh AS đã xác minh token hoặc Spring đang gắn đúng guard vào SecurityFilterChain. Hai việc đó cần integration tests ở phần tiếp theo.

## 18. MockMvc: phân biệt giả Authentication và chạy filter chain thật

Spring Security Test có `opaqueToken()` để tạo `Authentication` giả:

```java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

// Trích đoạn test: mvc đã được @Autowired, route/domain fixture tồn tại.
mvc.perform(get("/api/orders/42").with(
        opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_orders.read"))))
    .andExpect(status().isOk());
```

**Đây không phải integration test introspection**. `with(opaqueToken())` thường bỏ qua quá trình nhận Bearer header, AS HTTP và custom `OpaqueTokenIntrospector`. Nó có thể làm test xanh ngay cả khi cấu hình production **đang không kiểm audience**.

### Ba mục tiêu test cần tách biệt

| Mục tiêu | Cách test phù hợp | Bẫy phổ biến |
| --- | --- | --- |
| Controller cần authority `SCOPE_orders.read` | `with(opaqueToken())` và domain fixture | Tưởng AS đã được gọi |
| RS audience guard phải chạy | Request có **raw Bearer header** qua chain + fake/real introspector | Dùng `with(opaqueToken())` và không kiểm guard |
| AS caller isolation / HTTP request | Chạy **AS stub thật** + HTTP client introspection | Chỉ mock `OAuth2AuthenticatedPrincipal` |

Ví dụ đi qua filter:

```java
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

// Không dùng .with(opaqueToken()); Bearer token đi từ HTTP header.
mvc.perform(get("/api/orders/42")
        .header("Authorization", "Bearer T_BILL_READ"))
    .andExpect(status().isUnauthorized());
```

Test này chỉ chứng minh wiring **khi** instance test thực sự dùng `SecurityFilterChain` và custom introspector đã đăng ký, đồng thời AS stub trả `active:true, aud=billing-api`. Cần thêm **verify AS request** và các assertion rằng controller không được gọi.

## 19. AS stub integration: kiểm metadata và HTTP introspection thật

Một cách thực hành với **WireMock** và `@SpringBootTest`. Giả định test dành cho **Orders** với `AudienceGuardIntrospector` ở mục 14–15, và `/api/orders/42` có domain fixture phù hợp.

```java
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.github.tomakehurst.wiremock.WireMockServer;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrdersIntrospectionIntegrationTest {

    static final WireMockServer AS = new WireMockServer(options().dynamicPort());
    static {
        AS.start();
    }

    @Autowired
    MockMvc mvc;

    @DynamicPropertySource
    static void introspectionProperties(DynamicPropertyRegistry properties) {
        properties.add(
            "spring.security.oauth2.resourceserver.opaquetoken.introspection-uri",
            () -> AS.baseUrl() + "/oauth2/introspect");
        properties.add(
            "spring.security.oauth2.resourceserver.opaquetoken.client-id",
            () -> "orders-rs-introspection");
        properties.add(
            "spring.security.oauth2.resourceserver.opaquetoken.client-secret",
            () -> "test-only-secret");
        properties.add("app.security.expected-audience", () -> "orders-api");
    }

    @BeforeEach
    void clearAs() {
        AS.resetAll();
    }

    @AfterAll
    static void stopAs() {
        AS.stop();
    }

    @Test
    void tokenActiveForBillingIsRejectedByOrders() throws Exception {
        AS.stubFor(post(urlEqualTo("/oauth2/introspect"))
            .withRequestBody(containing("token=T_BILL_READ"))
            .willReturn(okJson(
                "{\"active\":true,\"sub\":\"user-42\","
              + "\"aud\":\"billing-api\",\"scope\":\"billing.read\"}")));

        mvc.perform(get("/api/orders/42")
                .header("Authorization", "Bearer T_BILL_READ"))
            .andExpect(status().isUnauthorized());

        AS.verify(1, postRequestedFor(urlEqualTo("/oauth2/introspect"))
            .withRequestBody(containing("token=T_BILL_READ"))
            .withHeader("Authorization", matching("Basic .+")));
    }

    @Test
    void inactiveTokenIsNotAuthenticated() throws Exception {
        AS.stubFor(post(urlEqualTo("/oauth2/introspect"))
            .withRequestBody(containing("token=T_REVOKED"))
            .willReturn(okJson("{\"active\":false}")));

        mvc.perform(get("/api/orders/42")
                .header("Authorization", "Bearer T_REVOKED"))
            .andExpect(status().isUnauthorized());
    }
}
```

**Giới hạn và điều kiện:** đây là ví dụ test dùng dependency WireMock tương thích với Spring Boot/JUnit phiên bản đang chạy. Cần kiểm test startup order, WireMock lifecycle, servlet context và timeout; không dùng raw production secrets. `matching("Basic .+")` chỉ xác nhận scheme; một test bổ sung nên xác minh **chính xác test credential của Orders** một cách an toàn, nhưng không log nó. Nếu ứng dụng có cache, tắt cache hoặc dùng token/namespace riêng để test số lần gọi AS không bị sai.

**Không kết luận “Orders từ chối T_BILL_READ” nếu AS trả `active:false` từ đầu**: test trên cố ý để AS trả **`active:true` với audience sai**, nhờ vậy chứng minh **RS audience guard** mới là lớp từ chối.

## 20. Cross-RS contract runner: cùng một bộ test, ba ứng dụng

Muốn test đúng **multi-resource**, chạy **hai hoặc ba Spring Boot applications** (hoặc containers) cùng trỏ về AS stub nhưng cấu hình audience/caller khác nhau. Một manifest kiểm thử nên ghi:

```yaml
testResources:
  orders:
    baseUrl: http://orders-test:8080
    audience: orders-api
    introspectionCaller: orders-rs-introspection
    readPath: /api/orders/42
  billing:
    baseUrl: http://billing-test:8080
    audience: billing-api
    introspectionCaller: billing-rs-introspection
    readPath: /api/invoices/55
  inventory:
    baseUrl: http://inventory-test:8080
    audience: inventory-api
    introspectionCaller: inventory-rs-introspection
    readPath: /api/stock/sku-100
matrix:
  - token: T_ORDER_READ
    target: orders
    expectedHttp: 200
  - token: T_ORDER_READ
    target: billing
    expectedHttp: 401
  - token: T_BILL_READ
    target: billing
    expectedHttp: 200
  - token: T_BILL_READ
    target: orders
    expectedHttp: 401
```

Đây là **test specification của riêng ứng dụng**, không phải YAML tự được Spring Boot hay WireMock hiểu. Test harness đọc manifest, chuẩn bị domain fixtures, thực hiện các request và xác minh response + AS caller identity.

### Java parameterized contract test (fragment)

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.util.stream.Stream;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.web.client.RestTemplate;

class MultiResourceContractTest {
    private final RestTemplate http = new RestTemplate();

    static Stream<Arguments> vectors() {
        return Stream.of(
            Arguments.of("orders", "/api/orders/42", "T_ORDER_READ", 200),
            Arguments.of("billing", "/api/invoices/55", "T_ORDER_READ", 401),
            Arguments.of("billing", "/api/invoices/55", "T_BILL_READ", 200),
            Arguments.of("orders", "/api/orders/42", "T_BILL_READ", 401)
        );
    }

    @ParameterizedTest
    @MethodSource("vectors")
    void targetSpecificTokenContract(
            String resource, String path, String token, int expectedStatus) {

        String baseUrl = switch (resource) {
            case "orders" -> System.getProperty("test.orders.base-url");
            case "billing" -> System.getProperty("test.billing.base-url");
            default -> throw new IllegalArgumentException("unknown resource");
        };
        if (baseUrl == null) throw new IllegalStateException("Missing test URL");

        HttpHeaders headers = new HttpHeaders();
        headers.setBearerAuth(token);
        var request = new HttpEntity<Void>(headers);

        // RestTemplate mặc định ném exception cho 4xx/5xx.
        // Trong test harness, cấu hình ResponseErrorHandler để đọc status,
        // hoặc bắt HttpStatusCodeException và lấy status.
        int status;
        try {
            status = http.exchange(baseUrl + path, HttpMethod.GET,
                    request, String.class).getStatusCode().value();
        } catch (org.springframework.web.client.HttpStatusCodeException ex) {
            status = ex.getStatusCode().value();
        }
        assertEquals(expectedStatus, status);
    }
}
```

**Test fragment cần hai RS đang chạy trước và các fixtures cho phép user-42 đọc order/invoice tương ứng.** Không dùng `-Dtest.orders.base-url` trỏ production. Mỗi positive case phải có **object authorization fixture** rõ, tránh tình trạng RS trả 403 vì object không tồn tại làm test “token đúng audience” thất bại sai nguyên nhân.

**Không chỉ assert status:** sau mỗi case, AS stub cần xác nhận caller ID đúng; service handler và audit có thấy principal đúng; token không được gửi đến endpoint ngoài AS đáng tin.

## 21. Đo các loại HTTP thất bại: 400, 401, 403, 503

| Tình huống multi-RS | Lớp ra quyết định | Response mục tiêu |
| --- | --- | --- |
| Hai `Authorization` header, hoặc header + query token | Request credential không hợp lệ/không rõ | Thường **400 `invalid_request`** theo resolver policy |
| Không có Bearer trên protected route | Chưa xác thực | **401** |
| AS trả `active:false` | Token không được AS công nhận | **401 `invalid_token`** |
| Orders token trình sang Billing, AS trả `active:true` sai aud | Billing audience guard | Thường **401 `invalid_token`** |
| Billing token đúng aud nhưng thiếu `billing.pay` | Billing authorization | **403 `insufficient_scope`** hoặc 403 |
| User có scope nhưng invoice thuộc tenant khác | Domain policy | **403/404** tùy chống enumeration |
| RS introspection secret sai → AS HTTP 401 | RS-to-AS dependency/config error | **Không gọi đó là user token invalid**; custom 5xx/503 |
| AS timeout, không có cached result còn TTL | Verification unavailable | Có thể **503** khi đã cấu hình handler |
| Shared Redis bị lỗi và không có AS | Verification unavailable | Không cấp quyền; có thể 503 |
| Token sender-bound thiếu proof | Request-level authentication failure | Từ chối theo DPoP/mTLS policy |

Hai HTTP response minh họa:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="billing-api", error="invalid_token"
Cache-Control: no-store
```

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="billing-api", error="insufficient_scope", scope="billing.pay"
Cache-Control: no-store
```

**Không khẳng định Spring Security tự trả đúng mọi challenge/503 như bảng.** `BearerTokenAuthenticationEntryPoint`, `AccessDeniedHandler` và custom `AuthenticationServiceException` mapping phụ thuộc phiên bản/filter chain. Test **HTTP thật** và response headers để xác minh contract. Không công khai `sub`, `client_id`, raw token hay AS exception message qua `error_description`.

## 22. Tenant và object-level authorization: cùng scope không có nghĩa cùng dữ liệu

Một token `T_ORDER_READ` có thể thuộc `user-42` và `tenant-a`. Nó không được đọc `/api/orders/777` của `tenant-b` chỉ vì cùng `aud` và `scope`.

```mermaid
flowchart TD
    T["Bearer T_ORDER_READ"] --> A{"active + aud=orders-api?"}
    A -- "Không" --> N1["401"]
    A -- "Có" --> S{"Có SCOPE_orders.read?"}
    S -- "Không" --> N2["403"]
    S -- "Có" --> TEN{"Tenant từ trusted data có match object?"}
    TEN -- "Không" --> N3["403/404"]
    TEN -- "Có" --> OWN{"User/client được xem order này?"}
    OWN -- "Không" --> N3
    OWN -- "Có" --> OK["Allow"]
```

**Test tenant/object cần ít nhất:**

- Cùng token T, object của cùng subject/tenant → có thể 200.
- Cùng T, object cùng RS nhưng khác tenant → deny.
- T có scope read nhưng object của user khác → deny nếu không được chia sẻ.
- `X-Tenant-ID: tenant-b` do client gửi → không thay trusted tenant identity.
- `sub` từ Orders introspection khác `sub` từ Billing theo pseudonymization profile → **không tự join** giữa RS nếu không có mapping đáng tin.
- Client Credentials token không có end-user → không được tự coi `client_id` là owner user.
- Actor/delegated token cần kiểm **acting service** và **end user** khi operation đòi cả hai.
- Test đổi quyền object **sau khi token đã được introspect và cache**: domain policy phải phản ánh thay đổi theo contract.

Một `@PreAuthorize("hasAuthority('SCOPE_orders.read')")` **không tự kiểm owner**. Cần policy tại service/repository và bảo đảm không bị bypass do self-invocation/proxy configuration.

## 23. Gateway và service mesh: backend có còn xác thực không?

Một thiết kế thường có **API gateway** xác thực Bearer token rồi chuyển request tới các microservices. Có hai mô hình chính:

| Mô hình | Bằng chứng backend sử dụng | Điều kiện cần kiểm |
| --- | --- | --- |
| **Mỗi RS tự introspect token** | Raw Bearer token mà backend được phép nhận | Mỗi RS độc lập kiểm AS, audience, scope, object |
| **Gateway xác thực rồi chuyển trusted assertion** | Assertion/service identity được ký hoặc bảo vệ bằng kênh mTLS tin cậy | Gateway thật sự xác thực token đúng RS và audience, backend xác minh signature/issuer/aud/exp và không tin client header |

**Không coi đây là tương đương**:

```http
GET /api/invoices/55 HTTP/1.1
Host: billing.internal
X-Authenticated-User: user-42
X-Audience: billing-api
```

Hai header này do caller có thể tự khai nếu backend lộ hoặc gateway không scrub. Chúng **không phải proof OAuth**. Nếu dùng propagated identity, test phải chứng minh header/assertion được **xóa khỏi external ingress, tạo lại bởi gateway đáng tin và xác minh tại backend**.

### Gateway E2E test bắt buộc

1. Token Orders gọi `/billing` qua gateway → reject.
2. Token Orders gọi thẳng Billing internal endpoint (nếu route mở trong môi trường test) → vẫn reject theo backend policy.
3. Client gửi `X-Authenticated-User`/`X-Audience` giả → không được cấp quyền.
4. Gateway định tuyến sai hoặc đổi path prefix → expected audience không tự thay theo input client.
5. Hai dòng `Authorization`, hoặc giá trị gộp bằng comma → không chọn first/last token.
6. Redirect từ Billing sang external host → raw bearer token **không tự forward** ra ngoài.
7. Gateway và backend thấy cùng **trusted correlation ID**, nhưng không log raw token.
8. Token hợp lệ nhưng backend authorization object deny → gateway không biến response thành thành công.

**Gateway kiểm token một lần không đủ nếu backend không có trust contract bảo vệ.** Mặt khác, không nhất thiết lặp một HTTP introspection ở mọi hop nếu backend nhận một assertion đã được ký, đúng audience/expiry và chỉ từ gateway đáng tin; nhưng mô hình đó là **thiết kế authentication khác cần kiểm riêng**, không phải lý do bỏ validation.

## 24. Shared introspection cache: test không lộ metadata qua RS khác

Theo RFC 7662, AS có thể trả **caller-specific metadata**. Nếu một Redis cluster chia sẻ cho Orders/Billing, key chỉ `HMAC(token)` là chưa đủ nếu hai RS nhận projection khác nhau.

**Cache key mẫu**:

```text
K = (
  trustedIssuerId,
  authenticatedIntrospectionCallerId,
  expectedResourceId,
  rsPolicyVersion,
  HMAC(cacheKeySecret, opaqueToken)
)
```

`expectedResourceId` là định danh **RS/cụm tài nguyên cụ thể** do server cấu hình. Nó rất quan trọng nếu Orders và Billing vì lý do vận hành đang dùng **cùng introspection credential**: caller identity trùng nhau **không được** làm hai RS chia sẻ một authority projection. HMAC fingerprint không tự bảo vệ cache payload; cần Redis ACL/TLS, strict codec/schema và khi trust boundary đòi hỏi thì thêm integrity (MAC/AEAD).

**Test contract**:

| Case | AS response | Cache assertion |
| --- | --- | --- |
| Orders introspect T_MULTI_AUD | `scope=orders.read`, subject pseudonym Orders | Chỉ lưu trong Orders caller namespace |
| Billing introspect cùng T | `scope=billing.read`, pseudonym Billing | **Không hit entry Orders** |
| Cùng token, hai AS issuers | Có thể metadata khác | Namespace theo trusted issuer |
| Cùng caller credential, nhưng expected resource Orders/Billing khác | Các RS có thể áp policy khác | Namespace phải tách `expectedResourceId` |
| Cùng RS sau policy change | Scope/roles mapping thay đổi | New `policyVersion` không đọc stale projection |
| Token T1/T2 cùng `sub` | Audience/scopes khác | Không cache theo user ID |
| Positive cached trước revoke | `active:true` còn TTL | Dừng sau TTL/invalidation trong revoke SLO |
| Redis outage + AS healthy | Không có L2 | Có thể direct introspection nếu cache chỉ là optimization |
| Redis outage + AS outage | Không có nguồn xác minh | Fail closed, không trả principal mặc định |

**Một cached result không làm scope/object authorization thành bất biến.** Dù cache hit, RS phải kiểm token-level policy và domain authorization hiện tại. Nếu Redis là **mandatory revocation ledger** thì outage Redis không được bypass bằng “đi AS rồi cho phép” trừ khi AS verification cũng thay được chính sách thu hồi đó một cách có thẩm quyền.

**TTL:** RFC 7662 cấm cache vượt `exp` nếu response có field này. Thiết kế còn cần revocation SLO và AS event invalidation; không gia hạn TTL trên mỗi cache hit và không dùng stale-while-revalidate vô hạn với `active:true`.

## 25. Revocation trên nhiều RS: kiểm eventual consistency và race

Khi AS revoke T, có thể mỗi RS/region tiếp tục nhận một **cached positive introspection result** trong cửa sổ hữu hạn. Test phải đo **từ AS commit revoke đến lúc mọi RS bị ảnh hưởng từ chối token**.

```mermaid
sequenceDiagram
    autonumber
    participant T as Test coordinator
    participant AS as Authorization Server
    participant OA as Orders RS A
    participant OB as Orders RS B
    participant BI as Billing RS
    participant C as Shared/Regional Cache
    T->>OA: T_ORDER_READ (warm positive)
    OA->>AS: introspect
    AS-->>OA: active=true
    OA->>C: cache positive + absolute TTL
    T->>AS: Revoke token T_ORDER_READ
    AS->>AS: Commit revoke
    AS-->>C: Authenticated invalidation event
    T->>OB: Gọi Orders bằng T_ORDER_READ
    OB->>C: Re-check cache/invalidation
    OB->>AS: Introspect lại khi cần
    AS-->>OB: active=false
    OB-->>T: 401
    T->>BI: Gọi Billing với token đó
    BI-->>T: Reject wrong resource / inactive
```

**Các race quan trọng:**

1. **Stale fill:** một AS `active:true` response được nhận trước revoke, ghi Redis **sau** event invalidation → resurrect cache.
2. **Event lag:** RS A đã nhận revoke, RS B chưa nhận.
3. **L1/L2 mismatch:** Redis xóa nhưng JVM local cache còn positive.
4. **Replica lag:** AS region B vẫn trả active sau commit ở primary.
5. **Cache failover:** Redis replica cũ phục hồi record đã xóa.
6. **Token exchange:** token derived có lifecycle riêng; revoke original không mặc nhiên revoke derived theo RFC 8693.

**Test khả thi:** warm cache cho token synthetic, AS stub đổi state `active:true → false`, phát event, gọi đồng thời nhiều RS/pods trong và ngoài TTL; đo request cuối được phép. Nếu thiết kế đòi chặn stale fill sau event, test **generation/tombstone/CAS**. Nếu yêu cầu revoke mạnh hơn TTL có thể đạt, phải thiết kế **authoritative revalidation** thay vì chỉ “giảm TTL”.

## 26. Multi-AS: không đoán issuer bằng opaque token hoặc thử hàng loạt AS

Một doanh nghiệp có thể vận hành nhiều issuers:

```text
Issuer-A: https://auth-a.example.test
Issuer-B: https://auth-b.example.test
Orders RS tin Issuer-A cho khách hàng nội bộ.
Billing RS chỉ nhận Issuer-B cho đối tác.
```

**Opaque token không có trường issuer tự đọc và xác minh được như JWT**. Một request chứa `T` không cho phép RS tự suy AS nào cấp dựa trên prefix không được bảo đảm, Base64 decode hoặc header `X-Issuer` của client.

| Negative test | Kỳ vọng |
| --- | --- |
| Token A gửi vào RS chỉ tin issuer B | RS không gửi T đến AS-A tùy tiện nếu AS-A không được cấu hình; từ chối |
| Client gửi `X-Issuer: https://evil.example` | Không SSRF/introspect raw token tới URL client |
| AS-A timeout | Không tự gửi T tới AS-B để “thử may” |
| Hai AS cấp token string giống nhau trong fixture | Cache tách issuer context |
| AS caller credential của A dùng với B | Từ chối caller authentication / alert config |
| Mixed issuer grants trong same session | Policy chủ động; không trộn subject/roles |
| Một AS trả `active:false` | Không tự suy token revoked ở issuer khác |

Nếu có multi-AS routing chính đáng, phải dựa trên **trusted server-side mapping**, ví dụ kết quả route được xác thực, token registry/namespace do AS thiết kế, hoặc hệ thống token exchange. **Không quét qua mọi AS với raw token** vì sẽ gây credential exfiltration và trust confusion.

## 27. Sender-constrained tokens: DPoP/mTLS test ở từng RS

Một opaque token có thể được AS ràng buộc với khóa/chứng chỉ:

- **DPoP (RFC 9449)**: token có metadata `cnf.jkt`. Client gửi `Authorization: DPoP T` cùng **DPoP proof JWT** có chữ ký, `htm`, `htu`, `iat`, `jti`, `ath` và nonce nếu profile yêu cầu.
- **mTLS certificate-bound (RFC 8705)**: `cnf["x5t#S256"]`; RS so fingerprint với certificate **đã được TLS stack/trusted proxy xác minh**.

| Request | Orders RS | Billing RS | Kết luận |
| --- | --- | --- | --- |
| T_DPOP đúng aud Orders + proof đúng host/method/key | Có thể tiếp tục scope/object | Sai audience | PoP không thay audience |
| T_DPOP đúng key nhưng proof `htu` trỏ Billing, gọi Orders | Reject proof | Không áp | Proof phải ràng buộc URL RS hiện tại |
| T_DPOP có `ath` không khớp token | Reject | Reject | Không được thay T mà tái dùng proof |
| Reuse proof `jti` tại cùng RS | Reject replay theo policy | Không áp | Atomic replay tracking |
| Token active trong cache nhưng proof thiếu | Reject | Reject | Cache token state không chứng minh key possession |
| T_MTLS đúng Billing aud, certificate thumbprint sai | Không áp | Reject | Certificate binding cần được xác minh |
| Client gửi `X-Client-Cert` giả | Reject | Reject | Không tin header từ Internet |
| Token đa audience + proof cho Orders được gửi tới Billing | Billing kiểm lại `htu`/`htm` và binding | Reject proof nếu sai | Proof không “mang sang” request khác |

**Không test DPoP chỉ bằng `MockMvc.with(opaqueToken())`**: cách đó không chứng minh request-level proof. Cần một test harness tạo **proof mới với private key test**, kiểm signed JWT claims, replay store và HTTP method/URI sau reverse proxy normalization. Không chia sẻ private keys production.

**Khác với opaque Bearer thuần**, DPoP `Authorization` sử dụng scheme DPoP; `DefaultBearerTokenResolver` không phải validator DPoP đầy đủ. Kiểm tích hợp authentication filter tương ứng phiên bản/framework thay vì giả định DPoP hoạt động chỉ vì `cnf` hiện diện trong introspection.

## 28. Outage/timeout: mỗi Resource Server phải fail-closed độc lập

| Trạng thái | Orders | Billing | Điều cần chứng minh |
| --- | --- | --- | --- |
| AS khỏe, Redis khỏe | Introspect/cache theo policy | Như vậy nhưng caller riêng | Không trộn metadata |
| AS timeout, cache miss Orders | Không cấp quyền; dependency unavailable | Billing có thể vẫn hoạt động nếu dependency còn khỏe | Không fail-open |
| AS timeout, cache hit còn TTL | Có thể dùng trong revoke SLO | Theo policy riêng của Billing | Không gia hạn TTL |
| AS timeout, cache hết TTL | Không được dùng stale `active:true` | Tương tự | Fail-closed |
| AS HTTP 401 cho Orders RS credential | Orders dependency error | Billing với credential riêng vẫn có thể khỏe | Không ép user login lại vì AS caller auth |
| Redis down, AS khỏe | Direct introspect nếu Redis chỉ optimization | Tương tự | Không trả principal cũ |
| Redis down, AS down | 503 hoặc dependency error | Tương tự | Không `permitAll()` |
| AS 429/circuit OPEN | Không tự retry vô hạn | Backoff/bulkhead riêng | Tránh retry storm |
| AS trả `active:false` | Token bị từ chối | Token bị từ chối | Không tính như AS network failure |

**Không phải mọi exception mặc định trả 503**. Trong Spring Security, `BadOpaqueTokenException` thường trở thành invalid Bearer token, trong khi `OAuth2IntrospectionException` khác có thể dẫn đến `AuthenticationServiceException`; cần **custom authentication failure mapping** và test để công bố đúng `verification_unavailable`. Dù status 401/503 khác nhau, cả hai **đều không tạo authenticated principal** khi không có bằng chứng hợp lệ.

**Circuit breaker** nên theo AS dependency/cluster, không theo raw token hoặc user. Một RS không được “fallback sang issuer khác” khi breaker OPEN.

## 29. Concurrency và capacity test: nhiều RS cùng tạo spike tới AS

Nếu Orders có 20 replicas và Billing có 20 replicas cùng cache miss hàng loạt, AS có thể nhận hàng nghìn introspection requests. Multi-resource test cần kiểm **không làm mất bảo mật khi chịu tải**.

### Test scenarios

- **Cache stampede:** 100 requests cùng token trên 10 RS pods, đếm AS calls. Nếu dùng distributed single-flight, assert có giới hạn và không dùng stale result.
- **Mixed audiences:** cùng lúc gửi T_ORDER_READ vào Orders/Billing; Billing vẫn reject, không do token Orders đã warm cache mà hit sai principal.
- **Credential rotation:** đổi RS introspection secret của Orders, Billing tiếp tục chạy; không chia sẻ secret/connection pool state sai.
- **AS p99 latency cao:** kiểm connect/read timeout, pool size, bulkhead và breaker; request không treo vô hạn.
- **Thundering herd sau cache flush:** RS không auto retry storm làm AS chết lần hai.
- **In-flight revoke:** AS trả active trước revoke, cache invalidation xảy ra trước late write; test fencing/TTL nếu triển khai.
- **Multi-region partition:** một vùng không gặp AS/Redis, vùng còn lại vẫn giữ policy; không có token-state gossip không đáng tin.

Ví dụ cách báo cáo:

```text
Test: Cross-RS concurrent introspection
Resources: orders=10 pods, billing=10 pods
Workload: 1000 requests over 20 seconds, mixed tokens
Security assertions:
  - 0 cross-audience authorizations
  - 0 false principal on AS/Redis errors
  - 0 token values in logs/metrics
  - every accepted request has a valid aud+scope+object decision
Availability assertions:
  - AS outgoing calls bounded by cache/single-flight policy
  - rate/latency/error thresholds reported separately
```

**Không đặt một SLO latency tuyệt đối nếu không có thông số workload/AS thật**; bản kiểm thử phải ghi rõ giả định, hardware/test environment và trade-off giữa online validation và caching.

## 30. Privacy, audit và quan sát từng Resource Server

**Một introspection response có thể chứa dữ liệu nhạy cảm hơn mức mỗi RS cần.** RFC 7662 cho phép AS giới hạn metadata theo resource và có riêng phần Privacy Considerations. Trong test:

- Orders không được thấy `billingAccountId` hoặc scopes Billing không cần.
- Billing không được thấy user pseudonym Orders nếu AS đã thiết kế identity tách biệt.
- Cache key/value phải partition theo issuer/RS caller và policy version; không reuse metadata giữa tenants khác trust.
- Nếu cần map cùng một người giữa resources, sử dụng **trusted identity linking** và quyền truy cập được phê duyệt, không nối bằng email do client gửi.
- Logs không chứa raw `Authorization`, access/refresh token, AS credential, DPoP proof JWT hoặc toàn bộ principal attributes.

Ví dụ audit event đã giảm dữ liệu:

```json
{
  "event": "oauth.resource_access_decision",
  "resource_server": "billing-api",
  "route": "/api/invoices/{id}",
  "decision": "deny",
  "category": "wrong_audience",
  "issuer_id": "as-a",
  "correlation_id": "req-test-618"
}
```

**Metrics nên có:** `introspection_call_total` theo AS/RS caller/outcome, `wrong_audience_total`, `insufficient_scope_total`, `cache_hit_total` theo RS/issuer/policy, `verification_unavailable_total`, revocation propagation lag và DPoP replay/binding failures. Labels dùng tập giá trị có cardinality thấp; không dùng token hash, user ID, raw issuer URL client nhập hoặc full URL query.

**Một API trả 401 nhiều không chứng minh AS bị lỗi**: có thể token invalid hoặc sai audience. Theo dõi tách AS transport failure và OAuth policy denials.

## 31. Ma trận test âm đầy đủ cho hệ nhiều Resource Server

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| **MR-01** | T_ORDER_READ tại Orders GET | Cho phép khi owner/tenant đúng |
| **MR-02** | T_ORDER_READ tại Billing GET | Reject wrong audience |
| **MR-03** | T_BILL_READ tại Orders GET | Reject wrong audience |
| **MR-04** | T_INV_READ tại Billing GET | Reject wrong audience |
| **MR-05** | T_ORDER_READ tại Orders POST | 403 thiếu `orders.write` |
| **MR-06** | T_ORDER_WRITE tại Orders GET, không read scope | 403 nếu policy không suy ra read |
| **MR-07** | T_WRONG_SCOPE có aud đúng Orders | 403 scope, không “sửa” audience |
| **MR-08** | Token active nhưng `aud` thiếu trong contract | Fail-closed |
| **MR-09** | `aud` có substring `orders-api-extra` | Không match |
| **MR-10** | `aud` array với đúng value và phần tử sai kiểu | Reject malformed schema |
| **MR-11** | AS profile cấm multi-audience | Issuance từ chối/RS không chấp nhận |
| **MR-12** | AS cho multi-audience nhưng thiếu scope Billing | Billing 403 |
| **MR-13** | AS trả `active:false` cho token unknown | 401 không tạo Authentication |
| **MR-14** | AS trả `active:false` cho caller không được xem T | 401, không leak token existence |
| **MR-15** | AS HTTP 200 `active:false` | Không hiểu thành token active |
| **MR-16** | AS HTTP 401 vì credential RS sai | Dependency failure, không kết luận token revoked |
| **MR-17** | RS B vô tình dùng credential RS A | Contract test fail/AS policy deny |
| **MR-18** | Cùng token, AS response khác giữa RS A/B | Không trộn metadata |
| **MR-19** | Cùng token, AS pseudo-`sub` khác theo caller | Không join identities tùy tiện |
| **MR-20** | Resource indicator unknown | AS `invalid_target` nếu profile hỗ trợ |
| **MR-21** | Resource Orders + scope Billing không hợp lệ | AS từ chối issuance |
| **MR-22** | Orders forward T_ORDER_READ sang Billing | Billing từ chối |
| **MR-23** | Token exchange được phép với requested Billing audience | Issued token đúng aud/scope |
| **MR-24** | Token exchange trái policy | AS deny, không cấp token mới |
| **MR-25** | Exchanged token bị lạm dụng tại Orders | Orders kiểm audience và từ chối |
| **MR-26** | Original token bị revoke; derived token còn active theo AS profile | Test lifecycle đúng contract, không tự đoán |
| **MR-27** | Token có scope read nhưng object tenant khác | 403/404 |
| **MR-28** | Client Credentials token vào route yêu cầu end user | Reject, không tự gán user subject |
| **MR-29** | `X-Tenant`, `X-Audience` hoặc `X-Role` tự khai | Không nâng quyền |
| **MR-30** | Client tự thêm `X-Authenticated-User` khi qua gateway | Header bị scrub, không dùng |
| **MR-31** | Gọi trực tiếp backend bỏ qua gateway | Backend vẫn kiểm đúng trust contract |
| **MR-32** | Duplicate Authorization fields | Reject, không first/last wins |
| **MR-33** | Gateway redirect token sang unexpected host | Không chuyển credential ngoài trust boundary |
| **MR-34** | Shared Redis cache chỉ key theo raw token/user | Test phát hiện cross-RS reuse |
| **MR-35** | Cache key có issuer + caller + policy version | Không hit metadata RS khác |
| **MR-36** | Token đã revoke nhưng RS cache positive còn TTL | Chỉ trong revocation SLO đã duyệt |
| **MR-37** | Positive TTL hết, AS timeout | Fail-closed, không stale-extend |
| **MR-38** | Redis outage, AS còn hoạt động | Có thể direct introspect theo policy |
| **MR-39** | Redis outage và AS outage | Không cấp Authentication |
| **MR-40** | AS region B lag sau revoke | Propagation SLO test phát hiện |
| **MR-41** | Cache stale write sau invalidation | Fencing/CAS test chặn |
| **MR-42** | Token issuer A gửi sang AS-B bằng `X-Issuer` giả | Không dò endpoint/SSRF/token leak |
| **MR-43** | AS-A down, RS tự thử AS-B | Test fail, không gửi raw token sai issuer |
| **MR-44** | DPoP-bound token không có proof | Reject |
| **MR-45** | DPoP proof đúng key nhưng sai `htu`/`ath` | Reject |
| **MR-46** | DPoP proof `jti` replay trên RS | Reject replay |
| **MR-47** | mTLS-bound token dùng certificate khác | Reject |
| **MR-48** | Header certificate tự khai từ Internet | Reject, không tin header |
| **MR-49** | Request authenticated nhưng scope không đủ | 403/contract-specific insufficient_scope |
| **MR-50** | AS timeout và không có cache | Không fail-open; dependency unavailable |
| **MR-51** | AS timeout được chuyển thành `invalid_token` cho mọi user | Test phát hiện lỗi mapping |
| **MR-52** | `with(opaqueToken())` test xanh trong khi guard wiring sai | AS-stub integration phải phát hiện |
| **MR-53** | Raw token/AS credentials trong audit/metric labels | Privacy test fail |
| **MR-54** | Hai token cùng subject khác audience/scope | Không dùng chung cached Authentication |
| **MR-55** | RS khác nhau có scope cùng tên `read` | Policy phân biệt đúng resource context |
| **MR-56** | Một AS client secret bị rotate, RS khác vẫn hoạt động | Failure domain/isolation test |

**Với mỗi case, giữ thêm ba assertions:** (1) AS endpoint/caller đúng, (2) principal/authorities và controller invocation đúng, (3) không xuất hiện credential nhạy cảm trong log/trace. Chỉ dựa vào HTTP status có thể bỏ lọt cấu hình sai dẫn đến một 401 tình cờ.

## 32. Quy trình CI/CD: kiểm thử đúng thứ tự và không làm mỏng security gates

Một pipeline có thể tổ chức:

```text
1. Unit tests:
   audience exact match, scope mapping, issuer/caller partition

2. Per-RS component tests:
   Orders/Billing/Inventory filter chain, domain owner policy

3. AS-stub integration:
   active true/false, per-caller metadata, TLS/credentials, timeouts

4. Multi-RS contract runner:
   every token × every intended/unintended resource × operation

5. Gateway/E2E:
   direct-backend denial, header spoofing, token forwarding

6. Cache/revocation fault suite:
   Redis namespace, TTL, AS revoke, event lag, in-flight race

7. Sender proof suite:
   DPoP/mTLS request-level negative cases if supported

8. Release gating:
   no cross-audience authorization; no fail-open; no credential logging
```

**Gợi ý ưu tiên bắt buộc cho pull request ảnh hưởng security configuration:**

- Chạy **MR-02/MR-03** khi thay `OpaqueTokenIntrospector`, audience bean hoặc routing.
- Chạy **MR-17/MR-18** khi thay AS caller credentials, introspection projection hoặc cache.
- Chạy **MR-22/MR-23** khi đổi service-to-service client/token exchange logic.
- Chạy **MR-36–MR-41** khi đổi TTL, revocation event hoặc distributed caching.
- Chạy **MR-44–MR-48** khi bật sender constraints/gateway TLS handling.
- Chạy log redaction tests khi thêm debug/middleware/APM.

**Không khóa chất lượng vào một test token có `active:true` cho mọi RS**: đó là chính lỗi thiết kế cần phòng. Test data phải có positive tại đúng target **và negative tại những target còn lại**.

## 33. Runbook khi phát hiện token dùng được ở sai Resource Server

### Bước 1 — Xác định cách token được chấp nhận

Ghi **resource server, trusted audience, route group, AS issuer ID, loại caller introspection, kết quả authn/authz và correlation ID**. Không ghi raw token/client secret; đừng dựa vào prefix token để suy issuer.

### Bước 2 — Tìm điểm ranh giới bị bỏ

Kiểm AS có trả `active:true` khi caller sai hay không, guard audience có thật sự chạy, gateway có forward token vào sai backend, cache key có bỏ caller context, và có custom converter tự thêm quyền không.

### Bước 3 — Khoanh vùng blast radius

Xác định token đã cấp cho những audience/scopes nào, request nào vào RS không đúng, dữ liệu tenant/object nào bị truy cập, AS caller credential nào có thể lộ. Chỉ gọi revoke/rotate theo bằng chứng và phạm vi quyền thực tế, nhưng **đừng chờ điều tra hoàn tất mới chặn pathway rõ ràng**.

### Bước 4 — Chặn đường đi không an toàn

Khôi phục **deny wrong audience**, sửa bean filter chain hoặc gateway route, vô hiệu cache chéo context và quay về xác minh AS nếu cần. Không sửa bằng `permitAll()`, không làm rộng scopes hoặc cấp token multi-audience tạm thời cho mọi dịch vụ.

### Bước 5 — Đối chiếu revocation/caching

Nếu token đã bị lộ, xử lý AS revoke/grant/family theo chính sách, xác minh mọi RS/region dừng chấp nhận trong SLO. Kiểm stale cache, event lag, Redis restore và AS replicas.

### Bước 6 — Chạy lại toàn ma trận

Ít nhất chạy MR-01 đến MR-05, MR-17/18, MR-22/23, MR-34–41, các test DPoP/mTLS liên quan và domain authorization. Thêm regression case mô phỏng đúng bug để tránh tái diễn.

**Không dùng credential production để chứng minh lỗ hổng trên môi trường không được phép**. Nếu cần reproducibility, dùng synthetic token/AS stub với cùng topology và policy.

## 34. Checklist kiểm thử multi-resource trước production

- [ ] Từng Resource Server có **audience identifier** rõ ràng và AS trust config đáng tin.
- [ ] Resource indicator `resource` và scope issuance đã được kiểm nếu AS hỗ trợ RFC 8707.
- [ ] Không dùng token sai audience chỉ vì `active:true` hoặc scope trùng.
- [ ] AS introspection credential tách theo RS hoặc có policy caller được kiểm chứng.
- [ ] Introspection response có thể khác theo caller; test và cache partition phản ánh điều đó.
- [ ] Missing/malformed `aud`, `scope`, `exp` được xử lý theo contract, fail-closed.
- [ ] Mọi token fixture được thử ở **đúng và sai Resource Server**, không chỉ happy path.
- [ ] Scope/method và object/tenant authorization được test độc lập.
- [ ] User token, service token và exchanged token có principal/actor semantics riêng.
- [ ] Không forward Bearer token sai target; token exchange RFC 8693 được test nếu sử dụng.
- [ ] Multi-audience token chỉ được cho phép khi AS/RS policy và trust level phù hợp.
- [ ] Gateway không tin `X-User`/`X-Role`/`X-Tenant` từ client; backend có authentication contract.
- [ ] Không có direct-backend bypass hoặc cross-host redirect làm lộ raw token.
- [ ] Shared cache key tách trusted issuer/RS introspection caller/policy/token fingerprint.
- [ ] Ngay cả khi hai RS dùng chung introspection caller, cache vẫn tách **expected resource ID** và không reuse authority projection chéo.
- [ ] Cached result TTL không vượt `exp` và revocation SLO, không gia hạn vì AS outage.
- [ ] AS/Redis failure không tự tạo Authentication hoặc mở rộng scope/role.
- [ ] Revocation trên nhiều pods/regions, race/failover và propagation lag đã test.
- [ ] Token sender-constrained vẫn phải có DPoP/mTLS proof đúng từng request.
- [ ] Test có actual Bearer header + AS stub; không dựa độc nhất vào `with(opaqueToken())`.
- [ ] Có E2E contract runner với ít nhất hai RS security contexts khác audience.
- [ ] Có fault injection và workload/capacity tests không làm rò credential.
- [ ] Log/metrics/trace chỉ chứa outcome/correlation ID, không raw token/secret/PII ngoài quyền.
- [ ] Có security regression gate cấm cross-audience accept và fail-open.

## 35. Câu hỏi tự kiểm tra

1. Vì sao token `active:true` do AS trả **chưa đủ** để Billing API cho phép request?
2. `audience` và `scope` khác nhau ở đâu khi có nhiều Resource Server?
3. Vì sao cần thử T_ORDER_READ tại **cả Orders và Billing**, không chỉ tại Orders?
4. RFC 7662 cho phép AS trả introspection metadata khác nhau theo RS caller như thế nào?
5. Credential `client-id` của RS tại introspection khác `client_id` trong token ở chỗ nào?
6. Nếu `aud` vắng mặt nhưng resource contract yêu cầu nó, RS có được tự suy từ Host không?
7. RFC 8707 `resource` giúp AS áp audience restriction ra sao?
8. Multi-audience bearer token có nguy cơ gì khi một RS bị xâm nhập?
9. Khi Orders cần gọi Billing, tại sao không nên chuyển thẳng token `aud=orders-api`?
10. RFC 8693 token exchange khác forwarding ở điểm nào? Revoke original có tự revoke exchanged token không?
11. `with(opaqueToken())` trong MockMvc **không** chứng minh những phần nào của authentication pipeline?
12. Một WireMock test trả `active:true, aud=billing-api` cho Orders sẽ kiểm được lỗi bảo mật gì?
13. Nếu AS trả `active:false` thay vì `active:true` cho token sai resource, test audience guard đã được chứng minh chưa?
14. Tại sao cache introspection dùng key theo `sub` có thể cho RS khác quyền sai?
15. Nếu RS-A và RS-B nhận pseudo-`sub` khác nhau cho cùng token, việc chia sẻ principal giữa hai RS sai ở đâu?
16. Khi AS timeout, có được coi token revoked và trả `invalid_token` cho mọi client không?
17. DPoP proof hợp lệ tại Orders có dùng lại nguyên vẹn tại Billing được không? Vì sao?
18. Có thể bỏ validation ở backend khi gateway đã xác thực không? Điều kiện nào cần để trusted assertion an toàn?
19. Cần đo gì để chứng minh token bị revoke không còn được chấp nhận tại **mọi vùng** trong SLO?
20. Nêu ít nhất năm negative tests mà một multi-resource system phải chạy trước release.

**Ghi nhớ:** **Kiểm thử multi-resource không phải test một token hợp lệ, mà là test đúng ranh giới giữa các RS**. Mỗi service phải xác minh token bằng AS/caller đáng tin, kiểm **exact audience**, quyền theo scope, chủ thể/actor, tenant và object, rồi từ chối token **đúng ở service khác**. Cần test **AS caller-specific introspection, issuer routing, shared cache, token exchange, gateway forwarding, revocation, AS outage và DPoP/mTLS**. Một hệ thống chỉ an toàn khi các trường hợp **cross-resource denial** và **fail-closed** được chứng minh bằng unit + real filter-chain + AS stub + multi-RS E2E tests, không chỉ bằng MockMvc principal giả.

**Tài liệu tiêu chuẩn và Spring Security tham khảo:**

- RFC 6749 — *The OAuth 2.0 Authorization Framework*: https://www.rfc-editor.org/rfc/rfc6749.html
- RFC 6750 — *OAuth 2.0 Bearer Token Usage*: https://www.rfc-editor.org/rfc/rfc6750.html
- RFC 7009 — *OAuth 2.0 Token Revocation*: https://www.rfc-editor.org/rfc/rfc7009.html
- RFC 7662 — *OAuth 2.0 Token Introspection*, mục 2.2 và Privacy Considerations: https://www.rfc-editor.org/rfc/rfc7662.html
- RFC 8693 — *OAuth 2.0 Token Exchange*: https://www.rfc-editor.org/rfc/rfc8693.html
- RFC 8705 — *OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens*: https://www.rfc-editor.org/rfc/rfc8705.html
- RFC 8707 — *Resource Indicators for OAuth 2.0*: https://www.rfc-editor.org/rfc/rfc8707.html
- RFC 9449 — *OAuth 2.0 Demonstrating Proof of Possession (DPoP)*: https://www.rfc-editor.org/rfc/rfc9449.html
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*: https://www.rfc-editor.org/rfc/rfc9700.html
- Spring Security — *Servlet OAuth 2.0 Resource Server Opaque Token*: https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html
- Spring Security — *Bearer Token*: https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html
- Spring Security — *Servlet Authentication Architecture*: https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html
- Spring Security — *Authorize HTTP Requests*: https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html
- Spring Security — *Method Security*: https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html
- Spring Security — *Testing OAuth 2.0 with MockMvc*: https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html
- WireMock — *Java API / Stubbing*: https://wiremock.org/docs/stubbing/
- WireMock — *Request Matching*: https://wiremock.org/docs/request-matching/
