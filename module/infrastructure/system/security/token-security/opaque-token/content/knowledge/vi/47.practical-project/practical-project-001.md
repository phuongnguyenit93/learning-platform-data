# Tạo authorization server phát hành opaque access token

> **Chương:** Dự án thực hành  
> **Bài học:** Tạo authorization server  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Mục tiêu dự án:** Xây dựng Authorization Server OAuth 2.0 bằng Spring Authorization Server, phát hành opaque/reference access token, xác minh Resource Server qua introspection, quản lý Client credentials, scope, audience, thời hạn và thu hồi token; lưu authorization state bền vững, kiểm thử các trường hợp lỗi và chuẩn bị vận hành.

Dự án này xây dựng một luồng service-to-service có đầy đủ trust boundaries:

- **Authorization Server (AS):** xác thực OAuth Client, phát hành opaque access token, lưu authorization state và cung cấp introspection/revocation endpoints.
- **OAuth Client:** lấy token bằng Client Credentials grant và gọi Resource API.
- **Resource Server (RS):** xác minh token qua AS introspection, kiểm audience/scope và thực thi authorization nghiệp vụ.
- **Database:** lưu Registered Clients và OAuth authorizations.
- **Operations:** bảo vệ credentials, TLS, cache/revocation semantics, observability và incident response.

Ta dùng Spring Boot, Spring Security và Spring Authorization Server. Chọn các phiên bản tương thích theo BOM và compatibility matrix chính thức tại thời điểm triển khai; không trộn tùy ý phiên bản Boot, Security và Authorization Server. Code samples là skeleton học tập, phải build và chạy integration tests với đúng dependency versions trước production.

## 1. Kiến trúc và luồng hoàn chỉnh

### 1.1. Sơ đồ thành phần

~~~mermaid
flowchart LR
    C["OAuth Client<br/>batch-worker"] -->|"1. Client Credentials"| AS["Authorization Server"]
    AS --> DB[("Authorization DB")]
    AS -->|"2. Opaque access token"| C
    C -->|"3. Bearer token"| RS["Resource Server<br/>orders-api"]
    RS -->|"4. Introspection + RS authentication"| AS
    AS --> DB
    RS -->|"5. active + aud + exp + scope"| P["Authorization policy"]
    P -->|"6. Allow / deny"| API["Orders API"]
~~~

### 1.2. Sequence diagram

~~~mermaid
sequenceDiagram
    participant C as OAuth Client
    participant AS as Authorization Server
    participant DB as Authorization DB
    participant RS as Orders Resource Server

    C->>AS: POST /oauth2/token (client authentication)
    AS->>DB: Load RegisteredClient and grant policy
    AS->>DB: Persist authorization
    AS-->>C: access_token (opaque), token_type, expires_in
    C->>RS: GET /api/orders with Bearer token
    RS->>AS: POST /oauth2/introspect (RS client authentication)
    AS->>DB: Resolve token and current authorization state
    DB-->>AS: Token metadata / revoked state
    AS-->>RS: active, scope, aud, exp, sub, client_id
    RS->>RS: Validate profile, audience, expiry and scope
    RS-->>C: 200 or 401/403
~~~

### 1.3. Luồng trust

1. OAuth Client xác thực với AS bằng confidential-client credential.
2. AS kiểm Client registration, grant type, allowed scopes và token settings.
3. AS phát reference access token và lưu authorization state.
4. Client gửi token như Bearer credential đến RS qua TLS.
5. RS xác thực chính nó với AS ở introspection endpoint.
6. AS trả active state và metadata theo profile.
7. RS kiểm audience, expiration, scope và domain authorization trước khi xử lý request.

RS caller authentication và access token do Client trình lên là hai credential khác nhau. Không dùng một secret chung cho mọi Resource Servers.

### 1.4. Phạm vi bản thực hành

Bản nền tập trung vào **Client Credentials grant** cho service-to-service. Nó không triển khai đăng nhập người dùng, consent UI, federation, multi-tenant administration hoặc OIDC. Phần mở rộng Authorization Code + PKCE được nêu ở cuối bài; không bật các grant không cần thiết chỉ để có nhiều endpoint.

## 2. Kết quả cần đạt và tiêu chí nghiệm thu

Sau khi hoàn thành, dự án cần chứng minh:

- AS khởi động với issuer và OAuth endpoints được cấu hình rõ.
- Client hợp lệ lấy được access token dạng reference/opaque.
- Token không phải JWT để Client/RS tự decode.
- RS gọi introspection bằng credential riêng.
- Token active đúng audience và scope được phép gọi API.
- Token inactive, hết hạn hoặc sai audience bị từ chối.
- Token hợp lệ nhưng thiếu scope nhận 403 theo API contract.
- Revocation làm token trở thành inactive theo consistency/freshness guarantees của AS.
- Client secret không nằm trong source control hoặc logs.
- Registered Client và authorization state được lưu bằng JDBC ở môi trường cần persistence.
- Integration tests kiểm raw Bearer header, introspection request và no-side-effect behavior.

### 2.1. Definition of Done

| Hạng mục | Bằng chứng |
|---|---|
| AS startup | Health/readiness và issuer configuration |
| Client registration | RegisteredClient trong database |
| Opaque issuance | Token response và opaque validation path |
| Introspection | HTTP integration test trả active=true |
| Authorization | Audience/scope positive và negative tests |
| Revocation | Token active=false sau revoke |
| Persistence | Restart không mất Registered Clients/authorizations |
| Secret hygiene | Scan repo/log/test artifacts |
| Resilience | AS timeout/TLS/5xx fail-closed tests |
| Documentation | Runbook và config profile |

### 2.2. Không được xem các điều sau là nghiệm thu

- Token chỉ “trông random”.
- HTTP 200 từ introspection mà không kiểm active.
- active=true nhưng không kiểm audience hoặc scope.
- Unit test mock principal mà không test HTTP Bearer flow.
- Secret được hardcode vì repository private.
- Demo H2 in-memory được gọi là persistence production.
- Cache TTL dài nhưng tuyên bố revoke tức thời.

## 3. Công nghệ và dependency

### 3.1. Stack đề xuất

| Thành phần | Công nghệ |
|---|---|
| Language/runtime | Java LTS được tổ chức hỗ trợ |
| Framework | Spring Boot |
| Security | Spring Security |
| Authorization Server | Spring Authorization Server |
| Persistence | PostgreSQL hoặc database tương thích JDBC |
| Migration | Flyway hoặc Liquibase |
| Resource Server | Spring Security OAuth2 Resource Server |
| Tests | JUnit, Spring Security Test, MockMvc/WebTestClient, Testcontainers |
| Telemetry | Micrometer/OTel theo platform |

### 3.2. Dependency cho Authorization Server

Maven dependencies minh họa:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-security</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.security</groupId>
        <artifactId>spring-security-oauth2-authorization-server</artifactId>
        <version>VERSION_COMPATIBLE_WITH_BOOT_BOM</version>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-jdbc</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
    <dependency>
        <groupId>org.postgresql</groupId>
        <artifactId>postgresql</artifactId>
        <scope>runtime</scope>
    </dependency>
    <dependency>
        <groupId>org.flywaydb</groupId>
        <artifactId>flyway-core</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.springframework.security</groupId>
        <artifactId>spring-security-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

Version placeholder phải được thay bằng phiên bản đã xác minh tương thích. Không để literal placeholder trong build dùng để release.

### 3.3. Dependency cho Resource Server

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-security</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

Không cần thêm Authorization Server dependency vào RS chỉ để introspect. Resource Server dùng OAuth2 Resource Server support và một introspection endpoint được cấu hình.

### 3.4. Vì sao chọn REFERENCE token?

Spring Authorization Server hỗ trợ access token format REFERENCE. AS giữ authorization state và RS tra cứu trạng thái qua introspection. Nếu chọn SELF_CONTAINED, AS thường phát JWT access token và RS có thể xác minh cục bộ bằng key/claims. Dự án này chủ đích dùng REFERENCE cho access token.

### 3.5. Có cần JWK signing key không?

Bản service-to-service chỉ phát opaque access tokens, không bật OIDC và không phát JWT access token, nên không cần tạo signing key chỉ để làm token opaque. Nếu sau này bật OIDC ID Token hoặc JWT access token, phải bổ sung JWK lifecycle, key rotation, JWKS endpoint và tests riêng. Không nhầm Client secret với signing key.

## 4. Cấu trúc project

Có thể dùng một repository multi-module hoặc hai applications độc lập. Cấu trúc minh họa:

~~~text
opaque-auth-lab/
  authorization-server/
    src/main/java/com/example/auth/
      AuthorizationServerApplication.java
      SecurityConfiguration.java
      AuthorizationPersistenceConfiguration.java
      ClientRegistrationConfiguration.java
      TokenConfiguration.java
    src/main/resources/
      application.yml
      db/migration/
        V1__authorization_server_schema.sql
  orders-api/
    src/main/java/com/example/orders/
      OrdersApiApplication.java
      ResourceServerConfiguration.java
      OrdersController.java
      OrderAuthorizationService.java
    src/main/resources/
      application.yml
  integration-tests/
    src/test/java/com/example/security/
      TokenIssuanceIntegrationTest.java
      IntrospectionIntegrationTest.java
      RevocationIntegrationTest.java
      AuthorizationPolicyIntegrationTest.java
  README.md
~~~

### 4.1. Trách nhiệm package

- SecurityConfiguration: endpoint filter chains và Authorization Server settings.
- AuthorizationPersistenceConfiguration: JDBC repositories.
- ClientRegistrationConfiguration: Client registration/seed workflow.
- TokenConfiguration: access-token generator và custom claims.
- ResourceServerConfiguration: introspector, audience validator và HTTP authorization rules.
- OrdersController: API demo, không tự parse token.
- integration-tests: kiểm wire contract giữa Client, AS và RS.

### 4.2. Không gộp AS và RS vì tiện demo

Có thể chạy hai ứng dụng trong cùng repository, nhưng giữ hai process/configuration boundaries. Nếu AS và RS cùng process trong production, phải có lý do kiến trúc và vẫn tách Client credentials, endpoints, policies và operational ownership.

## 5. Khởi tạo Authorization Server application

### 5.1. Main class

~~~java
package com.example.auth;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class AuthorizationServerApplication {
    public static void main(String[] args) {
        SpringApplication.run(AuthorizationServerApplication.class, args);
    }
}
~~~

### 5.2. Cấu hình cơ bản

~~~yaml
server:
  port: 9000
  forward-headers-strategy: framework

spring:
  application:
    name: authorization-server
  datasource:
    url: jdbc:postgresql://localhost:5432/oauth_auth
    username: oauth_auth
    password: LOCAL_DEV_PASSWORD_ONLY
  flyway:
    enabled: true

logging:
  level:
    org.springframework.security: INFO
~~~

LOCAL_DEV_PASSWORD_ONLY chỉ là giá trị minh họa local; không dùng literal này ở production. Production inject database credential từ secret manager. Nếu chạy sau reverse proxy, chỉ trust forwarded headers từ proxy được cấu hình rõ; không tin header do Internet Client gửi trực tiếp.

### 5.3. Issuer phải ổn định

Issuer là identity của Authorization Server và phải khớp URL mà Clients/RS tin cậy. Local có thể dùng http://localhost:9000; production dùng HTTPS canonical URL. Không để issuer thay đổi tùy Host header không được trust.

### 5.4. Authorization Server settings

~~~java
@Bean
AuthorizationServerSettings authorizationServerSettings() {
    return AuthorizationServerSettings.builder()
        .issuer("http://localhost:9000")
        .build();
}
~~~

Spring Authorization Server cung cấp endpoint defaults như token, introspection và revocation. Chỉ override endpoint paths khi có yêu cầu rõ và cập nhật discovery/configuration/tests đồng bộ.

## 6. Cấu hình security filter chains cho Authorization Server

Authorization Server endpoints cần chain riêng, đặt trước chain ứng dụng thông thường. Chain thứ hai xử lý các route ngoài OAuth endpoints.

### 6.1. Authorization Server chain

~~~java
package com.example.auth;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.oauth2.server.authorization.config.annotation.web.configurers.OAuth2AuthorizationServerConfigurer;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class SecurityConfiguration {

    @Bean
    @Order(1)
    SecurityFilterChain authorizationServerSecurityFilterChain(
            HttpSecurity http) throws Exception {

        OAuth2AuthorizationServerConfigurer authorizationServer =
            OAuth2AuthorizationServerConfigurer.authorizationServer();

        http
            .securityMatcher(authorizationServer.getEndpointsMatcher())
            .with(authorizationServer, Customizer.withDefaults())
            .authorizeHttpRequests(authorize ->
                authorize.anyRequest().authenticated());

        return http.build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain applicationSecurityFilterChain(
            HttpSecurity http) throws Exception {

        http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/actuator/health", "/actuator/info").permitAll()
                .anyRequest().denyAll());

        return http.build();
    }
}
~~~

Đây là API style của các bản Spring Authorization Server hiện đại; xác minh package/builder theo version BOM đã pin. Nếu project dùng API khác hoặc nhiều chains, kiểm matcher order và endpoint matcher bằng integration tests.

### 6.2. Vì sao cần hai chains?

- OAuth endpoints dùng protocol-specific filters/providers.
- Bản Client Credentials không cần form login/user store; chain thứ hai deny route không thuộc OAuth endpoints. Khi mở rộng Authorization Code + PKCE, thêm user authentication chain và form login có chủ đích.
- Order 1 bảo đảm OAuth endpoint matcher được xử lý trước.
- Chain thứ hai không được mở toàn bộ ứng dụng bằng permitAll.
- Health endpoints chỉ public nếu deployment policy cho phép; production có thể expose qua internal management port.

### 6.3. Không dùng form login thay Client authentication

Client Credentials request dùng Client authentication như client_secret_basic hoặc private_key_jwt/mTLS theo profile. Form login xác thực người dùng. Không gửi username/password người dùng vào token endpoint theo password grant; Resource Owner Password Credentials grant không còn được khuyến nghị cho thiết kế mới.

## 7. Lưu Registered Clients và authorization state bằng JDBC

In-memory repository tiện cho demo nhưng mất state khi restart. Dự án dùng JDBC repositories cho Registered Client và authorization records.

### 7.1. Data access beans

~~~java
package com.example.auth;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.oauth2.server.authorization.JdbcOAuth2AuthorizationService;
import org.springframework.security.oauth2.server.authorization.OAuth2AuthorizationService;
import org.springframework.security.oauth2.server.authorization.client.JdbcRegisteredClientRepository;
import org.springframework.security.oauth2.server.authorization.client.RegisteredClientRepository;

@Configuration
public class AuthorizationPersistenceConfiguration {

    @Bean
    RegisteredClientRepository registeredClientRepository(
            JdbcTemplate jdbcTemplate) {
        return new JdbcRegisteredClientRepository(jdbcTemplate);
    }

    @Bean
    OAuth2AuthorizationService authorizationService(
            JdbcTemplate jdbcTemplate,
            RegisteredClientRepository clients) {
        return new JdbcOAuth2AuthorizationService(
            jdbcTemplate, clients);
    }
}
~~~

### 7.2. Schema database

Spring Authorization Server phân phối schema SQL cho JDBC repositories. Dùng đúng schema đi kèm phiên bản dependency đã pin; đưa nội dung tương ứng vào Flyway/Liquibase migrations của ứng dụng. Các bảng thường gồm:
- oauth2_registered_client
- oauth2_authorization
- oauth2_authorization_consent nếu bật consent flow

Không tự viết lại schema theo trí nhớ hoặc copy schema từ phiên bản khác. Migration cần được review, version hóa và test upgrade từ database cũ.

### 7.3. Data retention

Authorization records có thể lưu access token, refresh token, authorization code metadata hoặc token attributes tùy grant. Xác định retention, cleanup, encryption-at-rest, backup access và deletion policy. Không export raw token values trong database dump/log.

### 7.4. Transaction và consistency

Token issuance, authorization persistence và revocation phải có semantics nhất quán. Nếu AS trả token thành công nhưng state không được lưu, introspection có thể không tìm thấy token. Integration test phải kiểm transaction/error behavior với database thật hoặc Testcontainers.

## 8. Đăng ký OAuth Client và cấu hình token format REFERENCE

### 8.1. RegisteredClient cho Client Credentials

~~~java
package com.example.auth;

import java.time.Duration;
import java.util.UUID;

import org.springframework.boot.CommandLineRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.oauth2.core.AuthorizationGrantType;
import org.springframework.security.oauth2.core.ClientAuthenticationMethod;
import org.springframework.security.oauth2.server.authorization.client.RegisteredClient;
import org.springframework.security.oauth2.server.authorization.client.RegisteredClientRepository;
import org.springframework.security.oauth2.server.authorization.settings.ClientSettings;
import org.springframework.security.oauth2.server.authorization.settings.OAuth2TokenFormat;
import org.springframework.security.oauth2.server.authorization.settings.TokenSettings;

@Configuration
public class ClientRegistrationConfiguration {

    @Bean
    CommandLineRunner seedDemoClient(
            RegisteredClientRepository clients,
            PasswordEncoder passwordEncoder) {

        return args -> {
            if (clients.findByClientId("batch-worker") == null) {
                String secret = requireEnvironment("BATCH_WORKER_CLIENT_SECRET");
                RegisteredClient client = RegisteredClient
                    .withId(UUID.randomUUID().toString())
                    .clientId("batch-worker")
                    .clientSecret(passwordEncoder.encode(secret))
                    .clientAuthenticationMethod(
                        ClientAuthenticationMethod.CLIENT_SECRET_BASIC)
                    .authorizationGrantType(AuthorizationGrantType.CLIENT_CREDENTIALS)
                    .scope("orders.read")
                    .scope("orders.write")
                    .tokenSettings(TokenSettings.builder()
                        .accessTokenFormat(OAuth2TokenFormat.REFERENCE)
                        .accessTokenTimeToLive(Duration.ofMinutes(5))
                        .build())
                    .clientSettings(ClientSettings.builder()
                        .requireAuthorizationConsent(false)
                        .build())
                    .build();

                clients.save(client);
            }
        };
    }

    private static String requireEnvironment(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException(name + " must be provided");
        }
        return value;
    }
}
~~~

Đoạn code minh họa seed một Client cho local lab. Trong production, quản lý registration qua administrative workflow được bảo vệ, không seed Client bí mật từ môi trường bằng runner chạy mỗi lần deploy. Runner chỉ thêm khi chưa tồn tại, không cập nhật secret đã đổi.

### 8.2. PasswordEncoder

~~~java
@Bean
PasswordEncoder passwordEncoder() {
    return new BCryptPasswordEncoder();
}
~~~

Dùng password encoder được Spring hỗ trợ và phù hợp policy tổ chức. Nếu dùng DelegatingPasswordEncoder, đảm bảo hash lưu trong database có prefix encoding phù hợp. Client secret phải entropy đủ, có rotation và không log.

### 8.3. Token settings

- REFERENCE: yêu cầu access token dạng opaque/reference.
- accessTokenTimeToLive: lifetime của access token.
- refreshTokenTimeToLive: chỉ cấu hình nếu grant/client cần refresh token.
- Reuse/rotation settings: cấu hình theo grant và version support.

Client Credentials grant không cấp refresh token theo flow thông thường; Client xin token mới khi access token hết hạn. Không bật refresh token cho machine client nếu không có lý do và policy cụ thể.

### 8.4. Không dùng một Client cho mọi vai trò

Trong production, tách:
- OAuth Client xin token (ví dụ batch-worker).
- Resource Server client gọi introspection (ví dụ orders-api-rs).
- Administrative client quản lý registrations/revocation nếu cần.

Mỗi credential có least privilege, owner, rotation và audit riêng. Base demo có thể dùng một registration để đơn giản, nhưng production architecture nên phân tách identities.

## 9. Đăng ký Resource Server client riêng cho introspection

RS là confidential client khi gọi introspection. Tạo một registration riêng, không dùng credential của machine client gọi Orders API.

### 9.1. Seed Resource Server caller

Thêm block này vào cùng CommandLineRunner sau đoạn đăng ký batch-worker. Kiểm tra tồn tại độc lập để một Client đã có không ngăn registration còn lại được tạo:

~~~java
if (clients.findByClientId("orders-api-rs") == null) {
    RegisteredClient resourceServerClient = RegisteredClient
        .withId(UUID.randomUUID().toString())
        .clientId("orders-api-rs")
        .clientSecret(passwordEncoder.encode(
            requireEnvironment("ORDERS_API_RS_CLIENT_SECRET")))
        .clientAuthenticationMethod(ClientAuthenticationMethod.CLIENT_SECRET_BASIC)
        .authorizationGrantType(AuthorizationGrantType.CLIENT_CREDENTIALS)
        .scope("introspection.call")
        .tokenSettings(TokenSettings.builder()
            .accessTokenFormat(OAuth2TokenFormat.REFERENCE)
            .accessTokenTimeToLive(Duration.ofMinutes(2))
            .build())
        .clientSettings(ClientSettings.builder()
            .requireAuthorizationConsent(false)
            .build())
        .build();

    clients.save(resourceServerClient);
}
~~~

Hàm requireEnvironment là helper ứng dụng phải tự viết để kiểm biến môi trường không rỗng. Scope introspection.call ở ví dụ là metadata registration minh họa; không giả định Spring tự diễn giải scope đó thành quyền introspect.

### 9.2. Authorization của introspection caller

OAuth 2.0 Token Introspection yêu cầu endpoint được bảo vệ và AS xác thực caller. Trong production, xác định rõ RS nào được phép introspect token nào. Có thể dùng custom endpoint authorization/provider, AS policy theo client/resource, caller mTLS hoặc tách AS trust domains. Không cho mọi OAuth Client đã đăng ký quyền tra cứu trạng thái token của mọi resource nếu đó không phải policy dự kiến.

### 9.3. Secret rotation

RS caller secret có owner, version, creation/expiry date và rotation runbook. Nếu hỗ trợ overlap:
1. AS nhận credential mới.
2. RS rollout credential mới.
3. Kiểm introspection thành công từ mọi replica.
4. Thu hồi credential cũ.
5. Kiểm logs/metrics không còn caller cũ.

Không log Basic Authorization header hoặc secret.

## 10. Cấu hình PasswordEncoder và token generator

### 10.1. PasswordEncoder bean

~~~java
package com.example.auth;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.security.crypto.password.PasswordEncoder;

@Configuration
public class PasswordConfiguration {
    @Bean
    PasswordEncoder passwordEncoder() {
        return new BCryptPasswordEncoder();
    }
}
~~~

Chọn strength và encoder theo policy/security baseline của tổ chức. Nếu cần nâng cấp encoder, dùng DelegatingPasswordEncoder hoặc migration strategy để hash cũ vẫn được xác minh trong thời gian chuyển đổi. Không dùng plaintext comparison.

### 10.2. Access token customizer

Ta muốn introspection response có audience dành riêng cho Orders API. Customizer thêm claim vào token metadata được AS lưu cùng authorization.

~~~java
package com.example.auth;

import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.authorization.OAuth2TokenType;
import org.springframework.security.oauth2.server.authorization.token.OAuth2TokenClaimsContext;
import org.springframework.security.oauth2.server.authorization.token.OAuth2TokenCustomizer;

@Configuration
public class TokenConfiguration {

    @Bean
    OAuth2TokenCustomizer<OAuth2TokenClaimsContext> accessTokenCustomizer() {
        return context -> {
            if (OAuth2TokenType.ACCESS_TOKEN.equals(context.getTokenType())) {
                context.getClaims().claim("aud", List.of("orders-api"));
            }
        };
    }
}
~~~

Audience phải đến từ resource/client grant policy đáng tin, không lấy tùy tiện từ request header. Ví dụ cố định một audience để bài lab đơn giản; multi-resource AS cần mapping theo client/resource indicator và không cấp audience rộng mặc định.

### 10.3. Reference access token generator

~~~java
package com.example.auth;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.authorization.token.DelegatingOAuth2TokenGenerator;
import org.springframework.security.oauth2.server.authorization.token.OAuth2AccessTokenGenerator;
import org.springframework.security.oauth2.server.authorization.token.OAuth2RefreshTokenGenerator;
import org.springframework.security.oauth2.server.authorization.token.OAuth2TokenClaimsContext;
import org.springframework.security.oauth2.server.authorization.token.OAuth2TokenCustomizer;
import org.springframework.security.oauth2.server.authorization.token.OAuth2TokenGenerator;

@Configuration
public class OpaqueTokenGeneratorConfiguration {

    @Bean
    OAuth2TokenGenerator<?> tokenGenerator(
            OAuth2TokenCustomizer<OAuth2TokenClaimsContext> accessTokenCustomizer) {

        OAuth2AccessTokenGenerator accessTokenGenerator =
            new OAuth2AccessTokenGenerator();
        accessTokenGenerator.setAccessTokenCustomizer(accessTokenCustomizer);

        return new DelegatingOAuth2TokenGenerator(
            accessTokenGenerator,
            new OAuth2RefreshTokenGenerator());
    }
}
~~~

Các class generator nằm trong Spring Authorization Server token package. Cấu hình thực tế phải khớp API version đã pin. Với Client Credentials, refresh token thường không được cấp; refresh generator phục vụ các grant khác nếu được bật.

### 10.4. Gắn generator vào Authorization Server configurer

Trong Authorization Server filter chain, inject generator và gắn vào configurer:

~~~java
@Bean
@Order(1)
SecurityFilterChain authorizationServerSecurityFilterChain(
        HttpSecurity http,
        OAuth2TokenGenerator<?> tokenGenerator) throws Exception {

    OAuth2AuthorizationServerConfigurer authorizationServer =
        OAuth2AuthorizationServerConfigurer.authorizationServer();

    http
        .securityMatcher(authorizationServer.getEndpointsMatcher())
        .with(authorizationServer, server ->
            server.tokenGenerator(tokenGenerator))
        .authorizeHttpRequests(authorize ->
            authorize.anyRequest().authenticated());

    return http.build();
}
~~~

Thay phần khai báo bean ở mục 6.1 bằng phiên bản này và giữ lại chain thứ hai ở mục 6.1. Không khai báo hai bean có cùng vai trò. API fluent có thể thay đổi theo phiên bản.

### 10.5. Claims trong introspection response

Kiểm thực tế AS trả audience trong introspection response sau khi customizer chạy. Đừng suy luận chỉ từ việc customizer không throw exception. Nếu claim không được lưu/trả theo profile, điều chỉnh customizer/provider hoặc AS contract và giữ test để phát hiện regression.

## 11. Cấu hình Authorization Server endpoints

### 11.1. Endpoint paths mặc định

Các endpoint tiêu biểu:

| Endpoint | Vai trò |
|---|---|
| POST /oauth2/token | Token issuance |
| POST /oauth2/introspect | Introspection |
| POST /oauth2/revoke | Token revocation |
| GET /.well-known/oauth-authorization-server | Metadata/discovery nếu bật |
| GET /oauth2/jwks | JWK Set nếu cấu hình key source và endpoint cần thiết |

Với opaque-only access token, JWK Set không cần để xác minh access token. Có thể vẫn cần JWK nếu bật OIDC hoặc JWT khác; không bật endpoint không dùng.

### 11.2. Kiểm endpoint thật sau startup

Metadata/discovery và endpoint paths phụ thuộc Authorization Server settings/configuration. Dùng discovery document hoặc integration test để xác nhận URL thực; không đoán từ path mặc định nếu đã override.

### 11.3. Introspection không phải public API

Introspection endpoint phải yêu cầu RS client authentication và policy authorization. Không mở permitAll, không cho Browser/Client end-user gọi trực tiếp, không cho Client chọn introspection URL.

### 11.4. Revocation endpoint

Token revocation được gọi qua AS theo RFC 7009. Client authentication và quyền revoke phụ thuộc token/client association và AS policy. HTTP success từ revocation endpoint không chứng minh mọi RS đã xóa cache; phải đo propagation/freshness.

## 12. Chạy Authorization Server local

### 12.1. Chuẩn bị database

Tạo database local và user riêng:

~~~sql
CREATE DATABASE oauth_auth;
CREATE USER oauth_auth WITH ENCRYPTED PASSWORD 'replace-local-password';
GRANT ALL PRIVILEGES ON DATABASE oauth_auth TO oauth_auth;
~~~

Đây chỉ là lệnh cho local lab. Quyền schema/database của PostgreSQL có thể cần cấp riêng theo version và migration user. Production tách migration role và runtime role với quyền tối thiểu.

### 12.2. Áp dụng schema

Lấy schema SQL từ đúng phiên bản Spring Authorization Server đã pin, đưa vào Flyway migration versioned. Kiểm schema bằng test migration từ database rỗng và upgrade từ phiên bản trước. Không paste schema cũ không tương thích.

### 12.3. Cung cấp Client secrets local

Đặt biến môi trường BATCH_WORKER_CLIENT_SECRET và ORDERS_API_RS_CLIENT_SECRET trong terminal/session local. Dùng giá trị random riêng; không truyền secrets qua shell history, command line args hoặc file được commit.

### 12.4. Start AS

~~~bash
./mvnw -pl authorization-server spring-boot:run
~~~

Nếu dùng multi-module Maven, kiểm parent/module configuration và profile. Khi startup fail, đọc lỗi bean/schema/version; không tắt security hoặc bỏ JDBC để làm cho app chạy qua.

### 12.5. Smoke checks

- Application port mở.
- Issuer metadata phản ánh canonical issuer.
- Token endpoint reachable qua TLS ở môi trường được cấu hình.
- Database tables được migrate.
- Registered Clients tồn tại.
- Introspection và revocation endpoints được bảo vệ.

## 13. Xin opaque access token bằng Client Credentials

### 13.1. Token request

~~~bash
curl --request POST \
  --user "batch-worker:CLIENT_SECRET_FROM_SECRET_MANAGER" \
  --header "Content-Type: application/x-www-form-urlencoded" \
  --data-urlencode "grant_type=client_credentials" \
  --data-urlencode "scope=orders.read" \
  http://localhost:9000/oauth2/token
~~~

Đây là ví dụ local qua HTTP. Chỉ dùng HTTP trên loopback/dev network; production luôn dùng HTTPS. Thay placeholder bằng secret qua cơ chế an toàn, không đưa vào script committed.

### 13.2. Token response mong đợi

~~~json
{
  "access_token": "opaque-reference-value",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "orders.read"
}
~~~

Giá trị token thực sẽ do AS sinh. Không phụ thuộc exact length/character set; Client treat access token như secret opaque string. Không decode, log hoặc đưa token vào URL.

### 13.3. Kiểm tra token format

Reference token thường không có JWT claims contract; nhưng đừng viết test chỉ dựa vào việc token không có hai dấu chấm. Kiểm bằng contract: token được AS lưu, introspection tìm thấy active state và RS không tự parse token.

### 13.4. Scope granted

AS có thể trả scope granted khác requested scope theo policy. Client phải dùng metadata response; RS vẫn kiểm actual scope trong introspection response. Không giả định request scope tự động được cấp.

### 13.5. Client credentials không phải user identity

Với Client Credentials, subject có thể đại diện Client/service theo AS implementation. Không mô tả batch-worker như một end-user. Nếu API cần acting-user context, dùng grant/delegation/token exchange phù hợp và model subject/actor rõ.

## 14. Introspection thủ công để xác minh token

### 14.1. Request

~~~bash
curl --request POST \
  --user "orders-api-rs:RS_CLIENT_SECRET_FROM_SECRET_MANAGER" \
  --header "Content-Type: application/x-www-form-urlencoded" \
  --data-urlencode "token=OPAQUE_ACCESS_TOKEN" \
  --data-urlencode "token_type_hint=access_token" \
  http://localhost:9000/oauth2/introspect
~~~

Dùng credential của Resource Server caller, không dùng secret của end-user hoặc gửi refresh token. Lệnh trên minh họa local; production dùng HTTPS.

### 14.2. Active response

~~~json
{
  "active": true,
  "scope": "orders.read",
  "client_id": "batch-worker",
  "sub": "batch-worker",
  "aud": ["orders-api"],
  "exp": 4102444800
}
~~~

Đây là response shape minh họa theo AS profile. Các claim fields và kiểu dữ liệu phải được xác nhận bằng integration test; không phải mọi AS đều trả tất cả fields theo mặc định.

### 14.3. Inactive response

~~~json
{
  "active": false
}
~~~

AS có thể trả ít metadata hơn khi token inactive. RS phải coi active=false là invalid credential và không tạo principal.

### 14.4. Không expose token trong terminal history

Trong lab, token placeholder được dùng để trình bày. Khi chạy thực tế, tránh paste live bearer token vào shell history, CI logs, shared terminal recording hoặc screenshots. Dùng test fixture/synthetic token cho diagnostics.

## 15. Xây Resource Server Orders API

### 15.1. Main class

~~~java
package com.example.orders;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class OrdersApiApplication {
    public static void main(String[] args) {
        SpringApplication.run(OrdersApiApplication.class, args);
    }
}
~~~

### 15.2. Resource Server configuration properties

~~~yaml
server:
  port: 8081

spring:
  application:
    name: orders-api
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.internal.example.vn/oauth2/introspect
          client-id: orders-api-rs
          client-secret: INJECT_FROM_SECRET_MANAGER
~~~

Trong local lab, introspection URI có thể trỏ tới localhost AS. Production phải dùng HTTPS canonical endpoint và inject secret qua secret manager/environment binding; literal INJECT_FROM_SECRET_MANAGER không phải secret hợp lệ.

### 15.3. Cấu hình audience validator tùy chỉnh

Mặc định opaque introspector xác minh trạng thái token theo AS response. Resource-specific audience là policy của ứng dụng nếu AS profile cung cấp claim này. Bọc introspector để kiểm audience trước khi trả principal:

~~~java
package com.example.orders;

import java.util.Collection;

import org.springframework.core.env.Environment;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticationException;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2ErrorCodes;
import org.springframework.security.oauth2.server.resource.introspection.NimbusOpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

@Configuration
public class ResourceServerTokenConfiguration {

    @Bean
    OpaqueTokenIntrospector audienceCheckingIntrospector(
            Environment environment) {
        OpaqueTokenIntrospector delegate =
            new NimbusOpaqueTokenIntrospector(
                environment.getRequiredProperty(
                    "spring.security.oauth2.resourceserver.opaquetoken.introspection-uri"),
                environment.getRequiredProperty(
                    "spring.security.oauth2.resourceserver.opaquetoken.client-id"),
                environment.getRequiredProperty(
                    "spring.security.oauth2.resourceserver.opaquetoken.client-secret"));

        return token -> {
            OAuth2AuthenticatedPrincipal principal =
                delegate.introspect(token);

            Object rawAudience = principal.getAttribute("aud");
            if (!(rawAudience instanceof Collection<?> audiences)
                    || !audiences.contains("orders-api")) {
                throw new OAuth2AuthenticationException(
                    new OAuth2Error(
                        OAuth2ErrorCodes.INVALID_TOKEN,
                        "Token audience is not accepted by orders-api",
                        null));
            }

            return principal;
        };
    }
}
~~~

Đây là code minh họa theo API Spring Security; xác minh constructor, package và claim conversion trên BOM đã pin. Nếu AS trả aud dưới dạng String thay vì Collection, hãy sửa AS profile hoặc parser theo contract đã thống nhất; không tự chấp nhận mọi kiểu mơ hồ. Không trả raw token trong exception.

### 15.4. Timeout và HTTP client

Ví dụ tối giản ở trên chưa thể hiện connect/read/response timeouts, connection pool, TLS trust, retry budget hoặc circuit breaker. Trong production, cấu hình HTTP client/RestOperations được introspector dùng theo đúng Spring version; kiểm timeout tổng nằm trong API deadline. Không retry active=false và không fallback sang JWT khi AS unavailable.

### 15.5. Scope conversion

Spring Security opaque-token support thường chuyển scope trong principal thành authorities dạng SCOPE_*. Kiểm thực tế authority mapping trong test theo version đã pin. Không tự viết prefix matching hoặc union authorities từ principal cũ.

## 16. Bảo vệ Orders API bằng scope

### 16.1. SecurityFilterChain

~~~java
package com.example.orders;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.http.HttpMethod;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class ResourceServerConfiguration {

    @Bean
    SecurityFilterChain apiSecurityFilterChain(HttpSecurity http)
            throws Exception {

        http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/actuator/health").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().denyAll())
            .csrf(csrf -> csrf.disable())
            .sessionManagement(session -> session
                .sessionCreationPolicy(
                    org.springframework.security.config.http.SessionCreationPolicy.STATELESS))
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults()));

        return http.build();
    }
}
~~~

CSRF được disable trong ví dụ này chỉ vì API chỉ nhận Bearer token qua Authorization header và không dùng cookie/session authentication. Nếu browser tự động gửi credential bằng cookie, phải thiết kế CSRF protection thay vì copy cấu hình này. Default deny áp dụng cho route chưa khai báo. Nếu đã khai báo custom OpaqueTokenIntrospector bean, Spring Boot/Resource Server wiring phải sử dụng đúng bean đó. Integration test phải xác nhận audience validator thực sự được gọi qua filter chain.

### 16.2. GET endpoint

~~~java
package com.example.orders;

import java.util.List;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
public class OrdersController {

    @GetMapping
    public List<String> listOrders() {
        return List.of("order-1001", "order-1002");
    }
}
~~~

Đây chỉ là demo response. Production không trả danh sách dữ liệu dựa vào scope duy nhất; domain layer vẫn phải lọc tenant, owner và object-level permission.

### 16.3. Scope là một lớp authorization

- Audience xác định API/resource mà token được cấp cho.
- Scope xác định loại thao tác được cấp.
- Tenant/ownership xác định đối tượng dữ liệu mà caller được phép truy cập.
- Business policy xác định trạng thái nghiệp vụ có cho phép thao tác hay không.

### 16.4. Không dùng authenticated() thay scope

Nếu route yêu cầu orders.write, token active nhưng chỉ có orders.read phải bị từ chối. Không nới policy xuống authenticated() chỉ để demo request trả 200.

## 17. Thu hồi opaque access token

### 17.1. Gọi revocation endpoint

Client sở hữu token dùng credential của chính Client để yêu cầu revoke:

~~~bash
curl --request POST \
  --user "batch-worker:CLIENT_SECRET_FROM_SECRET_MANAGER" \
  --header "Content-Type: application/x-www-form-urlencoded" \
  --data-urlencode "token=OPAQUE_ACCESS_TOKEN" \
  --data-urlencode "token_type_hint=access_token" \
  http://localhost:9000/oauth2/revoke
~~~

Đây là lệnh local lab. Production dùng HTTPS, secret injection và không lưu token trong shell history.

### 17.2. Kiểm tra sau revoke

Gọi introspection lại bằng Resource Server caller:

~~~bash
curl --request POST \
  --user "orders-api-rs:RS_CLIENT_SECRET_FROM_SECRET_MANAGER" \
  --header "Content-Type: application/x-www-form-urlencoded" \
  --data-urlencode "token=OPAQUE_ACCESS_TOKEN" \
  http://localhost:9000/oauth2/introspect
~~~

Kết quả kỳ vọng là active=false. Nếu AS dùng persistence/cache/replicas, test cần xác định thời gian propagation và consistency thực tế.

### 17.3. HTTP 200 không chứng minh token đã bị revoke

RFC 7009 được thiết kế để tránh token probing; endpoint có thể trả success ngay cả khi token không hợp lệ hoặc đã inactive. Vì vậy, test revocation phải kiểm trạng thái qua introspection hoặc hành vi RS, không chỉ assert HTTP status của revoke request.

### 17.4. Ai được revoke token?

Trong base lab, machine Client yêu cầu revoke token được cấp cho chính nó. Không cấp cho mọi Client quyền revoke token của Client khác. Administrative revocation là một workflow riêng, có authorization, audit và approval phù hợp.

### 17.5. Revocation và cache

Nếu RS cache active=true, token có thể tiếp tục được chấp nhận trong hard TTL còn lại. Base lab có thể không cache để đơn giản. Production phải đặt revoke-lag budget, invalidation strategy và tests; không tuyên bố revoke tức thời nếu còn positive cache.

## 18. Kiểm thử Authorization Server với MockMvc

### 18.1. Test dependencies

Dùng Spring Boot test, Spring Security Test và MockMvc cho Servlet stack. Nếu chạy AS bằng WebFlux, dùng WebTestClient tương ứng; không trộn hai stack.

### 18.2. Test token issuance

Test phải gửi request thật qua token endpoint với Client authentication:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class TokenIssuanceIntegrationTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void clientCredentialsReturnsReferenceAccessToken() throws Exception {
        mockMvc.perform(post("/oauth2/token")
                .with(httpBasic("batch-worker", "test-client-secret"))
                .contentType(MediaType.APPLICATION_FORM_URLENCODED)
                .param("grant_type", "client_credentials")
                .param("scope", "orders.read"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.access_token").isNotEmpty())
            .andExpect(jsonPath("$.token_type").value("Bearer"))
            .andExpect(jsonPath("$.expires_in").isNumber());
    }
}
~~~

Test secret phải là fixture riêng được inject vào test context và hash như registration thực. Không dùng production secret.

### 18.3. Test invalid client

- Unknown client ID.
- Wrong client secret.
- Unsupported client authentication method.
- Missing client authentication.
- Disabled/revoked client registration.

Expected result là OAuth error response phù hợp; không leak Client secret hoặc internal database details.

### 18.4. Test grant/scope policy

- Client Credentials được phép cho batch-worker.
- Client khác không được dùng grant nếu registration không cho phép.
- Scope không được cấp nếu Client không được đăng ký.
- Empty/unknown scope theo AS policy.
- Requested scope không được tự động nâng lên toàn bộ scopes.

### 18.5. Test persistence

Sau khi issue token, kiểm authorization record được lưu. Restart application hoặc tạo context mới với cùng database rồi introspect lại. Không dùng in-memory DB nếu mục tiêu test JDBC persistence.

## 19. Kiểm thử introspection và revocation contract

### 19.1. Introspection positive test

Dùng token vừa được AS phát và gọi HTTP introspection với Resource Server caller credentials. Assert:
- HTTP response đúng.
- active là boolean true.
- audience chứa orders-api.
- scope chứa orders.read.
- exp hợp lệ theo clock.
- client_id/sub đúng semantics của Client Credentials.
- không có field nhạy cảm ngoài profile cần thiết.

### 19.2. Introspection negative tests

| Trường hợp | Kết quả |
|---|---|
| Token random không tồn tại | active=false |
| Token đã revoke | active=false |
| Token hết hạn | active=false hoặc bị profile validator reject |
| RS caller secret sai | 401/unauthorized client theo AS |
| RS caller không được phép introspect resource | Deny theo AS policy |
| Missing token parameter | OAuth protocol error |
| Wrong content type | Reject theo endpoint contract |
| AS database unavailable | Server/dependency failure, không trả active=true mặc định |

### 19.3. Audience customizer test

Đừng chỉ test customizer unit. Issue token, introspect token qua HTTP thật và assert aud. Nếu audience không xuất hiện, kiểm token generator wiring, customizer invocation và response claim conversion.

### 19.4. Revocation integration test

1. Lấy token.
2. Introspect, assert active=true.
3. Gọi revocation endpoint bằng owning Client credential.
4. Introspect lại bằng RS caller.
5. Assert active=false.
6. Gửi token đến Orders API và assert 401.
7. Assert controller/domain service không được gọi.

### 19.5. Clock và expiration

Dùng short lifetime trong test hoặc inject Clock nếu phiên bản/framework cho phép. Tránh Thread.sleep dài, flaky boundary tests và dựa wall clock của CI. Kiểm exp tại trước, đúng và sau thời điểm hết hạn với leeway đã định.

## 20. Kiểm thử Resource Server qua raw Bearer header

### 20.1. Happy path

Dùng token opaque do AS phát, gọi Orders API:

~~~bash
curl --request GET \
  --header "Authorization: Bearer OPAQUE_ACCESS_TOKEN" \
  http://localhost:8081/api/orders
~~~

Expected 200 chỉ khi token active, audience đúng, còn hạn và có orders.read.

### 20.2. Thiếu scope

Xin token chỉ có orders.read rồi gọi POST route cần orders.write. Expected 403; không tạo order, không publish event và không gọi downstream mutation.

### 20.3. Token invalid/inactive

Dùng token random hoặc đã revoke. Expected 401 theo error contract; controller không được gọi.

### 20.4. Wrong audience

Tạo test token có audience payments-api nhưng gửi tới orders-api. Expected 401 invalid_token hoặc authentication failure theo mapping. Không được pass chỉ vì active=true.

### 20.5. Test bằng MockMvc

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class OrdersApiSecurityIntegrationTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void missingBearerTokenIsRejected() throws Exception {
        mockMvc.perform(get("/api/orders"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void readScopeCanReadOrders() throws Exception {
        mockMvc.perform(get("/api/orders")
                .header(
                    HttpHeaders.AUTHORIZATION,
                    "Bearer synthetic-valid-opaque-token"))
            .andExpect(status().isOk());
    }
}
~~~

Test thứ hai cần AS test server/stub trả active=true với audience và scope đúng. Không mock SecurityContext trực tiếp nếu mục tiêu là kiểm introspection/filter-chain integration.

### 20.6. Assert no side effects

Với POST/PUT/DELETE, assert database state, event publisher và downstream calls không đổi khi token invalid, thiếu scope, wrong audience hoặc wrong tenant. HTTP 401/403 một mình chưa đủ.

## 21. Chạy Client và API end-to-end

### 21.1. Luồng thử nghiệm

1. Start database.
2. Start AS và chờ readiness.
3. Xác nhận Registered Clients đã được tạo.
4. Start Orders API với introspection URI và RS caller secret.
5. Xin access token bằng batch-worker.
6. Gọi GET Orders với token.
7. Gọi POST Orders với token chỉ có read scope và quan sát 403.
8. Revoke token.
9. Gọi lại GET và quan sát 401.

### 21.2. Expected behavior

| Request | Expected |
|---|---|
| Valid token + orders.read + correct aud → GET | 200 |
| Valid token + orders.read → POST write | 403 |
| Valid token + wrong aud → GET | 401 |
| Random token → GET | 401 |
| Revoked token → GET | 401 |
| Expired token → GET | 401 |
| AS unavailable, no fresh cache | Fail closed; dependency error mapping |
| RS caller secret wrong | Introspection integration error |

### 21.3. Không kiểm bằng token string shape

Token reference có thể khác length/charset theo generator/version. Test behavior qua AS authorization record, introspection và RS validation. Không hardcode format nội bộ của token.

## 22. Database migration và vận hành persistence

### 22.1. Schema versioning

- Dùng schema scripts phân phối cùng Spring Authorization Server dependency version.
- Copy vào Flyway/Liquibase migration có version.
- Review indexes, column types, LOB fields và database compatibility.
- Test fresh install và upgrade.
- Không để application tự chạy schema DDL production bằng quyền quá rộng.

### 22.2. Database roles

Tách:
- Migration role: được phép tạo/alter schema trong deployment window.
- Runtime role: chỉ quyền đọc/ghi bảng cần thiết.
- Reporting/audit role: chỉ đọc phần dữ liệu được phê duyệt.

Không dùng superuser cho Authorization Server runtime.

### 22.3. Backup/restore

Authorization state ảnh hưởng trực tiếp việc introspection nhận active/inactive. Backup encryption, restore point, replication lag và DR recovery phải được test. Restore snapshot cũ có thể làm token đã revoke xuất hiện active lại nếu state không được reconcile.

### 22.4. Retention và cleanup

Đặt retention cho expired/revoked authorization records theo audit/legal needs. Cleanup job phải tránh xóa token còn active hoặc records cần cho revoke checks. Test cleanup concurrency với token issuance/introspection.

### 22.5. Encryption at rest

Dùng database encryption, volume encryption và key management theo platform. Hạn chế database operators đọc raw token state. Encryption at rest không thay access control, backup protection hoặc secret redaction.

## 23. Hardening Authorization Server trước production

### 23.1. Client registration

- Client ID ổn định, không mang PII.
- Client secret entropy cao, hash bằng PasswordEncoder.
- Mỗi Client có grant/scope/audience allowlist riêng.
- Disable Client cũ khi không còn sử dụng.
- Có owner, purpose, expiry/rotation metadata.
- Không dùng wildcard scopes hoặc all-resource audience mặc định.

### 23.2. Endpoint security

- HTTPS bắt buộc.
- Client authentication mạnh; cân nhắc private_key_jwt hoặc mTLS cho workload nhạy cảm.
- Introspection chỉ cho approved RS callers.
- Revocation chỉ cho owner/admin policy được phép.
- Rate limit token/introspection/revocation endpoints.
- Giới hạn request/body size.
- Không redirect credential-bearing POST sang host không tin cậy.

### 23.3. Issuer và metadata

Issuer canonical, stable và được cấu hình tường minh. Discovery metadata phải publish endpoint URIs đúng external/internal topology. Không derive issuer từ untrusted Host/X-Forwarded-Host.

### 23.4. Token profile

- Access token lifetime theo risk.
- Exact audience/resource.
- Minimal scope.
- Token class rõ.
- Subject/client semantics rõ.
- Expiration luôn được enforce.
- Sender constraint DPoP/mTLS nếu threat model cần.
- No default principal khi metadata thiếu.

### 23.5. Secrets và keys

Opaque access token không cần JWT signing key để được introspect, nhưng AS vẫn có DB credentials, Client secrets, TLS private keys và có thể có signing keys nếu OIDC/JWT features bật. Tách lifecycle và quyền truy cập từng loại.

### 23.6. Logging

Không ghi:
- Authorization Bearer header.
- Token request body có client secret.
- Introspection request body có token.
- Refresh token/authorization code.
- Full introspection response nếu có PII.
- Database rows chứa raw token values.
Chỉ log request ID, client registration ID được phép, endpoint, status class, latency và safe error code.

## 24. Resilience, cache và revocation budget

### 24.1. Không cache trong lab, có policy trong production

Để minh họa revocation, bản lab có thể gọi AS trực tiếp mỗi lần. Production có thể thêm positive cache nhưng phải đặt hard TTL theo revoke-lag budget.

### 24.2. TTL calculation

~~~text
positiveTTL = min(
  configuredHardMaxTTL,
  tokenExpiration - now - safetyMargin,
  approvedRevocationLagBudget
)
~~~

Cache hit không được reset hard freshness deadline. Không cache active state lâu hơn exp. Nếu AS response thiếu expiration trong profile yêu cầu exp, reject hoặc không tạo positive cache.

### 24.3. Cache key

Cache theo HMAC fingerprint của token kết hợp AS identity, RS caller, resource audience và policy version. Không cache theo subject hoặc Client ID; không log fingerprint.

### 24.4. AS unavailable

- Cache entry còn freshness budget có thể dùng theo policy đã duyệt.
- Cache miss/hết hạn khi AS unavailable: fail closed.
- Không coi timeout là active=false.
- Không tạo principal mặc định.
- Không fallback sang JWT validator.
- Trả dependency error theo API contract, tránh khiến Client refresh storm.

### 24.5. Timeouts/retries

Connect/response/total deadline phải nằm trong API request budget. Retry bounded, có jitter và chỉ cho transient errors. Không retry active=false, wrong audience hoặc insufficient scope. Dùng circuit breaker/bulkhead để bảo vệ AS.

### 24.6. Revocation event

Nếu AS phát event để purge cache, thiết kế event authenticity, ordering, replay, delivery guarantees và multi-region consistency. Event bus unavailable không được khiến positive cache sống vô hạn.

## 25. Observability và vận hành

### 25.1. Metrics

| Metric | Ý nghĩa |
|---|---|
| oauth_token_requests_total | Token issuance requests |
| oauth_token_issuance_failures_total | Invalid client/grant/scope errors |
| introspection_requests_total | AS introspection volume |
| introspection_duration | Latency distribution |
| introspection_active_total | Active/inactive outcomes |
| introspection_client_auth_failures_total | RS caller credential issues |
| revocation_requests_total | Revocation requests |
| authorization_denials_total | Scope/audience/domain denials |
| introspection_cache_hit_ratio | Cache efficiency nếu bật |
| validation_unavailable_total | AS/network/database unavailable |

Metric labels chỉ dùng low-cardinality enums/service/client IDs đã được phê duyệt. Không label raw token, subject, email hoặc token fingerprint.

### 25.2. Safe trace attributes

~~~text
oauth.grant_type = client_credentials
token.validation.path = opaque_introspection
token.validation.outcome = active | inactive | unavailable
oauth.client.registration = batch-worker
resource.audience = orders-api
authorization.reason = missing_scope | wrong_audience | tenant_denied
~~~

Không đưa token, client secret, full introspection body hoặc claims nhạy cảm vào spans.

### 25.3. Alerts

- AS token endpoint 5xx/latency tăng.
- Introspection p95/p99 vượt budget.
- RS caller authentication failures tăng.
- Database connection pool exhausted.
- Active=false bất thường theo cohort.
- Revocation propagation vượt budget.
- Token issuance burst hoặc unknown-client spray.
- Secret rotation sắp đến hạn.
- Authorization denial tăng sau policy rollout.

### 25.4. Health checks

Liveness kiểm process; không restart AS/RS liên tục chỉ vì dependency tạm thời. Readiness kiểm local config/database prerequisites theo policy. Dependency health và service health nên có tín hiệu riêng.

### 25.5. Audit

Ghi ai tạo/đổi/disable Client, thay scope/audience, rotate secret và revoke administrative grant. Audit log có retention/access controls; không ghi bearer token hoặc secret.

## 26. Troubleshooting

### 26.1. Token endpoint trả invalid_client

Kiểm:
- Client ID đúng.
- Secret được inject đúng và hash/encoder tương thích.
- Client authentication method đúng (ví dụ Basic).
- Client registration active.
- Request không bị proxy strip Authorization header.
- Đồng hồ/secret rotation state nếu có.

Không debug bằng cách log secret.

### 26.2. Token endpoint trả unauthorized_client/unsupported_grant_type

Kiểm grant type có trong RegisteredClient, AS configurer và request form encoding. Không bật thêm grant rộng để che registration lỗi.

### 26.3. Introspection trả active=false ngay sau issuance

Kiểm:
- Token value được gửi nguyên vẹn, không bị trim/truncate.
- Authorization record persistence thành công.
- Token được issue bởi cùng issuer/database.
- Token chưa hết hạn/revoke.
- RS gửi đúng token, không gửi refresh token.
- Multi-instance database/cache consistency.

### 26.4. Introspection caller 401/403

Đây là RS-to-AS authentication/authorization problem, không phải end-user thiếu scope. Kiểm RS client registration, authentication method, secret rotation, mTLS certificate và AS introspection policy.

### 26.5. Audience claim bị thiếu

Kiểm access-token customizer đã được gắn vào đúng token generator, token generator được inject vào Authorization Server configurer và introspection response thực sự chứa aud. Không bỏ audience validator chỉ để request pass.

### 26.6. Token active nhưng API trả 403

Kiểm scope mapping, authority prefix, HTTP method matcher, required scope và domain rules. Token active không đồng nghĩa đủ quyền. Không đổi 403 thành 200 bằng authenticated().

### 26.7. AS outage

Kiểm DNS/TLS/network, database, connection pool, circuit breaker và dependency budget. Requests không có verified state mới phải fail closed theo policy. Không fallback sang một token format khác.

## 27. Client sử dụng token an toàn

### 27.1. Token lifecycle ở Client

Client Credentials Client nên:
1. Xin token trước khi gọi API hoặc khi token cache gần hết hạn.
2. Lưu token trong memory/secure process cache theo Client + audience + scopes.
3. Tính thời điểm refresh sớm hơn exp với safety margin.
4. Coalesce concurrent refresh requests để tránh token endpoint storm.
5. Chỉ retry transient network/5xx theo budget; không retry invalid_client/invalid_scope vô hạn.
6. Không log token hoặc đưa vào URL/query.
7. Xóa token khỏi memory cache khi logout/credential rotation/shutdown nếu phù hợp.

### 27.2. Pseudocode token cache

~~~java
record CachedAccessToken(
    String value,
    Instant expiresAt,
    Set<String> scopes,
    String audience
) {}

boolean usable(CachedAccessToken token, Instant now) {
    return token != null
        && token.expiresAt().isAfter(now.plusSeconds(30))
        && token.audience().equals("orders-api")
        && token.scopes().contains("orders.read");
}
~~~

Đây là model minh họa, không phải token parser. expiresAt phải lấy từ token response metadata như expires_in hoặc response contract đã định; không decode opaque access token.

### 27.3. Cache key ở Client

Cache key nên phân biệt Client registration, audience/resource, granted scopes và environment/issuer. Không chia sẻ token giữa production/staging, giữa service identities hoặc giữa resources.

### 27.4. Không lưu token trong database/logs nếu không cần

Nếu cần persistent token cache, mã hóa và giới hạn access, retention, backup và rotation. Với machine client, memory cache có thể đủ. Không ghi token vào exception, metrics, traces hoặc support logs.

## 28. Mở rộng Authorization Code + PKCE cho người dùng

Base project dùng Client Credentials. Nếu cần user login, thêm Authorization Code grant với PKCE thay vì password grant.

### 28.1. Các thành phần cần bổ sung

- UserDetailsService/identity store và password policy.
- Login page/session security.
- Registered Client có Authorization Code grant.
- Redirect URI allowlist chính xác.
- PKCE S256 bắt buộc cho public clients.
- Consent UX nếu scope yêu cầu consent.
- Refresh token rotation/reuse detection nếu cấp refresh token.
- OIDC/JWT signing key nếu phát ID Token.
- CSRF/session cookie policy và logout.

### 28.2. Registered Client bổ sung

~~~java
RegisteredClient webClient = RegisteredClient
    .withId(UUID.randomUUID().toString())
    .clientId("orders-web")
    .clientAuthenticationMethod(ClientAuthenticationMethod.NONE)
    .authorizationGrantType(AuthorizationGrantType.AUTHORIZATION_CODE)
    .authorizationGrantType(AuthorizationGrantType.REFRESH_TOKEN)
    .redirectUri("https://app.example.vn/login/oauth2/code/orders")
    .scope("openid")
    .scope("orders.read")
    .clientSettings(ClientSettings.builder()
        .requireProofKey(true)
        .requireAuthorizationConsent(true)
        .build())
    .tokenSettings(TokenSettings.builder()
        .accessTokenFormat(OAuth2TokenFormat.REFERENCE)
        .accessTokenTimeToLive(Duration.ofMinutes(5))
        .build())
    .build();
~~~

Đây là cấu hình public Client minh họa; kiểm hỗ trợ PKCE, redirect URI và client authentication theo AS version. Không dùng Client secret trong SPA/mobile app như thể nó có thể giữ bí mật.

### 28.3. Access token và ID Token khác nhau

Opaque access token dùng để gọi Resource Server. OIDC ID Token là assertion về authentication cho Client và thường là JWT được ký. Việc dùng opaque access token không có nghĩa ID Token cũng opaque. Nếu bật OIDC, cần signing keys/JWKS, nonce, issuer/audience/expiry checks và key rotation.

Khi bật Authorization Code + OIDC, bổ sung consent persistence bằng JdbcOAuth2AuthorizationConsentService, cấu hình OIDC endpoints trong Authorization Server configurer và thêm JwtGenerator vào DelegatingOAuth2TokenGenerator để tạo ID Token. Signing key phải persistent/managed qua KMS/HSM hoặc protected key store; không tạo RSA key ngẫu nhiên mới mỗi lần restart rồi coi đó là key lifecycle production.

### 28.4. Không mở rộng grant nếu chưa có test

Authorization Code + PKCE có nhiều security controls hơn Client Credentials. Không bật OIDC, refresh token hoặc implicit/password grant chỉ để “thử cho đủ”; mở từng feature khi có use case và regression suite.

## 29. Local deployment với PostgreSQL

Có thể dùng Docker Compose để khởi chạy database local:

~~~yaml
services:
  postgres:
    image: postgres:16
    environment:
      POSTGRES_DB: oauth_auth
      POSTGRES_USER: oauth_auth
      POSTGRES_PASSWORD: local-only-change-me
    ports:
      - "5432:5432"
    volumes:
      - oauth-auth-data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U oauth_auth -d oauth_auth"]
      interval: 5s
      timeout: 3s
      retries: 10

volumes:
  oauth-auth-data:
~~~

Pin image version/digest theo platform policy. Password ở đây chỉ dùng local; production dùng secret manager, private networking, encrypted volume và backup policy.

### 29.1. Startup order

1. PostgreSQL healthy.
2. Flyway migrations hoàn tất.
3. Authorization Server start.
4. Registered Clients được provision.
5. Orders API start với introspection config.
6. Smoke/integration tests pass.

Không dùng startup order như cách thay thế retry/readiness design. RS không được nhận traffic protected trước khi required local config và trust material sẵn sàng.

### 29.2. Port exposure

Chỉ expose PostgreSQL cho developer loopback trong lab. Production database và introspection endpoint chỉ reachable từ approved network/workloads. Firewall/NetworkPolicy không thay client authentication.

## 30. Production deployment checklist

### 30.1. AS configuration

- [ ] Issuer canonical HTTPS, không derive từ untrusted Host.
- [ ] OAuth endpoints có exact path/discovery metadata.
- [ ] Introspection/revocation yêu cầu client authentication.
- [ ] Approved RS callers được allowlist/policy authorize.
- [ ] Token REFERENCE và TTL được chọn theo risk.
- [ ] Audience/resource mapping rõ.
- [ ] Client grants/scopes least privilege.
- [ ] JDBC authorization state bền vững.
- [ ] Database migrations versioned, reviewed.
- [ ] AS HA, backup/restore và DR được diễn tập.

### 30.2. Credentials

- [ ] Client secrets high entropy và hash bằng PasswordEncoder.
- [ ] RS caller credential tách khỏi OAuth Client secret.
- [ ] Secret không commit, log, image hoặc ConfigMap.
- [ ] Rotation có overlap/rollback nếu supported.
- [ ] Administrative client có scope/role tối thiểu.
- [ ] TLS certificates/keys có owner và expiry alerts.

### 30.3. RS policy

- [ ] Introspection URI trusted và HTTPS.
- [ ] RS caller auth đúng method.
- [ ] active=true bắt buộc.
- [ ] Audience/expiration/token class strict theo profile.
- [ ] Scope exact match.
- [ ] Tenant/object authorization ở domain.
- [ ] Unknown/malformed metadata fail closed.
- [ ] AS unavailable khác token inactive.
- [ ] Cache hard TTL không vượt revoke budget.

### 30.4. Reliability/observability

- [ ] Connect/read/total timeouts.
- [ ] Bounded pool/retries/circuit breaker/bulkhead.
- [ ] Introspection QPS/capacity load-tested.
- [ ] Metrics path/outcome low-cardinality.
- [ ] No token/secret in logs/traces.
- [ ] Alerts cho AS/DB/caller auth/revocation lag.
- [ ] Runbooks và on-call owner.
- [ ] Multi-region consistency và restore tests.

## 31. Ma trận kiểm thử nghiệm thu

| Test | Setup | Expected |
|---|---|---|
| AS starts | Valid config + migrated DB | Ready |
| Unknown Client | Invalid client ID | Token endpoint rejects |
| Wrong secret | Client secret mismatch | invalid_client |
| Wrong grant | Grant not registered | unauthorized_client/unsupported_grant_type theo protocol |
| Scope not allowed | Request unauthorized scope | Reject or return only granted scopes per policy |
| Issue opaque token | Client Credentials allowed | Bearer token + expires_in |
| Token persistence | JDBC authorization service | Record stored |
| Active introspection | Correct RS caller | active=true |
| Wrong RS secret | Invalid caller credential | 401/unauthorized client |
| Unknown token | Random synthetic value | active=false |
| Wrong audience | Token for payments-api | Orders RS rejects |
| Missing scope | Read token calls write route | 403 |
| Correct scope | Read token calls GET | 200 |
| Expired token | Clock beyond exp | Reject |
| Revoked token | Revoke then introspect | active=false |
| AS timeout | Introspection unavailable | Fail closed; no default principal |
| Database outage | AS cannot resolve authorization | Dependency failure |
| RS caller rotation | New secret deployed | Introspection works, old secret revoked |
| Restart AS | Same JDBC database | Registered Client and state retained |
| Telemetry canary | Synthetic token marker | No token/secret appears |
| Unknown route | No explicit rule | Deny |
| No side effects | Invalid/insufficient token | No DB write/event |

### 31.1. Kiểm đúng HTTP boundary

Dùng MockMvc hoặc WebTestClient để gửi Authorization: Bearer qua filter chain thật. Assert introspector call, audience/scope decision, HTTP status và controller/domain invocation. Unit test chỉ gọi service trực tiếp không chứng minh security chain hoạt động.

### 31.2. Kiểm revocation trên nhiều replicas

Nếu có nhiều RS replicas/regions, revoke một token và đo request bị deny trên mọi replica trong revoke-lag budget. Cache local, event delivery và replication lag đều cần tính.

### 31.3. Kiểm AS caller isolation

Dùng RS client A thử introspect token thuộc resource/client B. Expected deny nếu policy yêu cầu isolation. Đây là authorization test ở introspection endpoint, không chỉ test authentication thành công.

## 32. Runbook vận hành và xử lý lỗi

### 32.1. Token issuance lỗi

1. Kiểm AS health/database migration.
2. Kiểm client ID/auth method.
3. Kiểm secret version và PasswordEncoder compatibility.
4. Kiểm grant/scope registration.
5. Kiểm token generator/authorization persistence errors.
6. Không log request body/secret để debug.

### 32.2. Introspection caller unauthorized

1. Xác định RS registration ID từ safe logs.
2. Kiểm client auth method và secret/certificate version.
3. Kiểm AS policy cho phép RS introspect resource.
4. Kiểm secret rotation overlap.
5. Không map lỗi này thành end-user insufficient_scope.

### 32.3. Token inactive bất thường

1. Kiểm token issuance success và authorization persistence.
2. Kiểm issuer/database/instance consistency.
3. Kiểm token đã revoke/expire.
4. Kiểm token không bị truncate/encode sai.
5. Kiểm clock và profile.
6. Dùng synthetic token để tái hiện; không paste live token vào ticket.

### 32.4. AS unavailable

- Kiểm DNS, TLS, routing, database, connection pool và AS saturation.
- Bounded retry/circuit breaker.
- Cache entry chỉ dùng trong hard freshness budget.
- Cache miss/hết hạn: fail closed.
- Không fallback sang JWT hoặc tạo default principal.
- Khôi phục AS rồi kiểm active/revoke state trước khi mở traffic.

### 32.5. Credential compromise

- Disable/rotate affected Client credential.
- Xác định tokens/grants/session chịu ảnh hưởng.
- Revoke tokens hoặc authorization theo incident scope.
- Kiểm positive cache/revocation lag.
- Review AS/RS logs và audit, không lưu thêm token values.
- Kiểm mọi replicas đã nhận credential/policy mới.

## 33. Mở rộng dự án

Sau khi base project pass, có thể mở rộng theo từng use case:

1. **Authorization Code + PKCE:** user login, consent, refresh rotation và OIDC ID Token.
2. **Multi-resource audience:** token dành orders-api/payments-api với scope tách biệt.
3. **Multi-tenant:** tenant grants, tenant-bound claims và domain authorization.
4. **mTLS/DPoP:** sender-constrained tokens và proof validation.
5. **Custom introspection policy:** restrict caller/resource combinations.
6. **Revocation events:** purge cache với event authenticity/order/replay controls.
7. **Admin console:** provision/disable Clients với audit and approval.
8. **Multi-region AS:** database replication, consistency, failover và issuer strategy.
9. **Rate limiting/risk engine:** adaptive token lifetime và grant decisions.
10. **Token exchange:** internal service identity với audience-specific short-lived token.

Mỗi extension cần ADR, threat model, tests và owner. Không triển khai đồng thời nhiều features khiến không xác định được feature nào gây security/availability regression.

## 34. Bài tập thực hành

### 34.1. Bài tập 1 — Tạo AS và phát opaque token

Hoàn thiện hai applications, JDBC schema và Client registration. Xin token bằng Client Credentials, kiểm expires_in và introspect. Nộp sơ đồ sequence cùng integration test report.

### 34.2. Bài tập 2 — Audience và scope

Tạo token audience payments-api và token audience orders-api. Kiểm Orders RS chỉ nhận đúng audience. Kiểm orders.read không gọi POST write route.

### 34.3. Bài tập 3 — Revocation

Lấy token, gọi API thành công, revoke bằng owning Client, introspect lại và chứng minh API trả 401. Bật cache thử nghiệm và đo revoke lag.

### 34.4. Bài tập 4 — Caller isolation

Tạo RS caller riêng cho Orders và Payments. Viết policy để Orders RS không introspect token ngoài resource scope được phép. Thêm negative tests.

### 34.5. Bài tập 5 — Database restart

Issue token, restart AS, introspect token. Thử database restore từ snapshot và phân tích nguy cơ token đã revoke xuất hiện active lại.

### 34.6. Bài tập 6 — AS outage

Inject timeout, TLS failure, 429 và 5xx. Chứng minh RS fail closed, không map mọi lỗi thành active=false và không fallback sang JWT.

### 34.7. Bài tập 7 — Production review

Viết ADR về token lifetime, audience, scopes, caller authentication, cache TTL, revocation lag, HA, DB persistence, telemetry và rollback. Mỗi quyết định phải có evidence/test hoặc risk owner.

## 35. Deliverables của dự án

Một bản nộp hoàn chỉnh nên có:

- Source Authorization Server và Resource Server.
- Dependency/BOM version pin đã xác minh.
- Flyway/Liquibase migrations theo đúng thư viện version.
- Registered Client provisioning procedure.
- Secret injection/rotation instructions.
- Token issuance, introspection và revocation integration tests.
- Audience/scope/domain authorization tests.
- AS outage/cache/revocation tests.
- Local compose/run instructions.
- Production deployment checklist và runbooks.
- ADR ghi lý do chọn opaque reference token thay vì JWT/hybrid.
- Known limitations và STEP 6 QA findings khi được thực hiện.

## 36. Kết luận và tài liệu tham khảo

Dự án đã mô hình hóa một Authorization Server OAuth 2.0 phát hành **opaque/reference access token** và một Resource Server xác minh token qua **introspection**. Phần cốt lõi không nằm ở việc tạo ra chuỗi token khó đọc; nó nằm ở việc quản lý Client registration, grant/scope, audience, expiration, authorization persistence, caller authentication, active state, revocation và failure semantics.

Một AS an toàn phải bảo vệ token endpoint và introspection endpoint, lưu authorization state đáng tin, giới hạn quyền của từng Client và trả metadata đúng profile. Một RS an toàn phải xác thực chính nó khi introspect, kiểm active/audience/expiry/scope và domain authorization, fail closed khi không có verified state mới, đồng thời không để token/secret xuất hiện trong telemetry. Khi thêm cache, phải đo revoke lag; khi thêm OIDC/JWT, phải quản lý signing keys riêng.

### Tài liệu tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): OAuth roles, grants, scopes and token endpoint.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer transport and error semantics.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation behavior.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): active state and introspection metadata.
- [RFC 7636 — Proof Key for Code Exchange](https://www.rfc-editor.org/rfc/rfc7636): PKCE extension.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS caller authentication and sender-constrained tokens.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource targeting/audience restriction.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession](https://www.rfc-editor.org/rfc/rfc9449): DPoP.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): modern OAuth security recommendations.
- [Spring Authorization Server Reference](https://docs.spring.io/spring-authorization-server/reference/): Authorization Server configuration, token generation and endpoints.
- [Spring Security — OAuth2 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): opaque token introspection.
- [Spring Security — OAuth2 Resource Server Authorization](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): request authorization.
- [Spring Security — Password Storage](https://docs.spring.io/spring-security/reference/features/authentication/password-storage.html): password encoders.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): least privilege and deny by default.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): secret storage and rotation.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): safe logging and sensitive data minimization.

**Lưu ý phiên bản và phạm vi:** Code mẫu thể hiện kiến trúc Servlet/Spring Authorization Server hiện đại; package, fluent API, JDBC schema, introspection claim conversion và HTTP client configuration phải được xác minh với BOM đã pin. Một số đoạn là snippet ghép vào class/configuration tương ứng, không phải một repository đã được build trong bài này. Client Credentials là luồng nền; Authorization Code + PKCE/OIDC là phần mở rộng. Các giá trị TTL, timeout, cache và capacity cần được quyết định từ SLO/threat model của môi trường thật. Bài được viết trong **STEP 4**; Content QA/refactor chuyên môn thuộc STEP 6 chưa được thực hiện.
