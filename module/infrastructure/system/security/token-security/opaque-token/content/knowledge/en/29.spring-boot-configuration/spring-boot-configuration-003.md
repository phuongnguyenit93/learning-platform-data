# Introspection Client ID

## 1. What Problem Does an Introspection Client ID Solve?

When building an **OAuth 2.0 Resource Server (RS)** with an **opaque access token**, the application typically cannot decode the token itself to determine the user, scope, audience, or expiration. It must send the token to a trusted **Authorization Server (AS)** via the **token introspection endpoint** per RFC 7662.

In Spring Boot, a common configuration is:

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

Here, **`client-id` is the identifier that the Orders Resource Server uses when authenticating with the AS to be allowed to call introspection**. It is **not** the user ID, token subject, scope, audience, nor by default the `client_id` of the user application that requested the access token.

The client ID helps the AS recognize *who is asking about the token's state*; combined with the client authentication method (for example, HTTP Basic with a secret) and policies at the AS, it helps the AS return information only to authorized parties.

**Note:** A client ID is typically an *identifier*, **not a secret in itself**. **The client secret, private key, or certificate used for authentication is the credential that needs protection**. Having only a client ID without proper authentication proof does not grant permission to introspect tokens arbitrarily.

This lesson is in the **Spring Boot configuration** chapter of the `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN` module, focusing on how to configure and operate the **introspection client ID** when an RS verifies an opaque access token. Related topics include RFC 7662, opaque/JWT comparison, scope, audience, expiration, revocation, caching, and fail-closed behavior.

### 1.1. Learning Objectives

After this lesson, learners can:

1. Explain the role of `introspection client ID` and its relationship with `client-secret` in Spring Boot.
2. Distinguish an **RS introspection caller** from an **OAuth client receiving a token**, `sub`, `aud`, and `iss`.
3. Properly register an introspection identity at the AS, grant least privilege, protect the secret, and configure TLS.
4. Accurately read HTTP 200/401/403 from the AS and `active:true/false` so tokens are not authenticated mistakenly.
5. Organize configuration by environment, tenant, RS, and credential rotation policy.
6. Write integration tests proving caller authentication, audience/scope policy, and fail-closed operation.

## 2. Two `client_id`s Appearing in One Flow: Never Equate Them

In practice, **both the OAuth client requesting a token and the RS calling introspection can have a client ID**. They serve different relationships.

| Concept | Example | Who is the owner? | Where is it used? |
| --- | --- | --- | --- |
| **User application's OAuth client ID** | `shop-web` | The application registered to request authorization/access tokens | Authorization/token endpoint; may appear in token metadata |
| **RS's introspection client ID** | `orders-api-introspector` | Orders Resource Server or an identity representing the RS | RS authenticates with the AS at the introspection endpoint |
| **Subject `sub`** | `user-42` | The subject that the token represents | RS uses per contract to check subject permissions |
| **Audience `aud`** | `https://api.example.com/orders` | The API/resource for which the token is intended | RS compares against the expected audience |
| **Issuer `iss`** | `https://auth.example.com` | The AS that issued the token | RS verifies the token belongs to a trusted AS |
| **Scope `scope`** | `orders.read orders.write` | Set of permissions the AS granted to the token | RS decides action-level authorization |
| **Configured introspection secret** | Secret retrieved from runtime vault | RS and AS know/verify per the client-auth method | Proof that RS is a caller allowed to introspect |

An AS may store information:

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

When the AS returns metadata `client_id: "shop-web"`, this describes **the OAuth client to which the access token was issued**; it is **not proof** that the introspection request was sent by `shop-web`.

### 2.1. Common Mistake

~~~text
spring.security.oauth2.resourceserver.opaquetoken.client-id = shop-web
~~~

This configuration is **not automatically correct** just because `shop-web` is the client requesting the token. It is only valid if the AS and architecture actually register `shop-web` as a **caller allowed to introspect**, with an appropriate authentication method and clear permission boundaries. Usually, the RS should have its **own identity** so as not to share the web client's credentials.

### 2.2. OAuth Login Client Registration Is Also a Different Configuration

In Spring Boot, an OAuth client web application may use:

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

The `spring.security.oauth2.client.registration.*` configuration serves the **OAuth client role** (for example, authorization code/login or authorized clients); it **does not configure RS opaque token introspection by default**. A Resource Server uses the `spring.security.oauth2.resourceserver.opaquetoken.*` branch.

An application can play both roles, but the **credentials, permissions, and lifecycle** of the two roles still need to be evaluated separately.

## 3. HTTP Introspection Flow and Placement of the Client ID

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

With client authentication via **HTTP Basic**, an illustrative request:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <base64-of-registered-RS-id-and-secret>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<opaque-access-token>&token_type_hint=access_token
~~~

**Two types of credentials exist in the same request:**

- In `Authorization: Basic ...`: the credential of the **RS calling the AS**.
- In the form field `token=...`: the access token of the **OAuth client that the RS needs to verify**.

The AS should not treat one as a substitute for the other. If the RS calls with the wrong credential, the AS must deny introspection permission, **not return "token inactive" to mask an RS-side configuration error**.

### 3.1. Basic Is Not Encryption

HTTP Basic transmits an encoded (Base64) value from the identifier and secret according to Basic syntax; **Base64 is not encryption**. Trusted HTTPS/TLS is required, and headers must be protected from logging, traces, proxies, and debuggers.

Do not use Basic credentials to call the AS over plaintext HTTP or disable certificate verification just to fix a TLS error.

### 3.2. Introspection Client ID Does Not Belong in the URL

**Bad design**:

~~~http
GET /oauth2/introspect?client_id=orders-api-introspector&client_secret=super-secret&token=T1 HTTP/1.1
Host: auth.example.com
~~~

Query strings can enter access logs, browser history, or monitoring. RFC 7662 defines the introspection request as an **HTTP POST** with a token form and a caller authentication mechanism; do not put raw client secrets and tokens in the URL for "easy debugging".

### 3.3. Introspection Response Example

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

**`client_id: "shop-web"` is metadata of the token**, not the `orders-api-introspector` ID that the RS used to call the endpoint. Fields other than `active` are **optional according to RFC 7662**, though AS–RS may mandate them to enforce policy.

### 3.4. An `active:false` Response Is Not a Caller-Authentication Failure

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"active": false}
~~~

In this example, **the RS was accepted by the AS to call introspection** and the AS returned that the token is **not active**. This is the token's state, distinct from an AS HTTP 401 caused by the RS using a wrong client ID/secret.

### 3.5. Do Not Treat Optional Metadata as a Default Guarantee

RFC 7662 describes `active` and optional metadata. If the RS requires `aud`, `iss`, or `exp`, there must be a **clear contract**: receive those fields from the AS, or an equivalent guarantee provable by the caller/endpoint context. When an important field is missing, **do not assume the token is issued for all audiences or is always unexpired**.

## 4. Spring Boot Binding: Three Basic Properties

Example using Spring Boot Resource Server auto-configuration:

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

| Property | Role | What NOT to use it for |
| --- | --- | --- |
| `introspection-uri` | URL of the AS endpoint accepting introspection requests | Not by default the issuer `iss` URL or token endpoint |
| `client-id` | Registered ID of the **RS introspection caller** | Not `sub` or `aud`, not the default token owner |
| `client-secret` | Secret used together with the ID for the authentication method supported by the AS | Not an access token; do not put into frontend or logs |

In common property-based configuration, Spring Boot/Spring Security uses these values to set up an introspector that makes HTTP calls to the AS. The common default is **client credentials via HTTP Basic**; if the AS uses mTLS, JWT assertion, or a custom method, do not assume these three properties alone will automatically configure that method.

### 4.1. Environment Variables

Example environment variable configuration for an RS:

~~~text
OAUTH_INTROSPECTION_CLIENT_ID=orders-api-introspector
OAUTH_INTROSPECTION_CLIENT_SECRET=<secret-resolved-at-runtime>
~~~

These are **illustrative placeholders**; do not store `.env` files containing production secrets in the repository or CI artifacts. A secret manager, mounted secret, or managed identity can help provide values at runtime depending on the platform.

Spring Boot also has a mechanism to map properties directly to environment variables, for example:

~~~text
SPRING_SECURITY_OAUTH2_RESOURCESERVER_OPAQUETOKEN_CLIENT_ID
SPRING_SECURITY_OAUTH2_RESOURCESERVER_OPAQUETOKEN_CLIENT_SECRET
SPRING_SECURITY_OAUTH2_RESOURCESERVER_OPAQUETOKEN_INTROSPECTION_URI
~~~

Choose **one governed configuration source** per environment to avoid uncontrolled overlapping overrides.

### 4.2. Do Not Hardcode Secrets

**Do not use**:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          client-id: orders-api-introspector
          client-secret: real-production-secret-goes-here
~~~

With a real secret, a committed file, chat message, ticket paste, or baked container image can create a credential leak path. **Client ID** is usually less sensitive, but internal topology information that does not need to be publicized should still be restricted.

### 4.3. Minimal Starter Dependency

With a Spring Boot project that has appropriate dependency management:

~~~gradle
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-oauth2-resource-server'
}
~~~

This is a **Gradle Groovy DSL** example without pinning a separate version because Spring Boot dependency management should manage compatible libraries. Check against the actual Spring Boot/Spring Security version, especially when the application uses both OAuth Login and acts as an RS.

### 4.4. Development Profile Differs from Production

A development environment can use a mock AS and a separate ID:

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

Do not let a developer use the **production RS introspection secret** to query test tokens. Separating AS registrations and credentials by environment reduces blast radius if a laptop, build log, or dev secrets are exposed.

## 5. Registering the Introspection Client at the Authorization Server

Adding `client-id` to `application.yml` **does not automatically create a client registration at the AS**. The AS must know this identity, how to authenticate it, and what permissions it has to call introspection.

A hypothetical configuration profile at the AS:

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

This is **not** a file you can paste into any AS such as Spring Authorization Server, Keycloak, or an arbitrary identity provider. Each AS has its own administration model. The purpose is to describe the mandatory conditions that must be decided.

### 5.1. What Needs to Be Created at the AS?

1. **Register a caller identifier** for Orders RS, for example `orders-api-introspector`.
2. **Set up the authentication method** for the introspection endpoint (Basic secret, mTLS, private-key assertion, or whatever mechanism the AS supports).
3. **Grant the right introspection permissions**: which issuer, tenant, audience, and token types can be queried?
4. **Limit metadata**: what `active`, scope/audience, and subject claims does the RS need to check permissions?
5. **Define credential rotation/revocation**: who creates/changes/revokes secrets, logs administrative events, and what abuse detection mechanisms exist?
6. **Define rate limits, audit, and network protection**: can a compromised RS abuse the endpoint to probe tokens?
7. **Test responses** with valid tokens, revoked/expired tokens, wrong-audience tokens, and unauthorized callers.

### 5.2. Least Privilege: Introspection Permission Is Not AS Admin Permission

The `orders-api-introspector` identity typically **does not need**:

- Full permission to issue access/refresh tokens.
- Permission to read all users' profiles.
- Permission to revoke tokens of all OAuth clients.
- Permission to administer clients or modify scopes.
- Permission to query metadata of Payments API and tenants outside Orders.

**Do not use a super-admin credential** as `client-secret` just to make the introspection endpoint return HTTP 200. An RS secret leak incident could then have an impact far beyond token verification.

### 5.3. Separate Callers by Resource Server and Environment

| Environment/Service | Illustrative Introspection Caller ID | Scope |
| --- | --- | --- |
| Production Orders | `orders-api-introspector-prod` | Orders production |
| Production Payments | `payments-api-introspector-prod` | Payments production |
| Staging Orders | `orders-api-introspector-stage` | Orders staging, dummy tokens |
| Development Orders | `orders-api-introspector-dev` | Mock/dev AS |

This separation allows revoking/rotating one credential when an RS is compromised with minimal disruption to other RSs. **This is a risk-recommended architecture**, not an RFC requirement to have one ID per pod; multiple instances of the same RS can share a service identity depending on the model.

### 5.4. AS Must Authenticate **and Authorize** the Introspection Caller

Authentication answers "is the client ID/secret valid?". Authorization answers "is this client allowed to ask about **this specific token and specific metadata**?".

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

RFC 7662 allows the AS to use caller context when deciding the response. However, **do not assume every AS provider enables audience filtering by default**; it must be verified and configured. Do not rely on the introspection client ID as a substitute for checking the token's `aud` and `iss`.

### 5.5. Do Not Treat Token Text as Caller "Identity"

An RS sending `token=T1` in the body **does not mean it has the right to know T1's metadata**. If the introspection endpoint does not authenticate/authorize the caller, someone with a guessable token or one picked up from logs can use the endpoint to discover token state or subject data.

Therefore, the client ID/secret is not merely a Spring Boot formality — it is a **trust boundary** between services allowed and not allowed to look up tokens.

## 6. Reading the Response According to Each ID's Role

An illustrative response:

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

Principles:

- **RS caller ID** (`orders-api-introspector`) belongs in the **authentication configuration for connecting to the AS**.
- **Token `client_id`** (`shop-web`) is metadata that can be used for **original-client policy**, if the AS provides it and the RS needs it.
- **`sub`** is the subject represented by the token per the contract; not the RS credential.
- **`aud`** determines which API may use the token, not the introspection login identifier.
- **`iss`** determines which AS issued the token; not the introspection endpoint URL by default.
- **`scope`** describes permissions granted by the AS, not the permissions the RS caller has to call introspection.

### 6.1. Example of an Incorrect Check

~~~text
# SAI
require token_info.client_id == configured_introspection_client_id
~~~

In a normal authorization-code flow, the token has `client_id=shop-web`, while the RS introspection ID is `orders-api-introspector`. If both values are compared because they share the name "client ID", the application will reject every valid `shop-web` token.

Worse, if the development team tries to "fix" this by using `shop-web`'s secret on the Orders RS, it can cause **credential reuse and improper introspection permissions**.

### 6.2. Example of a Correct Check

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

Checking the original client `token_info.client_id` can be **added** if the API only accepts tokens from certain approved clients; that is a separate policy, not a step to compare against the RS introspection ID.

## 7. Spring Security: Creating a SecurityFilterChain to Protect the API

For a Servlet Resource Server, for example:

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

With the properties configuration in section 4, Spring Boot can provide an introspector for the RS to call the AS. When the token is valid and scopes are converted into authorities per configuration, route rules use `SCOPE_orders.read` or `SCOPE_orders.write`.

**Limitations to state clearly:**

1. This example **only illustrates Basic introspection + route-level scope**. It does not yet implement tenant/business ACLs in `OrderService`.
2. It **does not automatically verify the expected audience/issuer** without adding an appropriate validator/contract according to the framework/AS in use.
3. It **does not automatically convert an opaque DPoP-bound token into one with proof validation** or check mTLS cert binding.
4. An HTTP 200 from the AS is only transport success: JSON `{"active": false}` must still be rejected.
5. Production APIs must decide `/actuator/health`, other actuators, CSRF/session, and error handling according to architecture; do not copy the example and assume every endpoint is properly protected.

### 7.1. Separating Request Authentication from Business Authorization

Example:

~~~java
@GetMapping("/api/orders/{orderId}")
public OrderDto getOrder(
        @PathVariable String orderId,
        Authentication authentication) {

    return orderService.findOrderVisibleToAuthenticatedCaller(
        orderId, authentication);
}
~~~

The RS having verified `active:true` and `orders.read` **does not mean the caller can view every order**. The service must check ownership, tenant, order state, and related rules.

### 7.2. Using `client-id` in Config Does Not Grant Authorities

Spring Boot `opaquetoken.client-id` serves **sending credentials from the RS to the AS**, not turning that client into a user in Spring `Authentication`. Authorities are typically built from the validated introspection response/metadata, depending on implementation and configuration.

If logging `authentication.getName()`, that is also not guaranteed to be the RS introspection client ID; it may be the token's `sub`. For auditing, **authenticated principal**, **original OAuth client ID**, and **RS caller** must be distinguished right in the data model.

## 8. Ensuring Validation Does Not Rely Solely on `active`

**Client ID + secret allows the RS to ask the AS; it does not prove the token has permission to call the current API.** The response needs to be verified against policy:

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

### 8.1. Contract When Optional Metadata Is Missing

RFC 7662 only mandates `active`; if `aud`/`iss`/`exp` are missing, one of the following bases is needed:

- **Explicit response contract**: the AS is required to return the fields the RS needs.
- **Verified caller-bound introspection contract**: the AS only returns `active:true` when the token is valid for the corresponding RS caller/resource and provides reliable guarantees about issuer/audience/time.
- **Another system-designed guarantee** for a specific token type that is not generalized to other tokens.

**Validation cannot be replaced by "the AS returning active:true is enough for every API"** if the AS has not proven a resource-binding guarantee. When the contract requires a field that the AS omits, reject or report an appropriate integration failure rather than granting access by default.

### 8.2. Do Not Reflect the Client Secret into Authentication

The RS's introspection credential **does not belong to the user's principal**. Do not attach the secret to `Authentication.details`, HTTP responses, MDC, access logs, or traces. Also do not pass secrets via internal headers to downstream RSs.

Microservices that need to verify tokens must have **their own identity/authorization or a trusted gateway assertion**, rather than forwarding the introspection ID/secret to every downstream service just because they are in the same cluster.

## 9. Caller Authentication Methods: Which Secret Can Go with a Client ID?

RFC 7662 requires the introspection endpoint to be protected and the AS to authenticate/authorize the protected resource appropriately. **The RFC does not require every AS to use only HTTP Basic**. The client ID usually serves as the registered identifier, while the method to prove identity depends on the AS.

| Method | Proof provided by caller | Implementation trade-offs |
| --- | --- | --- |
| **HTTP Basic client secret** | Client ID + secret sent over TLS | Simple, common; requires protecting/rotating shared secret |
| **Client secret in request body** | Client ID/secret in form per AS profile | Easy to leak into body logs; usually not preferred over suitable stronger methods |
| **mTLS client authentication** | Certificate/private key and registered identity | Reduces shared-secret exposure; requires PKI, TLS termination, cert rotation |
| **JWT client assertion / private-key-based authentication** | JWT assertion signed with registered private key | Does not send static secret; requires key management, `aud`, `exp`/`jti`, and anti-replay assertion |
| **Workload identity via gateway/extension** | Verified service assertion or identity | Depends on trust boundary, standard/profile, and AS config; not an RFC 7662 default |

**Do not confuse** how the RS authenticates with the AS to call introspection with the **DPoP/mTLS-bound access token** mechanism that an OAuth client uses when calling the RS. They may both use mTLS or keys, but they are **two independent authentication boundaries**:

~~~text
OAuth Client  --access token/proof--> Orders RS
Orders RS     --introspection caller credentials--> AS
~~~

If the RS uses a private key to authenticate introspection, that does not by default turn the access token being verified into a proof-of-possession token.

### 9.1. HTTP Basic: Client ID Is the Username of the Corresponding Credential

For an AS registering `client_secret_basic`, the RS sends:

~~~http
Authorization: Basic <encoded-client-id-and-secret>
~~~

When changing the `client-id` value without a corresponding registration at the AS, **upstream 401/403** typically occurs because caller authentication/authorization fails. Do not "fix" this by hardcoding the secret and ID of an admin account or a user's client.

### 9.2. mTLS Introspection Is Not Just Changing the URL

If the AS requires mTLS, the RS needs a TLS client certificate and private key when connecting **to the introspection endpoint**. Simply setting:

~~~yaml
client-id: orders-api-introspector
client-secret: ${NOT_USED_IN_MTLS}
~~~

**does not automatically** make the HTTP client perform mutual TLS. You need to configure the SSL/TLS client with the proper certificate/truststore for the method, and may need a custom introspector or HTTP client customization depending on the Spring Security version.

When a gateway terminates TLS, the AS must actually receive a trusted caller identity. A self-declared `X-Client-Cert` header from the Internet does not replace TLS client authentication.

### 9.3. JWT Client Assertion

An AS may accept a **signed JWT assertion** to authenticate the RS caller per mechanisms/profiles supported by the AS, related to RFC 7523. The assertion needs the sender/client ID, correct audience/token endpoint, short lifetime, and replay protection per the contract.

**Do not arbitrarily use a DPoP proof as a JWT client assertion**: a proof and a client assertion have different purposes, claims, `aud`, and validation. Do not assume Spring Boot `opaquetoken.client-id` automatically generates a signed assertion just because the RS has a keystore.

### 9.4. Choosing a Method Based on Operational Capability

| Situation | Consideration |
| --- | --- |
| A small backend RS; AS only supports Basic | Basic over HTTPS + secret manager + rotation |
| RS and AS already have PKI/service identity | mTLS introspection if AS supports it and trust boundary is clear |
| AS requires key-based client authentication | JWT assertion from trusted signer with replay protection |
| RS runs on managed platform with workload identity | Use official integration with clear auth/authorization; do not blindly trust headers |
| Multiple RSs/tenants with different permissions | Separate client identities and AS policies by issuer/resource |

**Decisions are not based on which mechanism sounds stronger on paper.** A misconfigured mTLS topology or a JWT assertion storing a plaintext private key can be riskier than tightly managed Basic.

## 10. Lifecycle of the Introspection Client ID and Secret

A registration typically has at least these states:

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

### 10.1. Who Owns the Credential?

There should be a managing owner/process:

- Service owner: the Orders RS operations team.
- AS registration owner: the Identity/Authorization team.
- Provisioning channel: controlled, with proper audit and approval.
- Secret store: secret manager/runtime infrastructure, not Git or spreadsheets.
- Rotation schedule and recovery when a deployment retains an old secret.
- Plan to disable the registration when the RS is decommissioned or compromised.

**The client ID does not necessarily have to change when rotating the secret**. An AS may allow rotating secrets on the same registration ID. The duration of concurrent support for multiple secrets/keys depends on the provider and policy; do not assume overlap is always available.

### 10.2. Rotation Model with an Overlap Period

In an AS that supports both old and new secrets simultaneously during a transition period:

~~~text
t0  AS: client ID orders-api-introspector có secret S1.
t1  AS thêm secret S2 (S1 vẫn còn hiệu lực trong cửa sổ chuyển).
t2  Secret manager phát hành S2 cho Orders RS.
t3  Rolling deployment cập nhật tất cả pods/regions.
t4  Verify introspection dùng S2 thành công tại mọi RS instance.
t5  AS vô hiệu S1, kiểm tra không còn request với S1.
~~~

All `S1`/`S2` in the model are **symbols**, not real values. If the AS **does not support overlap**, you need a plan to change registrations/keys per AS capabilities, a coordinated rollout plan, and downtime impact assessment; do not claim unconditional zero-downtime.

### 10.3. Failed Rotation Can Cause a Full RS Outage

A common failure:

~~~text
AS đã disable S1.
RS-A được cập nhật S2.
RS-B ở region khác vẫn dùng S1.

Request vào RS-B:
  introspection -> AS HTTP 401 do caller authentication failed.
  RS-B không thể xác minh token mới.
~~~

**Do not fail open** or switch to "trust the token because it has an `ot_` format". RS-B must stop granting access when verification results are missing per policy and report an appropriate availability error. Ops needs alerts, rollback with a valid credential if permitted, or completion of the rollout.

### 10.4. Changing the Secret Without Printing the Secret in Logs

Do not debug with:

~~~text
INFO introspection client-id=orders-api-introspector,
     client-secret=supersecret
~~~

You can log:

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

Only log a **non-secret version label** if that label itself does not reveal sensitive information. Do not log the Base64 Basic value, private-key material, raw certificates with private keys, or the contents of the introspection form token.

### 10.5. Revoking an Introspection Credential Differs from Revoking an Access Token

| Action | Affected target |
| --- | --- |
| Disable `orders-api-introspector` at AS | Orders RS loses permission to introspect under this registration |
| Revoke access token T1 | OAuth client cannot use T1 with applicable RSs per propagation |
| Disable OAuth client `shop-web` | Affects grant/issuance of client `shop-web` per AS policy |
| Revoke refresh token family | Prevents refresh per applicable family/grant |
| Rotate AS TLS certificate | Affects RS→AS connection if truststore is mismatched |

**Do not use an introspection secret replacement operation to substitute for revoking a leaked access token**. Conversely, revoking a single user's token is no reason to disable the entire RS introspection caller.

## 11. Protecting Secrets on the RS → AS Path

In an HTTP POST introspection request, two things must be protected:

~~~text
Authorization: Basic <RS authentication credential>
Form body: token=<client access token>
~~~

### 11.1. TLS Properly Means More Than "Seeing HTTPS in the URL"

A client needs to:

1. Connect to the **configured/trusted AS hostname**.
2. Verify the certificate chain and hostname against the truststore.
3. Never disable TLS verification to work around certificate errors.
4. Restrict redirects so Basic headers/form tokens are not leaked to untrusted origins.
5. Apply timeouts/bounded retries so requests do not block indefinitely.
6. Confirm proxy/egress routing does not send requests to the wrong endpoint.

**Do not construct the introspection URL from data inside the opaque token**. The token is untrusted data for deciding endpoint/tenant; the AS endpoint must be chosen from a controlled trust registry configuration.

### 11.2. Do Not Log Headers and Form Bodies

If an HTTP client library allows wiretap/debug logging, verify it does not print:

- `Authorization: Basic ...`.
- `token=<opaque-token>`.
- `client_secret` if an authentication method uses the form body.
- Full introspection responses containing unnecessary `sub`, `aud`, and scopes.

A sufficient log:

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

If security auditing requires correlation by token, prefer an **internal token ID** or an authorized HMAC fingerprint instead of the raw access token. Do not use raw tokens as Prometheus labels.

### 11.3. Are Secrets in Environment Variables Completely Safe?

No. Environment variables are convenient for configuration, but they can be exposed via:

- Process crash dumps, debug tooling, or administrators inspecting process environments.
- CI runners printing the entire environment.
- Container inspection or unprotected configuration dashboards.
- Startup files/scripts echoing variables.

A secret store/IAM, restricted read permissions, redaction in CI/APM, and a rotation process are needed. Do not claim "using `${ENV}` makes secrets impossible to leak".

### 11.4. Secret Scanning and Canary

In staging, use a test credential registered at a fake AS; run tests sending requests, introspection, upstream errors/timeouts, and verify **gateway/app/APM/error-report logs** do not record the Basic header or form token.

If a real secret is used to test logging, the test itself can create extra copies of the credential. Do not put production credentials into cassettes, HAR files, or test fixtures.

## 12. Multiple Authorization Servers and Multiple Tenants

A system may trust multiple issuers, but **do not use one `client-id` and `client-secret` to arbitrarily query every endpoint** unless the architecture and AS explicitly allow it.

Illustrative logical configuration:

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

Each issuer may require different credentials, tenant boundaries, and separate metadata mapping. **Do not infer the issuer from token text**, because an opaque token has no trusted structure and an attacker can put a prefix resembling another issuer.

### 12.1. Confused Deputy Risk When Choosing an Endpoint

Anti-pattern:

~~~text
issuer = parse_prefix_from_opaque_token(token)
url = request.headers["X-Introspection-Endpoint"]
POST url with configured_RS_basic_credentials and token
~~~

If an attacker controls the endpoint, the RS may send the **introspection secret and raw token** to the attacker's server: this is an SSRF and credential exfiltration risk.

Correct approach:

~~~text
AS routing = trusted_configuration_registry()
eligible_issuers = policy_for_this_route_and_tenant()
for issuer in bounded_approved_strategy(eligible_issuers):
    use only issuer_specific_credentials_to_call_trusted_endpoint()
    require result maps to that issuer and this RS audience
~~~

This is **pseudocode**. Trying multiple ASs must limit the count and handle timeouts/rate limits, avoiding sending a token to every AS and leaking metadata across parties. Ideally, there is a **trusted routing context** or a token namespace governed by AS/RS to avoid unnecessary introspection.

### 12.2. Same ID Name on Two ASs Is Not One Identity

Two different ASs can register the same name `orders-api-introspector`. The actual identity consists of **issuer endpoint + registration + authentication method/key**. Do not share AS-A's secret with AS-B just because the client ID names match.

### 12.3. Cache by Caller Context

An introspection cache key should separate:

~~~text
cache_key = (
  trusted_issuer,
  authenticated_introspection_caller_id,
  expected_resource_audience,
  HMAC_SHA256(cache_secret, opaque_access_token)
)
~~~

This is an illustrative design. If the AS filters responses by caller, Orders' cache cannot grant permissions/metadata to Payments; the cache must also keep TTL not exceeding `exp`. Raw tokens, Basic secrets, or subject emails should not be put into key logs.

## 13. Introspection Errors: Distinguishing Client ID/Secret Errors from Invalid Tokens

This is one of the most dangerous causes of operational failures when configuring `client-id`.

### 13.1. Four Different Response Paths

| AS response/scenario | Meaning | Safe reaction at RS |
| --- | --- | --- |
| **HTTP 200, `{"active":true,...}`** | Caller is allowed to introspect; token is evaluated as active by AS | Proceed to check issuer/audience/scope/exp/binding/ACL |
| **HTTP 200, `{"active":false}`** | Caller is allowed to introspect; token is inactive or AS does not disclose more details per contract | Reject token; usually return Bearer 401 `invalid_token` |
| **AS HTTP 401/403** | RS introspection caller is not authenticated/authorized or is blocked by AS | **Do not** automatically blame client access token as inactive; report integration error and fail closed |
| **AS timeout/429/5xx/TLS failure** | AS/verification path is unavailable or rate-limiting | Do not fail open; apply timeout/backoff and valid cache policy if any |

**HTTP 200 does not mean the token is valid**, and **HTTP 401 from the AS does not mean the access token is wrong**. Only a contract-compliant introspection response, along with metadata and policy conditions, allows the RS to create an Authentication.

### 13.2. Error Mapping at the API Boundary

An HTTP design at the RS may return:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
~~~

for an **invalid token**. If the token is valid but lacks `orders.write`, it may return:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.write"
Cache-Control: no-store
~~~

For an error where the **RS credential is rejected by the AS** or an AS outage, an API may return **503 Service Unavailable** or an appropriate server error so clients do not think the access token needs a refresh. **Spring Security's exact exception mapping varies by version/configuration**, so the actual pipeline/entry point must be checked; do not assume default configuration snippets will automatically return 503.

### 13.3. Fail Closed Does Not Mean Automatically Revoking the Token

When the RS loses permission to call the AS due to a wrong secret, that **does not prove the access token has been revoked**. The RS needs to block access when unable to verify, but **must not write a token revocation to the Token Store** or emit a `TOKEN_REVOKED` event just because an AS connection failed.

If the AS recovers and the token is still active, the RS can verify it again. Avoid caching `active:false` from an HTTP 401/5xx exception and causing valid tokens to be rejected for an extended time.

### 13.4. Example Proper Log When Secret Expires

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

Do not log `client-secret`, Basic Authorization, raw tokens, `token=...` body, or full introspection responses. Client ID can be logged as a technical label per policy because it is **not a secret**, though some organizations restrict exposing client/topology names; appropriate view permissions are required.

## 14. Introspection Caching and the Impact of Client Identity

Whether default or custom, **caching is a separate architectural decision**: the Spring Boot properties above **do not by default mean introspection responses are cached with your desired TTL**. You must check whether there is a cache layer in the RS, gateway, proxy, sidecar, or AS.

### 14.1. Why Must the Cache Know the Caller?

If the AS returns a **caller-scoped response**:

~~~text
Token T1 có audiences [Orders].
Orders RS introspection -> active=true, scope=orders.read.
Payments RS introspection -> active=false hoặc response không cho phép.
~~~

A cache keyed **only by token text** could return Orders' result to Payments, leading to metadata leaks or incorrect permissions.

The token fingerprint should be bound with:

- Issuer and **trusted AS context**.
- Identity of the RS introspection caller.
- Audience that the RS is expected to verify.
- Policy/tenant version if metadata depends on them.
- Internal token ID or HMAC fingerprint that does not expose the raw token.

### 14.2. Hard TTL and Expiration

Example:

~~~text
max_positive_cache_ttl = 20 seconds
now_utc = 12:00:00
token_exp = 12:00:09
clock_safety_margin = 2 seconds

effective_ttl = min(20, 9 - 2) = 7 seconds
~~~

A cached `active:true` result **must not live past `exp`**. `exp` is optional in RFC 7662; if missing, a provably safe TTL contract is required, or do not cache. Do not use a sliding TTL from cache hits to keep a token alive indefinitely.

### 14.3. Revocation Makes Stale Cache a Risk

~~~text
10:00:00 RS cache T1 active=true, TTL 20 giây.
10:00:05 AS revoke T1.
10:00:06 AS introspection mới trả active=false.
10:00:10 RS vẫn còn positive cache active=true.
10:00:20 Hard TTL hết, RS introspect lại.
~~~

For high-risk endpoints, shorter TTLs, invalidation events, AS caller-bound freshness policies, or direct revalidation may be required. **Introspection client ID does not determine the TTL/revocation SLO**; it only participates in authentication and verification context.

### 14.4. Does Changing the Client Secret Invalidate Valid Cache?

This depends on policy:

- **Token state** may still be active even though the RS introspection credential just rotated.
- **Cached decisions** may be used until hard TTL during an AS outage if policy permits, but must not be used outside issuer/audience/caller context or after revocation/exp.
- If the **RS registration is disabled due to compromise**, policy may require stopping acceptance of cached decisions tied to that caller as well, especially if metadata/permission leak risk is high.

Do not assume secret rotation automatically clears every cache in the cluster. When changing an RS caller's introspection permissions, there must be appropriate **cache invalidation or policy version fencing**.

### 14.5. Cached Status Must Not Replace Caller Authentication

If the RS caches positive tokens, using the cache is a **bounded exception to round-trip introspection**. It does not allow an arbitrary process to read the cache and assume the `orders-api-introspector` identity to query other tokens. RBAC/service identity and cache access control according to the trust boundary are required.

## 15. Fault Tolerance: How Does a Misconfigured Client ID Affect the Whole System?

An ID/secret used across multiple RS instances can become a **shared dependency**. Symptoms to monitor:

| Failure mode | Symptom | Common cause | Handling |
| --- | --- | --- | --- |
| Old secret | AS returns 401 to all pods after rotation | AS disabled secret before rollout finished | Check secret version and AS registration; controlled rollout |
| Typo in client ID | Cannot introspect in new environment | Wrong registration/mapping | Compare ID in secret store with AS registration; do not print secret |
| Wrong AS host | Timeout/TLS/caller not found | Endpoint from another env | Restore trusted URL, issuer, and environment mapping |
| Wrong client auth method | Basic rejected by AS | AS requires mTLS/JWT assertion | Integrate method supported by AS; do not abuse admin credential |
| Caller disabled | AS 401/403, sudden spike | Incident response, service decommissioning | Check reason for disable; do not re-enable if compromised |
| Introspection rate limit | AS 429/503 when QPS increases | No cache or retry storm | Capacity/backoff/limited cache per policy |
| AS outage | Timeout/5xx, token unverified | HA/network/storage | Fail closed, circuit breaker, SLO |
| DNS/TLS certificate error | Handshake failed | Truststore, SNI, or cert rotation | Fix trust settings; do not disable certificate verification |
| One region using old secret | Only RS in that region fails | Stale config/image/secrets sync | Canary/health check per region |
| AS returns metadata missing `aud` | Authentication fails policy | Wrong AS profile or optional field omitted | Fix contract; do not bypass with default allow |
| Cache returns metadata of wrong-audience token | Incorrect authorization | Cache key missing issuer/RS context | Invalidate cache, fix key, and test |

### 15.1. Protecting the AS from Retry Storms

When the AS returns 401 because the RS uses the wrong secret, **retrying thousands of times immediately** will not make the secret right. You should:

- Distinguish configuration 401 from transient 5xx/timeout errors.
- Use bounded retries only for potentially recoverable errors.
- Have a circuit breaker/rate limit to protect the AS.
- Alert proactively when authentication failure rate spikes.
- Never extend cache indefinitely to hide errors.

### 15.2. Health Checks Must Point to the Right Cause

An RS can have a healthy JVM returning 200 on its liveness endpoint, yet **be unable to verify a single token** because the client secret is broken.

You should separate:

- **Liveness:** process is alive, avoiding unnecessary restart loops.
- **Readiness/Dependency health:** can the RS reach the AS / is it qualified to serve the API (without printing secrets in status)?
- **SLO telemetry:** introspection success/failure rate, p95 latency, caller authentication errors, token rejections.

Do not run an introspection command with a real production token in a liveness probe every few seconds. A designed test contract/AS health check can be used, but its purpose/cost must be verified and the health endpoint must not become a token-probing API.

### 15.3. Fail Closed and Client-Visible Behavior

~~~text
if no trusted result and AS is unavailable:
    do_not_create_authenticated_principal()
    record_sanitized_dependency_error()
    return service_error_according_to_RS_policy()
~~~

**Do not**:

~~~text
if AS_returns_401 or AS_timeout:
    assume_token_is_valid_if_it_starts_with("ot_")
~~~

An opaque token has no structure for the RS to verify signatures/claims itself; even token text that looks valid can be forged, revoked, expired, or for the wrong audience.

## 16. Observability: Properly Viewing Caller and Token Sides

A dashboard can typically distinguish:

- **Caller authentication metrics:** whether the RS ID/registration is accepted or rejected by the AS.
- **Token status metrics:** among valid introspection responses, active/inactive tokens.
- **Authorization metrics:** after verification, whether the caller has sufficient scope/ACL.
- **Dependency metrics:** AS timeouts, network/TLS failures, latency, 429/5xx.

If everything is lumped into `invalid_token`, operations will fail to detect that the RS credential has expired.

### 16.1. Recommended Metrics

| Illustrative metric | Data group | Usage |
| --- | --- | --- |
| `introspection_upstream_http_status_total` | AS status code and governed caller ID | Detect 401/403 on RS→AS |
| `introspection_token_active_result_total` | Active/Inactive from valid responses | Observe token validation without mixing network errors |
| `introspection_latency_seconds` | Latency histogram by AS/region | Forecast latency/capacity |
| `introspection_caller_credential_version` | Non-secret version label | Detect pods using stale config |
| `introspection_cache_hit_ratio` | Cache/issuer/audience context | Tune AS load and TTL |
| `introspection_verification_unavailable_total` | Network/TLS/5xx/timeout errors | Alert on outages and fail-closed |
| `authorization_denied_total` | Scope, audience, ACL outcome | Detect policy drift |
| `revocation_visibility_lag_seconds` | Revoke AS→RS | Measure propagation SLO |

These names are **suggestions** only, not default Spring Security metrics. Do not add raw tokens, secrets, emails, subjects, or `jti` to labels. The RS caller ID is operational metadata and still needs cardinality/privacy limits.

### 16.2. Error Logs Without Leaking Credentials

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

Do not log:

~~~text
introspection client_secret=...
Authorization: Basic ...
token=ot_...
response body with user profile...
~~~

### 16.3. Alerts Focused on Actual Changes

Example alert:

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

Thresholds must be chosen based on baseline traffic. Do not send client secrets via alert payloads; if referencing a secrets manager is needed, only reference a **version/secret reference** readable separately by authorized personnel.

## 17. Testing Client ID Configuration: What Must Be Proven?

When writing integration tests, **do not just check that the Spring context starts successfully**. The application may bind properties correctly, yet the AS rejects the caller due to ID/secret, method, audience, or another registration mismatch.

A test suite should have a **mock AS in the test environment** or a registered sandbox AS, without using production credentials.

### 17.1. Conceptual Test Harness

~~~mermaid
flowchart LR
    TEST[Test runner] -->|Bearer fake token| RS[Spring Boot Orders RS]
    RS -->|POST introspect + RS Basic credential| MOCK[Mock Authorization Server]
    MOCK -->|Controlled response| RS
    TEST -->|Assert RS response| RS
    TEST -->|Assert mock request contract| MOCK
    TEST -->|Inspect sanitized test logs| LOG[Log capture]
~~~

Example mock AS response:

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

**If tests run after the `exp` timestamp in the sample data**, an active response will be rejected by proper policy. Therefore, when testing with expiry, generate `exp` relative to a **fixed/mock Clock** or a controlled future date, rather than using a fixed example timestamp from documentation as a real token.

### 17.2. Verifying the Request from RS to Mock AS

Framework-neutral pseudocode:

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

This is a **test contract**, not specific WireMock/MockWebServer syntax. When tests capture raw HTTP requests to assert the Basic header, keep the capture in isolated test memory and **do not print the raw Basic value into CI results**. You can decode/compare inside the test, then discard or not store the artifact.

### 17.3. Case Needing Distinction Between Client ID and Token `client_id`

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

If the contract guarantees issuer/audience/expiry or they are checked by an equivalent source, the request can be accepted even though:

~~~text
token.client_id != RS.introspection_client_id
~~~

**This very test helps catch an important logic bug**: comparing `client_id` metadata against the RS's credential ID.

### 17.4. Testing AS Caller Authentication Failure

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

Do not hardcode an exact HTTP 503 expectation in the test if the implementation has not yet configured such an exception handler. First define the error contract; **most importantly, do not grant access when caller authentication fails**.

## 18. Case Study: One AS, Three OAuth Clients, and Two Resource Servers

### 18.1. Architecture

Suppose:

- AS: `https://auth.example.com`.
- OAuth client `shop-web` uses Authorization Code + PKCE.
- OAuth client `warehouse-worker` uses Client Credentials.
- Orders RS: `https://api.example.com/orders`.
- Payments RS: `https://api.example.com/payments`.
- RS introspection caller `orders-api-introspector` with Orders permissions.
- RS introspection caller `payments-api-introspector` with Payments permissions.

The system has tokens:

~~~text
T1: client_id=shop-web, sub=user-42,
    aud=Orders, scope=orders.read

T2: client_id=warehouse-worker, sub=warehouse-worker,
    aud=Orders, scope=orders.write

T3: client_id=shop-web, sub=user-42,
    aud=Payments, scope=payments.read
~~~

This is **illustrative data**. With a client-credentials grant, the meaning of `sub` depends on the AS/profile; it may be the client identity or omit the `sub` field. Do not assume every AS must return `sub=client_id`.

### A. `shop-web` Uses Token T1 at Orders

1. Client sends `Authorization: Bearer T1` to Orders RS.
2. RS calls AS introspection using **`orders-api-introspector`**.
3. AS authenticates caller; returns `active:true, client_id:shop-web, aud:Orders, scope:orders.read`.
4. RS verifies audience/scope/expiry and ACL of `user-42`.

**Result:** the request can succeed. Two different client IDs are normal, not an error.

### B. `warehouse-worker` Uses T2 at Orders

The RS uses **the same introspection caller ID** `orders-api-introspector`, even though the token belongs to **OAuth client `warehouse-worker`**, because the caller is **Orders RS**.

If Orders only allows service clients to perform `orders.write`, the policy can also check `token.client_id=warehouse-worker` in addition to scope/audience. This check is a **business client allowlist**, not required by `opaquetoken.client-id`.

### C. T3 Is Sent Mistakenly to Orders

Token T3 belongs to `shop-web` but has **audience Payments**.

Orders RS can still call introspection with its valid ID, but upon seeing `aud=Payments` must reject it. The AS itself may return `active:false` to the Orders caller if a caller-scoped policy is implemented.

**Do not accept T3 just because the AS returns `active:true` or `client_id=shop-web` is a known client.**

### D. Payments Mistakenly Uses Orders' Introspection Credential

A copy-paste error causes the Payments deployment to configure:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          client-id: orders-api-introspector
          client-secret: ${ORDERS_RS_SECRET}
~~~

If the AS does not authorize by audience, Payments might receive metadata it should not have or enforce the wrong policy. If the AS has a caller-scoped policy, requests might be rejected. **In both cases the registration must be fixed**; do not expand Orders' credential just to "make it work".

### E. Orders Secret Is Leaked in Logs

An HTTP client interceptor in Orders prints:

~~~text
Authorization: Basic <orders-api-introspector-secret>
token=T1
~~~

**Both credentials are exposed together.** The security team must:

1. Stop further logging, restrict permissions to view exports/backups.
2. Rotate/disable Orders' introspection credential per AS/RS policy.
3. Evaluate T1 and other access tokens appearing in logs; revoke as needed.
4. Verify all RS instances are using the new credential.
5. Check whether an outsider used the introspection credential to probe tokens or fetch metadata.

Do not only revoke T1 and forget the RS's Basic secret.

### F. Orders Registration Is Disabled While RS Still Has Cache

The AS disables `orders-api-introspector` after detecting a compromise. Some RS pods still hold a positive `active:true` cache for T1.

The design must decide whether **cached decisions tied to a disabled caller** need immediate invalidation. When a caller's integrity is in doubt, failing closed may be required instead of continuing to use the cache even within TTL. Do not assume the AS disabling a registration will push invalidation to every cache.

### G. One Region Has Not Received the New Secret

Region A uses S2, Region B uses S1. The AS has disabled S1, causing only Region B to fail. Alerting by `service/region/caller credential version` helps distinguish this from invalid tokens.

Execute rollout/rotation according to plan and verify **every region**, not just one request at a shared gateway.

### H. Token Is Properly Revoked, Yet RS Caches Improperly

The AS returns `active:false` for T1 after revocation, but Orders RS retains a positive cached decision past `exp` due to a sliding TTL. Changing the introspection client ID does not solve this bug; cache hard TTL, event invalidation, and a revocation SLO are needed.

**Case study conclusion:** the **introspection client ID is the identity of the RS when asking the AS**, while token `client_id` and subject/audience/scope are separate token metadata. Correct caller authentication is only the **first step** of secure opaque token verification.

## 19. Troubleshooting by Symptom Instead of "Trying Another Client ID"

| Symptom | Verification step | What NOT to do |
| --- | --- | --- |
| Every token gets 401 at RS after deploy | Check AS caller-auth status, secret version, routing/issuer | Do not put access tokens in debug URLs |
| AS introspection returns 401 | Check registration ID, secret, auth method, disabled status | Do not treat all client tokens as invalid |
| AS 403 | Check introspection permission, resource/tenant constraints | Do not switch to super-admin |
| AS 200 `active:false` with valid test token | Check if token is truly active, issuer/audience, AS caller filtering, exp | Do not "accept if token has the right prefix" |
| AS 200 `active:true` yet RS returns 401 | Check issuer/aud/exp/binding contract and principal mapping | Do not skip validation to test production |
| AS 200 active and RS 403 | Check scope/ACL, route security configuration | Do not grant permissions based on introspection caller ID |
| RS fails only in one region | Check env secret/version/TLS/endpoint per pod/region | Do not mass-restart before isolating |
| TLS handshake error | Check hostname, truststore, certificate, proxy/mTLS config | Do not disable certificate validation |
| Token endpoint works but introspection does not | Check different endpoints, caller registration/permission | Do not assume token endpoint auth is also valid at introspection |
| Spring does not automatically use custom auth method | Check version/framework support and configured introspector | Do not set a dummy client-secret expecting mTLS to auto-enable |
| AS 429 under load spike | Measure QPS, cache hit, rate limit, retry | Do not drop token verification |
| Still seeing 401 errors after rotation | Find stale pods/secret versions, AS overlap | Do not log S1/S2 to compare |

### 19.1. Safe Troubleshooting Procedure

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

A wrong approach is:

~~~text
"Hãy gửi client secret và token thật vào chat
để tôi tự gọi introspection xem lỗi gì."
~~~

When assistance is needed, provide the **request ID, AS status code, timestamp, service ID, environment, error category, and sanitized logs**. Secrets must only be accessed through authorized management tools, never copied into ordinary support channels.

## 20. Introspection Client ID Configuration Test Matrix

A production-ready test suite must verify the **correct RS caller identity** and **correct token permissions** across the entire path: client → RS → AS → RS authorization.

| Test | Condition/input | Expected result |
| --- | --- | --- |
| Valid client ID and secret | AS has matching registration | AS accepts caller; token continues to be evaluated |
| Client ID not configured | App lacks required config | Fail startup or fail closed per config; do not send anonymous requests |
| Client secret not configured | AS requires Basic | No valid authentication; token query cannot succeed |
| Wrong client ID | Valid secret of another registration | AS rejects; do not treat token as inactive |
| Wrong client secret | Valid caller ID, wrong secret | AS rejects; RS does not grant Authentication |
| Client ID disabled | AS registration off | AS rejects; operational alert |
| Caller introspection permission revoked | Credential still valid | AS rejects per policy |
| AS supports only mTLS | RS configured with Basic | Do not silently drop client authentication; integrate proper method |
| AS uses JWT client assertion | Only `client-id`/`client-secret` configured | Do not assume properties auto-sign JWT |
| Valid client ID but wrong environment | Prod RS calls staging AS | Do not proceed because issuer/AS policy mismatches |
| Duplicate caller ID across two ASs | AS-A credentials used against AS-B | Not treated as the same registration |
| Non-existent introspection endpoint | Wrong URL path | Fail closed; report route/AS error |
| Endpoint host from client header | Header contains fake AS | Do not send Basic secret/token to untrusted URL |
| Cross-origin redirect from AS | HTTP 302 to unknown host | Do not forward credential/token to unknown host |
| AS TLS cert wrong hostname | Wrong CN/SAN/trust | Connection rejected; do not disable verification |
| AS HTTP 401 | Caller authentication failure | RS does not treat as `active:false` |
| AS HTTP 403 | Caller authorization failure | RS does not create principal |
| AS HTTP 429 | Throttled introspection | Bounded retry/backoff, fail closed |
| AS HTTP 500 | AS internal error | Do not authenticate from opaque token prefix |
| AS timeout | No valid cache | Do not create Authentication |
| AS timeout with positive cache within hard TTL | Valid context, policy allows | Use only within bounded TTL/expiry |
| Cache expired during AS outage | Cache expired | Do not extend/sliding TTL |
| AS HTTP 200 + `active:false` | Token revoked/expired/unknown | RS rejects Bearer token |
| AS HTTP 200 + `active:true` | Valid token, sufficient metadata | Continue issuer/audience/scope/ACL policy |
| `active` is a string | `{"active":"true"}` | Do not coerce to true |
| Response missing `active` | JSON differs from schema | Reject instead of treating as valid token |
| AS returns malformed JSON | Invalid JSON | Fail closed; do not parse arbitrarily |
| `client_id` in response differs from RS ID | `shop-web` differs from `orders-api-introspector` | **Do not** treat this as an error |
| `client_id` missing from response | Not required by contract | Do not guess original client; follow policy |
| `sub` differs from OAuth client ID | User token | Check permissions by subject/ACL per contract |
| Wrong audience | Payments token at Orders | Reject even if active |
| Wrong issuer | Token from untrusted AS/tenant | Reject |
| Missing scope | GET/POST requires specific scope | 403 `insufficient_scope` per policy |
| Expired token | `now >= exp` | Reject; do not rescue via cache |
| `aud` metadata missing when RS requires it | AS omits field | Do not grant default access |
| `iss` metadata missing when contract requires it | AS omits issuer | Handle per contract; do not infer issuer from token text |
| Client ID rotated secret successfully | S2 on all pods | No loss of introspection capability |
| Stale pod remaining after rotation | One pod still uses S1 | Detect by region/version; do not print secret |
| Concurrent rotations | AS/secret manager updated out of sync | Only accept overlap per AS policy |
| Secret appears in app logs | DEBUG outbound HTTP | Canary test fails; must scrub |
| Raw token appears in AS logs | Introspection form dump | Canary test fails |
| `client_id` in token metadata misused | Compare `token.client_id == caller_id` | Test detects wrong policy |
| AS caller permitted for Orders asks for Payments | Right AS token, wrong RS | AS responds per policy; Payments still checks `aud` |
| RS cache key is only token text | Two different RS contexts | Test detects cross-context reuse |
| Client credential leaked | Introspection permission abuse | Rotate/disable, audit requests, test IR |
| Service readiness | Wrong AS caller secret | Dependency health reflects degraded auth |
| Public RS health route | `/actuator/health` | Does not leak unnecessary secret/issuer internals |

### 20.1. Three Mandatory Negative Tests

**Negative case 1 — Valid token, wrong RS secret:**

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

**Negative case 2 — Valid caller, wrong-audience token:**

~~~text
RS caller = orders-api-introspector, credentials valid
AS T2 active=true, aud=Payments

Orders RS => REJECT
~~~

**Negative case 3 — Two client IDs unequal yet valid:**

~~~text
RS caller = orders-api-introspector
T1 metadata client_id = shop-web
T1 aud=Orders, scope=orders.read, active=true

Nếu issuer/expiry/ACL cũng đạt, RS không được từ chối
chỉ vì hai client IDs không bằng nhau.
~~~

### 20.2. Testing Without Exposing Credentials

In integration tests, when verifying `Authorization: Basic ...`, ensure:

- The mock AS/test server **does not log the full raw request** into the CI report.
- Test fixtures use **secrets without production permissions**.
- HTTP traces/exporters only have scrubbed event metadata.
- Do not store HAR/cassettes containing raw credentials.
- Tests do not include secrets in assertion failure messages if expected/actual differ.

If a secret is accidentally logged in CI logs, **rotate the leaked test secret** and fix the pipeline; with a production secret, treat it as a real incident.

## 21. Production Checklist for Introspection Client ID

### 21.1. Spring Boot Configuration

1. **Endpoint:** Does `introspection-uri` point to an approved AS endpoint with HTTPS and the right hostname?
2. **Caller identity:** Is `opaquetoken.client-id` a registration dedicated to RS introspection rather than confused with an OAuth login client ID?
3. **Client secret:** Is `opaquetoken.client-secret` retrieved from a secure secret manager/runtime, not hardcoded?
4. **Authentication method:** Does the AS accept Basic per auto-config or require mTLS/JWT assertion?
5. **Environment:** Do dev/staging/production separate URLs, caller registrations, and secrets?
6. **Dependency:** Is there a compatible resource-server starter/Spring Boot/Security version?
7. **Endpoint protection:** Does `SecurityFilterChain` apply properly to all protected APIs with no route bypasses?

### 21.2. AS–RS Contract

8. **AS registration:** Has the AS created and enabled the caller ID, with a clear authentication method and policy?
9. **Least privilege:** Does the caller only introspect the needed resources/issuers/tenants?
10. **Caller auth:** Does the AS authenticate and authorize the caller per RFC 7662 without treating token text as caller credential?
11. **Metadata minimization:** Does the AS avoid returning email/profile/all scopes if the RS does not need them?
12. **Validation:** Does the RS check `active` as a true Boolean, and issuer/audience/scope/exp per contract?
13. **Original OAuth client:** Is `client_id` in the response understood as the original client, not mistakenly compared against the RS caller ID?
14. **Business ACL:** Does the RS still check record/tenant permissions, not only scopes?
15. **Sender constraints:** If tokens are DPoP/mTLS-bound, is there separate metadata/proof/certificate validation?
16. **Multi-AS:** Are caller identities, credentials, routing, and caches separated by AS/tenant?

### 21.3. Secrets Security and Operations

17. **TLS:** Does the RS verify certificates/hostnames when calling the AS without disabling TLS validation?
18. **Transport:** Are Basic secrets and tokens kept out of query strings and redirects to unknown hosts?
19. **Logs:** Are Basic Authorization, form `token`, and sensitive response metadata redacted?
20. **Rotation:** Are there an owner, credential version, overlap strategy/rollout, and recovery plan?
21. **Revocation:** When an RS credential is compromised, can the AS disable the registration, audit, and restrict metadata?
22. **Blast radius:** Are shared admin secrets avoided across multiple RSs/environments?
23. **Monitoring:** Are there alerts for AS 401/403 caller failures, 429, 5xx, TLS, timeouts, and latency?
24. **Readiness:** Can it detect when an RS is alive yet unable to verify tokens?
25. **Rate limiting:** Do retries/circuit breakers avoid flooding the AS when secrets are wrong or during outages?
26. **Fail closed:** Are caller authentication errors or AS unavailability never treated as active tokens?

### 21.4. Caching, Testing, and Deployment

27. **Cache context:** Does the cache key separate issuer, caller ID, and audience without exposing raw tokens?
28. **Cache TTL:** Does caching avoid exceeding `exp` or extending indefinitely, with a revocation propagation SLO?
29. **Canary tests:** Does the mock AS verify the right caller ID/method and response types?
30. **Negative tests:** Are wrong secret, wrong audience, inactive token, missing fields, and AS 401/403/5xx covered?
31. **Deployment:** Has the rolling update verified secret versions across all pods/regions?
32. **DR:** Does restore avoid bringing stale config/expired secrets back into production?
33. **Documentation:** Is there a runbook that does not ask for raw client secrets/access tokens for debugging?
34. **Ownership:** Who is responsible for AS registration, Spring Boot config, secret rotation, and reviewing introspection permissions?

## 22. Conclusion

**Introspection client ID** in Spring Boot opaque token configuration is the **identity of the Resource Server when calling the Authorization Server to ask about a token**, typically used together with a client secret in HTTP Basic over TLS.

Key points to remember:

- `spring.security.oauth2.resourceserver.opaquetoken.client-id` is **not** the `client_id` of the OAuth client that requested the token. In an RFC 7662 response, `client_id` can be `shop-web` while the RS caller is `orders-api-introspector`.
- Client ID is **not a secret**; the client-secret/private key/certificate is the authentication proof that needs protection. The AS must also **authorize the caller** by resource/issuer/tenant.
- Having valid credentials to introspect **does not mean the token is allowed to call every API**. The RS still checks `active`, issuer, audience, scope, lifetime, revocation, sender binding if any, and ACLs.
- **AS HTTP 401 due to a wrong RS secret** differs from **HTTP 200 with `active:false`**. They must be classified accurately, alerted on, and fail closed; never cause clients to refresh access tokens pointlessly or fall back to anonymous allow.
- Secret rotation, caches, TLS, AS outages, and multiple RSs/regions must be designed together. Do not use a single registration with broad administrative permissions to "simplify" things.

A secure system clearly defines: **who is allowed to ask about a token, how the AS authenticates the caller, what metadata the caller is allowed to see, and what the RS must verify before granting access**. When these four questions have answers and are tested end-to-end, `client-id` becomes a proper part of the opaque access token architecture.

## Standards Documents and References

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): request/response, caller authentication/authorization, `active`, token metadata, and caching.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): OAuth client ID, client authentication, grants, access/refresh tokens.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer access token usage and HTTP error semantics.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation, impact on state and introspection.
- [RFC 7617 — The 'Basic' HTTP Authentication Scheme](https://www.rfc-editor.org/rfc/rfc7617): Basic mechanism, credential encoding, and transport protection requirements.
- [RFC 7523 — JSON Web Token (JWT) Profile for OAuth 2.0 Client Authentication and Authorization Grants](https://www.rfc-editor.org/rfc/rfc7523): client authentication models using signed JWT assertions.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS client authentication and certificate-bound tokens (two relationships to distinguish).
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): proof-of-possession of access tokens, independent of introspection calling credentials.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth security practices, reducing token theft, and grant controls.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): audience/resource restrictions when issuing tokens.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): introspection-based authentication and Spring Resource Server configuration.
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): properties, YAML, environment variables, and runtime configuration.
