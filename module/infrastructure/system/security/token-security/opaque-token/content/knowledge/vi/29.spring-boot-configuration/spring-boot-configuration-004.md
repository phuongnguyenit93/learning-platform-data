# Introspection client secret trong cấu hình Spring Boot Resource Server

Một API viết bằng **Spring Boot** nhận header `Authorization: Bearer ...` chứa **opaque access token**. Để biết token còn hợp lệ, đúng `audience` và được cấp những `scope` nào, **Resource Server (RS)** thường gọi **introspection endpoint** của **Authorization Server (AS)** theo **RFC 7662**. Tuy nhiên, AS không nên cho bất kỳ hệ thống nào trên Internet tự do gửi một token bất kỳ để lấy metadata. RS cần được xác thực và được **ủy quyền để introspect** những token mà nó có trách nhiệm xử lý.

Trong cấu hình Spring Security Resource Server, **introspection client secret** là bí mật dùng để **xác thực danh tính của RS với AS khi gọi introspection endpoint**. Tên “client secret” dễ gây nhầm lẫn vì hệ thống OAuth còn có OAuth client xin access token cho người dùng. Đây là **hai vai trò khác nhau**, có thể có ID và credential hoàn toàn khác.

Bài **“Introspection client secret”** thuộc chương **Spring Boot configuration**, mô-đun **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Nội dung giải thích bản chất, cấu hình `spring.security.oauth2.resourceserver.opaquetoken.client-secret`, quản lý bí mật, quyền tối thiểu, HTTP Basic/TLS, rotation, observability, lỗi 401/403, AS outage, caching, revocation và kiểm thử theo môi trường thực tế.

**Phạm vi ví dụ:** Spring Boot **3.x** và Spring Security **6.x**, Java 17+, servlet/MVC nếu không nói khác. Các API/class và property cần đối chiếu với dependency version thực tế khi triển khai. Ví dụ dùng domain `example` và credential giả, **không dùng token hoặc secret thật**.

> **Nguyên tắc:** Introspection client secret **chứng minh bên gọi introspection là một client/RS được AS tin cậy**. Nó **không** chứng minh Bearer access token của request đang active, **không** thay thế kiểm tra audience/scope/tenant và **không** phải secret để gửi xuống browser.

## 1. Ba loại credential khác nhau trong cùng request

Giả sử:

- Browser/BFF có **opaque access token** T để gọi Orders API.
- Orders API là **Spring Boot Resource Server**.
- AS có endpoint `https://auth.example/oauth2/introspect`.
- AS cấp cho Orders RS một **introspection client ID** và **introspection client secret**.

Sơ đồ:

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client / BFF
    participant R as Spring Orders Resource Server
    participant AS as Authorization Server
    C->>R: Authorization: Bearer T
    Note over C,R: T là access token dùng gọi Orders API
    R->>AS: POST /introspect, token=T
    Note over R,AS: RS dùng introspection client ID + secret để tự xác thực
    AS->>AS: Xác thực RS, kiểm tra quyền introspection
    AS->>AS: Tra trạng thái T và chính sách token
    AS-->>R: active, aud, scope, exp, sub...
    R->>R: Kiểm tra active, audience, scope và domain policy
    R-->>C: 200 / 401 / 403 / 503
```

Ba đối tượng cần phân biệt:

| Đối tượng | Ai sở hữu/trình? | Gửi tới đâu? | Dùng để làm gì? |
| --- | --- | --- | --- |
| **Access token T** | OAuth client/BFF | Resource Server; RS chuyển token tới AS qua introspection | Chứng minh quyền truy cập API trong phạm vi AS cấp |
| **Introspection client ID** | RS | Authorization Server | Định danh caller đang hỏi trạng thái token |
| **Introspection client secret** | RS, lưu server-side | Authorization Server, trong phương thức client authentication được cấu hình | Xác thực caller của introspection request |

**Không lấy `client_secret` của browser SPA hoặc secret của OAuth client xin token rồi cho RS dùng chung mặc định.** AS có thể đăng ký riêng một **confidential client/service identity** dành cho RS để hạn chế phạm vi quyền introspection.

### 1.1. `client_id` trong metadata token không nhất thiết là ID của RS

Introspection response có thể trả:

```json
{
  "active": true,
  "client_id": "dashboard-web",
  "sub": "user-42",
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "exp": 1893456000
}
```

`client_id=dashboard-web` là OAuth client liên quan **token được cấp**. Trong khi đó, RS gọi introspection bằng:

```text
RS introspection client ID = orders-resource-server
RS introspection secret    = [chỉ nằm trong cấu hình bảo mật RS]
```

**Không kết luận** hai `client_id` phải giống nhau. Một OAuth client có thể xin token cho nhiều RS, và mỗi RS có credential introspection riêng.

### 1.2. Introspection credential không phải token để gọi API

Nếu attacker biết introspection secret, họ **không tự động có quyền gọi Orders API như user**. Nhưng họ có thể **mạo danh RS khi liên hệ AS** nếu có thêm định danh và kết nối phù hợp, rồi hỏi metadata những token nằm trong phạm vi AS cho phép. Điều đó có thể làm lộ thông tin nhạy cảm hoặc gây tải không mong muốn; vì vậy credential này vẫn là **security secret có giá trị cao**.

Nếu attacker có cả credential introspection lẫn token bị lấy cắp, nguy cơ còn tùy chính sách AS/RS; không mặc định credential introspection giúp mint access token mới. **Quyền hỏi trạng thái** và **quyền phát token/revoke token** phải được phân tách.

## 2. Vì sao introspection endpoint cần xác thực caller?

Theo **RFC 7662**, introspection endpoint là một protected endpoint. AS phải kiểm soát **ai được phép introspect token**, dùng cách xác thực và ủy quyền phù hợp với kiến trúc; có thể áp dụng **client authentication** hoặc cơ chế bảo vệ khác.

Một token không active có thể nhận:

```json
{
  "active": false
}
```

Nhưng khi active, metadata có thể chứa:

```json
{
  "active": true,
  "sub": "user-42",
  "client_id": "dashboard-web",
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "exp": 1893456000
}
```

Những trường này có thể tiết lộ mối quan hệ subject/client, phạm vi API, thời hạn hoặc thông tin khác. Nếu endpoint công khai không xác thực, nó có thể trở thành **token oracle**: attacker thử hàng loạt token và hỏi thêm metadata.

### 2.1. Hai kiểm tra tách biệt ở AS

```text
1. Xác thực caller introspection:
   "Bạn có thật sự là orders-resource-server không?"

2. Ủy quyền caller introspection:
   "orders-resource-server có được hỏi trạng thái token T này không?"

3. Xác định token status:
   "T hiện active hay inactive theo trạng thái và policy AS?"
```

Một caller được xác thực **không mặc nhiên** được introspect mọi token của mọi issuer/tenant/resource. AS có thể hạn chế metadata/trả inactive theo chính sách. RS không được bỏ qua audience/scope dựa vào giả định AS đã sàng lọc hộ nếu hợp đồng chưa bảo đảm điều đó.

### 2.2. Mối quan hệ với token status

| Kết quả introspection | Ý nghĩa chính | Không nên suy ra |
| --- | --- | --- |
| HTTP 200 + `active: true` | AS xác nhận token đang hoạt động theo ngữ cảnh | Caller có mọi quyền trên API |
| HTTP 200 + `active: false` | Token không active theo AS | Secret introspection sai |
| HTTP 401 từ AS | RS caller authentication có thể sai/hết hạn | User token chắc chắn đã revoke |
| HTTP 403 từ AS | Caller RS không đủ quyền truy vấn | Token chắc chắn inactive |
| AS HTTP 5xx/timeout | Không nhận được trạng thái mới | Có thể cấp quyền không cần xác minh |
| Metadata thiếu `aud` bắt buộc theo hợp đồng | Không đủ dữ kiện cho RS | Được phép bỏ audience check |

**HTTP 401 của introspection endpoint khác HTTP 401 mà Orders API trả cho client**. Phải tách nguyên nhân vận hành với trạng thái của token người dùng.

## 3. Request introspection dùng HTTP Basic client authentication

Cấu hình thông dụng của Spring Security Resource Server với `client-id` và `client-secret` sử dụng **HTTP Basic authentication** khi gọi introspection endpoint.

Ví dụ minh họa:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example
Authorization: Basic <base64-encoded-client-auth-value>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_EXAMPLE_ACCESS_TOKEN&token_type_hint=access_token
```

Ở đây:

- Header `Authorization: Basic ...` là **credential RS → AS**.
- Body `token=...` là **access token mà RS đang cần xác minh**.
- `token_type_hint=access_token` là **gợi ý tùy chọn** theo RFC 7662.
- Kết nối phải dùng **TLS và server authentication**.
- AS có thể xác thực caller và áp **introspection access policy** trước khi trả metadata.

### 3.1. Hai header Authorization thuộc hai request khác nhau

Request thứ nhất:

```http
GET /api/orders/ord-123 HTTP/1.1
Host: api.orders.example
Authorization: Bearer opq_EXAMPLE_ACCESS_TOKEN
```

Request thứ hai — **do RS tạo**, không phải client browser:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example
Authorization: Basic <orders-resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=opq_EXAMPLE_ACCESS_TOKEN
```

Nhầm lẫn này dẫn đến nhiều lỗi:

1. Forward nguyên `Authorization: Bearer ...` của người dùng làm caller credential khi gọi AS.
2. Lấy `Basic` credential của RS rồi trả xuống client/debug endpoint.
3. Gửi `client_secret` trong query string hoặc HTTP GET.
4. Dùng chung account/secret quá rộng cho mọi RS.

### 3.2. HTTP Basic không có nghĩa gửi secret dạng plaintext qua Internet

HTTP Basic mã hóa credential để biểu diễn trong header, **Base64 không phải mã hóa bảo mật**. An toàn của nó phụ thuộc **HTTPS/TLS**, xác thực hostname/certificate và quản lý secret ở endpoint.

Không ghi:

```text
Basic = encryption(secret)  // SAI
```

Mà hiểu:

```text
Basic Authorization header:
  credential representation using Base64

Transport security:
  authenticated TLS connection to trusted AS
```

Với OAuth 2.0 client-password authentication, encoding của ID/password phải theo quy tắc giao thức và thư viện tương thích; **không tự ghép chuỗi Base64 thiếu escaping** nếu tên hoặc secret chứa ký tự đặc biệt.

### 3.3. HTTP Basic chỉ là một cách xác thực

AS có thể yêu cầu một trong các hình thức khác:

| Phương thức | Đặc điểm | Phù hợp khi |
| --- | --- | --- |
| **`client_secret_basic`** | Client ID/secret trong Basic Authorization header | AS và Spring config mặc định hỗ trợ |
| **`client_secret_post`** | Client secret trong form body của POST | Chỉ nếu AS yêu cầu và hệ thống hỗ trợ |
| **`private_key_jwt`** | RS/client ký assertion bằng private key | Cần bất đối xứng, quản lý khóa |
| **mTLS client authentication** | RS xác thực bằng chứng chỉ TLS | Hạ tầng có certificate lifecycle |
| **Phương thức riêng của AS** | API key, service token hoặc workload identity | Phải có hợp đồng và thư viện cụ thể |

**Đừng mặc định chuyển sang `client_secret_post` chỉ vì Basic bị lỗi**. Nếu AS yêu cầu mTLS/private-key JWT, ba thuộc tính thông dụng của Spring Boot có thể **không đủ**; cần custom HTTP client/`OpaqueTokenIntrospector` phù hợp và được kiểm thử.

## 4. Cấu hình Spring Boot cơ bản

Trong ứng dụng **Spring MVC Resource Server** có dependency:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
</dependency>
```

Ví dụ `application.yml`:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example/oauth2/introspect
          client-id: orders-resource-server
          client-secret: ${ORDERS_INTROSPECTION_CLIENT_SECRET}
```

Ký hiệu `${ORDERS_INTROSPECTION_CLIENT_SECRET}` là **placeholder Spring property**; giá trị thực được nạp từ nguồn secret được bảo vệ khi ứng dụng khởi động hoặc làm mới cấu hình có kiểm soát. Không đặt secret thật trong YAML lưu Git.

### 4.1. Ý nghĩa ba thuộc tính

| Thuộc tính Spring Boot | Công dụng | Yêu cầu |
| --- | --- | --- |
| `spring.security.oauth2.resourceserver.opaquetoken.introspection-uri` | Chỉ định AS introspection endpoint | HTTPS, endpoint đáng tin, không do caller nhập |
| `spring.security.oauth2.resourceserver.opaquetoken.client-id` | Danh tính của RS khi gọi AS | ID được AS đăng ký/ủy quyền |
| `spring.security.oauth2.resourceserver.opaquetoken.client-secret` | Bí mật để AS xác thực RS | Secret server-side, không log/commit |
 
Đây là các thuộc tính dành cho **Resource Server opaque token**, khác các thuộc tính cấu hình **OAuth Client registration**, ví dụ `spring.security.oauth2.client.registration.*`. Một ứng dụng Spring Boot có thể vừa là OAuth Client vừa là RS, nhưng hai nhóm credential phải được quản lý theo vai trò.

### 4.2. Cấu hình `SecurityFilterChain`

Một ví dụ theo Spring Security 6.x:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

import static org.springframework.security.config.Customizer.withDefaults;

@Configuration
public class ApiSecurityConfiguration {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            // Chỉ dành cho API dùng Bearer, KHÔNG copy sang BFF cookie-based
            // mà không đánh giá CSRF.
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(sm ->
                sm.sessionCreationPolicy(SessionCreationPolicy.STATELESS)
            )
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(withDefaults())
            );

        return http.build();
    }
}
```

Ứng dụng sẽ sử dụng opaque-token Resource Server support để xử lý access token ở route bảo vệ, dựa vào `OpaqueTokenIntrospector` được cấu hình phù hợp.

**Giải thích bảo mật:**

- `STATELESS` phù hợp với API Bearer token không muốn dùng session authentication.
- Việc tắt CSRF **chỉ hợp lý theo threat model** của API không dựa vào cookie browser tự gửi; BFF/session app cần phân tích riêng.
- `SCOPE_orders.read` xuất phát từ scope metadata đã được introspection theo Spring Security mapping thường dùng.
- `denyAll` cho route chưa khai báo giúp tránh vô tình mở endpoint mới.
- Cấu hình này **chưa mô tả toàn bộ kiểm tra audience và object/tenant policy**; phải bổ sung theo hợp đồng AS–RS.

### 4.3. Auto-configuration và custom introspector

Khi không tự thay thế `OpaqueTokenIntrospector`, Spring Boot có thể dùng các thuộc tính `opaquetoken` để xây dựng introspector. Nhưng khi ứng dụng tự khai báo `@Bean OpaqueTokenIntrospector` hoặc set `opaque.introspector(...)`, **phải xác minh cấu hình custom thực sự dùng đúng URI, client ID, client secret và HTTP client auth**.

Không giả định secret trong YAML sẽ tự động được dùng nếu một custom bean đã thay đường auto-configuration.

## 5. Cấp và quản lý introspection client secret ở Authorization Server

Trước khi cấu hình Spring, phải có một **định danh RS được AS cho phép introspect**.

### 5.1. Ví dụ đăng ký caller ở AS

Thông tin nội bộ minh họa:

```yaml
# Cấu hình tư duy ở AS, không phải schema OAuth chuẩn.
registered_introspection_caller:
  client_id: orders-resource-server
  authentication_method: client_secret_basic
  allowed_introspection_resources:
    - https://api.orders.example
  allowed_issuers:
    - https://auth.example
  secret_reference: vault://prod/oauth/orders-rs/introspection
  capabilities:
    introspect: true
    issue_tokens: false
    revoke_other_clients_tokens: false
```

**Không phải AS nào cũng có field `allowed_introspection_resources` hoặc mô hình permission giống ví dụ.** Đây là **mục tiêu kiểm soát**: RS chỉ được tra những token/thông tin mà API cần.

### 5.2. Nguyên tắc quyền tối thiểu

- Một RS chỉ cần **quyền introspect token cho resource của mình**, không tự cần `grant_type=client_credentials` để xin access token.
- Không dùng credential admin AS làm introspection secret.
- Không cấp quyền revoke token toàn bộ tenant cho caller introspection nếu không cần.
- Không dùng chung một secret cho tất cả RS khi có thể tách trust domains.
- Hạn chế introspection metadata trả về cho caller theo hợp đồng.
- Có rate limit, monitoring và secret rotation.
- Gắn owner/team/service identity để điều tra khi credential bị lộ.

### 5.3. Secret phải đủ ngẫu nhiên

AS nên phát hành secret có **entropy phù hợp** và dùng cơ chế lưu trữ/bảo vệ credential server-side. Tránh secret dạng:

```text
orders123
company2026
spring-secret
password
```

Không thiết lập secret bằng một giá trị đoán được rồi coi TLS là đủ. Cũng không tự phát hành secret mới bằng cách sao chép credential của một client có quyền cao hơn.

### 5.4. Mỗi môi trường cần credential riêng

| Môi trường | AS endpoint | Caller ID | Secret |
| --- | --- | --- | --- |
| Development | AS dev | `orders-rs-dev` | Secret dev riêng |
| Staging | AS staging | `orders-rs-stg` | Secret staging riêng |
| Production | AS production | `orders-rs-prod` | Secret production riêng |

Không đưa production client secret vào máy phát triển hoặc pipeline thử nghiệm. Nếu các môi trường dùng chung AS về mặt kỹ thuật, vẫn phải bảo đảm **scope/quyền và access control** đủ tách biệt.

## 6. Những nơi an toàn để đưa secret vào Spring Boot

### 6.1. Environment variable

Ví dụ placeholder:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${OAUTH_INTROSPECTION_URI}
          client-id: ${OAUTH_INTROSPECTION_CLIENT_ID}
          client-secret: ${OAUTH_INTROSPECTION_CLIENT_SECRET}
```

Một lựa chọn khác là cung cấp trực tiếp biến môi trường theo relaxed-binding name:

```text
SPRING_SECURITY_OAUTH2_RESOURCESERVER_OPAQUETOKEN_INTROSPECTION_URI
SPRING_SECURITY_OAUTH2_RESOURCESERVER_OPAQUETOKEN_CLIENT_ID
SPRING_SECURITY_OAUTH2_RESOURCESERVER_OPAQUETOKEN_CLIENT_SECRET
```

**Cảnh báo:** Environment variable thuận tiện nhưng **không tự đảm bảo bí mật tuyệt đối**. Secret vẫn có thể xuất hiện trong process environment, debug dumps, admin console, deployment descriptor hoặc telemetry tùy hạ tầng. Chỉ người/service được cấp quyền mới được đọc process và deployment settings.

### 6.2. Secrets manager hoặc vault

Một mô hình có thể:

```text
Secrets Manager / Vault
     |
     | Workload identity & ACL
     v
Spring Boot Orders RS
     |
     | authenticated introspection call
     v
Authorization Server
```

Yêu cầu:

- Workload identity xác thực với secret manager.
- Chỉ service Orders RS được đọc secret của chính nó.
- Secret được cấp vào runtime qua cơ chế bảo vệ đã chọn.
- Không in secret khi khởi động hoặc refresh cấu hình.
- Có audit việc đọc secret, hạn quyền và quy trình rotation.
- Secret không nằm trong Git, container image hoặc file backup không mã hóa.

**Không cần bắt buộc một sản phẩm vault cụ thể**; quan trọng là quyền truy cập, bảo vệ khi lưu/truyền, lifecycle và khả năng cập nhật cấu hình.

### 6.3. Container và Kubernetes Secret

Kubernetes Secret có thể được sử dụng qua môi trường hoặc volume mount theo hạ tầng. Ví dụ ý tưởng (không chứa secret thật):

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-resource-server
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders-resource-server
  template:
    metadata:
      labels:
        app: orders-resource-server
    spec:
      containers:
        - name: orders
          image: registry.example/orders-rs:example
          env:
            - name: OAUTH_INTROSPECTION_CLIENT_SECRET
              valueFrom:
                secretKeyRef:
                  name: orders-rs-introspection
                  key: client-secret
```

Điểm cần nhớ:

- Kubernetes Secret object **không tự đồng nghĩa được mã hóa end-to-end trong mọi cấu hình**.
- Bảo vệ etcd, RBAC, audit, encryption at rest và quyền xem workload.
- Không cấp quyền list/read mọi Secret của namespace cho tất cả service account.
- Với secret qua **environment variable**, giá trị của process thường **không tự cập nhật** sau khi Secret object thay đổi.
- Với volume-mounted secret, việc file được cập nhật **không bảo đảm Java bean/HTTP client đang dùng secret mới** nếu không có cơ chế reload.
- Cần rolling restart/reconfigure theo thiết kế khi rotate.

### 6.4. Configuration profiles

Có thể định nghĩa URL và caller ID trong từng profile:

```yaml
# application-staging.yml (không chứa secret thật)
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.staging.example/oauth2/introspect
          client-id: orders-rs-staging
          client-secret: ${STAGING_INTROSPECTION_CLIENT_SECRET}
```

**Không dùng profile để đưa secret production vào source control**. Đừng giả định đổi profile bằng một request admin là cách an toàn để chuyển AS hoặc secret khi ứng dụng đang hoạt động.

## 7. Một hệ thống có nhiều secret: phân biệt từng đường

Trong cùng một Spring Boot app có thể có:

```text
A. spring.security.oauth2.client.registration.dashboard.client-secret
   -> Dùng khi app là OAuth Client xin token (tùy grant/client)

B. spring.security.oauth2.resourceserver.opaquetoken.client-secret
   -> Dùng khi app là Resource Server introspect token

C. Database password
   -> Dùng kết nối database

D. Session encryption/signing key
   -> Dùng bảo vệ session/cookie

E. mTLS private key
   -> Dùng chứng minh danh tính TLS client
```

**Không có lý do mặc định để tái dùng cùng một secret giữa A–E.** Tách quyền và vòng đời giúp sự cố ở một bề mặt không lan sang bề mặt khác.

### 7.1. `client-secret` không phải `issuer-uri`

Khi cấu hình JWT Resource Server, một ứng dụng có thể dùng `issuer-uri`/`jwk-set-uri` cho public key verification. Nhưng với **opaque token**, RS thường cần **introspection-uri** và caller authentication. Không dùng `issuer-uri` như lời hứa rằng không cần secret.

### 7.2. Client secret không phải `audience`

Ngay cả khi AS xác thực RS bằng đúng secret, RS còn phải kiểm tra token được cấp **đúng đối tượng nhận**. Một access token active cho Billing không mặc nhiên được Orders chấp nhận. **Client authentication của introspection và audience authorization của token là hai bước riêng**.

## 8. Security boundaries cần xác định

```mermaid
flowchart LR
    subgraph C["Zone 1: Client / Internet"]
        CL["Browser/BFF/Client<br/>Bearer access token"]
    end
    subgraph R["Zone 2: Orders Resource Server"]
        S["Spring Security"]
        V["Introspection secret<br/>chỉ tồn tại server-side"]
    end
    subgraph A["Zone 3: Authorization Server"]
        EP["Introspection endpoint"]
        STATE["Token / grant state"]
    end
    subgraph M["Zone 4: Secret management"]
        VAULT["Vault / Secret Store"]
    end
    CL -->|"Bearer token T"| S
    VAULT -->|"Authenticated workload read"| V
    S -->|"POST token=T + caller auth"| EP
    V -.->|"Client secret for caller auth"| S
    EP --> STATE
    EP -->|"active, aud, scope, exp"| S
```

### 8.1. Trust boundary quan trọng

1. **Client → RS:** access token là credential chưa được RS xác minh.
2. **RS → AS:** phải bảo vệ **cả token đang introspect lẫn client secret của RS**.
3. **AS → RS:** metadata chỉ đáng tin nếu đến từ đúng AS đã cấu hình và qua kênh đã xác thực.
4. **Secret store → RS:** chỉ đúng workload được đọc secret; không rò qua log.
5. **RS → domain:** token active không thay object/tenant authorization.

### 8.2. Không cho client chỉ định introspection URI

Sai:

```text
GET /api/orders?introspection_url=https://attacker.example/collect

RS:
  POST token=T + introspection client secret
  đến URL caller vừa gửi
```

Hậu quả là có thể **rò cả Bearer token và RS client secret** nếu HTTP client tự gắn Basic credential lên endpoint do attacker kiểm soát.

**Đúng:** endpoint introspection được chọn từ **trusted configuration/allowlist**, TLS hostname verify bật và không tự follow redirect tới host ngoài hợp đồng. Với hệ thống multi-issuer phải có chiến lược routing xác thực, không suy từ header tùy ý.

## 9. Kiểm soát Transport Security và HTTP client

### 9.1. Bảo vệ kênh RS → AS

- Bắt buộc **HTTPS** trong môi trường nhạy cảm.
- Kiểm tra TLS certificate chain và hostname.
- Không tắt certificate verification để “chạy được”.
- Không gửi secret trong URL hay query.
- Không gửi Basic Authorization header khi HTTP client bị redirect sang host khác.
- Nếu dùng proxy egress, xác định proxy có thể nhìn/ghi HTTP metadata ở đâu.
- Áp egress allowlist để RS chỉ gọi các AS endpoint hợp lệ.
- Không log full outbound HTTP request/response.

### 9.2. Timeout, connection pool và retry

Introspection là dependency network trên đường authentication. Nên cấu hình HTTP client phù hợp:

| Tham số | Rủi ro nếu thiếu | Cách chọn |
| --- | --- | --- |
| Connect timeout | Request treo khi AS/network lỗi | Theo latency budget |
| Read/response timeout | Worker/connection bị giữ quá lâu | Theo SLO và AS capacity |
| Connection pool | Quá nhiều kết nối khi tải cao | Giới hạn phù hợp workload |
| Retry/backoff | Storm thêm tải khi AS outage | Retry có giới hạn theo lỗi tạm thời |
| Circuit breaker | AS lỗi kéo đổ RS | Bảo vệ dependency, **không fail open** |
| Response size limit | Phản hồi bất thường tiêu tốn tài nguyên | Giới hạn theo profile |
| Logging filters | Basic/opaque token bị log | Redaction theo allowlist |

Spring Boot **không mặc nhiên có một property chung `opaquetoken.timeout` dùng cho mọi HTTP client/version**. Nếu cần timeout riêng, cấu hình introspector hoặc transport layer bằng API được hỗ trợ trong **phiên bản Spring Security thực tế**.

### 9.3. HTTP Basic secret có thể lọt qua debug

Đặc biệt kiểm tra:

- Wire logs của HTTP client và load balancer.
- Reverse proxy access logs tại AS.
- Tracing instrumentation thu `Authorization`.
- Exception handler in nguyên request.
- APM/SIEM lưu outbound headers.
- Startup config dump, Actuator `/env` hoặc `/configprops` nếu quản lý chưa đúng.

Tránh xuất secret ngay cả dưới dạng Base64, vì **Base64 giải mã được**.

## 10. Mặc định Spring Security xử lý introspection secret ra sao?

Với Spring Boot opaque Resource Server configuration cơ bản:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example/oauth2/introspect
          client-id: orders-resource-server
          client-secret: ${ORDERS_INTROSPECTION_CLIENT_SECRET}
```

Spring Boot/Spring Security hỗ trợ tạo introspector và thực hiện client authentication tới AS bằng cơ chế được implementation hỗ trợ, thường là **HTTP Basic**. Bạn không cần tự dựng header Basic nếu AS tương thích.

### 10.1. Không nhầm metadata scope với quyền introspection

AS trả:

```json
{
  "active": true,
  "client_id": "dashboard-web",
  "sub": "user-42",
  "scope": "orders.read",
  "aud": "https://api.orders.example",
  "exp": 1893456000
}
```

Spring Security có thể ánh xạ `orders.read` thành `SCOPE_orders.read`:

```java
.requestMatchers(HttpMethod.GET, "/api/orders/**")
.hasAuthority("SCOPE_orders.read")
```

Nhưng **đăng nhập thành công vào introspection bằng secret** chỉ là điều kiện **để AS trả kết quả xác minh token**. RS vẫn phải:

1. Yêu cầu `active` là boolean true.
2. Đối chiếu audience với chính Orders API.
3. Kiểm tra scope theo action.
4. Kiểm tra thời hạn/revocation.
5. Kiểm tra owner/tenant/ACL.
6. Nếu sender-constrained, kiểm tra DPoP/mTLS proof.

### 10.2. Custom `OpaqueTokenIntrospector` có thể thay đường secret

Ví dụ cấu trúc:

```java
// Pseudocode wiring: customIntrospector phải được tạo từ
// một trusted HTTP introspection delegate với auth đúng.
@Bean
SecurityFilterChain ordersSecurity(
        HttpSecurity http,
        OpaqueTokenIntrospector customIntrospector
) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/api/**").authenticated()
            .anyRequest().denyAll()
        )
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(opaque ->
                opaque.introspector(customIntrospector)
            )
        );
    return http.build();
}
```

Đoạn code là **mẫu cấu trúc**, cần imports và wiring theo phiên bản để chạy. Nếu tự tạo custom introspector, phải xác nhận:

- Secret được lấy từ nguồn bảo vệ và được dùng trong đúng client authentication method.
- Endpoint URI từ cấu hình tin cậy.
- HTTP TLS verification không bị vô hiệu.
- Delegate kiểm tra `active` đúng.
- Không có `active=true` giả định khi AS outage.
- Cache/revocation và metadata validation không bị bypass.
- Không có circular bean dependency.

**Đừng đặt một Bean custom trả `OAuth2AuthenticatedPrincipal` với quyền admin khi HTTP call lỗi** để “giải quyết” vấn đề secret.

## 11. Kiểm tra secret trước khi đưa production

Một checklist onboarding RS:

| Bước | Xác minh |
| --- | --- |
| 1 | AS đã đăng ký caller RS và cơ chế client auth chính xác |
| 2 | Client ID/secret thuộc đúng môi trường |
| 3 | AS giới hạn caller chỉ introspect những token/resource cần thiết |
| 4 | RS đọc secret từ nguồn được phân quyền |
| 5 | Endpoint URI dùng HTTPS và TLS verify |
| 6 | RS thực hiện đúng client auth method, thường Basic |
| 7 | Không có plaintext secret trong application logs |
| 8 | Negative test với secret sai → AS từ chối |
| 9 | Introspection `active:false` → RS từ chối token |
| 10 | Audience/scope/object validation hoạt động |
| 11 | AS outage → fail closed theo policy |
| 12 | Có lịch rotation và owner chịu trách nhiệm |
| 13 | Canary/rolling restart không làm lộ secret |
| 14 | Audit truy cập secret và caller authentication failures |
| 15 | Runtime health/metrics không xuất credential |

### 11.1. Phân quyền introspection theo resource

Trong mô hình lý tưởng:

```text
orders-rs
    can introspect tokens intended for Orders
    cannot introspect arbitrary Billing tokens
    cannot revoke unrelated grants
    cannot mint user tokens

billing-rs
    can introspect Billing tokens
    cannot inspect Orders user metadata without explicit authorization
```

Không phải AS nào cũng hỗ trợ policy chi tiết ở mức này; khi không hỗ trợ, ghi rõ **rủi ro còn lại** và bù bằng network/credential separation, audience checks và monitoring.

## 12. Luân chuyển introspection client secret an toàn

**Rotation** nhằm thay secret cũ A bằng secret mới B mà không làm mất khả năng RS xác thực với AS.

### 12.1. Mô hình hai credential chồng lấp

Nếu AS hỗ trợ đồng thời A và B trong cửa sổ chuyển đổi:

```mermaid
sequenceDiagram
    autonumber
    participant S as Security / Secrets Manager
    participant AS as Authorization Server
    participant R1 as Orders RS replica 1
    participant R2 as Orders RS replica 2
    S->>AS: Đăng ký secret B (giữ A tạm thời)
    S->>R1: Cấp B qua kênh bảo vệ
    R1->>AS: Introspect với B
    AS-->>R1: Authenticated
    S->>R2: Cấp B
    R2->>AS: Introspect với B
    AS-->>R2: Authenticated
    S->>S: Xác minh mọi instance đã chuyển sang B
    S->>AS: Disable/revoke secret A
    R1->>AS: Introspect với B
    AS-->>R1: Authenticated
```

Quy trình:

1. **Inventory:** xác định client ID, issuer, replicas, môi trường, owner và cách RS nạp secret.
2. **Chuẩn bị secret B:** AS cho phép A/B cùng hiệu lực nếu capability hỗ trợ.
3. **Phân phối B:** qua vault/secret manager, không qua chat/ticket.
4. **Reload/rolling restart:** cập nhật RS để dùng B; không mặc định hot reload nếu bean HTTP client giữ secret cũ.
5. **Xác minh canary:** introspection với B, token active đúng policy, latency và 401/403 không tăng.
6. **Xác minh tất cả replicas:** region, deployment cũ, job, sidecar, fallback AS endpoints.
7. **Disable A:** chỉ sau khi bảo đảm không instance hợp lệ còn dùng A, trừ tình huống compromise cần disable khẩn.
8. **Theo dõi:** AS logs caller auth thất bại, RS error rate, request latency.
9. **Audit:** rotation ID, old-secret disabled time và evidence pass.

### 12.2. Nếu AS chỉ hỗ trợ một secret đang hiệu lực

Không được khẳng định zero-downtime rotation nếu AS không cho chồng lấp A/B. Cần:

- Kiểm tra AS có tạo **client registration mới** hoặc cơ chế credential rollover khác không.
- Lập kế hoạch thời điểm, canary, tác động tới availability và rollback.
- Có thể tạo caller ID mới cho B, rồi chuyển RS và tắt ID cũ nếu AS hỗ trợ.
- Nếu không có overlap, xác định cửa sổ lỗi introspection có thể xảy ra, dùng fail closed và truyền thông vận hành.
- Đánh giá cache còn hạn chỉ theo policy bảo mật; không dùng cache vô hạn để che lỗi rotation.

**Không đổi secret ở AS trước rồi để mọi RS tiếp tục dùng A mà không chuẩn bị chiến lược**.

### 12.3. Rotation với nhiều replica

```text
Replica 1: secret B
Replica 2: secret B
Replica 3: secret A (pod cũ chưa được restart)
AS: A disabled
```

Replica 3 gọi introspection có thể bị AS trả 401 dù token người dùng **đang active**. Cần rollout/readiness/metrics để nhận ra replica chưa cập nhật, tránh quy kết nhầm token người dùng hết hạn.

### 12.4. Không xoay cả hai đầu thiếu đồng bộ

Một bảng trạng thái:

| AS chấp nhận | RS đang dùng | Kết quả mong đợi |
| --- | --- | --- |
| A | A | OK |
| A+B | A | OK |
| A+B | B | OK |
| B | B | OK |
| B | A | **Caller authentication fail** |
| A | B | **Caller authentication fail** |

Với AS chỉ chấp nhận một secret, phải dùng quy trình được phép để thu hẹp hoặc quản lý downtime.

### 12.5. Secret bị lộ thì xử lý khác rotation định kỳ

Nếu A đã bị lộ, không chờ hết lịch rollout bình thường một cách máy móc:

1. Hạn chế nguồn rò rỉ và xác định ai có thể đọc secret.
2. Quyết định mức độ khẩn và phạm vi caller bị ảnh hưởng.
3. Disable A sớm nhất theo risk policy; có thể chấp nhận ngắt introspection tạm thời nếu cần.
4. Cấp B qua nguồn bảo vệ và cập nhật RS.
5. Audit introspection requests bằng caller ID A trước khi disable.
6. Đánh giá metadata/token nào đã bị truy vấn hoặc lộ thêm.
7. Kiểm tra secret mới không tiếp tục lọt vào cùng pipeline.
8. Theo dõi RS fail-closed và khôi phục availability an toàn.

**Rotation một introspection secret không tự revoke các access token mà AS đã cấp**. Nếu nghi token khác cũng bị lấy, xử lý token/grant incident riêng theo AS policy.

## 13. Bí mật lộ: threat model và tác động

### 13.1. Nếu chỉ lộ introspection secret

Attacker có thể:

- Thử mạo danh RS để gọi introspection từ nơi có network access.
- Hỏi trạng thái token mà họ đã có hoặc đoán được trong phạm vi AS cho phép.
- Thu thập token metadata nếu AS trả quá nhiều.
- Làm tăng tải AS nếu rate limiting kém.

Nhưng attacker **không tự có quyền gọi API bằng một raw token tùy ý** chỉ vì biết introspection secret. Họ vẫn cần access token hợp lệ/điều kiện route khác.

### 13.2. Nếu đồng thời lộ access token

Một kẻ có AT còn active và introspection secret có thể vừa thử API vừa hỏi AS. Nguy cơ của **AT** còn phụ thuộc scope/audience, expiration, revocation và DPoP/mTLS binding. Cần **revoke token AT riêng** nếu có khả năng compromise.

### 13.3. Nếu RS caller có quyền quá rộng

Nếu AS cấp cùng secret cho mọi RS, compromise một Orders replica có thể khiến attacker hỏi metadata của token dành cho Billing/HR/Admin. Đây là **blast radius do thiếu least privilege**, không phải vì RFC 7662 mặc định cho phép.

### 13.4. Biện pháp bổ sung

- Network egress/ingress restrictions tới AS.
- AS caller authorization theo resource.
- mTLS hoặc workload identity nếu thích hợp.
- Short rotation lifecycle theo policy.
- Rate limits, anomaly detection và AS audit.
- Không trả metadata không cần thiết cho RS.
- Tách secrets/identities giữa tenants/regions theo threat model.

## 14. Trường hợp lỗi 401: secret sai, hết hiệu lực hoặc sai phương thức

### 14.1. Ví dụ AS từ chối caller

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="oauth2-introspection"
Cache-Control: no-store
```

Đây là phản hồi **của AS tới Orders RS**. Nó có thể xảy ra khi:

- Client ID sai.
- Client secret sai hoặc đã được rotate/disable.
- AS đang chấp nhận credential khác.
- RS gửi Basic nhưng AS yêu cầu method khác.
- Secret có ký tự đặc biệt và custom encoder xử lý sai.
- RS đọc sai environment/profile hoặc vault secret version.
- Proxy HTTP client làm mất header Authorization.
- AS credential registration bị xóa hoặc thay quyền.

Không nên kết luận người dùng có Bearer token invalid chỉ từ HTTP 401 introspection.

### 14.2. Chẩn đoán theo thứ tự

1. Kiểm tra **AS endpoint** đang dùng có đúng môi trường/issuer không.
2. Kiểm tra **client ID** cấu hình là caller RS chứ không phải token issuing client.
3. Kiểm tra **AS registration** yêu cầu `client_secret_basic`, `private_key_jwt` hay mTLS.
4. Kiểm tra **secret version** đang được RS đọc, không in giá trị thô.
5. Kiểm tra lỗi có xuất hiện sau **rotation/deploy** không.
6. Kiểm tra **mọi replicas** hay chỉ một pod/region.
7. Kiểm tra proxy/network/TLS có thay đổi headers không.
8. Thử contract test trong môi trường **được ủy quyền** với token/credential synthetic.
9. Nếu secret bị nghi lộ, kích hoạt incident response, không chỉ retry.
10. Sau sửa lỗi, xác minh RS xử lý token active/inactive đúng, không fail open.

### 14.3. Không in secret để debug

Sai:

```java
// Không thực hiện:
log.info("introspectionSecret={}", clientSecret);
```

An toàn hơn:

```text
Introspection caller: orders-resource-server
Target AS (configured): https://auth.example
Secret version reference: secret-version-7
Last rotation operation: rotation-2026-12
Authentication result: AS 401 (caller authentication)
Credential value: REDACTED
```

Ngay cả `secret-version-7` có thể là thông tin nội bộ; chỉ hiển thị ở log có phân quyền.

## 15. Trường hợp lỗi 403: caller được nhận diện nhưng không đủ quyền

AS có thể giới hạn RS theo resource, token type, tenant hoặc access policy. Nếu credential đúng nhưng caller không được phép introspect token nào đó, AS có thể từ chối hoặc trả kết quả giới hạn theo chính sách.

Phải xác định qua **AS logs/contract**, không dựa vào một giả định rằng:

```text
AS 403 => token.scope is insufficient  // KHÔNG NHẤT THIẾT
```

Với API bên ngoài:

- Thiếu **`orders.read`** ở token active thường là **403 từ RS** do authorization.
- Thiếu quyền **caller introspection** là vấn đề **RS↔AS**, không phải user token scope.
- Không nâng quyền caller introspection lên admin để sửa lỗi.
- Nếu đúng policy AS chặn token ngoài audience, RS không nên tìm cách introspect qua credential quá rộng chỉ để đọc metadata.

## 16. Khi AS outage: secret đúng cũng không đủ

Introspection client secret có thể còn hoàn toàn hợp lệ trong khi AS, DNS, TLS proxy hoặc token store gặp lỗi.

### 16.1. Các loại lỗi

| Lỗi | Hệ quả | Cách vận hành |
| --- | --- | --- |
| Sai secret | AS caller authentication fail | Sửa config/rotate, không bỏ xác thực |
| Caller thiếu quyền | AS deny introspection | Rà lại policy AS–RS |
| AS HTTP 500/503 | Không xác minh được token mới | Timeout/bulkhead/circuit breaker, fail closed |
| DNS/network timeout | Không có response đáng tin | Retry có giới hạn, không cho ALLOW mặc định |
| TLS trust lỗi | Không xác thực được AS | Sửa trust/certificate, không tắt verification |
| JSON introspection lỗi | Không có metadata đúng schema | Không tạo principal |
| Cache `active:true` đã hết TTL | Không còn bằng chứng đủ mới | Revalidate hoặc từ chối |
| Local authoritative deny mới | Token bị chặn dù AS cache cũ active | Deny có ưu tiên |

### 16.2. Fail closed không đồng nghĩa luôn trả HTTP 401

Nếu token thật sự inactive, RS thường trả 401. Nhưng nếu AS mất kết nối và không có metadata hợp lệ, có thể cần trả **503 Service Unavailable** theo API policy để phản ánh dependency failure. Spring Security mặc định có thể ánh xạ exception theo filter/handler tùy phiên bản; 503 cần exception classification phù hợp.

**Dù trả 401 hay 503, không cấp quyền khi không có bằng chứng xác minh hợp lệ**. Đừng tạo principal admin giả khi AS lỗi.

### 16.3. Không reuse secret bằng fallback sang AS lạ

Một anti-pattern:

```text
AS_PRIMARY timeout
    -> retry POST token + RS client secret
       to https://introspection-backup-unverified.example
```

Nếu backup không phải AS endpoint được xác thực trong cấu hình trust, có thể rò cả raw token và secret. Chỉ dùng endpoints được AS/đơn vị vận hành công nhận, với TLS, caller auth và failover policy rõ.

## 17. Introspection caching và secret rotation

Cache introspection có hai loại state khác nhau:

1. **Token metadata cache**: token T `active=true`, `scope`, `aud`, `exp`...
2. **Caller credential state**: RS đang dùng secret version A hay B.

Không nhầm chúng với nhau.

### 17.1. Secret rotation không làm token cache invalid tự động

Thay `client-secret` ở RS không mặc định:

- Revoke AT đang active ở AS.
- Xóa metadata cache `active:true`.
- Thay đổi `audience`/`scope` của token.
- Ngăn stale cached allow sau AS revocation.

Nếu AS có policy trả metadata khác theo caller, đổi caller ID/permission cần xem xét **cache namespace/invalidation**; không tiếp tục dùng cache được tạo dưới một caller có quyền rộng hơn sau khi chuyển sang caller hẹp.

### 17.2. Cache key phải tính đến trusted context

Pseudocode:

```text
tokenFingerprint = HMAC(cacheSecretKey, rawToken)

cacheKey = (
    configuredIssuer,
    introspectionCallerOrResourceContext,
    tokenFingerprint
)

if authoritativeDenyOverlay.contains(cacheKey):
    DENY

metadata = cachedIntrospectionMetadataIfStillValid(cacheKey)
if metadata missing:
    metadata = introspectAtTrustedAS(rawToken, configuredCallerCredential)
```

Không dùng raw token làm metric label/log key. Không cho metadata lấy từ caller của Billing được dùng như kết luận authorization cho Orders.

### 17.3. Cache TTL và revocation

Nếu introspection trả `exp`:

```text
remaining = max(0, exp - trustedNowUnixSeconds - smallSkewMargin)
positiveCacheTtl = min(configuredMaxTtl, remaining)
```

Một access token có thể bị revoke sớm hơn `exp`. Vì vậy cache `active:true` quá lâu vẫn có rủi ro. Đáp ứng revoke-to-deny SLO có thể cần TTL ngắn, push invalidation hoặc authoritative deny overlay.

**Lỗi secret không phải lý do cho phép giữ cache active vô hạn**. Khi AS không thể xác minh mới, chỉ dùng cache **còn hạn đúng policy** hoặc fail closed.

## 18. Secret rotation phối hợp với revoke access token

Cần phân biệt hai hoạt động:

| Hành động | Đối tượng | Hiệu lực |
| --- | --- | --- |
| **Rotate introspection client secret** | Credential của RS khi gọi AS | Ngừng caller dùng secret cũ sau khi bị disable |
| **Revoke access token** | Credential OAuth dùng gọi API | AS xem token inactive theo policy |
| **Revoke refresh token/grant** | Khả năng phát token mới | Ngăn refresh/token issuance theo AS policy |
| **Rotate client secret của token-issuing OAuth client** | Credential dùng xin token | Ngừng client auth cũ; không tự revoke AT |
| **Rotate DPoP/mTLS key/cert** | Proof holder của sender-constrained token | Có thể cần cấp AT mới gắn key mới |

Nếu raw access token bị lộ, **chỉ rotate secret introspection không chặn attacker dùng token đó tại RS**. Phải đánh giá và revoke AT/RT/grant theo incident policy, đồng thời kiểm tra cache propagation ở RS.

Nếu introspection secret bị lộ, **chỉ revoke một AT** không làm credential RS→AS hết hiệu lực. Phải xử lý caller credential riêng.

## 19. Multi-resource và multi-issuer: tách secrets

Một tổ chức có:

```text
Orders RS  -> AS-A introspection
Billing RS -> AS-A introspection
HR RS      -> AS-B introspection
```

Khuyến nghị:

- Mỗi RS/workload có **caller ID và secret riêng** nếu AS hỗ trợ.
- Mỗi AS có endpoint và TLS trust được cấu hình tách.
- Không share secret giữa AS-A/AS-B.
- Chỉ routing tới endpoint được đăng ký; opaque token không tự mang issuer đáng tin.
- Cache token metadata namespace theo issuer/caller/resource.
- Introspection response được RS kiểm tra audience và scope theo API riêng.
- Tách production/staging.

### 19.1. Một RS nhận token nhiều AS

Khi RS hỗ trợ nhiều issuer, một **introspection credential** có thể chỉ hợp lệ ở một AS. Nếu thiết kế cần chọn introspector theo tenant/route, chỉ chọn từ **trusted registry**. Không nhận `X-Introspection-Url` hoặc `iss` do caller tự khai để gửi token+secret tới host tùy ý.

### 19.2. Shared secret làm tăng blast radius

Dùng chung caller credential có vẻ đơn giản:

```text
All RS -> AS using "shared-admin-client"
```

Nhưng compromise một instance có thể mở rộng quyền introspect sang token của nhiều API. Nguyên tắc quyền tối thiểu và audit theo caller riêng giúp giảm phạm vi sự cố và hỗ trợ rotation không ảnh hưởng toàn hệ thống.

## 20. Lưu secret trong HTTP client, TLS termination và proxy

### 20.1. Cấu hình HTTP client có thể chứa secret ở memory

Dù không commit secret lên Git, một bean HTTP client vẫn có credential trong memory:

- Heap dump có thể chứa chuỗi secret.
- Debugger có quyền process có thể xem biến.
- Error reporter có thể gửi context ra ngoài.
- Container runtime admin có thể đọc environment variables.
- Proxy có thể log outbound Authorization header nếu cấu hình sai.

Vì vậy cần **least privilege trên process, dump, debug và monitoring**, không chỉ mã hóa file cấu hình.

### 20.2. Reverse proxy của AS

Nếu AS nằm sau proxy:

```text
Spring RS --TLS--> AS Gateway --protected internal channel--> AS
```

Gateway AS có thể nhìn header `Authorization: Basic ...` và body `token=...`. Phải:

- Redact Basic Authorization và raw token ở gateway logs.
- Không follow redirect sang host không đáng tin.
- Bảo vệ gateway→AS channel và trust boundaries.
- Đặt rate limit/concurrency và audit caller ID.
- Không expose introspection response metadata không cần thiết.

### 20.3. Không được tin forwarded header để chọn AS

`X-Forwarded-Host`/`X-Forwarded-Proto` từ request client tới RS không được dùng để xây dựng AS introspection URL. Endpoint AS phải được pin ở config/tin cậy.

## 21. Mã mẫu an toàn: không hiển thị secret trong health/debug

Một actuator/diagnostics endpoint không nên trả:

```json
{
  "introspectionUri": "https://auth.example/oauth2/introspect",
  "clientId": "orders-resource-server",
  "clientSecret": "REAL_SECRET_HERE"
}
```

Một bản trạng thái an toàn hơn, nếu thực sự cần:

```json
{
  "oauthResourceServer": "opaque",
  "introspectionConfigurationPresent": true,
  "lastDependencyCheck": "SUCCESS",
  "callerIdentity": "orders-resource-server",
  "secretValue": "REDACTED"
}
```

Ngay cả client ID/endpoint AS có thể được coi là metadata nội bộ; quyết định mức công khai theo quyền của caller.

### 21.1. Đừng dùng `toString()` cho toàn bộ config

Một object cấu hình custom có trường `clientSecret` dễ bị Lombok `@ToString` hoặc logging trực tiếp làm lộ secret.

Sai:

```java
// Không dùng cách này:
log.info("OAuth introspection config = {}", configuration);
```

Thay:

```java
log.info(
    "Opaque introspection configured for callerId={} targetHost={}",
    safeCallerId,
    configuredTrustedAsHost
);
```

**Không log secret, Basic header, raw Bearer token hoặc full request body**. Nếu cần secret version, dùng reference đã được phép, không in giá trị.

## 22. Kiểm thử cấu hình và credential

Nên tách ít nhất ba tầng test.

### 22.1. Cấu hình property và secret injection

Kiểm tra:

- `introspection-uri`, `client-id` và `client-secret` nhận đúng profile.
- Secret injection từ vault/env thật sự có hiệu lực ở runtime.
- Nếu secret thiếu, cấu hình **không âm thầm tạo principal cho mọi token**.
- Runtime không in secret ở startup/debug.
- Staging/prod credential không bị dùng nhầm.
- Secret source có RBAC phù hợp và rotation strategy.

### 22.2. Contract test với AS giả lập

Dùng endpoint mock trong môi trường test được ủy quyền:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth-mock.test
Authorization: Basic <synthetic-test-credentials>
Content-Type: application/x-www-form-urlencoded

token=opq_SYNTHETIC_TEST_TOKEN
```

AS mock kiểm tra:

1. Có Basic Authorization theo hợp đồng.
2. RS dùng ID/secret **synthetic test**, không phải credential production.
3. HTTP request dùng POST và đúng encoding.
4. Token form parameter được gửi tới đúng endpoint.
5. Sai secret → AS trả 401.
6. Đúng secret + token active → AS trả metadata.
7. Đúng secret + token inactive → `active:false`.
8. AS 500/timeout → RS không cấp quyền.

### 22.3. End-to-end security test

Gọi protected Orders route với token synthetic:

- Token active, đúng audience và `orders.read` → xét tiếp domain authorization.
- Active, sai audience → từ chối.
- Active, thiếu scope → 403.
- Active, đúng scope nhưng khác tenant → từ chối.
- Token revoked → 401.
- AS timeout + cache hết hạn → không ALLOW.
- Rotation A→B → chỉ B hoạt động sau khi A bị disable.
- Multi-replica → mọi instance dùng B.
- AS 401 do secret cũ → không đổ lỗi nhầm thành token của user hết hạn.

**Một test chỉ mock `OpaqueTokenIntrospector` trả principal không kiểm tra đường HTTP Basic và secret thực tế**. Ngược lại, một test chỉ gửi POST introspection thành công chưa kiểm tra route/object authorization.

## 23. Ma trận kiểm thử chuyên sâu

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| 01 | Cấu hình thiếu `introspection-uri` | Startup/validation hoặc bảo vệ route không được bypass |
| 02 | Cấu hình thiếu `client-id` | Không tự mạo danh client vô danh trong route bảo vệ |
| 03 | Cấu hình thiếu `client-secret` | Không có giả định credential rỗng được phép |
| 04 | Secret lấy từ vault đúng identity | RS introspection được xác thực |
| 05 | Secret nằm trong `application.yml` đã commit | Secret scanning chặn |
| 06 | Secret trong container image | Supply-chain check phát hiện |
| 07 | Secret trong CI stdout | Log redaction check phát hiện |
| 08 | Secret trong Actuator `/env` | Endpoint bảo vệ/mask theo policy |
| 09 | Secret trong `toString()` config | Logging test chặn |
| 10 | Introspection URL dùng HTTP ngoài môi trường dev | Security config review chặn |
| 11 | TLS certificate AS sai hostname | RS từ chối, không tắt TLS verify |
| 12 | AS URI do caller HTTP tự khai | RS không gửi token/secret tới URL đó |
| 13 | AS redirect tới host khác | Không rò Basic header hoặc token |
| 14 | Caller ID sai | AS từ chối |
| 15 | Caller secret sai | AS từ chối |
| 16 | Caller secret hết hạn/đã rotate | AS 401, RS fail closed |
| 17 | AS yêu cầu mTLS nhưng RS gửi Basic | Test phát hiện method mismatch |
| 18 | AS yêu cầu `private_key_jwt` | Cấu hình/custom introspector đúng profile |
| 19 | AS dùng `client_secret_post` trong contract | Không dùng default Basic rồi bỏ kiểm tra |
| 20 | Client secret chứa ký tự đặc biệt | Encoding Basic đúng theo thư viện/hợp đồng |
| 21 | AS trả HTTP 200 + `active:true` | RS kiểm tra aud/scope/object |
| 22 | AS trả HTTP 200 + `active:false` | Token bị từ chối |
| 23 | AS trả HTTP 200 + `active:"true"` | Không ép kiểu thành active |
| 24 | AS trả thiếu `active` | Không tạo authenticated principal |
| 25 | AS trả token sai audience | Orders từ chối |
| 26 | Token scope `orders.readall` khác `orders.read` | Exact scope check từ chối |
| 27 | Đúng scope nhưng tenant khác | Domain policy từ chối |
| 28 | AS 401 do caller secret nhưng token có thể active | Không báo nhầm user token revoked |
| 29 | AS 403 do caller không có quyền introspect | Không nâng quyền caller admin |
| 30 | AS 500 | RS không fail open |
| 31 | AS timeout | RS không tự coi token active |
| 32 | TLS trust fail | Không gửi credential qua kết nối không tin cậy |
| 33 | Network proxy ghi Basic header | Redaction test phát hiện |
| 34 | AS introspection caller có quyền xem Billing tokens | Least-privilege review phát hiện |
| 35 | Secret Orders bị dùng ở Billing RS | Credential isolation test phát hiện |
| 36 | AS dev secret bị dùng prod | Caller/issuer mismatch được phát hiện |
| 37 | Rotation AS chấp nhận A+B, RS dùng A | Hoạt động theo window |
| 38 | Rotation AS chấp nhận A+B, RS dùng B | Hoạt động theo window |
| 39 | A disabled, replica vẫn dùng A | 401 caller auth, rollout alert |
| 40 | A disabled, tất cả RS dùng B | Introspection tiếp tục thành công |
| 41 | Secret Manager cập nhật nhưng process env cũ | Reload/restart policy được kiểm thử |
| 42 | Secret B bị inject nhưng custom introspector giữ A | Test phát hiện wiring/caching config |
| 43 | AS chỉ cho một secret, không overlap | Không hứa zero-downtime, có kế hoạch rollback |
| 44 | Secret A bị lộ trong logs | Disable/rotate theo incident policy |
| 45 | Secret rotation không revoke AT | Test phân biệt hai lifecycle |
| 46 | Token AT bị lộ nhưng secret intact | Revoke AT riêng, RS denial được xác minh |
| 47 | Cache `active:true` quá `exp` | Cache không kéo dài token |
| 48 | Revoke AT khi cache còn active | Đo revoke-to-deny SLO |
| 49 | Old introspection active đến sau deny event | Deny mới vẫn thắng |
| 50 | AS outage + cache expired | RS không ALLOW |
| 51 | Token cache thuộc issuer A dùng cho B | Không dùng chéo context |
| 52 | Token cache theo caller cũ có quyền rộng | Invalidate/tách namespace khi đổi caller |
| 53 | Multi-resource RS share một admin credential | Security review cảnh báo blast radius |
| 54 | AS introspection response metadata chứa PII không cần thiết | Data minimization áp dụng |
| 55 | HTTP response gửi raw token/Basic secret | Redaction test chặn |
| 56 | Audit log secret rotation chứa old secret | Redaction test chặn |
| 57 | Test fixture chứa credential production | Test setup bị chặn |
| 58 | RS không còn secret do vault outage | Fail closed, không tạo principal giả |
| 59 | Client cố dùng RS client ID/secret để gọi protected Orders API | Không tự thành bearer user credential |
| 60 | AS 200 + active true nhưng DPoP-bound thiếu proof | RS từ chối theo sender constraint |
| 61 | mTLS-bound token gửi với cert khác | RS từ chối binding mismatch |
| 62 | RS log raw `Authorization: Bearer ...` | Security test phát hiện |
| 63 | HTTP client retries vô hạn khi AS 401 | Backoff/alert, không storm |
| 64 | Secret A rollback sau khi đã được đánh dấu compromised | Security policy ngăn reuse |
| 65 | Một AS caller có quyền revoke dù chỉ cần introspect | Least-privilege check chặn |
| 66 | Spring Boot custom introspector thay auto-config nhưng không dùng secret đã khai | Contract test phát hiện |
| 67 | Một RS trả 200 healthy nhưng introspection credential sai | Health readiness và business auth metrics phản ánh vấn đề |
| 68 | Token/secret được gửi tới redirect bất ngờ | HTTP client không forward credential ngoài trust |
| 69 | Reverse proxy AS log body `token=...` | Sensitive data redaction |
| 70 | Incident controller báo đã rotate nhưng pod cũ chưa chuyển B | Multi-replica verification phát hiện |

Các test phải dùng **synthetic tokens và test credentials** trên endpoint được phép. Không gửi token/secret thật tới mock server hoặc công cụ công khai để “thử xem còn hoạt động không”.

## 24. Runbook chẩn đoán theo triệu chứng

### 24.1. Mọi request vào Orders trả 401 ngay sau deploy

**Khả năng:** RS client secret sai, AS URI sai, Spring custom introspector không nhận config, hoặc mọi token thật sự inactive.

Thứ tự:

1. Xem metrics AS introspection **caller authentication 401**.
2. Kiểm tra client ID, secret version reference và deployment revision **không in secret**.
3. Kiểm tra AS URI/môi trường.
4. Kiểm tra runtime config binding và custom `OpaqueTokenIntrospector`.
5. Dùng test token an toàn/AS logs để phân biệt caller auth với token status.
6. Khôi phục credential đúng, vẫn giữ fail closed.

### 24.2. Một pod lỗi 401, pod khác bình thường

**Khả năng:** rolling rotation chưa hoàn tất; pod cũ giữ secret A.

Xử lý:

- So deployment/secret revision, không so plaintext secret qua log.
- Kiểm tra pod restart/hot reload semantics.
- Draining/restart instance cũ theo quy trình.
- Xác minh toàn bộ replicas với B trước khi xác nhận rotation hoàn tất.
- Không bật lại A đã compromised chỉ để một pod cũ hoạt động.

### 24.3. AS trả 403 chỉ với token thuộc một resource

**Khả năng:** caller Orders không có quyền introspect token của Billing/tenant khác, hoặc policy AS lọc metadata.

Cần kiểm tra đúng resource/audience. **Không tăng quyền caller lên toàn bộ tokens** nếu token vốn không nên được Orders nhận.

### 24.4. Latency introspection tăng sau bật audit

**Khả năng:** AS overload, thêm network hop, tracing chậm hoặc connection pool hạn chế.

Cách xử lý:

- Đo connect/response latency, AS status và QPS.
- Xem HTTP client pool/bulkhead.
- Áp cache TTL hữu hạn đúng `exp` và revocation SLO nếu phù hợp.
- Giới hạn retry, tối ưu AS capacity.
- Không bỏ xác thực hoặc dùng cache vô hạn.

### 24.5. Rotate secret thành công nhưng token đã revoke vẫn gọi được API

**Khả năng:** **hai vấn đề độc lập**. Secret rotation chứng minh RS có thể xác thực với AS; nhưng RS vẫn giữ cache `active:true` hoặc gateway bypass.

Xử lý:

- Xem AS token state.
- Kiểm tra cache TTL/invalidation và route thật.
- Kiểm tra mọi Resource Server/region.
- Đo revoke-to-deny, không dùng secret rotation là bằng chứng token inactive.

## 25. Bài thực hành từ cấu hình đến rotation

Bối cảnh:

```text
Spring Orders Resource Server:
  https://api.orders.example

Authorization Server:
  https://auth.example

Introspection caller:
  orders-resource-server

Resource audience:
  https://api.orders.example

Route:
  GET /api/orders/{id} => orders.read
```

### Thực hành 1 — Cấp caller credential

Đăng ký `orders-resource-server` ở AS với đúng client auth method và permission introspection. Lưu secret trong kho được phân quyền; ghi reference để deploy.

### Thực hành 2 — Cấu hình Spring Boot

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example/oauth2/introspect
          client-id: orders-resource-server
          client-secret: ${OAUTH_INTROSPECTION_CLIENT_SECRET}
```

### Thực hành 3 — Test token hợp lệ

AS mock hoặc AS dev trả `active:true`, `aud` Orders, `scope=orders.read`. RS tiếp tục kiểm tra quyền đối với `ord-123`; chỉ trả 200 nếu domain policy cho phép.

### Thực hành 4 — Test caller secret sai

Cố tình dùng secret synthetic sai trong test. AS phải từ chối caller; RS **không tạo principal hợp lệ**. Theo dõi metrics gọi AS 401 thay vì báo mọi user token revoked.

### Thực hành 5 — Test wrong audience

AS trả `active:true` nhưng `aud` Billing. **Orders phải từ chối** ngay cả khi secret của RS vẫn đúng và token có `orders.read`.

### Thực hành 6 — Test outage

Giả lập AS timeout. Nếu cache hợp lệ theo policy không có, RS **không ALLOW**. Xác minh lỗi dependency được ghi riêng, không log secret.

### Thực hành 7 — Test rotation A→B

1. AS cấp B và giữ A trong overlap window (nếu hỗ trợ).
2. Canary RS dùng B.
3. Rollout B đến mọi replica.
4. Xác minh introspection và API policies.
5. Disable A.
6. Giả lập pod cũ dùng A và quan sát AS caller-auth 401.
7. Xác minh không có plaintext secret trong logs/metrics.

### Thực hành 8 — Test secret leak

Giả lập **test credential** bị ghi vào mock log. Detector phải alert bằng reference/fingerprint; quy trình disable/rotate, thu dọn bản sao và audit phải chạy mà không đưa credential thật vào ticket.

### Thực hành 9 — Test revoke token khác lifecycle

Giữ B hợp lệ cho RS nhưng revoke một AT. Introspection mới trả `active:false`, RS từ chối token cũ. Đây là bằng chứng **AS token state**, khác với bằng chứng rotation của secret.

### Thực hành 10 — Kết luận bằng bằng chứng

Đối chiếu:

- RS caller auth hoạt động với B.
- A đã bị disable theo policy.
- Không có pod/region nào còn phụ thuộc A.
- Token active và inactive được phân biệt đúng.
- RS kiểm tra audience/scope/object.
- Secret không bị rò ở log, config, CI.
- Lỗi AS khiến RS fail closed.
- Revoke-to-deny đạt mục tiêu.

## 26. Checklist production cho introspection client secret

1. **Định nghĩa rõ credential:** secret của RS khi gọi AS, không phải access token hay secret SPA.
2. **Đăng ký caller RS riêng** ở AS và dùng đúng authentication method.
3. **Giới hạn quyền introspection** theo resource/client/issuer khi AS hỗ trợ.
4. **Không dùng AS admin secret** cho nhiệm vụ introspection thông thường.
5. **Cấu hình đúng ba property** `introspection-uri`, `client-id`, `client-secret`.
6. **Tách môi trường** development, staging, production và tách secrets theo RS.
7. **Lấy secret từ nguồn quản lý bảo mật**, không hardcode/commit.
8. **Bảo vệ runtime/environment/secret mounts**, RBAC và encryption at rest.
9. **TLS hostname/certificate verification** phải hoạt động, không gửi credential qua HTTP.
10. **Không cho request/opaque token chỉ định AS endpoint**; tránh SSRF/token exfiltration.
11. **Không tự dựng Basic header thiếu encoding chuẩn**; dùng HTTP client được kiểm thử.
12. **Không forward Basic secret theo redirect** ra khỏi AS tin cậy.
13. **Custom introspector phải dùng credential đúng**, không bypass Boot auto-config mà quên secret.
14. **Phân biệt caller auth 401/403 với `active:false`** của token.
15. **Không fail open** khi AS outage, TLS error hoặc cache expired.
16. **Áp timeout/retry/bulkhead** phù hợp latency/SLO.
17. **Không log secret, Basic header, raw Bearer token** hoặc toàn bộ request introspection.
18. **Bảo vệ Actuator/debug/config dump** và secret version references.
19. **Kiểm tra audience/scope/tenant/object** sau khi token được introspect.
20. **Có caching hữu hạn và revocation-aware policy** nếu cần tăng throughput.
21. **Rotation A→B có overlap/rollout plan** theo capability AS.
22. **Không giả định secret tự hot reload** khi Kubernetes Secret/env thay đổi.
23. **Theo dõi mọi replica/region** và AS caller-auth failures khi rotation.
24. **Có emergency secret compromise playbook**, không dùng lại A đã lộ.
25. **Không nhầm secret rotation với token revocation**.
26. **Kiểm thử HTTP contract thật** với synthetic credentials ngoài mock `Authentication`.
27. **Phân tách multi-issuer/multi-RS caller identities** và cache namespaces.
28. **Audit quá trình cấp/đọc/rotate/disable secret** và giới hạn retention.
29. **Đo revoke-to-deny SLO** của access token độc lập với sự tồn tại secret.
30. **Review lại với phiên bản Spring Security và AS cụ thể** trước production.

**Kết luận:** Trong **Spring Boot Resource Server sử dụng opaque access token**, `client-secret` dưới `spring.security.oauth2.resourceserver.opaquetoken` là credential **để Resource Server xác thực với Authorization Server khi gọi RFC 7662 introspection endpoint**. Nó bảo vệ một trust boundary quan trọng: AS chỉ cung cấp metadata token cho caller được nhận diện và được phép truy vấn. Cấu hình thành công secret **không tự khiến token active**, **không thay audience/scope/object authorization** và **không tự đảm bảo revoke hay cache correctness**. Một triển khai an toàn cần **secret management, TLS, quyền tối thiểu, rotation A→B, observability không lộ credential, fail closed và kiểm thử end-to-end** để xác minh đúng cả quan hệ RS→AS lẫn quyền mà token cấp tại RS.

### Tài liệu tham khảo

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** client authentication, confidential/public client, access và refresh token.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** Bearer token trong request Resource Server và error handling.
- **RFC 7662 — OAuth 2.0 Token Introspection:** protected introspection endpoint, caller auth, `active` và token metadata.
- **RFC 7009 — OAuth 2.0 Token Revocation:** thu hồi access/refresh token và ngữ nghĩa kết quả.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** audience/resource của token.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** phương án client mTLS và token binding.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** sender-constrained access tokens.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** nguyên tắc bảo vệ token/refresh token.
- **RFC 9701 — OAuth 2.0 Token Introspection with JWT Response:** profile phản hồi JWT introspection nếu AS và RS sử dụng.
- **Spring Security Reference — OAuth 2.0 Resource Server / Opaque Tokens:** introspection configuration và `OpaqueTokenIntrospector`.
- **Spring Boot Reference — OAuth 2.0 Resource Server Auto-configuration:** các property `spring.security.oauth2.resourceserver.opaquetoken`.
- **OWASP Secrets Management Cheat Sheet:** cấp phát, phân quyền, lưu trữ và rotation secrets.
- **OWASP Logging Cheat Sheet:** tránh lộ secrets/token qua logs và tracing.
- **OWASP API Security Top 10:** resource authorization và kiểm soát quyền ở API.
