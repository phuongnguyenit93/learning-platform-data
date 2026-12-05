# Chia sẻ token store khi có nhiều Resource Server sử dụng opaque access token

## 1. Bài toán: ba API cùng kiểm một access token

Một hệ thống thương mại điện tử có ba API độc lập:

- **`orders-api`**: đọc và cập nhật đơn hàng.
- **`billing-api`**: xem và thanh toán hóa đơn.
- **`inventory-api`**: tra cứu và cập nhật tồn kho.

Tất cả đều chấp nhận **OAuth 2.0 access token** do một **Authorization Server (AS)** cấp. Client gọi từng API với token phù hợp:

```http
GET /api/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer otk_example_7f3
```

Một **opaque token** có thể chỉ là chuỗi ngẫu nhiên. Resource Server (RS) không giải mã chuỗi để tìm `sub`, `scope`, `aud` hoặc `exp`; nó cần xác minh token và lấy metadata từ một nguồn có thẩm quyền, thường thông qua **token introspection theo RFC 7662**.

Khi có nhiều Resource Server, câu hỏi thiết kế là:

> Các Resource Server có nên **chia sẻ token store** để kiểm cùng một token nhanh hơn, hay chỉ nên gọi **AS introspection**?

Đây là **hai kiến trúc khác nhau**. Một **token store dùng chung do AS quản lý** có thể là nguồn sự thật tập trung cho toàn hệ thống. Điều đó **không có nghĩa mỗi RS nên có quyền đọc trực tiếp database token** hoặc được phép dùng một token của API khác. Bài **“Chia sẻ token store”** thuộc chương **“Nhiều resource server”** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, bao quát trust boundary, audience/scope, expiration, revocation, cache, fault tolerance và cách triển khai an toàn với Spring Security.

**Nguyên tắc:** **Chia sẻ trạng thái token không đồng nghĩa chia sẻ quyền truy cập.** Mỗi RS phải kiểm token có hiệu lực **cho chính resource đó**, và dữ liệu nào AS được phép công bố cho RS đang gọi.

## 2. Token store là gì, ai là chủ sở hữu?

Trong mô hình opaque reference token, **token store** là kho trạng thái giúp AS trả lời những câu hỏi như:

- Token có tồn tại và đã được cấp hợp lệ không?
- Token thuộc issuer, Client, grant, tenant hoặc subject nào?
- Token có còn hiệu lực theo `expires_at`, `not_before`, `revoked_at` hay trạng thái grant không?
- Token được cấp cho **audience/resource** nào, có **scope** nào?
- Token có ràng buộc khóa DPoP hoặc certificate mTLS không?
- Metadata nào được phép tiết lộ cho **RS introspection caller**?

Một bản ghi logic có thể gồm:

```json
{
  "token_record_id": "rec-70a1",
  "issuer": "https://auth.example.test",
  "client_id": "shop-mobile",
  "subject_ref": "orders-sub-7c2",
  "audiences": ["https://orders.example.test"],
  "scopes": ["orders.read"],
  "issued_at": "2027-01-01T10:00:00Z",
  "expires_at": "2027-01-01T10:10:00Z",
  "revoked_at": null,
  "state_version": 7
}
```

JSON chỉ là ví dụ **mô hình state nội bộ**; không phải cấu trúc bắt buộc của RFC 7662 hay payload gửi cho Client. Trong production, không nhất thiết lưu token dưới dạng JSON, cũng không nên để raw bearer token nằm trong trường có thể đọc rộng rãi.

**Thẩm quyền cập nhật token/grant state nên thuộc AS hoặc dịch vụ token-state do AS kiểm soát.** RS thường là **bên tiêu thụ** thông tin đã xác minh, không phải bên tự thay `active`, cấp scope hoặc sửa grant.

## 3. Ba mô hình thường bị gọi chung là “chia sẻ token store”

| Mô hình | Ai truy cập state? | Ưu điểm | Rủi ro chính |
| --- | --- | --- | --- |
| **A. AS sở hữu store, nhiều RS gọi introspection** | AS hoặc token-state service đọc DB; RS gọi endpoint được xác thực | Trust boundary rõ, kiểm disclosure theo RS, dễ đổi schema | AS availability/latency và cache staleness |
| **B. Nhiều RS đọc trực tiếp cùng token DB/Redis** | Mỗi RS có credential đọc token store | Có thể ít HTTP hop hơn | Mở rộng blast radius, schema coupling, dễ sai audience/thu hồi |
| **C. AS introspection + cache RS riêng/được chia sẻ** | AS quản lý state; RS giữ snapshot có TTL | Giảm latency và tải AS | Cache poisoning, cross-resource mixing, revoke propagation |

**Khuyến nghị mặc định:** dùng **mô hình A**, thêm **cache có giới hạn** của mô hình C nếu SLO cho phép. **Mô hình B là một lựa chọn đặc biệt cần đánh giá bảo mật và vận hành**, không phải tính năng OAuth 2.0 yêu cầu.

Một tổ chức có thể dùng **token-state service riêng** để AS và nhiều RS tích hợp; nếu dịch vụ này trả các quyết định xác minh theo API được kiểm soát thì về mặt trust boundary nó giống **introspection broker**, không phải quyền đọc database thô của mọi RS.

## 4. Kiến trúc ưu tiên: shared store phía AS, không chia sẻ khóa database cho mọi RS

```mermaid
flowchart TD
    C[OAuth Client] -->|Bearer opaque token| O[orders-api]
    C -->|Token phù hợp| B[billing-api]
    C -->|Token phù hợp| I[inventory-api]
    O -->|Authenticated introspection| A[Authorization Server / Introspection API]
    B -->|Authenticated introspection| A
    I -->|Authenticated introspection| A
    A --> S[(Authoritative token state store)]
    A --> G[Grant, revocation and tenant policy]
    S --> A
    G --> A
    A -->|Scoped metadata per caller| O
    A -->|Scoped metadata per caller| B
    A -->|Scoped metadata per caller| I
```

Điểm quan trọng:

1. **Client** gửi bearer access token tới RS qua HTTPS theo token profile được AS định nghĩa.
2. **RS** xác thực với introspection endpoint bằng credential/cơ chế riêng; đây **không phải** credential của user.
3. **AS** tra token store, tính trạng thái `active` và thực thi **caller authorization**.
4. **AS** chỉ công bố metadata cần và được phép cho RS đang hỏi.
5. **RS** kiểm **issuer, audience, scope, expiry, sender-binding khi có và quyền trên đối tượng**.
6. **RS** có thể cache metadata xác minh trong TTL hữu hạn, nhưng không sở hữu trạng thái token gốc.

Một trường hợp AS trả `{"active":true}` không tự cho RS quyền truy cập mọi tài nguyên. Phải hiểu **“active trong ngữ cảnh người gọi introspection”** và kiểm các ràng buộc còn lại theo contract.

## 5. RFC 7662: introspection che giấu chi tiết token store

Introspection API định nghĩa một hợp đồng chuẩn giữa RS và AS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <rs-caller-credential>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=otk_example_7f3&token_type_hint=access_token
```

Response minh họa cho `orders-api`:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "client_id": "shop-mobile",
  "sub": "orders-sub-7c2",
  "aud": ["https://orders.example.test"],
  "scope": "orders.read",
  "exp": 1893456000
}
```

**Theo RFC 7662, `active` là trường bắt buộc trong response thành công; `iss`, `aud`, `sub`, `scope`, `exp`, `client_id`... là tùy chọn theo chuẩn.** Một hợp đồng AS–RS **có thể bắt buộc** các trường cần cho kiểm bảo mật cụ thể của RS.

`token_type_hint` chỉ là **gợi ý** cho AS; không được dùng nó làm bằng chứng token thuộc loại access token. AS phải kiểm state và token type; RS phải từ chối token không đúng profile/đúng audience.

**Lợi ích lớn của introspection:** AS có thể đổi backend từ PostgreSQL sang Redis/KV hoặc sharding mà RS không cần biết schema token, khóa HMAC, logic grant, transaction và mô hình replication.

## 6. Nhiều RS không có nghĩa một token phải dùng được ở mọi RS

Ví dụ AS cấp một access token cho **orders-api**:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["https://orders.example.test"],
  "scope": "orders.read",
  "sub": "orders-sub-7c2"
}
```

Nếu Client mang **chính token đó** gọi `billing-api`, billing **phải từ chối** vì audience không chứa billing, dù token còn active ở AS. **Đây là bài toán token substitution/cross-resource replay**.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant O as orders-api
    participant B as billing-api
    participant A as AS introspection
    C->>O: Bearer T_orders
    O->>A: Introspect T_orders
    A-->>O: active=true, aud=orders
    O-->>C: Allow only after scope/object policy
    C->>B: Bearer T_orders
    B->>A: Introspect T_orders
    A-->>B: Resource-scoped result / access policy
    Note over B: aud không có billing => từ chối
    B-->>C: Unauthorized
```

AS có thể từ chối caller hoặc trả token inactive với RS không được phép theo policy; nếu AS trả metadata cho billing, **billing vẫn phải kiểm `aud`**. Không suy rằng token được phép vì có cùng issuer hoặc cùng `sub`.

**Không chia sẻ một default authority set giữa ba API** chỉ vì chúng đọc chung token state. Cùng chuỗi `orders.read` chỉ có nghĩa trong contract cụ thể; các tài nguyên khác cần scope/permissions riêng.

## 7. Khi nào AS có thể cấp token dùng cho nhiều Resource Server?

Một access token **có thể** có nhiều audiences theo profile AS:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": [
    "https://orders.example.test",
    "https://billing.example.test"
  ],
  "scope": "orders.read billing.read",
  "exp": 1893456000
}
```

Nhưng **token nhiều audience mở rộng blast radius**: nếu một bearer-only token bị lộ tại orders hoặc Client, nó có thể được dùng tại billing trong scope được cấp. Cần đánh giá:

- Client có thật sự cần cùng token cho nhiều APIs?
- Token có scope được ràng buộc rõ **theo từng resource**, không nhầm tên?
- Mỗi RS có kiểm audience **và** scope?
- AS có giới hạn metadata introspection theo RS caller?
- Token được sender-constrained bằng DPoP/mTLS không?
- Có thể cấp **token riêng cho từng resource** để hạn chế lateral movement không?

**OAuth 2.0 Resource Indicators (RFC 8707)** cho Client khai resource dự kiến khi xin token, giúp AS cấp token ràng buộc đúng resource. **OAuth Token Exchange (RFC 8693)** có thể phù hợp khi một service cần token mới dành cho service kế tiếp, theo trust và delegation policy. **Không coi việc forward raw access token xuyên service là lựa chọn mặc định an toàn**.

## 8. Audience và scope là hai trục bắt buộc kiểm riêng

Ví dụ:

| Token | Audience | Scope | Dùng đọc đơn hàng? |
| --- | --- | --- | --- |
| T1 | orders | `orders.read` | Có thể, nếu active + object policy đạt |
| T2 | billing | `orders.read` | **Không** — sai audience |
| T3 | orders | `billing.read` | **Không** — thiếu scope orders |
| T4 | orders, billing | `orders.read billing.read` | Có thể, nhưng blast radius lớn hơn |
| T5 | orders | `orders.write` | **Không** với route chỉ yêu cầu `orders.read` |
| T6 | orders | `orders.read`, subject khác owner | **Không** với order không được phép |

Resource Server cần kiểm:

```text
active == true
AND iss == trustedIssuer
AND aud contains thisResourceId
AND exp is valid by AS-RS contract
AND scope permits the HTTP operation
AND sender binding valid if token bound
AND object/tenant authorization permits target record
```

Scope không tự thay **quyền trên từng object**. Hai user cùng `orders.read` không được đọc đơn hàng của nhau. Ngược lại, tên `authentication.getName()` không thay audience/scope.

## 9. AS phải giới hạn dữ liệu introspection theo từng RS

Nếu `orders-api` gọi introspection, AS thường **không nên** trả full profile/entitlements của `billing-api`, refresh token state, thông tin thanh toán hoặc định danh toàn cục không cần thiết.

Ví dụ **disclosure policy**:

| Caller | Fields cần được phép | Không nên công bố |
| --- | --- | --- |
| orders-api | `active, iss, aud, scope, orders-sub, exp, cnf` khi cần | Email/PII, payment details, refresh token |
| billing-api | `active, iss, aud, scope, billing-sub, exp, cnf` khi cần | Order contents, global user correlation ID nếu không cần |
| inventory-api | `active, iss, aud, scope, service/client identity` | User profile không liên quan |
| Caller không được xác thực | Không có token metadata | Bất kỳ thuộc tính nhạy cảm nào |

AS **xác thực** RS caller và **ủy quyền** caller xem token metadata gì. Chỉ cần introspection endpoint có HTTP Basic không có nghĩa mọi Client ID được quyền introspect mọi token. Thực tế cần **per-resource caller policy**, TLS, scope/tenant partitions và audit.

**Nếu AS không trả `aud` nhưng RS policy bắt buộc nó, RS không được tự điền `aud=currentResource`**. Sửa AS contract hoặc từ chối. RFC 7662 không bắt buộc `aud` cho mọi token, nhưng **hợp đồng an ninh có quyền bắt buộc**.

## 10. Opaque token không tiết lộ cấu trúc store cho RS

Một opaque token có thể là:

```text
otk_GzeR8rGHvRK4CzV7p4...   (chuỗi ví dụ)
```

Token không nhất thiết là JWT, không cần ba phần ngăn bởi dấu chấm. RS không thể suy từ raw token:

- Nó thuộc issuer nào hoặc tenant nào.
- Nó hết hạn lúc nào.
- Nó có quyền orders/billing không.
- Nó đã bị revoke chưa.
- Nó có thuộc grant người dùng hay client credentials không.

Các dữ liệu đó đến từ **AS/token validation được tin cậy**, không phải parser tùy ý hoặc một `GET /token-store/{token}` công khai.

**Không đoán issuer bằng prefix token nếu prefix không phải hợp đồng routing có thẩm quyền đã được review.** Trong hệ đa issuer, dùng ingress/authentication-manager routing hoặc AS broker tin cậy, tránh gửi raw token sang URL do Client tùy chọn (nguy cơ **SSRF/token exfiltration**).

## 11. Shared token store khác shared access-token cache

| Khái niệm | Authority chính | Nội dung | Vòng đời |
| --- | --- | --- | --- |
| **AS token store** | AS/token-state service | Token/grant state gốc, revocation, metadata | Theo thời hạn và retention của AS |
| **RS introspection cache** | RS xác minh rồi cache | Snapshot `active:true`/claims được phép | TTL ngắn theo exp/revoke budget |
| **Shared RS cache** | Nhóm RS theo trust partition được phép | Snapshot có namespace caller/resource | TTL + invalidation + access controls |
| **Identity/profile database** | User/identity service | Hồ sơ user, tenant memberships | Vòng đời khác token |
| **Business authorization database** | Orders/billing service | Order owner, invoice policy | Không phải token store |

Một Redis được nhiều RS dùng để lưu introspection responses **không tự trở thành authoritative token store**. Nó là một **bộ nhớ đệm** chịu lỗi consistency và có thể bị xóa; source of truth vẫn phải là AS.

Ngược lại, một PostgreSQL dùng chung cho AS và token-state microservice có thể là **source of truth** dù chỉ một backend service được phép đọc/ghi trực tiếp.

## 12. Mẫu token-state data model ở phía AS

Ví dụ **PostgreSQL schema minh họa**, chỉ dùng tại AS hoặc token-state service đáng tin; **không phải schema bắt buộc của OAuth**:

```sql
CREATE TABLE oauth_access_token_state (
  token_record_id UUID PRIMARY KEY,
  token_lookup_hmac BYTEA NOT NULL UNIQUE,
  issuer_id TEXT NOT NULL,
  client_id TEXT NOT NULL,
  subject_ref TEXT,
  tenant_id TEXT,
  grant_id UUID,
  issued_at TIMESTAMPTZ NOT NULL,
  not_before TIMESTAMPTZ,
  expires_at TIMESTAMPTZ NOT NULL,
  revoked_at TIMESTAMPTZ,
  token_kind TEXT NOT NULL,
  state_version BIGINT NOT NULL DEFAULT 1,
  cnf_jkt TEXT,
  cnf_cert_thumbprint TEXT,
  CHECK (expires_at > issued_at)
);

CREATE TABLE oauth_token_audience (
  token_record_id UUID NOT NULL
      REFERENCES oauth_access_token_state(token_record_id),
  resource_id TEXT NOT NULL,
  PRIMARY KEY (token_record_id, resource_id)
);

CREATE TABLE oauth_token_scope (
  token_record_id UUID NOT NULL
      REFERENCES oauth_access_token_state(token_record_id),
  scope_name TEXT NOT NULL,
  PRIMARY KEY (token_record_id, scope_name)
);
```

**Thiết kế thực tế cần bổ sung** indexes, grant revocation state, retention/purging, concurrency guards, encryption, tenant partition, Client auth, revocation events và schema migration. `cnf_jkt`/`cnf_cert_thumbprint` là ví dụ lưu binding metadata; RS cần metadata tương ứng từ AS và xác minh proof/certificate mỗi request.

**`token_lookup_hmac` không phải raw bearer token.** AS có thể chọn HMAC/hash token trước khi lưu, với key và domain riêng. Không mặc định mọi RS biết AS HMAC key hay có quyền đọc bảng này.

## 13. Hash token trong store không biến RS thành bên có quyền đọc nó

Một AS có thể dùng:

```text
lookup_key = HMAC_SHA256(K_AS_token_lookup, rawAccessToken)
```

Thay vì:

```sql
-- KHÔNG KHUYẾN NGHỊ: lưu raw Bearer credential dễ đọc.
-- INSERT INTO token_state(raw_access_token, ...) VALUES (...);
```

HMAC hạn chế khả năng khôi phục raw token từ store nếu token có đủ entropy và key vẫn kín. Nhưng:

- Kẻ có **write access** vẫn có thể sửa state/authorities nếu DB ACL kém.
- Token có entropy thấp vẫn là **lỗi nghiêm trọng ở khâu phát hành**; HMAC không thay CSPRNG.
- Backend AS cần xử lý **HMAC key rotation** và lookup dữ liệu cũ theo chính sách; không thể đổi key rồi quên toàn bộ tokens chưa hết hạn nếu không có kế hoạch.
- RS **không cần và thường không nên biết `K_AS_token_lookup`**.
- RS introspection cache có thể dùng **HMAC key khác**, vì mục đích là tránh raw token lộ qua cache key.

**Hash của token không phải định danh user**. Hai access tokens của cùng người có hashes khác nhau. Không đặt database owner ID bằng hash(token) thay `(issuer, tenant, subject)`.

## 14. Vì sao chia sẻ trực tiếp database với từng RS là lựa chọn rủi ro?

Giả sử mỗi RS có:

```text
ORDERS_DB_TOKEN_READER
BILLING_DB_TOKEN_READER
INVENTORY_DB_TOKEN_READER
```

và tất cả dùng một **shared PostgreSQL token-state database** để tra raw token hash. Có thể giảm một HTTP hop, nhưng cũng tạo:

| Vấn đề | Nguy cơ |
| --- | --- |
| **Mở rộng credential surface** | Một RS bị chiếm quyền có thể đọc token metadata của nhiều Client/resource |
| **Schema coupling** | AS đổi schema/rotation/query khiến các RS đồng loạt lỗi |
| **Mất kiểm disclosure tại introspection API** | RS có thể thấy `sub`, scopes, session/grant data không thuộc quyền |
| **Thiếu logic `active` thống nhất** | RS A quên kiểm revoke, RS B quên `exp`, RS C quên grant disabled |
| **Replica inconsistency** | RS đọc replica lag và coi token revoked vẫn active |
| **DB load fan-out** | Mỗi API request gây một truy vấn token-state từ nhiều RS |
| **Operational coupling** | Migration AS cần phối hợp deploy tất cả RS |
| **Secret/key proliferation** | Nhiều RS cần network/DB secrets/HMAC key |
| **Cache poisoning by privilege creep** | Nếu credential vô tình có write permission, RS có thể sửa grants |

**Đừng xem quyền `SELECT` là vô hại.** Token metadata có thể chứa subject, grant, tenant, client ID và sender-binding; nó vẫn là dữ liệu nhạy cảm, kể cả nếu raw token đã được hash.

Khi hiệu năng buộc phải chọn direct lookup, nên tạo **token-validation service hoặc API có hợp đồng** trước. Nếu quyết định cấp DB access, hãy dùng **read-only views/row-level restrictions, per-RS service identity, network isolation, query quotas, schema versioning, policy layer và audit**; vẫn phải chứng minh mọi RS tính `active`/audience như nhau.

## 15. So sánh kiến trúc theo yêu cầu bảo mật và SLO

| Tiêu chí | AS introspection có kiểm caller | RS đọc DB chung | Shared RS validation cache |
| --- | --- | --- | --- |
| Contract/versioning | RFC 7662 và AS profile | Schema DB nội bộ | Key/value schema và cache metadata profile |
| Caller-specific metadata | AS dễ áp dụng policy | Cần views/RLS/gateway riêng | Phải partition theo caller/resource |
| Revocation | Trả state sau commit/replication | RS nhìn state tùy replica | Có TTL/invalidation staleness |
| Availability | Phụ thuộc AS/network khi cache miss | Phụ thuộc DB/network | Phụ thuộc cache và AS khi miss |
| Latency | Network call + AS lookup | DB roundtrip/driver query | Cache hit thường nhanh |
| Blast radius | AS credential/endpoint ACL | RS có quyền DB dễ ảnh hưởng lớn | Shared-cache poisoning/misconfiguration |
| Audit | AS thấy caller và token verification | DB audit nhiều callers phức tạp | AS ít thấy cache hits |
| Schema migration | AS che backend | RS bị coupled | Cache schema version riêng |
| Khi scale nhiều RS | Introspection AS cluster/pooled | DB fan-out/contended indexes | Cache partitions/coordination |

**Không có kiến trúc cho phép đánh đổi vô hạn bảo mật lấy độ trễ**. Nếu `orders-api` cần p99 nhỏ, tối ưu **AS lookup, connection pool, cache TTL và placement** trước khi biến mọi RS thành một token database client.

### Quyết định thực dụng

- **Hệ nhỏ/độ trễ chấp nhận:** AS introspection trực tiếp.
- **Lưu lượng lớn/AS có thể chịu staleness ngắn:** AS introspection + per-RS bounded cache.
- **Đa region/độ sẵn sàng cao:** AS regional endpoints/broker với replication semantics rõ và cache policy.
- **Đặc thù cực nhạy cảm:** Cân nhắc validation trực tuyến ở từng request, TTL gần zero và invalidation mạnh; không hứa availability khi AS mất nguồn xác minh.

## 16. Trạng thái `active` phải được tính thống nhất

Một bảng có `revoked_at IS NULL` chưa đủ để kết luận token active. Theo profile AS, điều kiện có thể gồm:

```text
token exists
AND token_kind == access_token
AND issuer/trust_domain matches
AND now >= not_before (if defined)
AND now < expires_at
AND revoked_at IS NULL
AND grant not revoked / client not disabled (if policy requires)
AND account or workload not suspended (if policy requires)
AND caller is authorized to inspect token metadata
```

Một quyết định **AS active** có thể phụ thuộc vào **ngữ cảnh RS introspection caller** và chính sách audience/disclosure. RS sau đó **bắt buộc kiểm audience/scope của chính nó**, ngay cả khi AS đã có per-RS policy.

Nếu RS trực tiếp đọc DB và chỉ chạy:

```sql
-- KHÔNG ĐỦ làm token validation:
SELECT revoked_at IS NULL
FROM oauth_access_token_state
WHERE token_lookup_hmac = :digest;
```

thì có thể chấp nhận token quá hạn, sai audience, sai loại token hoặc grant đã bị hủy. Thực thi giống nhau trên ba RS là **vấn đề phân tán logic security**; một service trung gian duy nhất thường giúp tránh drift.

## 17. Đồng bộ thu hồi: một sự kiện phải được mọi RS quan sát

AS hoặc Client có thể thu hồi access token/grant theo **OAuth 2.0 Token Revocation (RFC 7009)** và chính sách hệ thống. Một lệnh revoke nên:

1. Xác thực/ủy quyền người thực hiện revoke.
2. **Commit** trạng thái token/grant tại source of truth.
3. Tăng **state version/security epoch** nếu hợp đồng dùng.
4. Phát invalidation event bằng cơ chế **đảm bảo phục hồi/retry**.
5. Các RS xóa/không tái dùng **positive cache entries** liên quan.
6. Request sau đó introspect lại và AS trả token inactive khi phù hợp.
7. Đo **thời gian từ commit revoke đến RS cuối cùng ngừng chấp nhận**.

```mermaid
sequenceDiagram
    autonumber
    participant P as Operator / OAuth Client
    participant A as Authorization Server
    participant S as Shared token-state DB
    participant E as Durable outbox/event bus
    participant O as orders-api cache
    participant B as billing-api cache
    P->>A: Revoke T1 / grant
    A->>S: Transaction: revoked_at + state_version
    A->>S: Same transaction: insert outbox event
    S-->>A: Commit
    A-->>P: Revocation handled under AS policy
    S->>E: Outbox publisher delivers event
    E-->>O: Invalidate affected cache entry/epoch
    E-->>B: Invalidate affected cache entry/epoch
    Note over O,B: Event delays and races still require TTL safeguards
```

**Một event bus là cơ chế bổ sung, không biến thu hồi thành tức thời một cách thần kỳ.** Consumer có thể down, message trễ/duplicate/out-of-order; có thể có loader đã bắt đầu introspect trước revoke và ghi metadata cũ sau khi invalidation đến.

## 18. Transactional outbox: tránh commit revoke rồi quên phát event

Anti-pattern:

```text
BEGIN
  UPDATE token_state SET revoked_at = now()
COMMIT

publish event to Kafka
  -> publish fails
  -> some RS caches remain active until TTL expires.
```

Một **transactional outbox** lưu state change và event trong **cùng transaction**:

```sql
BEGIN;

UPDATE oauth_access_token_state
SET revoked_at = COALESCE(revoked_at, CURRENT_TIMESTAMP),
    state_version = state_version + 1
WHERE token_record_id = :token_record_id
  AND revoked_at IS NULL;

-- Chỉ insert event nếu update thực sự đổi trạng thái.
INSERT INTO token_state_outbox (
  event_id, event_type, token_record_id,
  state_version, occurred_at
) VALUES (
  :event_id, 'TOKEN_REVOKED', :token_record_id,
  :new_version, CURRENT_TIMESTAMP
);

COMMIT;
```

Đây là **SQL minh họa orchestration**, giả định bảng `token_state_outbox` đã tồn tại và application kiểm **row count/version** để tránh event sai khi update không xảy ra. Trong production, cần thiết kế **idempotent retries, publisher acknowledgment, outbox cleanup, event ordering và consumer deduplication**.

**Quan trọng:** Event chỉ chứa `token_record_id` hoặc reference không thể dùng như Bearer token, **không chứa raw access token**. Để RS tìm cache entry tương ứng, cần **index/invalidation protocol** riêng, vì RS có thể chỉ lưu HMAC fingerprint theo khóa riêng.

## 19. Invalidation event khi RS cache dùng HMAC key riêng

Giả sử `orders-api` tính:

```text
cache_key_orders = HMAC(K_orders_cache, context_orders || rawToken)
```

còn `billing-api` dùng:

```text
cache_key_billing = HMAC(K_billing_cache, context_billing || rawToken)
```

AS **không có hai key này**, nên event chỉ chứa `token_record_id` **không đủ** để RS tự tính cache key. Các phương án:

| Cách | Yêu cầu | Đánh đổi |
| --- | --- | --- |
| **TTL ngắn** | Không cần event lookup | Có cửa sổ stale tối đa theo TTL/AS lag |
| **Secondary index tại RS** | Lưu token-record reference → cache key | Bảo vệ index, đồng bộ expiry, quyền disclosure |
| **Grant/security epoch** | RS có mapping epoch và nguồn authority | Kiểm epoch consistency, có thể kéo theo state lookup |
| **Cache partition flush** | Biết issuer/resource/tenant affected | Đơn giản nhưng tăng AS QPS |
| **Shared invalidation reference theo contract** | AS và RS thống nhất key không phải bearer credential | Thiết kế disclosure/trust và rotation rõ |

Không giải quyết bằng cách **đưa raw token vào Kafka** để mọi RS tự HMAC. Raw token là bearer credential; event bus, DLQ, logs và backups có thể làm rò credential.

### Invalidation race

```text
t0: RS bắt đầu introspect T1, AS còn trả active:true
t1: AS revoke T1 và commit
t2: RS nhận event, xóa cache entry
t3: Call t0 trả về muộn; loader ghi active:true sau sự kiện
```

Nếu yêu cầu thu hồi gần tức thời, cần **generation/fencing token hoặc tombstone/version check**, không chỉ xóa. Nếu không có giao thức đủ mạnh, phải giữ **TTL nhỏ và thừa nhận stale window** trong threat model.

## 20. TTL giữa các RS có thể khác nhau nhưng phải nằm trong cùng security budget

Ví dụ:

| Resource Server | Độ nhạy | Positive cache max TTL (ví dụ) | Revoke budget (ví dụ) |
| --- | --- | ---: | ---: |
| orders-api | Đơn hàng | 2 giây | 5 giây |
| billing-api | Thanh toán | 0 giây/không cache | Gần tức thời theo thiết kế |
| inventory-api | Đọc tồn kho ít nhạy cảm hơn | 5 giây | 10 giây |

Các giá trị **chỉ là ví dụ**; không phải quy định của OAuth hay Spring. Positive TTL thực tế phải chặn bởi `exp`, policy và ngân sách thu hồi:

```text
ttl_positive = min(
    configured_max_ttl,
    max(0, token_exp - now),
    permitted_revocation_staleness,
    trust_policy_limit
)
```

**`exp` optional trong RFC 7662**. Nếu RS cần expiry để tính TTL thì phải **yêu cầu nó trong AS–RS contract** hoặc sử dụng **policy không cache/TTL bảo thủ**; không đoán expiry từ chuỗi opaque.

**Cùng một token có thể được cache khác TTL ở các RS**, nhưng không được khiến billing chấp nhận state của orders như chính nó. Đường **shared cache** nếu có phải phân vùng rõ resource/RS caller/policy và phân quyền đọc.

## 21. Trạng thái AS nhất quán, nhưng RS caches vẫn có thể lệch

Giả sử AS trả `active:false` ngay sau revoke. Cùng lúc:

```text
orders-api pod-1: cached active:true (TTL còn 800 ms)
orders-api pod-2: cache miss, AS trả active:false
billing-api:      no cache, AS trả active:false
inventory-api:    replica AS cũ, trả active:true thêm 100 ms
```

**Hệ thống không có trạng thái token nhất quán tuyệt đối tại mọi nơi chỉ vì dùng một database logic.** Phải xét:

- RS local cache TTL.
- AS token-state replica lag hoặc Redis replica reads.
- Event-bus delivery lag.
- Clock skew `exp`/`nbf` giữa AS/RS.
- Mất kết nối region, failover, partition.
- Cache loader race sau invalidation.

Mục tiêu phải được phát biểu bằng **SLO đo được**, chẳng hạn “sau khi AS commit revoke, không RS nào chấp nhận T1 sau tối đa X giây trong điều kiện đã định nghĩa”. Với hành động nhạy cảm, có thể **không cho phép caching** và yêu cầu state consistency mạnh hơn.

**Không dùng cache hit làm bằng chứng mạnh hơn AS state**. Cache dương là **snapshot có thời hạn**, không phải một bản ghi cấp token mới.

## 22. Multi-region token store: đâu là nguồn sự thật khi có partition?

Mô hình:

```mermaid
flowchart TB
    subgraph RegionA[Region A]
        RS_A[orders-api A]
        AS_A[AS introspection A]
        DB_A[(Token store primary/replica A)]
        RS_A --> AS_A --> DB_A
    end
    subgraph RegionB[Region B]
        RS_B[orders-api B]
        AS_B[AS introspection B]
        DB_B[(Token store replica B)]
        RS_B --> AS_B --> DB_B
    end
    DB_A -.->|Replication with lag| DB_B
    RS_A -.->|Approved failover only| AS_B
```

Trong region B, nếu `DB_B` tụt sau primary, AS_B có thể chưa thấy revoke vừa commit. **Read timeout hoặc chuyển endpoint** không giải quyết trạng thái này.

Thiết kế cần định nghĩa:

1. Write authority: region nào được cấp/revoke token?
2. Read-after-write: token vừa cấp có thể introspect tại region khác ngay không?
3. Revoke safety: region B có được trả `active:true` từ replica quá cũ không?
4. Max tolerated replication lag và cách đo.
5. Cách AS_B từ chối/bảo thủ khi không biết state đủ mới.
6. Failover endpoint trust, TLS, caller authorization, secrets.
7. Recovery/reconciliation khi event hoặc replication bị gián đoạn.

**Fail closed khi không có state tin cậy**; không chấp nhận “region gần nhất” bằng mọi giá. Nếu chọn mô hình eventual consistency, phải công bố và kiểm soát **revocation staleness**.

## 23. Revocation `grant` khác revoke một access token

Một OAuth grant có thể cấp nhiều access tokens T1, T2 và refresh tokens liên quan:

```text
Grant G1
  ├─ access token T1 (orders)
  ├─ access token T2 (billing)
  └─ refresh token R1 (Client ↔ AS)
```

Các hành động có thể khác:

- **Revoke T1**: AS policy có thể chỉ vô hiệu T1 hoặc các token liên quan tùy quy tắc.
- **Revoke grant G1**: thường cần vô hiệu nhiều token/grant state theo thiết kế.
- **Refresh token rotation reuse detection**: có thể revoke một **token family** theo AS policy.
- **User account disable/password change**: hệ thống định nghĩa security epoch/grant invalidation.

**RFC 7009 không quy định mọi revoke action tự động xóa toàn bộ access tokens ở mọi RS**. AS cần định nghĩa scope và quan hệ token/grant của chính mình, và RS quan sát thông qua introspection/cache invalidation.

Nếu RS trực tiếp query một bảng access-token mà không kiểm trạng thái **grant/client/account** liên quan, nó có thể không phát hiện một quyết định revoke có hiệu lực ở cấp cao hơn.

## 24. Negative caching sau token issuance: đừng biến AS replication lag thành token chết

Đôi khi token mới được AS cấp nhưng introspection ở một region khác chưa thấy state:

```text
t0: AS primary cấp access token T_new
t1: Client gửi T_new đến RS region B
t2: AS_B đọc replica cũ, trả active:false
t3: RS_B negative-cache T_new quá lâu
t4: Replica đồng bộ, nhưng RS_B vẫn từ chối do cache âm
```

Đây là một **false negative availability failure**, không phải lý do cho RS **tự accept token chưa được xác minh**.

Giải pháp:

- AS thiết kế **read-after-issue consistency** theo token issuer/region.
- Nếu cần, Client/edge routing về issuer home region theo **trusted routing contract**.
- Negative caching `active:false` **rất ngắn hoặc không cache**.
- Không gộp `active:false` với HTTP timeout/AS 5xx/caller credential lỗi.
- Đo issuance→introspection propagation SLO.
- Không chấp nhận active token khi AS_B chưa có state chỉ vì Client vừa nhận token từ đâu đó.

**Negative caching cũng phải phân vùng theo token, caller/resource/policy**. Không cache một negative result của orders để kết luận token không hợp lệ tại billing nếu AS có contextual disclosure khác.

## 25. Caching riêng từng RS hay shared distributed cache?

| Tiêu chí | Local Caffeine trong mỗi RS | Shared Redis cho các RS | Không cache |
| --- | --- | --- | --- |
| Latency hit | Rất thấp | Có network roundtrip | Mỗi request gọi AS |
| Cache hit ratio | Riêng pod | Có thể dùng chung trong trust partition | 0 |
| Revocation invalidation | Event đến từng pod hoặc TTL | Tập trung hơn nhưng vẫn có races | AS state ở mỗi call |
| Blast radius | Lỗi cache cục bộ | Một cache poisoning có thể ảnh hưởng nhiều RS | AS overload/availability |
| Separation theo resource | Cấu hình tại từng service | **Bắt buộc key namespace + ACL** | Policy AS/RS vẫn cần |
| Operational cost | Heap/eviction mỗi pod | Redis security/HA/backups/replication | AS capacity cao |

Một **shared cache chỉ thích hợp** nếu token metadata/authorization đã được **kiểm cho đúng issuer, audience, resource caller và policy version**. Nếu orders và billing chia một Redis namespace:

```text
key = SHA256(rawToken)
value = {"active":true, "scope":"orders.read"}
```

rồi billing nhận value này để xác thực, đó là **token context confusion**. Một key tốt hơn:

```text
key = (
  issuer_trust_partition,
  resource_server_id,
  rs_introspection_caller_id,
  validation_policy_epoch,
  HMAC(K_cache, domain || context || rawToken)
)
```

**Không dùng raw bearer token làm Redis key**, không bật shared cache admin API công khai và không cho RS của resource khác quyền ghi/đọc namespace ngoài nhiệm vụ.

## 26. Token hash và quyền truy cập shared store

AS token store có thể index theo **HMAC raw token**, còn RS introspection cache index bằng **HMAC riêng**:

```text
AS:
  lookup(T1) = HMAC(K_AS, T1)

orders-api:
  cache(T1) = HMAC(K_ORDERS, "orders-v3" || T1)

billing-api:
  cache(T1) = HMAC(K_BILLING, "billing-v2" || T1)
```

Vì vậy:

- RS **không cần `K_AS`** để gọi RFC 7662.
- AS **không cần `K_ORDERS`** để trả metadata.
- Log/cache key bị lộ thường không thành **raw bearer token có thể replay**, nhưng metadata và correlation risk vẫn tồn tại.
- **Token hash không xác minh token**: một chuỗi tùy ý cũng có hash hợp lệ về cú pháp.
- Hash key **không ký cache value**; kẻ có write permission vào Redis có thể fake authorities nếu không có kiểm soát integrity/trust.
- Khi rotate HMAC key, cache miss tăng và AS chịu cold-cache QPS; rotation không tự revoke access tokens.

**Phân tách khóa và mục đích** giữa AS token lookup, RS cache và telemetry là một biện pháp phòng vệ. Tránh cùng một digest toàn cục làm tracking ID xuyên nhiều RS.

## 27. Spring Security: mỗi Resource Server cấu hình introspection caller riêng

Hai ứng dụng có thể dùng cùng **AS introspection URI**, nhưng **Client credentials dành cho introspection** nên được cấp theo RS/caller và chỉ có quyền phù hợp.

**`orders-api` — `application.yml`**:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: rs-orders
          client-secret: ${ORDERS_INTROSPECTION_CLIENT_SECRET}

app:
  security:
    expected-issuer: https://auth.example.test
    expected-audience: https://orders.example.test
```

**`billing-api` — `application.yml`**:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: rs-billing
          client-secret: ${BILLING_INTROSPECTION_CLIENT_SECRET}

app:
  security:
    expected-issuer: https://auth.example.test
    expected-audience: https://billing.example.test
```

Đây là hai **tệp ví dụ thuộc hai deployments khác nhau**, không phải một YAML chứa hai root `spring` đồng thời. Giá trị `app.security.expected-*` là **application-defined**, không phải Spring Security tự động kiểm issuer/audience chỉ vì property tồn tại.

**Không dùng Client credential của `shop-mobile` để RS gọi introspection**: OAuth Client và protected resource/introspection caller là những vai trò khác nhau. RS caller secrets cần được quản lý trong secret manager, không hardcode và không log.

## 28. Spring Security: SecurityFilterChain không thay kiểm audience

Một ứng dụng **Servlet MVC, Spring Boot 3.x / Spring Security 6.x** cấu hình Resource Server:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class OrdersSecurityConfiguration {

  @Bean
  SecurityFilterChain apiSecurity(
      HttpSecurity http,
      OpaqueTokenIntrospector ordersIntrospector) throws Exception {

    return http
        .securityMatcher("/api/**")
        .csrf(AbstractHttpConfigurer::disable)
        .sessionManagement(session -> session
            .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(opaque ->
                opaque.introspector(ordersIntrospector)))
        .build();
  }
}
```

**Điều kiện sử dụng ví dụ:**

1. API dùng **Bearer token trong Authorization header qua TLS**, không dựa trên browser cookies/session; nếu có cookie/session thì **CSRF phải được đánh giá lại**, không vô điều kiện disable.
2. App cần thêm **fallback SecurityFilterChain** hoặc policy bảo vệ các route không khớp `/api/**`.
3. `OpaqueTokenIntrospector` được inject là bean **có kiểm issuer/audience** theo hợp đồng ở mục kế tiếp.
4. `SCOPE_orders.read` chỉ là **route-level permission**; controller/service vẫn kiểm **order owner/tenant**.
5. Đối với **DPoP/mTLS-bound token**, cấu hình trên **không đủ**, cần sender-binding validator ở tầng request/TLS.

Mã xác thực Resource Server của **billing** tương tự nhưng dùng `expectedAudience=billing` và `SCOPE_billing.read`. Việc cả hai cùng gọi AS URI không có nghĩa chúng dùng cùng principal/authority policy.

## 29. Spring decorator: chặn token của Resource Server khác

Mẫu **`OpaqueTokenIntrospector` decorator** giữ HTTP introspection và xác minh `active` của Spring delegate, rồi áp dụng policy issuer/audience/expiry cho **orders**.

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Collection;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class ResourceScopedOpaqueIntrospector
    implements OpaqueTokenIntrospector {

  private final OpaqueTokenIntrospector delegate;
  private final String expectedIssuer;
  private final String expectedAudience;
  private final Clock clock;

  public ResourceScopedOpaqueIntrospector(
      OpaqueTokenIntrospector delegate,
      String expectedIssuer,
      String expectedAudience,
      Clock clock) {
    this.delegate = delegate;
    this.expectedIssuer = expectedIssuer;
    this.expectedAudience = expectedAudience;
    this.clock = clock;
  }

  @Override
  public OAuth2AuthenticatedPrincipal introspect(String rawToken) {
    // Delegate cần kiểm RFC 7662 active và lỗi HTTP/AS.
    OAuth2AuthenticatedPrincipal principal =
        delegate.introspect(rawToken);

    if (!expectedIssuer.equals(principal.getAttribute("iss"))
        || !audienceIncludes(
            principal.getAttribute("aud"), expectedAudience)
        || !isNotExpired(principal.getAttribute("exp"))) {
      throw new BadOpaqueTokenException(
          "Token does not satisfy this resource policy");
    }
    // Không thêm roles/scopes và không tự tạo active:true.
    return principal;
  }

  private static boolean audienceIncludes(
      Object audience, String expected) {
    if (audience instanceof String value) {
      return expected.equals(value);
    }
    if (audience instanceof Collection<?> values) {
      return values.contains(expected);
    }
    return false;
  }

  private boolean isNotExpired(Object exp) {
    final Instant when;
    try {
      if (exp instanceof Instant instant) {
        when = instant;
      } else if (exp instanceof Number seconds) {
        when = Instant.ofEpochSecond(seconds.longValue());
      } else {
        return false;
      }
    } catch (java.time.DateTimeException invalid) {
      return false;
    }
    return when.isAfter(clock.instant());
  }
}
```

Một bean có thể lắp decorator:

```java
import java.time.Clock;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.NimbusOpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

@Configuration
class OrdersOpaqueIntrospectionConfiguration {

  @Bean
  OpaqueTokenIntrospector ordersIntrospector(
      @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
          String uri,
      @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
          String clientId,
      @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
          String secret,
      @Value("${app.security.expected-issuer}") String issuer,
      @Value("${app.security.expected-audience}") String audience) {

    OpaqueTokenIntrospector delegate =
        new NimbusOpaqueTokenIntrospector(uri, clientId, secret);
    return new ResourceScopedOpaqueIntrospector(
        delegate, issuer, audience, Clock.systemUTC());
  }
}
```

**Lưu ý version và contract:** Spring Security 6.x có những API/constructor và kiểu introspection attributes khác nhau theo phiên bản, cần đối chiếu dự án thật. Ví dụ chấp nhận `aud` dạng String/Collection và `exp` dạng `Instant`/Number nguyên giây; nếu AS dùng NumericDate thập phân hay metadata profile khác, bổ sung validation chính xác. **Trong RFC 7662, `iss`/`aud`/`exp` không bắt buộc cho mọi token**, nhưng orders RS này **đòi chúng theo hợp đồng** và fail closed nếu thiếu.

**Ví dụ không tự kiểm token kind, `nbf`, tenant, sender binding, grant disabled, cache TTL, revocation consistency hoặc object rights**. Những việc này phải được AS/RS contract và các lớp khác bao phủ. Không copy code như một triển khai OAuth production đã hoàn chỉnh.

## 30. Cách hai RS chọn đúng principal và authorities

Token user-bound có thể được introspection theo resource-specific subject:

```text
AS internal account: account-42

orders RS:
  sub   = orders-sub-7c2
  scope = orders.read

billing RS:
  sub   = billing-sub-9f0
  scope = billing.read
```

Điều này giúp giảm correlation giữa services. `Authentication.getName()` trong Spring thường phản ánh principal name được introspector xây, hay `sub` nếu được cung cấp và mapper chọn nó. Tuy nhiên **không dùng name của một RS để so với database của RS khác**.

**Authority mapping**:

```text
orders-api: SCOPE_orders.read
billing-api: SCOPE_billing.read
```

Nếu một Client muốn sửa order thay vì đọc, token/route cần `orders.write` theo policy. Một RS **không được tự gán `SCOPE_orders.write`** cho token chỉ có `orders.read`, dù token nằm trong shared store của AS.

**Service-to-service với client credentials** có thể không gắn user `sub`. Phải tách **service principal** theo `client_id`/workload trust contract khỏi **user principal**; đừng gán `client_id` thành “user ID” rồi áp dụng ownership sai.

## 31. API-to-API: vì sao forward token có thể là sai mô hình?

Một request:

```text
Client → orders-api → billing-api
```

`orders-api` cần billing xử lý khoản phải thu. Cách dễ viết là forward **`Authorization: Bearer T_orders`** sang billing. Nhưng:

- T_orders có thể chỉ có `aud=orders-api`.
- Billing phải từ chối khi token không có audience phù hợp.
- Nếu AS cấp token multi-aud, bearer leak ở orders có thể bị lạm dụng tại billing.
- Billing cần biết **actor/service identity** và quyền nào được ủy quyền, không mặc định chỉ tin tên user.

Một lựa chọn an toàn hơn tùy kiến trúc là **token exchange RFC 8693** hoặc **service credentials được cấp đúng audience billing**:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant O as orders-api
    participant A as Authorization Server
    participant B as billing-api
    C->>O: T_orders (aud=orders)
    O->>A: Request token exchange / authorized delegation
    A->>A: Check actor, subject, scope, audience policy
    A-->>O: T_billing (aud=billing, scoped)
    O->>B: Authorization Bearer T_billing
    B->>A: Introspect T_billing
    A-->>B: active=true, aud=billing, scopes
    B-->>O: Process only if billing authorization passes
```

**RFC 8693 không biến token exchange thành hành động tự động của Spring hoặc AS**; AS phải triển khai, giới hạn delegation và actor trust rõ. Nếu chỉ là backend batch job không mang user context, dùng Client credentials grant phù hợp thường đơn giản hơn token exchange.

## 32. Sender-constrained token vẫn cần proof theo từng Resource Server

Shared token store có thể giữ **`cnf` metadata** cho DPoP/mTLS-bound access tokens:

```json
{
  "active": true,
  "aud": ["https://orders.example.test"],
  "scope": "orders.read",
  "cnf": {
    "jkt": "<jwk-thumbprint>"
  }
}
```

Nhưng **`cnf.jkt` chỉ là metadata binding**, không phải proof của request. RS phải kiểm:

- **DPoP RFC 9449:** proof JWT signature, public-key thumbprint, `ath` gắn access token, `htm` và `htu` đúng method/target URI, `iat`/nonce freshness, `jti` replay protection và **không downgrade thành bearer-only**.
- **mTLS RFC 8705:** certificate-bound token gắn `cnf["x5t#S256"]`; RS so với **authenticated TLS client peer certificate** (hoặc trusted assertion từ gateway với ranh giới được bảo vệ), không tin `X-Client-Cert` do Internet gửi.

**Chứng chỉ của RS khi nó gọi AS introspection không phải chứng chỉ của Client đang gọi RS.** Đây là hai TLS channels khác nhau; không được dùng certificate của `RS→AS` để thỏa mãn binding yêu cầu trên `Client→RS`.

Cùng token metadata trong shared store không cho phép bỏ **request-specific proof** ở RS thứ hai. Một proof gắn URL orders không mặc nhiên hợp lệ cho billing.

## 33. Bảo vệ shared store trước rủi ro nội bộ

Kể cả trong cùng một tổ chức, không nên để mọi workload:

```text
SELECT * FROM all_token_records;
UPDATE token_records SET scope='admin';
DELETE FROM token_revocations;
```

Những kiểm soát bắt buộc khi có store chung:

| Lớp | Kiểm soát |
| --- | --- |
| **Network** | Store trong private subnet, allowlist service identities, TLS |
| **DB IAM** | AS/token-state có write authority; RS không có write permission |
| **Introspection** | Per-RS caller auth, scoped metadata disclosure, rate limits |
| **Secrets** | Secret manager, rotation, per-RS credentials, không dùng chung global |
| **Data at rest** | Encryption/backup access, HMAC token lookup, retention |
| **Audit** | Ai thay state, revoke, policy; không ghi raw Bearer token |
| **Migration** | Schema versioning, backward compatibility, zero-downtime changes |
| **Availability** | Capacity planning, pool limits, regional failure mode |
| **Cache** | ACL theo namespace, bounded TTL, integrity, invalidation |
| **Operational response** | Runbook revoke, compromised RS, shared-store outage |

**Một RS bị compromise** không nên đồng nghĩa attacker có thể truy vấn/token dump trên toàn hệ thống. Giới hạn quyền **theo resource** là hàng rào ngăn lateral movement.

### Threat model rút gọn

| Threat | Mẫu tấn công | Biện pháp |
| --- | --- | --- |
| Cross-resource token replay | Dùng token orders trên billing | Audience + scope validation, resource-scoped tokens |
| Cross-issuer principal collision | Cùng `sub` ở issuer khác | Issuer namespace và trust routing |
| Metadata exfiltration | RS introspects token của resource khác | AS caller access controls/disclosure |
| Token DB write poisoning | RS có quyền UPDATE | No RS write, DB IAM, state integrity |
| Revocation lag | RS cache vẫn `active:true` | TTL, invalidation, replication SLO |
| Raw token leak | Query/log/Redis key chứa Bearer token | TLS, header-only, HMAC key, redaction |
| Cache spoofing | Shared cache bị ghi principal giả | ACL, integrity, trusted loader |
| Fail-open during outage | AS timeout nhưng RS cấp quyền | Fail closed, bounded cache, error classification |
| Delegation confusion | Forward token user qua APIs | Token exchange/service credentials, actor policy |
| Sender-binding downgrade | Bỏ DPoP/mTLS tại gateway/RS | Proof verification per request |

## 34. Fault tolerance: shared store là một dependency cần giới hạn

Một store dùng chung cải thiện thống nhất state nhưng cũng có thể trở thành **điểm nghẽn chung**. AS introspection layer cần:

1. **Connection pool và timeout** tới token-state DB/Redis.
2. **Bounded concurrent lookups**, queue length và rate limits.
3. **Bulkhead** tránh một RS spam token guesses làm hết capacity của các RS khác.
4. **Circuit breaker** phân biệt lỗi store/AS với `active:false` hợp lệ.
5. **Cache dương TTL hữu hạn** ở AS/RS nếu policy cho phép.
6. **Read consistency strategy** cho state vừa issue/revoke.
7. **Regional failover** chỉ tới endpoint được trust và state đủ mới.
8. **Timeout của RS introspection HTTP client** và total API deadline.
9. **Retry có giới hạn/backoff/jitter**, không retry `active:false`.
10. **Observability** cho store query p99, AS 5xx/429, RS cache hit ratio và revoke SLO.

```mermaid
flowchart TD
    R[RS protected request] --> K{Trusted cache entry còn TTL?}
    K -- Có --> Z[Per-request authorization / sender binding]
    K -- Không --> A{AS introspection available?}
    A -- Không --> D[Fail closed / 503 by contract]
    A -- Có --> S{Shared state lookup + policy valid?}
    S -- Active + metadata OK --> C[Cache with bounded TTL]
    C --> Z
    S -- Inactive / wrong policy --> X[Reject token]
    S -- State unknown / timeout --> D
```

**Một AS outage không chứng minh token đã revoke**. Một Client có thể được trả `503 verification unavailable` theo contract thay vì `401 invalid_token`, nếu hệ thống phân loại lỗi đúng. **Spring Security không đảm bảo mọi timeout tự thành 503**; cần handler/exception mapping được integration test.

**Không để cache expired tiếp tục trả `active:true` vô hạn khi DB/AS lỗi.** Đây là fail-open và có thể làm revoke/expiry mất hiệu lực.

## 35. Kiểm thử nhiều Resource Server: không chỉ một token thành công

Khi có nhiều RS, cần **contract tests giữa AS và từng RS**, cộng với kiểm thử trạng thái phân tán. Ma trận gợi ý:

| ID | Điều kiện | Kỳ vọng |
| --- | --- | --- |
| M01 | T_orders `active:true`, `aud=orders`, `scope=orders.read` | Orders có thể xác thực, vẫn kiểm owner |
| M02 | T_orders gửi sang billing | Billing từ chối sai audience |
| M03 | T_billing gửi sang orders | Orders từ chối sai audience |
| M04 | Token active có orders audience nhưng thiếu `orders.read` | Route GET orders bị từ chối quyền |
| M05 | Token active scope đúng, order thuộc user khác | Object authorization từ chối |
| M06 | Same `sub` từ AS A và AS B | Không trộn principal identity |
| M07 | Two tenants cùng subject string | Không truy cập chéo tenant |
| M08 | Client credentials token không có user `sub` | Chỉ service profile cho phép |
| M09 | Token đã hết `exp` | AS/RS không cấp quyền |
| M10 | Token chưa đến `nbf` | Không sử dụng sớm nếu contract có nbf |
| M11 | AS trả `active:false` | Không tạo Authentication hợp lệ |
| M12 | AS trả HTTP 200 thiếu `active` | Contract violation và từ chối |
| M13 | AS trả active true nhưng thiếu aud theo policy orders | Orders từ chối, không tự điền |
| M14 | AS trả metadata đầy đủ nhưng issuer không tin | RS từ chối |
| M15 | RS orders dùng client secret của billing | AS từ chối caller không được phép |
| M16 | Unauthenticated introspection caller | AS không lộ token metadata |
| M17 | Orders introspects billing-only token | AS hạn chế disclosure; orders không chấp nhận |
| M18 | Token không đủ entropy/đoán được | AS issuance controls phải phát hiện |
| M19 | Raw bearer xuất hiện trong logs/cache keys | Test phát hiện rò credential |
| M20 | SQL token state bị sửa qua RS credential | DB IAM phải chặn |
| M21 | Revoke một access token T1 | T1 không còn active theo AS policy |
| M22 | Revoke grant có T1/T2 | Hiệu lực theo grant relationship contract |
| M23 | AS commit revoke, RS cache còn TTL | Đo stale window trong SLO |
| M24 | Revoke event mất/duplicate/out of order | Event consumer idempotent/reconcile |
| M25 | Loader cũ ghi active sau invalidation | Fencing/tombstone hoặc TTL bound xử lý |
| M26 | AS replica B chậm thấy revoked state | Failover/read consistency không phá SLO |
| M27 | Token mới phát, replica chưa thấy | Không fail-open; tránh negative cache quá dài |
| M28 | AS timeout, RS cache đã expired | Fail closed |
| M29 | AS 401 vì RS caller credential sai | Không coi thành user token revoked |
| M30 | AS 5xx/429 hoặc store saturation | Bounded retry, circuit breaker/bulkhead |
| M31 | Shared Redis value bị ghi authorities giả | ACL/integrity controls, không tin untrusted write |
| M32 | Cùng token nhưng hai RS cache partitions | Không reuse metadata audience/claims tùy caller |
| M33 | Cache HMAC key rotation | Cold-cache load được giới hạn; không fallback raw token |
| M34 | DPoP-bound token thiếu/sai proof | RS từ chối dù AS active/cache hit |
| M35 | mTLS-bound token sai peer certificate | RS từ chối, không downgrade |
| M36 | Orders forward T_orders cho billing | Billing từ chối trừ khi token thực sự có audience/policy |
| M37 | Token exchange cấp T_billing đúng phạm vi | Billing chấp nhận chỉ sau validation riêng |
| M38 | Spring có nhiều `SecurityFilterChain` | Đúng introspector/issuer policy được gọi |
| M39 | `permitAll()` route có Bearer malformed | Test hành vi filter trước authorization |
| M40 | Shared store outage + retry storm | RS không tạo quyền giả, pool/queues bounded |

**Mục đích của ma trận:** Không chỉ chứng minh AS có một store dùng chung, mà chứng minh **tính cách ly về quyền và khả năng quan sát revoke trên tất cả Resource Servers**.

### Phân loại test theo ranh giới

1. **AS unit tests:** token state transition, revoke grant policy, issuer/Client constraints.
2. **AS contract tests:** RFC 7662 `active`, caller authentication/metadata filtering, content type/TLS.
3. **RS integration tests:** Spring Bearer filter → introspector → validator → scope/object policy.
4. **Shared cache tests:** key isolation, TTL, invalidation, write ACL/serialization.
5. **Multi-region fault tests:** replica lag, partition, timeout, failover consistency.
6. **Security tests:** wrong audience, cross-issuer/cross-tenant, DPoP/mTLS downgrade.

## 36. Spring integration tests: phải gửi Bearer token qua filter thật

Spring Security Test có `opaqueToken()` post-processor giúp tạo một principal đã xác thực trong MockMvc. Nó hữu ích để kiểm **route authorization**, nhưng **có thể bỏ qua introspection HTTP và shared store**. Vì vậy **không được dùng một test như vậy để kết luận cross-RS validation đúng**.

Một integration flow nên dùng **AS test server/stub**:

```mermaid
sequenceDiagram
    autonumber
    participant T as HTTP integration test
    participant O as orders-api Spring FilterChain
    participant A as Stub AS introspection
    participant P as Orders object policy
    T->>O: Authorization Bearer test-T1
    O->>A: POST /introspect + rs-orders credential
    A-->>O: active=true, aud=orders, scope=orders.read
    O->>P: Authentication + principal metadata
    P-->>T: Allow only if owner/tenant match
    T->>O: Bearer test-T2 (aud=billing)
    O->>A: POST /introspect + rs-orders credential
    A-->>O: active=true, aud=billing
    O-->>T: Reject wrong audience
```

Ví dụ **MockMvc test skeleton**:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.MockMvc;

class OrdersAudienceIntegrationTest {
  @Autowired MockMvc mvc;

  @Test
  void noTokenForProtectedOrderIsUnauthorized() throws Exception {
    mvc.perform(get("/api/orders/42"))
        .andExpect(status().isUnauthorized());
  }

  @Test
  void billingOnlyTokenMustBeRejected() throws Exception {
    // Test AS stub cho token này: active=true, aud=billing,
    // scope=orders.read, exp future, trusted issuer.
    mvc.perform(get("/api/orders/42")
            .header(HttpHeaders.AUTHORIZATION,
                "Bearer test-billing-only"))
        .andExpect(status().isUnauthorized());
  }
}
```

**Đây là skeleton, không phải class chạy độc lập**. Cần `@SpringBootTest`/`@AutoConfigureMockMvc`, test AS HTTP server/stub, cấu hình introspection URI/secret, controller/service fixture và bean `ResourceScopedOpaqueIntrospector`. Kỳ vọng 401 giả định exception mapping của ứng dụng xử lý token sai audience như invalid token; **phải test status/header thực theo Spring version**.

### Test “cùng token, hai RS” đúng nghĩa

Chạy **hai ứng dụng/contexts** (orders và billing) với credential `rs-orders`/`rs-billing` tách biệt, cấu hình audiences khác. Cùng một raw token **T_orders**, AS stub trả metadata/denial theo caller:

```text
orders-api:
  T_orders -> active:true, aud=orders -> authentication có thể thành công.

billing-api:
  T_orders -> metadata restricted hoặc aud=orders -> authentication bị từ chối.
```

Đây là bằng chứng mạnh hơn một unit test gọi riêng `audienceIncludes(...)`. Nếu AS/RS bắt buộc **per-caller scoped `sub`**, test cũng phải xác nhận billing **không nhận orders-specific identity attributes**.

### Test revoke và eventual consistency

1. AS stub/state service trả `active:true` cho T1; gọi orders tạo positive cache.
2. AS commit `revoked_at`, phát event theo test bus.
3. Test cache invalidation ở orders/billing/regions.
4. Cố tình **delay/duplicate/reorder** event và mô phỏng loader cũ.
5. Đo request cuối còn được chấp nhận; đối chiếu SLO.
6. Sau TTL hoặc invalidation, cả hai RS đều phải từ chối T1 **nếu T1 từng hợp lệ cho cả hai**, theo AS revoke policy.

Không dùng token production để thử token invalidation hoặc load.

## 37. Case study: chuyển ba API từ token DB chung sang introspection tập trung

Một doanh nghiệp giả định đã phát triển qua ba giai đoạn.

### Giai đoạn A — đọc trực tiếp shared database

```text
orders-api ----\
billing-api ----+---> token_db.tokens
inventory-api --/
```

Mỗi RS có code tra `token_lookup_hmac` và tự tính `isActive()`. Hệ quả:

- Orders kiểm `expires_at` nhưng quên kiểm `grant_revoked`.
- Billing kiểm trạng thái nhưng quên `aud`.
- Inventory dùng một query replica khác, revoke trễ hơn.
- Một RS bị compromise có thể đọc token metadata ngoài phạm vi.
- Deploy AS migration phải đồng bộ cả ba RS.

Một sự cố minh họa: AS revoke grant G1 nhưng **orders chỉ kiểm revoked_at trên token record**, không kiểm grant. Token vẫn có thể được orders chấp nhận dù policy đã vô hiệu grant.

### Giai đoạn B — triển khai token-state service và RFC 7662 endpoint

AS/tầng token-validation sở hữu database và tính trạng thái tập trung:

```text
Client                  -> orders-api
orders-api              -> AS /introspect (rs-orders)
AS                      -> token-state service
token-state service     -> authoritative DB
AS                      -> caller-scoped RFC 7662 response
orders-api              -> audience + scope + business checks
```

AS cho mỗi RS một credential riêng; không còn quyền DB trực tiếp tại RS. Các hành vi khác biệt được quy về **AS–RS contract**:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["https://orders.example.test"],
  "scope": "orders.read",
  "sub": "orders-sub-7c2",
  "exp": 1893456000
}
```

**Bảo vệ hai lớp:** AS chỉ cấp metadata cho caller đúng; orders vẫn tự kiểm `aud=orders`. Nếu sai hoặc field bắt buộc thiếu, request bị từ chối.

### Giai đoạn C — thêm cache riêng, outbox và SLO

Hệ thống giả định:

| Chỉ số | orders | billing | inventory |
| --- | ---: | ---: | ---: |
| Peak request rate | 700/s | 200/s | 100/s |
| Positive cache TTL | 2 s | 0 s | 5 s |
| Revoke propagation budget | 5 s | Near-online | 10 s |
| Resource audience | orders | billing | inventory |
| Scope ví dụ | `orders.read` | `billing.read` | `inventory.read` |

Các con số chỉ để **thiết kế/ước lượng**, không phải chuẩn OAuth.

AS có **transactional outbox** cho revoke events. Orders và inventory có cache, billing xác minh trực tuyến do nghiệp vụ nhạy cảm. Khi AS outage:

- Orders/inventory có thể sử dụng **cache còn hạn** theo security policy, nhưng không gia hạn stale entries.
- Billing fail closed vì không có cached validation phù hợp.
- Không API nào tự cho quyền chỉ vì Client gửi một token đã từng xuất hiện.

### Giai đoạn D — kiểm thử tình huống xấu

1. **Token orders gọi billing:** billing từ chối.
2. **Grant revoked:** AS trả inactive; các RS ngừng chấp nhận trong budget.
3. **Replication lag:** AS regional introspection tránh trả positive từ state quá cũ theo SLO.
4. **Event mất:** TTL chặn stale acceptance tối đa theo threat model.
5. **Một RS bị chiếm quyền:** không có quyền DB write; AS caller metadata bị scoped.
6. **AS quá tải:** bounded retry/bulkhead, không chuyển sang raw DB access không được phê duyệt.
7. **DPoP/mTLS-bound token:** RS tiếp tục kiểm sender proof/cert, không chỉ cache metadata.

### Kết luận case study

**Việc gom token state vào một store duy nhất chưa đủ.** Giá trị của kiến trúc mới đến từ **một nơi quyết định state, một hợp đồng introspection chuẩn, caller-specific access controls và RS authorization độc lập**. Cache là tối ưu hóa có giới hạn, không phải một bản sao của toàn bộ quyền AS.

## 38. Checklist production và runbook khi shared token store gặp sự cố

### 38.1. Checklist thiết kế trước khi phát hành

| Câu hỏi | Bằng chứng cần có |
| --- | --- |
| Token state authoritative nằm ở đâu? | Sơ đồ AS/token-state service và owner rõ ràng |
| RS có còn DB write credentials? | IAM/ACL deny, integration tests |
| Có yêu cầu thật phải đọc shared store trực tiếp? | Architecture decision record và threat model |
| AS introspection có xác thực mọi caller? | RFC 7662 caller authentication tests |
| RS callers có credentials khác nhau? | Secret manager/config/revocation policy |
| AS giới hạn metadata theo resource không? | Per-caller disclosure tests |
| Có kiểm issuer/audience theo RS? | Wrong-resource token negative tests |
| Scope được map đúng `SCOPE_*`? | Route/method authorization tests |
| Có object-level ownership/tenant check? | Cross-user/cross-tenant tests |
| `exp`/`nbf`/token kind/grant state được kiểm? | AS state machine + RS contract tests |
| Refresh token có bị nhận như access token? | Token type confusion negative test |
| Opaque token có entropy đủ, không lưu raw? | AS issuance/HMAC storage controls |
| AS/RS cache keys có domain/secret tách biệt? | Key management/code review |
| Shared RS cache có namespace theo issuer/resource? | Isolation tests |
| Positive TTL ≤ exp và revoke budget? | Test Clock/Ticker, end-to-end measurements |
| AS revoke có transaction/outbox reliable? | DB transaction + event replay tests |
| Event duplicate/reorder/lost có xử lý? | Idempotence/reconciliation tests |
| Revoke-vs-cache-load race có thiết kế? | Generation/tombstone/fencing tests |
| AS replicas có revoke consistency đủ SLO? | Multi-region fault injection |
| AS overload có bounded retry/bulkhead? | Load tests, 429/5xx tests |
| AS outage có fail closed sau TTL? | Cache expired + timeout test |
| DPoP/mTLS sender proof được kiểm mỗi request? | Binding/replay tests |
| Service-to-service token propagation đúng audience? | Token exchange/delegation tests |
| Raw token và introspection secret không vào logs? | Gateway/RS/AS/Redis/APM inspection |
| Có alert về revoke propagation và DB lag? | Dashboards, operational owner |
| Schema migration không làm RS hỏng đồng loạt? | Contract/version tests |
| Có rollback không nới lỏng audience/revocation? | Deployment/runbook security sign-off |

Một checklist “PASS” phải có **bằng chứng cấu hình, test hoặc phép đo**, không chỉ ghi “đã dùng OAuth 2.0”.

### 38.2. Runbook: AS/token-state database không sẵn sàng

**Bước 1 — nhận diện đúng lỗi:**

1. So sánh RS `introspection_timeout_total`, AS 5xx/429, DB lookup latency, pool wait, replication lag.
2. Phân biệt **token `active:false` thực** với AS timeout, HTTP caller 401/403, TLS hoặc DB failure.
3. Xác định một hay nhiều resource/region bị ảnh hưởng, có cùng secret rotation/deployment không.
4. Kiểm cache hit ratio nhưng **không dump raw token hoặc user metadata**.

**Bước 2 — bảo vệ security boundary:**

5. Giữ **fail closed** khi metadata xác minh mới không sẵn sàng.
6. Chỉ dùng positive cache **còn hạn** theo TTL/revoke budget.
7. Không tạm cho từng RS **đọc shared DB thẳng** nếu chưa có IAM/trust contract.
8. Không bỏ audience, scope, issuer hoặc sender proof để giảm lỗi 401/503.
9. Không gửi token/RS client secret tới AS endpoint không nằm trong allowlist.

**Bước 3 — khôi phục availability:**

10. AS team xử lý database/replica/credential issue, không chỉ tăng read timeout.
11. Giới hạn concurrent introspection và bounded retries, tránh thác lũ trên AS.
12. Chỉ dùng approved failover có state đủ nhất quán.
13. Thêm/cải thiện cache nếu được security review, nhưng không tự tăng TTL vượt revoke SLO.
14. Canary RS/AS, đo đúng p99, AS QPS, 401/403/503 và memory/pool saturation.

**Bước 4 — hậu kiểm:**

15. Đo **revoke commit → request cuối còn được chấp nhận** trên mọi RS.
16. Rà soát invalidation events bị mất/duplicate/race trong outage.
17. Kiểm user tokens hợp lệ vừa cấp có gặp false negative do replica lag không.
18. Kiểm log/APM/support bundle không vô tình chứa raw tokens, Basic secrets hoặc PII.
19. Cập nhật AS–RS contract, capacity plan và regression tests.

### 38.3. Runbook: nghi ngờ một Resource Server bị chiếm quyền

Giả sử `orders-api` bị compromise:

1. Cô lập workload, thu hồi **rs-orders introspection caller credential**.
2. Điều tra attacker có **read-only introspection metadata**, **cache read/write**, hay **direct DB access**.
3. Không mặc định revoke tất cả Client access tokens nếu bằng chứng mới chỉ là caller credential leak; đánh giá **token exposure thực tế** và policy AS.
4. Nếu raw tokens đã lộ, cân nhắc revoke tokens/grants liên quan tại AS.
5. Nếu shared cache bị sửa, invalidate namespace và kiểm chính sách integrity; có thể cần toàn bộ RS re-introspect.
6. Không cho credential `rs-orders` truy vấn metadata của billing; test AS caller scope lại.
7. Kiểm người dùng/tenant nào bị ảnh hưởng từ metadata và business logs theo retention/privacy process.
8. Sau khi khôi phục, review thiết kế **least privilege** để một RS không có thể thay token state toàn hệ thống.

## 39. Những hiểu lầm thường gặp về chia sẻ token store

1. **“Nhiều RS thì phải share cùng database token.”** Không: AS introspection là hợp đồng chuẩn thường phù hợp hơn.
2. **“Mọi RS đọc token DB nên đều là Authorization Server.”** Sai: vai trò và authority khác nhau.
3. **“`active:true` nghĩa token dùng cho mọi API.”** Không: phải kiểm audience/resource và scope.
4. **“Cùng issuer có nghĩa cùng quyền.”** Không: issuer chỉ mô tả trust domain.
5. **“`scope=orders.read` giúp đọc billing.”** Không: scope và audience riêng.
6. **“Một token có thể dùng ở mọi RS vì state nằm cùng Redis.”** Sai: storage locality không quyết định authorization.
7. **“Audience là một field RFC 7662 luôn bắt buộc.”** Không: optional theo RFC, nhưng AS–RS contract có thể bắt buộc.
8. **“RS nên tự điền audience nếu AS không trả.”** Sai: mở token substitution risk.
9. **“`token_type_hint` chứng minh token là access token.”** Sai: chỉ là gợi ý cho AS.
10. **“Dùng shared DB thì không cần kiểm grant revoked.”** Sai: active là hàm của nhiều điều kiện.
11. **“Không có `revoked_at` là active.”** Sai: còn `exp`, `nbf`, token type và policy.
12. **“Chỉ có `SELECT` DB nghĩa không có disclosure risk.”** Sai: token metadata và PII vẫn nhạy cảm.
13. **“Shared token store giúp mọi RS có cùng SecurityContext.”** Không: mỗi RS xác thực request riêng.
14. **“Cùng `sub` giữa hai issuer là cùng người.”** Không: namespace khác nhau.
15. **“`client_id` luôn là user principal.”** Không: đó là OAuth Client identity.
16. **“Token nhiều audience không tăng rủi ro.”** Sai: tăng phạm vi lạm dụng nếu token bị đánh cắp.
17. **“Chuyển raw T_orders sang billing là SSO mặc định.”** Không: audience và delegation policy vẫn phải đạt.
18. **“Token exchange tự có chỉ vì AS hỗ trợ OAuth.”** Không: cần implementation/trust policy của RFC 8693.
19. **“AS caller Basic credential giống Client bearer access token.”** Không: hai vai trò/credentials khác.
20. **“AS trả `active:false` ở một ngữ cảnh là bằng chứng mọi RS phải thấy cùng metadata.”** Không: AS có thể có caller-specific policies và caching.
21. **“Shared Redis là authoritative token store chỉ vì tất cả RS dùng nó.”** Không: có thể chỉ là cache snapshot.
22. **“Cache `active:true` vô hạn giúp AS outage vô hại.”** Sai: phá expiry/revocation.
23. **“Mỗi RS dùng TTL tùy ý không ảnh hưởng security.”** Sai: cần revocation SLO.
24. **“Event revoke trên Kafka bảo đảm RS từ chối ngay lập tức.”** Không: event lag/loader races cần xử lý.
25. **“Delete cache entry đủ ngăn mọi race.”** Không: in-flight load có thể ghi stale entry lại.
26. **“Raw token trong revoke event an toàn vì bus nội bộ.”** Sai: event bus/backup/logs có nhiều bề mặt leak.
27. **“HMAC token lookup cho phép RS cấp quyền mà không hỏi AS.”** Không: hash không chứng minh active/permissions.
28. **“HMAC cache key bảo vệ cache value khỏi bị giả.”** Không: need write ACL/integrity controls.
29. **“AS replication lag chỉ gây chậm, không liên quan revoke.”** Sai: có thể trả stale active.
30. **“Read timeout nghĩa token inactive.”** Không: là verification unavailable.
31. **“Cho Client refresh liên tục khi RS trả 503 giúp hệ thống nhanh phục hồi.”** Có thể gây retry/rotation storm.
32. **“DPoP/mTLS proof chỉ cần AS kiểm một lần.”** Không: RS kiểm sender binding per request.
33. **“Chứng chỉ RS→AS được dùng làm chứng chỉ Client→RS.”** Sai: TLS channels khác nhau.
34. **“Spring mặc định tự kiểm audience theo application-defined YAML.”** Không: cần policy validator/AS contract.
35. **“MockMvc `opaqueToken()` chứng minh AS token store hoạt động.”** Không: mock principal có thể bỏ qua introspection.
36. **“Khi AS lỗi, tạm cho RS đọc database thẳng là an toàn.”** Không nếu chưa có trust/IAM/schema/consistency design.
37. **“Có token đúng scope là đủ xem đơn hàng của user khác.”** Sai: cần object-level authorization.
38. **“Một RS bị compromise nhất thiết phải làm lộ toàn bộ token state.”** Không nếu least privilege/isolation đúng.

## 40. Câu hỏi tự kiểm tra, bài tập thiết kế và ghi nhớ

### 40.1. Câu hỏi lý thuyết

1. **Token store** trong OAuth opaque-token architecture là gì và thành phần nào sở hữu state?
2. Phân biệt **AS authoritative token store**, **RS introspection cache** và **shared Redis cache**.
3. Vì sao nhiều RS không nên mặc nhiên được đọc trực tiếp cùng token DB?
4. RFC 7662 giúp che giấu những chi tiết backend nào khỏi RS?
5. `active` và `aud` khác nhau như thế nào trong một response introspection?
6. Vì sao token `aud=orders` không được dùng trên billing dù active?
7. Khi nào token nhiều audience có thể hợp lệ, và rủi ro mở rộng blast radius là gì?
8. RFC 8707 giúp giảm token audience confusion như thế nào?
9. RFC 8693 token exchange giải quyết bài toán API-to-API nào?
10. Vì sao `scope` không thay thế quyền trên đơn hàng/invoice cụ thể?
11. AS cần xác thực/ủy quyền RS introspection caller để bảo vệ những gì?
12. Nếu AS trả thiếu `aud` và RS contract yêu cầu nó, cần làm gì?
13. Token `active:true` theo AS có cần RS kiểm `exp`/`iss` tiếp không?
14. Một RS trực tiếp query DB và chỉ kiểm `revoked_at IS NULL` có thể sai ở những điểm nào?
15. HMAC lookup digest ở AS khác HMAC cache fingerprint của RS ở đâu?
16. Vì sao một cache key theo `sub` có thể trộn quyền của hai access tokens?
17. Revoke một access token và revoke cả grant có khác nhau không?
18. Transactional outbox giải quyết failure mode nào khi phát invalidate events?
19. Vì sao không nên đưa raw bearer token vào event bus để các RS tính cache hash?
20. Nếu RS chỉ có HMAC fingerprint, event chứa token record ID cần cơ chế mapping nào?
21. Một cache loader trả `active:true` sau event revoke có thể gây race gì?
22. TTL dương và revoke propagation SLO liên quan với nhau thế nào?
23. Điều gì khiến nhiều RS có thể quan sát trạng thái token không nhất quán dù cùng database?
24. AS replica lag ảnh hưởng **token vừa cấp** và **token vừa revoke** theo hai hướng nào?
25. Khi AS timeout và RS cache hết hạn, vì sao không được trả `active:true`?
26. Tại sao `active:false` không nên tính là lỗi AS circuit breaker?
27. Service principal và user principal cần được phân biệt ra sao trong multi-RS?
28. Spring Security `SecurityFilterChain` bảo vệ scope, còn introspector và business policy kiểm những gì?
29. Tại sao property `app.security.expected-audience` không tự có hiệu lực nếu không nối vào validator?
30. Trong DPoP, vì sao `htu` của proof orders không mặc nhiên hợp lệ ở billing?
31. Trong mTLS, chứng chỉ nào phải được dùng để kiểm sender-bound token tại RS?
32. Vì sao `opaqueToken()` test helper không đủ để chứng minh shared store validation?
33. Nếu billing không cho positive cache, cần chấp nhận availability tradeoff nào?
34. Khi một RS bị chiếm quyền, những ACL nào ngăn kẻ tấn công sửa token state toàn hệ thống?
35. Cần đo gì để chứng minh revoke SLO của tất cả Resource Servers?

### 40.2. Bài tập thực hành: thiết kế hệ ba Resource Servers

Cho hệ thống:

```text
Authorization Server: https://auth.example.test
Resource Servers: orders-api, billing-api, inventory-api
Token format: opaque access token ngẫu nhiên, AS lưu token state
OAuth Clients: shop-mobile, admin-console, inventory-batch
Orders: GET /api/orders/{id}, scope orders.read, owner/tenant policy
Billing: GET /api/invoices/{id}, scope billing.read
Inventory: GET /api/stock/{sku}, scope inventory.read
Regions: 2
Orders cache TTL max: 2 giây
Billing cache TTL: 0 giây
Inventory cache TTL max: 5 giây
```

Hãy thực hiện:

1. Vẽ **sơ đồ trust boundaries** Client→RS→AS→shared token store và cache riêng từng RS.
2. Thiết kế **token-state schema** có token lookup HMAC, client, issuer, audience, scopes, exp, revoked state và grant relationship.
3. Viết **AS–RS introspection contract** cho orders/billing/inventory, gồm caller credentials và metadata disclosure.
4. Minh họa hai response `active:true` có **audience/scopes khác nhau**.
5. Cấu hình ba Spring Resource Servers có **introspection caller riêng**, và decorator bảo vệ `issuer/audience`.
6. Chỉ ra vì sao `T_orders` phải bị billing từ chối, kể cả khi AS trả `active:true`.
7. Thiết kế một phương án **service-to-service** không forward token sai audience (service credentials/token exchange).
8. Định nghĩa TTL/cache key theo **token + trusted issuer + resource + policy version**, không dùng `sub`.
9. Thiết kế **revoke transaction + outbox + event consumer** với duplicate/reorder/load race.
10. Viết fault scenario cho **AS timeout, replica lag và region failover**, phân loại 401/403/503 theo contract.
11. Lập **ma trận negative tests** cho wrong audience, cross-tenant, token revoked, wrong caller credential, cache poisoning, sender-binding downgrade.
12. Lập production checklist cho **IAM, TLS, key rotation, cache expiry, observability và incident response**.

**Tiêu chí đạt:** Có **một nguồn token state có thẩm quyền**, nhưng mỗi RS **chỉ nhận metadata và quyền được phép cho resource của nó**; không dùng raw access token như khóa database/cache công khai hoặc message bus payload; mọi request đều kiểm **active, trusted issuer, audience, scope, expiration, sender proof nếu áp dụng và object-level authorization**. Các cơ chế cache và replication có **revoke staleness budget đo được**, timeout/outage **fail closed**, và một RS bị compromise **không có quyền chỉnh token state của toàn hệ thống**.

**Ghi nhớ:** Khi có **nhiều Resource Server sử dụng opaque access token**, “**chia sẻ token store**” nên được hiểu là **dùng chung nguồn trạng thái token do Authorization Server kiểm soát**, không phải mặc nhiên cho từng RS đọc/ghi trực tiếp database. Cách phổ biến và an toàn là **RS gọi token introspection RFC 7662 bằng caller identity riêng**, AS xác thực/ủy quyền caller và giới hạn metadata, còn mỗi RS kiểm **issuer, audience, scope, thời hạn, principal type, sender-binding và quyền trên đối tượng**. Có thể dùng **cache introspection theo từng token và trust context** với TTL bị giới hạn bởi `exp`/revocation budget, nhưng **hash cache key không chứng minh token active, invalidate event không bảo đảm tức thì và AS outage không cho phép fail-open**. Để kiến trúc phân tán đáng tin, phải thiết kế **grant/revocation state, transaction/outbox, replica consistency, cache invalidation, key management, least privilege và negative tests** như một hệ thống thống nhất.
