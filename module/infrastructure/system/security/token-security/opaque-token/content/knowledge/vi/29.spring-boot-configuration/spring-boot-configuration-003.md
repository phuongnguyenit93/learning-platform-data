# Introspection client ID

## 1. Introspection client ID giải quyết vấn đề gì?

Khi xây dựng **OAuth 2.0 Resource Server (RS)** với **opaque access token**, ứng dụng thường không thể tự giải mã token để xác định người dùng, scope, audience hoặc thời hạn. Nó phải gửi token đến một **Authorization Server (AS)** đáng tin cậy qua **token introspection endpoint** theo RFC 7662.

Trong Spring Boot, cấu hình thường gặp:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: orders-api-introspector
          client-secret: ${OAUTH_INTROSPECTION_CLIENT_SECRET}
~~~

Ở đây, **`client-id` là định danh mà Orders Resource Server dùng khi xác thực với AS để được phép gọi introspection**. Nó **không phải** là user ID, subject của token, scope, audience hay mặc nhiên là `client_id` của ứng dụng người dùng đã xin access token.

Client ID giúp AS nhận ra *ai đang hỏi về trạng thái token*; kết hợp phương thức xác thực client (ví dụ HTTP Basic với secret) và policy tại AS, nó giúp AS chỉ trả thông tin cho bên được phép.

**Chú ý:** client ID thường là *identifier*, **không phải bí mật tự nó**. **Client secret, private key hoặc chứng chỉ dùng để xác thực mới là credential cần bảo vệ**. Chỉ có client ID mà không có bằng chứng xác thực phù hợp không được cấp quyền introspect token tùy ý.

Bài nằm trong chương **Spring Boot configuration** của module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`, tập trung cách cấu hình và vận hành **introspection client ID** khi RS xác minh opaque access token. Các nội dung liên quan bao gồm RFC 7662, so sánh opaque/JWT, scope, audience, expiration, revocation, caching và fail-closed behavior.

### 1.1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vai trò của `introspection client ID` và mối quan hệ với `client-secret` trong Spring Boot.
2. Phân biệt **RS introspection caller** với **OAuth client nhận token**, `sub`, `aud` và `iss`.
3. Đăng ký đúng một danh tính introspection ở AS, cấp quyền tối thiểu, bảo vệ secret và cấu hình TLS.
4. Đọc chính xác HTTP 200/401/403 từ AS và `active:true/false` để không xác thực nhầm token.
5. Tổ chức cấu hình theo environment, tenant, RS và chính sách xoay vòng credential.
6. Viết integration tests chứng minh caller authentication, audience/scope policy và fail-closed operation.

## 2. Hai `client_id` xuất hiện trong một luồng: tuyệt đối không đánh đồng

Trong thực tế, **cả OAuth client xin token và RS gọi introspection đều có thể có client ID**. Chúng phục vụ các quan hệ khác nhau.

| Khái niệm | Ví dụ | Ai là chủ sở hữu? | Được dùng ở đâu? |
| --- | --- | --- | --- |
| **OAuth client ID của ứng dụng người dùng** | `shop-web` | Ứng dụng được đăng ký để xin authorization/access token | Authorization/token endpoint, có thể xuất hiện trong token metadata |
| **Introspection client ID của RS** | `orders-api-introspector` | Orders Resource Server hoặc identity đại diện RS | RS xác thực với AS tại introspection endpoint |
| **Subject `sub`** | `user-42` | Chủ thể mà token đại diện | RS dùng theo hợp đồng để kiểm tra quyền chủ thể |
| **Audience `aud`** | `https://api.example.com/orders` | API/resource được token dành cho | RS so với expected audience |
| **Issuer `iss`** | `https://auth.example.com` | AS phát hành token | RS xác minh token thuộc AS đã tin cậy |
| **Scope `scope`** | `orders.read orders.write` | Tập quyền AS cấp cho token | RS quyết định action-level authorization |
| **Configured introspection secret** | Secret lấy từ runtime vault | RS và AS biết/xác minh theo client-auth method | Bằng chứng RS là caller được phép introspect |

Một AS có thể lưu thông tin:

~~~text
Token T1 được AS cấp bởi grant:
    original_oauth_client_id = shop-web
    subject = user-42
    audience = Orders API
    scopes = orders.read

Orders RS khi cần xác minh T1:
    introspection_caller_client_id = orders-api-introspector
    introspection_caller_secret = [PROTECTED]
~~~

Khi AS trả metadata `client_id: "shop-web"`, điều này mô tả **OAuth client mà access token đã được cấp cho**; nó **không phải bằng chứng** rằng request introspection đã được gửi bởi `shop-web`.

### 2.1. Sai lầm phổ biến

~~~text
spring.security.oauth2.resourceserver.opaquetoken.client-id = shop-web
~~~

Cấu hình này **không tự động đúng** chỉ vì `shop-web` là client xin token. Nó chỉ hợp lệ nếu AS và kiến trúc thực sự đăng ký `shop-web` làm **caller được phép introspect**, với phương thức xác thực phù hợp và ranh giới quyền rõ ràng. Thông thường RS nên có **danh tính riêng** để không chia sẻ credentials của web client.

### 2.2. OAuth Login client registration cũng là cấu hình khác

Trong Spring Boot, một ứng dụng web OAuth client có thể sử dụng:

~~~yaml
spring:
  security:
    oauth2:
      client:
        registration:
          shop-web:
            client-id: shop-web
            client-secret: ${SHOP_WEB_OAUTH_CLIENT_SECRET}
~~~

Cấu hình `spring.security.oauth2.client.registration.*` phục vụ **vai trò OAuth client** (ví dụ authorization code/login hoặc authorized clients), **không mặc nhiên cấu hình RS opaque token introspection**. Resource Server sử dụng nhánh `spring.security.oauth2.resourceserver.opaquetoken.*`.

Một ứng dụng có thể đóng cả hai vai trò, nhưng **credentials, quyền và vòng đời** của hai vai trò vẫn cần đánh giá riêng.

## 3. Luồng HTTP introspection và vị trí của client ID

~~~mermaid
sequenceDiagram
    autonumber
    participant U as User
    participant C as OAuth client shop-web
    participant AS as Authorization Server
    participant RS as Orders Resource Server
    U->>C: Thực hiện thao tác đọc đơn
    C->>AS: OAuth grant/authorization flow
    AS-->>C: Opaque access token T1 (aud=Orders)
    C->>RS: GET /orders/123 + Authorization: Bearer T1
    RS->>AS: POST introspect T1 + client credentials của orders-api-introspector
    AS->>AS: Xác thực caller, phân quyền introspection, kiểm tra T1
    AS-->>RS: active, aud, scope, exp và metadata được phép
    RS->>RS: Kiểm tra active, issuer/aud, scope và ACL
    RS-->>C: Kết quả nếu token và quyền hợp lệ
~~~

Với cách xác thực client bằng **HTTP Basic**, một request minh họa:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <base64-of-registered-RS-id-and-secret>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<opaque-access-token>&token_type_hint=access_token
~~~

**Hai loại credential tồn tại trong cùng request:**

- Trong `Authorization: Basic ...`: credential của **RS gọi AS**.
- Trong form field `token=...`: access token của **OAuth client đang cần được RS xác minh**.

AS không nên coi một trong hai là thay thế cho cái kia. Nếu RS gọi bằng credential sai, AS phải từ chối quyền introspection, **không phải trả "token inactive" để che một lỗi cấu hình phía RS**.

### 3.1. Basic không phải mã hóa

HTTP Basic truyền một giá trị được encode (Base64) từ định danh và secret theo cú pháp Basic; **Base64 không phải mã hóa**. Cần HTTPS/TLS tin cậy và bảo vệ header khỏi logging, traces, proxies và debugger.

Không dùng Basic credentials để gọi AS qua HTTP plaintext hoặc tắt xác minh certificate chỉ nhằm khắc phục một lỗi TLS.

### 3.2. Introspection client ID không nằm trong URL

**Sai thiết kế**:

~~~http
GET /oauth2/introspect?client_id=orders-api-introspector&client_secret=super-secret&token=T1 HTTP/1.1
Host: auth.example.com
~~~

Query string có thể vào access logs, browser history hoặc monitoring. RFC 7662 định nghĩa request introspection dạng **HTTP POST** với form token và cơ chế authentication của caller; không đặt raw client secret và token trong URL để “dễ debug”.

### 3.3. Ví dụ response introspection

~~~json
{
  "active": true,
  "iss": "https://auth.example.com",
  "aud": ["https://api.example.com/orders"],
  "client_id": "shop-web",
  "sub": "user-42",
  "scope": "orders.read",
  "token_type": "Bearer",
  "exp": 1893456000
}
~~~

**`client_id: "shop-web"` là metadata của token**, không phải id `orders-api-introspector` mà RS đã dùng để gọi endpoint. Các trường ngoài `active` là **tùy chọn theo RFC 7662**, nhưng AS–RS có thể quy định chúng bắt buộc để bảo đảm chính sách.

### 3.4. Response `active:false` không phải caller-authentication failure

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"active": false}
~~~

Trong ví dụ này, **RS đã được AS chấp nhận gọi introspection** và AS trả rằng token **không active**. Đây là trạng thái token, khác với AS HTTP 401 vì RS dùng client ID/secret sai.

### 3.5. Không coi metadata optional là bảo đảm mặc định

RFC 7662 mô tả `active` và metadata tùy chọn. Nếu RS yêu cầu `aud`, `iss` hay `exp`, phải có **hợp đồng rõ ràng**: nhận trường đó từ AS, hoặc một bảo đảm tương đương có thể chứng minh được theo caller/endpoint context. Khi thiếu trường quan trọng, **không tự suy ra token được cấp cho mọi audience hay luôn còn hạn**.

## 4. Spring Boot binding: ba thuộc tính cơ bản

Ví dụ dùng cấu hình tự động của Spring Boot Resource Server:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: ${OAUTH_INTROSPECTION_CLIENT_ID}
          client-secret: ${OAUTH_INTROSPECTION_CLIENT_SECRET}
~~~

| Property | Vai trò | Không dùng để làm gì |
| --- | --- | --- |
| `introspection-uri` | URL endpoint AS chấp nhận yêu cầu introspection | Không phải mặc định là URL issuer `iss` hoặc token endpoint |
| `client-id` | ID đăng ký của **RS introspection caller** | Không phải `sub` hay `aud`, không phải token owner mặc định |
| `client-secret` | Secret dùng cùng ID cho phương thức xác thực mà AS hỗ trợ | Không phải access token, không đưa vào frontend hoặc logs |

Trong cấu hình property-based thông dụng, Spring Boot/Spring Security sử dụng các giá trị này để thiết lập introspector thực hiện HTTP call tới AS. Mặc định phổ biến là **client credentials theo HTTP Basic**; nếu AS dùng mTLS, JWT assertion hoặc phương thức đặc thù, không được giả định chỉ ba properties trên sẽ tự thiết lập phương thức đó.

### 4.1. Environment variables

Ví dụ cấu hình biến môi trường cho một RS:

~~~text
OAUTH_INTROSPECTION_CLIENT_ID=orders-api-introspector
OAUTH_INTROSPECTION_CLIENT_SECRET=<secret-resolved-at-runtime>
~~~

Đây là **placeholder minh họa**; không lưu file `.env` chứa production secret trong repository hoặc CI artifact. Secret manager, mounted secret hoặc managed identity có thể hỗ trợ cung cấp giá trị tại runtime tùy nền tảng.

Spring Boot cũng có cơ chế ánh xạ trực tiếp các thuộc tính sang biến môi trường, ví dụ:

~~~text
SPRING_SECURITY_OAUTH2_RESOURCESERVER_OPAQUETOKEN_CLIENT_ID
SPRING_SECURITY_OAUTH2_RESOURCESERVER_OPAQUETOKEN_CLIENT_SECRET
SPRING_SECURITY_OAUTH2_RESOURCESERVER_OPAQUETOKEN_INTROSPECTION_URI
~~~

Hãy chọn **một nguồn cấu hình có quản trị** theo từng environment, tránh chồng chéo overrides ngoài kiểm soát.

### 4.2. Không hardcode secret

**Không dùng**:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          client-id: orders-api-introspector
          client-secret: real-production-secret-goes-here
~~~

Với secret thật, file bị commit, gửi qua chat, dán vào ticket hoặc được build vào image có thể tạo đường rò credential. **Client ID** thường ít nhạy cảm hơn, nhưng vẫn nên giới hạn thông tin topology nội bộ không cần công bố.

### 4.3. Dependency tối thiểu theo starter

Với Spring Boot project có dependency management phù hợp:

~~~gradle
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-oauth2-resource-server'
}
~~~

Đây là ví dụ **Gradle Groovy DSL**, không pin phiên bản riêng vì nên để Spring Boot dependency management quản lý các thư viện tương thích. Cần kiểm tra theo phiên bản Spring Boot/Spring Security thực tế, nhất là khi ứng dụng vừa dùng OAuth Login vừa làm RS.

### 4.4. Profile development khác production

Một môi trường development có thể dùng AS giả lập và ID riêng:

~~~yaml
# application-dev.yml: chỉ URL/ID test, không chứa secret thật.
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.dev.example.test/oauth2/introspect
          client-id: orders-api-dev-introspector
          client-secret: ${OAUTH_INTROSPECTION_CLIENT_SECRET}
~~~

Không cho một developer dùng **production RS introspection secret** để truy vấn token thử. Tách AS registrations và credentials theo môi trường giảm blast radius khi laptop, build log hoặc secrets dev bị lộ.

## 5. Đăng ký introspection client tại Authorization Server

Thêm `client-id` vào `application.yml` **không tự tạo đăng ký client ở AS**. AS phải biết danh tính này, cách xác thực và quyền được phép gọi introspection.

Một hồ sơ cấu hình giả định tại AS:

~~~yaml
# MÔ HÌNH MINH HỌA của AS, không phải cú pháp chuẩn OAuth.
introspection_callers:
  - id: orders-api-introspector
    environment: production
    authentication_method: client_secret_basic
    allowed_endpoint: /oauth2/introspect
    allowed_token_issuer: https://auth.example.com
    allowed_resources:
      - https://api.example.com/orders
    reveal_fields:
      - active
      - scope
      - aud
      - iss
      - exp
      - sub
    status: enabled
~~~

Đây **không phải** file có thể dán vào mọi AS như Spring Authorization Server, Keycloak hoặc một nhà cung cấp danh tính bất kỳ. Mỗi AS có model quản trị riêng. Mục đích là mô tả các điều kiện bắt buộc cần quyết định.

### 5.1. Cần tạo những gì ở AS?

1. **Đăng ký định danh caller** cho Orders RS, ví dụ `orders-api-introspector`.
2. **Thiết lập phương thức xác thực** cho introspection endpoint (Basic secret, mTLS, private-key assertion hoặc cơ chế AS hỗ trợ).
3. **Cấp đúng quyền introspection**: issuer, tenant, audience và token types nào có thể được truy vấn?
4. **Giới hạn metadata**: RS cần `active`, scope/audience và claim chủ thể nào để kiểm tra quyền?
5. **Định nghĩa rotation/revocation credential**: ai tạo/đổi/hủy secret, log sự kiện quản trị và cơ chế phát hiện lạm dụng?
6. **Xác định rate limits, audit và network protection**: một RS bị compromise có thể lạm dụng endpoint để dò token không?
7. **Kiểm thử response** cả với token hợp lệ, token revoked/expired, token sai audience và caller không có quyền.

### 5.2. Least privilege: quyền introspection không phải quyền quản trị AS

Danh tính `orders-api-introspector` thông thường **không cần**:

- Toàn quyền cấp access/refresh tokens.
- Quyền đọc hồ sơ tất cả người dùng.
- Quyền thu hồi token của mọi OAuth client.
- Quyền quản trị clients hoặc sửa scopes.
- Quyền truy vấn metadata của Payments API và các tenant ngoài Orders.

**Không dùng super-admin credential** làm `client-secret` chỉ để endpoint introspection trả HTTP 200. Một sự cố lộ RS secret khi đó có thể tác động vượt xa chức năng xác minh token.

### 5.3. Tách caller theo Resource Server và môi trường

| Môi trường/dịch vụ | Introspection caller ID minh họa | Phạm vi |
| --- | --- | --- |
| Production Orders | `orders-api-introspector-prod` | Orders production |
| Production Payments | `payments-api-introspector-prod` | Payments production |
| Staging Orders | `orders-api-introspector-stage` | Orders staging, token giả |
| Development Orders | `orders-api-introspector-dev` | Mock/dev AS |

Cách tách này giúp revoke/rotate một credential khi một RS bị compromise mà ít làm gián đoạn các RS khác. **Đây là kiến trúc khuyến nghị theo risk**, không phải RFC bắt buộc phải có một ID cho mỗi pod; nhiều instances cùng RS có thể dùng một service identity tùy mô hình.

### 5.4. AS phải xác thực **và phân quyền** introspection caller

Xác thực trả lời “đúng client ID/secret không?”. Phân quyền trả lời “client này có được hỏi về **token cụ thể và metadata cụ thể** không?”.

~~~text
POST /oauth2/introspect
caller = orders-api-introspector-prod
token  = token-for-payments-tenant-B

Authentication:
  caller credential valid -> PASS.

Authorization:
  caller được hỏi token Payments tenant B? -> NO.

=> AS phải áp policy từ chối / phản hồi không tiết lộ theo hợp đồng.
   RS cũng phải tự kiểm tra audience trước khi cho phép request.
~~~

RFC 7662 cho phép AS dùng caller context khi quyết định response. Tuy nhiên **không được giả định mọi nhà cung cấp AS mặc định bật lọc theo audience**; phải kiểm chứng và cấu hình. Không dựa vào introspection client ID làm thay thế kiểm tra `aud` và `iss` của token.

### 5.5. Không lấy token text làm “danh tính” caller

Một RS gửi `token=T1` trong body **không có nghĩa nó được quyền biết metadata của T1**. Nếu endpoint introspection không xác thực/ủy quyền caller, một kẻ có token đoán được hoặc nhặt từ log có thể dùng endpoint để khám phá trạng thái hoặc dữ liệu chủ thể.

Vì vậy client ID/secret không chỉ là thủ tục Spring Boot — đó là **trust boundary** giữa những dịch vụ được phép và không được phép tra cứu token.

## 6. Đọc response theo đúng vai trò của từng ID

Một response minh họa:

~~~json
{
  "active": true,
  "iss": "https://auth.example.com",
  "aud": ["https://api.example.com/orders"],
  "client_id": "shop-web",
  "sub": "orders-user-pseudonym-7",
  "scope": "orders.read",
  "exp": 1893456000,
  "iat": 1893455100
}
~~~

Các nguyên tắc:

- **RS caller ID** (`orders-api-introspector`) nằm trong **cấu hình xác thực kết nối tới AS**.
- **Token `client_id`** (`shop-web`) là metadata có thể dùng cho **policy về client gốc**, nếu AS cung cấp và RS cần.
- **`sub`** là chủ thể được token đại diện theo contract; không phải RS credential.
- **`aud`** quyết định API nào được dùng token, không phải định danh đăng nhập introspection.
- **`iss`** quyết định AS nào đã phát token; không phải URL introspection endpoint theo mặc định.
- **`scope`** mô tả quyền đã được AS cấp, không phải quyền mà RS caller có để gọi introspection.

### 6.1. Ví dụ một kiểm tra sai

~~~text
# SAI
require token_info.client_id == configured_introspection_client_id
~~~

Trong một luồng authorization-code bình thường, token có `client_id=shop-web`, còn RS introspection ID là `orders-api-introspector`. Nếu so hai giá trị vì trùng tên “client ID”, ứng dụng sẽ từ chối mọi token hợp lệ của shop-web.

Tệ hơn, nếu đội phát triển cố “sửa” bằng cách dùng secret của `shop-web` ở Orders RS, có thể tạo **credential reuse và cấp quyền introspection không đúng**.

### 6.2. Ví dụ kiểm tra đúng

~~~text
configured_as = trusted_issuer_and_introspection_endpoint
introspection_caller = orders-api-introspector

token_info = authenticated_introspect(configured_as, token)

require token_info.active is Boolean true
require token_info.issuer satisfies trusted_issuer_contract
require token_info.audience authorizes Orders
require token_info.scope contains required_scope_for_request
require token_info.expiration_and_binding_policy_pass
require principal_is_authorized_for_requested_order(token_info.sub)
~~~

Việc kiểm tra client gốc `token_info.client_id` có thể **bổ sung** nếu API chỉ nhận token từ một số client được phê duyệt; đó là policy riêng, không phải bước phải so với RS introspection ID.

## 7. Spring Security: tạo SecurityFilterChain bảo vệ API

Với Servlet Resource Server, ví dụ:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class ApiSecurityConfiguration {
    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(Customizer.withDefaults())
            );
        return http.build();
    }
}
~~~

Với cấu hình properties ở phần 4, Spring Boot có thể cung cấp introspector để RS gọi AS. Khi token hợp lệ và scopes được chuyển thành authorities theo cấu hình, route rules dùng `SCOPE_orders.read` hoặc `SCOPE_orders.write`.

**Giới hạn cần nói rõ:**

1. Ví dụ này **chỉ minh họa Basic introspection + route-level scope**. Nó chưa triển khai tenant/business ACL trong `OrderService`.
2. Nó **không tự xác minh expected audience/issuer** nếu không bổ sung validator/hợp đồng thích hợp theo cách framework/AS đang sử dụng.
3. Nó **không tự chuyển opaque DPoP-bound token thành có proof validation** hay kiểm tra mTLS cert binding.
4. Một HTTP 200 từ AS chỉ là transport success: JSON `{"active": false}` vẫn phải từ chối.
5. API production cần quyết định các đường `/actuator/health`, actuator khác, CSRF/session, error handling theo kiến trúc; không copy ví dụ rồi coi mọi endpoint đã được bảo vệ đúng.

### 7.1. Tách request authentication khỏi business authorization

Ví dụ:

~~~java
@GetMapping("/api/orders/{orderId}")
public OrderDto getOrder(
        @PathVariable String orderId,
        Authentication authentication) {

    return orderService.findOrderVisibleToAuthenticatedCaller(
        orderId, authentication);
}
~~~

RS đã xác minh token `active:true` và `orders.read` **không đồng nghĩa caller có thể xem mọi đơn hàng**. Service phải kiểm tra ownership, tenant, trạng thái đơn và các quy tắc liên quan.

### 7.2. Dùng `client-id` trong config không cấp authorities

Spring Boot `opaquetoken.client-id` phục vụ **gửi credentials từ RS tới AS**, không biến client đó thành user trong Spring `Authentication`. Authorities thường được xây dựng từ response introspection/metadata đã được validate, theo implementation và cấu hình.

Nếu log `authentication.getName()`, đó cũng không bảo đảm là RS introspection client ID; có thể là `sub` của token. Để audit, cần phân biệt **authenticated principal**, **original OAuth client ID** và **RS caller** ngay trong data model.

## 8. Đảm bảo validation không dựa vào đúng mỗi `active`

**Client ID + secret giúp RS được phép hỏi AS, không chứng minh token có quyền gọi API hiện tại.** Phản hồi cần được xác minh theo chính sách:

~~~mermaid
flowchart TD
    REQ[Request mang opaque Bearer token] --> AUTH[RS gọi AS với introspection caller ID + credential]
    AUTH --> CALL{Caller được xác thực/ủy quyền?}
    CALL -->|Không hoặc AS unavailable| FAIL[Fail closed: không tạo Authentication]
    CALL -->|Có| A{active là Boolean true?}
    A -->|Không| BAD[Reject token]
    A -->|Có| ISS{Trusted issuer / token context đạt?}
    ISS -->|Không| BAD
    ISS -->|Có| AUD{Audience dành cho RS này?}
    AUD -->|Không| BAD
    AUD -->|Có| SCOPE{Scope và thời gian hợp lệ?}
    SCOPE -->|Không| BAD
    SCOPE -->|Có| BIND{Sender binding đạt nếu bắt buộc?}
    BIND -->|Không| BAD
    BIND -->|Có| ACL{Caller được phép truy cập tài nguyên cụ thể?}
    ACL -->|Không| DENY[Deny access]
    ACL -->|Có| OK[Allow request]
~~~

### 8.1. Hợp đồng khi metadata optional bị thiếu

RFC 7662 chỉ bắt buộc `active`; nếu `aud`/`iss`/`exp` bị thiếu, cần một trong các cơ sở:

- **Response contract rõ**: AS bắt buộc trả các trường RS cần.
- **Caller-bound introspection contract được kiểm chứng**: AS chỉ trả `active:true` khi token hợp lệ cho RS caller/resource tương ứng và có bảo đảm đáng tin về issuer/audience/time.
- **Bảo đảm khác được hệ thống thiết kế** cho một loại token cụ thể và không suy rộng sang token khác.

**Không thể thay validation bằng “AS trả active:true là đủ cho mọi API”** nếu AS chưa chứng minh bảo đảm resource binding. Khi contract yêu cầu field mà AS bỏ, cần từ chối hoặc báo integration failure thích hợp, không cấp quyền mặc định.

### 8.2. Không phản chiếu client secret vào Authentication

Credential introspection của RS **không thuộc principal của người dùng**. Không gắn secret vào `Authentication.details`, HTTP response, MDC, access logs hoặc traces. Cũng không truyền secrets qua header nội bộ tới downstream RS.

Các microservices cần xác minh token phải có **identity/authorization riêng hoặc gateway assertion đáng tin**, không truyền thẳng ID/secret introspection cho mọi downstream service chỉ vì chúng nằm trong cùng cluster.

## 9. Phương thức xác thực caller: client ID có thể đi cùng bí mật nào?

RFC 7662 yêu cầu introspection endpoint được bảo vệ và AS phải xác thực/ủy quyền protected resource phù hợp. **RFC không bắt buộc mọi AS chỉ dùng HTTP Basic**. Client ID thường đóng vai trò định danh đăng ký, còn phương thức chứng minh danh tính phụ thuộc AS.

| Phương thức | Bằng chứng caller cung cấp | Đánh đổi triển khai |
| --- | --- | --- |
| **HTTP Basic client secret** | Client ID + secret được gửi qua TLS | Đơn giản, phổ biến; cần bảo vệ/rotate shared secret |
| **Client secret trong request body** | Client ID/secret trong form theo profile AS | Dễ lọt body log, thường không nên ưu tiên so với phương thức mạnh phù hợp |
| **mTLS client authentication** | Certificate/private key và identity đã đăng ký | Giảm shared-secret exposure; cần PKI, TLS termination, cert rotation |
| **JWT client assertion / private-key-based authentication** | JWT assertion được ký bằng private key đã đăng ký | Không gửi secret tĩnh; cần quản lý khóa, `aud`, `exp`/`jti` và chống replay assertion |
| **Workload identity qua gateway/extension** | Assertion hoặc danh tính service đã xác minh | Phụ thuộc trust boundary, chuẩn/profile và cấu hình AS; không phải mặc định RFC 7662 |

**Không nhầm** cách RS xác thực với AS để gọi introspection và cơ chế **DPoP/mTLS-bound access token** mà OAuth client dùng khi gọi RS. Chúng có thể cùng dùng mTLS hoặc khóa, nhưng là **hai ranh giới xác thực độc lập**:

~~~text
OAuth Client  --access token/proof--> Orders RS
Orders RS     --introspection caller credentials--> AS
~~~

Nếu RS dùng private key để xác thực introspection, điều đó không mặc nhiên biến access token đang được xác minh thành proof-of-possession token.

### 9.1. HTTP Basic: client ID là username của credential tương ứng

Với AS đăng ký `client_secret_basic`, RS gửi:

~~~http
Authorization: Basic <encoded-client-id-and-secret>
~~~

Khi thay giá trị `client-id` mà không đăng ký tương ứng tại AS, thường gặp **401/403 upstream** vì caller authentication/authorization thất bại. Không nên “khắc phục” bằng cách hardcode secret và ID của một admin account hoặc client của người dùng.

### 9.2. mTLS introspection không phải chỉ đổi URL

Nếu AS yêu cầu mTLS, RS cần TLS client certificate và private key khi kết nối **tới introspection endpoint**. Chỉ đặt:

~~~yaml
client-id: orders-api-introspector
client-secret: ${NOT_USED_IN_MTLS}
~~~

**không tự** khiến HTTP client thực hiện mutual TLS. Cần cấu hình SSL/TLS client với certificate/truststore đúng phương thức, và có thể dùng custom introspector hoặc HTTP client customization tùy phiên bản Spring Security.

Khi có gateway terminate TLS, AS phải thật sự nhận được caller identity đáng tin. Header tự khai `X-Client-Cert` từ Internet không thay thế TLS client authentication.

### 9.3. JWT client assertion

Một AS có thể chấp nhận một **JWT assertion được ký** để xác thực RS caller theo cơ chế/profiles mà AS hỗ trợ, liên quan RFC 7523. Assertion cần sender/client ID, đúng audience/token endpoint, thời hạn ngắn và chống replay theo contract.

**Không dùng DPoP proof làm JWT client assertion tùy tiện**: proof và client assertion có mục đích, claims, `aud` và validation khác nhau. Không giả định Spring Boot `opaquetoken.client-id` tự sinh signed assertion chỉ vì RS có keystore.

### 9.4. Chọn phương thức theo khả năng vận hành

| Tình huống | Hướng cân nhắc |
| --- | --- |
| Một RS backend nhỏ, AS chỉ hỗ trợ Basic | Basic qua HTTPS + secret manager + rotation |
| RS và AS đã có PKI/service identity | mTLS introspection nếu AS hỗ trợ và trust boundary rõ |
| AS yêu cầu key-based client authentication | JWT assertion từ signer tin cậy, có replay protection |
| RS chạy trên managed platform có workload identity | Dùng integration chính thức có auth/authorization rõ, không tự tin header |
| Nhiều RS/tenant không cùng quyền | Client identities riêng và AS policy theo issuer/resource |

**Quyết định không dựa vào tên cơ chế mạnh hơn trên giấy.** Một mTLS topology cấu hình sai hoặc JWT assertion lưu private key plaintext có thể rủi ro hơn Basic được quản lý chặt.

## 10. Vòng đời của introspection client ID và secret

Một registration thường có ít nhất các trạng thái:

~~~mermaid
stateDiagram-v2
    [*] --> Provisioned: Đăng ký caller ở AS
    Provisioned --> Enabled: Gắn method/quyền tối thiểu
    Enabled --> Rotating: Secret/certificate cần đổi
    Rotating --> Enabled: Cập nhật đồng bộ, kiểm chứng mới
    Enabled --> Disabled: RS nghỉ hoạt động hoặc compromise
    Disabled --> Deleted: Hết thời gian cần lưu/audit
    Deleted --> [*]
~~~

### 10.1. Ai sở hữu credential?

Nên có chủ thể/quy trình quản lý:

- Owner service: đội vận hành Orders RS.
- Owner AS registration: đội Identity/Authorization.
- Kênh provisioning: được kiểm soát, có audit và approval phù hợp.
- Kho secret: secret manager/hạ tầng runtime, không phải Git hoặc bảng tính.
- Rotation schedule và recovery khi một deployment giữ secret cũ.
- Phương án tắt registration khi RS nghỉ hoạt động hoặc compromise.

**Client ID không nhất thiết phải thay khi rotate secret**. Một AS có thể cho rotate secret trên cùng registration ID. Thời gian hỗ trợ đồng thời nhiều secrets/keys phụ thuộc nhà cung cấp và chính sách; không mặc định luôn có overlap.

### 10.2. Mô hình rotation có thời gian overlap

Trong một AS hỗ trợ đồng thời secret cũ và mới trong giai đoạn chuyển:

~~~text
t0  AS: client ID orders-api-introspector có secret S1.
t1  AS thêm secret S2 (S1 vẫn còn hiệu lực trong cửa sổ chuyển).
t2  Secret manager phát hành S2 cho Orders RS.
t3  Rolling deployment cập nhật tất cả pods/regions.
t4  Verify introspection dùng S2 thành công tại mọi RS instance.
t5  AS vô hiệu S1, kiểm tra không còn request với S1.
~~~

Tất cả `S1`/`S2` trong mô hình là **ký hiệu**, không phải giá trị thật. Nếu AS **không hỗ trợ overlap**, cần phương án đổi registration/khóa theo khả năng AS, kế hoạch đồng bộ rollout và tác động downtime; không tuyên bố zero-downtime vô điều kiện.

### 10.3. Rotation lỗi có thể gây outage toàn RS

Một lỗi phổ biến:

~~~text
AS đã disable S1.
RS-A được cập nhật S2.
RS-B ở region khác vẫn dùng S1.

Request vào RS-B:
  introspection -> AS HTTP 401 do caller authentication failed.
  RS-B không thể xác minh token mới.
~~~

**Không fail open** hoặc chuyển sang “tin token vì nó có dạng `ot_`”. RS-B phải ngừng cấp quyền khi thiếu kết quả xác minh theo policy và báo lỗi availability thích hợp. Ops cần alert, rollback bằng credential hợp lệ nếu được phép, hoặc hoàn thành rollout.

### 10.4. Đổi secret mà không in secret trong logs

Không debug bằng:

~~~text
INFO introspection client-id=orders-api-introspector,
     client-secret=supersecret
~~~

Có thể ghi:

~~~json
{
  "event": "introspection.caller.rotation_verified",
  "service": "orders-api",
  "caller_id": "orders-api-introspector",
  "credential_version": "version-2026-12",
  "result": "success",
  "region": "region-a"
}
~~~

Chỉ log **version label không phải secret** nếu chính label đó không tiết lộ thông tin nhạy cảm. Không log Base64 Basic value, private-key material, raw certificates kèm private keys hoặc nội dung introspection form token.

### 10.5. Thu hồi introspection credential khác thu hồi access token

| Hành động | Đối tượng bị ảnh hưởng |
| --- | --- |
| Disable `orders-api-introspector` ở AS | Orders RS mất quyền introspect theo registration này |
| Revoke access token T1 | OAuth client không được dùng T1 với RS phù hợp theo propagation |
| Disable OAuth client `shop-web` | Ảnh hưởng grant/issuance của client shop-web theo AS policy |
| Revoke refresh token family | Ngăn refresh theo family/grant được áp dụng |
| Rotate AS TLS certificate | Ảnh hưởng kết nối RS→AS nếu truststore không phù hợp |

**Không dùng một thao tác thay secret introspection để thay thế cơ chế revoke access token bị lộ**. Ngược lại, revoke token của một người dùng không có lý do phải disable toàn bộ RS introspection caller.

## 11. Bảo vệ bí mật trên đường RS → AS

Trong HTTP POST introspection có hai thứ phải bảo vệ:

~~~text
Authorization: Basic <RS authentication credential>
Form body: token=<client access token>
~~~

### 11.1. TLS đúng hơn “thấy HTTPS trên URL”

Một client cần:

1. Kết nối tới **hostname AS đã cấu hình/tin cậy**.
2. Xác minh certificate chain và hostname theo truststore.
3. Không tắt TLS verification để chữa lỗi certificate.
4. Giới hạn redirect không làm lộ Basic header/form token sang origin không tin cậy.
5. Áp timeout/bounded retries để không chặn request vô hạn.
6. Xác nhận proxy/egress routing không đưa request đến sai endpoint.

**Không xây introspection URL từ dữ liệu trong token opaque**. Token là dữ liệu không tin cậy để quyết định endpoint/tenant; AS endpoint phải được chọn từ cấu hình trust registry đã kiểm soát.

### 11.2. Không ghi header và form body

Nếu một HTTP client library cho phép wiretap/debug logging, cần xác minh nó không in:

- `Authorization: Basic ...`.
- `token=<opaque-token>`.
- `client_secret` nếu một phương thức xác thực dùng form body.
- Introspection response đầy đủ có `sub`, `aud` và scopes không cần thiết.

Một log đủ dùng:

~~~json
{
  "event": "oauth.introspection.completed",
  "caller_service": "orders-api",
  "as_issuer": "commerce-as",
  "http_status": 200,
  "token_result": "active",
  "duration_ms": 27,
  "request_id": "req-190"
}
~~~

Nếu security audit cần correlation theo token, ưu tiên **internal token ID** hoặc fingerprint có HMAC đã được phân quyền thay vì raw access token. Không dùng raw token làm label Prometheus.

### 11.3. Secret trong environment có phải hoàn toàn an toàn?

Không. Biến môi trường tiện cho cấu hình nhưng có thể bị lộ khi:

- Process crash dump, debug tooling hoặc administrator xem process environment.
- CI runner in toàn bộ environment.
- Container inspection hoặc dashboard cấu hình không được bảo vệ.
- File/kịch bản startup echo variables.

Cần secret store/IAM, giới hạn read permissions, redaction ở CI/APM và quy trình rotation. Không tuyên bố “dùng `${ENV}` thì không thể lộ secret”.

### 11.4. Secret scanning và canary

Trong staging, dùng credential test đã đăng ký ở fake AS; chạy test gửi request, introspection, lỗi upstream/timeout và kiểm tra **gateway/app/APM/error-report logs** không ghi Basic header hoặc form token.

Nếu dùng secret thật để kiểm thử logging, chính bài test có thể tạo thêm bản sao credential. Không đưa production credentials vào cassettes, HAR files hoặc test fixtures.

## 12. Trường hợp nhiều Authorization Servers và nhiều tenants

Một hệ thống có thể tin nhiều issuers, nhưng **không dùng một `client-id` và `client-secret` để hỏi bừa mọi endpoint** trừ khi kiến trúc và AS cho phép một cách rõ ràng.

Ví dụ cấu hình logic:

~~~yaml
# Registry minh họa, KHÔNG phải Spring Boot resource server auto-config.
trusted_issuers:
  commerce:
    introspection_uri: https://auth.example.com/oauth2/introspect
    caller_id: orders-rs-commerce
    audience: https://api.example.com/orders
  partners:
    introspection_uri: https://partners-auth.example.net/oauth2/introspect
    caller_id: orders-rs-partners
    audience: https://api.example.com/orders
~~~

Mỗi issuer có thể yêu cầu credential khác nhau, tenant boundary và metadata mapping riêng. **Không suy issuer từ token text**, vì opaque token không có cấu trúc được tin cậy và attacker có thể đặt prefix giống issuer khác.

### 12.1. Rủi ro confused deputy khi chọn endpoint

Anti-pattern:

~~~text
issuer = parse_prefix_from_opaque_token(token)
url = request.headers["X-Introspection-Endpoint"]
POST url with configured_RS_basic_credentials and token
~~~

Nếu attacker điều khiển endpoint, RS có thể gửi **secret introspection và raw token** tới server của attacker: đây là nguy cơ SSRF và credential exfiltration.

Hướng đúng:

~~~text
AS routing = trusted_configuration_registry()
eligible_issuers = policy_for_this_route_and_tenant()
for issuer in bounded_approved_strategy(eligible_issuers):
    use only issuer_specific_credentials_to_call_trusted_endpoint()
    require result maps to that issuer and this RS audience
~~~

Đây là **mã giả**. Cách thử nhiều AS phải giới hạn số lượng và xử lý timeout/rate limit, tránh gọi một token tới mọi AS khiến lộ metadata giữa các bên. Tốt nhất có **routing context đáng tin** hoặc token namespace được AS/RS quản trị để tránh introspection không cần thiết.

### 12.2. Cùng tên ID ở hai AS không phải một danh tính

Hai AS khác nhau có thể cùng đăng ký tên `orders-api-introspector`. Danh tính thực tế bao gồm **issuer endpoint + registration + authentication method/key**. Không chia sẻ secret của AS-A cho AS-B chỉ vì tên client ID trùng.

### 12.3. Cache theo caller context

Một introspection cache key nên tách:

~~~text
cache_key = (
  trusted_issuer,
  authenticated_introspection_caller_id,
  expected_resource_audience,
  HMAC_SHA256(cache_secret, opaque_access_token)
)
~~~

Đây là thiết kế minh họa. Nếu AS lọc response theo caller, cache của Orders không thể cấp quyền/metadata cho Payments; cache cũng phải giữ TTL không vượt `exp`. Không nên đưa raw token, Basic secret hoặc subject email vào key logs.

## 13. Lỗi introspection: phân biệt lỗi client ID/secret và token không hợp lệ

Đây là một trong những nguyên nhân gây lỗi vận hành nguy hiểm nhất khi cấu hình `client-id`.

### 13.1. Bốn đường trả lời khác nhau

| AS response/tình huống | Ý nghĩa | Phản ứng an toàn tại RS |
| --- | --- | --- |
| **HTTP 200, `{"active":true,...}`** | Caller được phép introspect, token được AS đánh giá active | Tiếp tục kiểm tra issuer/audience/scope/exp/binding/ACL |
| **HTTP 200, `{"active":false}`** | Caller được phép introspect, token không active hoặc AS không tiết lộ thêm thông tin theo contract | Từ chối token; thường trả Bearer 401 `invalid_token` |
| **AS HTTP 401/403** | RS introspection caller không được xác thực/ủy quyền hoặc bị AS chặn | **Không** tự quy kết client access token inactive; báo lỗi tích hợp và fail closed |
| **AS timeout/429/5xx/TLS failure** | AS/đường xác minh không sẵn sàng hoặc đang giới hạn tải | Không fail open; áp timeout/backoff và policy cache hợp lệ nếu có |

**HTTP 200 không đồng nghĩa token hợp lệ**, và **HTTP 401 từ AS không đồng nghĩa access token sai**. Chỉ có response introspection đúng contract, cùng metadata và điều kiện policy, mới cho phép RS tạo Authentication.

### 13.2. Mapping lỗi tại biên API

Một thiết kế HTTP ở RS có thể:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
~~~

cho **token không hợp lệ**. Nếu token hợp lệ nhưng thiếu `orders.write`, có thể:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.write"
Cache-Control: no-store
~~~

Với lỗi **credential của RS bị AS từ chối** hoặc AS outage, một API có thể trả **503 Service Unavailable** hoặc lỗi server thích hợp để khách hàng không tưởng access token cần refresh. **Cách exception mapping cụ thể của Spring Security thay đổi theo phiên bản/cấu hình**, nên phải kiểm tra pipeline/entry point thực tế; không giả định các đoạn cấu hình mặc định sẽ tự trả đúng 503.

### 13.3. Fail closed không phải tự động revoke token

Khi RS mất quyền gọi AS vì secret sai, điều đó **không chứng minh access token đã bị thu hồi**. RS cần ngăn truy cập khi không thể xác minh, nhưng **không tự ghi revoke token vào Token Store** hoặc phát `TOKEN_REVOKED` event chỉ vì một kết nối AS lỗi.

Nếu AS khôi phục và token vẫn active, RS có thể xác minh lại. Tránh cache `active:false` từ một exception HTTP 401/5xx rồi làm token hợp lệ bị từ chối kéo dài.

### 13.4. Ví dụ log đúng khi secret hết hiệu lực

~~~json
{
  "event": "introspection.upstream_auth_failed",
  "resource_server": "orders-api",
  "introspection_caller_id": "orders-api-introspector",
  "as_id": "commerce-as",
  "upstream_status": 401,
  "reason_code": "CALLER_CREDENTIAL_REJECTED",
  "duration_ms": 35,
  "trace_id": "trace-71"
}
~~~

Không ghi `client-secret`, Basic Authorization, raw token, body `token=...` hoặc full introspection response. Client ID có thể ghi như nhãn kỹ thuật theo policy vì nó **không phải secret**, nhưng một số tổ chức hạn chế lộ tên client/topology; cần quyền xem phù hợp.

## 14. Caching introspection và tác động của client identity

Mặc định hay custom, **cache là quyết định riêng của kiến trúc**: Spring Boot properties phía trên **không mặc định có nghĩa response introspection được cache với TTL do bạn mong muốn**. Phải kiểm tra có lớp cache nào ở RS, gateway, proxy, sidecar hay AS.

### 14.1. Vì sao cache phải biết caller?

Nếu AS trả **caller-scoped response**:

~~~text
Token T1 có audiences [Orders].
Orders RS introspection -> active=true, scope=orders.read.
Payments RS introspection -> active=false hoặc response không cho phép.
~~~

Một cache được key **chỉ theo token text** có thể trả kết quả Orders cho Payments, dẫn đến lộ metadata hoặc sai quyền.

Nên gắn token fingerprint với:

- Issuer và **trusted AS context**.
- Identity của RS introspection caller.
- Audience mà RS được mong đợi xác minh.
- Phiên bản chính sách/tenant nếu metadata tùy thuộc vào chúng.
- Token ID nội bộ hoặc HMAC fingerprint không lộ raw token.

### 14.2. Hard TTL và expiration

Ví dụ:

~~~text
max_positive_cache_ttl = 20 seconds
now_utc = 12:00:00
token_exp = 12:00:09
clock_safety_margin = 2 seconds

effective_ttl = min(20, 9 - 2) = 7 seconds
~~~

Một cache result `active:true` **không được sống quá `exp`**. `exp` tùy chọn trong RFC 7662; nếu thiếu, cần TTL contract được chứng minh an toàn hoặc không cache. Không dùng sliding TTL từ cache hit để làm token tồn tại vô hạn.

### 14.3. Revocation làm cache cũ trở thành rủi ro

~~~text
10:00:00 RS cache T1 active=true, TTL 20 giây.
10:00:05 AS revoke T1.
10:00:06 AS introspection mới trả active=false.
10:00:10 RS vẫn còn positive cache active=true.
10:00:20 Hard TTL hết, RS introspect lại.
~~~

Với endpoint rủi ro cao, có thể cần TTL ngắn hơn, invalidation event, AS caller-bound freshness policy hoặc revalidation trực tiếp. **Introspection client ID không quyết định TTL/revocation SLO**; nó chỉ tham gia xác thực và bối cảnh kiểm tra.

### 14.4. Thay client secret có làm cache hợp lệ trở nên vô hiệu?

Điều này phụ thuộc policy:

- **Token state** có thể vẫn active dù RS introspection credential vừa rotate.
- **Cached decision** có thể được dùng đến hard TTL khi AS outage nếu policy cho phép, nhưng không được dùng ngoài issuer/audience/caller context hoặc sau revoke/exp.
- Nếu **registration RS bị disable vì compromise**, chính sách có thể yêu cầu ngừng chấp nhận cả cached decisions gắn caller đó, nhất là nếu rủi ro lộ metadata/quyền cao.

Không giả định secret rotation tự xóa mọi cache trong cluster. Khi cần thay đổi quyền introspection của RS caller, phải có **cache invalidation hoặc policy version fence** phù hợp.

### 14.5. Cache status không được thay caller authentication

Nếu RS có cache positive token, việc sử dụng cache là một **ngoại lệ có giới hạn đối với round-trip introspection**. Nó không cho phép một process bất kỳ đọc cache rồi lấy danh tính `orders-api-introspector` để truy vấn token khác. Cần RBAC/service identity và kiểm soát truy cập cache theo trust boundary.

## 15. Khả năng chịu lỗi: một client ID bị cấu hình sai ảnh hưởng toàn hệ thống thế nào?

Một ID/secret được dùng cho nhiều RS instances có thể trở thành **shared dependency**. Các hiện tượng cần theo dõi:

| Failure mode | Biểu hiện | Nguyên nhân thường gặp | Xử lý |
| --- | --- | --- | --- |
| Secret cũ | AS trả 401 cho tất cả pods sau rotation | AS vô hiệu secret trước khi rollout xong | Kiểm tra version secret và AS registration; rollout có kiểm soát |
| Client ID gõ sai | Không introspect được ở môi trường mới | Sai registration/mapping | So ID trong secret store với AS registration, không in secret |
| Sai AS host | Timeout/TLS/caller not found | Endpoint từ env khác | Khôi phục trusted URL, issuer và environment mapping |
| Sai client auth method | Basic bị AS từ chối | AS yêu cầu mTLS/JWT assertion | Tích hợp phương thức AS hỗ trợ, không lạm dụng admin credential |
| Caller bị disable | AS 401/403, tăng đột biến | Incident response, quy trình nghỉ service | Kiểm tra mục đích disable; không tự mở lại nếu compromise |
| Rate limit introspection | AS 429/503 khi QPS tăng | Không cache hoặc retry storm | Capacity/backoff/limited cache theo policy |
| AS outage | Timeout/5xx, token chưa được xác minh | HA/network/storage | Fail closed, circuit breaker, SLO |
| DNS/TLS certificate lỗi | Handshake failed | Truststore, SNI hoặc cert rotation | Chỉnh trust settings, không tắt certificate verification |
| Một region dùng secret cũ | Chỉ RS ở region đó lỗi | Stale config/image/secrets sync | Canary/health check theo region |
| AS trả metadata thiếu `aud` | Authentication không đạt policy | AS profile sai hoặc tùy chọn bị bỏ | Sửa hợp đồng, không cho qua bằng default allow |
| Cache trả metadata token khác audience | Phân quyền sai | Cache key thiếu issuer/RS context | Invalidate cache, sửa key và kiểm thử |

### 15.1. Bảo vệ AS khỏi retry storm

Khi AS trả 401 do RS dùng secret sai, **retry ngay hàng nghìn lần** sẽ không làm secret đúng. Nên:

- Phân biệt 401 cấu hình với lỗi 5xx/timeout tạm thời.
- Dùng bounded retry chỉ cho lỗi có khả năng phục hồi.
- Có circuit breaker/rate limit để bảo vệ AS.
- Alert chủ động khi authentication failure rate tăng.
- Không kéo dài cache vô hạn để che lỗi.

### 15.2. Health checks phải chỉ ra đúng nguyên nhân

Một RS có thể chạy JVM khỏe, trả 200 ở liveness endpoint, nhưng **không xác minh được một token nào** vì client secret hỏng.

Nên tách:

- **Liveness:** process còn hoạt động, tránh vòng restart không cần thiết.
- **Readiness/Dependency health:** RS có thể liên hệ AS/đủ điều kiện cung cấp API không (không in secret trong status)?
- **SLO telemetry:** tỷ lệ introspection thành công/failed, p95 latency, lỗi caller authentication, token rejection.

Không dùng một lệnh introspection với production token thật trong liveness probe mỗi vài giây. Có thể dùng test contract/AS health check được thiết kế, nhưng phải xác minh mục đích/chi phí và không biến health endpoint thành API dò token.

### 15.3. Fail closed và client-visible behavior

~~~text
if no trusted result and AS is unavailable:
    do_not_create_authenticated_principal()
    record_sanitized_dependency_error()
    return service_error_according_to_RS_policy()
~~~

**Không**:

~~~text
if AS_returns_401 or AS_timeout:
    assume_token_is_valid_if_it_starts_with("ot_")
~~~

Opaque token không có cấu trúc để RS tự xác minh chữ ký/claims; ngay cả token text nhìn giống hợp lệ vẫn có thể giả mạo, revoked, hết hạn hoặc sai audience.

## 16. Observability: nhìn đúng phía caller và token

Một dashboard thường có thể phân biệt:

- **Caller authentication metrics:** RS ID/registration bị AS chấp nhận hay từ chối.
- **Token status metrics:** trong các introspection response hợp lệ, token active/inactive.
- **Authorization metrics:** sau khi xác minh, caller có đủ scope/ACL hay không.
- **Dependency metrics:** AS timeout, network/TLS failures, latency, 429/5xx.

Nếu gộp tất cả thành `invalid_token`, đội vận hành sẽ không phát hiện credential của RS đã hết hạn.

### 16.1. Metrics nên có

| Metric minh họa | Nhóm dữ liệu | Cách dùng |
| --- | --- | --- |
| `introspection_upstream_http_status_total` | AS status code và caller ID đã quản trị | Phát hiện 401/403 ở RS→AS |
| `introspection_token_active_result_total` | Active/Inactive từ response hợp lệ | Quan sát token validation, không gộp lỗi mạng |
| `introspection_latency_seconds` | Histogram latency theo AS/region | Dự báo latency/capacity |
| `introspection_caller_credential_version` | Version label không phải secret | Phát hiện pod dùng config cũ |
| `introspection_cache_hit_ratio` | Cache/issuer/audience context | Điều chỉnh AS load và TTL |
| `introspection_verification_unavailable_total` | Lỗi network/TLS/5xx/timeout | Alert outage và fail-closed |
| `authorization_denied_total` | Scope, audience, ACL outcome | Phát hiện policy drift |
| `revocation_visibility_lag_seconds` | Revoke AS→RS | Đo SLO propagation |

Các tên trên chỉ là **gợi ý**, không phải metrics mặc định của Spring Security. Không thêm raw token, secret, email, subject hoặc `jti` vào labels. RS caller ID là metadata vận hành và vẫn cần giới hạn cardinality/privacy.

### 16.2. Log lỗi không lộ credential

~~~json
{
  "event": "introspection.failed",
  "service": "orders-api",
  "as": "commerce-as",
  "caller_id": "orders-api-introspector",
  "failure_class": "CALLER_AUTHENTICATION",
  "http_status": 401,
  "duration_ms": 24,
  "request_id": "req-201"
}
~~~

Không ghi:

~~~text
introspection client_secret=...
Authorization: Basic ...
token=ot_...
response body with user profile...
~~~

### 16.3. Cảnh báo tập trung vào thay đổi thực tế

Alert ví dụ:

~~~text
Condition:
  introspection AS caller-auth failures > threshold
  in one RS deployment/region during 5 minutes.

Investigation:
  check AS registration enabled?
  check deployed credential version?
  check env/issuer endpoint mismatch?
  check TLS trust/AS availability?
  confirm no raw token/secret exposed in diagnostics.
~~~

Ngưỡng phải được chọn theo baseline traffic. Không gửi client secret qua alert payload; nếu cần liên hệ secrets manager chỉ nên tham chiếu **version/secret reference** mà người có quyền đọc riêng.

## 17. Kiểm thử cấu hình client ID: điều gì phải được chứng minh?

Khi viết integration test, **đừng chỉ kiểm tra Spring context khởi động thành công**. Ứng dụng có thể bind properties đúng nhưng AS từ chối caller vì ID/secret, method, audience hoặc registration khác.

Một bộ kiểm thử nên có **AS giả trong môi trường test** hoặc AS sandbox đã được đăng ký, không dùng credentials production.

### 17.1. Test harness khái niệm

~~~mermaid
flowchart LR
    TEST[Test runner] -->|Bearer fake token| RS[Spring Boot Orders RS]
    RS -->|POST introspect + RS Basic credential| MOCK[Mock Authorization Server]
    MOCK -->|Controlled response| RS
    TEST -->|Assert RS response| RS
    TEST -->|Assert mock request contract| MOCK
    TEST -->|Inspect sanitized test logs| LOG[Log capture]
~~~

Ví dụ giả lập AS trả:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "client_id": "shop-web",
  "sub": "user-42",
  "aud": ["https://api.example.com/orders"],
  "scope": "orders.read",
  "iss": "https://auth.example.com",
  "exp": 1893456000
}
~~~

**Nếu test chạy sau thời điểm `exp` trong dữ liệu mẫu**, response active sẽ bị policy đúng từ chối. Vì vậy khi test dùng expiry, hãy tạo `exp` tương đối từ **fixed/mock Clock** hoặc ngày tương lai được kiểm soát, không lấy mốc ví dụ cố định trong tài liệu làm token thật.

### 17.2. Kiểm tra request từ RS tới mock AS

Pseudocode framework-neutral:

~~~text
Given:
    RS configuration:
        introspection-uri = mockAS/introspect
        client-id = "orders-api-introspector-test"
        client-secret = testSecretFromIsolatedFixture
    mockAS registered callers:
        "orders-api-introspector-test" + testSecretFromIsolatedFixture

When:
    send GET /api/orders/123
    with Authorization: Bearer fake-opaque-token-T1

Then:
    mockAS received POST /introspect exactly as expected
    request caller authentication identifies orders-api-introspector-test
    form contains token=fake-opaque-token-T1
    form may include token_type_hint=access_token
    RS validates token response and returns authorized result
    test logs do not contain Basic credential or token text
~~~

Đây là **test contract**, không phải cú pháp WireMock/MockWebServer cụ thể. Khi test bắt raw HTTP request để assert Basic header, giữ capture trong bộ nhớ test cô lập và **không in raw Basic value vào kết quả CI**. Có thể giải mã/so sánh trong test, sau đó xóa hoặc không lưu artifact.

### 17.3. Trường hợp cần phân biệt client ID và token client_id

Mock AS:

~~~json
{
  "active": true,
  "client_id": "shop-web",
  "sub": "user-42",
  "scope": "orders.read",
  "aud": ["https://api.example.com/orders"]
}
~~~

RS introspection credentials:

~~~text
configured caller ID = orders-api-introspector-test
~~~

Nếu hợp đồng bảo đảm issuer/audience/expiry hoặc chúng được kiểm tra bằng nguồn tương đương, request có thể được chấp nhận mặc dù:

~~~text
token.client_id != RS.introspection_client_id
~~~

**Chính test này giúp phát hiện một bug logic quan trọng**: so metadata `client_id` với credential ID của RS.

### 17.4. Test AS caller authentication fail

~~~text
Given:
    RS config has wrong client secret
    mock AS rejects Basic authentication: HTTP 401

When:
    GET /api/orders/123 with an otherwise valid token

Then:
    RS MUST NOT create authenticated principal
    RS MUST NOT treat AS HTTP 401 as an active:false JSON response
    RS reports sanitized upstream-caller-auth failure
    client-visible error is mapped according to approved failure policy
    no raw client secret/token appears in logs
~~~

Không hardcode kỳ vọng chính xác HTTP 503 trong test nếu bản triển khai chưa cấu hình exception handler như vậy. Đầu tiên phải xác định error contract; **quan trọng nhất là không cho truy cập khi caller authentication không thành công**.

## 18. Case study: một AS, ba OAuth clients và hai Resource Servers

### 18.1. Kiến trúc

Giả sử:

- AS: `https://auth.example.com`.
- OAuth client `shop-web` dùng Authorization Code + PKCE.
- OAuth client `warehouse-worker` dùng Client Credentials.
- Orders RS: `https://api.example.com/orders`.
- Payments RS: `https://api.example.com/payments`.
- RS introspection caller `orders-api-introspector` với quyền Orders.
- RS introspection caller `payments-api-introspector` với quyền Payments.

Hệ thống có các token:

~~~text
T1: client_id=shop-web, sub=user-42,
    aud=Orders, scope=orders.read

T2: client_id=warehouse-worker, sub=warehouse-worker,
    aud=Orders, scope=orders.write

T3: client_id=shop-web, sub=user-42,
    aud=Payments, scope=payments.read
~~~

Đây là **dữ liệu minh họa**. Với client-credentials grant, ý nghĩa `sub` tùy AS/profile; có thể là client identity hoặc không có trường `sub`. Không giả định mọi AS phải trả `sub=client_id`.

### A. `shop-web` sử dụng token T1 tại Orders

1. Client gửi `Authorization: Bearer T1` đến Orders RS.
2. RS gọi AS introspection bằng **`orders-api-introspector`**.
3. AS xác thực caller; trả `active:true, client_id:shop-web, aud:Orders, scope:orders.read`.
4. RS xác minh audience/scope/thời hạn và ACL của `user-42`.

**Kết quả:** request có thể thành công. Hai client IDs khác nhau là bình thường, không phải lỗi.

### B. `warehouse-worker` sử dụng T2 ở Orders

RS dùng **cùng introspection caller ID** `orders-api-introspector`, dù token thuộc **OAuth client `warehouse-worker`**, vì caller là **Orders RS**.

Nếu Orders chỉ cho phép service client thao tác `orders.write`, policy có thể kiểm tra cả `token.client_id=warehouse-worker` ngoài scope/audience. Việc kiểm tra này là **client allowlist theo nghiệp vụ**, không phải do `opaquetoken.client-id` yêu cầu.

### C. T3 được gửi nhầm tới Orders

Token T3 là của `shop-web` nhưng **audience Payments**.

Orders RS vẫn có thể gọi introspection bằng ID hợp lệ, nhưng khi thấy `aud=Payments` phải từ chối. AS có thể tự trả `active:false` cho caller Orders nếu đã triển khai caller-scoped policy.

**Không nhận T3 chỉ vì AS trả `active:true` hoặc `client_id=shop-web` là client được biết đến.**

### D. Payments dùng nhầm Orders introspection credential

Một copy-paste error khiến Payments deployment cấu hình:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          client-id: orders-api-introspector
          client-secret: ${ORDERS_RS_SECRET}
~~~

Nếu AS không phân quyền theo audience, Payments có thể nhận metadata không nên có hoặc thực thi nhầm chính sách. Nếu AS có caller-scoped policy, request có thể bị từ chối. **Cả hai trường hợp đều cần sửa registration**, không nên mở rộng Orders credential để “cho nó chạy”.

### E. Secret Orders bị lộ trong log

Một HTTP client interceptor ở Orders in:

~~~text
Authorization: Basic <orders-api-introspector-secret>
token=T1
~~~

**Hai credentials cùng bị lộ.** Đội an ninh cần:

1. Ngăn logging tiếp diễn, hạn chế quyền xem exports/backups.
2. Rotate/disable introspection credential của Orders theo AS/RS policy.
3. Đánh giá T1 và các access tokens khác xuất hiện trong logs; revoke khi cần.
4. Xác minh tất cả RS instances đã dùng credential mới.
5. Kiểm tra việc một outsider dùng introspection credential để dò token hoặc lấy metadata.

Không chỉ revoke T1 rồi quên Basic secret của RS.

### F. Registration Orders bị disable khi RS vẫn có cache

AS tắt `orders-api-introspector` sau phát hiện compromise. Một số RS pods còn cache positive `active:true` của T1.

Thiết kế phải quyết định liệu **các quyết định cache theo caller bị disable** có cần invalidate ngay không. Khi integrity của caller bị nghi vấn, có thể yêu cầu fail closed thay vì tiếp tục dùng cache dù còn TTL. Không giả định AS disable registration sẽ gửi invalidation đến mọi cache.

### G. Một region chưa nhận secret mới

Region A dùng S2, Region B dùng S1. AS đã vô hiệu S1, khiến chỉ Region B lỗi. Alert theo `service/region/caller credential version` giúp phân biệt với token invalid.

Thực hiện rollout/rotation theo plan và verify **mỗi region**, không chỉ một request tại gateway chung.

### H. Token bị revoke đúng nhưng RS cache sai

AS trả `active:false` cho T1 sau revoke, nhưng Orders RS giữ positive cached decision quá `exp` do sliding TTL. Đổi introspection client ID không giải quyết lỗi này; cần cache hard TTL, event invalidation và revocation SLO.

**Kết luận case study:** **introspection client ID là danh tính của RS khi hỏi AS**, còn token `client_id` và subject/audience/scope là metadata riêng của token. Đúng caller authentication chỉ là **bước đầu** của xác minh opaque token an toàn.

## 19. Troubleshooting theo triệu chứng thay vì “thử đổi client ID”

| Triệu chứng | Bước kiểm tra | Không nên làm |
| --- | --- | --- |
| Mọi token đều 401 tại RS sau deploy | Xem AS caller-auth status, version secret, routing/issuer | Không gắn access token vào URL debug |
| AS introspection trả 401 | Kiểm tra registration ID, secret, auth method, disabled status | Không coi tất cả client tokens invalid |
| AS 403 | Kiểm tra quyền introspection, resource/tenant constraints | Không đổi sang super-admin |
| AS 200 `active:false` với token thử hợp lệ | Kiểm tra token thực sự active, issuer/audience, AS caller filtering, exp | Không “chấp nhận nếu token có prefix đúng” |
| AS 200 `active:true` nhưng RS trả 401 | Kiểm tra hợp đồng issuer/aud/exp/binding và mapping principal | Không bỏ validation để test production |
| AS 200 active và RS 403 | Kiểm tra scope/ACL, route security configuration | Không cấp quyền theo introspection caller ID |
| RS chỉ lỗi ở một region | Kiểm tra env secret/version/TLS/endpoint theo pod/region | Không restart hàng loạt trước khi khoanh vùng |
| Lỗi TLS handshake | Kiểm tra hostname, truststore, certificate, proxy/mTLS config | Không tắt certificate validation |
| Token endpoint hoạt động nhưng introspection không | Kiểm tra endpoint khác nhau, caller registration/permission | Không mặc định token endpoint auth cũng hợp lệ ở introspection |
| Spring không tự dùng custom auth method | Kiểm tra hỗ trợ version/framework và configured introspector | Không đặt client-secret giả rồi kỳ vọng mTLS tự bật |
| AS 429 khi tăng tải | Đo QPS, cache hit, rate limit, retry | Không bỏ token verification |
| Sau rotation vẫn thấy lỗi 401 | Tìm stale pods/secret versions, AS overlap | Không log S1/S2 để so sánh |

### 19.1. Quy trình kiểm tra an toàn

~~~text
1. Xác định RS service và environment.
2. Kiểm tra AS introspection URI đã được phê duyệt.
3. So caller ID với AS registration (không in secret).
4. Kiểm tra client authentication method và credential version.
5. Dùng token test của AS sandbox, không dùng production token.
6. Phân loại AS transport status và JSON active field.
7. Nếu active=true, kiểm tra aud/iss/scope/exp theo hợp đồng.
8. Kiểm tra mapping errors tại Spring Security RS boundary.
9. Kiểm tra logs/metrics được scrub và không chứa credentials.
10. Khôi phục hoạt động, xác nhận mọi region và ghi lại incident.
~~~

Một cách làm sai là:

~~~text
"Hãy gửi client secret và token thật vào chat
để tôi tự gọi introspection xem lỗi gì."
~~~

Khi cần hỗ trợ, cung cấp **request ID, AS status code, thời điểm, service ID, environment, error category và sanitized logs**. Secret chỉ được dùng qua công cụ quản lý được phân quyền, không sao chép vào kênh hỗ trợ thông thường.

## 20. Ma trận kiểm thử cấu hình introspection client ID

Một bộ test production-ready phải xác minh **đúng danh tính RS caller** và **đúng quyền token** qua toàn đường: client → RS → AS → RS authorization.

| Test | Điều kiện/đầu vào | Kết quả mong đợi |
| --- | --- | --- |
| Đúng client ID và secret | AS có registration phù hợp | AS chấp nhận caller; token tiếp tục được đánh giá |
| Không cấu hình client ID | App không có config cần thiết | Fail startup hoặc fail closed theo cấu hình, không gửi request vô danh |
| Không cấu hình client secret | AS yêu cầu Basic | Không có authentication hợp lệ; không truy vấn token thành công |
| Sai client ID | Secret đúng của registration khác | AS từ chối, không tự nhận token inactive |
| Sai client secret | Caller ID đúng, secret sai | AS từ chối, RS không cấp Authentication |
| Client ID bị disable | AS registration off | AS từ chối, alert vận hành |
| Caller bị revoke quyền introspection | Credential còn đúng | AS từ chối theo policy |
| AS chỉ hỗ trợ mTLS | RS cấu hình Basic | Không tự bỏ client authentication; tích hợp đúng method |
| AS dùng JWT client assertion | Chỉ có `client-id`/`client-secret` | Không giả định property tự ký JWT |
| Client ID đúng nhưng sai environment | Prod RS gọi AS staging | Không tiếp tục vì issuer/AS policy không khớp |
| Caller ID trùng trên hai AS | Credentials AS-A dùng sang AS-B | Không bị coi là cùng registration |
| Endpoint introspection không tồn tại | URL path sai | Fail closed, báo lỗi route/AS |
| Endpoint host từ client header | Header chứa AS giả | Không gửi Basic secret/token đến URL chưa tin |
| Cross-origin redirect từ AS | HTTP 302 tới host lạ | Không forward credential/token sang host lạ |
| AS TLS cert sai hostname | Wrong CN/SAN/trust | Kết nối bị từ chối, không disable verification |
| AS HTTP 401 | Caller authentication failure | RS không coi là `active:false` |
| AS HTTP 403 | Caller authorization failure | RS không tạo principal |
| AS HTTP 429 | Throttled introspection | Bounded retry/backoff, fail closed |
| AS HTTP 500 | AS internal error | Không xác thực từ prefix opaque token |
| AS timeout | Không có valid cache | Không tạo Authentication |
| AS timeout có cache positive còn hard TTL | Context đúng, policy cho phép | Chỉ dùng trong bounded TTL/expiry |
| Cache expired khi AS outage | Cache hết hạn | Không gia hạn/sliding TTL |
| AS HTTP 200 + `active:false` | Token revoked/expired/unknown | RS từ chối Bearer token |
| AS HTTP 200 + `active:true` | Token hợp lệ, metadata đủ | Tiếp tục policy issuer/audience/scope/ACL |
| `active` là chuỗi | `{"active":"true"}` | Không ép kiểu thành true |
| Response không có `active` | JSON khác schema | Từ chối xử lý như token hợp lệ |
| AS trả JSON bị hỏng | Invalid JSON | Fail closed, không parse tùy tiện |
| `client_id` trong response khác RS ID | `shop-web` khác `orders-api-introspector` | **Không** coi đây là lỗi |
| `client_id` response bị thiếu | Hợp đồng không bắt buộc | Không đoán client gốc; theo policy |
| `sub` khác OAuth client ID | Token của user | Kiểm tra quyền theo subject/ACL đúng contract |
| Sai audience | Token Payments tại Orders | Từ chối dù active |
| Sai issuer | Token của AS/tenant không tin | Từ chối |
| Scope thiếu | GET/POST yêu cầu scope cụ thể | 403 `insufficient_scope` theo policy |
| Token hết hạn | `now >= exp` | Từ chối, không cứu bằng cache |
| Metadata `aud` thiếu khi RS bắt buộc | AS bỏ field | Không cấp quyền mặc định |
| Metadata `iss` thiếu khi contract bắt buộc | AS không trả issuer | Xử lý theo contract, không suy issuer từ token text |
| Client ID đã rotate secret thành công | S2 ở mọi pods | Không mất khả năng introspect |
| Rotation còn stale pod | Một pod vẫn dùng S1 | Phát hiện theo region/version, không print secret |
| Concurrent rotations | AS/secret manager cập nhật lệch | Chỉ chấp nhận overlap theo AS policy |
| Secret xuất hiện trong app logs | DEBUG outbound HTTP | Test canary fail, phải scrub |
| Raw token xuất hiện trong AS logs | Introspection form dump | Test canary fail |
| Client ID trong token metadata bị dùng nhầm | So `token.client_id == caller_id` | Test phát hiện policy sai |
| AS caller có quyền Orders nhưng hỏi Payments | Token đúng AS, sai RS | AS response theo policy, Payments vẫn kiểm aud |
| RS cache key chỉ token text | Hai RS contexts khác nhau | Test phát hiện cross-context reuse |
| Client credential bị lộ | Quyền introspection abuse | Rotate/disable, audit requests, kiểm thử IR |
| Service readiness | AS caller secret sai | Dependency health phản ánh degraded auth |
| RS route health public | `/actuator/health` | Không rò secret/issuer internals không cần thiết |

### 20.1. Ba kiểm thử âm tính bắt buộc

**Negative case 1 — Đúng token, sai secret của RS:**

~~~text
AS stores:
  token T1 = active=true
  caller orders-api-introspector expects S1

RS sends:
  T1 + caller orders-api-introspector using S_BAD

Result:
  AS rejects caller (401/403 according to AS)
  RS MUST NOT authenticate T1 from any guessed status
~~~

**Negative case 2 — Đúng caller, token sai audience:**

~~~text
RS caller = orders-api-introspector, credentials valid
AS T2 active=true, aud=Payments

Orders RS => REJECT
~~~

**Negative case 3 — Hai client IDs không bằng nhau nhưng hợp lệ:**

~~~text
RS caller = orders-api-introspector
T1 metadata client_id = shop-web
T1 aud=Orders, scope=orders.read, active=true

Nếu issuer/expiry/ACL cũng đạt, RS không được từ chối
chỉ vì hai client IDs không bằng nhau.
~~~

### 20.2. Kiểm thử không làm lộ credentials

Trong integration test, khi xác minh `Authorization: Basic ...`, đảm bảo:

- Mock AS/test server **không ghi nguyên request** vào CI report.
- Test fixture dùng **secret không có quyền production**.
- HTTP traces/exporters chỉ có event metadata được scrub.
- Không lưu HAR/cassettes chứa raw credentials.
- Test không đưa secret vào assertion failure message nếu expected/actual khác nhau.

Nếu secret bị ghi nhầm trong CI logs, **đổi secret test bị lộ** và sửa pipeline; với production secret thì phải coi là incident thực sự.

## 21. Checklist production cho Introspection client ID

### 21.1. Cấu hình Spring Boot

1. **Endpoint:** `introspection-uri` trỏ tới AS endpoint đã được phê duyệt, có HTTPS và hostname đúng?
2. **Caller identity:** `opaquetoken.client-id` là registration dành cho RS introspection chứ không nhầm OAuth login client ID?
3. **Client secret:** `opaquetoken.client-secret` được lấy từ secret manager/runtime an toàn, không hardcode?
4. **Authentication method:** AS có chấp nhận Basic theo auto-config hay yêu cầu mTLS/JWT assertion?
5. **Environment:** Dev/staging/production tách URL, caller registration và secrets?
6. **Dependency:** Có resource-server starter/phiên bản Spring Boot/Security phù hợp?
7. **Endpoint protection:** SecurityFilterChain áp đúng mọi protected APIs, không có route bypass?

### 21.2. Hợp đồng AS–RS

8. **Đăng ký AS:** AS đã tạo và bật caller ID, có phương thức xác thực và chính sách rõ?
9. **Least privilege:** Caller chỉ introspect resources/issuers/tenants cần thiết?
10. **Caller auth:** AS xác thực và phân quyền caller theo RFC 7662, không coi token text thay caller credential?
11. **Metadata minimization:** AS không trả email/profile/all scopes nếu RS không cần?
12. **Validation:** RS kiểm tra `active` đúng Boolean, issuer/audience/scope/exp theo contract?
13. **Original OAuth client:** `client_id` trong response được hiểu là client gốc, không so nhầm với RS caller ID?
14. **Business ACL:** RS vẫn kiểm quyền bản ghi/tenant, không chỉ scope?
15. **Sender constraints:** Nếu token bound DPoP/mTLS thì phải có metadata/proof/certificate validation riêng?
16. **Multi-AS:** Caller identity, credentials, routing và cache được tách theo AS/tenant?

### 21.3. Bảo mật secrets và vận hành

17. **TLS:** RS xác minh certificate/hostname khi gọi AS, không tắt TLS validation?
18. **Transport:** Không truyền Basic secret và token trong query string hoặc redirect tới host lạ?
19. **Logs:** Redact Basic Authorization, form `token`, response metadata nhạy cảm?
20. **Rotation:** Có owner, credential version, overlap strategy/rollout và phương án recovery?
21. **Revocation:** Khi RS credential bị compromise, AS có thể disable registration, audit và giới hạn metadata?
22. **Blast radius:** Không dùng shared admin secret cho nhiều RS/môi trường?
23. **Monitoring:** Có alert AS 401/403 caller failure, 429, 5xx, TLS, timeout và latency?
24. **Readiness:** Có phát hiện RS đang sống nhưng không xác minh được token?
25. **Rate limiting:** Retry/circuit breaker không tạo thác lũ tới AS khi secret sai/outage?
26. **Fail closed:** Lỗi caller authentication hoặc AS unavailable không bị coi là token active?

### 21.4. Caching, kiểm thử và triển khai

27. **Cache context:** Cache key tách issuer, caller ID và audience; không lộ raw token?
28. **Cache TTL:** Không cache vượt `exp` hoặc gia hạn vô hạn; có SLO revocation propagation?
29. **Canary tests:** Mock AS xác minh đúng caller ID/method và response types?
30. **Negative tests:** Có sai secret, sai audience, token inactive, missing fields, AS 401/403/5xx?
31. **Deployment:** Rolling update đã kiểm tra secret version trên mọi pods/regions?
32. **DR:** Restore không đưa cấu hình cũ/secret hết hiệu lực vào production?
33. **Documentation:** Có runbook không yêu cầu gửi raw client secret/access token để debug?
34. **Ownership:** Ai phụ trách đăng ký AS, Spring Boot config, secret rotation và kiểm tra quyền introspection?

## 22. Kết luận

**Introspection client ID** trong cấu hình Spring Boot opaque token là **danh tính của Resource Server khi gọi Authorization Server để hỏi về token**, thường dùng cùng client secret trong HTTP Basic qua TLS.

Những điều phải nhớ:

- `spring.security.oauth2.resourceserver.opaquetoken.client-id` **không phải** `client_id` của OAuth client đã xin token. Trong response RFC 7662, `client_id` có thể là `shop-web` trong khi RS caller là `orders-api-introspector`.
- Client ID **không phải secret**; client-secret/private key/certificate mới là bằng chứng xác thực cần bảo vệ. AS còn phải **phân quyền caller** theo tài nguyên/issuer/tenant.
- Đúng credentials để introspect **không đồng nghĩa token được phép gọi mọi API**. RS vẫn kiểm tra `active`, issuer, audience, scope, lifetime, revocation, sender binding nếu có và ACL.
- **AS HTTP 401 do RS secret sai** khác **HTTP 200 với `active:false`**. Cần phân loại đúng, alert và fail closed; không khiến client refresh access token vô ích hoặc chuyển sang anonymous allow.
- Secret rotation, caches, TLS, AS outage và nhiều RS/regions cần thiết kế cùng nhau. Không dùng một registration có quyền quản trị rộng để “đơn giản hóa”.

Một hệ thống an toàn xác định rõ: **ai được phép hỏi về token, AS xác thực người hỏi thế nào, người hỏi được biết những metadata nào, và RS phải kiểm tra điều gì trước khi cấp quyền**. Khi bốn câu hỏi này có câu trả lời và được kiểm thử end-to-end, `client-id` mới là một phần đúng của kiến trúc opaque access token.

## Tài liệu tiêu chuẩn và nguồn tham khảo

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): request/response, caller authentication/authorization, `active`, token metadata và caching.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): OAuth client ID, client authentication, grants, access/refresh tokens.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): sử dụng Bearer access token và HTTP error semantics.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): thu hồi token, ảnh hưởng tới state và introspection.
- [RFC 7617 — The 'Basic' HTTP Authentication Scheme](https://www.rfc-editor.org/rfc/rfc7617): cơ chế Basic, credential encoding và yêu cầu bảo vệ transport.
- [RFC 7523 — JSON Web Token (JWT) Profile for OAuth 2.0 Client Authentication and Authorization Grants](https://www.rfc-editor.org/rfc/rfc7523): một số mô hình client authentication bằng signed JWT assertion.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS client authentication và certificate-bound tokens (hai mối quan hệ cần phân biệt).
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): proof-of-possession của access token, độc lập với credentials gọi introspection.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): thực hành bảo mật OAuth, giảm token theft và kiểm soát grant.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): audience/resource restrictions khi cấp token.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): introspection-based authentication và cấu hình Spring Resource Server.
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): properties, YAML, environment variables và cấu hình runtime.
