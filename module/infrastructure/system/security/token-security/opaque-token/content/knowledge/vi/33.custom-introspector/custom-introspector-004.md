# Gọi RestClient trong custom OpaqueTokenIntrospector: xác minh opaque token an toàn

## Mục tiêu học tập

Sau bài **“Gọi RestClient”** thuộc chương **“Custom introspector”**, bạn có thể:

- Giải thích vì sao một **OAuth 2.0 Resource Server (RS)** dùng **custom OpaqueTokenIntrospector** để gọi **Authorization Server (AS)** bằng Spring **RestClient** khi nhận **opaque access token**.
- Phân biệt **RestClient**, **RestTemplate**, **WebClient**, **OpaqueTokenIntrospector**, **BearerTokenAuthenticationFilter** và **Nimbus/SpringOpaqueTokenIntrospector** theo trách nhiệm.
- Dựng HTTP **POST introspection** theo **RFC 7662**, với body `application/x-www-form-urlencoded` chứa `token`, và xác thực RS caller với AS bằng cơ chế được đăng ký.
- Cấu hình **URI đáng tin, HTTPS, TLS certificate/hostname validation, timeout, redirect policy và connection pooling** cho outbound HTTP client.
- Dùng `RestClient` gửi form đúng cách, xử lý response `application/json`, phân biệt `active:true` và `active:false` **theo kiểu Boolean**.
- Ánh xạ metadata từ AS thành **OAuth2AuthenticatedPrincipal** và `SCOPE_` authorities, đồng thời kiểm tra **audience, issuer, expiry, token type** theo hợp đồng.
- Phân biệt **invalid/inactive token** với **HTTP 401 do credential RS sai**, **HTTP 429/5xx**, timeout, TLS và malformed JSON; biết vì sao **fail closed** là bắt buộc.
- Tích hợp custom introspector với **Spring Boot + SecurityFilterChain** mà không mở lại Basic/form/session authentication cho business API.
- Thiết kế **cache TTL, revocation propagation, concurrency/retry budget**, bảo vệ raw access token, RS credential và metadata khỏi logs/traces.
- Kiểm thử `RestClient` bằng mock HTTP client hoặc AS stub, và dùng **MockMvc** để chứng minh toàn bộ filter chain từ Bearer header tới policy.

> **Phiên bản và phạm vi:** `RestClient` là API HTTP đồng bộ được đưa vào **Spring Framework 6.1**, thường có trong **Spring Boot 3.2+**. Ví dụ minh họa stack **Servlet / Spring MVC**, Spring Security 6.x và Java tương thích với dự án. Constructor/builder, HTTP adapter, exception translation của một số Spring Security versions có thể khác: **đối chiếu Javadoc, BOM và kiểm thử code theo dependency thực tế**. Với **WebFlux**, nên dùng `ReactiveOpaqueTokenIntrospector` cùng WebClient/non-blocking HTTP thay vì blocking RestClient trên event loop. `https://auth.example.test`, token và credential trong bài đều là giả lập.

## 1. Tại sao phải gọi RestClient khi introspect opaque token?

Opaque access token là chuỗi được AS phát hành mà RS **không thể tự rút ra một bộ claims đáng tin chỉ bằng giải mã string**. Client trình token khi gọi API:

~~~http
GET /api/orders/123 HTTP/1.1
Host: orders.example.test
Authorization: Bearer <OPAQUE_ACCESS_TOKEN_GIA_LAP>
~~~

RS cần xác minh token theo hợp đồng AS–RS. Một cơ chế điển hình là gửi raw token tới **RFC 7662 Token Introspection**:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <CREDENTIAL_CUA_ORDERS_RS>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<OPAQUE_ACCESS_TOKEN_GIA_LAP>&token_type_hint=access_token
~~~

AS phản hồi metadata, chẳng hạn:

~~~json
{
  "active": true,
  "client_id": "shopping-web",
  "sub": "user-42",
  "scope": "orders:read orders:cancel",
  "aud": ["orders-api"],
  "iss": "https://auth.example.test",
  "exp": 1893492600,
  "token_type": "Bearer"
}
~~~

**RestClient** giúp gửi HTTP POST và deserialize JSON. Nhưng nó **không tự hiểu RFC 7662, OAuth token state, audience hay chính sách nghiệp vụ** nếu ứng dụng không thiết kế các bước đó.

### 1.1. Vai trò của từng thành phần

| Thành phần | Trách nhiệm |
|---|---|
| **BearerTokenAuthenticationFilter** | Trích token từ request `Authorization: Bearer ...` theo cấu hình resolver. |
| **OpaqueTokenIntrospector** | Hợp đồng xác minh opaque token và trả principal được tin cậy hoặc lỗi. |
| **Custom RestClient-based introspector** | Dùng RestClient gọi AS, phân tích `active` và metadata, tạo principal. |
| **RestClient** | HTTP client đồng bộ; serialize form, gửi request, nhận JSON/HTTP errors. |
| **Authorization Server** | Kiểm tra token state/grant, expiry/revocation và giới hạn metadata theo caller. |
| **SecurityFilterChain** | Ràng buộc endpoint với `SCOPE_` authority và route policy. |
| **Domain service** | Kiểm tra quyền subject/client, tenant, object và action cụ thể. |

**Một kết quả `active:true` không đủ để tự cho phép `GET /api/orders/123`.** Token còn phải dành cho đúng API (audience), đủ scope, không hết hạn, có sender proof nếu bị ràng buộc và có quyền trên order 123.

### 1.2. Luồng đầy đủ

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant RS as Spring Security Resource Server
    participant I as Custom OpaqueTokenIntrospector
    participant HTTP as Spring RestClient
    participant AS as Authorization Server
    participant Store as AS Token State Store
    participant S as Order Service

    C->>RS: GET /api/orders/123 + Authorization Bearer
    RS->>I: introspect(rawOpaqueToken)
    I->>HTTP: POST trusted /introspect + form token
    HTTP->>AS: TLS + RS caller authentication
    AS->>Store: Lookup token, expiry, revoke, grant
    Store-->>AS: Token state và claims được phép
    AS-->>HTTP: JSON active, scope, aud, exp...
    HTTP-->>I: Typed response hoặc HTTP/transport error
    I->>I: Kiểm tra active, aud, time, metadata contract
    I-->>RS: OAuth2AuthenticatedPrincipal hoặc exception
    RS->>RS: Kiểm tra SCOPE_ theo endpoint
    RS->>S: Kiểm tra subject/tenant/order ID
    S-->>RS: Đối tượng được phép
    RS-->>C: HTTP response theo policy
~~~

### 1.3. Khi nào cần custom introspector?

Không phải API nào cũng cần tự viết HTTP client. **Spring Security** có các implementations hỗ trợ introspection theo phiên bản, như `NimbusOpaqueTokenIntrospector` và ở một số dòng `SpringOpaqueTokenIntrospector`. Có thể ưu tiên dùng sẵn chúng.

Custom RestClient hữu ích khi:

- AS dùng **caller authentication** hoặc custom headers đã được phê duyệt mà implementation mặc định khó cấu hình.
- Cần **timeout, connection pool, proxy, TLS trust store, redirect policy** cụ thể.
- Cần **validation `aud`/issuer/token type** hoặc metadata schema chặt.
- Cần metrics/circuit breaker/caching theo SLO được thiết kế riêng.
- Cần xử lý rõ **invalid token** khác **AS dependency outage**.
- Dịch vụ sử dụng một phiên bản Spring Framework có `RestClient`, nhưng cần HTTP wiring tùy chỉnh.

**Không viết lại cả RFC 7662 chỉ để đổi một field**, nếu có thể decorate một introspector chuẩn với policy kiểm tra audience và scope. Mỗi dòng code HTTP/token parsing tự viết thêm nghĩa vụ kiểm thử và bảo mật.

## 2. RestClient là gì và nó khác WebClient thế nào?

**RestClient** là **fluent synchronous HTTP client** trong Spring Framework 6.1. Ví dụ khái niệm:

~~~java
RestClient restClient = RestClient.builder().build();

String response = restClient.get()
    .uri("https://service.example.test/ping")
    .retrieve()
    .body(String.class);
~~~

Trong thực hành OAuth, chúng ta sử dụng `post()`, `contentType(...)`, `body(form)`, `retrieve()` và deserialize JSON.

| Client API | Mô hình | Phù hợp |
|---|---|---|
| **RestClient** | Đồng bộ/blocking, fluent. | Spring MVC Resource Server cần HTTP introspection qua interface đồng bộ. |
| **RestTemplate** | Đồng bộ/blocking, API truyền thống. | Legacy hoặc khi implementation/framework đang dùng nó. |
| **WebClient** | Reactive/non-blocking. | Spring WebFlux, HTTP calls cần reactive composition. |
| **SpringOpaqueTokenIntrospector/Nimbus...** | Abstraction đã triển khai introspection. | Ưu tiên khi đáp ứng contract AS và customization cần thiết. |

**RestClient khác RestTemplate ở API, không có nghĩa RestClient tự có caching hay tự chống retry storm.** Chọn HTTP request factory/underlying client, timeout và pool phù hợp.

### 2.1. Đừng block event loop WebFlux

Ví dụ này triển khai:

~~~java
public OAuth2AuthenticatedPrincipal introspect(String token)
~~~

đây là một lời gọi **đồng bộ**. Với WebFlux cần nhánh `ReactiveOpaqueTokenIntrospector`/HTTP non-blocking tương ứng; chạy RestClient blocking trên Reactor event-loop gây **thread starvation** và làm xấu latency/throughput.

### 2.2. RestClient không phải authorization policy engine

`RestClient.retrieve().body(...)` có thể trả đúng JSON nhưng vẫn thiếu một bước:

~~~text
HTTP 200:
  {"active": true, "aud": ["payments-api"], "scope": "orders:read"}

RestClient:
  Deserialize JSON thành object.

orders-api:
  PHẢI từ chối vì aud không phải orders-api.
~~~

**Chạy HTTP request thành công không đồng nghĩa xác thực/ủy quyền thành công.**

## 3. Cấu hình endpoint introspection theo RFC 7662

### 3.1. Tách endpoint AS khỏi Client request

Ví dụ URI:

~~~text
https://auth.example.test/oauth2/introspect
~~~

URI này phải được lấy từ **metadata/tài liệu AS đáng tin**. RFC 7662 **không bắt buộc** path cố định `/oauth2/introspect`.

Không nhầm với:

| URI | Dùng để |
|---|---|
| `https://auth.example.test` | Issuer identifier, không mặc nhiên là introspection endpoint. |
| `/oauth2/authorize` | Authorization endpoint cho user authorization flow. |
| `/oauth2/token` | Token endpoint để Client xin token/refresh. |
| **`/oauth2/introspect`** | Introspection endpoint để RS kiểm tra token. |
| `/oauth2/revoke` | Token revocation request, không phải introspection. |
| `/oauth2/jwks` | Public key discovery cho JWT/JWS, không thay opaque introspection. |

Khi AS hỗ trợ **RFC 8414 Authorization Server Metadata**, metadata có thể chứa `introspection_endpoint` và `introspection_endpoint_auth_methods_supported`. Vẫn cần chọn nguồn metadata tin cậy, kiểm tra issuer và bảo vệ chống SSRF.

### 3.2. Không xây URL từ token hoặc user input

Mẫu sai:

~~~java
// ANTIPATTERN: tuyệt đối không dùng
String introspectionUrl = request.getHeader("X-Introspection-URL");
restClient.post().uri(introspectionUrl).body(form).retrieve();
~~~

Attacker có thể chỉ định một host do họ kiểm soát. RS có nguy cơ gửi **raw access token và RS introspection credential** sang endpoint không tin cậy.

**Đúng:** URI phải đến từ cấu hình server-side được kiểm soát hoặc registry các AS đã được phê duyệt; nếu nhiều tenant, chọn theo tenant context đã được xác minh.

### 3.3. TLS và redirect

- Dùng **HTTPS**, xác minh **certificate chain và hostname**.
- Cấu hình trust store phù hợp CA nội bộ, **không disable TLS verification**.
- Không tự follow **cross-host redirect** đối với POST chứa raw token và caller credentials.
- Nếu AS chuyển endpoint, cần thay đổi URI qua review/config rollout, không tin redirect đến host bất kỳ.
- Giới hạn egress tới AS/proxy đã được phê duyệt khi có thể.
- Không nhúng credential dưới dạng `https://user:secret@host` hoặc query.
- Kiểm thử network proxy/service mesh không ghi raw Authorization/form.

**HTTPS xác thực đường truyền đến hostname**, nhưng nếu hostname của AS bị cấu hình thành host attacker thì HTTPS vẫn có thể hoạt động. Do đó phải bảo vệ **tính toàn vẹn của cấu hình URI**.

## 4. Introspection request: method, headers và form

Một request RFC 7662 điển hình:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <RS_CALLER_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<OPAQUE_ACCESS_TOKEN>&token_type_hint=access_token
~~~

### 4.1. `token` là bắt buộc, `token_type_hint` là tùy chọn

- `token`: raw token RS cần hỏi, không đổi case, không hash nó trước khi gửi AS nếu giao thức yêu cầu raw value.
- `token_type_hint=access_token`: gợi ý cho AS lookup, **không phải chứng cứ** token là access token.
- Hệ thống có thể bỏ hint, tùy AS contract. Nếu gửi hint thì phải **xác minh AS hỗ trợ đúng**, không dựa vào hint để bỏ kiểm tra token type.

**Không gửi token trong URL query**, vì HTTP/access logs, referrer và monitoring có thể lưu URL. Dùng **form body** qua TLS.

### 4.2. Dùng đúng `Content-Type`

`application/x-www-form-urlencoded` không phải JSON body:

~~~http
Content-Type: application/json

{"token":"rawOpaqueValue"}
~~~

Request JSON trên có thể là hợp đồng riêng của một dịch vụ, nhưng **không phải HTTP form của RFC 7662**. Nếu AS đòi custom protocol, phải xác nhận và không mô tả nó nhầm thành RFC 7662.

Trong Spring, `LinkedMultiValueMap<String,String>` kết hợp `MediaType.APPLICATION_FORM_URLENCODED` giúp HTTP message converter mã hóa đúng `token` chứa ký tự như `+`, `/`, `=`, `&`.

### 4.3. Caller credentials khác token Client gửi API

Có **hai hop và hai loại credential**:

~~~text
Client -> orders-api:
    Authorization: Bearer <OPAQUE_ACCESS_TOKEN>

orders-api -> AS introspection:
    Authorization: Basic <ORDERS_RS_CLIENT_ID_AND_SECRET>
    Form body: token=<OPAQUE_ACCESS_TOKEN>
~~~

**Basic ở hop RS→AS có thể hoàn toàn hợp lệ**, mặc dù business API ở hop Client→RS chỉ chấp nhận Bearer. Không nhầm hai trách nhiệm và không lấy secret của Client frontend để cấu hình introspection caller.

### 4.4. Phương thức xác thực introspection caller

| Phương thức | Cơ chế | Khi dùng |
|---|---|---|
| `client_secret_basic` | RS gửi Basic client credential qua HTTPS. | Khi AS có registration hỗ trợ. |
| `client_secret_post` | Credential trong form body nếu AS cho phép. | Cần ngăn body logging; không mặc định giống Basic. |
| `private_key_jwt` | RS ký Client assertion. | Cần quản lý khóa, audience assertion, exp/jti. |
| **mTLS** | RS trình TLS Client certificate. | Cần TLS key/cert config đúng, rotation. |
| Bearer caller credential | RS dùng một token khác để được phép introspect. | Không nhầm với access token đang được introspect. |

**Không dùng các phương thức tùy tiện đồng thời**. Chọn theo AS metadata/registration, bảo vệ đúng loại secret và xác minh HTTP request thực sự tương ứng.

## 5. Cấu hình RestClient với timeout và trust boundary

Chỉ viết:

~~~java
RestClient restClient = RestClient.create();
~~~

có thể dùng được cho HTTP cơ bản, nhưng không đủ làm **thiết kế production** cho đường authentication trọng yếu. Cần quyết định timeout, pool, proxy, TLS, redirects và telemetry.

### 5.1. Ví dụ cấu hình timeout đơn giản

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration
public class IntrospectionHttpConfig {

    @Bean
    RestClient introspectionRestClient() {
        SimpleClientHttpRequestFactory requestFactory =
            new SimpleClientHttpRequestFactory();

        requestFactory.setConnectTimeout(2_000); // milliseconds
        requestFactory.setReadTimeout(3_000);    // milliseconds

        return RestClient.builder()
            .requestFactory(requestFactory)
            .build();
    }
}
~~~

Đây là **cấu hình minh họa** cho một HTTP request factory đơn giản. Tùy version và hạ tầng, cần kiểm tra API timeout cụ thể, DNS/TLS handshake timeout, connection reuse và khả năng hỗ trợ proxy.

### 5.2. Vì sao `SimpleClientHttpRequestFactory` chưa phải lựa chọn bắt buộc production?

Lớp này minh họa cách gắn timeouts, nhưng hệ thống lưu lượng cao có thể cần một client HTTP bên dưới có:

- **Connection pooling** và giới hạn số kết nối đồng thời tới AS.
- Timeout lấy kết nối từ pool.
- TLS custom trust store/mTLS khi AS yêu cầu.
- Redirect policy kiểm soát chặt (đặc biệt cross-origin).
- Proxy support và HTTP telemetry redaction.
- Circuit breaker/concurrency limit được kiểm thử.
- Observability p50/p95/p99 và lỗi network.

**Không có một công thức factory duy nhất cho mọi Spring Boot deployment.** Hãy lựa chọn client thực tế theo dependency/traffic, kiểm tra behavior bằng integration tests.

### 5.3. Timeout là quyết định availability lẫn bảo mật

Nếu AS mất 10 giây mới trả, mỗi request RS có thể giữ thread, connection và RAM. Khi nhiều Client retry, RS dễ rơi vào **thread pool exhaustion**.

Cần ít nhất:

| Giới hạn | Vai trò |
|---|---|
| Connect timeout | Không chờ kết nối mạng quá lâu. |
| Read/response timeout | Không chờ AS trả response vô hạn. |
| Pool acquisition timeout | Không queue vô hạn khi pool đầy. |
| Max connections/concurrency | Không DDoS ngược AS từ quá nhiều RS requests. |
| Overall API deadline | Introspection không tiêu hết ngân sách của API. |
| Retry budget + jitter | Không tạo retry storm khi AS 429/5xx. |

Ví dụ 2 giây kết nối và 3 giây đọc **chỉ là con số minh họa**, không phải SLO mặc định tốt cho mọi ứng dụng. Các giá trị thực phải được chọn từ latency budget, measured p99 và khả năng AS.

### 5.4. Không tự gửi raw token khi retry đến endpoint dự phòng không tin cậy

Một số ứng dụng muốn cấu hình:

~~~text
primary AS down -> fallback to arbitrary URL from request
~~~

Đây là **credential exfiltration**. HA/failover phải dùng **AS endpoints đã được phê duyệt, TLS và caller credentials đúng môi trường**, không tự đổi host theo dữ liệu request.

## 6. Gửi POST bằng RestClient: form encoding và Basic authentication

Ví dụ Java lõi khi ứng dụng đã có `RestClient`, `URI` và RS caller credential:

~~~java
import java.net.URI;
import java.util.Map;

import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.MediaType;
import org.springframework.util.LinkedMultiValueMap;
import org.springframework.util.MultiValueMap;
import org.springframework.web.client.RestClient;

public final class IntrospectionHttpGateway {

    private final RestClient restClient;
    private final URI uri;
    private final String rsClientId;
    private final String rsClientSecret;

    public IntrospectionHttpGateway(
            RestClient restClient,
            URI trustedIntrospectionUri,
            String rsClientId,
            String rsClientSecret) {
        this.restClient = restClient;
        this.uri = trustedIntrospectionUri;
        this.rsClientId = rsClientId;
        this.rsClientSecret = rsClientSecret;
    }

    public Map<String, Object> call(String rawAccessToken) {
        MultiValueMap<String, String> form = new LinkedMultiValueMap<>();
        form.add("token", rawAccessToken);
        form.add("token_type_hint", "access_token");

        return restClient.post()
            .uri(uri)
            .headers(headers -> headers.setBasicAuth(rsClientId, rsClientSecret))
            .contentType(MediaType.APPLICATION_FORM_URLENCODED)
            .accept(MediaType.APPLICATION_JSON)
            .body(form)
            .retrieve()
            .body(new ParameterizedTypeReference<Map<String, Object>>() {});
    }
}
~~~

### 6.1. Vì sao dùng `MultiValueMap` thay ghép chuỗi?

Code nguy hiểm:

~~~java
String form = "token=" + rawAccessToken;
~~~

Nếu token chứa `&`, `+` hoặc `=`, form cần được **encode đúng**; ghép chuỗi trực tiếp có thể làm thay đổi giá trị hoặc thêm tham số giả. `MultiValueMap` + Spring form converter giúp mã hóa theo Content-Type.

**Không URL-encode token thủ công rồi đưa vào MultiValueMap** vì có thể bị **double-encode**. Test token chứa ký tự hợp lệ của Bearer grammar, bao gồm dấu `+`, `/`, `=` và `.`.

### 6.2. `setBasicAuth` làm gì?

`HttpHeaders.setBasicAuth(...)` dựng giá trị Basic Authorization theo cơ chế của Spring. **Base64 chỉ là encoding**, không thay HTTPS và bảo vệ credential.

Với Client ID/secret có Unicode hoặc ký tự đặc biệt, cần **đối chiếu RFC 6749 và AS contract về encoding**, tránh giả định mọi AS nhận một Basic header tạo từ raw Unicode giống nhau. Thử nghiệm với credential test chứa `:`, `+`, Unicode hoặc ký tự cần encoding khi hệ thống thực tế cho phép.

### 6.3. Không trộn inbound và outbound Authorization

**Inbound** `Authorization: Bearer <raw token>` được Spring Bearer filter xử lý.

**Outbound** `Authorization: Basic <RS secret>` là **RestClient gọi AS**.

Không forward nguyên inbound Authorization header tới AS như caller authentication, và không lấy RS Basic credential gửi ngược về Client.

### 6.4. Status HTTP mặc định của `retrieve()`

Với Spring RestClient, `retrieve()` thông thường xử lý **4xx/5xx như lỗi HTTP**, không biến chúng thành `{"active":false}` một cách tự động. **HTTP 200** có thể mang `active:false` và cần parse body.

Một introspection response lỗi:

~~~http
HTTP/1.1 401 Unauthorized

{"error":"invalid_client"}
~~~

không được coi là “access token của người dùng đã bị thu hồi”; nó có thể nghĩa **RS caller credentials không hợp lệ**.

### 6.5. Giới hạn của ví dụ gateway

`IntrospectionHttpGateway.call()` chỉ xây request và parse JSON. Nó **chưa**:

- Kiểm tra `active` kiểu Boolean.
- Kiểm tra `aud`, scope, exp, issuer, token type.
- Phân loại lỗi dependency vs token invalid.
- Xây **OAuth2AuthenticatedPrincipal**.
- Cấu hình retries/cache/metrics và fail closed.
- Đảm bảo AS không trả metadata ngoài hợp đồng.

**Không dùng gateway một mình làm hàm cho phép truy cập API**; cần lớp `OpaqueTokenIntrospector` thực hiện validation tiếp theo.


## 7. Tự triển khai OpaqueTokenIntrospector dùng RestClient

**Mục tiêu:** Nhận token từ Spring Security, gọi AS bằng `IntrospectionHttpGateway` ở mục 6, **chỉ trả principal khi response đáp ứng hợp đồng xác minh**. Tách HTTP gateway khỏi validation giúp kiểm thử dễ dàng và tránh đánh đồng lỗi token với lỗi mạng.

### 7.1. Hai lớp lỗi cần tách biệt

- **BadOpaqueTokenException:** AS trả `active:false`, hoặc token active nhưng không được RS hiện tại chấp nhận theo audience/temporal policy.
- **IntrospectionDependencyException:** RS **không có response RFC 7662 tin cậy** do AS HTTP 401 caller, 5xx, timeout, TLS, JSON sai schema, v.v.

Định nghĩa custom exception cho lỗi phụ thuộc:

~~~java
package example.orders.security;

public final class IntrospectionDependencyException
        extends RuntimeException {

    public IntrospectionDependencyException(String message) {
        super(message);
    }

    public IntrospectionDependencyException(
            String message, Throwable cause) {
        super(message, cause);
    }
}
~~~

Đây là **class ứng dụng minh họa**, không phải exception framework có sẵn. Tùy Spring Security version, một RuntimeException từ introspector **có thể không tự thành HTTP 503**; ứng dụng phải thiết kế exception translation riêng và test.

### 7.2. Implementation: strict active, exact audience, scope mapping

~~~java
package example.orders.security;

import java.time.Clock;
import java.util.ArrayList;
import java.util.Collection;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.web.client.RestClientException;

public final class RestClientOpaqueTokenIntrospector
        implements OpaqueTokenIntrospector {

    private final IntrospectionHttpGateway gateway;
    private final String expectedAudience;
    private final Clock clock;

    public RestClientOpaqueTokenIntrospector(
            IntrospectionHttpGateway gateway,
            String expectedAudience,
            Clock clock) {
        if (gateway == null || expectedAudience == null
                || expectedAudience.isBlank() || clock == null) {
            throw new IllegalArgumentException(
                "Introspection configuration is incomplete");
        }
        this.gateway = gateway;
        this.expectedAudience = expectedAudience;
        this.clock = clock;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        if (token == null || token.isBlank()) {
            throw new BadOpaqueTokenException("Missing access token");
        }

        Map<String, Object> response;
        try {
            response = gateway.call(token);
        } catch (RestClientException ex) {
            throw new IntrospectionDependencyException(
                "Unable to verify token with Authorization Server", ex);
        }

        if (response == null) {
            throw new IntrospectionDependencyException(
                "Introspection response body is missing");
        }

        Object active = response.get("active");
        if (!(active instanceof Boolean)) {
            throw new IntrospectionDependencyException(
                "Invalid introspection active field");
        }
        if (!((Boolean) active)) {
            throw new BadOpaqueTokenException("Access token is inactive");
        }

        if (!audienceMatches(response.get("aud"))) {
            throw new BadOpaqueTokenException(
                "Access token audience is not accepted");
        }

        checkExpirationIfPresent(response.get("exp"));

        Object rawScope = response.get("scope");
        if (rawScope != null && !(rawScope instanceof String)) {
            throw new IntrospectionDependencyException(
                "Invalid introspection scope field");
        }

        String scopeText = rawScope instanceof String
                ? (String) rawScope : "";
        Collection<GrantedAuthority> authorities =
                scopeAuthorities(scopeText);

        String principalName = principalName(response);
        Map<String, Object> trustedAttributes = allowlistedAttributes(response);

        return new DefaultOAuth2AuthenticatedPrincipal(
            principalName, trustedAttributes, authorities);
    }

    private boolean audienceMatches(Object value) {
        if (value instanceof String) {
            return expectedAudience.equals(value);
        }
        if (value instanceof Collection<?>) {
            Collection<?> values = (Collection<?>) value;
            return !values.isEmpty()
                && values.stream().allMatch(String.class::isInstance)
                && values.contains(expectedAudience);
        }
        return false;
    }

    private void checkExpirationIfPresent(Object value) {
        if (value == null) {
            return; // RFC 7662 exp là optional; AS vẫn xét active.
        }
        if (!(value instanceof Number)) {
            throw new IntrospectionDependencyException(
                "Invalid introspection exp field");
        }
        Number number = (Number) value;
        long expSeconds = number.longValue();

        if (!Double.isFinite(number.doubleValue())
                || number.doubleValue() != (double) expSeconds) {
            throw new IntrospectionDependencyException(
                "Invalid introspection expiration timestamp");
        }
        if (expSeconds <= clock.instant().getEpochSecond()) {
            throw new BadOpaqueTokenException("Access token is expired");
        }
    }

    private Collection<GrantedAuthority> scopeAuthorities(String scopeText) {
        List<GrantedAuthority> authorities = new ArrayList<>();
        for (String scope : scopeText.split(" ")) {
            if (!scope.isBlank()) {
                authorities.add(
                    new SimpleGrantedAuthority("SCOPE_" + scope));
            }
        }
        return authorities;
    }

    private String principalName(Map<String, Object> response) {
        Object sub = response.get("sub");
        if (sub instanceof String && !((String) sub).isBlank()) {
            return (String) sub;
        }
        Object clientId = response.get("client_id");
        if (clientId instanceof String
                && !((String) clientId).isBlank()) {
            return (String) clientId;
        }
        throw new IntrospectionDependencyException(
            "Required identity metadata is missing");
    }

    private Map<String, Object> allowlistedAttributes(
            Map<String, Object> response) {
        Map<String, Object> attributes = new LinkedHashMap<>();
        for (String field : List.of(
                "sub", "client_id", "scope", "aud", "iss",
                "exp", "iat", "nbf", "token_type")) {
            Object value = response.get(field);
            if (value != null) {
                attributes.put(field, value);
            }
        }
        return attributes;
    }
}
~~~

### 7.3. Phân tích những quyết định bảo mật trong code

1. Không trả principal khi HTTP client lỗi hoặc AS chưa xác minh được token.
2. `active` phải là **Boolean**, không ép chuỗi `"true"` thành true.
3. `active:false` là **kết quả token inactive**; HTTP 401 của AS không phải bằng chứng token đã bị thu hồi.
4. Audience phải **exact match** với expected audience được cấu hình ở RS; không tin `X-Audience` của Client.
5. `exp` khi có phải là timestamp còn ở tương lai; token có thể đã revoked trước exp nên vẫn phải xét active.
6. `scope` là chuỗi scope theo RFC 7662; mapper tạo `SCOPE_orders:read`, không tự thêm `ROLE_ADMIN`.
7. Tên principal dùng `sub` hoặc `client_id` trong demo; **user-grant và client credentials grant có ngữ nghĩa khác nhau**.
8. Chỉ giữ allowlisted attributes, giảm dữ liệu không cần thiết trong SecurityContext; attributes còn giữ vẫn cần được bảo vệ khỏi log/trace.

### 7.4. Phạm vi và các điểm phải mở rộng

Đây là một **implementation minh họa**, không thay đầy đủ token profile AS. Production cần thêm nếu hợp đồng yêu cầu:

- Validate `iss`/AS trust, `nbf`, token type và clock skew.
- DPoP/mTLS sender proof khi token ràng buộc khóa/chứng chỉ.
- Kiểm soát metadata quá lớn/deep, unknown claim types, nested attributes.
- Scope catalog, kiểm soát authority mapping và business permission theo tenant/object.
- HTTP error handler, breaker/cache/retry, metrics/alerting, secret lifecycle.
- Kiểm tra code với version Spring/Jackson thực tế và integration AS test.

**RFC 7662 không bắt buộc AS trả `aud` hoặc `exp` trong mọi response.** Trong ví dụ, thiếu audience bị reject theo **policy riêng của orders-api**. Nếu không có `exp`, AS vẫn phải xét active; nếu cache thì cần TTL hữu hạn đã được phê duyệt.

### 7.5. Các antipattern cần loại bỏ

Không ép kiểu active theo chuỗi:

~~~java
// ANTIPATTERN
boolean active = Boolean.parseBoolean(
    String.valueOf(response.get("active")));
~~~

Không so audience bằng substring:

~~~java
// ANTIPATTERN: orders-api-staging cũng chứa orders-api
return response.get("aud").toString().contains("orders-api");
~~~

Không so scope bằng substring:

~~~java
// ANTIPATTERN: payments:read cũng chứa read
if (scopeText.contains("read")) {
    grant("SCOPE_orders:read");
}
~~~

Hãy kiểm tra **kiểu và giá trị chính xác**, đồng thời để route policy quyết định scope bắt buộc.

## 8. Lắp custom introspector vào Spring Boot

Cấu hình mẫu:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-rs
          client-secret: ${OAUTH_RS_INTROSPECTION_SECRET}

security:
  expected-audience: orders-api
~~~

`security.expected-audience` là **custom property của ứng dụng**: Spring Boot không tự biến nó thành audience validation nếu chưa có code kiểm tra.

### 8.1. Lắp gateway vào bean introspector

~~~java
import java.net.URI;
import java.time.Clock;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.web.client.RestClient;

@Configuration
public class OpaqueIntrospectionBeans {

    @Bean
    OpaqueTokenIntrospector introspector(
            @Qualifier("introspectionRestClient") RestClient restClient,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String uri,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String rsClientId,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String rsSecret,
            @Value("${security.expected-audience}")
            String expectedAudience) {

        IntrospectionHttpGateway gateway =
            new IntrospectionHttpGateway(
                restClient, URI.create(uri), rsClientId, rsSecret);

        return new RestClientOpaqueTokenIntrospector(
            gateway, expectedAudience, Clock.systemUTC());
    }
}
~~~

`IntrospectionHttpGateway` và `RestClientOpaqueTokenIntrospector` là **lớp của ứng dụng** được trình bày trong bài, không phải API Spring Security có sẵn. Bean `introspectionRestClient` được định nghĩa tại mục 5; nếu có nhiều HTTP clients, **@Qualifier tránh lấy nhầm client** có logging/interceptor/credentials không phù hợp.

### 8.2. Validate URI lúc khởi động

`URI.create(...)` **chỉ parse URI**, chưa bảo đảm đúng host tin cậy. Với production, cần policy như:

~~~text
uri.scheme == https
uri.host thuộc AS host allowlist
uri.userInfo == null
uri.fragment == null
uri.query không chứa secrets và không có query bất thường
uri.path được phê duyệt là introspection endpoint
~~~

Sau đó kiểm soát network egress, TLS, redirects, DNS/proxy và configuration integrity tại runtime. Không xây URI từ Bearer token hay HTTP header Client.

### 8.3. SecurityFilterChain sử dụng đúng bean

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.web.SecurityFilterChain;

@Bean
SecurityFilterChain api(
        HttpSecurity http,
        OpaqueTokenIntrospector introspector) throws Exception {
    http
        .sessionManagement(session -> session
            .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        .httpBasic(AbstractHttpConfigurer::disable)
        .formLogin(AbstractHttpConfigurer::disable)
        .csrf(csrf -> csrf.disable()) // Chỉ API thuần Bearer không dùng cookie
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders:read")
            .requestMatchers(HttpMethod.POST, "/api/orders/*/cancel")
                .hasAuthority("SCOPE_orders:cancel")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(opaque -> opaque.introspector(introspector)));
    return http.build();
}
~~~

Đây là **một filter chain minh họa**, không tạo thêm chain trùng route nếu dự án đã có security configuration. `csrf.disable()` chỉ phù hợp khi API không dựa vào credentials do browser tự gửi như cookie/session.

### 8.4. Basic trên hop RS→AS khác Basic trên hop Client→RS

~~~text
Client -> orders-api:
    Authorization: Bearer <OPAQUE_TOKEN>
    HTTP Basic inbound đã disable trên business API.

orders-api RestClient -> AS:
    Authorization: Basic <ORDERS_RS_CREDENTIAL>
    Form: token=<OPAQUE_TOKEN>
~~~

`httpBasic().disable()` điều khiển **inbound authentication** của Spring Security, không cấm outbound RestClient gửi Basic khi AS dùng `client_secret_basic`.

### 8.5. Tránh bean/filter chain bị thay thế không chủ đích

Khi tự khai báo `OpaqueTokenIntrospector` hoặc `SecurityFilterChain`, cần kiểm tra **auto-configuration thực tế**. Nếu có nhiều introspector beans, dùng qualifier rõ ràng; nếu có nhiều chains, dùng matchers/order/fallback và test route thực.

**Không suy `authenticated()` tự kiểm tra scope/audience** nếu request có thể được một mechanism khác xác thực.


## 9. Xác minh response theo từng lớp, không chỉ HTTP 200

`RestClient.retrieve()` có thể deserialize được JSON, nhưng JSON đó **chưa tự là quyết định cho phép**. Cần phân biệt tính hợp lệ của **HTTP response**, **token state** và **authorization**.

### 9.1. Bảng kiểm metadata

| Trường | Điều kiện | Sai hoặc thiếu thì sao? |
|---|---|---|
| `active` | Boolean `true` từ AS tin cậy. | `false` → inactive; thiếu/sai kiểu → schema error, không cấp quyền. |
| `aud` | Khớp resource server hiện tại theo contract. | Wrong audience hoặc thiếu bằng chứng → reject. |
| `scope` | Chuỗi scope nếu AS trả, map đúng authority. | Thiếu scope → không tự thêm quyền; route protected thường 403. |
| `exp` | Unix seconds khi có; còn ở tương lai. | Expired → reject; sai kiểu → schema error. |
| `iss` | AS/issuer tin cậy khi contract yêu cầu kiểm tra claim này. | Không lấy issuer tùy tiện từ Client. |
| `client_id` | Client đã được cấp token theo AS. | Không nhầm với RS caller client ID. |
| `sub` | Chủ thể theo grant/profile. | Domain policy phải map đúng identity và tenant. |
| `token_type` | Loại token được API chấp nhận. | Không dùng refresh token/authorization code làm access token. |
| `cnf` | Sender key binding nếu profile dùng. | Kiểm tra mTLS/DPoP proof riêng, không chỉ đọc field. |

**Không phải tất cả field ngoài `active` đều bắt buộc trong RFC 7662.** RS được phép có **hợp đồng chặt hơn** với AS và từ chối khi thiếu field cần cho ranh giới audience/token type/identity của ứng dụng.

### 9.2. Kết quả active:false hợp lệ

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
~~~

Đây **không phải lỗi HTTP**, và cũng không nên retry chỉ vì token inactive. AS có thể trả `active:false` khi token không tồn tại, hết hạn, đã revoke hoặc caller không có quyền biết metadata.

### 9.3. Kết quả active:true nhưng sai audience

~~~json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["payments-api"]
}
~~~

Orders-api **phải từ chối**. Không được kết luận đúng audience chỉ vì scope trùng tên route. Scope là quyền **hành động**, audience là đích **tài nguyên**.

### 9.4. Kết quả active:true nhưng thiếu scope

~~~json
{
  "active": true,
  "aud": ["orders-api"],
  "scope": "orders:read"
}
~~~

Request `POST /api/orders/123/cancel` yêu cầu `orders:cancel` thường bị **403 insufficient_scope**. Không tự suy `orders:read` bao hàm `orders:cancel`; nếu có scope hierarchy, AS–RS phải định nghĩa chính sách tường minh.

### 9.5. Kết quả active:true nhưng khác tenant

~~~text
Token:
    active=true
    aud=orders-api
    scope=orders:read
    sub=user-42
    tenant=tenant-a

Order 123:
    owner=user-99
    tenant=tenant-b

Result: DENY at business authorization.
~~~

`RestClient` và `OpaqueTokenIntrospector` không tự biết owner của order. **Domain service phải kiểm tra subject, tenant và object quyền** độc lập với scope.

### 9.6. Issuer và multi-AS

Một API có thể tin nhiều AS theo hợp đồng, nhưng không được chọn introspection URI bằng một header `X-Issuer` do Client tự gửi hoặc bằng cách decode chuỗi opaque token chưa được xác minh.

Khi dùng multi-AS:

- Registry AS/issuer phải được quản lý server-side.
- Chọn nguồn theo route/tenant context đã được xác thực.
- Mỗi AS có **introspection URI, caller credentials, audience policy và cache namespace** riêng.
- Không dùng principal AS A dưới chính sách AS B.
- Test token của staging AS không được nhận tại production RS.

### 9.7. Token type và sender binding

RFC 7662 có các metadata hỗ trợ token type, nhưng **token_type_hint trong request không bắt buộc AS phải tin lời caller**. RS không được chấp nhận refresh token như API access token vì AS trả một số metadata tương tự.

Nếu token được ràng buộc **DPoP hoặc mTLS**, chính sách RS phải kiểm tra proof/key binding thực sự. RestClient chỉ giúp RS **nhận metadata**, không chứng minh người trình Bearer token giữ khóa DPoP hoặc chứng chỉ mTLS.

## 10. Xử lý status và exception của RestClient

Một sai lầm lớn là gom mọi lỗi thành `BadOpaqueTokenException`, hoặc ngược lại cho qua request để giữ availability.

### 10.1. Ma trận trạng thái

| Phản hồi từ AS hoặc HTTP client | Bằng chứng | Hành vi an toàn |
|---|---|---|
| HTTP 200 + `active:true` đúng schema | AS công nhận token active. | Áp dụng audience/scope/expiry/binding/object policy. |
| HTTP 200 + `active:false` | AS công nhận token inactive đối với caller. | Từ chối, thường 401 invalid_token. |
| HTTP 200, JSON thiếu `active` | Schema không hợp lệ. | Không cấp principal, cảnh báo contract. |
| HTTP 200, `active:"true"` | Sai kiểu Boolean. | Không ép kiểu, không cấp quyền. |
| HTTP 200 trả HTML/login page | Sai endpoint/redirect/schema. | Không cấp quyền, kiểm tra AS URI. |
| HTTP 400/401/403 từ AS | Caller auth, endpoint hoặc request sai. | Không kết luận token inactive; fail closed. |
| HTTP 429/500/503 từ AS | Rate limit/AS outage. | Retry có budget khi phù hợp, không fail open. |
| Connect/read timeout | AS chưa cung cấp kết quả. | Không cấp principal nếu không có cache tin cậy còn hạn. |
| TLS/hostname validation error | Không thể xác minh kênh AS. | Fail closed, không tắt TLS check. |
| Response lớn/bất thường | Có thể do AS bug/compromise. | Giới hạn parse/body size, không đưa claims vào logs. |

### 10.2. `RestClientResponseException` vs kết quả inactive

Một HTTP status lỗi thường dẫn tới exception từ `retrieve()`. Có thể tách để giám sát:

~~~java
try {
    Map<String, Object> body = gateway.call(token);
    // Validate active/audience/scope ở lớp tiếp theo.
} catch (org.springframework.web.client.RestClientResponseException ex) {
    int asStatus = ex.getStatusCode().value();
    // Ghi METRIC theo HTTP status và dependency;
    // không log response body, token hay Basic credential.
    throw new IntrospectionDependencyException(
        "Authorization Server introspection HTTP failure", ex);
} catch (org.springframework.web.client.RestClientException ex) {
    throw new IntrospectionDependencyException(
        "Authorization Server introspection network failure", ex);
}
~~~

**Đây là mẫu thay thế/đi sâu vào `try-catch` ở mục 7, không ghép cả hai khối catch trùng nhau.** Khi chính sách API cần phân biệt status 401 caller và 429/5xx, có thể giữ enum error class nội bộ, nhưng phải tránh gửi response body nhạy cảm cho Client.

### 10.3. HTTP response của Resource Server

Một protected API Bearer-only có thể trả:

**Token inactive hoặc sai audience:**

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
~~~

**Token active đúng audience nhưng thiếu scope:**

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:cancel"
Cache-Control: no-store
~~~

**AS không sẵn sàng:**

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json
Cache-Control: no-store

{"error":"authorization_dependency_unavailable"}
~~~

**503 là ví dụ policy ứng dụng**, không phải quy tắc tự động của Spring Security hoặc RFC 7662. Một custom `RuntimeException` có thể dẫn tới 500 tùy filter/handler. Nếu cần 503, hãy thiết kế **classification + exception translation** phù hợp Spring Security version, với integration tests để bảo đảm fail closed.

### 10.4. Lỗi của RS caller có thể gây refresh storm

Nếu AS vừa rotate secret `orders-rs` mà RS pod còn secret cũ, AS trả HTTP 401 cho introspection dù access token người dùng còn active. Nếu RS chuyển mọi lỗi này thành `invalid_token`, hàng nghìn Client có thể refresh/login lại, làm AS càng quá tải.

Cần:

- Giữ reason class nội bộ **rs_caller_auth_failure**.
- Khôi phục secret/mTLS registration của RS theo change control.
- Không đề xuất Client refresh vô hạn khi nguyên nhân là dependency.
- Duy trì fail closed đến khi có kết quả xác minh mới hoặc cache hợp lệ theo policy.

### 10.5. Không mở quyền vì dependency lỗi

Không bao giờ dùng:

~~~java
// ANTIPATTERN
catch (RestClientException ex) {
    return buildPrincipal("default-admin",
        List.of("SCOPE_orders:read", "SCOPE_orders:write"));
}
~~~

Cách này tạo **fail open**. Một outage ngắn của AS có thể biến thành quyền không hạn chế ở RS.

## 11. Cache introspection: hiệu năng đổi lấy độ mới

Mỗi request tới API có thể kéo theo một POST introspection nếu không cache. **RestClient không tự cache RFC 7662 kết quả**; caching là một quyết định ứng dụng/gateway phải thiết kế riêng.

### 11.1. Positive cache và revocation

Giả sử:

~~~text
10:00:00  RS dùng RestClient introspect token A -> active:true.
10:00:00  Cache positive metadata 30 giây.
10:00:05  AS revoke token A.
10:00:16  RS có thể vẫn dùng metadata positive cache cũ.
10:00:30  Cache hết hạn, RS gọi AS lại -> active:false.
~~~

Trong mô hình đơn giản, độ trễ nhận biết token revoked có thể gần **25 giây** kể từ AS revoke, chưa tính AS replica lag, gateway cache và in-flight requests.

**Không tuyên bố revoke ngay lập tức nếu RS còn positive cache.** Cần đo revocation propagation SLO thực tế từ AS revoke event tới khi RS ngừng chấp nhận token.

### 11.2. TTL bị chặn bởi exp

~~~text
remainingLifetime = max(0, expUnixSeconds - nowUnixSeconds)
positiveCacheTTL = min(approvedMaxTTL, remainingLifetime)
~~~

Nếu AS không trả `exp`, cache vẫn cần TTL hữu hạn được phê duyệt. Không được giữ `active:true` vĩnh viễn hoặc kéo dài sau exp chỉ vì AS outage.

### 11.3. Cache key không lộ raw token

Một cấu trúc khái niệm:

~~~text
namespace:
    trustedIssuerId
    introspectionCallerIdentity
    resourceServerId
    tenantContext
    tokenTypePolicy
    policyVersion

key:
    HMAC_SHA256(cacheKeySecret, encode(namespace, rawOpaqueToken))

value:
    trustedIntrospectionMetadata
    expirationTime
    capturedPolicyVersion
~~~

- **Không dùng raw token** làm key hiển thị trong logs/metrics.
- HMAC secret phải được bảo vệ và rotate theo chính sách.
- Encoding key phải không mơ hồ và tránh cache collision/cross-namespace confusion.
- Một AS có thể trả metadata khác nhau theo **introspection caller**; không chia sẻ kết quả của orders-rs cho payments-rs nếu AS policy khác.
- Dù cache hit, RS vẫn cần kiểm tra **audience/scope/expiry/object policy hiện hành**.

### 11.4. Negative cache

Cache `active:false` có thể giảm token guessing load, nhưng cũng làm một token mới bị từ chối tạm thời nếu AS replica lag. Đặt TTL âm riêng, rất thận trọng theo threat model. **Không cache AS timeout/HTTP 401 caller như `active:false`**, vì đó không phải kết quả token inactive.

### 11.5. Cache metadata khác cache quyền object

Token active với `scope=orders:read` không có nghĩa user còn quyền xem order 123 sau khi tenant membership đổi. Authorization decision cache phải ràng buộc với **subject/client, tenant, object ID, action, policy version và thời hạn**, có invalidation phù hợp.

Không dùng cache token để thay quyền dữ liệu.

## 12. Reliability của RestClient trong đường xác thực

### 12.1. Mô hình chi phí

~~~text
T_API ≈
  T_gateway
  + T_bearer_extraction
  + T_introspection_HTTP_or_cache
  + T_route_authorization
  + T_domain_authorization
  + T_business_database
~~~

Nếu introspection cache miss chiếm 30 ms nhưng nghiệp vụ chỉ 8 ms, bước xác minh có thể chi phối latency. Đây là số minh họa; phải đo AS p50/p95/p99 theo region/service.

### 12.2. Retry có ngân sách

- Không retry `active:false`: đó là kết quả hợp lệ.
- Với HTTP 429/5xx hoặc một số network errors, retry **chỉ khi có overall deadline**, backoff/jitter, giới hạn số lần.
- Giới hạn concurrency, connection pool và request queue tới AS.
- Không retry tới arbitrary URL do Client đưa ra.
- Không ghi raw `token` hoặc Basic header khi retry.
- Có thể dùng single-flight/coalescing cho nhiều requests trùng token/ngữ cảnh để giảm AS load; phải bảo vệ kết quả cache.

### 12.3. Circuit breaker và fail closed

~~~mermaid
flowchart TD
    A["RS cần xác minh opaque token"] --> B{"Có trusted cache còn TTL?"}
    B -->|"Có"| C["Validate audience, scope, exp và domain policy"]
    B -->|"Không"| D{"Circuit breaker có cho phép HTTP?"}
    D -->|"Không"| X["Fail closed: dependency unavailable"]
    D -->|"Có"| E["RestClient POST trusted introspection endpoint"]
    E --> F{"Kết quả tin cậy?"}
    F -->|"active=true"| C
    F -->|"active=false"| I["401 invalid_token"]
    F -->|"timeout/401 caller/5xx/schema sai"| X
    C --> G{"Mọi chính sách đạt?"}
    G -->|"Có"| H["Cho phép business request"]
    G -->|"Không"| J["401/403/404 theo nguyên nhân"]
~~~

**AS lỗi không được kích hoạt permitAll.** Cache còn hạn có thể giảm outage impact theo policy, nhưng cache stale hết TTL không phải chứng cứ mới.

### 12.4. Tránh đồng bộ timeouts quá dài

Tổng thời gian connect + read + retry không nên vượt quá budget của request API. Nếu N requests cùng bị block trong RestClient, thread pool servlet có thể bị chiếm hết. Tại hạ tầng cần giám sát:

- Pending/active HTTP connections tới AS.
- Thread usage của RS.
- Introspection p95/p99.
- Request timeout và circuit breaker state.
- 429/5xx từ AS.
- API 401 vs 403 vs 503 theo reason class.

## 13. Bảo vệ credential và tracing trong custom HTTP client

### 13.1. Thông tin tuyệt đối không nên ghi nguyên văn

- Header `Authorization: Bearer <raw token>` từ Client.
- Header `Authorization: Basic <RS credential>` khi RestClient gọi AS.
- Form body chứa `token=<raw access token>` hoặc caller secret nếu dùng post auth.
- DPoP proof, private_key_jwt assertion, mTLS private keys.
- Response introspection chứa `sub`, `client_id`, audience, scope, tenant, custom PII.
- Raw request/response dumps, exceptions chứa headers/body, retry diagnostics.
- Log labels/cache keys/trace attributes chứa token hoặc secret.

**Opaque token vẫn là Bearer credential có thể bị replay**; không decode được payload không làm nó an toàn để log.

### 13.2. Vì sao HTTP instrumentation cần kiểm soát?

Auto-instrumentation hoặc custom interceptors có thể capture headers/body ngay ở RestClient, **trước khi** collector redaction. Source-level data minimization là ưu tiên; collector allowlist/redaction là lớp bổ sung, không thay bảo vệ tại nguồn.

Ví dụ telemetry an toàn hơn:

~~~json
{
  "event": "oauth2_introspection",
  "dependency": "authorization-server",
  "method": "POST",
  "route": "/oauth2/introspect",
  "outcome": "active",
  "latency_bucket": "10-50ms",
  "resource_server": "orders-api",
  "http_status": 200
}
~~~

Các field này là **custom schema minh họa**. Không dùng raw token, subject/email hay caller secret làm metric label.

### 13.3. Không để HTTP error body lọt vào exception logs

Một `RestClientResponseException` có thể giữ response body và các chi tiết HTTP. Nếu application logging tự serialize **toàn exception object hoặc request dump** và AS trả thông tin nhạy cảm, telemetry có thể bị rò.

Nên log:

~~~text
introspection.outcome = dependency_error
introspection.http_status = 401
introspection.error_class = rs_caller_auth_failure
introspection.latency_bucket = 25-100ms
~~~

Không log raw Basic header, form token, full response body hay Principal attributes. Nếu cần trace ID, dùng correlation ID không chứa credential.

### 13.4. Bảo vệ secrets theo lifecycle

- Secrets từ secret manager, không hardcode trong Java/YAML.
- Tách credential RS introspection giữa production/staging/tenants khi phù hợp.
- Bật TLS/hostname validation và hạn chế quyền egress.
- Audit access của RS caller ở AS; rate limit introspection.
- Xoay credential theo kế hoạch, canary các RS instances/regions.
- Nếu URI bị cấu hình trỏ host không tin cậy: đánh giá **credential exfiltration** và revoke/rotate tùy loại.
- Không đưa raw token/secret vào ticket/chat hoặc test fixtures có thể bị publish.


## 14. Unit/integration test cho RestClient HTTP request

Một custom introspector tự dựng request HTTP cần được kiểm thử **ngoài kiểm thử business authorization**. Mục tiêu là xác minh đúng protocol trước khi nghĩ tới `active`, audience hoặc scope.

### 14.1. Dùng MockRestServiceServer với RestClient.Builder

Trong các phiên bản Spring Framework hỗ trợ `MockRestServiceServer.bindTo(RestClient.Builder)`, có thể intercept HTTP request của RestClient mà không cần AS thật.

~~~java
import java.net.URI;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

import static org.hamcrest.Matchers.containsString;
import static org.hamcrest.Matchers.startsWith;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;

class IntrospectionRestClientRequestTest {

    @Test
    void postsFormAndCallerBasicAuth() {
        RestClient.Builder builder = RestClient.builder();
        MockRestServiceServer server =
            MockRestServiceServer.bindTo(builder).build();
        RestClient http = builder.build();

        URI uri = URI.create(
            "https://auth.example.test/oauth2/introspect");

        server.expect(requestTo(uri))
            .andExpect(method(HttpMethod.POST))
            .andExpect(header(HttpHeaders.AUTHORIZATION,
                startsWith("Basic ")))
            .andExpect(header(HttpHeaders.CONTENT_TYPE,
                containsString("application/x-www-form-urlencoded")))
            .andExpect(content().string(
                containsString("token=abc%2B1%2F2%3D")))
            .andRespond(withSuccess(
                "{\"active\":true,\"scope\":\"orders:read\","
                    + "\"aud\":[\"orders-api\"],"
                    + "\"client_id\":\"client-test\"}",
                MediaType.APPLICATION_JSON));

        IntrospectionHttpGateway gateway =
            new IntrospectionHttpGateway(
                http, uri, "orders-rs-test", "secret-test");

        Map<String, Object> result = gateway.call("abc+1/2=");

        assertEquals(Boolean.TRUE, result.get("active"));
        server.verify();
    }
}
~~~

**Điểm được chứng minh:**

- RestClient dùng **POST** tới đúng URI.
- Header **Content-Type** là form-urlencoded.
- Body chứa token được **form-encode**, đặc biệt token có `+`, `/`, `=`.
- RS gửi Basic Authorization theo caller credentials giả.
- JSON được parse thành metadata có `active` Boolean.

**Giới hạn:** Test này chưa chứng minh HTTPS handshake/certificate validation thật, không chứng minh AS production policy, và không chứng minh end-to-end `SecurityFilterChain`. Nếu version Spring Test khác API, cần dùng cách bind tương thích hoặc một local HTTP stub.

### 14.2. Không in giá trị Basic vào test report

Cách test trên kiểm tra header bắt đầu bằng `Basic ` thay vì in toàn bộ header. Với test auth method chính xác, có thể dùng fake credential và assert theo giá trị đã dựng trong memory, nhưng **đừng log test credential** hoặc serialize request vào CI output.

### 14.3. Các trường hợp phải test cho form

| Token test | Rủi ro | Điều cần assert |
|---|---|---|
| `abc123` | Trường hợp đơn giản. | Form `token=abc123`. |
| `abc+123` | `+` có thể bị giải thành dấu cách nếu encode sai. | AS stub nhận đúng `abc+123`. |
| `abc/123` | Dấu `/` phải được truyền đúng trong field value. | Body được encode/AS giải mã chính xác. |
| `abc=123` | Dấu `=` có thể làm parser tự viết split sai. | AS nhận nguyên token. |
| `abc.def_~-` | Ký tự thường gặp trong Bearer grammar. | Không đổi token. |
| Token chứa `&` khi test gateway thấp hơn (không phải grammar Bearer chuẩn) | Ghép chuỗi có thể tạo field giả. | Converter xử lý encoding; ở filter Bearer thật có thể reject syntax trước. |

**Lưu ý:** Token truyền từ `BearerTokenResolver` phải qua grammar Bearer; các test ngoài grammar có thể áp dụng cho **HTTP gateway riêng** để chứng minh form encoder không ngầm ghép chuỗi nguy hiểm, không có nghĩa Spring Bearer filter phải chấp nhận token như vậy.

### 14.4. Test lỗi HTTP và schema

Test response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
~~~

Kỳ vọng **custom introspector** không trả principal.

Test AS 401:

~~~http
HTTP/1.1 401 Unauthorized
Content-Type: application/json

{"error":"invalid_client"}
~~~

Kỳ vọng **dependency failure**, không chuyển thành token revoked.

Test sai schema:

~~~json
{"active": "true", "aud": ["orders-api"]}
~~~

Kỳ vọng **không cấp quyền** và có telemetry reason class `invalid_introspection_schema`.

## 15. Test logic OpaqueTokenIntrospector không cần network

Dù gateway HTTP hoạt động đúng, chính sách audience/scope/time vẫn có thể sai. Tách unit test **logic validator** bằng gateway test-double trả Map điều khiển được.

### 15.1. Những case tối thiểu

| Input từ gateway test-double | Expected |
|---|---|
| `active=true`, `aud="orders-api"`, scope `orders:read`, `sub=user-test` | Trả principal với `SCOPE_orders:read`. |
| `active=true`, `aud=["orders-api"]` | Qua audience. |
| `active=false` | Không trả principal; inactive token. |
| `active="true"` | Schema error; không ép kiểu. |
| Thiếu `active` | Schema error; không trả principal. |
| `active=true`, `aud=["payments-api"]` | Wrong audience, reject. |
| `aud=["orders-api-staging"]` | Không prefix-match, reject. |
| Thiếu `aud` | Reject theo policy. |
| `aud=42` | Reject malformed audience. |
| `scope="payments:read"` | Không tạo `SCOPE_orders:read`. |
| `scope` là object | Schema error, không suy quyền. |
| `exp` là timestamp quá khứ | Reject expired. |
| `exp` thiếu | Qua kiểm tra exp tùy chọn, nhưng AS active phải đúng; cache có TTL hữu hạn. |
| Thiếu `sub` nhưng `client_id=worker-test` | Principal workload, không tự thành user admin. |
| Thiếu cả `sub` và `client_id` | Reject theo identity contract của demo. |

### 15.2. Inject Clock để kiểm tra thời hạn

Không dùng `Instant.now()` rải rác trong validation. Inject `Clock` cho phép test:

~~~java
Clock fixedClock = Clock.fixed(
    java.time.Instant.parse("2030-01-01T00:00:00Z"),
    java.time.ZoneOffset.UTC);
~~~

Sử dụng timestamp từ chính test clock cho `exp`, `iat` thay vì hardcode một Unix time có thể trở thành quá khứ khi bài học được chạy vào năm sau.

### 15.3. Không giả định kiểm thử validator là HTTP test

Một validator test dùng `Map.of("active", true, ...)` không chứng minh:

- Basic header của RS được gửi đúng.
- Body token được form encode chính xác.
- TLS và redirect policy hoạt động.
- URI trỏ đúng endpoint AS.
- RestClient mapping HTTP 401/5xx thành nhánh lỗi đúng.
- Framework filter chain thực sự dùng custom bean.

Do vậy cần **hai suite riêng**: unit policy và integration HTTP.

## 16. Test toàn bộ Spring Security filter chain với AS stub

Dùng WireMock, MockWebServer hoặc stub AS local, cấu hình `introspection-uri` vào đúng port test bằng property binding. Không dùng AS production hoặc secret production cho thử nghiệm.

### 16.1. Sơ đồ test

~~~mermaid
sequenceDiagram
    autonumber
    participant T as MockMvc/HTTP integration test
    participant RS as Spring Security Resource Server
    participant I as Custom RestClientOpaqueTokenIntrospector
    participant AS as Stub Authorization Server

    T->>RS: GET /api/orders/123 + Bearer testTokenA
    RS->>I: introspect(testTokenA)
    I->>AS: POST /introspect + RS Basic test credential
    AS-->>I: active=true, aud=orders-api, scope=orders:read
    I-->>RS: OAuth2AuthenticatedPrincipal
    RS-->>T: 200 nếu object fixture cho phép

    T->>RS: GET /api/orders/123 + Bearer testTokenB
    RS->>I: introspect(testTokenB)
    I->>AS: POST /introspect
    AS-->>I: active=false
    RS-->>T: 401 invalid_token

    T->>RS: GET /api/orders/123 + Bearer testTokenC
    RS->>I: introspect(testTokenC)
    I->>AS: POST /introspect
    AS-->>I: active=true, aud=payments-api
    RS-->>T: 401/deny wrong audience
~~~

### 16.2. Tại sao MockMvc `opaqueToken()` chưa đủ?

Spring Security Test có helper như:

~~~java
mvc.perform(get("/api/orders/123")
        .with(opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_orders:read"))));
~~~

Helper này thường **chèn Authentication giả** để kiểm tra policy, **không nhất thiết chạy bearer extraction, RestClient POST hay custom validator thực**. Kết quả PASS **không phải bằng chứng introspection URI, caller credential, TLS hoặc audience checking đã đúng**.

Test integration cần gửi HTTP header Bearer thật tới test server/filter chain **không chèn opaqueToken() helper**.

### 16.3. Các assert cần có

1. AS stub thực sự nhận `POST` ở path `/oauth2/introspect`.
2. Content-Type form và field `token` đúng raw value sau decode.
3. Basic caller auth đúng credential test.
4. AS `active:false` được phân biệt với HTTP 401 caller.
5. Audience/scope/exp đúng mới qua authentication/authorization.
6. Route/method match đúng, object fixture có quyền.
7. AS timeout/5xx/malformed JSON **không làm API cho phép request**.
8. Basic/Digest gửi tới business API **không bị introspect** nếu chain Bearer-only.
9. Không có raw token/secret trong logs/traces.
10. Cache chỉ giảm số AS calls khi còn TTL và đúng caller/issuer/policy.

### 16.4. Những rủi ro của AS stub quá đơn giản

Một stub luôn trả `{"active":true}` bất kể token sẽ che mất lỗi validation. Nên map token giả sang những response khác nhau; test cả **wrong audience nhưng scope trùng tên**, AS caller credential sai, token revocation và metadata malformed.

**Không dùng test response `active:true` thiếu audience** để tuyên bố custom validator đã được kiểm thử nếu chính code policy yêu cầu aud.

## 17. So sánh custom RestClient với wrapper của introspector chuẩn

Nếu yêu cầu chỉ là kiểm tra audience của một introspector đã hoạt động, **decorator thường an toàn và ít code hơn**.

### 17.1. Custom RestClient toàn phần

~~~text
Bearer token
    -> custom OpaqueTokenIntrospector
    -> custom RestClient HTTP/form/client auth
    -> deserialize RFC7662 JSON
    -> validate active/aud/exp/scope
    -> principal
~~~

Bạn sở hữu cả HTTP và logic parsing, cần test nhiều đường lỗi.

### 17.2. Delegate introspector chuẩn + policy decorator

~~~text
Bearer token
    -> AudienceCheckingIntrospector
    -> framework provided introspector
       (Nimbus/Spring implementation theo version)
    -> principal được framework xác minh
    -> check expected audience / extra policy
    -> principal
~~~

Ví dụ nguyên tắc:

~~~java
OpaqueTokenIntrospector validatedDelegate = /* framework implementation */;

OpaqueTokenIntrospector withAudience = token -> {
    OAuth2AuthenticatedPrincipal principal =
        validatedDelegate.introspect(token);
    Object aud = principal.getAttribute("aud");

    boolean accepted = "orders-api".equals(aud)
        || (aud instanceof java.util.Collection<?>
            && ((java.util.Collection<?>) aud).contains("orders-api"));

    if (!accepted) {
        throw new BadOpaqueTokenException("Audience mismatch");
    }
    return principal;
};
~~~

Đây là mã minh họa để **chọn chiến lược**; production cần inject expected audience và bảo vệ claim types, issuer, sender constraint, v.v.

### 17.3. Bảng lựa chọn

| Yêu cầu | Hướng nên cân nhắc |
|---|---|
| AS dùng RFC7662 chuẩn, Basic caller auth và chỉ cần route scope | Implementation chuẩn của Spring Security nếu đáp ứng version. |
| Cần enforce audience hoặc custom metadata nhưng HTTP chuẩn | Decorate introspector chuẩn. |
| Cần customized connection pool/TLS/timeout | Xem HTTP customization hooks của introspector chuẩn trước. |
| AS có auth method/header/transport đặc thù | Custom HTTP client/RestClient với tests chặt. |
| Cần phân loại dependency failure và custom metrics | Có thể wrapper hoặc custom client tùy implementation. |
| WebFlux non-blocking | ReactiveOpaqueTokenIntrospector/WebClient, không dùng RestClient blocking. |

**Đừng chọn custom chỉ vì muốn thấy code REST call**. Mục tiêu là bảo đảm giao thức và ranh giới bảo mật với ít điểm lỗi nhất.

## 18. Case study: RestClient gửi Basic sai sau secret rotation

### 18.1. Bối cảnh

- AS: `https://auth.example.test`.
- RS: orders-api nhận Bearer token có `aud=orders-api`.
- RestClient gọi `POST /oauth2/introspect`.
- Caller credential `orders-rs-secret-v1` đang được AS rotate sang v2.
- Một nhóm RS pods dùng credential mới, nhóm còn lại vẫn dùng v1.

### 18.2. Triệu chứng

- Người dùng đã có opaque access token còn active.
- Request đi vào pod mới trả 200 khi scope/object đúng.
- Request đi vào pod cũ bị AS trả **HTTP 401 Unauthorized** khi introspect.
- Client nhận 401/500/503 tùy exception handling của RS; behavior không đồng đều theo pod.

### 18.3. Cách phân loại đúng

~~~text
AS HTTP 401 for introspection caller:
    RS credential is not accepted by AS.

NOT equivalent to:
    {"active": false} for the user's access token.
~~~

Không yêu cầu mọi Client refresh token nếu nguyên nhân là RS credential cũ. Phải:

1. Xác định pods/regions dùng secret v1 vs v2, không in secret value.
2. Kiểm tra AS registration và method Basic/mTLS được yêu cầu.
3. Canary một pod với token test active/inactive.
4. Rollout secret mới theo secret manager và restart/reload strategy đã phê duyệt.
5. Vô hiệu credential cũ theo incident/rotation policy.
6. Theo dõi AS caller 401, API lỗi, introspection p99 và cache freshness.
7. Không cho qua unchecked token để che lỗi.

### 18.4. Bài học từ case study

`RestClient` chỉ làm nhiệm vụ gửi HTTP; **credential lifecycle của RS** phải được thiết kế riêng, và classification lỗi là điều kiện để không gây **Client refresh storm**.


## 19. Case study: lỗi form encoding và nhầm introspection endpoint

### 19.1. Một token có ký tự dấu cộng

Giả sử AS phát hành opaque token test:

~~~text
AbC+12/3=
~~~

Developer tự nối body:

~~~java
// ANTIPATTERN: không form-encode raw token
String body = "token=" + token;
~~~

Theo form encoding, dấu `+` có thể được giải như dấu cách. AS nhận `AbC 12/3=` thay vì token gốc và trả `active:false`, khiến Client tưởng token đã hết hạn.

**Cách sửa:** `MultiValueMap` + `MediaType.APPLICATION_FORM_URLENCODED` và message converter của RestClient, không tự nối chuỗi; test AS stub nhận đúng raw token **sau khi decode form**.

### 19.2. Lỗi nhầm token endpoint

Trong deployment:

~~~text
Đúng:
    https://auth.example.test/oauth2/introspect

Sai:
    https://auth.example.test/oauth2/token
~~~

Nếu `RestClient` gửi form `token=...` tới token endpoint, AS có thể trả 400, 401 hoặc JSON token-grant error. **Không biến kết quả đó thành token inactive** mà cần cảnh báo sai endpoint/config. RFC 7662 không bắt buộc path cố định: phải kiểm tra AS metadata và contract.

### 19.3. Nguy cơ host redirect

Nếu một HTTP client tự follow `307 Temporary Redirect` từ URI đã tin sang domain khác, POST có thể mang raw token và Basic credential sang host không tin cậy. Cấu hình redirect không kiểm soát có thể là **credential exfiltration** dù ban đầu URI AS đúng.

**Cách sửa:** Reject unexpected redirects/cross-host redirects; cập nhật AS URI có review và kiểm thử HTTP client/proxy thực tế.

### 19.4. Sửa đúng không đồng nghĩa bỏ TLS

Để “test nhanh”, một developer có thể disable hostname verification hoặc đổi sang HTTP. Production không được dùng workaround này: **chứng chỉ AS và kết nối TLS là ranh giới bảo vệ raw Bearer token và RS credential**.

Trong test local AS stub có thể dùng HTTP loopback với token/secret giả; điều đó không phải hướng dẫn gửi credential production qua plaintext.

## 20. Ma trận kiểm thử RestClient introspection

Mục tiêu của ma trận là không bỏ sót lỗi ở từng lớp: **cấu hình → HTTP request → transport → AS response → principal/authorization → cache → security telemetry**.

| ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| **R01** | POST đúng introspection URI. | AS stub nhận đúng method/path. |
| **R02** | Gọi URI issuer root thay introspection. | Reject HTML/redirect/schema không hợp lệ. |
| **R03** | Gọi nhầm token endpoint. | Không parse token-grant response thành active. |
| **R04** | Gọi nhầm revocation endpoint. | Không làm token active, cảnh báo sai endpoint. |
| **R05** | URI từ header `X-Introspection-URL` của Client. | Thiết kế từ chối SSRF, không gửi credential. |
| **R06** | HTTPS cert sai hostname. | TLS fail, không bypass validation. |
| **R07** | AS chuyển 302/307 sang host lạ. | Không forward token/Basic credential sang host đó. |
| **R08** | URI chứa userinfo `user:secret@host`. | Reject config, không nhúng secret trong URL. |
| **R09** | URI có query chứa token/secret. | Reject config theo policy, không đưa secrets vào URL. |
| **R10** | Content-Type form-urlencoded đúng. | AS nhận form field `token`. |
| **R11** | Content-Type JSON trong khi AS đòi form. | Test phát hiện protocol mismatch. |
| **R12** | Form có `token=abc+123` được encode đúng. | AS nhận nguyên token `abc+123`. |
| **R13** | Form có token chứa `/`, `=`, `.`. | AS nhận nguyên token sau decode. |
| **R14** | Developer double-encode token. | Test phát hiện AS nhận token khác. |
| **R15** | HTTP client ghép raw `token=...` bằng chuỗi. | Test ký tự đặc biệt FAIL, buộc dùng converter. |
| **R16** | `token_type_hint=access_token`. | AS hiểu hint; không coi hint là validation. |
| **R17** | RS gửi đúng Basic caller auth. | AS stub xác minh credential test. |
| **R18** | RS client secret sai. | AS 401 caller → fail closed, dependency error. |
| **R19** | AS yêu cầu mTLS/private_key_jwt nhưng RS gửi Basic. | Không bỏ auth; sửa phương thức theo AS contract. |
| **R20** | Basic header bị ghi vào HTTP debug log. | Test redaction; không xuất credential. |
| **R21** | Form body token bị ghi vào trace. | Không capture raw token ở SDK/collector/exporter. |
| **R22** | HTTP 200 + `active:true` Boolean. | Tiếp tục audience/scope/expiry policy. |
| **R23** | HTTP 200 + `active:false`. | Token inactive, 401 invalid_token. |
| **R24** | HTTP 200 + `active:"true"`. | Reject malformed schema, không ép kiểu. |
| **R25** | HTTP 200 thiếu `active`. | Reject schema, không cấp principal. |
| **R26** | HTTP 200 + `active:null`. | Reject schema. |
| **R27** | HTTP 204 không body. | Không có metadata tin cậy, fail closed. |
| **R28** | HTTP 200 nhưng HTML/login page. | Không cấp principal; xác định sai endpoint. |
| **R29** | HTTP 200 JSON malformed. | Reject schema, cảnh báo AS contract. |
| **R30** | Response có `aud="orders-api"`. | Qua bước audience exact. |
| **R31** | Response có `aud=["orders-api"]`. | Qua bước audience exact. |
| **R32** | Response có `aud=["payments-api"]`. | Orders-api reject wrong audience. |
| **R33** | Response có `aud="orders-api-staging"`. | Reject, không prefix/substring match. |
| **R34** | Response thiếu `aud` khi policy yêu cầu. | Reject hoặc dùng binding tin cậy tương đương. |
| **R35** | Response có `aud` object/integer. | Reject malformed metadata. |
| **R36** | Response có multi-audience gồm orders-api. | Qua audience chỉ khi AS/policy cho phép, vẫn check scope. |
| **R37** | Response scope `orders:read`. | Map đúng `SCOPE_orders:read`. |
| **R38** | Response scope `payments:read`. | Không tự map thành orders:read. |
| **R39** | Response scope `orders:read:any`. | Không match `orders:read` bằng substring. |
| **R40** | Response scope là object thay String. | Reject schema, không cấp authority. |
| **R41** | Response không có scope. | Principal không có required scope; protected route 403. |
| **R42** | Response exp đã qua. | Không chấp nhận token. |
| **R43** | Response exp là String ngoài contract. | Reject schema hoặc parse theo contract được review, không tùy tiện. |
| **R44** | Response không có exp. | AS active vẫn được xét; cache phải có TTL hữu hạn theo policy. |
| **R45** | AS HTTP 401 caller auth. | Không coi token revoked; fail closed. |
| **R46** | AS HTTP 403 caller không được introspect. | Không cấp principal, alert caller policy. |
| **R47** | AS HTTP 429 rate limit. | Retry có budget nếu phù hợp, không fail open. |
| **R48** | AS HTTP 500/503. | Dependency error, fail closed khi thiếu cache hợp lệ. |
| **R49** | Connect timeout. | Không treo vô hạn, fail closed. |
| **R50** | Read timeout. | Không vượt API deadline, fail closed. |
| **R51** | Circuit breaker open, cache hết hạn. | Không permitAll. |
| **R52** | Cache positive sống quá exp. | Reject sau exp, dù cache hit. |
| **R53** | AS revoke token đang được RS cache. | Đo revoke SLO, chặn sau TTL/invalidation. |
| **R54** | Cache của orders-rs dùng tại payments-rs. | Không có cross-caller/issuer confusion. |
| **R55** | Token đúng aud/scope nhưng object khác tenant. | Domain service từ chối 403/404. |
| **R56** | Token DPoP-bound không có proof. | RS từ chối theo profile, không downgrade. |
| **R57** | Token mTLS-bound với cert sai. | RS từ chối sender binding. |
| **R58** | Filter chain khác chấp nhận HTTP Basic ở route Bearer-only. | Test phát hiện bypass, sửa policy. |
| **R59** | MockMvc `opaqueToken()` pass nhưng RestClient URI sai. | AS-stub HTTP integration test phải phát hiện. |
| **R60** | RS caller secret rotate, một pod còn secret cũ. | Pod fail closed, alert AS 401, rollout secret. |
| **R61** | Trace/metrics dùng raw token làm label. | Bị policy/test ngăn, không high-cardinality secrets. |
| **R62** | RestClient HTTP response quá lớn. | Bị giới hạn/parse thất bại an toàn, không OOM. |
| **R63** | AS active:true nhưng thiếu `sub` và `client_id`. | Demo strict identity policy từ chối. |
| **R64** | AS active:true với token không dành cho access-token API. | Token type policy từ chối, không nhận refresh token. |

### 20.1. Kiểm thử nhận diện lỗi tại ranh giới

Một test `RestClient` chỉ cần assert HTTP request/response; một test `OpaqueTokenIntrospector` cần assert principal/exception; một test `SecurityFilterChain` cần assert HTTP status và authorization.

| Lớp test | Bằng chứng cụ thể |
|---|---|
| HTTP gateway | URI, method POST, content type, Basic caller auth, form encoding, JSON/status. |
| Introspector validation | active Boolean, audience exact, exp, scope mapping, principal. |
| Spring Security filter | Bearer extraction, route authority, 401/403, no Basic bypass. |
| AS stub integration | HTTP thật tới endpoint test và lỗi HTTP timeout/schema. |
| Gateway e2e | No duplicate-header/parser ambiguity, TLS/proxy consistency. |
| Security regression | Fail closed, no raw token logs, caching/revocation boundaries. |

### 20.2. Test với token/secret giả

Không thử bằng production access token hoặc RS secret thật. Với AS stub, token có thể là chuỗi bất kỳ mà stub được cấu hình công nhận, và caller credentials test phải tách khỏi credential production.

Nếu cần test AS staging thật, chỉ dùng **token staging quyền tối thiểu**, lifetime ngắn, được phê duyệt. Không paste token test vào bug report/log; mặc dù là staging, nó vẫn có thể là Bearer credential thực.

## 21. Runbook khi custom RestClient introspection gặp sự cố

### 21.1. Bảng chẩn đoán

| Triệu chứng | Khả năng nguyên nhân | Hướng xử lý |
|---|---|---|
| API 401 hàng loạt ngay sau AS secret rotation. | RS caller Basic secret cũ/sai registration. | Kiểm tra secret version/AS caller auth, canary và rollout. |
| API 500/503 hàng loạt sau deploy. | URI sai, TLS, timeout, custom exception mapping. | Xác nhận endpoint, HTTP status, error class và handler. |
| AS trả HTML/redirect. | Nhầm issuer root/login endpoint. | Dùng introspection URI đúng AS contract. |
| AS nhận token khác raw value. | Form double-encoding, dấu `+` mất dữ liệu. | Test MultiValueMap encoding qua AS stub. |
| AS 200 active:false cho mọi token. | Sai AS/issuer/tenant, token revoked, AS replica lag. | Kiểm tra state/issuer và token issuance, không permitAll. |
| Một region lỗi 401 caller, vùng khác không. | Config drift hoặc secret stale ở pods. | So version và credential distribution, rotate. |
| Token sai audience được chấp nhận. | Thiếu audience validator hoặc cache lẫn caller. | Enforce exact aud, test token cross-resource. |
| 403 dù token đúng. | Scope mapping `SCOPE_` sai, quyền object/tenant, policy mới. | Đối chiếu AS response/route/domain policy. |
| p99 latency tăng. | AS RTT, connection pool, cache miss, retry storm. | Bounded timeouts, pool, SLO/cache TTL. |
| Token revoked vẫn truy cập được. | Stale positive cache/AS replica lag. | Đo propagation SLO, invalidation/TTL. |
| Lộ Basic header/token trong APM. | RestClient interceptor/auto-instrumentation capture. | Chặn capture, đánh giá revoke/rotate, audit bản sao. |
| Client refresh/login liên tục khi AS down. | Dependency errors bị dịch sai thành invalid_token. | Sửa exception classification/response contract. |
| DPoP/mTLS-bound token được dùng không proof. | RS chỉ đọc metadata mà không kiểm tra sender binding. | Triển khai proof validation và regression tests. |

### 21.2. Điều tra và khôi phục 12 bước

1. **Khoanh vùng:** time window, RS pod/region, route, Client versions, rollout vừa diễn ra.
2. **Đọc metrics đã redact:** AS HTTP 401 caller, 429/5xx, timeout, parse schema errors, API 401/403/503.
3. **Kiểm tra URI tin cậy:** endpoint RFC7662, không nhầm issuer root/token/revocation.
4. **Kiểm tra TLS/DNS/egress:** cert/hostname, proxy, redirect policy, mạng tới AS.
5. **Kiểm tra form và caller auth:** method POST, content type, token encoding, RS credentials version, không in secret.
6. **Phân loại AS result:** `active:false` khác HTTP status lỗi/timeout.
7. **Kiểm tra introspector bean:** custom bean thực sự được filter chain sử dụng, không bị default bean thay thế.
8. **Kiểm tra policy:** audience, issuer, scope, exp, token type, sender binding và quyền object.
9. **Kiểm tra cache:** TTL, exp, caller/issuer isolation, revoke propagation.
10. **Giữ fail closed:** không đổi sang permitAll hoặc trả principal giả khi thiếu evidence.
11. **Canary rồi rollout:** test một active token test đúng audience, một inactive và một wrong audience; kiểm tra AS outage path.
12. **Hậu kiểm:** audit config/secrets/trace, regression tests, runbook, incident notes và owner.

### 21.3. Nếu nghi URI bị thay sang host không tin cậy

Đây có thể là **sự cố lộ credential**, không chỉ downtime:

- Chặn đường gửi raw token/Basic caller credential đến host đó.
- Xác định thời gian cấu hình bị thay và những pods đã dùng URI sai.
- Rotate/revoke RS introspection credential có nguy cơ bị lộ.
- Đánh giá access tokens đã gửi tới host lạ, xem còn active không và revoke khi cần.
- Kiểm tra proxy, RestClient logs, tracing exporters, APM, queue, backups và API replay.
- Không dán raw token/secret vào ticket hoặc alert; dùng correlation ID có quyền.
- Khôi phục AS URI từ registry đã phê duyệt và test canary trước rollout.

### 21.4. Tránh “sửa sự cố” làm giảm mức bảo mật

Không:

- Disable TLS certificate verification.
- Chuyển AS call sang `http://` plaintext.
- Tăng timeout vô hạn hoặc retry đến khi AS sống lại.
- Bỏ audience validator để giảm 401.
- Biến timeout thành `active:true` hoặc sinh principal mặc định.
- Cho phép API Basic auth chỉ để tránh HTTP 401 Bearer.
- Log raw token/AS Basic header để debug nhanh.

Mỗi workaround có thể biến lỗi availability thành **token theft, authentication confusion hoặc privilege escalation**.


## 22. Checklist thiết kế và triển khai RestClient introspector

### 22.1. Chọn đúng abstraction và phiên bản

- [ ] Đã xác nhận **Spring Framework 6.1+** hoặc phiên bản có `RestClient`.
- [ ] Spring Security/Boot dependencies được quản lý nhất quán bằng BOM/parent.
- [ ] Dự án dùng **Servlet/MVC** nếu chọn blocking `OpaqueTokenIntrospector`; WebFlux có reactive implementation riêng.
- [ ] Đã đánh giá introspector chuẩn có đáp ứng được yêu cầu trước khi tự viết HTTP/parsing.
- [ ] Custom bean được Spring Security filter chain thực sự sử dụng.
- [ ] Không có hai `SecurityFilterChain` trùng matcher và cấu hình authentication mâu thuẫn.
- [ ] Không copy constructor/HTTP builder của version khác rồi bỏ qua deprecation/security patches.
- [ ] Ví dụ code được biên dịch và kiểm thử với **dependency thật** trước khi dùng production.

### 22.2. HTTP contract RFC 7662

- [ ] Introspection URI là endpoint AS được phê duyệt; không phải issuer root/token/JWKS/revoke endpoint.
- [ ] URI đến từ server config/trusted registry, **không** từ Client header/query/token string.
- [ ] Chỉ sử dụng **HTTPS** với TLS certificate và hostname verification.
- [ ] Cross-host redirect có credential bị chặn hoặc được xử lý theo chính sách tin cậy.
- [ ] HTTP method **POST**, không đưa raw token lên URL query.
- [ ] Content-Type `application/x-www-form-urlencoded`.
- [ ] Form có field **`token`** đúng giá trị opaque access token.
- [ ] `token_type_hint` tùy chọn, không dùng thay token type validation.
- [ ] Form converter xử lý `+`, `/`, `=`, `&` và ký tự đặc biệt theo đúng ngữ cảnh.
- [ ] Không double encode raw token hoặc lowercase token.
- [ ] AS caller authentication đúng registration: Basic/mTLS/private_key_jwt/... .
- [ ] RS caller credential riêng, không trộn Client secret hoặc refresh token.
- [ ] `Accept: application/json`, kiểm soát schema và response body size.

### 22.3. Security validation

- [ ] `active` là Boolean true, không ép `"true"`.
- [ ] HTTP 200 `active:false` → token inactive, không tự retry.
- [ ] HTTP 401 caller, 429/5xx/timeout → **unverifiable**, không suy token inactive.
- [ ] Audience exact-match với RS hiện tại; thiếu audience khi contract bắt buộc → reject.
- [ ] Issuer/AS source tin cậy được ràng buộc với endpoint/tenant.
- [ ] Scope được map thành `SCOPE_` exact authority, không substring.
- [ ] Expiration/nbf/token type theo contract, cache không vượt exp.
- [ ] Sender-constrained DPoP/mTLS token có proof validation thật.
- [ ] User vs workload principal được nhận diện đúng.
- [ ] Service layer kiểm tra quyền subject, tenant, object và action.
- [ ] Không sinh principal mặc định khi AS lỗi; **fail closed**.
- [ ] Không biến nhánh lỗi schema hoặc timeout thành `active:true`.

### 22.4. Reliability, caching và vận hành

- [ ] Connect/read/pool acquisition/request deadlines hữu hạn.
- [ ] Connection pool/concurrency limits phù hợp tải RS và AS.
- [ ] Retry có backoff/jitter và số lần/overall deadline bị giới hạn.
- [ ] Circuit breaker không mở quyền khi AS unavailable.
- [ ] Cache nếu có là quyết định riêng, TTL hữu hạn và bị giới hạn bởi exp.
- [ ] Cache key không chứa raw token ở dạng có thể log, dùng HMAC nếu phù hợp.
- [ ] Cache tách issuer, RS caller, tenant, token type và policy context.
- [ ] Đã đo **revocation propagation SLO** end-to-end.
- [ ] Có metrics tách active/inactive/unverifiable, AS caller errors, wrong audience.
- [ ] APM/log/exception không có Bearer token, Basic credential, introspection body.
- [ ] Có quy trình rotate/revoke RS credentials, canary và audit.
- [ ] URI config drift giữa pods/regions được phát hiện.
- [ ] AS HA/failover chỉ dùng endpoints tin cậy, không arbitrary URL.

### 22.5. Kiểm thử

- [ ] Test `RestClient` POST/path/header/form bằng MockRestServiceServer hoặc HTTP stub.
- [ ] Test form `+`, `/`, `=` không làm đổi raw token.
- [ ] Test AS HTTP 401 caller, 429, 5xx, timeout, TLS errors.
- [ ] Test AS 200 active:true/false, malformed JSON/missing active/sai kiểu.
- [ ] Unit test audience String/List/none/wrong/malformed và scope mapping.
- [ ] Test exp đã qua, exp thiếu, clock fixed để tránh flaky.
- [ ] MockMvc test route scope và Basic/session bypass.
- [ ] Integration test Bearer header → custom bean → RestClient → AS stub → route.
- [ ] Test token đúng scope nhưng khác tenant/object bị từ chối.
- [ ] Test cache TTL/revocation và AS outage fail closed.
- [ ] Test DPoP/mTLS proof nếu được dùng.
- [ ] Test log/trace redaction, không dùng production credentials trong tests.
- [ ] Regression test khi nâng Spring Boot/Framework/Security versions.

## 23. Những nhầm lẫn phổ biến

| Nhầm lẫn | Hiểu đúng |
|---|---|
| “RestClient là OpaqueTokenIntrospector.” | RestClient chỉ là HTTP client; introspector còn phải xác minh token và tạo principal. |
| “RestClient mới hơn nên tự có cache và retry an toàn.” | Timeout/retry/cache phải được cấu hình và kiểm thử riêng. |
| “HTTP 200 từ introspection nghĩa token active.” | `active` là Boolean trong body và có thể false. |
| “`active:"true"` cũng như Boolean true.” | Sai schema RFC 7662; không ép kiểu để cấp quyền. |
| “AS HTTP 401 chứng minh token Client đã revoke.” | Có thể RS caller secret sai, không có kết luận token state. |
| “Basic trên outbound AS call nghĩa business API cũng phải bật Basic.” | Hai hop khác nhau: Client→RS Bearer, RS→AS Basic caller auth. |
| “AS introspection tự cho phép mọi API tin cùng issuer.” | Mỗi RS phải xét audience và scope riêng. |
| “Scope orders:read chứng minh token dành cho orders-api.” | Scope và audience là hai ràng buộc độc lập. |
| “Thiếu aud thì hiểu token dùng cho mọi API.” | Thiếu bằng chứng audience phải reject hoặc dùng binding tin cậy tương đương. |
| “Có SCOPE_orders:read thì đọc được mọi đơn.” | Domain authorization cần kiểm tra object/tenant. |
| “JWT và opaque có hai HTTP schemes khác nhau.” | Cả hai có thể dùng Bearer; cách xác minh khác nhau. |
| “JWT trông có ba dấu chấm nên không cần introspect.” | Hợp đồng AS–RS chọn mode, không dựa hình dạng chuỗi. |
| “Form body có thể ghép chuỗi `token=` + rawToken.” | Phải form-encode; ký tự `+`, `&`, `=` có thể làm đổi token. |
| “URL query an toàn vì HTTPS.” | Query dễ rò ở proxies, logs, referrers và monitoring. |
| “Dùng RestClient mà bỏ TLS để sửa handshake.” | Mất bảo vệ credential; cần sửa trust store/certificate. |
| “Theo redirect sang host bất kỳ vẫn an toàn.” | Có nguy cơ gửi token và Basic RS credential sang host attacker. |
| “Exception body của AS vô hại để log.” | Có thể chứa credential/metadata; phải sanitize. |
| “Khi AS timeout, trả principal có quyền read để giữ uptime.” | Fail open gây bypass; cần trusted cache còn hạn hoặc fail closed. |
| “Cache active dùng được mãi khi AS down.” | Cache TTL/exp hữu hạn, revoke SLO không cho stale vô hạn. |
| “Cache metadata theo raw token là đủ cho mọi RS.” | Cần caller/issuer/tenant/policy isolation, không lộ token trong key. |
| “Negative cache HTTP 401/timeout như active:false.” | HTTP errors không phải response RFC 7662 xác nhận token inactive. |
| “DPoP/mTLS chỉ cần đọc `cnf` trong JSON.” | RS phải thực sự kiểm tra sender proof/key binding. |
| “`MockMvc opaqueToken()` test đã chạy RestClient.” | Helper có thể inject Authentication mà không gọi HTTP. |
| “Test gateway HTTP đơn lẻ chứng minh SecurityFilterChain đúng.” | Cần integration test filter+AS stub và object rights. |
| “Spring Boot sẽ tự dùng custom bean dù có nhiều introspectors.” | Phải kiểm tra bean wiring, qualifiers, chain selectors. |
| “Lỗi token và lỗi AS có thể trả cùng message nội bộ.” | Cần error classes khác nhau để tránh Client refresh storm. |
| “Đổi RS caller secret tự revoke mọi access token.” | Credential introspection của RS và token lifecycle là hai trạng thái khác nhau. |
| “Chỉ cần API 200 tăng là resilience tốt.” | Nếu tăng do permitAll khi AS outage thì đó là lỗ hổng. |

## 24. Câu hỏi tự kiểm tra

1. Vì sao opaque access token không thể được RS coi là hợp lệ chỉ bằng kiểm tra chuỗi không rỗng?
2. `RestClient` và `OpaqueTokenIntrospector` khác nhau ở vai trò nào?
3. RestClient xuất hiện từ dòng Spring Framework nào và phù hợp Servlet hay WebFlux hơn?
4. Khi nào nên dùng introspector framework chuẩn thay vì tự viết RestClient?
5. Introspection request theo RFC 7662 cần method và Content-Type nào?
6. Vì sao `token` là form field bắt buộc còn `token_type_hint` chỉ là gợi ý?
7. Nếu token chứa dấu `+`, tại sao ghép form bằng chuỗi dễ sai?
8. `LinkedMultiValueMap` và form message converter giúp ngăn lỗi nào?
9. Tại sao không double encode token trước khi đưa vào MultiValueMap?
10. Basic caller credential gửi RS→AS khác Bearer Client→RS thế nào?
11. Vì sao `httpBasic().disable()` trên inbound API không ngăn RestClient outbound dùng Basic?
12. Với AS yêu cầu mTLS/private_key_jwt, có thể chỉ dùng `setBasicAuth` không?
13. Tại sao URI introspection phải đến từ config tin cậy thay vì `X-Introspection-URL`?
14. HTTPS có tự làm một URI trỏ host attacker trở nên đáng tin không?
15. Vì sao cross-host redirect đặc biệt nguy hiểm với POST introspection?
16. Những timeout/connection-pool limits nào cần được kiểm soát khi AS chậm?
17. Vì sao HTTP 200 chưa đủ xác minh token active?
18. Khi `active=false`, có nên retry chỉ vì token inactive không?
19. Khi `active="true"` dạng chuỗi, introspector nên xử lý thế nào?
20. AS trả HTTP 401 do RS credential hết hạn: có kết luận token user bị revoked được không?
21. Vì sao `BadOpaqueTokenException` nên được phân biệt với dependency exception?
22. Một custom RuntimeException từ introspector có tự thành HTTP 503 trong mọi Spring version không?
23. Vì sao `aud=payments-api` và `scope=orders:read` vẫn phải bị orders-api từ chối?
24. Phân biệt scope, audience, issuer, subject và quyền trên object.
25. Nếu thiếu `aud`, RS có thể dùng bằng chứng tài nguyên đáng tin nào khác?
26. Tại sao `scope.contains("read")` là một lỗi authorization nguy hiểm?
27. `SCOPE_orders:read` và `ROLE_ADMIN` khác nhau thế nào?
28. Vì sao principal được tạo từ `client_id` không tự có quyền của user?
29. Khi AS không trả `exp`, positive cache cần tuân chính sách gì?
30. AS revoke token 5 giây sau khi RS cache active 30 giây, rủi ro lag còn bao lâu trong ví dụ đơn giản?
31. Vì sao cache namespace phải chứa issuer/RS caller/tenant/policy?
32. Cách nào tránh raw token xuất hiện trong cache key hoặc metric label?
33. Vì sao một cached principal không bảo đảm token vẫn còn active mãi mãi?
34. DPoP/mTLS-bound token cần kiểm tra proof gì ngoài introspection `active:true`?
35. `MockRestServiceServer.bindTo(RestClient.Builder)` chứng minh được những điều nào?
36. Vì sao test form encoder cần token có `+`, `/`, `=`?
37. Vì sao MockMvc `opaqueToken()` không đủ test URI và Basic caller authentication?
38. Hãy thiết kế AS stub với ba token: active đúng audience, inactive và active sai audience.
39. Khi AS trả HTTP 429/5xx, retry cần có giới hạn nào để tránh overload?
40. Khi circuit breaker mở, vì sao không được cho request qua nếu cache đã hết TTL?
41. Một API có nhiều AS/tenant phải chọn introspection URI như thế nào để tránh SSRF?
42. Nếu URI bị thay sang host lạ trong production, các loại credential và bản sao nào phải đánh giá?
43. Khi rotate RS introspection credential, cần theo dõi error classes và pod versions gì?
44. Vì sao không nên log toàn bộ `principal.getAttributes()` sau introspection?
45. Nếu custom introspector được đăng ký nhưng filter chain dùng default bean, test nào sẽ phát hiện?
46. Vì sao cần test cả route scope và business object permission?
47. Trong một hệ thống có Basic inbound bật, sai lầm nào khiến API yêu cầu Bearer trở nên truy cập được?
48. Hãy viết checklist tối thiểu để triển khai RestClient introspection mới mà không làm lộ token và không fail open.

**Ghi nhớ:** Trong một **custom OpaqueTokenIntrospector**, **Spring RestClient** chịu trách nhiệm gọi **RFC 7662 introspection endpoint** theo HTTP **POST form-urlencoded** với raw opaque token và **credential riêng của RS caller**. `RestClient` **không tự kết luận token hợp lệ**: ứng dụng phải kiểm tra **`active` Boolean**, audience, scope, expiry, token type và quyền object/tenant, cùng sender proof khi profile yêu cầu. **AS trả `active:false` khác AS timeout/HTTP 401 caller/5xx**; khi không có kết quả tin cậy hoặc cache còn hạn, phải **fail closed**. Cấu hình URI, TLS, timeout, retry, cache/revocation SLO và telemetry redaction là những phần không thể bỏ qua. Kiểm thử đủ **HTTP gateway → custom introspector → Spring filter chain → AS stub** trước khi dùng production.

## Tài liệu tham khảo

- [Spring Framework Reference — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html)
- [Spring Framework API — RestClient](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/client/RestClient.html)
- [Spring Framework Reference — MockRestServiceServer](https://docs.spring.io/spring-framework/reference/testing/spring-mvc-test-client.html)
- [Spring Security Reference — OAuth 2.0 Resource Server, Opaque Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [Spring Security Reference — Bearer Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html)
- [Spring Security Reference — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html)
- [Spring Security Reference — Testing OAuth 2.0 Resource Servers](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html)
- [Spring Boot Reference — Security / OAuth 2.0 Resource Server](https://docs.spring.io/spring-boot/reference/web/spring-security.html)
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414)
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
