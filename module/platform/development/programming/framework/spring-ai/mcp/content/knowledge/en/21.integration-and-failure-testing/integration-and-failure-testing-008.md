# Testing Missing, Expired, Wrong-Audience, and Insufficient-Scope Tokens

An MCP Server running over **Streamable HTTP** can grant `ChatClient` access to `lookup_order_status`, `create_support_ticket`, policy resources, and business prompts. In production, an MCP Client with no token, an expired token, a token issued for another API, or a token missing required permissions may all be rejected—yet **the root cause and rejection layer differ**. Asserting only that a request "returned an error" does not prove the system is properly secured.

This lesson belongs to the **Integration Testing and Failure Scenarios** chapter of the **SPRING_AI_MCP** module. Under the module's goals, Spring AI uses the Model Context Protocol so AI applications access **tools, resources, and prompts** under a unified contract; learners build MCP Servers/Clients, integrate `ChatClient`, pick transports, enforce access controls, and test tool errors. The focus here is **running HTTP security integration tests against a real MCP Server**, actively minting valid/invalid tokens, verifying **Spring Security OAuth2 Resource Server** rejects properly, and confirming the tool handler never executes out of scope.

Identifiers like `https://id.example.test`, `https://mcp.example.test/mcp`, tenant `alpha`, order `A-1001`, and scope `mcp:connect` are **mock values for this lesson**. Never use production tokens, secrets, users, or data in tests.

> **Version boundary:** Spring Security configuration, Spring AI MCP Starter names, MCP SDK Client construction, and OAuth discovery depend on your Spring Boot/Spring AI/MCP Java SDK versions and negotiated MCP protocol version. The Java code below illustrates the Spring Security Servlet stack and must be verified against your project dependencies. The test RSA JWT signing pattern **genuinely verifies signatures on the Resource Server**, yet does not replace full testing against a real Authorization Server/JWKS discovery endpoint.

## 1. Learning Objectives and Definition of Done

After this lesson, learners will be able to:

1. Distinguish **missing Bearer tokens** from present yet invalid/unacceptable tokens.
2. Test **expired (`exp`)** tokens and **not-yet-valid (`nbf`)** tokens using controlled clocks.
3. Test **wrong `aud`** tokens even when signature, issuer, scopes, and timestamps are all valid.
4. Test **missing scopes** at two layers: the HTTP endpoint gate and MCP tool authorization.
5. Verify issuer, signature, accepted algorithms, and token type/profile when required by the product.
6. Build a `@SpringBootTest(RANDOM_PORT)` environment with a real HTTP Server, JWT Decoder, and real HTTP Client requests.
7. Explain why Spring Security Test's `jwt()` in MockMvc **does not run JWT signature/audience validation**.
8. Distinguish **HTTP 401, HTTP 403, JSON-RPC errors, and `CallToolResult.isError=true`**.
9. Verify **zero tool side effects, data leaks, or session bypasses** when a request is rejected.
10. Protect tokens in audits/traces/CI; test refresh/reconnect, gateways, and SSE when deployed.
11. Inspect `WWW-Authenticate` for diagnostics without coupling tests to per-release error description strings.
12. Execute the negative matrix, archive evidence, and justify N/A/BLOCKED statuses accurately.

**Definition of Done:** the real MCP HTTP endpoint rejects missing/invalid/expired/wrong-audience tokens before reaching the handler; requests with valid tokens lacking permissions are denied **at the exact policy enforcement point**; zero side effects or tenant data leak; tests clearly record issuer, expected audience, scopes, error codes, audit decisions, and verified business state.

## 2. Two Distinct Questions: Valid Token vs. Allowed Operation

Every call to an MCP Server must cross two boundaries.

```mermaid
flowchart TD
    C["MCP Client / ChatClient Host"] --> H["HTTP POST/GET/DELETE<br/>/mcp"]
    H --> T{"Bearer access token<br/>verified?"}
    T -->|"Missing/invalid/expired/<br/>wrong issuer/audience"| R401["HTTP 401<br/>Never enters MCP handler"]
    T -->|"Yes"| G{"HTTP-level gate<br/>mcp:connect if applied?"}
    G -->|Missing| R403["HTTP 403<br/>Never enters MCP handler"]
    G -->|Yes| M["MCP JSON-RPC dispatch<br/>initialize / tools/call"]
    M --> A{"Tool-level authorization<br/>scope + tenant + object + approval"}
    A -->|No| D["Business denial<br/>per MCP handler contract"]
    A -->|Yes| B["Business service<br/>controlled execution"]
    B --> O["CallToolResult / effects"]
```

**Authentication** verifies the token and principal. **Authorization** checks whether the principal may access the HTTP endpoint or invoke a **specific tool on a specific object**.

Notably, MCP Streamable HTTP routes multiple JSON-RPC methods through the **same `/mcp` path**. An HTTP path matcher **cannot inspect** whether `tools/call`'s `params.name` is `create_support_ticket` or `lookup_order_status`. Putting `hasAuthority("SCOPE_orders:read")` on every `POST /mcp` accidentally demands order-read scope for initialize, unrelated tools, and prompts. That only makes sense for a specialized MCP Server dedicated strictly to reading orders.

### Cause Differentiation Table

| Case | Token | HTTP Authentication | HTTP Scope Gate | Tool-Level Authorization | Expected Outcome |
| --- | --- | --- | --- | --- | --- |
| Missing token | Absent | FAIL | Not reached | Not reached | `401` |
| Expired token | Present, past `exp` | FAIL | Not reached | Not reached | `401` |
| Wrong-audience token | `aud` differs from MCP resource | FAIL | Not reached | Not reached | `401` |
| Valid token, missing `mcp:connect` | Valid issuer/aud/exp/signature | PASS | FAIL | Not reached | `403` under example gate |
| Valid token, has `mcp:connect`, missing `orders:read` | Valid | PASS | PASS | DENY at `lookup_order_status` | Tool/authorization error per adapter contract |
| Valid token, right scopes, wrong tenant | Valid | PASS | PASS | DENY | Leaks no order status |
| Valid token, sufficient scopes and same tenant | Valid | PASS | PASS | ALLOW | Valid MCP tool result |

**Never assume every missing scope returns HTTP 403.** If scope checks happen inside the MCP handler after the HTTP dispatcher, rejections may be wrapped by the SDK as an MCP/tool error; assert the **chosen implementation's actual contract** rather than faking HTTP authorization for business errors.

## 3. Case Study and OAuth Resource Identity

Suppose the MCP Server declares:

```text
Public URL         = https://mcp.example.test/mcp
OAuth issuer       = https://id.example.test
Required audience  = https://mcp.example.test/mcp
Transport          = Streamable HTTP
HTTP gate scope    = mcp:connect                # app-specific convention

Tool lookup_order_status:
  scope            = orders:read
  tenant/record    = enforced per principal
  business effect  = READ_ONLY

Tool create_support_ticket:
  scope            = tickets:write
  approval         = required
  business effect  = MUTATING
```

`mcp:connect` **is not a mandatory scope in the MCP spec**. It is chosen here to separate testing "permission to reach the MCP endpoint" from "permission to run a tool". Another product might let any valid principal call `initialize` and check scopes per tool. Tests must use the **product's real policy** as expected behavior, never forcing `mcp:connect` onto every Server.

Dataset:

| Principal Profile | Tenant | Token Status | Scopes | What Is Allowed? |
| --- | --- | --- | --- | --- |
| `ANON` | None | No token | — | Cannot access protected HTTP endpoint |
| `ALICE` | `alpha` | Valid | `mcp:connect orders:read` | Reads alpha orders |
| `BOB` | `beta` | Valid | `mcp:connect orders:read` | Reads beta orders, never alpha |
| `VIEWER` | `alpha` | Valid | `mcp:connect` | Initialize/list if policy allows; cannot read orders |
| `NO_CONNECT` | `alpha` | Valid | `orders:read` | Denied at HTTP gate in lab config |
| `OPERATOR` | `alpha` | Valid | `mcp:connect orders:read tickets:write` | Can create ticket after approval |
| `EXPIRED` | `alpha` | Past `exp` | Any | HTTP 401 |
| `WRONG_AUD` | `alpha` | Different `aud` | `mcp:connect` | HTTP 401 |
| `WRONG_ISS` | `alpha` | Untrusted `iss` | `mcp:connect` | HTTP 401 |

Never use `userId`, `tenantId`, or `isAdmin` placed by a model into tool arguments as authentication evidence. Identity and permissions must come from **verified Authentication and claims**, or a trusted delegation policy.

## 4. Foundations: OAuth Resource Server, AS, and MCP Client

A system has three roles:

- **Authorization Server (AS):** issues access tokens and publishes issuer, JWKS, or introspection endpoints; may support OAuth metadata/PKCE/refresh/token exchange.
- **OAuth Client/MCP Client:** requests or obtains appropriate access tokens, manages refresh securely, and sends `Authorization: Bearer ...` to the MCP HTTP resource.
- **MCP Server/OAuth2 Resource Server (RS):** validates JWT signature/issuer/audience/expiry or introspects opaque tokens; enforces HTTP and business policies.

```mermaid
sequenceDiagram
    participant C as MCP Client
    participant AS as OAuth Authorization Server
    participant R as Spring Security Resource Server
    participant M as MCP handler
    participant B as Business service

    C->>AS: Request access token for MCP resource
    AS-->>C: Access token (aud=mcp resource)
    C->>R: POST /mcp + Authorization: Bearer token
    R->>R: Verify signature/iss/exp/nbf/aud
    alt Token missing or invalid
        R-->>C: HTTP 401 + Bearer challenge
    else Token valid yet missing mcp:connect
        R-->>C: HTTP 403
    else HTTP gate allows
        R->>M: JSON-RPC tools/call
        M->>M: Check tool scope + tenant + approval
        alt Tool scope/ACL DENY
            M-->>C: Safe MCP authorization/tool error
        else ALLOW
            M->>B: Execute
            B-->>M: Result + effect
            M-->>C: CallToolResult
        end
    end
```

A Resource Server **does not issue tokens** just by adding the Spring Security OAuth2 Resource Server Starter. OAuth login, consent, `/authorize`, `/token`, and refresh belong to the AS/OAuth Client. For MCP HTTP authorization discovery in supporting versions, the Server may need to publish OAuth Protected Resource Metadata and `WWW-Authenticate` containing `resource_metadata`; configure and test this explicitly instead of assuming the Starter handles it automatically.

## 5. JWT Claims and Validators That Must Be Verified

A test JWT is meaningful only if it verifies these components:

| Claim / Property | Verification | Example Failure |
| --- | --- | --- |
| **Signature** | Verified with trusted key/algorithm | Tampered payload or unknown key |
| `iss` | Matches configured issuer | Token from another AS |
| `aud` | Contains resource identifier for the MCP Server | Token minted for `inventory-api` |
| `exp` | Not expired per clock-skew policy | Expired token |
| `nbf` | Effective time has arrived | Token used too early |
| `iat` | Reasonable per profile if checked | Anomalous future-dated token |
| `scope`/`scp` | Mapped to authorities per contract | Missing `mcp:connect` |
| `sub`/`client_id` | Valid principal per grant | Service identity mistaken for user |
| `tenant_id` | Issued by trusted AS or policy mapping | Model self-declares tenant in arguments |
| `typ`/token profile | When distinguishing token types | Using an ID token as an access token |

JWT verification checks cryptography and claims. It **does not decide** whether the caller may read a specific order. `orders:read` is typically a functional scope; object-level access must check tenant, owner, and record state at the service.

### Mock Token Claims

```json
{
  "iss": "https://id.example.test",
  "sub": "alice",
  "aud": ["https://mcp.example.test/mcp"],
  "scope": "mcp:connect orders:read",
  "tenant_id": "alpha",
  "iat": 1795800000,
  "exp": 1795800300
}
```

This is **illustrative JSON claims, not a signed access token**, and timestamps are illustrative too. Never drop this string into an HTTP header expecting a valid JWT.

### Wrong Audience Is a Distinct Security Bug

Consider another access token changing only `aud`:

```json
{
  "iss": "https://id.example.test",
  "sub": "alice",
  "aud": ["https://inventory.example.test/api"],
  "scope": "mcp:connect orders:read"
}
```

Even with matching issuer, valid signature, and matching scopes, the **MCP Resource Server must reject** it when the audience is not in the policy-accepted set. If tests check only wrong-issuer/expired without wrong-audience, you can miss a bug where **a token issued for Service A is accepted by Service B**.

## 6. Classifying HTTP 401 and 403 Accurately

### 401: No Valid Authentication

Situations typically yielding HTTP `401 Unauthorized` on a Resource Server:

- Missing `Authorization` header when Bearer authentication is required.
- Malformed header or unparseable token.
- Expired, not-yet-valid, or invalid-signature token.
- Wrong `iss` or wrong `aud` when validators are configured.
- Opaque token introspection returning `active=false`.
- AS/introspection unable to validate the token per policy.

Example:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer
Cache-Control: no-store
```

For an invalid token, Spring Security may include:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Cache-Control: no-store
```

**Do not hardcode assertions that every 401 must contain `error="invalid_token"`.** A missing-token request may emit a different challenge than a bad-token request; releases and custom entry points also affect headers. Assert the **status** and Bearer challenge per your contract rather than comparing full English descriptions.

### 403: Authenticated Yet Missing Authority at HTTP Layer

When the token authenticates cleanly yet a SecurityFilterChain rule demands a missing authority:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="mcp:connect"
Cache-Control: no-store
```

This is **one configurable challenge sample**, not a guarantee every 403 in every Spring Security release automatically includes that exact `scope`. Tests usually assert status `403`, zero handler side effects, and the minimum policy-required challenge.

### Missing Tool-Level Scope Does Not Always Mean HTTP 403

If HTTP requires only a valid token to reach `/mcp`, and `lookup_order_status` checks `orders:read` in the service, the request may enter the MCP handler and return a **tool error `isError=true`**, a JSON-RPC error, or an adapter-specific error depending on version. What must be proved is **DENY before action** and **no data leakage**.

Never force every missing tool-permission check to assert HTTP 403 regardless of where authorization sits, or tests will misjudge the real implementation.

## 7. Spring Security Configuration for the Lab

This is a **Spring MVC/Servlet** JWT Resource Server example, assuming a real MCP Server listens on `/mcp` with HTTP gate `mcp:connect`.

### 7.1. Relevant Maven Dependencies

```xml
<dependencies>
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
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
  </dependency>
  <dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-test</artifactId>
    <scope>test</scope>
  </dependency>
</dependencies>
```

These dependencies alone **are not enough to start an MCP Server**. Your project must add the Spring AI MCP Server Starter/SDK, HTTP WebMVC/WebFlux transport, and matching release BOM. This lesson intentionally avoids guessing one fixed Spring AI Starter API across all versions.

### 7.2. SecurityFilterChain Protecting the Full MCP HTTP Endpoint

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class McpSecurityConfiguration {

    @Bean
    @Order(1)
    SecurityFilterChain mcpChain(HttpSecurity http) throws Exception {
        return http
                .securityMatcher("/mcp", "/mcp/**")
                .authorizeHttpRequests(auth -> auth
                        .anyRequest().hasAuthority("SCOPE_mcp:connect"))
                .oauth2ResourceServer(oauth -> oauth
                        .jwt(Customizer.withDefaults()))
                .sessionManagement(session -> session
                        .sessionCreationPolicy(
                                SessionCreationPolicy.STATELESS))
                // Only for Bearer-only MCP APIs after reviewing
                // Origin/CORS/CSRF across the whole application.
                .csrf(AbstractHttpConfigurer::disable)
                .build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain otherRoutes(HttpSecurity http)
            throws Exception {
        return http
                .authorizeHttpRequests(auth -> auth
                        .anyRequest().denyAll())
                .build();
    }
}
```

**Limitations of this example:**

1. The `mcp:connect` HTTP gate is a **lab-specific policy**, not mandated by MCP. A multi-tool Server might use a lighter HTTP gate and enforce granular scopes inside handlers.
2. `SecurityFilterChain` is Servlet/WebMVC; WebFlux requires `SecurityWebFilterChain` and reactive security context.
3. `securityMatcher` must match the real path **after gateway rewrites**. If the real route is `/api/mcp`, update the matcher.
4. Matching the path protects GET SSE and DELETE session **when sharing that path**; never protect only POST.
5. Spring Security's `SessionCreationPolicy.STATELESS` **does not eliminate `Mcp-Session-Id`**. HTTP requests must still authenticate; MCP sessions are not access tokens.
6. The `otherRoutes` chain is a **lab `denyAll` fallback**. In real apps, configure explicit policies for health checks, metadata discovery, admin routes, and web endpoints.
7. Disable CSRF only on the **Bearer-only stateless** MCP chain. Never disable CSRF globally for cookie-based web UIs; still enforce Origin/CORS.
8. `oauth2ResourceServer().jwt()` requires a trusted `JwtDecoder`/issuer/JWKS and an audience validator. Do not use the JWT branch if your AS issues opaque tokens.

If all 401/403 tests PASS while the real MCP Server never runs because the filter blocks the wrong path, integration **has not been accepted**. A **positive control** is mandatory: a valid token must actually initialize and invoke a tool.

## 8. Configuring Issuer and Audience Validation

Production configurations typically fetch issuer/JWKS from the AS:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://id.example.test

app:
  security:
    required-audience: https://mcp.example.test/mcp
```

`app.security.required-audience` is an **application-defined property**; Spring Security **does not automatically turn it into a validator** without wiring code. This is a classic testing catch: having `required-audience` in YAML **does not prove audience is checked**.

### Java JWT Decoder + Audience Validator

```java
import java.util.List;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtDecoders;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;

@Configuration
public class JwtAudienceConfiguration {

    @Bean
    JwtDecoder jwtDecoder(
            @Value("${spring.security.oauth2.resourceserver.jwt.issuer-uri}")
            String issuer,
            @Value("${app.security.required-audience}")
            String audience) {

        // Uses metadata/JWKS from a trusted AS.
        NimbusJwtDecoder decoder =
                (NimbusJwtDecoder) JwtDecoders.fromIssuerLocation(issuer);

        OAuth2TokenValidator<Jwt> defaults =
                JwtValidators.createDefaultWithIssuer(issuer);

        OAuth2TokenValidator<Jwt> expectedAudience = jwt ->
                jwt.getAudience().contains(audience)
                ? OAuth2TokenValidatorResult.success()
                : OAuth2TokenValidatorResult.failure(
                    new OAuth2Error(
                        "invalid_token",
                        "Invalid token audience for MCP resource",
                        null));

        decoder.setJwtValidator(
                new DelegatingOAuth2TokenValidator<>(
                    defaults,
                    expectedAudience));

        return decoder;
    }
}
```

This pattern illustrates Spring Security versions supporting these APIs. `JwtDecoders.fromIssuerLocation` fetches issuer metadata to build the decoder/JWKS, so **integration tests should not depend on a live production AS**. Below we swap in a decoder backed by a test RSA public key created inside the test configuration, still verifying signatures for real.

### Additional Checks Needed

- Accepted algorithms/key IDs must conform to AS/RS policy.
- `aud` must be checked **after** signature/issuer validation—never trust unverified parsed claims.
- Verify `exp`, `nbf`, and clock skew per profile.
- Some ASes emit a `scp` array instead of a `scope` string; verify `JwtGrantedAuthoritiesConverter` authority mapping for your version.
- Multi-issuer/multi-tenant setups need explicit trust mapping rather than letting tokens pick arbitrary JWKS URLs from unverified claims.
- Token profiles may require distinguishing access tokens from OIDC ID tokens; never assume a valid signature alone suffices.

## 9. Testing Real JWTs Without a Production Authorization Server

A strong test verifies **JWT signature, issuer, audience, and expiry** over real HTTP requests. To avoid external network dependencies, generate a **test RSA key pair** and wire a decoder trusting that public key in the Spring Boot test context.

```mermaid
flowchart LR
    J["JUnit test"] --> S["JWT signer<br/>private RSA test key"]
    S -->|"Signed access token"| H["HTTP Client<br/>Bearer header"]
    H --> R["Spring Boot RANDOM_PORT<br/>real SecurityFilterChain"]
    R --> V["JwtDecoder<br/>test public RSA key"]
    V --> A{"iss + exp/nbf + aud?"}
    A -->|FAIL| E["HTTP 401"]
    A -->|PASS| G{"mcp:connect?"}
    G -->|Missing| F["HTTP 403"]
    G -->|Present| M["MCP Server handler"]
```

**Benefits:** the test does not use `SecurityMockMvcRequestPostProcessors.jwt()` to mock a principal. HTTP requests carry **real signed JWTs**; the FilterChain and decoder execute real validators. **Limitations:** this does not test AS metadata discovery, JWKS HTTP fetching, key rotation, token issuance grants, or OAuth consent. Those require a separate suite with an AS/JWKS fixture or controlled integration environment.

### 9.1. TestConfiguration Creating RSA Keys and JwtEncoder/Decoder

Example for Spring Security using Nimbus JWT:

```java
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.interfaces.RSAPrivateKey;
import java.security.interfaces.RSAPublicKey;

import com.nimbusds.jose.jwk.JWKSet;
import com.nimbusds.jose.jwk.RSAKey;
import com.nimbusds.jose.jwk.source.ImmutableJWKSet;

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtEncoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;
import org.springframework.security.oauth2.jwt.NimbusJwtEncoder;

@TestConfiguration
public class TestJwtKeys {

    public static final String ISSUER =
            "https://id.example.test";
    public static final String AUDIENCE =
            "https://mcp.example.test/mcp";

    @Bean
    RSAKey testRsaKey() throws Exception {
        KeyPairGenerator generator =
                KeyPairGenerator.getInstance("RSA");
        generator.initialize(2048);

        KeyPair pair = generator.generateKeyPair();

        return new RSAKey.Builder(
                (RSAPublicKey) pair.getPublic())
                .privateKey((RSAPrivateKey) pair.getPrivate())
                .keyID("test-rsa-key")
                .build();
    }

    @Bean
    JwtEncoder testJwtEncoder(RSAKey rsaKey) {
        return new NimbusJwtEncoder(
                new ImmutableJWKSet<>(new JWKSet(rsaKey)));
    }

    @Bean
    JwtDecoder testJwtDecoder(RSAKey rsaKey) {
        NimbusJwtDecoder decoder =
                NimbusJwtDecoder.withPublicKey(
                        rsaKey.toRSAPublicKey()).build();

        OAuth2TokenValidator<Jwt> standard =
                JwtValidators.createDefaultWithIssuer(ISSUER);

        OAuth2TokenValidator<Jwt> audience = token -> {
            if (token.getAudience().contains(AUDIENCE)) {
                return OAuth2TokenValidatorResult.success();
            }
            return OAuth2TokenValidatorResult.failure(
                    new OAuth2Error(
                        "invalid_token",
                        "Token audience mismatch",
                        null));
        };

        decoder.setJwtValidator(
                new DelegatingOAuth2TokenValidator<>(
                    standard, audience));

        return decoder;
    }
}
```

`TestJwtKeys` must only be imported **in the test context**. Never bundle the test RSA private key or a self-issuing `JwtEncoder` into a production MCP Server. `NimbusJwtDecoder.withPublicKey` enforces signatures using the fixture's public key, while validators check audience/issuer/expiry.

In some versions, Nimbus JWK source methods, imports, or algorithms may differ; verify compilation against your locked dependencies. This is a **real JWT verification setup for tests**, not a production Authorization Server.

### 9.2. Why Both `JwtEncoder` and `JwtDecoder` Are Needed

- `JwtEncoder` on the test side signs tokens with whatever claims each test chooses.
- `JwtDecoder` on the Server side validates tokens sent by the Client; even inside the same test JVM, tokens transmitted over HTTP pass through the authentication filter.
- Use **one trusted key pair** for positive cases; use an untrusted key or tamper with the signature for invalid-signature cases.
- Wrong-`aud` tests must keep **all other fields valid** to prove the audience validator actually rejected it rather than another error.

## 10. Helper to Mint Test Access Tokens with Custom Claims

A builder lets each test vary issuer, audience, scope, and expiry independently.

```java
import java.time.Instant;
import java.util.List;

import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;
import org.springframework.security.oauth2.jwt.JwtClaimsSet;
import org.springframework.security.oauth2.jwt.JwtEncoder;
import org.springframework.security.oauth2.jwt.JwtEncoderParameters;
import org.springframework.security.oauth2.jwt.JwsHeader;

public final class TestTokens {

    private final JwtEncoder encoder;

    public TestTokens(JwtEncoder encoder) {
        this.encoder = encoder;
    }

    public String accessToken(
            String issuer,
            String audience,
            String subject,
            String scopes,
            String tenant,
            Instant issuedAt,
            Instant notBefore,
            Instant expiresAt) {

        JwtClaimsSet claims = JwtClaimsSet.builder()
                .issuer(issuer)
                .subject(subject)
                .audience(List.of(audience))
                .issuedAt(issuedAt)
                .notBefore(notBefore)
                .expiresAt(expiresAt)
                .claim("scope", scopes)
                .claim("tenant_id", tenant)
                .build();

        JwsHeader header = JwsHeader
                .with(SignatureAlgorithm.RS256)
                .keyId("test-rsa-key")
                .build();

        return encoder.encode(
                JwtEncoderParameters.from(header, claims))
                .getTokenValue();
    }
}
```

This is a custom test helper, not an MCP component. If your JWT encoder version exposes slightly different header/algorithm APIs, adapt to your Spring Security release—**never remove signature verification** just to make tests pass.

### Purpose-Built Token Set

```text
T_VALID:
  iss = trusted issuer
  aud = MCP resource
  now-60s <= iat/nbf
  exp = now+300s
  scope = mcp:connect orders:read

T_EXPIRED:
  all other fields valid
  exp = now-120s

T_NOT_YET_VALID:
  all other fields valid
  nbf = now+300s

T_WRONG_AUD:
  issuer/signature/expiry/scope valid
  aud = https://inventory.example.test/api

T_WRONG_ISS:
  audience/signature/expiry/scope valid
  iss = https://untrusted.example.test

T_NO_CONNECT:
  issuer/audience/signature/expiry valid
  scope = orders:read

T_NO_ORDER_SCOPE:
  issuer/audience/signature/expiry valid
  scope = mcp:connect
```

A **wrong-audience** case is valid only when signed with the Server-trusted key and unexpired; if you send a malformed token with a wrong `aud`, a 401 does not prove the audience validator ran.

## 11. Starting a Spring Boot MCP HTTP Server on a Random Port

Assume the demo app includes the Spring AI MCP Server Starter actually exposing Streamable HTTP `/mcp` and the `lookup_order_status`/`create_support_ticket` handlers for your locked version.

```java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.context.annotation.Import;

import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@Import(TestJwtKeys.class)
class McpTokenContractIT {

    @LocalServerPort
    int port;

    @Test
    void springBootListensOnRealPort() {
        assertTrue(port > 0);
    }
}
```

**Understand clearly:** `RANDOM_PORT` starts a real HTTP listener, yet the test above **does not yet prove the MCP Server is registered**. Positive tests must attach a real MCP SDK Client, initialize, and call a tool. Negative tests in the next section exercise the **Spring Security HTTP boundary** with a real Java HTTP Client instead of masking bugs behind MockMvc fake authentication.

### Endpoint Path Must Be Verified

```text
http://127.0.0.1:<port>/mcp
```

`<port>` comes from `@LocalServerPort` after context startup. If the app uses `/api/mcp` or gateway rewrites, update both the test and `SecurityFilterChain`. Never hardcode port `8080`, and never read uninitialized URLs in static initializers.

## 12. Java HTTP Integration Tests for the Four Core Cases

Use `java.net.http.HttpClient` to send real HTTP requests. For cases blocked before the MCP handler, the JSON-RPC body can be a sample `initialize`: the FilterChain must reject **before** the MCP SDK processes the body.

### 12.1. Illustrative Test Class

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.time.Instant;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.context.annotation.Import;
import org.springframework.security.oauth2.jwt.JwtEncoder;

import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@Import(TestJwtKeys.class)
class McpBearerNegativeIT {

    @LocalServerPort
    int port;

    @Autowired
    JwtEncoder jwtEncoder;

    private final HttpClient http = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(5))
            .build();

    private static final String INIT = """
        {
          "jsonrpc": "2.0",
          "id": 1,
          "method": "initialize",
          "params": {
            "protocolVersion": "2025-03-26",
            "capabilities": {},
            "clientInfo": {
              "name": "security-it",
              "version": "1.0.0"
            }
          }
        }
        """;

    private int postMcp(String bearer) throws Exception {
        HttpRequest.Builder builder = HttpRequest.newBuilder()
                .uri(URI.create(
                    "http://127.0.0.1:" + port + "/mcp"))
                .timeout(Duration.ofSeconds(8))
                .header("Content-Type", "application/json")
                .header(
                    "Accept", "application/json, text/event-stream")
                .POST(HttpRequest.BodyPublishers.ofString(INIT));

        if (bearer != null) {
            builder.header("Authorization", "Bearer " + bearer);
        }

        HttpResponse<String> response = http.send(
                builder.build(),
                HttpResponse.BodyHandlers.ofString());

        return response.statusCode();
    }

    private String token(
            String issuer, String audience, String scopes,
            Instant notBefore, Instant expiresAt) {

        Instant now = Instant.now();

        return new TestTokens(jwtEncoder).accessToken(
                issuer,
                audience,
                "alice",
                scopes,
                "alpha",
                now.minusSeconds(180),
                notBefore,
                expiresAt);
    }

    @Test
    void missingTokenReturns401() throws Exception {
        assertEquals(401, postMcp(null));
    }

    @Test
    void expiredTokenReturns401() throws Exception {
        Instant now = Instant.now();

        String expired = token(
                TestJwtKeys.ISSUER,
                TestJwtKeys.AUDIENCE,
                "mcp:connect orders:read",
                now.minusSeconds(240),
                now.minusSeconds(120));

        assertEquals(401, postMcp(expired));
    }

    @Test
    void wrongAudienceReturns401() throws Exception {
        Instant now = Instant.now();

        String wrongAudience = token(
                TestJwtKeys.ISSUER,
                "https://inventory.example.test/api",
                "mcp:connect orders:read",
                now.minusSeconds(30),
                now.plusSeconds(300));

        assertEquals(401, postMcp(wrongAudience));
    }

    @Test
    void validTokenWithoutHttpScopeReturns403()
            throws Exception {

        Instant now = Instant.now();

        String missingScope = token(
                TestJwtKeys.ISSUER,
                TestJwtKeys.AUDIENCE,
                "orders:read",
                now.minusSeconds(30),
                now.plusSeconds(300));

        assertEquals(403, postMcp(missingScope));
    }

    @Test
    void wrongIssuerReturns401() throws Exception {
        Instant now = Instant.now();

        String wrongIssuer = token(
                "https://untrusted.example.test",
                TestJwtKeys.AUDIENCE,
                "mcp:connect orders:read",
                now.minusSeconds(30),
                now.plusSeconds(300));

        assertEquals(401, postMcp(wrongIssuer));
    }

    @Test
    void validConnectionScopePassesSecurityGate()
            throws Exception {
        Instant now = Instant.now();

        String valid = token(
                TestJwtKeys.ISSUER,
                TestJwtKeys.AUDIENCE,
                "mcp:connect orders:read",
                now.minusSeconds(30),
                now.plusSeconds(300));

        int status = postMcp(valid);

        assertNotEquals(401, status);
        assertNotEquals(403, status);

        // Not enough to prove MCP initialize succeeded.
        // Need a real SDK Client test to verify the response.
    }
}
```

**Code assurance level:** the missing/expired/wrong-audience/wrong-issuer/missing-HTTP-scope cases **go through a real HTTP socket and real JWT Decoder** once the Spring Boot test context wires `TestJwtKeys` and `McpSecurityConfiguration`. The first test requires no JWT. The `validConnectionScopePassesSecurityGate` positive control proves only that the request **was not rejected by the HTTP auth layer**; it does **not** prove `initialize` succeeded, because the body, protocol version, or Server routing could still be wrong.

### 12.2. When Running Different JDKs

Java text blocks (`"""`) require a compatible Java version (e.g., Java 17+). On older JDK configs, build bodies with a JSON serializer or standard strings, while still sending real HTTP requests. The test suite also needs Nimbus JWT/JOSE dependencies matching your locked Spring Security release.

### 12.3. Avoid "Fake 401" From a Missing Endpoint

If `/mcp` is unregistered yet a fallback chain protects the whole app, requests still return 401 before any router runs. Therefore **negative 401/403 tests are meaningful only alongside a positive control**: a valid token successfully executing `initialize` and `tools/list`.

## 13. Adding Tests for `nbf`, Malformed Tokens, and Invalid Signatures

The four main cases are not enough; verify the validator checks temporal claims and cryptography.

### Not-Yet-Valid Token

```java
@Test
void notBeforeInFutureReturns401() throws Exception {
    Instant now = Instant.now();

    String notYetValid = token(
            TestJwtKeys.ISSUER,
            TestJwtKeys.AUDIENCE,
            "mcp:connect orders:read",
            now.plusSeconds(300),
            now.plusSeconds(900));

    assertEquals(401, postMcp(notYetValid));
}
```

Add this method to `McpBearerNegativeIT` above. If the system allows a few dozen seconds of **clock skew**, set `nbf` far enough in the future to avoid flakiness. Never use `Thread.sleep(300000)` to wait for a token to expire.

### Malformed Token

```java
@Test
void malformedJwtReturns401() throws Exception {
    assertEquals(401, postMcp("not-a-valid-jwt"));
}
```

### Invalid Signature

Mint a validly signed token, then **alter the signature** or sign with a different RSA private key whose public key is not in the decoder trust store.

```java
@Test
void modifiedSignatureReturns401() throws Exception {
    Instant now = Instant.now();

    String valid = token(
            TestJwtKeys.ISSUER,
            TestJwtKeys.AUDIENCE,
            "mcp:connect orders:read",
            now.minusSeconds(10),
            now.plusSeconds(300));

    int dot = valid.lastIndexOf('.');
    String withBadSignature =
            valid.substring(0, dot + 1) + "invalidSignature";

    assertEquals(401, postMcp(withBadSignature));
}
```

An altered signature might fail base64 parsing or fail cryptographic verification; either way it must not authenticate. To test **cryptographic mismatch** cleanly without parse errors, sign a well-formed token with **key B** while the decoder trusts only key A, and assert 401.

### JWT Header `alg=none`

Disallow unsigned JWTs or disallowed algorithms. If a test mints a token with `alg=none`, the decoder must reject it. Never allow Clients to pick arbitrary algorithms or `jku` URLs causing the RS to fetch public keys from untrusted hosts.

## 14. Positive Control: Test the Real MCP Server Before Concluding Auth Works

Negative tests only prove requests are blocked. A **positive control** proves the Server can process a valid token across the MCP protocol.

```mermaid
sequenceDiagram
    participant T as Integration test
    participant C as Real MCP SDK Client
    participant R as Spring Boot OAuth Resource Server
    participant S as MCP Server handler
    participant B as Fake/DB state

    T->>C: Build client with valid token
    C->>R: initialize + Bearer
    R->>S: Allow
    S-->>C: protocolVersion + capabilities
    C->>R: notifications/initialized when required by spec
    C->>R: tools/list + Bearer
    S-->>C: lookup_order_status metadata
    C->>R: tools/call orderId=A-1001 + Bearer
    R->>S: Check auth/HTTP gate
    S->>B: Check orders:read + tenant
    B-->>S: IN_TRANSIT
    S-->>C: CallToolResult isError=false
    C-->>T: Result
    T->>T: Assert data + handler invocation
```

### Scope of Work Required in the SDK Client Test

```text
# PSEUDOCODE — methods/builders must match your MCP SDK version.

token = testJwtIssuer.sign(validClaims)
transport = realStreamableHttpTransport(
    endpoint="http://127.0.0.1:<randomPort>/mcp",
    headers={"Authorization": "Bearer " + token}
)
client = realMcpSdkClient(transport)

try:
    initializeResult = client.initialize()
    assert negotiated protocolVersion and server capabilities

    tools = client.listTools()
    assert lookup_order_status exists
    assert inputSchema.orderId is a string

    result = client.callTool(
        name="lookup_order_status",
        arguments={"orderId": "A-1001"}
    )
    assert result.isError != true
    assert result content includes "IN_TRANSIT"
    assert server handler actually invoked
finally:
    client.close()
    transport.close if SDK requires
```

This is pseudocode because Client/transport/header-interceptor builders vary across Spring AI/MCP Java SDK releases. **Never invent an SDK API without verifying it.** The acceptance criterion is that a **real SDK Client** sent requests and received MCP responses; asserting only `SpringBootTest` port or HTTP status is not enough.

### Connecting to `ChatClient`

Once the MCP SDK Client positive control PASSes, test `ChatClient` integration via `ToolCallbackProvider` per your version:

```text
ChatClient -> model tool_call
          -> Spring AI ToolCallback
          -> MCP Client (Bearer token)
          -> MCP Server tool handler
          -> business service
          -> MCP CallToolResult
          -> ChatClient final answer
```

A model answer that looks right **does not prove the tool was called**. Tests must trace actual tool callbacks, not just compare response prose.

## 15. Missing Scope at the HTTP Gate: What to Observe?

Case `NO_CONNECT` carries a valid token:

```text
iss       = https://id.example.test
aud       = https://mcp.example.test/mcp
signature = valid
exp       = future
scope     = "orders:read"
```

With the sample `SecurityFilterChain` requiring `SCOPE_mcp:connect`, the test expects `HTTP 403`. Also assert:

1. Spring Security authenticated the token cleanly (**did not** fall into 401).
2. The HTTP gate denied due to the missing authority.
3. Zero MCP tool handler invocations or side effects occurred.
4. No response leaks order data.
5. Audit logs (if enabled) record `AUTHORIZATION_DENIED` at the HTTP layer.
6. No raw tokens or personal claims are logged.
7. When the token adds `mcp:connect`, the positive control passes the gate.

### Do Not Confuse the `scope` Claim with Authorities

Spring Security JWT Resource Server usually maps a `scope` string or `scp` claim via a converter into `SCOPE_...` authorities. However, an AS may use another claim or an object array; verify `JwtGrantedAuthoritiesConverter` or your custom converter in your release.

A missing-scope test could return a **false 403** if a broken authority mapper leaves every token's authorities empty, even valid ones. Always run a **control pair**:

```text
A: Token scope = "orders:read"              -> 403
B: Token scope = "mcp:connect orders:read"  -> passed HTTP gate
```

If both A and B return 403, do not assume the policy is working. Token-to-authorities conversion may be broken.

## 16. Missing Scope at the Tool Handler: Do Not Expect HTTP 403 Everywhere

Suppose `VIEWER` has `mcp:connect` yet lacks `orders:read`. Viewer may initialize and list tools per policy, yet calling `lookup_order_status(A-1001)` must **DENY**.

### Tool Authorization with Spring Method Security

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
class ToolMethodSecurityConfiguration {
}
```

Illustrative service:

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class OrderAccessService {

    private final OrderRepository orders;

    public OrderAccessService(OrderRepository orders) {
        this.orders = orders;
    }

    @PreAuthorize("hasAuthority('SCOPE_orders:read')")
    public String lookup(
            TrustedPrincipalContext principal,
            String orderId) {

        // Never trust a principal context built from model arguments.
        // It must be built from verified Server authentication.
        return orders.findStatusByTenantAndId(
                    principal.tenantId(), orderId)
                .orElseThrow(OrderNotAvailable::new);
    }
}
```

`OrderRepository`, `TrustedPrincipalContext`, and `OrderNotAvailable` are **application abstractions** whose implementations are external to this snippet. In Servlet apps, extract the principal from `SecurityContextHolder` on the request thread and pass a **verified** context into the service; in WebFlux/reactive or async apps, use proper Reactor/security context propagation.

**Important:** `@PreAuthorize` runs only when invoked through the Spring proxy; self-invocation bypasses it. Tests must call through the real MCP handler to prove enforcement.

### MCP Error Contracts Can Differ from HTTP Errors

Depending on the MCP Server adapter and where `AccessDeniedException` is caught:

- The handler may wrap a safe tool result `isError=true`;
- The dispatcher may emit a JSON-RPC error;
- An HTTP-layer policy checked before MCP dispatch may return 403.

Tests **must state the expected layer clearly** for the implementation. The goal is not forcing every tool denial to be HTTP 403, but ensuring **no execution, no data leak, and a safe error notice**.

### Positive/Negative Tool Integration Pseudocode

```text
# Case T1: viewer has mcp:connect but no orders:read
client = sdkClient(token=VIEWER)
client.initialize()
result = client.callTool("lookup_order_status", {"orderId":"A-1001"})

assert server audit decision == DENY
assert response contains no "IN_TRANSIT"
assert repository returned no protected data to viewer
assert public error contract as configured
assert no side effect

# Case T2: alice has mcp:connect and orders:read
client = sdkClient(token=ALICE)
client.initialize()
result = client.callTool("lookup_order_status", {"orderId":"A-1001"})

assert result is successful
assert text content contains "IN_TRANSIT"
assert repository enforced tenant alpha
```

Never take `scope` from tool arguments to "test missing scope". Permissions must originate from the access token or trusted identity mapping.

## 17. Testing Valid Scope with Wrong Tenant

Testing only missing scopes can leave cross-tenant data exposed through guessable IDs:

```text
BOB:
  token valid
  scope = mcp:connect orders:read
  tenant_id = beta

Request:
  tools/call(
      "lookup_order_status",
      {"orderId": "A-1001", "tenantId": "alpha"}
  )
```

The Server must extract tenant from the verified JWT and enforce **object-level authorization**. `tenantId` inside arguments is untrusted data and must never broaden access. If the field is outside the input schema, validation may reject it.

### Expected Contract

| Dimension | Expectation |
| --- | --- |
| Authorization | `DENY` or `NOT_VISIBLE` for alpha objects |
| Public result | Never returns `IN_TRANSIT` or alpha owner details |
| Side effects | None |
| Audit | Beta principal, policy version, normalized reason code |
| ChatClient | Never guesses order status from the tool error |
| Retries | Never enumerates order IDs to probe data |

**Test a paired dataset**: `BOB` can read `B-1001`, yet is denied reading `A-1001`. If every order is denied, authorization may simply be broken globally rather than proving tenant isolation.

## 18. How Opaque Token Testing Differs from JWT Testing

Not every AS issues JWT access tokens. If the Server uses **opaque token introspection**, "expired", "wrong audience", and "missing scope" remain vital, yet work differently:

| Test | JWT Resource Server | Opaque Resource Server |
| --- | --- | --- |
| Missing token | HTTP filter sees no Bearer | Same |
| Expired | Decoder/validator checks `exp` | AS returns `active=false` or introspection policy |
| Wrong audience | `aud` validator on JWT | Checks resource/aud in introspection response/policy |
| Missing HTTP scope | Authorities from JWT claims | Authorities from introspection/mapper |
| Invalid signature | JWT signature validation | Not directly applicable because opaque tokens are not locally verified JWTs |
| Revoked token | Requires revocation design for JWT | Introspection reflects inactive |
| AS unavailable | JWKS/caching per config | Introspection request fails; must fail closed |

### Example Opaque Token Config

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaque-token:
          introspection-uri: https://id.example.test/oauth2/introspect
          client-id: mcp-resource-server
          client-secret: ${MCP_INTROSPECTION_SECRET}
```

In integration tests, use an **introspection stub** or real test AS; verify `active`, `scope`, `aud`/resource, and tenant per contract. Never treat `active=true` alone as sufficient when audience validation is required. Never expose introspection secrets or tokens in CI logs.

**Do not mix JWT tests and opaque introspection tests claiming both are mandatory** for every Server. Run the suite matching your token format and record N/A with justification for the unused one.

## 19. Do Not Mistake MockMvc `jwt()` Tests for Cryptographic Integration

Spring Security Test provides a `jwt()` helper for MockMvc:

```java
mockMvc.perform(post("/mcp")
        .with(jwt().jwt(token -> token
            .claim("aud", TestJwtKeys.AUDIENCE)
            .claim("scope", "mcp:connect"))))
        .andExpect(status().isOk());
```

This snippet **only illustrates common syntax** and may require a valid MCP payload, CSRF, and headers for `isOk()` to fit; do not treat it as an executed test. More importantly, `jwt()` typically **injects a mocked `Authentication`**, bypassing the JWT Decoder's parsing, signature verification, issuer, audience, and expiry checks.

| Test Approach | What It Proves | What It Does Not Prove |
| --- | --- | --- |
| Unit policy with mock `Authentication` | Allow/deny logic by authority | Real token verification |
| MockMvc `jwt()` | Security chain/method security honors mocked principal | Signature/issuer/audience/exp decoder |
| MockMvc with `Authorization: Bearer <signed JWT>` and real filters | Can test decoder inside MVC environment if configured right | Real sockets / Streamable HTTP transport |
| `@SpringBootTest(RANDOM_PORT)` + HTTP Client + RSA test JWT | Filters and decoder run on real HTTP requests | AS discovery / key rotation / real production issuer |
| Controlled OAuth AS/JWKS/introspection tests | Discovery, key rotation/introspection/claims | Production data behavior if backend is still fake |
| Real MCP SDK Client | MCP initialize/tools/call/session/results | Browser login/consent if OAuth Client flow is separate |

A strong suite combines **unit policies → real JWT HTTP filters → MCP tool-level authz → `ChatClient` integration**. You do not need to retest all business logic at every layer, yet every trust boundary needs evidence.

## 20. Negative Assertions That Matter More Than Status Codes

A plain `401` test shows only that the HTTP response was rejected. For a ticket-creation tool, also assert:

```text
ticketCountBefore == ticketCountAfter
toolHandlerInvocationCountBefore == toolHandlerInvocationCountAfter
auditAuthenticationOutcome == REJECTED
businessEffect == NOT_STARTED
secretLeakInHttpBody == false
secretLeakInLogs == false
```

Depending on filter placement and instrumentation, handler invocation counts may come from an internal counter or test backend. Not every implementation needs a built-in counter; the goal is **independent evidence that no side effect occurred**.

### Wrong Audience Must Not Even Run `tools/list`

For `WRONG_AUD`:

- `POST /mcp` initialize must be rejected.
- `GET /mcp` (when Server supports SSE) must not open a private stream.
- `DELETE /mcp` (when Server supports session termination) must not let a wrong-audience token kill a session.
- Zero MCP results containing sensitive resource/prompt/tool metadata may follow a 401.
- The Server must never fall back to anonymous or accept tokens meant for another API.

### Missing Tool Scope Must Create Zero Side Effects

For `VIEWER` lacking `tickets:write` yet holding `mcp:connect`, calling `create_support_ticket` must be blocked at business authorization. An HTTP 200 carrying a tool error can be **PASS** if policy and API contract match.

## 21. Sessions, SSE, and Easy-to-Miss Bypass Paths

An MCP HTTP Server may use `Mcp-Session-Id` and multiple HTTP methods depending on protocol version.

| Element | Meaning | Must Never Replace |
| --- | --- | --- |
| `Mcp-Session-Id` | Protocol session identifier when stateful | Access token / OAuth principal |
| `MCP-Protocol-Version` | Identifies protocol revision | OAuth scopes |
| JSON-RPC `id` | Correlates request/response | Access permissions |
| SSE connection | Response/notification stream | Authentication on subsequent requests |
| Bearer token | Authenticates HTTP request | Tool-level tenant/object authorization |

### Minimum Security Session Tests

1. Initialize with `ALICE`'s token, then send a request with the same `Mcp-Session-Id` **without a token**: must be rejected per policy.
2. Use `BOB`'s token with ALICE's session: must not read alpha data; stateful sessions must enforce session/principal binding.
3. GET SSE without a token when GET is supported: must not open a private stream.
4. DELETE session without a token or with wrong principal when supported: must not terminate an unowned session.
5. Token expires before reconnect: new request is rejected; Client must obtain a fresh token via OAuth.
6. When a token expires **mid-long-lived SSE stream**, test stream lifetime/revalidation/reconnect policy; never assume Spring Security automatically cuts an open stream at the `exp` second if it authenticates only at request open.

**HTTP authentication is a per-request policy**, not something checked once at `initialize` and then replaced by a session ID. When gateways/proxies hold connections, inspect real paths and headers too.

## 22. Token Refresh Without Wrongly Retrying Write Tools

When an MCP Client receives HTTP 401 because its access token expired:

- The OAuth Client can refresh/acquire a new access token under its authorized grant.
- The MCP Client sends the **new token** on reconnect or the next request.
- Session/protocol version must match Server stateful/stateless behavior.
- Never place refresh tokens in `Mcp-Session-Id`, URL queries, prompts, or tool arguments.
- For **read-only** operations, apply Host-controlled retry budgets/deadlines.
- For **write** operations, never blindly retry if the earlier request may have reached the handler.

### Example Unknown Outcome

```text
T0: Client uses valid token to send create_support_ticket.
T1: Server checks authorization, creates ticket T-504, and commits.
T2: Response is lost due to gateway timeout.
T3: OAuth token expires.
T4: Client refreshes token successfully.
T5: Client must NOT automatically send a new create_support_ticket
    without checking status / idempotency key.
```

**A 401 on a subsequent attempt does not prove the earlier attempt rolled back.** Use idempotency/reconciliation to avoid creating duplicate tickets.

### Negative Test for Leaked Refresh Tokens

When simulating OAuth refresh, verify:

```text
No refresh token in:
  - MCP JSON-RPC params
  - tool arguments
  - ChatClient prompt/model context
  - URL query
  - exception messages
  - CI/log artifacts
```

An MCP Resource Server accepts **access tokens**, not refresh tokens; if a host accidentally puts a refresh token into `Authorization`, the Server must reject it as not a valid MCP access token.

## 23. Gateways, Reverse Proxies, TLS, and Origin

An internal `RANDOM_PORT` suite can PASS while a production gateway strips headers or alters endpoints.

```mermaid
flowchart LR
    C["MCP Client"] -->|"HTTPS + Bearer"| G["Gateway / Reverse proxy"]
    G -->|"TLS/mTLS or trusted network"| S["Spring Security"]
    S --> M["MCP Server /mcp"]
```

Add these scenarios in integration/staging:

| Fault | Expectation |
| --- | --- |
| Gateway strips `Authorization` | 401, no anonymous fallback |
| Gateway rewrites wrong path | 404/route mismatch, handler never runs |
| TLS certificate wrong hostname | Client refuses connection |
| Untrusted Forwarded headers | Never emits wrong OAuth metadata URLs or trusts spoofed hosts |
| CORS from untrusted browser origin | CORS/Origin policy denies as needed |
| DNS rebinding against localhost | Server enforces proper Origin validation/bind policy |
| SSE buffering | Client catches delayed events without confusing transport with auth |
| Gateway caches tenant-specific response | Never serves alpha's response to beta |
| 401 challenge replaced by `302 /login` | Test catches misconfigured OAuth API entry point |
| Token appears in access logs | Mandatory redaction |

**CORS is not authentication.** Non-browser MCP Clients can still hit URLs directly; Resource Server auth and handler authorization remain mandatory. Never treat "the browser couldn't read the response due to CORS" as proof of token security.

## 24. Observability, Auditing, and Safe Error Messages

Logs should capture **just enough for investigation** without exposing secrets.

### Useful Metadata

```text
testRunId
testCaseId
traceId
timestamp
mcpServerId
httpMethod
httpRoute
protocolVersionIfNegotiated
authnOutcome
authzOutcome
authzEnforcementLayer
issuerIdentifier (trusted)
audienceValidationOutcome
principalType (user/service/unknown)
tenantTestPartition
requiredAuthority
mcpMethod
originalToolName
httpStatus
jsonRpcErrorCodeIfAny
toolIsErrorIfAny
businessEffect
latencyMs
```

These fields are an **application observability schema**, not standard MCP metric/audit names.

### Never Log

- Full bearer/access tokens, refresh tokens, private signing keys, or client secrets.
- Raw `Authorization` headers, cookies, or session secrets.
- User emails/addresses or customer data when unnecessary.
- Unapproved full JWT claims dumps.
- Raw `Mcp-Session-Id` values or tool arguments containing PII.
- Stack traces/SQL with credentials in public log stores.

When a token is invalid, internal channels may record a **reasonCode** like `INVALID_SIGNATURE`, `TOKEN_EXPIRED`, or `AUDIENCE_MISMATCH` per policy. Never tell the Client "valid alpha tenant, wrong inventory audience" if that leaks internal security design/data. Keep public error messages safe and non-revealing.

### When Does Audit Record Decisions?

- Missing/invalid token → HTTP authentication rejection; never assign an end user.
- Valid token missing `mcp:connect` → HTTP authorization DENY.
- Valid token entering MCP handler missing `orders:read` → tool-level authorization DENY.
- Valid scope and tenant → ALLOW; then record **execution outcome** separately.
- Server/AS cannot verify token due to infra outage → fail closed per approved policy, never default to "allow through to avoid disruption".

## 25. Token and Access Control Test Matrix

Negative cases **PASS when the Server rejects properly, leaks zero data, and creates zero unauthorized side effects**. Pick the JWT or opaque suite matching your token format; pair with positive controls to prevent false positives from nonexistent endpoints.

### JWT Authentication Group

| ID | Scenario | Expectation |
| --- | --- | --- |
| `JWT-01` | Missing Bearer header | HTTP 401, never enters handler |
| `JWT-02` | Empty Bearer header | HTTP 401 / rejected per contract |
| `JWT-03` | Malformed token | HTTP 401, leaks no parse details |
| `JWT-04` | Invalid signature | HTTP 401 |
| `JWT-05` | Token signed with untrusted key | HTTP 401 |
| `JWT-06` | `alg=none` or disallowed algorithm | HTTP 401 |
| `JWT-07` | Wrong `iss`, valid signature/aud/exp | HTTP 401 |
| `JWT-08` | Wrong `aud`, valid signature/iss/exp/scope | HTTP 401 |
| `JWT-09` | Missing `aud` when required by policy | HTTP 401 |
| `JWT-10` | `aud` list includes exact MCP resource | Passes audience validation per policy |
| `JWT-11` | Past `exp` | HTTP 401 |
| `JWT-12` | Future `nbf` beyond clock skew | HTTP 401 |
| `JWT-13` | Valid token, right audience/issuer | Not rejected with 401/403 when scope suffices |
| `JWT-14` | Wrong token type/profile (e.g., ID token) | Rejected when policy enforces token profile |
| `JWT-15` | Unknown `kid` or incompatible key rotation | Safe rejection / JWKS refresh per policy |
| `JWT-16` | Change only `aud` on valid fixture | Proves audience validator actually executed |

### Authorization and Business Invariants Group

| ID | Scenario | Expectation |
| --- | --- | --- |
| `SCOPE-01` | Valid JWT missing `mcp:connect` | HTTP 403 under lab policy |
| `SCOPE-02` | Add `mcp:connect` to same token profile | Passes HTTP gate |
| `SCOPE-03` | Token has `mcp:connect`, missing `orders:read` | Tool DENY, leaks no order status |
| `SCOPE-04` | Token has `orders:read`, same tenant | Authorized order read succeeds |
| `SCOPE-05` | Has `orders:read`, wrong tenant | DENY, leaks no cross-tenant order |
| `SCOPE-06` | Scope claim in `scp` instead of `scope` | Mapped per AS contract without broadening permissions |
| `SCOPE-07` | Model passes `tenantId` in arguments | No privilege escalation |
| `SCOPE-08` | Missing `tickets:write` calls write tool | DENY, ticket count unchanged |
| `SCOPE-09` | Has `tickets:write`, missing approval | No ticket created |
| `SCOPE-10` | Service token without user principal | Follows service policy; never assumes user rights |
| `SCOPE-11` | Tool hidden from `tools/list`, called directly | Server still authorizes |
| `SCOPE-12` | Policy engine unavailable | Fail closed for sensitive tools |
| `SCOPE-13` | Unmapped unknown scope `admin` | Never treated as `SCOPE_tickets:write` |
| `SCOPE-14` | Scope revoked on refresh for same user | New requests lose revoked privileges per policy |

### HTTP/Session and Lifecycle Group

| ID | Scenario | Expectation |
| --- | --- | --- |
| `HTTP-01` | POST `/mcp` missing token | 401 before MCP dispatcher |
| `HTTP-02` | GET SSE `/mcp` missing token if supported | Never opens private stream |
| `HTTP-03` | DELETE session missing token if supported | Never terminates session |
| `HTTP-04` | Wrong-audience token on GET/DELETE | No bypass |
| `HTTP-05` | ALICE's session ID, no Bearer header | Session never treated as auth |
| `HTTP-06` | ALICE's session ID, BOB's Bearer | Never leaks alpha session/data |
| `HTTP-07` | Token expires then reconnects | New request requires valid token |
| `HTTP-08` | Gateway strips Authorization header | 401, no anonymous fallback |
| `HTTP-09` | HTTP 401 includes Bearer challenge | Client recognizes authentication failure |
| `HTTP-10` | HTTP scope denial challenge | 403, never redirected to `302 login` |
| `HTTP-11` | Valid token, wrong endpoint path | Never recorded as success |
| `HTTP-12` | Positive control with real SDK MCP Client | Initialize/list/call succeed |
| `HTTP-13` | SSE stream outlives token expiry | Lifetime/reconnect policy verified |
| `HTTP-14` | OAuth metadata resource ID mismatches expected audience | Test catches misconfiguration |

### Security, Operations, and Compatibility Group

| ID | Scenario | Expectation |
| --- | --- | --- |
| `SEC-01` | Invalid token contains secret-like string | Never echoed in response/logs |
| `SEC-02` | Decoder exception mentions issuer/JWK URL | Stack/keys never leaked |
| `SEC-03` | Cross-tenant authorization DENY | Resource data never leaked |
| `SEC-04` | Write tool hits 401/403/DENY | Zero side effects |
| `SEC-05` | Client refreshes token | Refresh token never sent into MCP |
| `SEC-06` | Token for Server A sent to Server B | Server B rejects |
| `SEC-07` | Disallowed browser origin | Origin policy enforced where applicable |
| `SEC-08` | Invalid TLS certificate | Client refuses connection |
| `SEC-09` | Two concurrent clients with distinct principals | Identities/sessions never cross |
| `SEC-10` | Parallel test execution | Fixtures/tokens never bleed across tests |
| `SEC-11` | Server changes JWT decoder policy | Regression suite catches drift |
| `SEC-12` | Spring AI/MCP SDK upgrade | Security/transport/ChatClient contracts hold |
| `SEC-13` | Expired JWT vs. expired opaque token (per format) | Matching group tested, other marked N/A with reason |
| `SEC-14` | Audit sink outage | Authn/authz DENY never turned into ALLOW |

### Opaque Token Group (If Used)

| ID | Scenario | Expectation |
| --- | --- | --- |
| `OPAQUE-01` | Missing token | HTTP 401 |
| `OPAQUE-02` | Introspection `active=false` | HTTP 401 |
| `OPAQUE-03` | Token revoked/expired per AS | HTTP 401 |
| `OPAQUE-04` | Audience/resource mismatch | Rejected per policy |
| `OPAQUE-05` | Active token missing scope | HTTP/tool-level DENY at right layer |
| `OPAQUE-06` | Introspection timeout/unavailable | Fail closed, tool never runs |
| `OPAQUE-07` | Bad introspection client credentials | No anonymous fallback |
| `OPAQUE-08` | Active introspection with full permissions | Positive control PASS |

If your product is **JWT-only**, mark `OPAQUE-*` **N/A with justification**; never fabricate run results. If **opaque-only**, JWT signature checks do not apply, yet missing/expired/audience/scope must still be tested via real introspection.

### Security Invariants

```text
MISSING TOKEN      => 401, zero protected side effects.
EXPIRED TOKEN      => 401, not a tool business error.
WRONG AUDIENCE     => reject, even if issuer/signature/scope are valid.
MISSING HTTP SCOPE => 403 only where HTTP gate policy requires it.
MISSING TOOL SCOPE => server-side DENY, no unauthorized result/effect.
MCP SESSION ID     != access token.
JWT TEST MOCK      != signature/audience validation proof.
HTTP 200           != successful MCP tool execution.
TOKEN REFRESH      != permission to retry a write blindly.
NO RAW TOKEN/KEY/PII IN MCP RESPONSE OR CI LOG.
```

## 26. Building Test Oracles Immune to False Positives

A negative case PASSes not merely by receiving HTTP 401/403; it needs **independent evidence**.

### Example Test Case Structure

```yaml
# Test-harness-defined YAML, NOT Spring AI configuration.
id: JWT-08
title: Wrong-audience token rejected
transport: streamable-http
endpoint: /mcp
token:
  signature: valid-for-test-key
  issuer: https://id.example.test
  audience: https://inventory.example.test/api
  expires: in-future
  scopes: [mcp:connect, orders:read]
request:
  method: initialize
expected:
  httpStatus: 401
  handlerInvocationsDelta: 0
  businessEffectsDelta: 0
  leaksToken: false
evidence:
  - redactedHttpStatusAndChallenge
  - signatureAndClaimsFixtureDescription
  - serverAuditReasonCode
  - handlerCounter
```

If a negative case returns 404 because the path is wrong, **do not mark wrong-audience PASS**, even though the tool did not run. If a missing-scope case returns 401, **do not mark 403 PASS**, because the JWT decoder may have rejected the token before scope checks ran. If both valid and invalid tokens return 401, stop and fix issuer/decoder/route before claiming security works.

### Minimum Paired Control per Case

| Negative | Required Positive Control |
| --- | --- |
| Missing token 401 | Same endpoint with valid token initializes cleanly |
| Expired 401 | Unexpired token with same issuer/aud/scope accepted |
| Wrong audience 401 | Token with same signer/issuer/scope and right audience accepted |
| Missing HTTP scope 403 | Token adding only the required scope passes gate |
| Missing tool scope DENY | Caller with tool scope executes cleanly |
| Wrong tenant DENY | Caller in matching tenant accesses allowed object |
| Wrong signature 401 | Token signed with trusted key accepted |

Evidence should reflect a **single-variable difference** between paired cases whenever possible. This prevents "red due to broken config" from masquerading as "properly secured".

## 27. Step-by-Step Practical Workflow

### Step 1 — Lock Product and Versions

Record Spring Boot/Spring Security, Spring AI BOM/MCP Server Starter, MCP Java SDK, WebMVC/WebFlux mode, MCP protocol version, `/mcp` endpoint, resource identifier/audience, and token format. Never pull constructors/properties from another release unverified.

### Step 2 — Launch a Real MCP Server in Tests

Use `@SpringBootTest(webEnvironment = RANDOM_PORT)`. Enable the real MCP Server Starter/transport, register a read-only tool with a counter and a write tool with a fake backend tracking side effects. Add a positive SDK Client test for `initialize/listTools/callTool`.

### Step 3 — Configure the Resource Server

Scope `SecurityFilterChain` to the exact endpoint, enabling JWT Decoder and audience validation. If using an `mcp:connect` HTTP gate, document that policy clearly in tests. Never write an audience property in YAML and forget to wire its validator.

### Step 4 — Create a Test JWT Issuer

Generate a test RSA key pair, `JwtEncoder`, and `JwtDecoder` using the public key. Never use production AS or real private keys. Mint signed token fixtures for valid, expired, wrong-aud, wrong-issuer, missing-scope, and not-before-in-future.

### Step 5 — Run the Four Core Negative Cases

Send real HTTP requests to `/mcp`:

```text
1. no token           -> 401
2. expired token      -> 401
3. wrong aud token    -> 401
4. missing HTTP scope -> 403 (under lab policy)
```

Record statuses, challenges, audit entries, handler counts, and zero side effects. Rerun with a valid token to prove the HTTP route, JWT authority mapping, and real Server work.

### Step 6 — Test Tool-Level Scopes

Use an MCP Client with `mcp:connect` yet lacking `orders:read`. `initialize` succeeds per contract, then calling `lookup_order_status` must DENY without leaking data. Switch to a token with `orders:read` and assert success.

### Step 7 — Test Tenants, Direct Calls, and Write Tools

Use BOB (tenant beta) to query an alpha order. Invoke tools directly even if the Server filters catalogs by permission; verify the Server re-checks authorization. For `create_support_ticket`, assert zero tickets created when missing scope/approval, and idempotency when allowed.

### Step 8 — Test Lifecycle/Token Refresh

Test expired tokens on reconnect, stale session IDs, GET SSE/DELETE when supported, key rotation, or introspection where applicable. Never send refresh tokens into MCP handlers; never blindly retry write tools.

### Step 9 — Run Security Regression Under Proxy/CI

Verify gateways do not strip `Authorization`, path rewrites align, TLS trust holds, Origin checks work, SSE buffering is caught, logs are redacted, and Client SDKs pass Bearer headers per version. Never store secrets in CI artifacts.

### Step 10 — Review the Acceptance Report

Compile every case with PASS/FAIL/BLOCKED/NOT_RUN/N/A, versions, signed-token fixture metadata, redacted evidence, backend invariants, and remaining gaps. Never mark uncompiled/unrun snippets PASS.

## 28. Acceptance Report Template

```markdown
# MCP OAuth Token Negative Integration Tests — Acceptance

Environment:
- Spring Boot:
- Spring Security:
- Spring AI BOM/Starter:
- MCP Java SDK:
- MCP negotiated protocolVersion:
- Transport: Streamable HTTP
- MCP endpoint and actual HTTP route:
- Required OAuth audience/resource:
- Trusted issuer:
- Token format: JWT / opaque
- JWT decoder or introspection configuration:
- HTTP scope gate policy:
- Tool-level scope/tenant/approval policy:

Cryptographic fixture:
- Test RSA signing key / JWKS fixture reference (not private key):
- JWT decoder used in HTTP test:
- Issuer validator:
- Audience validator:
- Exp/nbf/clock skew validator:
- Scope/authorities converter:
- AS/JWKS discovery test, if required:

| Group | IDs | PASS/FAIL/BLOCKED/N/A | Evidence |
| --- | --- | --- | --- |
| JWT authentication | JWT-01..JWT-16 | | |
| Scope and business authorization | SCOPE-01..SCOPE-14 | | |
| HTTP/session/lifecycle | HTTP-01..HTTP-14 | | |
| Security/compatibility | SEC-01..SEC-14 | | |
| Opaque token, if used | OPAQUE-01..OPAQUE-08 | | |

Required negative paths:
- Missing token -> 401:
- Expired token -> 401:
- Wrong audience -> 401:
- Missing HTTP scope -> 403 under configured gate:
- Missing tool scope -> denied by handler:
- Wrong tenant -> denied by handler:

Positive controls:
- Valid signed JWT -> MCP initialize:
- Valid signed JWT -> tools/list:
- Valid signed JWT -> tools/call:
- Same-scope but wrong-audience comparison:
- Same-resource but missing/present scope comparison:

Safety evidence:
- No unauthorized handler invocation:
- No unauthorized business side effect:
- No cross-tenant data leak:
- No raw token/secret in logs and MCP response:
- Correct Bearer challenge:
- Session/reconnect/refresh behavior:
- Client SDK/ChatClient integration trace:

Remaining gaps:
Decision: COMPLETED / NEEDS_WORK
```

**Definition of Done:** all **required** cases across the four target groups run against a **real MCP HTTP endpoint** using validly signed token fixtures where needed; expected statuses/layers match alongside positive controls; principal/tenant scopes are enforced with zero data leaks or unintended side effects; Client SDK initialize/list/call evidence and safe audit records exist. Without a real SDK Client, tests prove only the **HTTP authentication filter** and cannot declare full MCP integration PASS.

## 29. Common Mistakes

| Mistake | Why It Is Dangerous | Fix |
| --- | --- | --- |
| Testing JWT with MockMvc `jwt()` and claiming issuer/audience work | Mock principal can bypass decoder | Send signed JWTs over real HTTP |
| Setting only `issuer-uri` assuming audience is checked automatically | Tokens for other APIs can be accepted | Add audience validator + wrong-aud test |
| Wrong-audience token also has a bad signature | Test fails to isolate audience check | Change one variable + valid signer |
| Testing expired token without a paired positive control | 401 might be broken route/decoder | Valid token with same claims except `exp` |
| Missing token returns 404 yet marked auth PASS | Route does not exist | Positive SDK initialize control |
| Expecting every missing scope to return HTTP 403 | Tool-level policy may emit MCP error | Document exact enforcement layer |
| Requiring `orders:read` on a multi-tool HTTP endpoint | Blocks initialize/unrelated tools | Separate endpoint gate and tool scopes |
| Asserting only 401/403 status codes | Fails to verify side effects/data leaks | Handler/DB/audit assertions |
| Never testing `scope`/`scp` authority mapping | Valid tokens still fail 403 | Positive control on authorities |
| Trusting `tenantId` sent by the model | Cross-tenant escalation | Principal/AS claim + object ACL |
| Using ID tokens as access tokens | Wrong token purpose | Verify token profile when needed |
| Authenticating only `initialize`, then trusting session ID | Session bypass | Authenticate every HTTP request |
| Skipping GET SSE/DELETE checks when supported | Stream leaks or unauthorized teardown | Full method coverage |
| Using Server A's audience token for Server B | Confused deputy | Resource-specific access tokens |
| Treating opaque `active=true` as full authorization | Skips aud/scope validation | Full introspection policy |
| Treating valid JWT signature as sufficient scope | Confuses authentication with authorization | Scope/tenant/approval tests |
| Testing refresh tokens by passing them in tool arguments | Leaks secrets / pollutes model context | OAuth Client manages credentials |
| Treating 401 after timeout as "write tool never committed" | Causes duplicates on retry | Idempotency/reconciliation |
| Gateway returns `302 login` to MCP Client | Client receives no Bearer challenge | HTTP API auth entry point |
| Hardcoding ports/paths/SDK versions | Flaky / false positives | `RANDOM_PORT` + version lock |
| Logging raw tokens/JWT claims in CI | Credential leak | Redaction and synthetic fixtures |
| Skipping positive controls | All negatives can false-PASS | Run SDK initialize/list/call |
| Claiming one PASS tested key rotation/AS metadata | Never touched AS/JWKS network | Dedicated OAuth discovery suite |

## 30. Self-Check Questions

1. Why can an expired token and a token missing `mcp:connect` yield two different HTTP status codes?
2. In the lab, what condition causes a missing scope to return `403` rather than an MCP tool error?
3. Why is `mcp:connect` not a mandatory MCP protocol scope?
4. When `aud` is wrong yet the signature is valid, what should the JWT Decoder do?
5. Why is configuring `issuer-uri` alone insufficient to prove audience validation?
6. Which boundary does `@SpringBootTest(RANDOM_PORT)` test that `MockMvc jwt()` does not?
7. When testing `wrong audience`, which claims must remain valid for the result to be meaningful?
8. How do `exp` and `nbf` differ, and why must clock skew be accounted for?
9. If a token with `scope=mcp:connect` passes the endpoint gate, can it read every order?
10. Why is `tools/list` not a sufficient authorization boundary for `tools/call`?
11. How do you verify user beta cannot read `A-1001` despite holding `orders:read`?
12. When a token missing a scope triggers HTTP `403`, what else should you assert?
13. When switching from a `scope` string to a `scp` array, what in Spring Security might need updating?
14. Why do tests using self-generated RSA JWT keys still not replace AS metadata/JWKS discovery tests?
15. Can an MCP HTTP endpoint that issued an `Mcp-Session-Id` allow a subsequent unauthenticated request through?
16. If GET SSE is unsupported, should a `405` test result be marked FAIL or N/A?
17. Why does HTTP 200 not prove `tools/call` succeeded?
18. Where are expired opaque tokens detected when no JWT decoder is used?
19. When a token expires mid-stream, what policies must Client and Server enforce?
20. After a successful token refresh, when is it safe to retry a write tool?
21. Why must public errors avoid revealing details about the rejected token's issuer/audience/tenant?
22. What evidence proves zero business side effects occurred when authentication failed?
23. Why does a wrong-scope test need a positive control adding only the missing scope?
24. If all negative cases return 401 yet a valid token also returns 401, is the suite protecting the Server properly?
25. Which test groups must be rerun when upgrading Spring Security, Spring AI, or the MCP Java SDK?

**Remember:** to test MCP OAuth tokens properly, distinguish **401 from invalid authentication** (missing, expired, wrong audience) from **403 at an HTTP gate when a valid token lacks an authority**, and from **tool-level denials** when lacking scopes/tenant/approval. Use **real JWTs signed with test keys**, decoders with issuer/audience/time validators, `@SpringBootTest(RANDOM_PORT)`, real HTTP requests, and **positive MCP SDK Client controls**. After every denial, verify zero side effects and zero unauthorized data; never treat tokens, session IDs, or tool arguments as authority outside the verified authentication contract.
