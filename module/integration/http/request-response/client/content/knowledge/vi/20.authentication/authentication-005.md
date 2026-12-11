# OAuth2AuthorizedClientManager hoặc reactive authorized client manager

## 1. Bài toán: HTTP client lấy access token ở đâu?

Một ứng dụng tích hợp dịch vụ thường cần gửi:

```http
GET /api/products/p-42 HTTP/1.1
Host: catalog.example.invalid
Authorization: Bearer <access-token>
Accept: application/json
```

Câu hỏi không chỉ là “thêm một header”. Ứng dụng phải biết **client registration** nào được sử dụng, access token của **chủ thể nào**, token còn hiệu lực không, khi hết hạn có thể **refresh** hay phải **xin token mới**, lưu token ở đâu, phản ứng ra sao khi Authorization Server hoặc Resource Server từ chối và làm thế nào để không vô tình gắn token vào host khác.

Nếu tự viết một interceptor đọc chuỗi token từ biến toàn cục và luôn chèn `Authorization`, chương trình có thể chạy trong bài demo nhưng dễ lỗi trong hệ thống thực:

- Token hết hạn sau một thời gian; ứng dụng tiếp tục gửi token cũ và gặp 401.
- Mỗi request lại gọi token endpoint → Authorization Server bị quá tải.
- Một token của user A bị dùng cho user B vì cache không phân biệt principal.
- Job không có `HttpServletRequest` cố dùng manager phụ thuộc Servlet context.
- Reactive WebClient bị block bằng `.block()` trên event-loop để lấy token.
- Access token bị ghi vào log, metric tag hoặc bị gửi kèm redirect sang domain không tin cậy.
- Resource Server báo `invalid_token` nhưng authorized-client store vẫn giữ bản ghi cũ.
- Nhiều ứng dụng/pod cùng dùng client credentials nhưng không có policy điều phối tải khi token rotation.

Spring Security cung cấp **`OAuth2AuthorizedClientManager`** và **`ReactiveOAuth2AuthorizedClientManager`** để tập trung phần quản lý OAuth2 client state, ủy quyền cho provider tương ứng và lưu `OAuth2AuthorizedClient`, sau đó HTTP client tích hợp để thêm Bearer token.

Bài thuộc chương **Xác thực** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Module tập trung thiết kế HTTP client tin cậy: URI, header, HTTP methods và response, xác thực, timeout, retry, quản lý kết nối, quan sát và kiểm thử những tình huống mạng bất thường. Trọng tâm bài này là **chọn đúng authorized client manager theo môi trường thực thi** và kết nối nó với các HTTP clients.

### Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt `ClientRegistration`, `OAuth2AuthorizedClient`, authorized-client provider, repository/service, manager và HTTP request interceptor/filter.
2. Chọn một trong **bốn implementation manager** dựa trên Servlet/Reactive và web-request/background context.
3. Cấu hình `client_credentials` cho machine-to-machine và `authorization_code`/`refresh_token` khi có user.
4. Tích hợp Spring RestClient và WebClient, cũng như dùng manager trực tiếp với JDK HttpClient/Apache client khi cần.
5. Giải thích cache key theo `registrationId + principalName`, token expiry, clock skew, refresh/re-authorize, failure handlers.
6. Phân loại sự cố token endpoint, 401/403 Resource Server, quota, timeout, retries và quản lý bảo mật.
7. Kiểm thử token reuse, refresh, principal isolation, request count, authorization failures và cancellation.

**Phạm vi phiên bản:** ví dụ chủ yếu hướng đến Java 17, Spring Boot 3.x / Spring Security 6.4–6.5, Spring Framework 6.x. Một số integration như `OAuth2ClientHttpRequestInterceptor` xuất hiện ở Spring Security 6.4; Spring Security 7.x có các thay đổi khác và yêu cầu nền tảng cao hơn. Các ví dụ mô tả nguyên tắc và API của dòng 6.x; luôn đối chiếu BOM và reference docs đang chạy.

## 2. Phân biệt các tác nhân trong OAuth 2.0

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| **Client application** | Ứng dụng muốn gọi protected HTTP resource | Spring Boot integration service |
| **Authorization Server (AS)** | Cấp access token theo grant đã đăng ký | `https://idp.example.invalid` |
| **Resource Server (RS)** | API xác minh token và scope/authorization | `https://catalog.example.invalid` |
| **Resource owner/end user** | Người có dữ liệu/quyền trong user-delegated flow | Người dùng đăng nhập |
| **Client registration** | Cấu hình định danh OAuth client, grant, scopes, token URI | `catalog-machine` |
| **Authorized client** | Liên kết client registration, principal và token đã cấp | `catalog-machine + integration-service + token` |

**OAuth2 Client khác OAuth2 Resource Server:**

- `spring-boot-starter-oauth2-client` giúp ứng dụng **xin và dùng token** để gọi API khác.
- `spring-boot-starter-oauth2-resource-server` giúp ứng dụng **kiểm chứng token nhận được** trong request đến.
- Một hệ thống gateway/service có thể làm **cả hai vai trò**, nhưng không lấy cấu hình xác minh JWT của inbound API để thay quản lý token outbound.

Token endpoint thuộc Authorization Server; protected API thuộc Resource Server. Một access token hợp lệ với resource A **không tự động** hợp lệ với resource B: phải xét `audience`, scopes, tenant, issuer, credential grant và contract của từng upstream.

### 2.1. Luồng tổng quan

```mermaid
sequenceDiagram
    participant App as Business service
    participant M as AuthorizedClientManager
    participant S as AuthorizedClientService/Repository
    participant P as AuthorizedClientProvider
    participant AS as Authorization Server
    participant RS as Resource Server
    App->>M: authorize(registrationId, principal)
    M->>S: Load existing authorized client
    S-->>M: Existing token or empty
    M->>P: Authorize/re-authorize if needed
    opt Missing/expired token
        P->>AS: Token endpoint request
        AS-->>P: Access token + expires_in
        P-->>M: AuthorizedClient
        M->>S: Save/replace authorized client
    end
    M-->>App: AuthorizedClient
    App->>RS: HTTP request + Authorization: Bearer ...
    RS-->>App: 2xx or 401/403/5xx
    Note over App,M: Resource server failures need explicit handling
```

Một điểm cần nhớ: **manager cấp hoặc tìm token**, còn HTTP interceptor/filter mới gắn `Bearer` vào **request thực tế**. Một lời gọi `manager.authorize(...)` đơn độc không tự gửi protected API.

## 3. Các kiểu dữ liệu và trách nhiệm của Spring Security

### 3.1. ClientRegistration

`ClientRegistration` nắm:

- `registrationId`: tên định danh cấu hình mà code dùng để chọn client.
- `clientId` và phương thức xác thực client (`client_secret_basic`, `private_key_jwt`, ...).
- `authorizationGrantType`: chẳng hạn `client_credentials` hoặc `authorization_code`.
- `clientSecret` hoặc phương án credential không dựa trên shared secret.
- `authorizationUri`, `tokenUri`, `redirectUri` nếu flow cần.
- `scope` và metadata provider.

`ClientRegistrationRepository` (Servlet) hoặc `ReactiveClientRegistrationRepository` (Reactive) **lưu cấu hình đăng ký**, không phải kho lưu access tokens.

### 3.2. OAuth2AuthorizedClient

`OAuth2AuthorizedClient` bao gồm:

1. `ClientRegistration`.
2. `principalName` mà token gắn với trong client store.
3. `OAuth2AccessToken` (token value, issued/expires, scopes).
4. `OAuth2RefreshToken` nếu Authorization Server cấp.

Một `OAuth2AuthorizedClient` biểu thị **trạng thái đã có token**, không phải chỉ cấu hình. `principalName` là khóa định danh của authorized client; với machine-to-machine, đó có thể là tên hệ thống ổn định được ứng dụng quy ước, **không** phải danh tính user thực mà client đang impersonate.

### 3.3. AuthorizedClientProvider

`OAuth2AuthorizedClientProvider` hoặc `ReactiveOAuth2AuthorizedClientProvider` quyết định **có thể authorize/re-authorize bằng grant nào** và thực hiện tương tác token endpoint cần thiết. Provider có thể được xây bằng:

```java
OAuth2AuthorizedClientProvider provider =
    OAuth2AuthorizedClientProviderBuilder.builder()
        .authorizationCode()
        .refreshToken()
        .clientCredentials()
        .build();
```

`OAuth2AuthorizedClientProviderBuilder` tạo một composite delegation theo những grant đã bật. Không nên bật toàn bộ grant types “cho chắc”; chỉ bật những grant được client registration và yêu cầu bảo mật cho phép.

### 3.4. AuthorizedClientManager

`OAuth2AuthorizedClientManager`:

- Nhận `OAuth2AuthorizeRequest`.
- Load authorized client theo `registrationId` và principal.
- Đưa vào provider để cấp mới hoặc tái ủy quyền khi thích hợp.
- Delegate save thành công và failure handling cho repository/service.
- Trả authorized client hoặc `null` nếu không có provider thích hợp/không thể thực hiện thao tác phù hợp theo contract.

Reactive equivalent dùng:

```java
Mono<OAuth2AuthorizedClient> authorize(
    OAuth2AuthorizeRequest authorizeRequest
);
```

Nếu không có authorized client thì reactive manager có thể trả `Mono.empty()`, còn lỗi cấp token thường được phát bằng error signal. Không gán mọi kết quả empty thành “Authorization Server down”; cần phân biệt grant không được hỗ trợ, context không đủ và kết quả lỗi thực tế.

## 4. Bảng quyết định: chọn đúng manager cho môi trường nào?

| Môi trường | Manager nên dùng | Store/API liên quan |
|---|---|---|
| **Spring MVC/Servlet trong HttpServletRequest** | `DefaultOAuth2AuthorizedClientManager` | `ClientRegistrationRepository` + `OAuth2AuthorizedClientRepository` |
| **Job/service tier không có HttpServletRequest** | `AuthorizedClientServiceOAuth2AuthorizedClientManager` | `ClientRegistrationRepository` + `OAuth2AuthorizedClientService` |
| **Spring WebFlux trong ServerWebExchange** | `DefaultReactiveOAuth2AuthorizedClientManager` | `ReactiveClientRegistrationRepository` + `ServerOAuth2AuthorizedClientRepository` |
| **Reactive scheduler/background không có ServerWebExchange** | `AuthorizedClientServiceReactiveOAuth2AuthorizedClientManager` | `ReactiveClientRegistrationRepository` + `ReactiveOAuth2AuthorizedClientService` |

Đây là lựa chọn dựa trên **request context**, không chỉ dựa trên việc project có dependency Reactor hoặc Servlet.

- Spring MVC app **có thể dùng WebClient** nhưng nếu code đang chạy trong Servlet request, integration dành cho Servlet vẫn có thể là lựa chọn phù hợp.
- Một `@Scheduled` job trong ứng dụng Spring MVC **không** có Servlet request → không nên lấy `DefaultOAuth2AuthorizedClientManager` mặc định rồi mong nó hoạt động như trong controller.
- Một Spring WebFlux app có background consumer/scheduler **không** có `ServerWebExchange` → dùng manager reactive kiểu service.
- Có `Mono` không có nghĩa được phép dùng blocking `OAuth2AuthorizedClientManager.authorize()` trên Netty event-loop.

### 4.1. Hai chiều độc lập

```text
                         Context request          Context nền/service
Servlet / blocking       DefaultOAuth2...        AuthorizedClientServiceOAuth2...
Reactive / WebFlux       DefaultReactive...      AuthorizedClientServiceReactive...
```

Nếu ứng dụng là một HTTP client gọi partner từ Kafka consumer, đây là **service context** dù cả process cũng đang host web server.

## 5. client_credentials: quyền của ứng dụng, không phải quyền user

`client_credentials` là OAuth 2.0 grant cho confidential client gọi protected API bằng **danh tính ứng dụng**. Không có redirect đăng nhập, không cần browser và thường **không có refresh token**: khi access token cũ hết hạn, provider xin **access token mới** bằng client credentials.

Flow điển hình:

```mermaid
sequenceDiagram
    participant J as Background job
    participant M as Service AuthorizedClientManager
    participant AS as Authorization Server
    participant RS as Partner API
    J->>M: authorize(catalog-machine, integration-service)
    M->>AS: POST /oauth2/token grant_type=client_credentials
    AS-->>M: access_token + expires_in + scope
    M-->>J: OAuth2AuthorizedClient
    J->>RS: GET /catalog Authorization: Bearer token
    RS-->>J: 200 JSON
    Note over J,M: Subsequent calls may reuse token until expiry
```

HTTP token request thường có dạng:

```http
POST /oauth2/token HTTP/1.1
Host: idp.example.invalid
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-credentials-encoded>

grant_type=client_credentials&scope=catalog.read
```

Đây là ví dụ `client_secret_basic`; tùy Authorization Server, client authentication có thể dùng JWT assertion, mTLS hoặc phương án khác. Không đưa client secret vào URL hay commit vào code. Dữ liệu `Basic` là base64-encoding của credential, **không phải mã hóa bảo mật**; chỉ gửi qua TLS được xác minh.

### 5.1. Cấu hình Spring Boot

Dependency theo build của dự án:

```text
org.springframework.boot:spring-boot-starter-oauth2-client
org.springframework.boot:spring-boot-starter-web
```

Với ứng dụng reactive dùng `spring-boot-starter-webflux` thay cho web starter phù hợp. Import Spring Boot/Spring Cloud BOM tương thích; không tự chọn ngẫu nhiên version Security riêng.

`application.yml`:

```yaml
spring:
  security:
    oauth2:
      client:
        registration:
          catalog-machine:
            provider: integration-idp
            client-id: ${CATALOG_OAUTH_CLIENT_ID}
            client-secret: ${CATALOG_OAUTH_CLIENT_SECRET}
            client-authentication-method: client_secret_basic
            authorization-grant-type: client_credentials
            scope:
              - catalog.read
        provider:
          integration-idp:
            token-uri: https://idp.example.invalid/oauth2/token

clients:
  catalog:
    base-url: https://catalog.example.invalid
```

`${CATALOG_OAUTH_CLIENT_ID}` và secret là **environment-provided placeholders**. Các host `example.invalid` chỉ là tài liệu minh họa, không phải dịch vụ thật. Đặt secrets trong secret manager/environment theo quy định, không đưa giá trị thật vào repository hoặc file test được public.

### 5.2. Không cần OAuth2 Login cho client_credentials

`client_credentials` thường không cần `oauth2Login()`, `authorizationUri` hoặc `redirectUri`. Dùng nó trong service/background context và chủ động nêu `registrationId` cùng **system principal**. Không dùng đăng nhập người dùng làm nguồn credential cho machine-to-machine nếu permission model không yêu cầu.

## 6. Servlet request: DefaultOAuth2AuthorizedClientManager

Trong Spring MVC controller xử lý HTTP request có session/principal, dùng `DefaultOAuth2AuthorizedClientManager` và repository lưu authorized client giữa web requests.

```java
@Configuration(proxyBeanMethods = false)
public class ServletOAuth2ClientConfig {

    @Bean
    OAuth2AuthorizedClientManager servletAuthorizedClientManager(
            ClientRegistrationRepository registrations,
            OAuth2AuthorizedClientRepository authorizedClients) {

        OAuth2AuthorizedClientProvider provider =
            OAuth2AuthorizedClientProviderBuilder.builder()
                .authorizationCode()
                .refreshToken()
                .clientCredentials()
                .build();

        DefaultOAuth2AuthorizedClientManager manager =
            new DefaultOAuth2AuthorizedClientManager(
                registrations, authorizedClients);

        manager.setAuthorizedClientProvider(provider);
        return manager;
    }
}
```

Đây là một **phương án cấu hình**, không cần tạo bean giống như vậy nếu Spring Security/Boot đã tự cung cấp manager đáp ứng đúng nhu cầu. Khi tự tạo hai managers, phải sử dụng `@Qualifier` hoặc đặt tên phù hợp để không inject nhầm.

Manager này được thiết kế cho `HttpServletRequest`/`HttpServletResponse` context và `OAuth2AuthorizedClientRepository`. Khi được gọi từ background thread không có request context, không chỉ “thêm principal string” là đủ để biến nó thành service manager.

### 6.1. User-delegated access

Khi người dùng đăng nhập qua `authorization_code`, authorized client có thể gắn với principal của người đó. Interceptor/filter có thể chọn client token dựa vào current authentication hoặc explicit `registrationId`. Phải giữ phân tách user A/B, tenant và phạm vi quyền.

Không lấy access token của user A từ `SecurityContextHolder` rồi lưu như **global token** cho mọi users. Authorization Code + PKCE, consent, session/logout/revocation và refresh token storage cần được xử lý theo security policy.

## 7. Background/service: AuthorizedClientServiceOAuth2AuthorizedClientManager

Ví dụ một scheduled job ban đêm gọi catalog API mà không có HTTP inbound request. Dùng service-based manager:

```java
@Configuration(proxyBeanMethods = false)
public class MachineOAuth2ClientConfig {

    @Bean
    OAuth2AuthorizedClientManager machineAuthorizedClientManager(
            ClientRegistrationRepository registrations,
            OAuth2AuthorizedClientService authorizedClientService) {

        OAuth2AuthorizedClientProvider provider =
            OAuth2AuthorizedClientProviderBuilder.builder()
                .clientCredentials()
                .build();

        AuthorizedClientServiceOAuth2AuthorizedClientManager manager =
            new AuthorizedClientServiceOAuth2AuthorizedClientManager(
                registrations, authorizedClientService);

        manager.setAuthorizedClientProvider(provider);
        return manager;
    }
}
```

Khác với Servlet manager:

- Store là `OAuth2AuthorizedClientService`, không phải repository gắn với request/session.
- Có thể được gọi trong `@Scheduled`, `@Async`, consumer và lớp service.
- Dùng provider `clientCredentials()` để cấp mới khi chưa có token hoặc token hết hạn theo semantics provider.
- Không tự phát sinh quyền user; token mang danh tính/scope của confidential client đã được cấp.

### 7.1. Gọi manager trực tiếp

```java
OAuth2AuthorizeRequest authorizeRequest =
    OAuth2AuthorizeRequest.withClientRegistrationId(
            "catalog-machine")
        .principal("integration-service")
        .build();

OAuth2AuthorizedClient authorized =
    machineAuthorizedClientManager.authorize(authorizeRequest);

if (authorized == null) {
    throw new IllegalStateException(
        "No authorized client for catalog-machine"
    );
}

OAuth2AccessToken token = authorized.getAccessToken();
```

`principal("integration-service")` là **khóa scope cho authorized-client store**, không là user đăng nhập được ủy quyền. Trong grant `client_credentials`, app cần principal name ổn định/được định danh riêng cho từng application/tenant khi policy yêu cầu.

**Không** in `token.getTokenValue()` hoặc lưu nó vào exception. Token là bearer credential: ai có token có thể sử dụng quyền mà token được cấp, trừ khi thêm cơ chế holder-of-key hoặc sender constraint.

### 7.2. Không dùng principal ngẫu nhiên mỗi request

Nếu dùng:

```java
.principal(UUID.randomUUID().toString())
```

cho mỗi request machine-to-machine, cache key thay đổi liên tục, có thể khiến manager xin token mới ở mỗi lần gọi và làm authorized-client store tăng vô hạn. Một principal ổn định giúp reuse đúng scope.

Nhưng **cũng không** dùng một principal system cho nhiều tenant nếu mỗi tenant phải có token/permission khác nhau. Khi có multi-tenant, principal partitioning/registration mapping phải được thiết kế có quy tắc và test chống token leakage.

## 8. Reactive: hai manager tương ứng

Bên reactive có những loại tương đương:

- `ReactiveOAuth2AuthorizedClientManager` là interface trả kết quả bằng `Mono<OAuth2AuthorizedClient>`.
- `DefaultReactiveOAuth2AuthorizedClientManager` hoạt động trong `ServerWebExchange`, dùng `ReactiveClientRegistrationRepository` và `ServerOAuth2AuthorizedClientRepository`.
- `AuthorizedClientServiceReactiveOAuth2AuthorizedClientManager` hoạt động **ngoài ServerWebExchange**, dùng `ReactiveClientRegistrationRepository` và `ReactiveOAuth2AuthorizedClientService`.

Các tên class dễ nhầm vì **AuthorizedClientService** đặt đầu tên trong loại reactive, trong khi loại non-reactive cũng có chữ đó. Bảng ở mục 4 phải là nguồn quyết định.

### 8.1. WebFlux có ServerWebExchange

```java
@Configuration(proxyBeanMethods = false)
class ReactiveWebOAuth2Config {

    @Bean
    ReactiveOAuth2AuthorizedClientManager webAuthorizedClientManager(
            ReactiveClientRegistrationRepository registrations,
            ServerOAuth2AuthorizedClientRepository repository) {

        ReactiveOAuth2AuthorizedClientProvider provider =
            ReactiveOAuth2AuthorizedClientProviderBuilder.builder()
                .authorizationCode()
                .refreshToken()
                .clientCredentials()
                .build();

        DefaultReactiveOAuth2AuthorizedClientManager manager =
            new DefaultReactiveOAuth2AuthorizedClientManager(
                registrations, repository);

        manager.setAuthorizedClientProvider(provider);
        return manager;
    }
}
```

Dùng trong WebFlux request context nơi Spring Security có thể lấy `ServerWebExchange` và `Authentication`. Không tự tạo `ServerWebExchange` giả rồi đưa vào job chỉ để manager chạy; dùng đúng service-based implementation cho background.

### 8.2. Reactive background job: service-based manager

```java
@Configuration(proxyBeanMethods = false)
class ReactiveMachineOAuth2Config {

    @Bean
    ReactiveOAuth2AuthorizedClientManager
    reactiveMachineAuthorizedClientManager(
            ReactiveClientRegistrationRepository registrations,
            ReactiveOAuth2AuthorizedClientService authorizedClients) {

        ReactiveOAuth2AuthorizedClientProvider provider =
            ReactiveOAuth2AuthorizedClientProviderBuilder.builder()
                .clientCredentials()
                .build();

        AuthorizedClientServiceReactiveOAuth2AuthorizedClientManager manager =
            new AuthorizedClientServiceReactiveOAuth2AuthorizedClientManager(
                registrations, authorizedClients);

        manager.setAuthorizedClientProvider(provider);
        return manager;
    }
}
```

Không block trên Netty event-loop:

```java
// Không thực hiện trong một handler reactive:
OAuth2AuthorizedClient client = reactiveManager
    .authorize(authorizeRequest)
    .block();
```

Thay bằng compose `Mono`, như ví dụ tiếp theo.

### 8.3. Gọi reactive manager trực tiếp

```java
OAuth2AuthorizeRequest authRequest =
    OAuth2AuthorizeRequest.withClientRegistrationId(
            "catalog-machine")
        .principal("integration-service")
        .build();

Mono<OAuth2AuthorizedClient> authorized =
    reactiveMachineAuthorizedClientManager
        .authorize(authRequest)
        .switchIfEmpty(Mono.error(
            new IllegalStateException(
                "No authorized client configured")));
```

Publisher thường chỉ thực hiện khi có subscription. Một `OAuth2AuthorizeRequest` không chứa token mới; provider có thể gọi token endpoint trên subscription và store kết quả. Không tự `subscribe()` trong service rồi dùng một biến mutable đợi token xuất hiện.

## 9. So sánh API Servlet và Reactive sát nhau

| Chức năng | Servlet/blocking | Reactive |
|---|---|---|
| Manager interface | `OAuth2AuthorizedClientManager` | `ReactiveOAuth2AuthorizedClientManager` |
| Authorize | `OAuth2AuthorizedClient authorize(...)` | `Mono<OAuth2AuthorizedClient> authorize(...)` |
| Provider | `OAuth2AuthorizedClientProvider` | `ReactiveOAuth2AuthorizedClientProvider` |
| Provider builder | `OAuth2AuthorizedClientProviderBuilder` | `ReactiveOAuth2AuthorizedClientProviderBuilder` |
| Registration store | `ClientRegistrationRepository` | `ReactiveClientRegistrationRepository` |
| Session/web token store | `OAuth2AuthorizedClientRepository` | `ServerOAuth2AuthorizedClientRepository` |
| Background token store | `OAuth2AuthorizedClientService` | `ReactiveOAuth2AuthorizedClientService` |
| Web context manager | `DefaultOAuth2AuthorizedClientManager` | `DefaultReactiveOAuth2AuthorizedClientManager` |
| Service context manager | `AuthorizedClientServiceOAuth2AuthorizedClientManager` | `AuthorizedClientServiceReactiveOAuth2AuthorizedClientManager` |
| Typical outbound bridge | `OAuth2ClientHttpRequestInterceptor` for RestClient; Servlet WebClient filter | `ServerOAuth2AuthorizedClientExchangeFilterFunction` |
| Nonblocking requirement | Not inherently | Không `block()` trên event-loop |

**Không được** inject một `OAuth2AuthorizedClientManager` (blocking) vào Reactive WebClient request rồi gọi nó trong filter bằng `.block()` trên Netty I/O thread. Nó có thể gây block/latency hoặc lỗi Reactor. Nếu thật sự phải dùng thư viện blocking trong flow reactive, offload có kiểm soát, nhưng ưu tiên reactive manager có nền tảng thích hợp.

## 10. Access token lifecycle: cache, hạn dùng, refresh, renew

Manager/provider phải xử lý một trong các trạng thái:

```mermaid
flowchart TD
    A["authorize(registrationId, principal)"] --> B{"Authorized client stored?"}
    B -->|Không| C["Provider xin access token mới"]
    B -->|Có| D{"Token usable theo expiry/clock skew?"}
    D -->|Có| E["Reuse token"]
    D -->|Không| F{"Có refresh token và grant hỗ trợ?"}
    F -->|Có| G["Refresh token grant"]
    F -->|Không| H{"client_credentials?"}
    H -->|Có| C
    H -->|Không| I["Chuyển sang flow authorization phù hợp"]
    C --> J["Save authorized client"]
    G --> J
    J --> K["Gắn Bearer token vào outbound HTTP call"]
    E --> K
```

### 10.1. Token hết hạn không đồng nghĩa refresh token luôn tồn tại

- `authorization_code` thường có thể được cấp refresh token **nếu** AS/scopes/policy cho phép.
- `client_credentials` **thường không có refresh token** theo OAuth 2.0; provider đơn giản xin access token mới.
- Grant extension như `private_key_jwt`/JWT bearer/token exchange có policy khác, cần cấu hình provider tương thích.

Dùng chữ **re-authorize** thay cho “refresh” khi có thể phải cấp lại bằng client credentials.

### 10.2. Clock skew

Token có `expiresAt`; server và client clocks có thể lệch nhẹ, hoặc token gần hết hạn trong lúc call đang chạy. Spring Security provider có hỗ trợ `clockSkew` theo API/phiên bản để xem token là hết hạn sớm hơn một chút.

Không sửa `expiresAt` của token hoặc tự cộng thời gian sống vào cache một cách tùy tiện. Với call dài, có thể cần TTL lớn hơn thời lượng request dự kiến, hoặc resource server chấp nhận token ở mốc phù hợp theo contract.

### 10.3. Cache key và vòng đời

`OAuth2AuthorizedClientService` thường truy xuất authorized client theo `registrationId + principalName`. Với user flow, principalName gắn với user; với machine client, principalName hệ thống là key lưu token cho service.

| Cách đặt key | Kết quả |
|---|---|
| Fixed machine principal + registration | Token có thể reuse giữa requests của cùng service |
| Random principal mỗi attempt | Token acquisition tăng và store churn |
| Cùng principal cho tenant khác nhau dù token phải khác | Rủi ro cross-tenant credential leakage |
| Một registration cho nhiều audiences không được AS cho phép | Access token sai audience/scope |
| Share store giữa apps không có phân tách principal/credential | Cross-app token confusion |

Một in-memory service có state theo JVM: nhiều pods có thể giữ token riêng và xin token riêng. JDBC/R2DBC/durable service có persistence rộng hơn nhưng **không tự bảo đảm single-flight token acquisition**, encryption at rest hoặc distributed cache coherency; phải thiết kế và test.

## 11. Thành công/thất bại ở token endpoint khác lỗi của Resource Server

Có **hai bề mặt lỗi OAuth**:

1. **Authorization Server:** `manager.authorize`/provider gọi token endpoint và nhận lỗi như `invalid_client`, `invalid_grant`, timeout, 429 hoặc 503.
2. **Resource Server:** đã có access token, gửi `GET /api/...` nhưng API trả HTTP 401, 403 hoặc 5xx.

Mặc định success/failure handlers trên manager thường xử lý **authorization hoặc re-authorization flow** (token endpoint). Điều này **không đồng nghĩa** mọi HTTP 401 từ protected API sẽ tự xóa authorized client; cần filter/interceptor có failure handler tương ứng.

### 11.1. invalid_grant và refresh token hỏng

Khi refresh token không còn hợp lệ, failure handler mặc định trong các manager có thể loại bỏ authorized client đã lưu (thường theo `invalid_grant`) để không tiếp tục dùng state cũ. Không tự động retry refresh token vô hạn vì lỗi có thể là revocation hoặc thiếu consent.

Với `client_credentials`, một lỗi `invalid_client` thường do secret/mTLS/config sai: phải alert, không retry hàng chục lần mỗi giây như lỗi transient.

### 11.2. 401 có thể do token sai; 403 có thể do thiếu scope

| Status/error | Có thể do | Xử lý gợi ý |
|---|---|---|
| Token endpoint `invalid_client` | Client ID/secret, assertion hoặc mTLS sai | Fail fast, cảnh báo cấu hình/rotation |
| Token endpoint `invalid_grant` | Refresh token revoked/expired | Xóa state khi policy phù hợp, tái ủy quyền |
| Token endpoint 429/503 | AS rate limited/unavailable | Bounded backoff, deadline, circuit/bulkhead riêng |
| Resource API 401 + `invalid_token` | Token expired/revoked/invalid audience/signature | Xóa token bị nhận diện lỗi theo handler; cân nhắc reacquire có giới hạn |
| Resource API 403 + `insufficient_scope` | Token thiếu quyền | Cần scope/config/consent; không retry cùng scope mù |
| Resource API 403 do policy | User/client không đủ quyền | Fail closed, không fallback allow |
| Resource API 5xx | Downstream application lỗi | Retry chỉ theo HTTP semantics/idempotency |

Một Resource Server có thể không trả `WWW-Authenticate` đúng chuẩn, làm failure handler thiếu mã OAuth error chi tiết. Cần kiểm chứng tích hợp với API thật, không đánh đồng tất cả 401/403 với “token hết hạn”.

### 11.3. Không tự động gửi lại POST sau 401 hoặc timeout

Nếu Resource Server trả 401 sau khi đã đọc body, hoặc client không nhận được response, có thể có tình huống trạng thái server không chắc chắn. Dù interceptor có thể làm token mới cho **request sau**, không mặc định gửi lại POST/PATCH có side effect.

Một retry an toàn cần **body replayable + idempotency/deduplication + budget/deadline**; quản lý OAuth không thay yêu cầu này.

## 12. Authorized-client stores và bảo mật

### 12.1. Servlet

- `OAuth2AuthorizedClientRepository` duy trì authorized client giữa web requests; có thể liên hệ session.
- `OAuth2AuthorizedClientService` lưu authorized clients ở cấp ứng dụng; implementation mặc định thường có `InMemoryOAuth2AuthorizedClientService`.
- `JdbcOAuth2AuthorizedClientService` có thể dùng database cùng schema phù hợp.

### 12.2. Reactive

- `ServerOAuth2AuthorizedClientRepository` lưu authorized client theo web exchange/session.
- `ReactiveOAuth2AuthorizedClientService` phục vụ reactive service context; implementation thường có `InMemoryReactiveOAuth2AuthorizedClientService` hoặc `R2dbcReactiveOAuth2AuthorizedClientService` nếu cấu hình.
- Reactive store interface không có nghĩa backend chắc chắn nonblocking nếu implementation tùy chỉnh dùng JDBC blocking.

### 12.3. Quy tắc lưu token

Access token/refresh token/client secret phải được bảo vệ như secrets. Những điểm bắt buộc:

- Mã hóa khi lưu trữ nếu chính sách tổ chức yêu cầu; quản lý key rotation.
- Không log token value, refresh token, client secret, private key hoặc full Authorization header.
- Phân quyền truy cập store theo least privilege; không cho nhân viên/support role đọc token tùy tiện.
- Giới hạn retention/cleanup khi logout, token expiry, revocation và account deletion.
- Session isolation cho user flow; tenant boundary rõ khi multi-tenant.
- Không đặt token vào URL query, metric tag, exception messages hoặc trace attributes.
- Không cache access token với `String` mutable global/static cho mọi user và tenant.
- Kiểm thử restore/restart và invalidation trên nhiều instances.

### 12.4. Dùng store chung không bảo đảm phát token một lần

Khi 50 requests đồng thời gặp token vừa hết hạn, chúng có thể cùng chạy authorize và đánh vào token endpoint. Một manager/cache không tự bảo đảm **single-flight** trên mọi phiên bản, store và nhiều pods.

Cần theo dõi token endpoint QPS, refresh collisions và retry storms. Nếu cần, thêm điều phối có giới hạn quanh acquisition (theo key) nhưng tránh global lock làm cản trở những registrations/tenants không liên quan. Không giữ lock/blocking I/O trên event-loop.

## 13. RestClient: OAuth2ClientHttpRequestInterceptor

Từ Spring Security **6.4**, `OAuth2ClientHttpRequestInterceptor` tích hợp trực tiếp với `RestClient`. Nó gọi `OAuth2AuthorizedClientManager` để tìm/xin token và thêm `Authorization: Bearer ...` vào request tới protected resource.

### 13.1. Service client có principal và registration tường minh

Ví dụ app Spring MVC có một background job truy cập Catalog API; dùng service manager ở mục 7:

```java
@Configuration(proxyBeanMethods = false)
class CatalogRestClientConfig {

    @Bean
    RestClient catalogRestClient(
            @Qualifier("machineAuthorizedClientManager")
                OAuth2AuthorizedClientManager manager,
            OAuth2AuthorizedClientService authorizedClientService,
            RestClient.Builder builder) {

        OAuth2ClientHttpRequestInterceptor oauth =
            new OAuth2ClientHttpRequestInterceptor(manager);

        oauth.setPrincipalResolver(
            new RequestAttributePrincipalResolver());

        oauth.setAuthorizationFailureHandler(
            OAuth2ClientHttpRequestInterceptor
                .authorizationFailureHandler(
                    authorizedClientService));

        return builder
            .baseUrl("https://catalog.example.invalid")
            .requestInterceptor(oauth)
            .build();
    }
}
```

Cần các static imports:

```java
import static org.springframework.security.oauth2.client.web.client.RequestAttributeClientRegistrationIdResolver.clientRegistrationId;
import static org.springframework.security.oauth2.client.web.client.RequestAttributePrincipalResolver.principal;
```

Gọi:

```java
ProductDto product = catalogRestClient.get()
    .uri("/api/products/{id}", productId)
    .attributes(clientRegistrationId("catalog-machine"))
    .attributes(principal("integration-service"))
    .retrieve()
    .body(ProductDto.class);
```

`ProductDto` là DTO do ứng dụng định nghĩa. Hai request attributes có vai trò **khác nhau**: `clientRegistrationId` chọn OAuth2 client/grant/scopes; `principal` chọn key lưu authorized client, trong ví dụ là tên machine identity ổn định. Theo mặc định, interceptor có thể resolve principal từ `SecurityContextHolder`; background job không nên phụ thuộc vào một authenticated user tình cờ tồn tại trên thread.

Tạo `RestClient` theo upstream/trust boundary; không gắn token rồi cho phép endpoint tùy ý được định tuyến tới host lấy trực tiếp từ user input. Cần kiểm tra redirects, proxy, TLS và audience token. `RestClient.Builder` do Spring Boot auto-configured có thể giữ observation/customizations chung; khi có các biến thể client phải dùng `@Qualifier` rõ.

### 13.2. Resource Server 401 khác token-endpoint error

`OAuth2ClientHttpRequestInterceptor.authorizationFailureHandler(authorizedClientService)` tạo failure handler hỗ trợ loại bỏ authorized client đã bị Resource Server báo lỗi OAuth phù hợp, để các lời gọi **sau** có thể lấy token khác. Điều này **không đảm bảo** mọi response 401/403 đều xóa token, hoặc interceptor tự động gửi lại chính request lỗi.

Để hiểu, phân biệt:

- Token endpoint trả `invalid_grant`: manager/provider failure handler xử lý authorization/re-authorization.
- Protected API trả 401 với `WWW-Authenticate: Bearer error="invalid_token"`: interceptor/resource failure handler có thể vô hiệu cache entry.
- Protected API trả 403 vì `insufficient_scope`: thường cần quyền/scope mới, không retry cùng scope mù.
- Protected API trả 503: lỗi khả dụng API, không phải tín hiệu bắt buộc xin access token mới.

Với Spring Security **trước 6.4**, class interceptor này có thể chưa tồn tại; khi đó dùng manager trực tiếp hoặc integration được hỗ trợ trong version hiện hành.

## 14. WebClient trong Servlet app: ServletOAuth2AuthorizedClientExchangeFilterFunction

Một ứng dụng Spring MVC có thể dùng WebClient làm outbound client nhưng vẫn vận hành trong `HttpServletRequest` context; filter tương ứng là `ServletOAuth2AuthorizedClientExchangeFilterFunction` và **non-reactive** manager:

```java
@Bean
WebClient servletPartnerWebClient(
        @Qualifier("servletAuthorizedClientManager")
            OAuth2AuthorizedClientManager manager,
        WebClient.Builder builder) {

    ServletOAuth2AuthorizedClientExchangeFilterFunction oauth2 =
        new ServletOAuth2AuthorizedClientExchangeFilterFunction(
            manager);

    return builder
        .baseUrl("https://partner.example.invalid")
        .apply(oauth2.oauth2Configuration())
        .build();
}
```

Chọn registration:

```java
import static org.springframework.security.oauth2.client.web.reactive.function.client.ServletOAuth2AuthorizedClientExchangeFilterFunction.clientRegistrationId;

Mono<ProductDto> result = servletPartnerWebClient.get()
    .uri("/api/products/{id}", productId)
    .attributes(clientRegistrationId("catalog-user"))
    .retrieve()
    .bodyToMono(ProductDto.class);
```

Ví dụ dùng khi có principal và Servlet context thích hợp với `catalog-user`. Không đưa filter dành cho Servlet vào một WebFlux Netty event-loop rồi gọi blocking manager ở đó. Với job nền, chọn service manager và phương thức tích hợp không cần Servlet context.

### 14.1. Default authorized client có rủi ro phát tán token

`setDefaultOAuth2AuthorizedClient(true)` hoặc `setDefaultClientRegistrationId(...)` có thể khiến **mọi request đi qua WebClient đó** được gắn bearer token. Nếu URI hoặc redirect trỏ đến external domain, đó có thể trở thành token leakage.

Ưu tiên request attribute registration rõ ràng, WebClient cố định cho upstream và allowlist scheme/host; không dùng một OAuth filter chung cho mọi outbound destinations.

## 15. WebClient trong WebFlux: ServerOAuth2AuthorizedClientExchangeFilterFunction

Với WebFlux handler có `ServerWebExchange`, dùng `ReactiveOAuth2AuthorizedClientManager` và reactive OAuth2 filter:

```java
@Bean
WebClient userPartnerWebClient(
        @Qualifier("webAuthorizedClientManager")
            ReactiveOAuth2AuthorizedClientManager manager,
        WebClient.Builder builder) {

    ServerOAuth2AuthorizedClientExchangeFilterFunction oauth =
        new ServerOAuth2AuthorizedClientExchangeFilterFunction(
            manager);

    return builder
        .baseUrl("https://partner.example.invalid")
        .filter(oauth)
        .build();
}
```

Trong handler:

```java
import static org.springframework.security.oauth2.client.web.reactive.function.client.ServerOAuth2AuthorizedClientExchangeFilterFunction.clientRegistrationId;

public Mono<ProductDto> getProduct(String productId) {
    return userPartnerWebClient.get()
        .uri("/api/products/{id}", productId)
        .attributes(clientRegistrationId("catalog-user"))
        .retrieve()
        .bodyToMono(ProductDto.class);
}
```

`catalog-user` đại diện cho user-delegated registration đã được cấu hình. Khi có user/security context phù hợp, filter chọn authorized client rồi gắn Bearer. **Không** đưa token của user A vào global/static field cho các subscriptions khác.

### 15.1. Reactive Resource Server failure handler

Spring Security Javadoc lưu ý: nếu `ServerOAuth2AuthorizedClientExchangeFilterFunction` được khởi tạo với **ReactiveOAuth2AuthorizedClientManager constructor**, response 401/403 từ Resource Server **không mặc nhiên** được gửi vào failure handler. Cần thiết lập nếu muốn xóa authorized client theo OAuth error code:

```java
ServerOAuth2AuthorizedClientExchangeFilterFunction oauth =
    new ServerOAuth2AuthorizedClientExchangeFilterFunction(
        reactiveAuthorizedClientManager);

RemoveAuthorizedClientReactiveOAuth2AuthorizationFailureHandler
    failureHandler =
        new RemoveAuthorizedClientReactiveOAuth2AuthorizationFailureHandler(
            (registrationId, principal, attributes) ->
                reactiveAuthorizedClientService
                    .removeAuthorizedClient(
                        registrationId, principal.getName()));

oauth.setAuthorizationFailureHandler(failureHandler);
```

Các biến trên là beans cùng identity/store policy. `RemoveAuthorizedClientReactiveOAuth2AuthorizationFailureHandler` loại state theo các error codes được cấu hình; nó **không** có nghĩa mọi 403 thiếu quyền sẽ được sửa bằng token khác. Với constructor dùng `ReactiveClientRegistrationRepository` và `ServerOAuth2AuthorizedClientRepository`, default failure handler khác; phải kiểm tra **constructor cụ thể** theo version.

### 15.2. Token mặc định không nên rải qua mọi call

`oauth.setDefaultOAuth2AuthorizedClient(true)` có thể chọn token của authenticated user cho mọi requests. Chỉ dùng khi WebClient dành riêng cho protected resource tương ứng, không thể gọi arbitrary hosts. Nếu service nhiều tenants/audiences, chọn token theo registration và principal tường minh.

## 16. Reactive background WebClient: compose authorize() thay vì block()

Kafka consumer, scheduler hoặc background pipeline reactive thường **không** có `ServerWebExchange`. Manager nên dùng là `AuthorizedClientServiceReactiveOAuth2AuthorizedClientManager` (mục 8.2).

```java
public Mono<ProductDto> findProduct(String productId) {
    OAuth2AuthorizeRequest request =
        OAuth2AuthorizeRequest.withClientRegistrationId(
                "catalog-machine")
            .principal("integration-service")
            .build();

    return reactiveMachineAuthorizedClientManager
        .authorize(request)
        .switchIfEmpty(Mono.error(
            new IllegalStateException(
                "OAuth2 client not authorized")))
        .flatMap(client ->
            catalogWebClient.get()
                .uri("/api/products/{id}", productId)
                .headers(headers ->
                    headers.setBearerAuth(
                        client.getAccessToken()
                            .getTokenValue()))
                .retrieve()
                .bodyToMono(ProductDto.class)
        );
}
```

`catalogWebClient` cần cố định base URL và trust boundary. Mẫu này không block event-loop, dùng principal machine ổn định và trả về một publisher chung chứa cả token acquisition + resource request.

**Hạn chế:** tự gắn Bearer không tự bật Resource Server 401 eviction handler, token audience vẫn phải đúng và không được vừa gắn Bearer thủ công vừa để một OAuth filter khác ghi đè header. Có thể dùng filter với reactive service manager, nhưng phải xác định cách resolve principal khi **không có** web security context; không tạo `ServerWebExchange` giả để chữa triệu chứng.

## 17. JDK HttpClient, Apache HC5 và OkHttp: manager vẫn dùng được

Authorized-client manager của Spring Security có thể được gọi độc lập để lấy token cho các thư viện khác, nhưng khi tự nối header phải tự lo phần còn lại: token store, failure handlers, scope, redirects và logging.

Ví dụ JDK HttpClient:

```java
OAuth2AuthorizedClient authorized =
    machineAuthorizedClientManager.authorize(
        OAuth2AuthorizeRequest.withClientRegistrationId(
                "catalog-machine")
            .principal("integration-service")
            .build()
    );

if (authorized == null) {
    throw new IllegalStateException("No OAuth2 client");
}

HttpRequest request = HttpRequest.newBuilder()
    .uri(URI.create(
        "https://catalog.example.invalid/api/products/p-42"))
    .header("Accept", "application/json")
    .header("Authorization", "Bearer " +
        authorized.getAccessToken().getTokenValue())
    .timeout(Duration.ofSeconds(3))
    .GET()
    .build();

HttpResponse<String> response = httpClient.send(
    request, HttpResponse.BodyHandlers.ofString());
```

Không log token/Authorization header, không follow redirects sang host không tin cậy, không dùng một manager machine token thay token user khi endpoint đòi user delegation. Bọc logic này thành adapter cho upstream, **không** copy/paste mỗi call site khiến việc eviction/retry bị lệch.

## 18. authorization_code: token theo người dùng và refresh_token

Khác `client_credentials`, grant `authorization_code` liên quan browser redirect, user authentication/consent và code exchange (thường dùng PKCE). Sau khi user được authorize, token gắn với user principal và được lưu trong authorized client store phù hợp với web flow.

```mermaid
sequenceDiagram
    participant U as Browser
    participant App as Spring OAuth2 Client
    participant AS as Authorization Server
    participant RS as Resource Server
    U->>App: Request protected route
    App-->>U: Redirect đến AS
    U->>AS: Authenticate/consent
    AS-->>U: Redirect về callback kèm code
    U->>App: Callback code
    App->>AS: Exchange code + PKCE verifier
    AS-->>App: Access token (+ optional refresh token)
    App->>RS: Bearer user-bound token
    RS-->>App: Protected response
```

`OAuth2AuthorizedClientManager` không thay thế Spring Security configuration cho authorization redirect/callback. Background job không có browser không thể bắt đầu authorization code flow bằng cách chỉ thêm `.authorizationCode()` vào provider builder.

### 18.1. User token, machine token và token relay khác nhau

- **User-delegated access:** token do người dùng cho phép, phải cách ly theo principal và tenant.
- **Machine-to-machine:** grant `client_credentials` đại diện cho application, không cho phép impersonate người dùng.
- **Token relay:** chuyển token inbound tới upstream chỉ khi security architecture cho phép và audience/scope phù hợp.
- **On-behalf-of/token exchange:** khi cần token mới đại diện user cho upstream, phải có flow/grant và AS hỗ trợ; manager cơ bản không tự thực hiện mọi mô hình exchange.

Không chuyển JWT user inbound sang partner tùy ý chỉ vì JWT có chữ ký hợp lệ. Không dùng machine token quyền cao để “chữa” user token thiếu scope.

## 19. Bảo vệ token endpoint cũng là bài toán HTTP client

Token acquisition đi qua HTTP tới Authorization Server (AS), nên cũng cần:

- DNS/connect/TLS/response timeout; certificate validation.
- Pool/bulkhead riêng để không tạo token request vô hạn.
- Retry ngắn với backoff/jitter khi lỗi thực sự tạm thời, tôn trọng 429/Retry-After.
- Deadline toàn business operation gồm cả xin token và gọi Resource Server.
- Không retry `invalid_client`/`invalid_grant` vô hạn.
- Observation của token latency và token-store latency.
- Chính sách client secret rotation và token revocation.

**Tách token endpoint client khỏi protected-resource client.** Không gửi token request thông qua cùng một interceptor đòi access token cho chính request đó; nó có thể tạo recursion/circular dependency.

### 19.1. Token refresh stampede

Nếu 500 HTTP calls cùng thấy token sắp expiry, chúng có thể cùng xin token mới; một store dùng chung không tự bảo đảm single-flight trên nhiều threads/pods. Cân nhắc điều phối acquisition **theo (registrationId, principalName)** và giới hạn số concurrent token calls. Không dùng global lock làm nghẽn tất cả registrations, nhất là không block Netty event-loop.

### 19.2. Deadline tổng

```text
End-to-end budget =
  authorized-client store lookup
+ token endpoint request nếu cần
+ resource connection pool acquire
+ resource network exchange + decode
+ bounded retries/backoff nếu được phép
```

Nếu resource read timeout là 2 giây nhưng xin token mất 5 giây thì API không thể cam kết toàn operation dưới 2 giây. Chọn deadline theo SLO nghiệp vụ, áp timeouts per phase và không bắt đầu retry khi đã hết remaining budget.

## 20. Phân loại lỗi không có authorized client

`manager.authorize(...)` có thể trả `null`, reactive manager có thể emit `Mono.empty()` khi provider không hỗ trợ tình huống hoặc chưa thể authorize; **không mặc định đó là token endpoint 503**.

| Tình huống | Ý nghĩa | Xử lý |
|---|---|---|
| Registration ID không tồn tại | Lỗi cấu hình | Fail fast |
| Provider không hỗ trợ grant | Lỗi grant/provider config | Chọn đúng provider |
| Thiếu user authorization trong authorization_code | Cần login/consent | Chuyển sang web authorization flow |
| Token endpoint invalid_client | Secret/mTLS/JWT client auth sai | Alert, không retry flood |
| Token endpoint invalid_grant | Refresh token không dùng được | Eviction/tái ủy quyền theo policy |
| Token endpoint 429/503 | AS overload/unavailable | Bounded retry/backoff/deadline |
| Resource 401 invalid_token | Token bị từ chối | Failure handler/invalidate đúng entry |
| Resource 403 insufficient_scope | Quyền không đủ | Chỉnh scopes/permissions |
| Resource 500 | API upstream lỗi | Không nhầm token manager |

Không catch `OAuth2AuthorizationException` rồi thử grant/client registration có quyền cao hơn để bypass. Authentication/authorization failures phải **fail closed**.

## 21. Multi-tenant, scopes và nhiều client registrations

Một ứng dụng có thể cần cả machine credentials và quyền theo người dùng.

| Registration | Grant | Principal key | Scope ví dụ |
|---|---|---|---|
| `catalog-machine` | `client_credentials` | `integration-catalog` | `catalog.read` |
| `inventory-machine` | `client_credentials` | `integration-inventory` | `inventory.read` |
| `orders-user` | `authorization_code` | User principal | `orders.read` / `orders.write` |

Có thể cùng issuer nhưng khác audience/scopes/client IDs. Không gom ba identity thành một `Bearer` string dùng chung cho toàn app. Scope tối thiểu là một yêu cầu: một GET read-only không nên cần `admin.write`.

### 21.1. Registration phải đến từ mapping tin cậy

Không chấp nhận `registrationId` trực tiếp từ user query rồi dùng để truy xuất token của client có quyền cao. Mapping tenant/upstream phải do code hoặc dữ liệu đã được phân quyền kiểm soát.

`principalName` cũng là key cho token cache: nếu đặt nó bằng chuỗi user input chưa được xác minh, có thể dẫn tới truy cập nhầm cached authorized client. Với multi-tenant, thử nghiệm cách ly giữa users, tenant IDs và client registrations ở cả lookup, refresh, error eviction và replay.

### 21.2. Không tự động mở rộng quyền khi thiếu scope

Khi Resource Server trả 403 `insufficient_scope`, không tự xin token quyền cao hơn bằng registration khác rồi thử lại. Quyền được cấp phải qua provisioning, consent và chính sách của AS. Cần xem token audience, issuer và auth server policy; một token có scope đúng tên nhưng audience sai vẫn có thể bị từ chối.

### 21.3. Rotation và logout

Refresh token có thể cần bị xóa khi logout/revocation; client secret rotation có thể làm token endpoint bắt đầu báo `invalid_client` nếu instance cũ chưa nhận secret mới. Quản lý secret distribution, restart, key rotation và audit rõ, không đưa credentials vào logs.

## 22. Observability: theo dõi token mà không làm lộ token

Những metric nên có (tên bên dưới là **đề xuất cho hệ thống**, không phải cam kết Spring Security tự phát đầy đủ):

| Metric | Mục tiêu |
|---|---|
| `oauth.manager.authorize.total` | Bao nhiêu lần gọi manager |
| `oauth.token.requests.total` | Token endpoint request rate |
| `oauth.token.requests.duration` | AS latency p95/p99 |
| `oauth.token.reuse.total` | Tỷ lệ token còn hiệu lực được dùng lại |
| `oauth.token.renew.total` | Xin mới/refresh |
| `oauth.token.error.code` | invalid_client, invalid_grant, temporarily_unavailable |
| `oauth.resource.rejected.total` | 401/403 theo upstream/error code |
| `authorized.client.store.duration` | Latency store |
| `oauth.token.acquisition.concurrent` | Token refresh stampede |
| `http.outbound.attempts` | Retry amplification ở protected API |

Không đưa token value, client secret, user ID hoặc raw URI vào metric labels. Có thể quan sát `registrationId` từ allowlist, grant type, upstream name, status class, request route template và error code đã được sanitize.

**Không được** log:

```java
log.info("Access token={}",
    authorized.getAccessToken().getTokenValue());
```

Tránh FULL HTTP logging trên AS token response hoặc protected-resource request. Nếu debug 401, thu thập HTTP status, `WWW-Authenticate` error code đã redacted và expiry delta; không in header Authorization. Đảm bảo error descriptions và trace attributes không vô tình chứa credentials.

## 23. Kiểm thử OAuth2 manager và HTTP client đúng tầng

Một unit test chỉ assert `headers.setBearerAuth("test-token")` không chứng minh token acquisition, cache, refresh và eviction. Hãy tách kiểm thử provider/store khỏi HTTP integration test, rồi có end-to-end stub server cho cả AS và RS.

### 23.1. Ma trận tình huống

| Test | Assertion quan trọng |
|---|---|
| First client_credentials request | 1 AS token request và RS nhận Bearer |
| Gọi lại cùng principal khi token còn hạn | Token được reuse, không xin lại vô lý |
| Token hết hạn/clock skew | Xin access token mới theo provider |
| authorization_code + refresh_token | Refresh đúng user, lưu lại đúng principal |
| invalid_grant | State cũ được xử lý/evict đúng handler |
| invalid_client | Fail fast, không retry mọi request |
| AS 429/503 | Bounded backoff, deadline, không gửi RS request thiếu token |
| RS 401 invalid_token | Token cũ bị evict khi handler/error code phù hợp |
| RS 403 insufficient_scope | Không tự tăng scope hoặc gửi retry vô hạn |
| Unknown registration | Không fallback sang admin client |
| Multi-principal | Store entries độc lập |
| Multi-tenant | Không leak token giữa tenants |
| Background job Servlet project | Service manager không cần Servlet request |
| Reactive background | Không cần ServerWebExchange |
| Concurrent expiry | AS request budget và resource cleanup |
| Redirect sang external host | Bearer không được forward trái policy |
| Cancellation/timeout | Không leak sockets, subscriptions, body buffers |
| POST sau 401/timeout | Không tự replay side effect nếu thiếu idempotency |

### 23.2. Mock token endpoint và protected API

Một test với hai `MockWebServer` (một AS, một RS) hoặc WireMock:

1. `ClientRegistration` dùng `tokenUri` trỏ tới AS stub.
2. Service manager dùng `clientCredentials()`, `InMemoryOAuth2AuthorizedClientService` cho test.
3. AS trả một token giả với `expires_in`:

```json
{
  "access_token": "test-token-123",
  "token_type": "Bearer",
  "expires_in": 3600,
  "scope": "catalog.read"
}
```

4. RS trả 200 JSON và ghi `Authorization` request header.
5. Gọi RestClient hai lần cùng `registrationId` và principal.
6. Assert RS nhận `Bearer test-token-123` cả hai lần, AS được gọi một lần khi token còn hiệu lực.
7. Thử đổi principal, tạo lỗi 401 invalid_token rồi kiểm tra request **sau đó** nhận token mới theo eviction policy.

Test token expiry nên dùng `Clock`/fixture phù hợp; không `Thread.sleep(3600s)`. Nếu AS cấp cùng token value cho hai principals, test cần assert key separation và store behavior, **không mặc định tokens phải khác chuỗi**.

### 23.3. Tạo registration cho integration test

```java
ClientRegistration registration =
    ClientRegistration.withRegistrationId("catalog-machine")
        .clientId("test-client")
        .clientSecret("test-secret")
        .authorizationGrantType(
            AuthorizationGrantType.CLIENT_CREDENTIALS)
        .clientAuthenticationMethod(
            ClientAuthenticationMethod.CLIENT_SECRET_BASIC)
        .tokenUri(tokenServer.url("/oauth2/token").toString())
        .scope("catalog.read")
        .build();

ClientRegistrationRepository registrations =
    new InMemoryClientRegistrationRepository(registration);

OAuth2AuthorizedClientService service =
    new InMemoryOAuth2AuthorizedClientService(registrations);

AuthorizedClientServiceOAuth2AuthorizedClientManager manager =
    new AuthorizedClientServiceOAuth2AuthorizedClientManager(
        registrations, service);

manager.setAuthorizedClientProvider(
    OAuth2AuthorizedClientProviderBuilder.builder()
        .clientCredentials()
        .build());
```

`tokenServer` là fixture test, không phải production AS. Đoạn này cần imports, token stub và network client test setup. Khi sử dụng `client_secret_basic`, secret thường được gửi qua HTTP Basic ở token endpoint; không assert nó nằm trong body form nếu contract không quy định.

### 23.4. Test hai principals không share entry

```java
OAuth2AuthorizeRequest forA =
    OAuth2AuthorizeRequest.withClientRegistrationId(
            "catalog-machine")
        .principal("system-A")
        .build();

OAuth2AuthorizeRequest forB =
    OAuth2AuthorizeRequest.withClientRegistrationId(
            "catalog-machine")
        .principal("system-B")
        .build();
```

Assert authorized-client service lưu và truy xuất theo đúng principal. Không cần assert token value bắt buộc khác nhau; AS có thể cấp token giống hoặc khác tùy chính sách.

### 23.5. Test 401 và Resource Server failure handler

1. AS trả token A.
2. Resource API trả `401` kèm `WWW-Authenticate: Bearer error="invalid_token"`.
3. Có cấu hình authorization failure handler trong RestClient interceptor/WebClient filter.
4. Sau phản hồi lỗi, kiểm tra entry A được evict nếu code thuộc tập handler xử lý.
5. Request **tiếp theo** cần AS cấp token B.
6. Assert actual HTTP requests/headers; không ngầm cho rằng request 401 ban đầu tự retry.

Với 403 `insufficient_scope`, test kết quả fail-closed, không tự nâng quyền hoặc lặp vô hạn.

### 23.6. Test stampede và deadline

Dùng latch cho nhiều callers đồng thời khi token hết hạn. Instrument AS stub: số HTTP token requests, max concurrent acquisitions, 429 handling và deadline thực. Nếu cần single-flight, test cơ chế do ứng dụng bổ sung; không tuyên bố in-memory/durable authorized-client service tự bảo đảm chỉ một call trên tất cả pods.

## 24. Những sự cố production thường gặp

### 24.1. Token endpoint bị gọi ở mọi HTTP request

**Biểu hiện:** mỗi 1.000 Catalog GET gần như có 1.000 token requests.

**Nguyên nhân:** principal tạo ngẫu nhiên, authorized client không lưu, registration/key đổi liên tục hoặc token TTL quá ngắn.

**Xử lý:** sửa key scope, store lifecycle, expiry/skew; theo dõi AS QPS. Không thay bằng một token global gây leak tenant/user.

### 24.2. Scheduled job lỗi dù controller chạy tốt

**Biểu hiện:** Servlet controller dùng OAuth thành công, `@Scheduled` job gặp lỗi vì thiếu `HttpServletRequest`.

**Nguyên nhân:** dùng `DefaultOAuth2AuthorizedClientManager` ngoài web-request context.

**Xử lý:** service manager với `OAuth2AuthorizedClientService` và machine principal ổn định. Với reactive background dùng `AuthorizedClientServiceReactiveOAuth2AuthorizedClientManager`.

### 24.3. Resource Server 403 sau khi AS đã cấp token

**Biểu hiện:** token request trả 200 nhưng protected API 403.

**Nguyên nhân:** scope thiếu, audience/issuer không phù hợp hoặc quyền tenant sai.

**Xử lý:** kiểm tra AS và RS authorization contract; không retry 403 cùng token hoặc chuyển sang admin credential như fallback.

### 24.4. Token bị revoke nhưng ứng dụng vẫn gửi token cũ

**Biểu hiện:** RS liên tục trả 401 `invalid_token`.

**Nguyên nhân:** WebClient filter/RestClient interceptor chưa có failure handler đúng hoặc server không đưa OAuth error code cần thiết; state không được evict.

**Xử lý:** cấu hình theo constructor/version, kiểm tra `WWW-Authenticate` và key store. Không xóa toàn bộ tokens của mọi users/tenants vì một lỗi đơn lẻ.

### 24.5. WebFlux chậm cả hệ thống lúc token hết hạn

**Biểu hiện:** request latency tăng, Netty event-loop bị block.

**Nguyên nhân:** dùng blocking manager/`.block()` trong reactive filter hoặc synchronous store trên I/O thread.

**Xử lý:** dùng reactive manager/service và publisher composition, tách blocking legacy work sang scheduler có giới hạn nếu không thể thay ngay.

### 24.6. Token bị gửi tới host ngoài allowlist

**Biểu hiện:** một WebClient có default OAuth token được dùng gọi external URL do user cung cấp.

**Nguyên nhân:** implicit token selection và thiếu URL validation/redirect policy.

**Xử lý:** HTTP client cố định theo resource server, registration explicit, kiểm tra redirect/TLS/host, không log Authorization, test SSRF/cross-origin redirects.

## 25. Checklist trước production

- [ ] Xác định rõ OAuth2 client vs resource server trong mỗi ứng dụng.
- [ ] `ClientRegistration` có đúng grant, client authentication, AS token URI và scope tối thiểu.
- [ ] Client secret/private key lấy từ secret manager/environment, không commit vào source.
- [ ] `client_credentials` và `authorization_code` không dùng lẫn identity.
- [ ] Chọn đúng bốn manager theo Servlet/Reactive và request/background.
- [ ] Background job không giả lập Servlet request hay ServerWebExchange để authorize.
- [ ] Registration/principal name có quy tắc ổn định, không nhận tùy ý từ user input.
- [ ] Authorized-client store phân tách users/tenants và có persistence/security phù hợp.
- [ ] Provider grants được bật có chủ đích; refresh/renew đúng semantics.
- [ ] Có timeout, bounded retry và rate limit cho token endpoint.
- [ ] Token client không gọi AS thông qua interceptor cần chính token đang xin.
- [ ] Có business deadline gồm token acquisition + resource request + retry.
- [ ] Resource 401/403 failure handler được thiết lập/test theo constructor cụ thể.
- [ ] 403 thiếu scope không bị tự động nâng quyền; lỗi auth luôn fail-closed.
- [ ] POST/PATCH chỉ retry với body replayable và idempotency/reconciliation.
- [ ] Dùng RestClient interceptor khi Spring Security version hỗ trợ.
- [ ] Servlet WebClient filter và Reactive WebClient filter không bị hoán đổi.
- [ ] Không gọi `.block()` trên Netty event-loop; cancellation/cleanup được kiểm thử.
- [ ] WebClient có default token không được phép gọi arbitrary hosts.
- [ ] Redirect và TLS được kiểm soát, Bearer chỉ gửi tới resource đúng.
- [ ] Rotation/revocation, logout và credential store cleanup được thiết kế.
- [ ] Quan sát token QPS, reuse, renewal, 401/403, AS/RS timeouts.
- [ ] Không log token values, refresh tokens, Authorization header hay client secret.
- [ ] Test first authorize, reuse, expiry, invalid_grant, invalid_token và insufficient_scope.
- [ ] Test concurrency/expiry stampede, tenant isolation, shutdown và cancellation.

## 26. Bài tập tự kiểm tra

1. `ClientRegistration` khác `OAuth2AuthorizedClient` ở thông tin nào?
2. Manager khác provider và authorized-client service ở vai trò nào?
3. Chọn manager cho Servlet controller, Servlet scheduled job, WebFlux handler và reactive scheduler.
4. Vì sao một system principal ổn định giúp reuse token machine-to-machine?
5. Nếu mỗi request có principal UUID mới, điều gì xảy ra ở token endpoint/store?
6. `client_credentials` có bắt buộc refresh token không? Token hết hạn xử lý thế nào?
7. `authorization_code` cần gì ngoài manager trong một web app?
8. Khi nào dùng `OAuth2AuthorizedClientRepository` thay `OAuth2AuthorizedClientService`?
9. Cách dùng `RequestAttributeClientRegistrationIdResolver.clientRegistrationId` và `RequestAttributePrincipalResolver.principal` trong RestClient?
10. Vì sao không nên bật default OAuth2 token cho WebClient có thể gọi nhiều origins?
11. Servlet OAuth WebClient filter khác Server OAuth WebClient filter ra sao?
12. Tại sao ReactiveOAuth2AuthorizedClientManager không nên bị gọi với `.block()` trên event-loop?
13. Reactive background job có nên tạo ServerWebExchange giả không?
14. Token endpoint invalid_grant khác Resource Server 401 invalid_token ra sao?
15. Vì sao 403 insufficient_scope không được xử lý bằng retry cùng scope?
16. Tại sao Resource Server 401 không luôn tự khiến authorized client bị evict?
17. Tại sao constructor Server OAuth exchange filter ảnh hưởng default failure handler?
18. Vì sao post-authentication retry POST có thể tạo side effects trùng?
19. Thiết kế test token reuse bằng hai mock servers và đếm actual AS requests.
20. Thiết kế test multi-tenant để chứng minh không leak tokens theo principal.
21. Làm sao chẩn đoán token endpoint QPS tăng đột biến khi token gần hết hạn?
22. Đề xuất chính sách giới hạn cho AS khi 500 calls cùng cần refresh token.
23. Vì sao inbound JWT của user không nên relay tới partner khác audience?
24. Bạn sẽ đo những metrics nào để phân biệt AS timeout với Resource Server 503?
25. Hãy phác thảo một integration service gồm Catalog client_credentials và Orders authorization_code, có đúng manager/store/HTTP client cho từng trường hợp.

## 27. Tài liệu tham khảo

- **Spring Security 6.5 — Servlet OAuth2 Client Core:** ClientRegistration, OAuth2AuthorizedClient, providers, managers, stores. https://docs.spring.io/spring-security/reference/6.5/servlet/oauth2/client/core.html
- **Spring Security 6.5 — Servlet Authorized Client Features:** RestClient interceptor và Servlet WebClient filter. https://docs.spring.io/spring-security/reference/6.5/servlet/oauth2/client/authorized-clients.html
- **Spring Security 6.5 — Reactive OAuth2 Client Core:** reactive managers, WebExchange và background service implementations. https://docs.spring.io/spring-security/reference/6.5/reactive/oauth2/client/core.html
- **Spring Security 6.5 — Reactive Authorized Client Features:** Server OAuth2 WebClient filter. https://docs.spring.io/spring-security/reference/6.5/reactive/oauth2/client/authorized-clients.html
- **Spring Security 6.5 API — OAuth2ClientHttpRequestInterceptor:** registration/principal resolvers và failure handler. https://docs.spring.io/spring-security/reference/6.5/api/java/org/springframework/security/oauth2/client/web/client/OAuth2ClientHttpRequestInterceptor.html
- **Spring Security 6.5 API — ServerOAuth2AuthorizedClientExchangeFilterFunction:** constructor-specific failure handler behavior. https://docs.spring.io/spring-security/reference/6.5/api/java/org/springframework/security/oauth2/client/web/reactive/function/client/ServerOAuth2AuthorizedClientExchangeFilterFunction.html
- **Spring Security 6.5 — Authorization Grants:** client credentials, authorization code và refresh token. https://docs.spring.io/spring-security/reference/6.5/servlet/oauth2/client/authorization-grants.html
- **Spring Framework — RestClient:** interception, request/response lifecycle. https://docs.spring.io/spring-framework/reference/integration/rest-clients.html
- **Spring Framework — WebClient:** exchange filters, network and cancellation. https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html
- **RFC 6749 — OAuth 2.0 Authorization Framework:** grant types, access/refresh token. https://www.rfc-editor.org/rfc/rfc6749
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** Authorization header và WWW-Authenticate. https://www.rfc-editor.org/rfc/rfc6750
- **RFC 7636 — PKCE:** proof key for code exchange. https://www.rfc-editor.org/rfc/rfc7636
- **RFC 9700 — OAuth 2.0 Security Best Current Practice:** bảo vệ credentials, redirects và các luồng kém an toàn. https://www.rfc-editor.org/rfc/rfc9700

**Ghi nhớ:** `OAuth2AuthorizedClientManager` và `ReactiveOAuth2AuthorizedClientManager` chịu trách nhiệm **tìm, cấp, tái cấp và lưu trạng thái token**. RestClient interceptor hoặc WebClient filter mới gắn Bearer token vào HTTP request. Hãy chọn đúng manager theo **Servlet/Reactive** và **web request/background service**, giữ registration/principal key đúng phạm vi, xử lý token expiry và 401/403 theo hai bề mặt lỗi khác nhau, không làm lộ token qua URL/logs và xác minh bằng HTTP stub lẫn metrics thật.
