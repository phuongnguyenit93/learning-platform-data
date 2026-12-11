# Tích hợp API có OAuth 2.0 và phối hợp làm mới token

## 1. Đề bài tổng hợp: một API đối tác, năm mươi yêu cầu đồng thời và một token sắp hết hạn

Một dịch vụ Java xử lý đơn hàng cần lấy trạng thái hóa đơn từ API đối tác. Đối tác dùng **OAuth 2.0 Bearer access token**, có token endpoint và resource API riêng. Khi lưu lượng tăng, 50 yêu cầu cùng phát hiện token sắp hết hạn; nếu mỗi request tự xin token, máy chủ cấp quyền bị gọi 50 lần, ứng dụng có thể gặp HTTP 429, timeout hoặc sự cố lan truyền.

Đội tích hợp cần hiện thực một **HTTP client tin cậy** có khả năng:

- Xin access token bằng grant thích hợp, gắn `Authorization: Bearer ...` **chỉ cho origin được phép**.
- Sử dụng lại access token khi còn hợp lệ; tính thời gian hết hạn và khoảng đệm trước expiry.
- Phối hợp để những request cùng lúc **không đồng loạt làm mới** (single-flight/token refresh coordination).
- Xử lý resource server trả HTTP 401 với Bearer `invalid_token` một cách có giới hạn; không lặp vô tận.
- Phân biệt 403 `insufficient_scope`, token endpoint `invalid_client`/`invalid_grant`, HTTP 429/503 và lỗi mạng trước response.
- Quản lý timeout, retry, connection pool và cancellation theo operation deadline.
- Viết tests chạy trên local stub, xác nhận **token request count** và **API request count**, không cần token thật.
- Không để lộ `client_secret`, access token, refresh token hoặc thông tin người dùng qua logs, metrics, redirect hoặc URL.

Bài thuộc chương **Bài tập tổng hợp**, module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**: thiết kế HTTP client đáng tin cho ứng dụng tích hợp từ URI, method, header và response đến OAuth, timeout, retry, pooling, quan sát và kiểm thử mạng bất thường. Chủ đề trực tiếp là **Tích hợp API có OAuth 2.0 và phối hợp làm mới token**.

### Mục tiêu hoàn thành

Người học phải giao nộp **một adapter tích hợp, bộ kiểm thử kiểm soát được race condition và tài liệu vận hành**. Có hai mức:

- **Bắt buộc — machine-to-machine:** `client_credentials` trên Java 17 / Spring RestClient hoặc WebClient, token acquisition/caching, đồng bộ trong một JVM, 401 handling và test tối thiểu.
- **Nâng cao — user-delegated:** `authorization_code` + PKCE, `refresh_token` rotation, nhiều pods, optimistic concurrency/compare-and-swap, xử lý `invalid_grant` và token revocation.

Hai mức **không được trộn thành một grant tự chế**. Trong OAuth 2.0, `client_credentials` thường **không được cấp refresh token** và renew access token bằng cách thực hiện **client_credentials token request mới**. Ngược lại, grant có user consent có thể dùng `refresh_token` nếu authorization server thực sự phát, theo contract và RFC 9700.

### Phạm vi kỹ thuật

Java 17, Spring Boot 3.x / Spring Security OAuth2 Client 6.x (một số `RestClient` interceptor APIs bắt đầu từ Spring Security 6.4), JDK `java.net.http.HttpClient`, Spring RestClient/WebClient, JUnit 5, MockWebServer hoặc WireMock. Mọi ví dụ `*.example.invalid` là tên tài liệu **không thể truy cập**; local tests dùng loopback và fake credentials. Mọi phiên bản và API có điều kiện được chỉ rõ.

## 2. Nhận diện năm vai trò: đừng gửi client secret vào resource server

```mermaid
sequenceDiagram
    participant App as Order Integration (OAuth Client)
    participant AS as Authorization Server /token
    participant RS as Resource Server /v1/invoices
    App->>AS: POST grant_type=client_credentials, client authentication
    AS-->>App: 200 access_token, token_type=Bearer, expires_in
    App->>App: Cache with expiry/skew and single-flight gate
    App->>RS: GET /v1/invoices/42 + Authorization: Bearer access_token
    RS-->>App: 200 JSON invoice
    Note over App,RS: Many resource requests reuse same valid token
```

| Vai trò | Trách nhiệm | Không nên nhận |
|---|---|---|
| **Client** | Xin/lưu access token theo quyền và cấp token đúng request | Untrusted callback/URI có thể lấy secret |
| **Authorization server** | Xác thực client, cấp/renew/thu hồi tokens | Không phải nơi xử lý nghiệp vụ invoice |
| **Resource server** | Xác minh token và scopes/audience, phục vụ invoice API | Không cần `client_secret` hoặc `refresh_token` |
| **Resource owner** | Người dùng/chủ dữ liệu khi grant có ủy quyền | Không hiện diện trực tiếp trong `client_credentials` |
| **OAuth client registration** | `client_id`, grant type, token URI, scopes, auth method | Không nên có wildcard audience/host |

**Access token** là credential để gọi API; **client_secret** là credential để xác thực confidential client tại token endpoint; **refresh_token** (nếu có) là credential rất nhạy cảm để xin access token mới. Không chuyển refresh token sang API resource server và không đặt cả ba vào query string. Với bearer tokens, kẻ có token thường có thể sử dụng như người sở hữu trừ khi có sender constraints như mTLS/DPoP.

## 3. Phân biệt renew trong client_credentials và refresh_token grant

| Trường hợp | Cách lấy token lúc đầu | Khi access token hết hạn | Nguy cơ concurrency chủ đạo |
|---|---|---|---|
| `client_credentials` | POST `grant_type=client_credentials` | **Gửi client_credentials lần nữa**, theo server contract | Thundering herd đến token endpoint |
| `authorization_code` | User login/consent + authorization code exchange | POST `grant_type=refresh_token` nếu refresh token hợp lệ | Refresh-token rotation race/`invalid_grant` |
| `authorization_code` không được cấp refresh token | Authorization code exchange | Thực hiện lại flow ủy quyền hợp lệ | Không thể “tự tạo” refresh token |
| Token bị thu hồi trước expiry | Grant phụ thuộc session | Reauthorize phù hợp policy | 401 invalidation/race |
| Public client | Auth code + PKCE, không chứa secret cố định | Refresh rotation/sender constraints nếu có | Token theft/replay protection |

Theo **RFC 6749 `4.4.3`**, với client credentials, authorization server **SHOULD NOT** include a refresh token. Nếu sản phẩm IdP có extension riêng, không suy điều đó là chuẩn chung; document riêng. Theo **RFC 9700 (2025)**, refresh tokens cho public clients phải sender-constrained hoặc dùng rotation. Đối với refresh token rotation, việc phát lại token cũ có thể dẫn đến vô hiệu hóa cả token family, khiến user phải đăng nhập lại.

### 3.1. Không gọi mọi token renewal là refresh grant

Trong vận hành có thể dùng từ “refresh token” với nghĩa chung *lấy token mới*, nhưng code/metrics phải phân biệt:
- `oauth.token.acquire{grant=client_credentials}` là acquisition/reacquisition.
- `oauth.token.refresh{grant=refresh_token}` là refresh thật, có old/new refresh token.
- `oauth.token.reauthorize{grant=authorization_code}` cần user authorization.
- `oauth.token.rejected{reason=invalid_grant}` là failure của token endpoint, không phải HTTP 401 từ API resource server.

## 4. Hợp đồng giả lập của phòng thực hành

Dùng hai origins khác nhau để kiểm không lộ credential:

| Endpoint | Method | Request | Thành công | Lỗi đáng test |
|---|---|---|---|---|
| `https://auth.example.invalid/oauth2/token` | POST | form-urlencoded `grant_type=client_credentials`, client authentication | 200 token JSON | 400 `invalid_scope`, 401 `invalid_client`, 429, 503 |
| `https://api.partner.example.invalid/v1/invoices/{id}` | GET | `Authorization: Bearer {access_token}` | 200 JSON | 401 `invalid_token`, 403 `insufficient_scope`, 429, 503 |
| `https://api.partner.example.invalid/v1/invoices` | POST | JSON invoice, same Authorization | 201 result | 409/idempotency, timeout/unknown outcome |

### 4.1. Token response mẫu

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "FAKE_TOKEN_A_NOT_FOR_PRODUCTION",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "invoice.read invoice.write"
}
```

Chuỗi token ở đây **chỉ là dữ liệu giả cho local stub**, không sử dụng như mật khẩu thật. Token response **không có `refresh_token`** trong lab `client_credentials`. `expires_in` đo bằng giây theo RFC 6749, và thời gian expiry được tính từ mốc token được phát/nhận có tính đến clock skew/network delay, không lấy JWT `exp` bằng cách decode mà không xác thực để thay authorization server contract.

### 4.2. API success và Bearer error

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":"42","status":"PAID","currency":"VND"}
```

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Cache-Control: no-store
```

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="invoice.read"
```

**Không** coi một `403` là lệnh “làm mới token cho đến khi được cấp scope khác”. Scope/role/audience do authorization contract quyết định, không được tự nâng quyền. Token endpoint `invalid_client` hoặc `invalid_grant` thường cần sửa credentials/reauthorize, không retry vô hạn.

## 5. Đầu ra và tiêu chí chấm bài

Người học phải có:

1. **Sơ đồ sequence**: acquisition → cached reuse → renew → concurrent callers → 401/retry once.
2. **Cấu hình an toàn**: registration, token endpoint, resource base URL, scopes, timeouts; secret qua secret manager/environment.
3. **Token cache/coordinator**: expiry/skew, per-key isolation, single-flight, controlled failure recovery.
4. **Adapter API**: chỉ gọi approved HTTPS origin, typed request/response, bearer per request, xử lý 401/403/429/5xx đúng.
5. **Test suite**: ít nhất happy-path, cache reuse, pre-expiry renew, 50 concurrent requests one token fetch, 401 race, 403 no refresh, token endpoint failures/timeouts, cancellation và no secret leakage.
6. **Evidence**: token endpoint request count, resource endpoint request count, business final outcome, latency/attempt metrics.
7. **Runbook và README lab**: cách khởi tạo stub, thiết lập clocks, sửa lỗi, rollback, production hardening.

Chấp nhận **Spring-managed token cache** hoặc **custom token provider học tập**, nhưng không vô tình vừa bật OAuth interceptor của Spring vừa tự gắn bearer bằng một interceptor khác, dẫn tới hai owners làm mới token. Trong lab, người học chọn **một owner cho authorization** và giải thích phạm vi đồng bộ của nó.

## 6. Sơ đồ tổ chức mã của bài tập

Cấu trúc **gợi ý** dưới đây là mô hình cho người học tự lập project, **không phải file worker được phép tạo ở lượt này**:

```text
partner-integration-lab/
  build.gradle (or pom.xml)
  src/main/java/example/integration/
    OAuthClientConfig.java
    InvoiceGateway.java
    TokenCoordinator.java          # optional: custom approach
    TokenEndpointClient.java       # optional: custom approach
    TokenCacheKey.java
    RetryAndErrorPolicy.java
    OperationMetrics.java
  src/test/java/example/integration/
    TokenCoordinatorTest.java
    InvoiceGatewayIntegrationTest.java
    TokenRotationRaceTest.java
    OAuthFailureMatrixTest.java
  src/test/resources/
    application-test.yml
```

Hai tracks:
- **Track A (ưu tiên sản xuất):** Spring Security `OAuth2AuthorizedClientManager` + `RestClient` OAuth2 interceptor. Quản lý lưu authorized client bằng service/repository do framework hỗ trợ.
- **Track B (hiểu concurrency):** tự hiện thực một in-memory **single-flight token source**, dùng local token stub và JDK HttpClient để thấy rõ race/invalidation. Chỉ đưa custom token cache lên production sau security review, lifecycle/distributed-consistency review và chứng minh cần thiết.

## 7. Bài kiểm trước khi code: xác định trust boundary và đúng grant

Điền các giá trị trước khi triển khai:

| Câu hỏi | Đáp án tham chiếu |
|---|---|
| Ai là resource owner? | Không có người dùng cá nhân trong Track A `client_credentials` |
| Ai giữ `client_secret`? | Server-side integration service/secret manager |
| Token URI? | Fixed HTTPS authorization server origin |
| Resource URI? | Fixed HTTPS partner API origin |
| Token grant? | `client_credentials` |
| Token authentication? | `client_secret_basic` hoặc approved private_key_jwt/mTLS |
| Token lifetime? | `expires_in` response, có clock skew/safety window |
| Token key? | Registration/client identity + principal/subject, scopes, audience/resource, tenant nếu khác |
| Retry authorization? | One owner, bounded timeouts and budget |
| HTTP POST có side effect? | Có, dùng idempotency theo server contract |
| Cross-origin redirect? | Disabled/allowlisted per hop, không forward bearer |
| Multiple replicas? | Single-flight per JVM không đủ; distributed policy riêng |

Một client có OAuth token đúng không có nghĩa được phép gọi **mọi URL HTTPS**. Token có scopes/audience/tenant cụ thể; nếu caller được truyền arbitrary absolute URI, một RestClient/WebClient có thể gửi bearer sang origin không được phép. Chặn ở gateway API và network egress, không coi `baseUrl` là security boundary.

## 8. Luồng OAuth2 bằng HTTP: form body, không gửi client secret trong URL

### 8.1. Client credentials token request

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.invalid
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-id-and-secret-encoded>

grant_type=client_credentials&scope=invoice.read
```

Dòng `Authorization: Basic <...>` chỉ thể hiện **placeholder**, không chứa secret. Đối với confidential client, `client_secret_basic` xác thực client ở token endpoint; `client_secret_post` có thể được một provider cho phép nhưng thường cần đánh giá kỹ. Không gửi `client_id`/`client_secret` trong query string. Nếu dùng `private_key_jwt`/mTLS theo contract, request client authentication có hình thức khác.

### 8.2. Gọi resource

```http
GET /v1/invoices/42 HTTP/1.1
Host: api.partner.example.invalid
Accept: application/json
Authorization: Bearer <access-token>
```

Không gắn bearer vào:
- HTTP URL query, redirect location hay referrer.
- Token endpoint request (nơi dùng client authentication và `refresh_token` nếu applicable).
- Log `curl -v` công khai, exception message, tracing URL.
- Other host, even if returned by a 302 Location, unless explicitly authorized for that token/audience.

### 8.3. 401 invalid_token không tương đương 403 insufficient_scope

| Phản hồi | Điều client nên làm | Điều không nên làm |
|---|---|---|
| 401 Bearer `invalid_token` | Invalidate **đúng generation** nếu hợp lệ, acquire token mới và tối đa 1 retry cho request eligible | Retry vô hạn, clear token mới vì 401 cũ |
| 401 không có Bearer challenge | Phân loại theo resource server contract, không tự coi luôn là expired | Refresh mù khi endpoint/proxy trả HTML login |
| 403 `insufficient_scope` | Báo thiếu scope/quyền, sửa registration/authorization | Tự nâng scope hoặc refresh liên tục |
| 429 `Retry-After` | Bounded backoff within operation deadline | Gửi 50 token requests cùng lúc |
| 503/token endpoint outage | Phân loại transient, budget/circuit/bulkhead | Cache lỗi vĩnh viễn hoặc retry storm |
| 400 `invalid_scope` | Config/registration error, fail-fast | Retry cùng payload |
| 401 token endpoint `invalid_client` | Credential/client auth error, alert và rotate đúng quy trình | Log secret / retry vô hạn |
| 400 `invalid_grant` refresh | Kiểm rotation race/token reuse; reauthorize khi cần | Xóa refresh token mới do request cũ thất bại |

### 8.4. HTTP status luôn cần origin

Một HTTP 401 từ **authorization server** là client authentication failure; một HTTP 401 từ **resource server** có thể yêu cầu xét bearer challenge; một HTTP 401 từ **proxy/SSO gateway** có thể là cấu hình khác. Tách `origin=token_endpoint|resource_api|proxy` trong normalized logging; không đưa hostname tùy ý làm metric label.

## 9. Mô hình trạng thái token: chuyển đổi phải có điều kiện

```mermaid
stateDiagram-v2
    [*] --> EMPTY
    EMPTY --> FETCHING: first caller
    FETCHING --> VALID: token acquired + validated
    FETCHING --> BACKOFF: token endpoint transient failure
    BACKOFF --> FETCHING: bounded retry under deadline
    VALID --> VALID: concurrent callers reuse
    VALID --> FETCHING: within expiry safety window
    VALID --> INVALIDATED: 401 invalid_token for current generation
    INVALIDATED --> FETCHING: single next acquisition
    FETCHING --> REAUTHORIZE: invalid_grant in refresh-token flow
    REAUTHORIZE --> VALID: new authorization grant
    VALID --> [*]: shutdown + protected cleanup
```

**Lưu ý:** state `REAUTHORIZE` chỉ áp cho grant có user authorization/refresh token; `client_credentials` không nên hiện thị UI “đăng nhập lại” khi thiếu token, mà fail với lỗi client configuration/authorization server và xin token lại theo policy.

Một token cache hiệu quả cần:
- **Key chính xác:** cùng credential context và scope/audience/tenant mới dùng chung.
- **Expiry hợp lệ:** không phát token nếu `expiresAt ≤ now+skew`.
- **Coalescing:** caller đầu tạo một flight; những caller sau chờ **cùng future**, không tạo thêm requests.
- **Recovery:** khi fetch thất bại, flight phải được clear để retry có điều kiện sau đó; không giữ một failed future mãi.
- **Race safety:** 401 từ attempt cũ chỉ invalidates phiên bản token đã dùng, không xóa token mới.
- **Cancellation policy:** một caller timeout không nên tự hủy token fetch đang phục vụ nhiều callers, nhưng fetch phải có timeout/owner lifecycle.
- **Failure budgets:** token acquisition cũng cần timeout, rate limiting, bounded retries và circuit breaker; không chiếm event loop bằng blocking calls.

## 10. Track A — khai báo Spring OAuth2 client registration đúng nơi

### 10.1. Dependency tối thiểu

Với Spring Boot 3.x, Java 17, dùng dependency management/BOM của project thay vì chọn các Spring Security modules khác minor version.

```xml
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-oauth2-client</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
  </dependency>
</dependencies>
```

Nếu dùng Gradle và Boot plugin/BOM:

```gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-oauth2-client")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
}
```

Đối với track dùng `OAuth2ClientHttpRequestInterceptor`, đảm bảo Spring Security **6.4+** tương thích với Spring Boot BOM. Nếu dự án khóa Spring Security 6.2/6.3, không copy API 6.4 vào build cũ; có thể dùng `OAuth2AuthorizedClientManager` thủ công hoặc WebClient OAuth2 filter phù hợp phiên bản.

### 10.2. application.yml không chứa secret thật

```yaml
spring:
  security:
    oauth2:
      client:
        registration:
          partner:
            provider: partner-idp
            client-id: ${PARTNER_CLIENT_ID}
            client-secret: ${PARTNER_CLIENT_SECRET}
            client-authentication-method: client_secret_basic
            authorization-grant-type: client_credentials
            scope:
              - invoice.read
              - invoice.write
        provider:
          partner-idp:
            token-uri: https://auth.example.invalid/oauth2/token

partner:
  api:
    base-url: https://api.partner.example.invalid
```

`${...}` là Spring property placeholder đọc từ process environment/secret injection; không commit credentials vào git, test snapshots, error logs hoặc artifact. Mặc định client secret rất nhạy cảm; nếu có thể, ưu tiên private_key_jwt/mTLS theo hợp đồng security và chính sách IdP.

### 10.3. Hai endpoints là hai trust boundaries

Token URI cố định thuộc authorization server; API base URL thuộc resource server. Chỉ `client_secret_basic` gửi vào token endpoint, còn API chỉ nhận Bearer access token. Nếu partner trả redirect tới origin khác, **không** tự forward Authorization, không disable TLS hostname verification để qua được test. Test profile có thể override thành **hai local stubs** và dummy credentials; production phải HTTPS verified.

## 11. OAuth2AuthorizedClientManager: service-tier khác servlet request

Spring Security `OAuth2AuthorizedClientManager` chịu trách nhiệm authorize/re-authorize và phối hợp với `OAuth2AuthorizedClientService`/repository lưu authorized clients. Với **background jobs, scheduled tasks hoặc service integrations** không có servlet request, dùng `AuthorizedClientServiceOAuth2AuthorizedClientManager`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.client.*;
import org.springframework.security.oauth2.client.registration.ClientRegistrationRepository;

@Configuration
class OAuthClientConfiguration {

    @Bean
    OAuth2AuthorizedClientManager partnerAuthorizedClientManager(
            ClientRegistrationRepository registrations,
            OAuth2AuthorizedClientService authorizedClients) {

        OAuth2AuthorizedClientProvider provider =
            OAuth2AuthorizedClientProviderBuilder.builder()
                .clientCredentials()
                .build();

        AuthorizedClientServiceOAuth2AuthorizedClientManager manager =
            new AuthorizedClientServiceOAuth2AuthorizedClientManager(
                registrations, authorizedClients);

        manager.setAuthorizedClientProvider(provider);
        return manager;
    }
}
```

Trong Track A `client_credentials`, chỉ bật `.clientCredentials()`. Nếu cùng ứng dụng có user-delegated flows, provider có thể thêm `.refreshToken()` **cho những authorized client thật sự mang refresh token**, nhưng nên phân tách registration/service ownership khi trust boundaries khác. Không thêm `.password()`/Resource Owner Password Credentials: RFC 9700 ngăn sử dụng grant không an toàn này trong thiết kế mới.

### 11.1. Kiểm tra storage key của authorized client

Spring `OAuth2AuthorizedClientService` lưu `OAuth2AuthorizedClient` theo **clientRegistrationId + principalName**. Với một technical service principal cố định, các calls của cùng service có thể reuse authorized client. Nếu bạn dùng **tên người dùng đang đăng nhập** làm principal trong `client_credentials`, token tương tự có thể được lưu thành nhiều entries không cần thiết; ngược lại, dùng cùng principal cho hai tenants có credentials/audience khác nhau có thể tạo sai isolation nếu registration key bị dùng chung.

Hãy tách:
- `registrationId` hoặc credential profile khi client identity/scopes/audience khác.
- `principalName` cố định như `service:billing` cho machine identity tương ứng.
- Tenant/subject/user identity trong user-granted flow.
- Authorized client persistence server-side và encrypted/secured nếu chứa refresh tokens.

**Không** cho caller truyền tùy ý `principalName`/registration ID để truy cập token của tenant khác.

### 11.2. Manager không tự là distributed single-flight lock

Spring manager/provider có logic lấy token mới và lưu authorized client, **không được mặc nhiên xem mọi cấu hình OAuth2AuthorizedClientService là per-key single-flight trên nhiều threads/pods**. Nếu 50 thread đồng thời thấy token expired, chúng có thể cùng cố authorize tùy service/provider/instrumentation. Làm kiểm thử count token endpoint. Khi cần, đặt **coalescing layer có scope rõ** hoặc distributed coordination đúng bài toán; không bao ngoài manager bằng một global lock cho toàn bộ clients.

### 11.3. Failure handler không được xóa token khác generation

Spring có `OAuth2AuthorizationSuccessHandler`/`FailureHandler`, và một số defaults có thể remove authorized client sau failure. Khi dùng **refresh token rotation**, nếu hai pods không phối hợp và một refresh cũ trả `invalid_grant` muộn, việc remove hàng chưa kiểm version có thể xóa refresh token mới của pod đã thành công. Cần store CAS/versioning và quy tắc invalidate-if-current, không chỉ dựa framework default cho bài toán phân tán.

## 12. RestClient tích hợp Bearer bằng OAuth2ClientHttpRequestInterceptor

Với Spring Security 6.4+ (Spring Framework `RestClient` hiện diện), interceptor được framework hỗ trợ:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.http.client.ClientHttpRequestInterceptor;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientManager;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientService;
import org.springframework.security.oauth2.client.web.client.OAuth2ClientHttpRequestInterceptor;
import org.springframework.security.oauth2.client.web.client.RequestAttributePrincipalResolver;
import org.springframework.web.client.RestClient;

@Bean
RestClient partnerRestClient(
        OAuth2AuthorizedClientManager authorizedClientManager,
        OAuth2AuthorizedClientService authorizedClientService) {

    OAuth2ClientHttpRequestInterceptor oauth =
        new OAuth2ClientHttpRequestInterceptor(
            authorizedClientManager);

    oauth.setPrincipalResolver(
        new RequestAttributePrincipalResolver());

    oauth.setAuthorizationFailureHandler(
        OAuth2ClientHttpRequestInterceptor
            .authorizationFailureHandler(
                authorizedClientService));

    return RestClient.builder()
        .baseUrl("https://api.partner.example.invalid")
        .requestInterceptor(oauth)
        .build();
}
```

Những `requestFactory`/TLS/proxy/pool/connection timeouts cần cấu hình đúng theo backend (Apache HC5, JDK HttpClient...). Đoạn này nhấn mạnh OAuth; **không có nghĩa RestClient mặc định đủ resilience/security**. Với Spring Security phiên bản khác, kiểm package/API theo BOM.

### 12.1. Gọi đúng client registration và technical principal

```java
import static org.springframework.security.oauth2.client.web.client.RequestAttributeClientRegistrationIdResolver.clientRegistrationId;
import static org.springframework.security.oauth2.client.web.client.RequestAttributePrincipalResolver.principal;

// Đặt trong một method của PartnerInvoiceGateway.
String json = partnerRestClient.get()
    .uri("/v1/invoices/{id}", invoiceId)
    .attributes(clientRegistrationId("partner"))
    .attributes(principal("service:billing"))
    .retrieve()
    .body(String.class);
```

`invoiceId` phải được validate/encode qua URI template, không nối raw URL. Đừng gọi `.uri("https://unapproved-host/...")` trong client đã có OAuth interceptor; absolute URL có thể bỏ qua `baseUrl` và đưa bearer token tới đích khác. Nên giới hạn route trong typed gateway, disable/allowlist redirects và egress.

### 12.2. Failure handler không đồng nghĩa tự động retry request đã 401

`setAuthorizationFailureHandler(...)` giúp loại authorized client không còn hợp lệ theo failure semantics của Spring. **Không mặc nhiên có một lần phát lại HTTP request đang thất bại** hoặc đảm bảo request body replayable. Nếu cần phục hồi một 401, thiết kế policy ở gateway (chỉ GET/idempotency-protected, tối đa một attempt thêm) và test exact wire request count. Không kết hợp retry decorator với OAuth interceptor mà không biết số attempts.

## 13. Sử dụng manager thủ công khi muốn kiểm soát token và origin

Đối với service Java/Spring cần nắm chính xác token trước khi gắn header:

```java
import org.springframework.security.oauth2.client.OAuth2AuthorizeRequest;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClient;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientManager;

OAuth2AuthorizeRequest request =
    OAuth2AuthorizeRequest.withClientRegistrationId("partner")
        .principal("service:billing")
        .build();

OAuth2AuthorizedClient authorized =
    authorizedClientManager.authorize(request);

if (authorized == null) {
    throw new IllegalStateException(
        "Partner OAuth authorization unavailable");
}

String accessToken =
    authorized.getAccessToken().getTokenValue();

// Chỉ setBearerAuth(accessToken) trên approved HTTPS API origin.
// Không log accessToken và không lưu trong DTO trả ra caller.
```

Tham chiếu này dùng trong `PartnerInvoiceGateway` để gọi đúng hostname nếu bạn muốn tự kiểm bearer/response 401. **Không** bật cùng lúc built-in `OAuth2ClientHttpRequestInterceptor` trên chính RestClient nếu gateway đã tự gắn token, tránh hai token owners/interceptor order khó dự đoán.

### 13.1. Vì sao không new manager mỗi request?

Manager dùng authorized client service, token response client và cấu hình security. Tạo manager/client/request factory mới mỗi request có thể phá pooling/token reuse và tăng token endpoint traffic. Beans nên shared theo trust boundary; registration/tenant key mới tách state.

### 13.2. Khi nào không dùng request-bound Default manager?

`DefaultOAuth2AuthorizedClientManager` được thiết kế cho servlet request context; trong jobs hoặc scheduled background tasks không có `HttpServletRequest` nên dùng `AuthorizedClientServiceOAuth2AuthorizedClientManager`. Không tạo mock servlet request hoặc dựa ThreadLocal security context trống để “né” lỗi.

## 14. WebClient/reactive: không gọi block() khi token đang được làm mới

Với Spring WebFlux, OAuth2 authorization cũng phải đi qua **reactive API** và không chặn Netty event loop. Ví dụ service-tier manager:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.security.oauth2.client.ReactiveOAuth2AuthorizedClientManager;
import org.springframework.security.oauth2.client.ReactiveOAuth2AuthorizedClientProvider;
import org.springframework.security.oauth2.client.ReactiveOAuth2AuthorizedClientProviderBuilder;
import org.springframework.security.oauth2.client.AuthorizedClientServiceReactiveOAuth2AuthorizedClientManager;
import org.springframework.security.oauth2.client.registration.ReactiveClientRegistrationRepository;
import org.springframework.security.oauth2.client.ReactiveOAuth2AuthorizedClientService;

@Bean
ReactiveOAuth2AuthorizedClientManager reactivePartnerManager(
        ReactiveClientRegistrationRepository registrations,
        ReactiveOAuth2AuthorizedClientService service) {

    ReactiveOAuth2AuthorizedClientProvider provider =
        ReactiveOAuth2AuthorizedClientProviderBuilder.builder()
            .clientCredentials()
            .build();

    AuthorizedClientServiceReactiveOAuth2AuthorizedClientManager manager =
        new AuthorizedClientServiceReactiveOAuth2AuthorizedClientManager(
            registrations, service);

    manager.setAuthorizedClientProvider(provider);
    return manager;
}
```

Tùy application là WebFlux có logged-in users hay background jobs, có thể dùng `DefaultReactiveOAuth2AuthorizedClientManager`/server repository thay vì service manager. **Không** dùng blocking Spring manager trong `map/flatMap` chạy trên Reactor Netty event loop.

### 14.1. Spring WebClient OAuth2 filter

```java
import org.springframework.security.oauth2.client.web.reactive.function.client.ServerOAuth2AuthorizedClientExchangeFilterFunction;
import org.springframework.web.reactive.function.client.WebClient;

@Bean
WebClient partnerWebClient(
        ReactiveOAuth2AuthorizedClientManager manager) {

    ServerOAuth2AuthorizedClientExchangeFilterFunction oauth =
        new ServerOAuth2AuthorizedClientExchangeFilterFunction(
            manager);

    return WebClient.builder()
        .baseUrl("https://api.partner.example.invalid")
        .filter(oauth)
        .build();
}
```

Khi gọi, có thể chọn client registration:

```java
import static org.springframework.security.oauth2.client.web.reactive.function.client.ServerOAuth2AuthorizedClientExchangeFilterFunction.clientRegistrationId;

Mono<String> result = partnerWebClient.get()
    .uri("/v1/invoices/{id}", invoiceId)
    .attributes(clientRegistrationId("partner"))
    .retrieve()
    .bodyToMono(String.class);
```

Filter có thể cần **reactive Authentication/principal context** đúng cho service-tier; background job không có authenticated user không nên giả định Spring có thể tự suy một principal. Có thể truyền explicit `OAuth2AuthorizedClient`/`Authentication` vào flow theo API version hoặc gọi reactive manager với `OAuth2AuthorizeRequest` và fixed service principal rồi dùng token trên typed gateway. Test with job context/no WebSession, không chỉ test trong authenticated HTTP handler.

### 14.2. Tránh subscribe() thủ công để lấy token

Chống mẫu:
```java
AtomicReference<String> token = new AtomicReference<>();
oauthManager.authorize(request)
    .subscribe(ac -> token.set(
        ac.getAccessToken().getTokenValue()));
// Gọi partner ngay sau đây: token có thể vẫn null.
```

Hãy compose `Mono<OAuth2AuthorizedClient>` với `flatMap` và resource WebClient call. Một `Mono` chưa subscribe không làm HTTP token request; hai subscriptions của cold publisher có thể tạo hai operations nếu không có shared token store/coordinator.

## 15. Expiry, clock skew và buffer: đừng đợi đến mili-giây cuối

Token endpoint trả `expires_in=300` (giây). Nếu token response thành công lúc `12:00:00Z`, expiry xấp xỉ `12:05:00Z`; caller không nên gửi token khi chỉ còn 1ms vì network delay, server clock skew và queue chờ connection.

### 15.1. Kiểm tra bằng injected Clock

```java
record AccessTokenSnapshot(
    String value,
    Instant expiresAt,
    long generation) {

    boolean usableAt(Instant now, Duration safetyWindow) {
        return expiresAt.isAfter(
            now.plus(safetyWindow));
    }
}
```

Ví dụ `safetyWindow=30s` khi token lifetime 300s. Trong tests dùng `Clock.fixed`/mutable test clock, không `Thread.sleep(5 minutes)`. Giá trị skew phải phù hợp TTL thật: nếu token chỉ sống 10s mà skew=30s, mọi token đều bị xem là unusable → fetch storm. Kiểm `expires_in > 0` và giá trị tối thiểu theo contract; với very short TTL dùng leeway nhỏ hơn có kiểm soát.

### 15.2. Vấn đề clock jump và HTTP latency

Expiry nên lấy dựa server response/issuedAt nếu library cung cấp hoặc mốc local nhận token có correction hợp lý; network latency trước khi token được nhận cũng tiêu hao TTL. `Clock.instant()` có thể bị NTP adjustment; operation deadline nên dựa monotonic elapsed time/timer, còn expiry timestamp dựa trusted clock. Test clock skew cả hai chiều, không chỉ “clock set đúng”.

### 15.3. Proactive và reactive renewal

- **Proactive:** làm mới sớm trước expiry, giảm request latency; cần chống thundering herd và không tạo scheduled token storm khi nhiều registrations.
- **On-demand:** caller đầu khi thiếu/near-expiry làm token fetch, các callers sau join same flight.
- **401-driven:** token bị thu hồi sớm; chỉ invalidate đúng token đang bị từ chối và retry giới hạn.
- **Fail closed:** nếu token endpoint lỗi và cached token thật sự đã hết hạn, không phát token expired với hy vọng resource server chấp nhận.

Dùng cách nào cũng phải kiểm scope/tenant/audience, max wait và cancellation.

## 16. Single-flight là gì? Một fetch chung, nhiều callers cùng đợi

```mermaid
sequenceDiagram
    participant A as Caller A
    participant B as Caller B
    participant C as Caller C
    participant P as TokenCoordinator
    participant AS as Authorization server
    A->>P: get token (expired)
    P->>AS: POST token (one in-flight)
    B->>P: get token (expired)
    C->>P: get token (expired)
    Note over P: B and C join same shared promise
    AS-->>P: access_token B, expires_in 300
    P-->>A: TokenSnapshot generation 2
    P-->>B: Same TokenSnapshot generation 2
    P-->>C: Same TokenSnapshot generation 2
```

Trong **một JVM**, có thể giữ map `TokenCacheKey → inFlight CompletableFuture`; dùng `synchronized`/`ConcurrentHashMap.compute`/atomic state để chỉ một caller khởi phát token request. **Một global lock cho mọi tenants/registrations là không đúng**: nếu partner A token endpoint chậm, không nên khóa partner B.

Trong **nhiều pod**, mỗi JVM có map riêng, nên 50 callers rải trên 10 pods có thể tạo đến 10 token requests cùng lúc nếu chỉ có local coalescing. Với client credentials, số lượng đó đôi khi chấp nhận được khi có rate limit và jitter; với **refresh-token rotation**, cạnh tranh có thể phá refresh token family và cần distributed coordination/CAS.

### 16.1. Shared future và cancellation

Không để một caller hủy **shared underlying future** đang phục vụ caller khác. Caller timeout nên ngừng chờ kết quả của riêng mình; token fetch có timeout riêng, owner lifecycle và bounded connection. Nếu chia sẻ raw `CompletableFuture`, caller nào cũng có thể gọi `cancel(true)` lên cùng object; trong production bọc bằng non-canceling stage hoặc wrapper để caller không chi phối shared acquisition. Bài lab phải có test cancellation này.

### 16.2. No-cache-on-failure

Nếu token endpoint timeout/503, **không cache một failed future vĩnh viễn**. Clear in-flight sau failure; nếu cần negative backoff/rate limiting, lưu separate `retryNotBefore`/circuit state bounded theo key, không biến lỗi transient thành “token cache hỏng mãi”.

## 17. Định nghĩa token key và tenant isolation trước khi viết cache

```java
record TokenCacheKey(
    String registrationId,
    String principalId,
    String audience,
    String scopesKey,
    String tenantId) {}
```

Với client credentials một tenant, có thể dùng `registrationId="partner"` + `principal="service:billing"`, audience/scope cố định ở registration. Khi một service tích hợp nhiều tenants, cache key **phải** phản ánh credential/authorization context thực (nếu tokens khác nhau); đừng chỉ cache theo `host` hoặc `client_id` và bỏ scope/audience/subject.

Các fields `tenantId`/`principalId` không tự chứng minh hợp lệ; phải được server-side authenticated/validated, không tin query/header từ người dùng. Với `scopesKey`, normalize **set** theo canonical stable ordering và exact values, không join scopes theo random HashSet iteration. Không trộn resource indicator của RFC 8707 nếu authorization server cấp token theo resource/audience.

### 17.1. Một service/tenant không được dùng token của tenant khác

Test bắt buộc:
- Two keys A và B có khác client identity/scopes → token endpoint được gọi riêng.
- 20 callers cho A chỉ join A; 20 callers B chỉ join B.
- A bị 401 không invalidate B.
- Same access token string tình cờ giống nhau không được dùng làm cache key.
- Logout/revoke user A không xóa authorized client của user B.
- Metric tags chỉ dùng tenant **class/alias low-cardinality**, không raw user IDs/token values.


## 18. Track B — hiện thực coordinator per-key single-flight bằng Java 17

Ví dụ sau là **mã lõi có thể dùng làm điểm xuất phát cho JUnit lab**, không tự thay Spring OAuth2 framework trong production. Nó thể hiện bốn bất biến:
1. Mỗi key chỉ có một token acquisition đang chạy trong **JVM hiện tại**.
2. Token còn đủ lifetime được trả ngay, không gọi token endpoint.
3. Khi fail, future đang bay được clear để lần tiếp theo có thể thử lại theo policy.
4. Một 401 dùng generation cũ **không xóa token mới**.

### 18.1. Một lớp Java không để token lọt vào toString()

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.ConcurrentHashMap;
import java.util.function.Function;

public final class SingleFlightTokenCoordinator {

    public record Key(
        String registrationId,
        String subject,
        String audience,
        String scopes,
        String tenant) {}

    public record TokenReply(
        String accessToken, Instant expiresAt) {
        @Override public String toString() {
            return "TokenReply[REDACTED]";
        }
    }

    public static final class Lease {
        private final String value;
        private final Instant expiresAt;
        private final long generation;

        private Lease(String value, Instant expiresAt, long generation) {
            this.value = value;
            this.expiresAt = expiresAt;
            this.generation = generation;
        }

        // Chỉ outbound HTTP adapter được đọc accessToken().
        public String accessToken() { return value; }
        public Instant expiresAt() { return expiresAt; }
        public long generation() { return generation; }

        @Override public String toString() {
            return "Lease[REDACTED,generation=" + generation + "]";
        }
    }

    @FunctionalInterface
    public interface Fetcher {
        CompletionStage<TokenReply> fetch(Key key);
    }

    private static final class Slot {
        Lease current;
        CompletableFuture<Lease> flight;
        long nextGeneration;
    }

    private final ConcurrentHashMap<Key, Slot> slots =
        new ConcurrentHashMap<>();
    private final Fetcher fetcher;
    private final Clock clock;
    private final Duration skew;

    public SingleFlightTokenCoordinator(
            Fetcher fetcher, Clock clock, Duration skew) {
        this.fetcher = Objects.requireNonNull(fetcher);
        this.clock = Objects.requireNonNull(clock);
        if (skew.isNegative()) {
            throw new IllegalArgumentException("skew must be nonnegative");
        }
        this.skew = skew;
    }

    public CompletionStage<Lease> acquire(Key key) {
        Objects.requireNonNull(key);
        Slot slot = slots.computeIfAbsent(key, k -> new Slot());
        CompletableFuture<Lease> shared;

        synchronized (slot) {
            if (usable(slot.current)) {
                return CompletableFuture.completedFuture(slot.current);
            }
            if (slot.flight != null) {
                // Mỗi caller có dependent future riêng.
                // Cancel dependent không cancel shared flight.
                return slot.flight.thenApply(Function.identity());
            }

            shared = new CompletableFuture<>();
            slot.flight = shared;
        }

        // Gọi fetcher ngoài synchronized, không block lock.
        try {
            fetcher.fetch(key).whenComplete((reply, failure) -> {
                Lease completed = null;
                Throwable error = failure;

                synchronized (slot) {
                    if (error == null) {
                        if (reply == null ||
                            reply.accessToken() == null ||
                            reply.accessToken().isBlank() ||
                            reply.expiresAt() == null ||
                            !reply.expiresAt().isAfter(
                                clock.instant().plus(skew))) {
                            error = new IllegalStateException(
                                "Token has insufficient lifetime");
                        } else {
                            completed = new Lease(
                                reply.accessToken(),
                                reply.expiresAt(),
                                ++slot.nextGeneration);
                            slot.current = completed;
                        }
                    }
                    if (slot.flight == shared) {
                        slot.flight = null;
                    }
                }

                if (error != null) {
                    shared.completeExceptionally(error);
                } else {
                    shared.complete(completed);
                }
            });
        } catch (RuntimeException e) {
            synchronized (slot) {
                if (slot.flight == shared) {
                    slot.flight = null;
                }
            }
            shared.completeExceptionally(e);
        }

        return shared.thenApply(Function.identity());
    }

    public void invalidateIfCurrent(Key key, Lease rejected) {
        Slot slot = slots.get(key);
        if (slot == null || rejected == null) return;

        synchronized (slot) {
            if (slot.current != null &&
                slot.current.generation() == rejected.generation()) {
                slot.current = null;
            }
        }
    }

    private boolean usable(Lease lease) {
        return lease != null &&
            lease.expiresAt().isAfter(clock.instant().plus(skew));
    }
}
```

### 18.2. Đọc mã như một transaction

- `ConcurrentHashMap.computeIfAbsent` tạo **một Slot per token key**; lock `synchronized(slot)` chỉ bảo vệ state của key đó.
- `slot.flight` được đặt **trước khi** gọi HTTP token endpoint; mọi caller khác join same flight.
- `fetcher.fetch(key)` chạy **ngoài lock** và trả `CompletionStage`; không giữ synchronized khi network chậm.
- Response được validate (bearer nonblank, expiry đủ xa) **trước khi cache**.
- `nextGeneration` tăng khi có token response mới, giúp nhận diện response 401 stale.
- Sau success/failure, `slot.flight` được xóa; callbacks complete một `CompletableFuture` duy nhất.
- Mỗi caller nhận `thenApply(Function.identity())` stage riêng, tránh việc caller cancel trực tiếp shared root.
- Method `invalidateIfCurrent` so generation, không so raw token string/không log credentials.

**Giới hạn cố ý:** ví dụ chưa triển khai bounded cache-key eviction, token endpoint retries, token reply storage encryption, distributed locks, live secret rotation, sophisticated cancellation/deadline, fault-injection, sender-constrained tokens. Không đem nguyên mẫu lên production mà không có security/scale review. Với caller-supplied tenant IDs không giới hạn, `slots` có thể tăng vô hạn; application phải validate token keys và giới hạn cardinality/TTL/eviction.

### 18.3. Không block event loop để gọi acquire()

`acquire()` là asynchronous; dùng `thenCompose` hoặc `Mono.fromCompletionStage(...)` để nối các bước. Không gọi `.toCompletableFuture().join()` bên trong Reactor Netty event loop. Nếu đang dùng Spring reactive manager, ưu tiên reactive OAuth2 library; custom coordinator chỉ là bài thực hành race.

## 19. Thiết kế Fetcher: token endpoint cũng là một HTTP dependency

`Fetcher` là adapter `Key → CompletionStage<TokenReply>`, hiện thực bằng JDK HttpClient hoặc Spring client với cấu hình:
- Fixed token URI HTTPS, TLS CA/SAN verified, mTLS/private-key JWT nếu contract cần.
- Client authentication chỉ gửi **token endpoint**, không gửi resource API.
- Form encoded `grant_type` và scopes đúng.
- Token response body size bounded (vài KB), JSON schema validation và `expires_in` numeric.
- Connect timeout, response timeout và **overall token acquisition budget** ngắn.
- Connection reuse, fixed concurrency budget và rate limiting riêng token endpoint.
- Không gắn `Authorization: Bearer existing access token` vào request xin token (nếu provider không yêu cầu).
- Không dùng retry chung với resource API POST; theo lỗi/token endpoint contract.
- Không log `client_secret`/access_token/refresh_token/raw HTTP body.
- 429/503 -> bounded backoff/jitter/deadline; 400 `invalid_scope`/401 `invalid_client` -> fail-fast/config alert.

### 19.1. Encode đúng client_secret_basic theo RFC 6749

Với Basic client authentication OAuth2, `client_id` và `client_secret` được form-encode riêng theo `application/x-www-form-urlencoded` **trước** khi nối bằng dấu hai chấm và Base64 encode UTF-8. Đừng dùng `Base64(clientId + ":" + clientSecret)` tùy tiện khi credentials có `:`, `+`, dấu cách hoặc ký tự quốc tế.

```java
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.util.Base64;

static String oauthBasic(String clientId, String secret) {
    String pair = URLEncoder.encode(
            clientId, StandardCharsets.UTF_8)
        + ":"
        + URLEncoder.encode(
            secret, StandardCharsets.UTF_8);

    return "Basic " + Base64.getEncoder().encodeToString(
        pair.getBytes(StandardCharsets.UTF_8));
}
```

Mẫu này phù hợp để **hiểu encoding và kiểm stub**; production ưu tiên Spring OAuth2 client provider đã implement `client_secret_basic`, secret management và TLS. Không in giá trị từ `oauthBasic` vào debug log. Java `String` không xóa secret khỏi heap theo ý muốn; bảo vệ memory dump, actuator endpoints và log access.

### 19.2. Validate JSON token response

Mã giải thích ý tưởng với Jackson:

```java
// Đoạn này dùng trong method parseTokenResponse;
// responseBody đã được đọc giới hạn dung lượng.
JsonNode root = objectMapper.readTree(responseBody);

if (!"Bearer".equalsIgnoreCase(
        root.path("token_type").asText())) {
    throw new IllegalStateException("Unsupported token type");
}

JsonNode ttlNode = root.path("expires_in");
if (!ttlNode.canConvertToLong()) {
    throw new IllegalStateException("Invalid token lifetime");
}
long ttlSeconds = ttlNode.asLong();

if (ttlSeconds < 60 || ttlSeconds > 86400) {
    throw new IllegalStateException(
        "Token lifetime outside lab policy");
}
String rawToken = root.path("access_token").asText("");
if (rawToken.isBlank()) {
    throw new IllegalStateException(
        "Missing access token");
}

Instant expiresAt = clock.instant()
    .plusSeconds(ttlSeconds);

return new SingleFlightTokenCoordinator.TokenReply(
    rawToken, expiresAt);
```

Giới hạn 60–86400 giây **chỉ là hợp đồng giả lập trong lab**; production phải theo IdP token lifetime và skew tương ứng. Không parse JWT payload để tự tin vào `exp` nếu chưa validate, và không coi toàn bộ access token đều là JWT (nó có thể là opaque token). Token response `Cache-Control: no-store` áp lên intermediary HTTP caches, **không cấm client lưu access token an toàn trong memory theo protocol**.

### 19.3. JDK HttpClient chỉ dành cho đường token của Track B

```java
HttpClient tokenHttp = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(2))
    .followRedirects(HttpClient.Redirect.NEVER)
    .build();

HttpRequest tokenRequest = HttpRequest.newBuilder(
        URI.create("https://auth.example.invalid/oauth2/token"))
    .timeout(Duration.ofSeconds(3))
    .header("Content-Type",
        "application/x-www-form-urlencoded")
    .header("Accept", "application/json")
    .header("Authorization",
        oauthBasic(clientId, clientSecret))
    .POST(HttpRequest.BodyPublishers.ofString(
        "grant_type=client_credentials&scope=invoice.read"))
    .build();

CompletableFuture<HttpResponse<String>> response =
    tokenHttp.sendAsync(tokenRequest,
        HttpResponse.BodyHandlers.ofString(
            StandardCharsets.UTF_8));
```

`clientId`/`clientSecret` đến từ trusted configuration/secret manager, không hardcode. Snippet tập trung request encoding; token JSON parsing, response status handling, bounded body read, rate limiting và tests còn cần triển khai. `BodyHandlers.ofString` có thể buffer không giới hạn nếu peer độc hại trả body lớn — trong production dùng bounded response decoder/stream để cưỡng chế max size. Không dùng `BodyPublishers.ofString` này cho file upload lớn.

## 20. Resource HTTP adapter: chỉ thêm Bearer cho API origin đã allowlist

Định nghĩa interface tránh để domain layer tự lắp tùy ý URL:

```java
public interface PartnerInvoiceGateway {
    CompletionStage<InvoiceView> findById(String invoiceId);
}

public record InvoiceView(
    String id, String status, String currency) {}
```

Trong lab Java 17, một GET không có side effect dùng:
- `invoiceId` thuộc pattern ID được phép (ví dụ chỉ ASCII digits 1–16 ký tự).
- URI được xây từ fixed approved HTTPS base URL và encoded path segment.
- `HttpClient#followRedirects(NEVER)`, server identity verified.
- `Authorization: Bearer` lấy từ `Lease.accessToken()`, không in log.
- Chỉ retry **một lần** khi thật sự có 401 Bearer `invalid_token` và còn deadline.
- Status 403 (insufficient_scope) → fail-fast; HTTP 429/503 → separate budget/backoff.
- Response body bounded, Content-Type/schema validated.

### 20.1. Sơ đồ gửi GET và 401 compare-and-invalidate

```mermaid
sequenceDiagram
    participant C as Caller
    participant T as TokenCoordinator
    participant R as Resource API
    C->>T: acquire(key)
    T-->>C: Lease generation=7
    C->>R: GET /invoice/42 Bearer token(g=7)
    R-->>C: 401 Bearer invalid_token
    Note over C,T: Other caller may already fetch generation=8
    C->>T: invalidateIfCurrent(key,g=7)
    T->>T: If cached g=8, leave it intact
    C->>T: acquire(key)
    T-->>C: Lease generation=8
    C->>R: Retry GET once using g=8
    R-->>C: 200 JSON or terminal error
```

**Điểm cốt lõi:** Có nhiều requests cầm token g=7 đang chạy. Khi một request nhận 401 muộn, token g=8 có thể đã được một thread khác làm mới thành công. Nếu code gọi `cache.clear()` vô điều kiện, g=8 bị xóa và thêm một token fetch không cần thiết. Với refresh-token rotation, hậu quả còn nghiêm trọng hơn.

## 21. Mẫu gateway GET 401 retry tối đa một lần bằng JDK HttpClient

Code minh họa bỏ phần deserialize typed JSON để tập trung chính sách token; chỉ gọi GET vì request repeatable và không có write side effect theo API contract.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Locale;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.function.Function;

final class PartnerReadClient {
    private final HttpClient http;
    private final SingleFlightTokenCoordinator tokens;
    private final SingleFlightTokenCoordinator.Key key;
    private final String approvedBaseUrl;

    PartnerReadClient(
            HttpClient http,
            SingleFlightTokenCoordinator tokens,
            SingleFlightTokenCoordinator.Key key,
            String approvedBaseUrl) {
        this.http = http;
        this.tokens = tokens;
        this.key = key;
        this.approvedBaseUrl = approvedBaseUrl;
    }

    CompletionStage<HttpResponse<String>> getInvoice(
            String invoiceId) {

        if (!invoiceId.matches("[0-9]{1,16}")) {
            throw new IllegalArgumentException("Invalid invoiceId");
        }

        URI target = URI.create(
            approvedBaseUrl + "/v1/invoices/" + invoiceId);

        return tokens.acquire(key).thenCompose(first ->
            sendGet(target, first).thenCompose(resp -> {
                if (!invalidBearerToken(resp)) {
                    return CompletableFuture.completedFuture(resp);
                }

                tokens.invalidateIfCurrent(key, first);

                return tokens.acquire(key).thenCompose(fresh -> {
                    if (fresh.generation() == first.generation()) {
                        return CompletableFuture.completedFuture(resp);
                    }
                    // EXACTLY ONE extra HTTP send, no recursive retry.
                    return sendGet(target, fresh);
                });
            })
        );
    }

    private CompletionStage<HttpResponse<String>> sendGet(
            URI target,
            SingleFlightTokenCoordinator.Lease token) {

        HttpRequest request = HttpRequest.newBuilder(target)
            .timeout(Duration.ofSeconds(3))
            .header("Accept", "application/json")
            .header("Authorization",
                "Bearer " + token.accessToken())
            .GET()
            .build();

        return http.sendAsync(request,
            HttpResponse.BodyHandlers.ofString());
    }

    private static boolean invalidBearerToken(
            HttpResponse<?> resp) {
        if (resp.statusCode() != 401) return false;

        return resp.headers()
            .allValues("WWW-Authenticate").stream()
            .map(v -> v.toLowerCase(Locale.ROOT))
            .anyMatch(v -> v.contains("bearer")
                && v.contains("error=\"invalid_token\""));
    }
}
```

### 21.1. Giới hạn của mẫu code

- `approvedBaseUrl` phải cố định/từ approved startup config, validation HTTPS/host/port và egress policy; không nhận tùy ý từ caller. Trong example `invoiceId` chỉ digits nên nối path không có injection; ID phức tạp cần URI template encoding.
- HttpClient truyền vào phải disable automatic cross-origin redirects (`Redirect.NEVER`), TLS hostname verification và request timeouts.
- `invalidBearerToken` dùng string matching chỉ đủ cho **fixed test challenge**; production cần RFC-compliant `WWW-Authenticate` parser vì nhiều challenges, quoted escapes, case/format khác nhau.
- `getInvoice` chỉ trả response để test; production phải map 2xx DTO, 3xx/4xx/5xx failures, bounded body, Content-Type/schema và business validation.
- Nếu token endpoint down, stage fail; phải phân biệt acquisition error với resource 401.
- Token bị 401 **do audience/scope/config sai** có thể còn 401 sau refresh; chỉ retry **một lần**, không cố vô hạn.
- Đoạn code không có **overall business deadline** bao acquisition + API send + second acquisition + retry; thêm ở orchestration/bulkhead layer.
- Không áp retry GET này trực tiếp cho POST; phải có contract xác nhận idempotency/replayable body/unknown outcome.

### 21.2. Không refresh trong request interceptor vô điều kiện

Một số HTTP libraries/interceptors không cung cấp thông tin response hoặc xử lý body replay/cancellation đủ tốt để tự retry an toàn. Phân biệt **authorization header interceptor** (gắn token) với **business retry policy** (quyết định gửi lại HTTP). Với Spring OAuth2 interceptor, không tự stack thêm một retry interceptor thiếu guard (sẽ tạo tối đa 2×N sends).

## 22. Cơ chế 401: invalidation theo generation và lỗi phân tán

Giả lập hai callers cùng mang g=7:

```text
t0: cached access token generation 7
t1: caller A sends GET with g7
t2: token cache proactively acquires g8
t3: caller B sends GET with g8 → 200
t4: caller A receives late 401 for g7
t5: A invalidatesIfCurrent(g7)
    cached generation is 8 → no deletion
t6: A retry once with g8 → 200
```

Nếu A gọi `removeAuthorizedClient(registrationId, principal)` không kiểm generation, g8 bị xóa. Đây là **race xoá state mới**. Với framework persistence không có conditional version delete, cần coalescing/transaction CAS layer phù hợp, hoặc xác định cơ chế authorization failure handler có bị race không. Không giả định một in-memory `synchronized` ngăn lỗi khi A/B ở hai pods.

### 22.1. 401 mà vẫn dùng token g8 và vẫn fail?

Nếu resource server từ chối token g8 vì token audience sai, role bị thu hồi, đồng hồ server lệch hoặc scope thiếu, token fetch mới không giúp. Trả terminal auth error, alert đúng owner, không loop; tránh xử lý bằng trust-all/TLS disable hay tự thay `aud`.

### 22.2. 403 không xóa token cache theo mặc định

`insufficient_scope` nói **quyền không đủ**, không chứng minh token hết hạn. Nếu tự invalidate rồi xin token cùng scopes, bạn chỉ tạo token endpoint storm. Điều tra client registration, user consent, resource indicator và role policy; fail-fast và log low-cardinality error type.

## 23. Retry và deadline cho hai loại HTTP requests khác nhau

Có **hai** dependency calls:
- **Token endpoint POST:** có form body `grant_type=client_credentials` hoặc `refresh_token`, retry phụ thuộc OAuth server behavior, rotation và idempotency.
- **Resource API call:** GET/POST theo business contract; retry phụ thuộc method, response status và side effects.

| Lỗi | Token endpoint | Resource endpoint |
|---|---|---|
| DNS misconfiguration | Fail-fast until config fixed | Fail-fast, không dùng token renewal để chữa |
| Connect timeout pre-send | Có thể bounded retry nếu eligible | Có thể cho safe GET |
| HTTP 429 | Respect Retry-After + shared rate limit | Respect partner quota |
| HTTP 503 | Backoff/circuit/bulkhead budget | Backoff only for eligible operations |
| HTTP 400 `invalid_scope` | Sửa registration, không retry | Không áp dụng |
| HTTP 401 `invalid_client` | Sửa client authentication/secret | Không suy đây là Bearer invalid_token |
| HTTP 400 `invalid_grant` | Refresh token invalid/replay; reauthorize | Không áp dụng |
| HTTP 401 Bearer invalid_token | Không áp dụng | Conditional invalidation + max one eligible replay |
| HTTP 403 insufficient_scope | Không áp dụng | Authorization failure; no blind renewal |
| POST read timeout | Token server may have issued/rotated token already | Remote may have committed business side effect |

### 23.1. Đừng retry refresh-token rotation vô điều kiện

Nếu `grant_type=refresh_token` với rotating refresh token R7, client gửi request, server đã phát R8 và **thu hồi R7**, nhưng response bị timeout. Client **không biết R8**; retry lại R7 có thể bị xem là replay và revocation cascade. Đây là **unknown outcome** ở token endpoint, không giống retry GET read-only. Cần IdP contract, session recovery/re-authorization và durable rotation coordination; không áp generic retry-on-IOException cho mọi token POST.

### 23.2. Ngân sách end-to-end ví dụ

```text
Business deadline:                         4.0 s
  Acquire token (if needed):               ≤ 1.2 s
    Pending OAuth bulkhead:                ≤ 0.2 s
    Token HTTP call:                       ≤ 0.8 s
    Optional backoff under remaining time: ≤ 0.2 s
  Resource GET first attempt:              ≤ 1.5 s
  401 invalid_token + token re-acquire:    ≤ 0.7 s
  GET retry once:                          ≤ remaining budget
```

Các số **chỉ là ví dụ**, không cộng máy móc như các bước luôn xảy ra. Token fetch dùng TLS/proxy/DNS, resource HTTP dùng pool khác; mỗi stage cần fail/cancel đúng. Nếu caller timeout khi token fetch shared còn đang chạy cho callers khác, caller bỏ cuộc nhưng shared operation có thể tiếp tục đến timeout độc lập. Đo `logical operation duration` khác `token acquisition latency` và `resource HTTP attempt duration`.

### 23.3. Retry budget không là token cache

Dùng token cache để tránh **cùng token acquisition**, dùng retry/backoff để kiểm **transient failures**, dùng rate limiter/bulkhead để giới hạn **quy mô concurrency**, và circuit breaker để ngăn unhealthy dependency overload. Bốn cơ chế có mục tiêu khác nhau; không thay cái này bằng cái kia.

## 24. Concurrency + pool: token endpoint có thể tự cạn connection

Khi 50 request phát hiện token expired và đều gọi `/token`:
- Mỗi token POST cần DNS/TCP/TLS, slot pool và authorization server quota.
- Response error 429/503 có thể lại khiến retries tạo nhiều sends.
- Servlet workers hoặc Reactor scheduler có thể đợi token, gây queue upstream.
- Token fetch chậm làm business operation deadline cạn trước khi gọi resource API.

### 24.1. Bounded admission control

```text
Business requests
    |
    v
validate scope / approved origin
    |
    v
per-token-key single-flight  (one token POST within JVM)
    |
    v
shared OAuth RateLimiter / Bulkhead  (bounded across keys)
    |
    v
OAuth HTTP client with connect/read deadlines
    |
    v
authorized client cache
    |
    v
resource API HTTP client (separate pool/timeout/retry budget)
```

Nếu một app có 1000 distinct token keys, single-flight per-key vẫn có thể gửi 1000 token requests; vì vậy cần **global/per-IdP concurrency cap** có owner. Không giữ synchronized map lock trong network call. Trong reactive stack, không `block()` trên Netty event loop; use `Mono`/`CompletionStage` compose và scheduler riêng cho blocking legacy components.

### 24.2. Phân vùng tenant và ưu tiên traffic

Một tenant phát 10.000 requests không nên chiếm toàn token endpoint budget khiến tenant khác không lấy được token. Cân nhắc per-tenant queuing/rate limits, fairness và high-priority recovery traffic. Token cache-key count/bulkhead labels phải bounded; arbitrary tenant IDs không dùng làm metric tags.

## 25. Các điều kiện để một token có thể được tái sử dụng an toàn

Không chỉ kiểm “token chưa expired”:

| Thuộc tính | Điều cần đúng |
|---|---|
| Client identity | Cùng registered client, credential profile |
| Grant | Token được cấp theo grant/subject phù hợp |
| Audience/resource | Token dành cho resource server này |
| Scope | Token có scopes/permissions tối thiểu cần thiết |
| Tenant | Token thuộc đúng tenant/subject |
| Expiry | `expiresAt > now + safetyWindow` |
| Revocation | Chưa bị IdP/resource server từ chối theo policy |
| Sender constraints | Nếu mTLS/DPoP, dùng đúng key/certificate sender |
| Issuer | Issuer/trust policy hợp lệ, không nhận token từ untrusted AS |
| Storage | In-memory or encrypted at rest, controlled lifecycle |
| Replay/cancellation | Chỉ resend request nếu semantics hợp lệ |
| Logging | Không lộ token qua toString, query, header dumps |

Resource server có trách nhiệm **xác minh token** (opaque token introspection hoặc JWT signature/iss/aud/exp/scopes tùy architecture). Client không tự chuyển một opaque token thành JWT claims để “kiểm scope” rồi gửi đại sang host khác. Với sender-constrained token (DPoP/mTLS), HTTP client phải dùng cùng proof-of-possession identity; chỉ copy bearer value không đủ và có thể bị từ chối.

## 26. Nâng cao: authorization_code + refresh_token rotation

Trong luồng user-delegated OAuth 2.0:

```mermaid
sequenceDiagram
    participant U as User
    participant C as OAuth client application
    participant AS as Authorization server
    U->>C: Access delegated feature
    C->>AS: Authorization code + PKCE exchange
    AS-->>C: access A7, refresh R7
    C->>AS: POST /token grant_type=refresh_token, R7
    AS-->>C: access A8, refresh R8
    Note over AS,C: R7 may be invalidated when R8 issued
    C->>C: Atomically persist A8,R8,expiry,version=8
```

Refresh token là long-lived credential có thể cho phép mint access tokens mới; phải bảo vệ **mạnh hơn hoặc tối thiểu ngang access token**. RFC 9700 yêu cầu public clients dùng sender-constrained refresh tokens hoặc rotation; authorization server quyết định có cấp refresh token hay không. Không implement password grant hoặc implicit flow chỉ để né authorization code + PKCE.

### 26.1. Sai lầm khi hai pods refresh cùng R7

```text
Database: refresh_token=R7, version=7

Pod A reads R7                  Pod B reads R7
    |                               |
POST refresh_token=R7        POST refresh_token=R7
    |                               |
AS returns A8,R8            AS returns invalid_grant
    |                               |
DB writes R8 version 8       B deletes authorized client!
    |                               |
Future requests fail because valid R8 was removed.
```

Một tình huống còn tệ hơn: IdP nhận lần dùng thứ hai của R7 là **refresh-token replay** và revoke cả token family, kể cả R8. Trong trường hợp này, chỉ thêm DB compare-and-swap ở bước **ghi kết quả** là **chưa đủ**: request thứ hai đã tới IdP rồi. Phải cố gắng đảm bảo chỉ **một refresh POST được thực thi cho cùng credential state** trên toàn cluster, hoặc làm theo cơ chế IdP chính thức hỗ trợ concurrency/grace/idempotency.

### 26.2. invalid_grant không luôn chứng minh “password user đổi”

`invalid_grant` có thể do token expired/revoked, wrong binding, rotation reuse, unauthorized context hoặc multiple refresh attempts. Nếu database đã chứa version 8 nhưng một Pod từ request version 7 nhận invalid_grant, **không được xóa record version 8** chỉ vì exception. Đọc lại persistent state/version và theo IdP contract quyết định tiếp tục hay reauthorize. Không tự retry lại R7 vô hạn.

## 27. Một hàng state có version/CAS cho refresh token

Mô hình lưu trữ minh họa:

```sql
CREATE TABLE oauth_authorized_client_state (
    credential_key        VARCHAR(200) PRIMARY KEY,
    access_token_cipher   BYTEA NOT NULL,
    refresh_token_cipher  BYTEA,
    access_expires_at     TIMESTAMP WITH TIME ZONE NOT NULL,
    token_version         BIGINT NOT NULL,
    lease_owner           VARCHAR(100),
    lease_fence           BIGINT NOT NULL DEFAULT 0,
    lease_expires_at      TIMESTAMP WITH TIME ZONE,
    updated_at            TIMESTAMP WITH TIME ZONE NOT NULL
);
```

Schema mang phong cách PostgreSQL **để học tập**, không chứa secret thật. `credential_key` là server-generated opaque key/validated composite; không dùng raw token hay user email làm primary key hiển thị. Token ciphertext được mã hóa bằng KMS/envelope encryption, keys/permissions/retention thuộc security owner; DB backup/logs cũng phải được bảo vệ.

### 27.1. Atomic compare-and-swap khi ghi token mới

Giả sử refresh bắt đầu từ version 7:

```sql
UPDATE oauth_authorized_client_state
SET access_token_cipher = :new_access_cipher,
    refresh_token_cipher = :new_refresh_cipher,
    access_expires_at = :new_access_expiry,
    token_version = token_version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE credential_key = :key
  AND token_version = :expected_version;
```

Nếu **rows_updated=1**, caller đã thay state version 7 bằng version 8. Nếu **0**, có writer khác đi trước hoặc state đã bị revoke, phải **đọc lại** và xử lý theo policy; không overwrite blind bằng stale R7. Tuy vậy, như mục 26 nhấn mạnh: **CAS chỉ bảo vệ DB khỏi stale write, không ngăn duplicate refresh request tới IdP**.

### 27.2. Conditional invalidation

```sql
DELETE FROM oauth_authorized_client_state
WHERE credential_key = :key
  AND token_version = :observed_version;
```

Đây là minh họa `delete-if-current` cho policy được phép; khi invalid_grant đến từ attempt cũ, query sẽ không xóa version mới. Trong production, thường nên giữ audit/tombstone và soft-delete theo retention/security requirements hơn là xóa cứng không dấu vết. Không log ciphertext keys/tokens.

### 27.3. Token rotation phải ghi một transaction

Nếu OAuth response có **new access token + new refresh token**, lưu chúng **cùng một transaction**. Đừng ghi access A8 trước, refresh R8 sau rồi crash giữa chừng; có thể còn record A8/R7, khi access hết hạn lại dùng revoked R7. Nếu IdP không trả new refresh token, phải áp contract `refresh_token` có thể unchanged/omitted, **không mặc định xóa refresh token cũ** khi field absent.

## 28. Cross-pod coordination: lease + fencing + CAS, và giới hạn thực tế

Thuật toán đề xuất theo **một credential key**:

1. Caller đọc encrypted token state version V.
2. Nếu access token còn đủ expiry và scope/audience đúng → dùng; không cần lease.
3. Nếu cần refresh, tìm owner active của distributed lease theo key.
4. Một worker nhận lease có **fencing token tăng đơn điệu** và `lease_expires_at` có trần.
5. Các pods khác **đợi có giới hạn** và reread state/version, không tự gửi refresh song song.
6. Winner kiểm state version V vẫn hiện hành, gọi IdP `refresh_token=RV` đúng một lần.
7. Winner ghi new access/refresh pair với version CAS + fencing conditions; đánh dấu lease released và publish invalidation event.
8. Losers đọc lại state version V+1, sử dụng access token mới nếu hợp lệ.
9. Nếu refresh thất bại, phân biệt timeout/unknown outcome với `invalid_grant`/revocation; fail-safe hoặc reauthorize.
10. Nếu lease hết hạn giữa network call, worker cũ **không được ghi** state mới sau khi worker khác đã acquire fencing higher.

### 28.1. Pseudocode minh họa

```text
refreshIfNeeded(key):
    row = loadEncryptedState(key)
    if row.accessUsable(): return row.access

    lease = tryAcquireDistributedLease(key)
    if lease.notOwned:
        return boundedWaitThenReload(key)

    try:
        current = reloadAndDecrypt(key)
        if current.accessUsable(): return current.access

        reply = IDP.refresh(current.refreshToken)  # at-most-one by owner
        saved = CAS_update(
            key,
            expectedVersion=current.version,
            expectedFence=lease.fence,
            nextAccess=reply.accessToken,
            nextRefresh=reply.newRefreshTokenIfAny
        )
        if not saved:
            return reloadAndValidate(key)
        return reply.accessToken
    finally:
        releaseLeaseIfStillOwner(key, lease.fence)
```

Đây là **thuật toán thiết kế**, không phải source code copy/paste cho production. Nó cần lựa chọn DB isolation, lock TTL, KMS, idempotency, retry/no-retry và consistency model rõ.

### 28.2. Tại sao lease + fencing chưa bảo đảm tuyệt đối không có hai refresh POST?

Nếu Pod A đã gửi refresh POST nhưng bị mạng treo, lease hết hạn, Pod B nhận lease và cũng gửi refresh POST với R7. Fencing ngăn A ghi DB sau B, **nhưng không thu hồi HTTP request của A đã tới IdP**; IdP vẫn có thể phát token hoặc phát hiện replay. Để có near-single execution:
- Đặt refresh HTTP **strict timeout ngắn hơn lease TTL** và clock safety margin.
- Giữ lease ownership sống có kiểm soát khi request còn hoạt động; nếu phân tán/partition, vẫn có race không thể loại bỏ hoàn toàn ở client side.
- Có một **dedicated token broker/serialized refresh owner** được thiết kế với durable queue/leadership khi yêu cầu chặt.
- Ưu tiên **IdP-supported** grace/idempotency/sender-constrained mechanisms khi có.
- Chấp nhận path fail-safe/re-authorization nếu unknown outcome gây mất refresh token.
- Test network partition/crash, không tuyên bố “exactly once refresh” chỉ vì có Redis lock.

### 28.3. Khi nào không cần distributed lock?

Với `client_credentials` không có refresh token rotation, mỗi pod gửi một POST `client_credentials` gần expiry **không tự làm invalid grant** trong protocol chuẩn; nếu IdP quota cho phép, per-pod caching + jitter/bulkhead có thể đơn giản và an toàn hơn triển khai distributed locking phức tạp. Quyết định dựa token endpoint load, scopes, QPS và SLO; **không dùng distributed Redis token cache mặc định cho mọi tình huống**.

## 29. Quy tắc storage và refresh-token rotation an toàn

- Encrypt refresh tokens at rest, rotate encryption keys có migration/test/backup policy.
- Store refresh token only server-side; không đưa vào browser localStorage, URL, third-party logs hay metrics.
- Bảo vệ quyền đọc DB và KMS, audit truy cập token records.
- Client authentication tại token endpoint, TLS hostname validation, no insecure redirects.
- Bind refresh token to correct client identity/consented scope/resource; không chuyển giữa tenants.
- Khi AS hỗ trợ sender-constrained tokens mTLS/DPoP, giữ key/proof identity đúng.
- Use CAS/version, explicit leader/lease owner, bounded timeouts và conditional invalidation.
- Nếu refresh response không có new refresh token, giữ hoặc xử lý old token theo IdP contract.
- Refresh-token revocation/logout/password reset có thể đòi user reauthorization, không retry vô hạn.
- Token family replay detection có thể thu hồi family; log sanitized `auth_error=refresh_reuse_suspected`, không token value.
- Cache invalidation/pubsub event chứa **key alias/version**, không chứa access/refresh token.
- Backups/observability dump chứa ciphertext và KMS metadata cũng cần governance.
- Test rotation ở local fixture và sandbox IdP có approval; không dùng production user credentials.

### 29.1. Quyết định khi nhận invalid_grant

```mermaid
flowchart TD
    A["Refresh POST returns invalid_grant"] --> B["Reload token state/version"]
    B --> C{"Version advanced from attempted V?"}
    C -->|Yes| D["Never delete newer state; validate it"]
    C -->|No| E{"Another owner still active?"}
    E -->|Yes| F["Wait boundedly and reload; do not replay Rv"]
    E -->|No| G["Treat refresh as invalid/revoked; reauthorize per policy"]
    D --> H["Can API access with new token?" ]
    H -->|Yes| I["Continue"]
    H -->|No| G
```

Một IdP có thể revoke cả token family ngay khi phát hiện replay, nên dù DB version đã tăng, token mới cũng có thể bị từ chối. Vì vậy **version advanced không tự bảo đảm phiên mới còn hợp lệ**; đợi có hạn, xác minh với resource server/IdP theo contract, và sẵn sàng reauthorize.

## 30. Token errors, business errors và HTTP statuses là ba namespaces

Một operation có thể có:

```text
Logical operation: read invoice 42
  Step A: OAuth acquisition /token (HTTP 200, token issued)
  Step B: resource GET /invoice/42 (HTTP 401 invalid_token)
  Step C: OAuth acquisition /token (HTTP 200, token renewed)
  Step D: resource GET /invoice/42 (HTTP 200, invoice returned)
Final business outcome: SUCCESS
Actual HTTP executions: 4 (2 token + 2 resource)
```

Không ghi đây là **4 business operations** hay **HTTP 401 từ token server**. Khi token fetch timeout trước HTTP response, không có token-endpoint status; khi resource trả 401, đó không phải client-secret `invalid_client`.

| Error category | Origin/phase | Example | Action |
|---|---|---|---|
| `oauth.client_invalid` | Authorization server HTTP 401 | `invalid_client` | Fix secret/client auth |
| `oauth.scope_invalid` | Authorization server HTTP 400 | `invalid_scope` | Fix scopes |
| `oauth.refresh_invalid` | Authorization server HTTP 400 | `invalid_grant` | Rotation/revoke/re-authorize |
| `oauth.rate_limited` | Authorization server HTTP 429 | Retry-After | Bounded backoff |
| `oauth.unavailable` | Token endpoint timeout/503 | No response / 503 | SLO/bulkhead/circuit |
| `resource.token_invalid` | API HTTP 401 | Bearer `invalid_token` | Conditional renewal + once-only GET retry |
| `resource.scope_denied` | API HTTP 403 | `insufficient_scope` | No blind refresh |
| `resource.rate_limited` | API HTTP 429 | Retry-After | Business retry policy |
| `resource.unavailable` | API HTTP 503 | Server overload | Bounded eligible retry |
| `resource.unknown_outcome` | POST after body send | Read timeout | Reconcile/idempotency |
| `client.local_capacity` | Pool acquire/executor | No HTTP response | Backpressure, not OAuth refresh |
| `client.tls_failure` | Handshake | Wrong SAN/CA | Fix TLS, never trust-all |

### 30.1. Spring exception wrappers không làm mất phase

Spring RestClient có thể ném `ResourceAccessException` cho DNS/connect/read error, `HttpClientErrorException.Unauthorized` cho 401 qua `retrieve()`, hoặc client-specific wrappers. WebClient có `WebClientRequestException` và `WebClientResponseException`. Phân loại bằng HTTP response presence, typed cause và server identity. Không quăng mọi exception vào `refreshToken()` trong `catch(Exception)`.

## 31. Quan sát và SLO: token acquisition không phải request business

Đề xuất metrics do ứng dụng tự định nghĩa:

| Signal | Đơn vị và scope | Low-cardinality tags |
|---|---|---|
| `integration.operation.total` | Một final business outcome | partner, operation, outcome |
| `integration.operation.duration` | End-to-end user-visible | partner, operation |
| `oauth.token.acquisition.total` | Real token POST attempts | registration alias, grant, outcome |
| `oauth.token.acquisition.duration` | Token HTTP latency | registration alias, outcome |
| `oauth.token.cache.hit` | Cached usable token returned | registration alias |
| `oauth.token.singleflight.joined` | Callers joined an in-flight fetch | registration alias |
| `oauth.token.singleflight.started` | First caller actually sent token fetch | registration alias |
| `oauth.token.invalidation.total` | Actual version-conditional invalidations | reason enum |
| `oauth.refresh.rotation.conflict` | CAS/version/invalid_grant race | credential class alias |
| `oauth.token.http.429` | Rate limit from IdP | IdP alias |
| `resource.http.attempts` | Actual resource sends | partner, operation, status class |
| `resource.http.retry.total` | Extra eligible sends | operation, reason enum |
| `resource.http.401.invalid_token` | Bearer challenge outcomes | partner |
| `integration.secret.leak.prevented` | Policy blocked untrusted target | policy alias |

**Không** đặt raw access token, refresh token, client secret, user ID, tenant ID, full URL query hay `Exception.getMessage()` làm Prometheus label. Nếu cần truy vết một business transaction, dùng trace ID/correlation trong access-controlled logs/traces có retention, không trong time-series labels.

### 31.1. Ba chỉ số kiểm soát thundering herd

- `acquisitions_per_expiry_cycle`: nếu 50 concurrent callers cùng key và một JVM, mục tiêu **1 successful token request** cho cycle bình thường.
- `oauth.token.singleflight.joined / started`: tỷ lệ joined cao trong burst là expected coalescing.
- Token endpoint 429/503 và pending acquisition p99: nếu increased, kiểm số keys/pods, retries, rate limit.

**Không** tự đặt mục tiêu global “mỗi 5 phút chỉ có 1 token request cho cả 100 pods” khi không có distributed coordination; scope của invariant phải được công bố.

### 31.2. Trace một 401 recovery

```text
trace: business readInvoice
  operation span: readInvoice
    oauth acquire: cache hit (g7)
    resource HTTP GET: 401 invalid_token
    oauth invalidation: applied g7
    oauth acquire: token endpoint POST 200 (g8)
    resource HTTP GET: 200
  final: success
```

Span chỉ nên có `token_generation` nếu không làm lộ session/PII/cardinality, ví dụ dưới dạng event/log nội bộ; không log token contents, full `Authorization` header hay refresh body. HTTP status trên token POST và resource GET phải tách; DNS/connect timeout trước response không được đánh dấu HTTP 500/503 giả.

## 32. Thiết kế local integration harness: hai MockWebServers và mutable Clock

Để test OAuth thực mà không dùng IdP/partner thật:

```text
JUnit 5 test process
 ├─ authServer = MockWebServer on 127.0.0.1:randomPort
 │    /oauth2/token
 │    scripted replies, request counter, optional latch
 ├─ resourceServer = MockWebServer on 127.0.0.1:randomPort
 │    /v1/invoices/42
 │    scripted 200/401/403/429, request counter
 ├─ TokenCoordinator = per-key in-memory state
 │    injected MutableClock and fake Fetcher or real HTTP fetcher
 └─ PartnerInvoiceGateway = JDK HttpClient / Spring RestClient
      approved resource URL = resourceServer.url("/").toString()
```

Tách:
- **Unit tests:** fake Fetcher `CompletionStage` + injected Clock, deterministic single-flight/expiry/cancellation.
- **Integration tests:** real local HTTP token server + resource server, kiểm bytes/headers/status/attempt count và timeouts.
- **Distributed tests:** nhiều instances cùng DB/KMS mock/lease service, IdP rotating refresh stub; có controlled scheduling/crash/partition.
- **Security tests:** local HTTPS certificate SAN đúng/sai, redirect B origin, secret leakage guard.

### 32.1. Hai test HTTP origins là cố ý

Nếu bạn dùng cùng một MockWebServer cho `/oauth2/token` và resource path, sẽ khó chứng minh credential được gửi **đúng trust boundary**. Dùng hai listeners và ghi headers:
- Token server phải thấy client authentication (dummy Basic) và `grant_type`.
- Resource server chỉ thấy `Bearer`, **không** thấy client secret/refresh token.
- Nếu resource server redirect sang unapproved third listener, nó nhận **0 request** hoặc tuyệt đối không nhận protected credentials theo policy.

### 32.2. Không cần public DNS/network

Unit/integration tests chạy loopback, startup random port, deterministic clock/latch. Không sửa global `/etc/hosts`, JVM DNS cache hoặc OAuth server thật. HTTPS tests phải trust test CA/cert SAN đúng hostname; **không dùng trust-all**. All test values are fake.

## 33. Test 1 — 50 callers cùng chờ một token fetch trong một JVM

Mục tiêu của bài kiểm quan trọng nhất:

> Khi cache của **cùng key** hết hạn và 50 callers cùng cần token, **token endpoint chỉ được gọi một lần trong JVM**, miễn là fetch đầu đang chạy và coordinator không bị lỗi.

### 33.1. Fake Fetcher giữ token reply chưa hoàn thành

```java
@Test
void concurrentCallersJoinOneInFlightAcquisition()
        throws Exception {

    Instant initialTime =
        Instant.parse("2026-01-01T00:00:00Z");
    Clock clock = Clock.fixed(
        initialTime, ZoneOffset.UTC);

    AtomicInteger fetches = new AtomicInteger();
    CompletableFuture<
        SingleFlightTokenCoordinator.TokenReply> tokenReply =
            new CompletableFuture<>();

    SingleFlightTokenCoordinator tokens =
        new SingleFlightTokenCoordinator(
            key -> {
                fetches.incrementAndGet();
                return tokenReply;
            },
            clock,
            Duration.ofSeconds(30));

    var key = new SingleFlightTokenCoordinator.Key(
        "partner",
        "service:billing",
        "partner-invoice-api",
        "invoice.read",
        "tenant-A");

    ExecutorService workers =
        Executors.newFixedThreadPool(16);
    CountDownLatch start = new CountDownLatch(1);
    CountDownLatch arrived = new CountDownLatch(50);

    try {
        List<Future<CompletionStage<
            SingleFlightTokenCoordinator.Lease>>> calls =
            new ArrayList<>();

        for (int i = 0; i < 50; i++) {
            calls.add(workers.submit(() -> {
                start.await();
                CompletionStage<
                    SingleFlightTokenCoordinator.Lease> stage =
                    tokens.acquire(key);
                arrived.countDown();
                return stage;
            }));
        }

        start.countDown();
        assertTrue(arrived.await(4, TimeUnit.SECONDS));
        assertEquals(1, fetches.get());

        tokenReply.complete(
            new SingleFlightTokenCoordinator.TokenReply(
                "FAKE_ACCESS_A",
                initialTime.plusSeconds(300)));

        for (var call : calls) {
            var acquired =
                call.get(2, TimeUnit.SECONDS)
                    .toCompletableFuture()
                    .get(2, TimeUnit.SECONDS);
            assertEquals(1L, acquired.generation());
        }

        assertEquals(1, fetches.get());
    } finally {
        start.countDown();
        workers.shutdownNow();
    }
}
```

Các imports từ JUnit 5, `java.time`, `java.util` và `java.util.concurrent`; `SingleFlightTokenCoordinator` đã được khai báo ở mục 18. Đây là test logic **không cần network**; bằng chứng là `fetches==1`, không phụ thuộc tốc độ máy hoặc một `sleep(500ms)`. Nếu 50 tasks không đến kịp, test-level deadline fail rõ, không khiến test treo.

### 33.2. Test tăng 50 thành 500 không đồng nghĩa production chịu được 500

Đây chỉ chứng minh coordination. 500 request callers vẫn tiêu memory, thread pool/scheduler, overall deadline và waiting resources. Cần load test riêng để xác định bound trên worker count/HTTP operations. Không tăng max concurrent callers không kiểm soát chỉ vì token endpoint chỉ nhận một POST.

### 33.3. Cách kiểm concurrent keys

Tạo keys `A` và `B`, hai fake pending replies, 20 callers mỗi key. Assert:
- `fetches(A)==1`, `fetches(B)==1`.
- Token response A không làm hoàn thành B.
- Invalidate A không thay B.
- Authentication/tenant boundary giữa A và B vẫn giữ.
- Các keys không phải raw arbitrary user input hoặc unbounded cache entries.

## 34. Test 2 — Cache hit, expiry boundary và proactive renew

Dùng `Clock` có thể advance giả:

```java
final class MutableClock extends Clock {
    private final AtomicReference<Instant> now;
    MutableClock(Instant initial) {
        this.now = new AtomicReference<>(initial);
    }
    void advance(Duration amount) {
        now.updateAndGet(t -> t.plus(amount));
    }
    @Override public ZoneId getZone() {
        return ZoneOffset.UTC;
    }
    @Override public Clock withZone(ZoneId zone) {
        if (!ZoneOffset.UTC.equals(zone)) {
            throw new UnsupportedOperationException(
                "Test clock only supports UTC");
        }
        return this;
    }
    @Override public Instant instant() {
        return now.get();
    }
}
```

Một test sequence:

```java
@Test
void reusableTokenRenewsOnlyInsideSafetyWindow() {
    MutableClock time = new MutableClock(
        Instant.parse("2026-01-01T00:00:00Z"));
    AtomicInteger calls = new AtomicInteger();

    SingleFlightTokenCoordinator tokens =
        new SingleFlightTokenCoordinator(
            key -> {
                int n = calls.incrementAndGet();
                var reply =
                    new SingleFlightTokenCoordinator.TokenReply(
                        "FAKE_TOKEN_" + n,
                        time.instant().plusSeconds(300));
                return CompletableFuture.completedFuture(reply);
            },
            time,
            Duration.ofSeconds(30));

    var key = new SingleFlightTokenCoordinator.Key(
        "partner", "service:billing",
        "invoice-api", "invoice.read", "tenant-A");

    var first = tokens.acquire(key)
        .toCompletableFuture().join();

    time.advance(Duration.ofSeconds(269));
    var reused = tokens.acquire(key)
        .toCompletableFuture().join();

    assertEquals(1, calls.get());
    assertEquals(first.generation(), reused.generation());

    time.advance(Duration.ofSeconds(1));
    var renewed = tokens.acquire(key)
        .toCompletableFuture().join();

    assertEquals(2, calls.get());
    assertTrue(renewed.generation() > first.generation());
}
```

Boundary là `expiresAt.isAfter(now.plus(skew))`, nên đúng lúc TTL còn 30s thì token không còn được dùng, bắt đầu renew. Không cần `Thread.sleep(270s)`. Kiểm thêm token lifetime 10s/skew 30s bị reject theo lab policy, tránh vô hạn acquisition khi IdP unexpectedly trả tiny TTL.

### 34.1. Nếu failed token fetch xảy ra ngay trước expiry?

Nếu cache token vẫn usable ngoài safety window hay không? Trong **mẫu coordinator**, khi token vào safety window, acquire gọi fetch mới; nếu fetch fail, caller nhận error, **không fallback token cũ** dù nó có thể còn vài giây. Đây là lựa chọn fail-closed để tránh token hết hạn trên wire; production có thể có policy stale-while-revalidate **chỉ trong actual valid lifetime** nếu security/IdP chấp nhận và có deadline, nhưng không tự dùng token đã expired.

## 35. Test 3 — Một caller cancel không hủy token fetch chung

Một lỗi concurrency dễ gặp là trả **chính shared CompletableFuture** cho mọi callers. Caller A timeout và `cancel(true)` root future làm caller B cũng fail, dù B có deadline dài hơn.

### 35.1. Test dependent stage độc lập

```java
@Test
void oneCallerCancellationDoesNotCancelSharedFetch() {
    var reply = new CompletableFuture<
        SingleFlightTokenCoordinator.TokenReply>();

    var tokens = new SingleFlightTokenCoordinator(
        key -> reply,
        Clock.fixed(
            Instant.parse("2026-01-01T00:00:00Z"),
            ZoneOffset.UTC),
        Duration.ofSeconds(30));

    var key = new SingleFlightTokenCoordinator.Key(
        "partner", "svc", "api", "read", "tenant-A");

    CompletableFuture<SingleFlightTokenCoordinator.Lease> a =
        tokens.acquire(key).toCompletableFuture();

    CompletableFuture<SingleFlightTokenCoordinator.Lease> b =
        tokens.acquire(key).toCompletableFuture();

    assertTrue(a.cancel(true));
    assertFalse(reply.isCancelled());

    reply.complete(
        new SingleFlightTokenCoordinator.TokenReply(
            "FAKE_B",
            Instant.parse("2026-01-01T00:05:00Z")));

    assertEquals(1L, b.join().generation());
}
```

**Không** kết luận mọi cancellation đã được xử lý: underlying HTTP fetch vẫn phải có timeout/abort khi **owner quyết định** (app shutdown, global circuit, no waiters policy). Nếu token endpoint đã nhận rotating refresh request, cancellation không đảm bảo AS chưa cấp token mới — unknown outcome cần xử lý theo contract.

## 36. Test 4 — 401 đến muộn không xóa token generation mới

### 36.1. Test compare-and-invalidate

```java
@Test
void stale401MustNotInvalidateNewGeneration() {
    MutableClock time = new MutableClock(
        Instant.parse("2026-01-01T00:00:00Z"));
    AtomicInteger tokenRequests = new AtomicInteger();

    var tokens = new SingleFlightTokenCoordinator(
        key -> {
            int n = tokenRequests.incrementAndGet();
            return CompletableFuture.completedFuture(
                new SingleFlightTokenCoordinator.TokenReply(
                    "FAKE_" + n,
                    time.instant().plusSeconds(300)));
        },
        time, Duration.ofSeconds(30));

    var key = new SingleFlightTokenCoordinator.Key(
        "partner", "svc", "api", "read", "tenant-A");

    var old = tokens.acquire(key)
        .toCompletableFuture().join();

    time.advance(Duration.ofSeconds(270));
    var fresh = tokens.acquire(key)
        .toCompletableFuture().join();

    // Response 401 từ request cũ tới sau.
    tokens.invalidateIfCurrent(key, old);

    var stillFresh = tokens.acquire(key)
        .toCompletableFuture().join();

    assertEquals(fresh.generation(),
        stillFresh.generation());
    assertEquals(2, tokenRequests.get());
}
```

Nếu dùng `cache.clear()` vô điều kiện, test trên sẽ thấy `tokenRequests==3`, tức bug. Trong thực tế, 401 từ bearer access token đã revoked có thể đòi refresh ngay cả khi expiry chưa tới; test `invalidateIfCurrent(key,fresh)` rồi `acquire(key)` phải tạo g3 và **không giữ stale g2**.

### 36.2. HTTP test end-to-end cho invalid_token

Dùng token stub trả `FAKE_A` rồi `FAKE_B`; API stub trả:
1. HTTP 401 `WWW-Authenticate: Bearer error="invalid_token"` khi nhận A.
2. HTTP 200 khi nhận B.

Assert **token endpoint count=2**, **resource count=2**, cuối cùng API success và cả hai resource requests đi **approved origin**. Nếu API trả 401 lần thứ hai, gateway **phải dừng**; không gọi token endpoint lần ba cho cùng operation. Test 401 không có expected Bearer challenge không tự refresh, theo contract.

### 36.3. Một bug khi 401 đến trước token cache update

Nếu token refresh đang in-flight và request old token nhận 401, `invalidateIfCurrent` có thể đánh dấu old cache null trong lúc `slot.flight` vẫn pending. Caller `acquire` sẽ **join existing flight** thay vì tạo một flight thứ hai. Đó là bất biến cần test khi ép thứ tự events bằng `CompletableFuture`/latch, không dùng random sleep.

## 37. Test 5 — 403 insufficient_scope không làm token fetch tăng

Một API stub có:
```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="invoice.read"
```

Kỳ vọng:
- Caller nhận terminal authorization error, không tự nâng scope.
- Token endpoint **không** bị gọi lại chỉ vì 403.
- Resource request count=1 cho operation này (trừ application retry policy nào đó sai, test phải bắt).
- Business outcome thuộc `forbidden/insufficient_scope`, không phải `oauth.token_expired`.
- Logs chỉ ghi `error_type=resource_scope_denied`, không raw token/headers.
- Không gửi request sang scope khác/registration khác để “thử quyền” khi user chưa được cho phép.

**Bài nâng cao:** resource API trả 401 không có Bearer challenge nhưng body là HTML login từ SSO proxy. Client phải phân loại origin/content-type/config, không tự coi đó là token expiry. Đây là cách tìm sai endpoint/gateway policy thay vì thổi token requests.

## 38. Test 6 — token endpoint 429/503 và recovery sau failed flight

Dùng fake Fetcher có lần đầu completeExceptionally:

```java
@Test
void failedFlightCanRecoverOnLaterAcquire() {
    AtomicInteger attempts = new AtomicInteger();
    Instant now = Instant.parse("2026-01-01T00:00:00Z");

    var tokens = new SingleFlightTokenCoordinator(
        key -> {
            if (attempts.incrementAndGet() == 1) {
                return CompletableFuture.failedFuture(
                    new IllegalStateException(
                        "Simulated IdP unavailable"));
            }
            return CompletableFuture.completedFuture(
                new SingleFlightTokenCoordinator.TokenReply(
                    "FAKE_SUCCESS",
                    now.plusSeconds(300)));
        },
        Clock.fixed(now, ZoneOffset.UTC),
        Duration.ofSeconds(30));

    var key = new SingleFlightTokenCoordinator.Key(
        "partner", "svc", "api", "read", "tenant-A");

    assertThrows(CompletionException.class,
        () -> tokens.acquire(key)
            .toCompletableFuture().join());

    var fresh = tokens.acquire(key)
        .toCompletableFuture().join();

    assertEquals(2, attempts.get());
    assertEquals(1L, fresh.generation());
}
```

Ở đây failed flight được clear, lần sau có thể recover. **Không phải khuyến nghị retry ngay sau 503 trong production.** Một token endpoint fail đồng loạt ở 1000 keys có thể gây retry storm nếu mọi caller instantly retry; thêm backoff/jitter/bulkhead/Retry-After/circuit breaker và policy cache negative `retryNotBefore` có giới hạn. Đừng ghi rejected future mãi hoặc cache `null` như token valid.

### 38.1. Test 429 Retry-After

IdP trả 429 với `Retry-After`. Nếu remaining operation budget nhỏ hơn wait, fail bounded. Nếu đủ, lên lịch một attempt theo IdP policy, cùng key callers vẫn coalesce, không mỗi caller tạo một timer rồi bắn HTTP request riêng. Kiểm:
- Token endpoint actual request counts.
- No raw credential in log.
- Jitter không làm vượt business deadline.
- Cancellation của tất cả callers tùy owner policy không tạo orphaned infinite request.
- CircuitBreaker local không làm mất token đã cached và still usable.

### 38.2. Test invalid_client/invalid_scope

Fake token endpoint trả 401 `{"error":"invalid_client"}` hoặc 400 `{"error":"invalid_scope"}`. **Không retry** tự động, không xóa token của registration khác, không log body nếu có secret; alert owner để sửa credential/scope. Nếu client secret đã rotate, reload approved secret theo lifecycle thay vì gửi password cũ vô hạn.

## 39. Test 7 — refresh-token rotation race giữa hai pods

Một fake rotating IdP giữ `currentRefreshToken="R7"`:
- POST R7 đầu tiên → sinh `A8,R8`, R7 invalidated.
- POST R7 thứ hai → `invalid_grant` và theo **chính sách test fixture** có thể revoke token family.

### 39.1. Scenario không có cross-pod coordination (expected failure)

```text
t0 DB version 7, refresh R7
t1 Pod A reads V7/R7
t2 Pod B reads V7/R7
t3 A POST R7 → receives A8/R8
t4 B POST R7 → invalid_grant (possible reuse detection)
t5 A CAS writes V8/A8/R8
t6 B conditional delete WHERE version=7 → 0 rows
```

CAS **ngăn xóa row V8** nhưng **không ngăn IdP nhận R7 hai lần**; nếu IdP revoke family, token A8/R8 trong DB có thể vẫn unusable. Test phải phân biệt hai hiệu ứng.

### 39.2. Scenario có serialized refresh owner

1. A acquire per-key distributed lease/fencing, B wait boundedly.
2. A reread DB V7, sends exactly one POST R7, atomically saves V8/A8/R8.
3. A releases lease; B rereads V8 và dùng A8.
4. **Assert IdP refresh count=1**, DB version=8, B không gọi R7.
5. Force A crash **before IdP POST**: B may take over after lease TTL.
6. Force A crash **after IdP accepted R7, before DB commit**: expect **unknown outcome**, fail-safe/re-authorize path; don't claim R7 can be safely retried.
7. Force network partition + lease expiry: discuss possibility of duplicate POST despite fencing and server replay detection.
8. Test invalid_grant from obsolete version does not delete newer row.

### 39.3. IdP grace/rotation semantics thay theo sản phẩm

Một IdP có grace period cho cùng refresh token, một IdP revoke family ngay; một IdP phát lại cùng refresh response trong grace; không suy mọi behavior từ RFC. Lab cần mô tả fake IdP chính xác và nếu triển khai production, theo chính contract issuer. **Không** hướng dẫn bỏ replay detection hoặc giữ refresh tokens mãi để “giảm lỗi race”.

## 40. Test 8 — bảo vệ bí mật và origin khi redirects/SSRF

Tạo thêm third local server `evilSink` giả lập unapproved origin:

```text
authServer      : /oauth2/token
resourceServer  : /v1/invoices/42
evilSink        : /collect
```

Các assertions:

- Token server nhận client authentication **chỉ ở /token**; resource server/evilSink không thấy `client_secret`/`Proxy-Authorization`.
- Resource server nhận `Authorization: Bearer FAKE_A`; token server không thấy bearer gắn nhầm.
- Resource server trả 302 `Location` trỏ evilSink; gateway **không follow** hoặc blocked by destination policy, evilSink request count=0.
- Nếu redirect same-origin được phép theo contract, vẫn phải bounded redirect count và method/secret scope validated.
- TLS negative test wrong SAN/CA **FAIL**, không dùng trust-all để fake xanh.
- User-supplied `invoiceId` chứa `../`, `?`, `#` hoặc encoded slash bị reject/encode, không biến thành arbitrary URL.
- Response/exception/logging/tracing không chứa `FAKE_A`, `FAKE_REFRESH_R7`, client secret hoặc raw Authorization headers (kể cả trong test log).
- Token values không được xuất hiện trong `toString()` của cache/model; `Lease.toString()` phải REDACTED.
- Metrics chỉ có `partner=invoice`/`grant=client_credentials`, không token/tenant ID/raw callback URL.

### 40.1. Không chỉ unit-test hostname validation

Kiểm real HTTP client redirect/proxy behavior: một allowlist ở tầng business có thể bị bypass bởi absolute `uri(...)` hoặc HTTP redirect. Kết hợp approved destination policy và network egress; token scope/audience không đủ để bảo vệ bí mật nếu bearer bị gửi sang attacker-controlled HTTPS host.

### 40.2. Fake credentials cũng nên được redacted

Trong fixture `FAKE_A` không là secret thật, nhưng test framework có thể bật logging full HTTP traffic mặc định. Điều đó tạo thói quen nguy hiểm khi copy config sang production. Test logging appender/redactor để bảo đảm `Authorization`, `Cookie`, `client_secret` và refresh payload bị ẩn.

## 41. Ma trận kiểm thử bắt buộc: hành vi, HTTP counts và state

Mỗi test phải ghi **điều kiện đầu**, **HTTP requests thực đã đến stub**, **token state/version** và **final outcome**. Mã `expectError()` không xác định đúng phase là chưa đủ.

| Test ID | Điều kiện | Kỳ vọng quan sát được |
|---|---|---|
| CC-01 | Cache rỗng, GET đầu tiên | Token POST=1, API GET=1, final 200 |
| CC-02 | GET tiếp theo khi token còn hạn | Token POST không tăng, API GET thêm 1 |
| CC-03 | Clock đến `expiry - skew - 1s` | Cache hit, token POST không tăng |
| CC-04 | Clock đến `expiry - skew` | One new token request, generation tăng |
| CC-05 | 50 callers same key, stalled token response | Exactly one in-flight token POST per JVM |
| CC-06 | 50 callers same key, token response xong | All see same token generation |
| CC-07 | Two distinct registration/tenant keys | Separate token acquisitions; no leakage |
| CC-08 | Token expires_in shorter than skew | Reject short-lived token; no busy loop |
| CC-09 | Token response missing token_type | Schema violation, no cache |
| CC-10 | Token response wrong token_type | Reject unsupported token type |
| CC-11 | access_token missing/blank | Fail, never send resource API |
| CC-12 | expires_in malformed/negative | Fail, no cache |
| CC-13 | One caller cancel during shared fetch | Other callers still complete |
| CC-14 | Token fetch fails once then recovers | Flight cleared, later eligible acquisition succeeds |
| CC-15 | Token endpoint 429 + Retry-After | Bounded wait, no storm |
| CC-16 | Token endpoint 503 repeatedly | Circuit/budget and fail closed |
| CC-17 | Token endpoint invalid_client | Fail-fast; no repeat auth attempts |
| CC-18 | Token endpoint invalid_scope | Fail-fast; configuration error |
| CC-19 | Token endpoint timeout before response | Typed token transport error, no fake 503 |
| CC-20 | Resource API 401 Bearer invalid_token | Conditional invalidation, max 1 GET retry |
| CC-21 | Second resource GET also 401 | Terminal auth failure, no recursion |
| CC-22 | 401 arrives from old generation | Does not invalidate newer cached token |
| CC-23 | 401 without expected Bearer challenge | No blind renewal |
| CC-24 | Resource API 403 insufficient_scope | No token reacquisition |
| CC-25 | Resource API 429 | Business retry policy independent from OAuth |
| CC-26 | Resource API 503 | Eligible bounded retry only |
| CC-27 | Resource POST unknown outcome | No automatic duplicate write |
| CC-28 | Invalid invoiceId path traversal | Reject before HTTP send |
| CC-29 | Redirect to unapproved origin | Blocked; no bearer/token secret leaked |
| CC-30 | Wrong TLS SAN/CA at API | TLS failure, no HTTP response |
| CC-31 | Wrong TLS SAN/CA at IdP | Acquisition fails securely |
| CC-32 | Resource API returns 200 bad JSON | Business decode/validation error |
| CC-33 | GET success with missing required field | Typed schema failure; not silent 200 |
| CC-34 | Cached token for tenant A used by tenant B | Test must fail if leaked |
| CC-35 | Client registration scopes differ | Keys isolated; correct access rights |
| CC-36 | Token acquisition shared among 1000 distinct keys | Global rate limiter/bulkhead prevents storm |
| CC-37 | 50 requests cancel in backoff | No unbounded delayed sends |
| CC-38 | No active subscriber to reactive Mono | No HTTP token/resource fetch |
| CC-39 | Two subscriptions to cold resource flow | Request counts reflect subscriptions |
| CC-40 | WebFlux handler accidentally calls block() | NonBlocking test fails before release |
| ROT-01 | One refresh R7 → R8 | Atomically store access/refresh pair version 8 |
| ROT-02 | Two pods read R7 without lock | Reproduction of duplicate refresh + invalid_grant |
| ROT-03 | Version 7 stale delete after version 8 write | CAS prevents deletion of version 8 |
| ROT-04 | Two pods serialized by key | Exactly one refresh POST under normal conditions |
| ROT-05 | Winner crashes before token POST | Bounded takeover may reacquire |
| ROT-06 | Winner crashes after IdP rotation before DB commit | Unknown outcome; fail-safe/reauthorize |
| ROT-07 | Lease expires during outstanding network POST | Fencing protects DB but cannot prevent IdP duplicate |
| ROT-08 | IdP detects reused refresh token | Family may revoke; do not retry old R7 |
| ROT-09 | Refresh response omits new refresh token | Retain/handle old according to IdP contract |
| ROT-10 | KMS decrypt/DB CAS fails | No plaintext logs or state corruption |
| OPS-01 | Logs/traces include a fake token marker | Redaction test detects leak |
| OPS-02 | Metrics tenant/token value included in labels | Static/dynamic tag audit fails |
| OPS-03 | Changed host via absolute URI | Egress guard denies before send |
| OPS-04 | Auth token issued to wrong audience | Client doesn't send to unrelated API |
| OPS-05 | Client secret rotated | Authorized client lifecycle responds per policy |
| OPS-06 | TLS/proxy change breaks IdP | Correct phase classification/runbook |
| OPS-07 | 20 GET callers under token endpoint outage | Bounded waiting and p99 |
| OPS-08 | Huge token response body | Bounded decoder rejects without OOM |
| OPS-09 | Application shutdown during acquisition | Graceful bounded cleanup |
| OPS-10 | Client credentials across 10 pods | Document max 10 local flights; rate limit permits |

### 41.1. Giá trị kiểm thử phải đo ở đúng origin

Hai HTTP counters riêng:
- `authServer.getRequestCount()` = số token endpoint HTTP requests **thực**.
- `resourceServer.getRequestCount()` = số API requests **thực**.

Một operation có thể tạo một hoặc hai resource requests khi 401 invalid_token; token fetch có thể độc lập. Đừng assert `totalHttpRequests==businessOperations` trừ khi hợp đồng thực sự như vậy. Việc tạo `OAuth2AuthorizeRequest` hoặc `Mono` chưa chắc tạo network send; chỉ gọi khi code thực sự execute/subscribe.

### 41.2. Race tests bắt buộc có kiểm soát thứ tự

Dùng `CountDownLatch`, `CompletableFuture`, `CyclicBarrier` đúng số worker, mutable Clock và script HTTP stub. Tránh:
- `Thread.sleep(200)` để hy vọng 50 requests chạy cùng lúc.
- Barrier 50 parties nhưng executor chỉ có 16 threads (deadlock).
- Assert `pending==0` ngay microsecond sau cancel (network cleanup async).
- Tests không có upper bound khiến CI treo.
- Dùng global static fake token state không reset giữa tests.
- Dùng production IdP/partner để cố tình tạo duplicate refresh.

## 42. Tổ chức bài thực hành theo mốc có thể đánh giá

### 42.1. Mốc M1 — OAuth client đúng chuẩn

**Đầu vào:** registration `partner`, fake token endpoint response 200 `expires_in=300`.

**Yêu cầu:** tạo Spring OAuth2 client registration + manager hoặc custom JDK fetcher; gọi đúng HTTPS token endpoint, đúng grant/body/client auth và chỉ Bearer tới API.

**Bằng chứng PASS:** hai local servers ghi request; token server nhận fake Basic, resource server nhận Bearer; 1 token POST + 1 API GET; không lộ credentials trên URL/log.

**Lỗi thường gặp:** resource server nhận client secret; HTTP GET chứa `?access_token`; uses wrong grant; tạo HttpClient mới mỗi request.

### 42.2. Mốc M2 — Cache, expiry và scopes

**Đầu vào:** same key gọi hai lần; clock giả tiến sát expiry; second key tenant B.

**Yêu cầu:** reuse khi còn valid, renew trước expiry, token key isolation và validate response fields.

**Bằng chứng PASS:** request count=1 trước boundary, =2 khi đến `expiry - skew`; tenant B không nhận A token; negative TTL/blank token fail.

**Lỗi thường gặp:** cache token theo hostname, sử dụng token expired, record toString log token, không validate `expires_in`.

### 42.3. Mốc M3 — 50 concurrent callers / một JVM

**Đầu vào:** `CountDownLatch` mở 50 callers, fetcher trả pending `CompletableFuture`.

**Yêu cầu:** single-flight per key, mọi caller join, một caller cancel không hủy toàn flight, clear failed flight.

**Bằng chứng PASS:** fetch-count=1 trước completion; tất cả không-cancelled callers dùng cùng generation; sau first failure later request can recover; two distinct keys chạy độc lập.

**Lỗi thường gặp:** network call bên trong `synchronized`; dùng một lock toàn công ty; trả shared root future cho caller cancel; giữ failed future mãi.

### 42.4. Mốc M4 — 401 / 403 và retry đúng scope

**Đầu vào:** resource API trả scripted 401 Bearer invalid_token rồi 200, sau đó 403 insufficient_scope.

**Yêu cầu:** invalidate-if-generation, exactly-one GET replay, không lặp 401 forever; 403 không refresh.

**Bằng chứng PASS:** 401→200: token POST=2, resource GET=2; stale 401 không xóa new token; 403: token count không tăng; response 401 thứ hai terminal.

**Lỗi thường gặp:** xóa cache vô điều kiện, retry mọi 4xx, xoay token cho 403, thêm backoff retry ở cả interceptor và gateway.

### 42.5. Mốc M5 — resilience và bảo mật

**Đầu vào:** token endpoint 429, 503, timeout; redirect resource sang unapproved host; wrong TLS cert.

**Yêu cầu:** per-origin timeout/deadline, bounded retry budget, log redaction, allowlist+egress, TLS verification, no side-effecting POST blind retry.

**Bằng chứng PASS:** typed error categories, token/resource request counts, resource endpoint/evilSink no token leak, latency bounded, tests fail securely on wrong CA/SAN.

**Lỗi thường gặp:** trust-all, unlimited retry, oversized response buffering, HTTP 503 giả cho connect failures, leaked Authorization header.

### 42.6. Mốc M6 — distributed refresh rotation (nâng cao)

**Đầu vào:** DB row V7/R7, 2 pods, fake rotating IdP. Winner/loser scheduling có kiểm soát.

**Yêu cầu:** lease/fencing/CAS, save access+refresh pair atomic, losers reread version, invalid_grant không delete new version; documented unknown-outcome path.

**Bằng chứng PASS:** dưới normal serialization, chỉ một refresh POST và state V8; dưới crash-after-IdP-rotation phải **fail-safe/reauthorize**, không báo false success; replay detection không bị tắt.

**Lỗi thường gặp:** Redis lock TTL nhỏ hơn refresh HTTP timeout, blind DB update, delete-if-any-invalid_grant, retry R7 after unknown outcome.

### 42.7. Mốc M7 — quan sát, tài liệu vận hành và rollback

**Đầu vào:** một đợt thử 100 operations gồm healthy, 401, 429, 503 và slow token endpoint.

**Yêu cầu:** dashboard operation vs token acquisitions vs API sends, low-cardinality tags, runbook, sandbox/no-secret safeguards.

**Bằng chứng PASS:** mô tả được số business successes, cache hits, joined flights, actual token POSTs, resource retries, p95/p99, auth errors và safe recovery; một rollout flag/cấu hình có rollback.

## 43. Thang chấm điểm đề nghị (100 điểm)

| Nhóm | Điểm | Phải chứng minh |
|---|---:|---|
| Đúng OAuth flow/grant, client auth và trust boundaries | 15 | `client_credentials` acquisition, Bearer API, không dùng refresh_token sai |
| Spring/JDK integration + safe HTTP configuration | 10 | Actual backend, fixed origins, TLS/timeout, bean lifecycle |
| Cache key/expiry/skew/validation | 15 | No stale tokens, no cross-tenant/scope reuse |
| Per-key single-flight + cancellation/failure race | 20 | 50 callers → one fetch, failed flight recovers, caller cancel independent |
| 401 invalid_token vs 403 insufficient_scope | 10 | Generation-safe invalidate, max one GET retry, no blind 403 refresh |
| Resilience/deadlines/no unsafe POST retry | 10 | Budget/backoff/idempotency/no storms |
| Automated tests and evidence | 10 | Local two-server counts, clock/latch, negative tests |
| Security/observability/runbook | 10 | No secret leakage, origin validation, metrics and rollback |
| **Tổng** | **100** | |

**Mốc nâng cao M6** được chấm như phần bonus/extension tách biệt nếu lớp đang học machine-to-machine: có thể +15 điểm thưởng hoặc thay module concurrency hiện tại theo yêu cầu giảng viên. Không phạt người học vì `client_credentials` không có refresh token — đó là đúng giao thức. Nếu lớp dành cho user-delegated OAuth, giáo viên có thể chuyển tỷ trọng sang M6 nhưng phải ghi rõ cơ chế issuer.

### 43.1. Ngưỡng PASS bắt buộc về bảo mật

Dù tổng điểm cao, coi bài **chưa đạt** khi:
- Lộ client secret/refresh token/Authorization sang origin khác.
- Disable TLS hostname verification/trust chain cho production path.
- Tái sử dụng token của tenant/user khác.
- Retry POST gây double side effects hoặc refresh-token reuse không kiểm soát.
- Ghi raw token vào log/metrics/query string.
- Blind refresh/reauthorize khi 403 `insufficient_scope`.

### 43.2. Bonus có giá trị học thuật

- Token broker per key có backpressure và fairness giữa tenants.
- Distributed lease fencing + crash/partition injection có documented limits.
- Sender-constrained access token (mTLS/DPoP) theo IdP contract.
- Virtual clock tests kèm deterministic scheduling.
- OpenTelemetry traces cho token acquisition vs resource attempt without secret leak.
- Fault injection đo p99 under 429/503 và network partition.
- Explicit threat model/ADR cho custom token cache vs framework manager.

## 44. Những anti-pattern thường gặp khi phối hợp token

1. **Mọi request tự POST token endpoint.** Tạo thundering herd và 429.
2. **Client credentials luôn được cấp refresh token.** RFC 6749 khuyến cáo ngược lại.
3. **Gọi refresh_token grant dù không có refresh token.** Không đúng flow.
4. **Dùng password grant mới để dễ test.** Không phù hợp OAuth security best current practice.
5. **Gắn access token vào query string.** Dễ lộ qua logs/referrers.
6. **Gửi client_secret cho resource server.** Sai trust boundary.
7. **Lưu refresh token trong browser localStorage.** Rủi ro exfiltration.
8. **Dùng HTTP không TLS ngoài local controlled test.** Bearer credentials dễ bị đánh cắp.
9. **Tắt hostname verification cho test production.** Che security regression.
10. **Đồng nhất client_id với access token.** Hai loại credential khác nhau.
11. **Coi token_type bất kỳ đều là Bearer.** Phải validate.
12. **Không kiểm expires_in numeric/positive.** Có thể cache sai.
13. **Đợi token hết hạn chính xác rồi mới renew.** Clock/network skew gây 401.
14. **Skew dài hơn lifetime mà không xử lý.** Tạo fetch loop.
15. **Dựa JWT exp decode không verify để cấp quyền ở client.** Không thay IdP/resource validation.
16. **Cho rằng mọi access token là JWT.** Token opaque vẫn hợp lệ.
17. **Cache token theo mỗi host.** Quên scope/audience/tenant/client identity.
18. **Cache token theo raw untrusted user key.** Cross-tenant abuse và unbounded growth.
19. **Dùng global lock chung tất cả registrations.** Một IdP chậm chặn others.
20. **Giữ synchronized trong HTTP token fetch.** Hold lock lâu, deadlock/latency.
21. **Dùng ConcurrentHashMap tự là single-flight.** Thread-safe map không ngăn hai network calls nếu logic check-then-act sai.
22. **Trả shared root CompletableFuture.** Một caller cancel ảnh hưởng mọi callers.
23. **Cache failed future vĩnh viễn.** Hệ thống không recover.
24. **Retry token endpoint vô hạn ngay sau 503.** Khuếch đại outage.
25. **Không rate-limit tổng số token keys.** Per-key singleflight không bảo vệ 1000 keys.
26. **Dùng RestClient baseUrl làm security allowlist.** Absolute URI có thể bypass.
27. **Auto-follow 302 sang origin khác với bearer.** Có thể leak token.
28. **Ghi Authorization header trong HTTP debug logs.** Token bị lộ.
29. **Dùng record có accessToken mặc định toString.** Lộ token trong log.
30. **401 nào cũng là expired token.** Có thể gateway login, wrong origin hoặc config.
31. **403 insufficient_scope thì refresh cho tới khi thành công.** Không tăng quyền.
32. **401 từ token endpoint giống 401 Bearer resource server.** Khác identity và sửa lỗi.
33. **Token endpoint invalid_client retry đến khi quá tải.** Cần sửa secret/client auth.
34. **Refresh-token invalid_grant luôn do người dùng đổi mật khẩu.** Có thể rotation race/revoke.
35. **Không đếm token POST requests.** Không thấy thundering herd.
36. **Gọi cache.clear() khi một stale 401 đến.** Xóa token generation mới.
37. **JWT scopes/audience có thể dùng xuyên mọi API.** Scope/issuer/resource binding quan trọng.
38. **Dùng auth interceptor và tự gắn Bearer cùng lúc.** Hai owners có thể conflict.
39. **Spring AuthorizedClientManager luôn distributed single-flight.** Không thể mặc định.
40. **Nhiều pods cùng refresh rotating token không sao vì DB CAS.** IdP đã thấy duplicate.
41. **Redis lock chắc chắn exactly-once remote refresh.** Network partition vẫn tạo unknown outcome.
42. **Lease expired thì request cũ bị AS hủy.** Không.
43. **Fencing token ngăn duplicate POST ở IdP.** Chỉ bảo vệ DB stale writes.
44. **Refresh response có new access token nhưng commit refresh token sau.** Crash gây state không nhất quán.
45. **Một token family bị reuse mà cứ thử R7 lại.** Có thể revoke family thêm.
46. **Nếu CAS row updated=0, cứ overwrite mạnh.** Stale writer làm mất newer state.
47. **invalid_grant từ V7 nên xóa V8 mới.** Phải conditional invalidation.
48. **Refresh token mất do timeout thì chắc R7 còn dùng được.** Unknown outcome.
49. **Một future timeout nghĩa remote POST chưa commit.** Không.
50. **Đăng nhập lại là fix mặc định cho machine-to-machine client_credentials.** Không cần user login.
51. **Tạo manager/HttpClient mới mỗi request.** Mất reuse và tăng sockets/tokens.
52. **Dùng WebFlux block() để lấy token.** Chặn event loop.
53. **subscribe() thủ công rồi lấy token từ AtomicReference ngay.** Race.
54. **Một Flux cold chỉ execute token request một lần dù subscribe hai lần.** Phụ thuộc caching/manager.
55. **Lưu token vào Prometheus label để debug.** Security leak/cardinality.
56. **Đếm HTTP attempts làm business SLO denominator.** Một operation có thể nhiều sends.
57. **HTTP 401 được ghi thành 500 từ token endpoint.** Sai origin/status.
58. **Có HTTP 200 nghĩa token dành cho đúng audience.** Resource server có thể reject sau.
59. **Test mock method send là đã kiểm TLS/redirect.** Không có real network.
60. **Test Thread.sleep bảo đảm race order.** Flaky.
61. **Cancel một waiter phải hủy token fetch của cả nhóm.** Không mặc định.
62. **Refresh đúng khi local clock expired mà không xét skew.** Dễ gửi stale token.
63. **Chỉ cần một test với một tenant.** Bỏ sót isolation.
64. **Retry 401 cho POST luôn an toàn.** Unknown outcome/idempotency.
65. **Server trả 429 thì bắn retry cùng lúc khi Retry-After qua.** Cần jitter/rate limit.
66. **Không cần timeout cho OAuth token HTTP client.** Pending callers có thể treo.
67. **Lấy tất cả scopes để đỡ thiếu quyền.** Vi phạm least privilege.
68. **Không cần kiểm AS issuer/trust vì token là opaque.** Vẫn phải trust đúng AS và TLS.
69. **All token caches phải dùng distributed Redis.** Complexity có thể không cần với client credentials.
70. **Bài hoàn tất khi một request trả 200.** Cần concurrency/failure/security evidence.

## 45. Checklist đưa bài làm lên môi trường tích hợp an toàn

### 45.1. OAuth registration và protocol

- [ ] Xác nhận grant dùng `client_credentials` hay user-delegated `authorization_code`, không trộn.
- [ ] `client_credentials` không tự yêu cầu `refresh_token`.
- [ ] Authorized client credentials được lưu từ secret manager, không hardcode.
- [ ] Token URI/issuer/resource URI là approved HTTPS origins.
- [ ] Token request dùng form encoding đúng, client auth đúng `client_secret_basic`/private_key_jwt/mTLS.
- [ ] Scope là least privilege, resource/audience restrictions đúng.
- [ ] Token response `token_type`, `access_token`, `expires_in` được validate.
- [ ] Token response size bounded, cache-control/no-store không bị hiểu nhầm.
- [ ] Token expired/revoked không được dùng lại theo policy.
- [ ] Không đọc JWT raw claims từ opaque token hoặc bypass resource server validation.
- [ ] Với user-delegated flow, auth code + PKCE và allowed redirect URIs.
- [ ] Refresh token nếu có phải bound client/scope/resource và được lưu an toàn.
- [ ] Không dùng password grant/implicit cho ứng dụng mới.

### 45.2. Coordination, concurrency và storage

- [ ] Có token cache key phản ánh registration/principal/audience/scopes/tenant.
- [ ] Token cache isolation qua users/tenants/credential profiles được test.
- [ ] Có `expiresAt > now + safetyWindow` và leeway hợp lý với token TTL.
- [ ] Có injected Clock test expiry boundary, NTP/skew assumptions documented.
- [ ] Local in-flight coalescing chỉ một HTTP token POST cho key trong JVM.
- [ ] Cancel một waiter không cancel shared fetch của callers khác.
- [ ] Flight được clear sau success/failure, không cache failed future mãi.
- [ ] Có bounded number of keys/eviction hoặc controlled registration set.
- [ ] Token endpoint global/per-registration rate limiter/bulkhead.
- [ ] Backoff/jitter/deadline khi IdP transient 429/503.
- [ ] 401 chỉ invalidate generation thực bị từ chối.
- [ ] Spring manager caching behavior đã test dưới concurrency; không assume atomic.
- [ ] Nếu multiple pods, scope của invariant được công bố.
- [ ] Nếu rotating refresh token, serialized refresh owner + CAS/versioning.
- [ ] Distributed lock TTL, fencing và partition/unknown-outcome limitations được review.
- [ ] Access+refresh token pair được persist atomically, encrypted at rest.
- [ ] Nếu `invalid_grant` từ stale version, conditional invalidation.
- [ ] Có reauthorization/recovery path nếu refresh token family revoked.

### 45.3. HTTP client và retry policy

- [ ] Resource gateway chỉ xây relative paths dưới approved base URL.
- [ ] Egress/SSRF policy không bị bypass bởi absolute URI/redirect.
- [ ] No automatic cross-origin bearer forwarding.
- [ ] TLS CA/SAN verified, no trust-all.
- [ ] mTLS/DPoP nếu dùng có sender key/cert binding đúng.
- [ ] Token HTTP client và resource HTTP client có timeout/pool/budget riêng theo dependency.
- [ ] Per-phase lease/connect/read/overall deadlines có test.
- [ ] Resource GET 401 invalid_token có bounded one-time recovery theo contract.
- [ ] Resource 403 insufficient_scope không trigger refresh mù.
- [ ] Token endpoint invalid_client/invalid_scope fail-fast.
- [ ] Token endpoint invalid_grant không retry rotating refresh token mù.
- [ ] Không nhân Apache/Resilience4j/Spring/proxy retries vô hạn.
- [ ] Business POST side effect có idempotency/reconciliation/unknown-outcome policy.
- [ ] HTTP 429 Retry-After được tôn trọng trong remaining deadline.
- [ ] Response body được consume/close và bounded.
- [ ] WebClient reactive code không `block()`/JDBC trên event loop.
- [ ] OAuth authorized client manager/RestClient/WebClient có lifecycle owner.
- [ ] Không new HttpClient/manager/provider mỗi inbound request.

### 45.4. Test suite, CI và vận hành

- [ ] Có local hai origins auth/resource + third evilSink.
- [ ] 50 concurrent callers cùng key → exactly one token fetch/JVM.
- [ ] Token reuse và expiry/skew boundary tests.
- [ ] Two tenant keys cùng lúc không chia token hoặc 401 invalidation.
- [ ] 401 g7 đến sau cache g8 không xóa g8.
- [ ] 401 lần thứ hai terminal; không infinite loop.
- [ ] 403 insufficient_scope không thêm token POST.
- [ ] One caller cancellation giữ flight của các callers khác.
- [ ] Failed acquisition không gây permanent broken cache.
- [ ] Token HTTP 429/503/timeouts có bounded budgets, typed errors.
- [ ] HTTPS wrong CA/SAN tests fail chắc chắn.
- [ ] Redirect cross-origin no token leakage.
- [ ] Token values bị redacted trong logs/traces/toString.
- [ ] Mock tests ghi auth/resource request count và identity.
- [ ] Refresh token rotation test có 2 pod owners, CAS, lease/partition/crash.
- [ ] CI tests không gọi IdP/partner production hoặc dùng secret thật.
- [ ] Low-cardinality metrics và business SLO tách khỏi HTTP attempts.
- [ ] Thread/resource cleanup sau cancel/timeout được verify.
- [ ] On-call runbook và rollback/re-authorization owners rõ.
- [ ] Schema/API/version compatibility của Spring Security được khóa bằng BOM.
- [ ] Security review chấp thuận custom token cache nếu không dùng framework manager.
- [ ] Có postmortem test/regression khi từng incident được sửa.

## 46. Runbook: OAuth token acquisition đồng loạt lỗi trên production

```mermaid
flowchart TD
    A["Alert: resource API 401 / token endpoint 429 / p99 high"] --> B["Identify token grant and actual client backend"]
    B --> C{"Failure from AS /token or resource API?"}
    C -->|Auth server| D{"HTTP status / typed exception?"}
    C -->|Resource| E{"401 invalid_token vs 403 insufficient_scope?"}
    D -->|invalid_client or invalid_scope| F["Config/credential/scopes: fail-fast"]
    D -->|429/503/timeout| G["Bound retries, rate limit, check token cache/flight"]
    D -->|invalid_grant| H["Check refresh version, IdP rotation/replay"]
    E -->|401 invalid_token| I["Check expiry/generation, conditional invalidate"]
    E -->|403 insufficient_scope| J["Fix authorization contract; no blind refresh"]
    G --> K["Count token HTTP sends per key/pod"]
    H --> L["Reload version; avoid stale delete; reauthorize if required"]
    I --> M["At most one eligible GET retry"]
    F --> N["Canary remediation and verify"]
    J --> N
    K --> N
    L --> N
    M --> N
    N --> O["Business success, p99, token counts, security checks"]
```

### 46.1. Trong 15 phút đầu: quy trình ưu tiên bằng chứng

| Mốc bài tập | Owner | Hành động | Bằng chứng |
|---|---|---|---|
| 0–3 phút | Incident lead | Xác định ảnh hưởng nghiệp vụ, dừng writes rủi ro nếu cần | Operations failed/duplicate risk |
| 3–5 phút | OAuth owner | Xác định grant/registration/client identity/scopes | Approved metadata, redacted config |
| 5–7 phút | HTTP owner | Tách AS vs RS vs proxy errors, count requests | Token POST QPS, resource status |
| 7–9 phút | Runtime owner | Kiểm cache hits, joined flights, per-pod/pending requests | Singleflight started/joined, 429 |
| 9–11 phút | Security owner | Kiểm TLS/auth/redirect/rotation replay, no logs leak | Failed SAN/IdP audit, no raw tokens |
| 11–13 phút | Integration lead | Canaried mitigation: bound requests, fix cache/version | Lower tokens/s, p99 recovery |
| 13–15 phút | Incident lead | Verify business outcomes and reconcile side effects | Stable success/SLO, no double writes |

Khung 15 phút **chỉ là bài tập điều phối**, không cam kết sửa xong trong 15 phút. Nếu có nghi ngờ credential leakage/refresh-token replay, ưu tiên containment, revoke/rotation và phối hợp IdP/security hơn tốc độ trả 200.

### 46.2. Các câu hỏi on-call phải trả lời

1. Lỗi thuộc authorization server, resource server, proxy hay local HTTP pool?
2. Có **HTTP response** thực không, hay connect/lease/timeout trước response?
3. Token endpoint được gọi bao nhiêu lần mỗi expiry cycle/key/pod?
4. Có release nào đổi principal/registration/scopes/audience/clock skew?
5. Có bao nhiêu token keys và pods cùng refresh?
6. Token mới bị xóa bởi một 401 stale/`invalid_grant` stale không?
7. Có rotating refresh token và IdP reuse detection không?
8. HTTP 429/503 retry amplification xảy ra ở những tầng nào?
9. Có đã gửi POST side-effecting và có unknown outcomes không?
10. Credentials/token có bị lộ qua logger, proxy, redirect hay metrics không?
11. Có thể rollback code mà không mất/corrupt refresh token state không?
12. Sau fix, có bằng chứng **auth requests, resource requests và business outcomes** đúng không?

### 46.3. Hai nguyên nhân rất dễ nhầm

**Token endpoint bị quá tải:** `/token` QPS tăng 50×, API chưa chắc bị gọi. Fix: coalescing/rate limits/expiry handling, kiểm IdP rate limit, không tăng request retries.

**Resource server từ chối scope:** API trả 403, token endpoint vẫn trả token hợp lệ; fix authorization policy/consent/scope, không refresh liên tục. Gộp cả hai vào `oauth_error` khiến on-call xử lý sai.

### 46.4. Rollback nhưng không xóa nhầm rotating token

Nếu rollback ứng dụng từ version 8 sang version 7, database có thể đã lưu **refresh token R8**, nhưng code cũ giả định schema/serialization version 7. Trước rollback, kiểm **backward-compatible token store schema**, KMS keys, rotation state và leader lease. Không rollback binary bằng cách restore database snapshot chứa revoked R7, vì IdP đã phát R8; có thể mất khả năng refresh.

## 47. Tình huống mở rộng cho người học

### 47.1. Tình huống A — IdP phát token chỉ sống 15 giây

Cache `skew=30s` luôn từ chối token. Hãy thiết kế kiểm token lifetime, tự động chọn leeway bounded theo TTL hoặc fail rõ theo policy, và chứng minh không tạo loop acquisition. Đồng thời bảo vệ downstream nếu lifetime quá ngắn cho resource request duration.

### 47.2. Tình huống B — API trả 401 nhưng không có WWW-Authenticate

Reverse proxy trả HTML login 401, không phải Bearer resource server challenge. Hãy kiểm content-type/server identity, disabled redirect, expected challenge; không xóa token cache hoặc gửi token tới login origin.

### 47.3. Tình huống C — token vừa acquire nhưng API trả 403

Quyền `invoice.read` không được IdP cấp dù client config đã request. Phân biệt:
- `scope` returned in token response.
- Resource API required scope.
- Authorization policies/resource indicator/audience.
- Principal/tenant consent.
- User vs client credentials.
Không đổi `tenant` hoặc scope tùy tiện để tìm token có quyền rộng hơn.

### 47.4. Tình huống D — token response thành công rồi server đóng socket

Client gửi `grant_type=refresh_token` R7, AS đã phát R8 nhưng TCP response mất. Hãy mô tả **unknown outcome**, không retry R7 tự động; trong test giả lập AS có replay detection và chỉ ra cơ chế recovery/reauthorization. Nêu giới hạn của distributed lock/fencing trước network partitions.

### 47.5. Tình huống E — 10 pods cùng client_credentials token hết hạn

Mỗi pod local single-flight đúng nhưng IdP nhận 10 POST gần như cùng lúc. Hãy so:
- Chấp nhận 10 POST và jitter/proactive renew.
- Shared rate limiter/bulkhead theo IdP quota.
- Distributed token broker với encrypted storage.
- Token service outage blast radius/availability tradeoffs.
Không trả lời máy móc “mọi app phải dùng Redis”.

### 47.6. Tình huống F — Spring RestClient dùng user principal trong background jobs

App cấu hình `client_credentials` nhưng `OAuth2ClientHttpRequestInterceptor` mặc định dựa SecurityContext. Trong background job principal rỗng hoặc đổi theo worker, gây token fragmentation/failure. Hãy dùng `RequestAttributePrincipalResolver` + explicit fixed technical principal hoặc service manager authorize request đúng; test có và không servlet context.

### 47.7. Tình huống G — Retry nhân nhau qua nhiều thư viện

Spring Retry maxAttempts 3, HTTP library retry one additional request, gateway mesh retry 2 additional hops. Hãy tính theoretical worst-case number of sends trong điều kiện các tầng eligible, rồi thiết kế one-owner retry budget. Không áp phép nhân nếu các policies loại trừ status/method khác nhau; cần test actual wire counts.

### 47.8. Tình huống H — JWT/opaque và sender-constrained tokens

IdP thay opaque bearer bằng JWT có `aud` chặt; resource API khác audience phải từ chối. Sau đó IdP yêu cầu DPoP/mTLS sender-constrained tokens. Hãy giải thích vì sao copy token value mà không có proof/key sẽ bị từ chối, và vì sao cần test exact TLS client cert/DPoP proof binding thay vì bỏ kiểm tra.

## 48. Câu hỏi tự kiểm tra có đáp án định hướng

1. **Trong client_credentials, có luôn refresh token không?** Không; thường xin access token mới bằng cùng grant, RFC 6749 `4.4.3` khuyến cáo không phát refresh token.
2. **Ai được nhận client_secret?** Chỉ trusted authorization server token endpoint theo client authentication contract.
3. **Resource server nhận gì?** Access token theo Bearer/sender-constrained contract, không refresh token.
4. **Expiry safety window để làm gì?** Tránh gửi token ngay sát expiry do network/clock skew.
5. **Cache key nên gồm gì?** Registration/credential identity, principal, audience/resource, scopes, tenant khi khác context.
6. **Tại sao không chỉ cache theo host?** Cùng host có nhiều scopes/tenants/clients.
7. **Single-flight giúp điều gì?** Nhiều callers cùng key chờ một network token fetch.
8. **Single-flight trong một JVM có ngăn 10 pods cùng fetch không?** Không.
9. **Bao giờ cần distributed coordination?** Khi quota/rotating refresh token semantics yêu cầu, theo cost/risk.
10. **Làm sao tránh một caller cancel ảnh hưởng khác?** Trả dependent per-caller future, không raw shared future.
11. **Failed flight có nên cache mãi không?** Không; clear và điều tiết retries bằng policy riêng.
12. **Vì sao 401 cũ không xóa token mới?** Generation comparison/CAS prevent stale invalidation.
13. **401 Bearer invalid_token nên làm gì?** Conditional invalidate, eligible GET retry tối đa 1 lần theo contract.
14. **403 insufficient_scope có nên refresh liên tục?** Không; thiếu quyền là contract issue.
15. **401 từ token endpoint nghĩa gì?** Thường invalid client auth theo OAuth error; phân biệt resource 401.
16. **Token endpoint 429 xử lý ra sao?** Rate limit/backoff/Retry-After trong deadline.
17. **Token endpoint invalid_client?** Fail-fast, kiểm secret/registration.
18. **Refresh token invalid_grant?** Có thể expired/revoked/replay; check version and issuer policy.
19. **Refresh-token rotation là gì?** AS phát R8, vô hiệu R7, có replay detection.
20. **DB CAS có ngăn hai POST R7?** Không; chỉ ngăn stale DB writes.
21. **Distributed lease có bảo đảm exactly once refresh dưới partition không?** Không tuyệt đối; network requests đã gửi vẫn có effect.
22. **Fencing token bảo vệ cái gì?** Stale lease owner không overwrite state sau owner mới.
23. **CAS delete vì invalid_grant cần điều kiện nào?** Credential key và observed version/generation.
24. **Khi response refresh bị mất sau AS commit?** Unknown outcome, safe recovery/reauthorize, không mù retry R7.
25. **Refresh token nên lưu ở đâu?** Encrypted server-side store với access controls/KMS/retention.
26. **Token endpoint response type?** Validate token_type Bearer/access_token/expires_in, theo actual contract.
27. **Mọi access token có phải JWT?** Không; opaque token phổ biến.
28. **Nên log raw access token không?** Không.
29. **Có thể dùng raw token làm Prometheus label không?** Không, secret leak/cardinality.
30. **Bearer token có thể đưa vào query string không?** Tránh; dùng Authorization header.
31. **Spring background manager nào phù hợp?** `AuthorizedClientServiceOAuth2AuthorizedClientManager`.
32. **Default servlet manager có cần HttpServletRequest không?** Được thiết kế cho request context; background dùng service manager.
33. **Spring manager có distributed single-flight bảo đảm không?** Không mặc định; phải test và thiết kế riêng nếu cần.
34. **RestClient OAuth interceptor tự retry 401 business request không?** Không nên mặc nhiên; test exact behavior.
35. **Trong WebFlux có dùng .block() cho token không?** Không trên event loop.
36. **Reactive Mono chưa subscribe đã gửi token POST chưa?** Không mặc định.
37. **Một unauthorized redirect có thể làm gì?** Gửi Bearer token sang unapproved origin nếu policy yếu.
38. **baseUrl có phải security allowlist?** Không, absolute URI/redirect có thể bypass.
39. **Same token sau revoke có thể còn đến expiry?** Không; resource server có thể reject sớm.
40. **HTTP 200 resource sau retry nghĩa có mấy sends?** Có thể 2 resource requests và token requests riêng.
41. **HTTP 503 từ API khác 503 từ AS ra sao?** Hai origins/phases và retry policies khác.
42. **Pool acquire timeout có HTTP status không?** Không nhất thiết; thường trước response.
43. **POST read timeout sau body gửi có chắc server chưa commit?** Không, unknown outcome.
44. **Có thể auto-retry refresh R7 sau timeout không?** Nguy hiểm với rotation/replay detection.
45. **Dùng auth code có cần PKCE?** Theo security best practice, có.
46. **Refresh tokens cho public client cần bảo vệ gì?** Sender constraints hoặc rotation theo RFC 9700.
47. **OAuth scopes và audience khác nhau gì?** Scope quyền; audience/resource xác định API được dùng token.
48. **Token generation giúp test gì?** 401 stale invalidation và new token freshness.
49. **Trong test 50 callers, số token POST đúng?** 1 trong cùng JVM/key/in-flight cycle.
50. **Bài hoàn tất khi nào?** Khi concurrency, error, security, operational evidence đều đạt, không chỉ HTTP 200.

## 49. Tài liệu chính thức và tiêu chuẩn đối chiếu

### 49.1. OAuth 2.0 / Bearer / refresh-token security

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** authorization grants, `client_credentials` (`4.4`), token response (`5.1`), refresh token grant (`6`), `invalid_grant` và `invalid_client`. Đặc biệt `4.4.3` nêu authorization server **SHOULD NOT** include refresh token trong client credentials. https://www.rfc-editor.org/rfc/rfc6749
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** `Authorization: Bearer`, `WWW-Authenticate`, `invalid_token`/`insufficient_scope` và HTTP status expectations. https://www.rfc-editor.org/rfc/rfc6750
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security (January 2025):** PKCE, access token audience restriction, confidential/public clients, refresh-token rotation/sender constraints, refresh token replay detection và bảo vệ credentials. https://www.rfc-editor.org/rfc/rfc9700
- **RFC 7009 — OAuth 2.0 Token Revocation:** revoke token/sessions và lifecycle khi user logout/security events. https://www.rfc-editor.org/rfc/rfc7009
- **RFC 7662 — OAuth 2.0 Token Introspection:** resource server kiểm trạng thái opaque tokens khi architecture dùng introspection. https://www.rfc-editor.org/rfc/rfc7662
- **RFC 8414 — OAuth 2.0 Authorization Server Metadata:** discovery/token_endpoint configuration và issuer metadata. https://www.rfc-editor.org/rfc/rfc8414
- **RFC 7636 — Proof Key for Code Exchange (PKCE):** `code_verifier`/`code_challenge` cho authorization code grant. https://www.rfc-editor.org/rfc/rfc7636
- **RFC 8707 — Resource Indicators for OAuth 2.0:** token resource targeting/audience concerns. https://www.rfc-editor.org/rfc/rfc8707
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** sender-constrained tokens với client certificates. https://www.rfc-editor.org/rfc/rfc8705
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** proof-of-possession và token sender binding. https://www.rfc-editor.org/rfc/rfc9449
- **RFC 9110 — HTTP Semantics:** 401/403/429/503, `Retry-After`, safe/idempotent methods và redirects. https://www.rfc-editor.org/rfc/rfc9110

### 49.2. Spring Security OAuth2 Client trên servlet và reactive

- **Spring Security 6.5 — OAuth2 Client Core:** `ClientRegistration`, `OAuth2AuthorizedClientManager`, `AuthorizedClientServiceOAuth2AuthorizedClientManager` cho service/background, auth success/failure handlers. https://docs.spring.io/spring-security/reference/6.5/servlet/oauth2/client/core.html
- **Spring Security 6.5 — Authorized Client Features:** RestClient `OAuth2ClientHttpRequestInterceptor`, registration/principal attributes, resource-server failure handling, servlet WebClient OAuth2 filters. https://docs.spring.io/spring-security/reference/6.5/servlet/oauth2/client/authorized-clients.html
- **Spring Security 6.5 — OAuth2 Client Authorization Grants:** client credentials và refresh token providers. https://docs.spring.io/spring-security/reference/6.5/servlet/oauth2/client/authorization-grants.html
- **Spring Security — AuthorizedClientServiceOAuth2AuthorizedClientManager Javadoc:** service tier không có `HttpServletRequest` và persistence hooks. https://docs.spring.io/spring-security/site/docs/6.5.x/api/org/springframework/security/oauth2/client/AuthorizedClientServiceOAuth2AuthorizedClientManager.html
- **Spring Security — OAuth2ClientHttpRequestInterceptor Javadoc:** interceptor, principal resolver, registration resolver và failure handlers. https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/client/web/client/OAuth2ClientHttpRequestInterceptor.html
- **Spring Security — Reactive authorized clients:** `ReactiveOAuth2AuthorizedClientManager` và `ServerOAuth2AuthorizedClientExchangeFilterFunction`, chú ý reactive Authentication context. https://docs.spring.io/spring-security/reference/reactive/oauth2/client/authorized-clients.html
- **Spring Framework — REST Clients:** RestClient/HttpClient request factory, URI template, status/exception handling. https://docs.spring.io/spring-framework/reference/integration/rest-clients.html
- **Spring Framework — WebClient:** reactive HTTP composition, retrieve/error handling, filters. https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html

### 49.3. Java, testing, concurrency và bảo mật vận hành

- **Java 17 — HttpClient:** `sendAsync`, response handlers, connection management, timeout, redirects. https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html
- **Java 17 — HttpRequest.Builder:** `timeout`, URI, headers and request body publishers. https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html
- **Java 17 — CompletableFuture:** `thenCompose`, `whenComplete`, `cancel`, dependent stage semantics. https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CompletableFuture.html
- **Java 17 — Clock:** injected time source for deterministic expiry tests. https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/Clock.html
- **Java 17 — ConcurrentHashMap:** per-key state with concurrency control. https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html
- **OkHttp — MockWebServer:** local authorization/resource HTTP fixtures và RecordedRequest request counts. https://square.github.io/okhttp/
- **WireMock — Stubbing and Verification:** programmable response statuses and delays. https://wiremock.org/docs/stubbing/
- **JUnit 5 User Guide:** `@Test`, lifecycle, assertions, timeouts. https://junit.org/junit5/docs/current/user-guide/
- **Project Reactor — Testing:** `StepVerifier`, `VirtualTimeScheduler`/deterministic publisher tests. https://projectreactor.io/docs/core/release/reference/testing.html
- **Micrometer — Metrics Concepts:** low-cardinality counters/timers/gauges. https://docs.micrometer.io/micrometer/reference/concepts.html
- **OpenTelemetry — HTTP Semantic Conventions:** HTTP client spans, `error.type`, no `http.response.status_code` before an HTTP response. https://opentelemetry.io/docs/specs/semconv/http/http-spans/
- **OWASP — OAuth 2.0 Cheat Sheet:** client/token security considerations. https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html
- **OWASP — SSRF Prevention Cheat Sheet:** destination allowlist, DNS rebinding, proxy/redirect safety. https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html
- **OWASP — Logging Cheat Sheet:** protecting access token, refresh token and secrets in logs. https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html

**Cách dùng nguồn:** RFC là chuẩn/BCP; Spring Javadocs là contract của **phiên bản thư viện thực tế**. Tính năng interceptor RestClient có thể chưa có ở các bản Spring Security 6.2/6.3; đọc đúng BOM và test actual bean/registration. Đối với IdP, refresh-token rotation/grace period, token lifetime, rate limit và sender-constrained tokens luôn cần **contract của provider cụ thể**, không suy diễn từ snippet trong bài.

## 50. Tổng kết: token renewal đúng cần ranh giới, phiên bản và bằng chứng concurrency

Bài thực hành hoàn tất khi người học chứng minh được toàn bộ chuỗi sau:

```mermaid
flowchart LR
    A["Choose correct OAuth grant"] --> B["Acquire via trusted token endpoint"]
    B --> C["Validate, cache by correct identity"]
    C --> D["Single-flight on expiry/401"]
    D --> E["Attach token to approved API origin"]
    E --> F{"HTTP result?"}
    F -->|2xx| G["Decode + business validation"]
    F -->|401 invalid_token| H["Invalidate current generation only"]
    H --> I["Acquire once; replay eligible call at most once"]
    I --> G
    F -->|403 insufficient_scope| J["Fail authorization; no blind renewal"]
    F -->|429/5xx| K["Bounded retry/backoff by operation policy"]
    G --> L["Metrics + SLO + resource cleanup"]
    J --> L
    K --> L
```

**Sáu nguyên tắc phải nhớ:**

1. **Đúng grant.** Với `client_credentials`, khi access token hết hạn, thông thường xin token mới bằng cùng grant; `refresh_token` chỉ dùng khi thật sự được cấp và được phép.
2. **Đúng trust boundary.** Client secret và refresh token chỉ ở authorization side; resource API nhận Bearer/sender-constrained access token; không chuyển credentials cross-origin.
3. **Đúng cache key và expiry.** Token được chia sẻ chỉ giữa callers có cùng registration/principal/scopes/audience/tenant, dùng safety window hợp lý, không dùng raw secret trong logs.
4. **Đúng single-flight và invalidation.** Nhiều callers cùng key hợp nhất một token POST trong JVM; một caller cancel không hủy shared fetch; 401 cũ không xóa token generation mới.
5. **Đúng semantics khi refresh rotation.** Hai pods dùng R7 song song có thể kích hoạt replay detection. CAS bảo vệ ghi DB nhưng không hủy HTTP POST đã gửi; cần distributed coordination có giới hạn và recovery/reauthorization khi unknown outcome.
6. **Đúng kiểm thử và vận hành.** Đếm riêng token POSTs, resource HTTP sends và business outcomes; test 50 concurrent callers, expiry, 401/403, 429/503, TLS, redirects, cancellation và rotation bằng **local fixtures**, đo SLO/latency và giữ runbook/rollback.

**Thông điệp chính:** Một API trả HTTP 200 chưa chứng minh tích hợp OAuth 2.0 đáng tin. Chất lượng thật nằm ở **token đúng quyền và đích, không làm mới đồng loạt, không xóa state mới vì phản hồi cũ, không lặp rotating refresh token nguy hiểm, không làm rò credentials và phục hồi có giới hạn khi mạng hoặc IdP bất thường**. Khi toàn bộ bất biến này có bằng chứng trong kiểm thử và telemetry, bài thực hành mới đạt mục tiêu.







