# Customizing the Introspector

In the **OpaqueTokenIntrospector** chapter of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, the **Customizing the Introspector** lesson guides how to extend Spring Security OAuth 2.0 Resource Server when an application receives an **opaque access token** and must verify its validity through **Token Introspection under RFC 7662**.

According to the module objectives, an opaque token does not carry claims that the Resource Server (RS) can trust on its own merely by reading the string. The Authorization Server (AS) holds the issuance state, expiry, scope, audience, revocation, and binding information. An introspector provides the **AS → RS bridge**; *customizing* it can add metadata checks, principal normalization, authority restrictions, secure HTTP transport selection, policy-based caching, or support for multiple resources/issuers. However, it is also a place where vulnerabilities are easily introduced if you **treat the token as active by yourself, skip audience checks, catch AS errors and let requests pass, or skip proof-of-possession**.

**Key takeaway:** **keep token verification at the authoritative source**, then *reduce permissions or add constraints* at the RS. Do not use a custom introspector to invent new permissions or “save” availability with a fake authenticated principal.

**API scope:** The Java examples target **Spring Boot 3.x, Spring Security 6.x, Servlet Resource Server, Java 17+**. Some HTTP introspector implementation classes and builders may change names or signatures across versions; check the Javadoc/reference documentation of your project's version before using in production. The `OpaqueTokenIntrospector` interface contract and security principles are the main focus.

**Learning objectives:**

1. Understand the position of `OpaqueTokenIntrospector` in the `BearerTokenAuthenticationFilter → AuthenticationManager → OpaqueTokenAuthenticationProvider` flow.
2. Know when to customize the introspector, when to let Spring Security handle standard behavior, and when logic must be moved to authorization or a request proof filter.
3. Write a wrapper following the **delegate → validate → transform → return principal** pattern; fail closed on missing/invalid data.
4. Check issuer, audience, exp, scope, and caller context according to the AS–RS contract; avoid confusing RFC 7662 optional fields with mandatory policy.
5. Map scope/authorities using a whitelist, ensuring no elevation of privilege or PII leakage through the principal.
6. Replace transport/credentials/timeouts/TLS when the AS does not use standard Basic client secret authentication.
7. Organize caching, invalidation, revocation windows, rate limiting, and error taxonomy with proper semantics.
8. Explain why `introspect(String token)` **does not automatically verify** the request's mTLS certificate or DPoP proof.
9. Write unit, MockMvc/integration, fault-injection, and multi-tenant tests; apply the implementation checklist.

---

## 1. What Is OpaqueTokenIntrospector?

In Spring Security, `OpaqueTokenIntrospector` is a **Resource Server**-side interface used to **verify an opaque access token string and obtain a principal/attributes** from a trusted verification source. Core shape:

```java
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;

public interface OpaqueTokenIntrospector {
    OAuth2AuthenticatedPrincipal introspect(String token);
}
```

This is the conceptual shape of the API; real implementations also include runtime exceptions and version-specific details. Callers of this interface should not trust the token string as a valid credential **before** the introspector proves it.

### 1.1. Standard Flow in Servlet Resource Server

```mermaid
flowchart TD
    C["OAuth Client"] -->|"Authorization: Bearer T"| F["BearerTokenAuthenticationFilter"]
    F --> B["BearerTokenAuthenticationToken<br>chưa xác thực"]
    B --> M["AuthenticationManager / ProviderManager"]
    M --> P["OpaqueTokenAuthenticationProvider"]
    P --> CI["Custom OpaqueTokenIntrospector"]
    CI --> DI["AS-backed delegate OpaqueTokenIntrospector"]
    DI -->|"POST /introspect + RS caller credentials"| AS["Authorization Server"]
    AS --> ST[("Token / Grant State")]
    ST --> AS
    AS -->|"active, aud, scope, exp, cnf..."| DI
    DI --> CI
    CI -->|"OAuth2AuthenticatedPrincipal đã kiểm"| P
    P --> AU["BearerTokenAuthentication / SecurityContext"]
    AU --> AZ["Request / Method / Object authorization"]
```

**Which layer does what?**

| Component | Responsibility | Not Its Default Responsibility |
| --- | --- | --- |
| `BearerTokenAuthenticationFilter` | Receives the bearer credential from the request | Does not decide audience and object ownership |
| `AuthenticationManager` | Coordinates authentication | Not the AS introspection endpoint |
| `OpaqueTokenAuthenticationProvider` | Uses the introspector to verify the token and create `Authentication` | Does not grant full business permissions |
| `OpaqueTokenIntrospector` | Queries the AS/verification source and returns `OAuth2AuthenticatedPrincipal` | Does not know the full HTTP request proof if given only the token string |
| `OAuth2AuthenticatedPrincipal` | Post-authentication attributes and authorities | Not a DTO allowed to be logged/returned publicly |
| `AuthorizationManager` or route/method policy | Evaluates `SCOPE_*` / method permissions | Does not replace AS token validity |
| Business service | Checks resource ownership/tenant/transaction policy | Does not trust tokens from unverified input |

### 1.2. Why “Custom”?

Spring Security provides an introspector implementation that uses HTTP Token Introspection. Most services only need properties and resource server configuration. Customization is useful when the AS returns metadata outside the standard profile, the RS needs additional **audience validation**, fine-grained scope authorization, principal pseudonymization, client authentication other than Basic, caching aligned with the revocation SLA, or response validation against a specific contract.

**“Custom” does not mean rewriting an RFC 7662 HTTP client from scratch**. Start with a small wrapper around a framework-supported implementation to preserve standard behavior.

## 2. RFC 7662: What Does Introspection Prove?

Typical request:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <RS_INTROSPECTION_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<FORM_ENCODED_OPAQUE_TOKEN>&token_type_hint=access_token
```

Example active response:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "sub": "subject-786",
  "client_id": "inventory-worker",
  "aud": ["orders-api"],
  "scope": "orders:read orders:write",
  "exp": 1893456900
}
```

Minimal inactive response:

```json
{"active": false}
```

**RFC 7662 requires `active` to be a boolean**; the fields `scope`, `client_id`, `token_type`, `exp`, `iat`, `nbf`, `sub`, `aud`, `iss`, and `jti` are **optional per the specification**. However, an **RS-specific contract** may require `aud`, `exp`, or `iss` to enforce policy. Do not treat an absent field as unlimited permission.

### 2.1. Three States That Cannot Be Conflated

| Event | Meaning | RS Action |
| --- | --- | --- |
| HTTP 200, `active:true` and metadata satisfies contract | The token is confirmed active by the AS in context | Proceed to audience/scope/binding/object checks |
| HTTP 200, `active:false` | Verified inactive | Reject the token, typically 401 |
| AS timeout/5xx/429, TLS error, invalid response schema | No authoritative conclusion | **Do not grant access**; return an appropriate error and monitor |

HTTP 200 **does not automatically mean `active:true`**. And HTTP 503 is not “`active:false`” to be negative-cached indefinitely.

### 2.2. Introspection Authentication Differs from Token Authentication

- **RS introspection caller credential:** the credential the RS uses to prove to the AS that it is authorized to introspect.
- **Raw opaque access token:** the credential the OAuth client presents to the RS, whose state is looked up by the AS.
- **Client ID in introspection metadata:** the identity of the OAuth client that owns/was issued the token, not necessarily the RS caller.

If you only configure caller credentials and the AS allows the RS to inspect every token, it can cause **metadata disclosure**. The AS must manage authorization per caller, token, issuer, and audience/tenant.

## 3. Choosing the Right Extension Point Before Coding

| Need | Preferred Extension Point | Why? |
| --- | --- | --- |
| Set AS URI, client ID, client secret | Boot `opaquetoken` properties | Leverages the framework's HTTP introspection |
| Check `iss`, `aud`, expiry, contract metadata | **`OpaqueTokenIntrospector` wrapper** | The token is not marked authenticated before policy |
| Keep only a subset of scopes/authorities | Wrapper or version-supported converter | Prevents privilege escalation |
| Strip PII from internal principal | Wrapper projection with allowlist | Reduces data in SecurityContext |
| AS requires `private_key_jwt`, mTLS, or another HTTP client | AS-backed introspector/HTTP transport adapter | Caller auth differs from Basic secret |
| Timeout, retry budget, pool, TLS trust | Introspector's HTTP client | Not a business handler |
| Positive/negative cache and TTL | Caching introspector decorator | Needs to be bounded by `exp` and revocation policy |
| Multiple trusted issuers / audiences | Trusted chain/resolver + separate introspector | Prevents sending tokens and caller credentials to the wrong AS |
| DPoP proof, `htm`/`htu`/`jti`/`ath` | Request-level PoP validation combined with introspected `cnf` | `introspect(String)` lacks request context |
| Current request's mTLS certificate | TLS adapter + request-level binding validation | Do not trust self-asserted client headers |
| `GET` requires `SCOPE_orders:read` | Spring request/method authorization | Per-route permission checks |
| Does user have permission for a specific `order_id`? | Business authorization | Scope does not solve BOLA |

**The less you alter the authentication core yourself, the less likely you are to create unintended fallbacks or bypass paths.**

## 4. Defining the Contract Before Customizing

Example: an Orders API using a trusted AS `https://auth.example.test` with opaque **Bearer** access tokens.

Assumed contract:

- Fixed AS introspection URI from configuration; the RS caller is authenticated over TLS.
- Tokens intended for Orders must have `active:true`, `iss` matching the exact issuer URL, and `aud` containing `orders-api`.
- The response must have an explicit `exp` in the future; `Instant` or Unix seconds representation is normalized by the adapter per policy.
- The RS only grants `orders:read` and `orders:write` authorities when those scopes are actually in the grant.
- Absent `scope` means **insufficient scope** for these routes.
- This route accepts **plain Bearer only**; sender-constrained tokens with `cnf` must go through a separate binding pipeline and must not be downgraded.
- The business handler still checks the owner/tenant of each order.
- AS timeout or invalid schema → do not create a principal.
- Do not log the raw token or full introspection response.

### 4.1. Before Coding, Clarify Optional vs Required

| Field | RFC 7662 | Orders Contract in Example | Action When Missing |
| --- | --- | --- | --- |
| `active` | Required | Must be true | Reject |
| `iss` | Optional | Required | Reject |
| `aud` | Optional | Required | Reject |
| `exp` | Optional | Required | Reject |
| `scope` | Optional | Required for scoped routes | Do not grant scope; route denies |
| `sub` | Optional | Required only if operating per user | Reject for user-owned operations if missing |
| `client_id` | Optional | Required if workload auth relies on client | Reject when workload contract requires it |
| `cnf` | Extension per token profile | Bearer-only route: bound tokens not accepted | Reject to avoid downgrade |

**If the AS has a different contract** (for example, `active` is already evaluated per audience and `aud` is not returned), document it explicitly, have AS–RS tests, and an equivalent trust statement. Do not automatically apply this example's rules to every system.

### 4.2. Request Validation Differs from Response Projection

- **Validation:** checks whether the token is trustworthy in the current context.
- **Authority mapping:** restricts which permissions Spring is allowed to recognize from metadata.
- **Projection:** reduces fields attached to the principal and downstream logs.
- **Authorization:** uses verified authorities/identity to protect routes/objects.

A wrapper can perform the first three steps, but do not confuse **hiding fields via projection** with **changing the grants issued on the AS**.

## 5. Configuring Spring Boot for the Basic Introspection Path

### 5.1. Dependencies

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
</dependencies>
```

Do not mix Spring Security versions outside Spring Boot's dependency management without checking compatibility.

### 5.2. application.yml

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-resource-server
          client-secret: ${OAUTH2_RS_INTROSPECTION_SECRET}
```

The `${OAUTH2_RS_INTROSPECTION_SECRET}` environment variable is only a placeholder. Load it from a secret manager at runtime; **do not commit production secrets**.

These three properties configure the **AS endpoint and RS introspection caller credentials**; they **are not** default configs enforcing audience or scope, do not automatically enable DPoP, and do not set a cache TTL.

### 5.3. SecurityFilterChain

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ApiSecurity {
    @Bean
    SecurityFilterChain chain(HttpSecurity http) throws Exception {
        return http
            .sessionManagement(sm -> sm.sessionCreationPolicy(
                SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults()))
            .build();
    }
}
```

This is a **Servlet 6.x** pattern. For APIs using only the Bearer header, CSRF can be configured according to the threat model; **do not disable CSRF for applications with browser cookie/session authentication**. Check all `SecurityFilterChain`s, route matchers, and their ordering.

## 6. Structuring a Custom Introspector as a Decorator

A testable way to extend:

```mermaid
flowchart LR
    P["OpaqueTokenAuthenticationProvider"] --> C["ScopedPolicyIntrospector"]
    C -->|"introspect(token)"| D["ASBackedIntrospector"]
    D -->|"RFC 7662"| AS["Trusted Authorization Server"]
    AS -->|"active + metadata"| D
    D -->|"principal"| C
    C -->|"issuer/audience/expiry checks"| V{"Đủ bằng chứng?"}
    V -->|Không| DENY["BadOpaqueTokenException"]
    V -->|Có| MAP["Scope/authority allowlist"]
    MAP --> MIN["Minimal OAuth2AuthenticatedPrincipal"]
    MIN --> P
```

Core idea:

```java
public OAuth2AuthenticatedPrincipal introspect(String token) {
    OAuth2AuthenticatedPrincipal verified = delegate.introspect(token);
    validateContext(verified);
    return mapAndMinimize(verified);
}
```

The **delegate** is responsible for HTTP, caller authentication, and checking `active`; the **wrapper** only adds required constraints. The wrapper must never “recover” a token when the delegate rejects it.

### 6.1. Do Not Catch Generic Exceptions and Grant Access

Wrong:

```java
try {
    return delegate.introspect(token);
} catch (Exception e) {
    return makePrincipal("guest", "SCOPE_orders:read");
}
```

This is **fail-open**. Neither an AS connection loss nor an inactive token can produce an authenticated principal without valid proof.

## 7. Full Example: Wrapper Checking Issuer, Audience, and Expiry

This example illustrates Java 17, under a contract where `iss` must be a `String`, `aud` can be a `String` or `Collection<String>`, and `exp` is normalized by the adapter to an `Instant` or integer Unix seconds.

### 7.1. A Testable Validator Class

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Collection;
import java.util.Objects;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class StrictOrdersIntrospector implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final String expectedIssuer;
    private final String expectedAudience;
    private final Clock clock;

    public StrictOrdersIntrospector(
            OpaqueTokenIntrospector delegate,
            String expectedIssuer,
            String expectedAudience,
            Clock clock) {
        this.delegate = Objects.requireNonNull(delegate);
        this.expectedIssuer = Objects.requireNonNull(expectedIssuer);
        this.expectedAudience = Objects.requireNonNull(expectedAudience);
        this.clock = Objects.requireNonNull(clock);
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        if (token == null || token.isBlank()) {
            throw new BadOpaqueTokenException("Empty access token");
        }

        // Delegate phải tự kiểm RFC 7662 active, caller auth và trust AS.
        // Nếu delegate ném exception, để nó propagate; KHÔNG fail-open.
        OAuth2AuthenticatedPrincipal principal = delegate.introspect(token);

        if (principal == null) {
            throw new BadOpaqueTokenException("No verified principal");
        }

        Object issuer = principal.getAttribute("iss");
        if (!(issuer instanceof String)
                || !expectedIssuer.equals(issuer)) {
            throw new BadOpaqueTokenException("Issuer not accepted");
        }

        if (!matchesAudience(
                principal.getAttribute("aud"), expectedAudience)) {
            throw new BadOpaqueTokenException("Audience not accepted");
        }

        Instant expiry = readExpiry(principal.getAttribute("exp"));
        if (expiry == null || !clock.instant().isBefore(expiry)) {
            throw new BadOpaqueTokenException("Token expired or exp missing");
        }

        // Ví dụ route chỉ chấp nhận Bearer thuần.
        // Sender-constrained tokens phải đi qua pipeline bảo vệ riêng.
        if (principal.getAttribute("cnf") != null) {
            throw new BadOpaqueTokenException(
                "Sender-constrained token not accepted on Bearer-only route");
        }

        return principal;
    }

    static boolean matchesAudience(Object raw, String expected) {
        if (raw instanceof String s) {
            return s.equals(expected);
        }
        if (raw instanceof Collection<?> values) {
            return values.stream().anyMatch(
                element -> element instanceof String s
                    && s.equals(expected));
        }
        return false;
    }

    static Instant readExpiry(Object raw) {
        // Tùy implementation/adapter, exp có thể được convert sang Instant.
        if (raw instanceof Instant instant) {
            return instant;
        }
        // RFC 7662 định nghĩa exp là NumericDate tính bằng Unix seconds.
        // Ví dụ chỉ chấp nhận số nguyên, không âm thầm cắt số thực.
        if (raw instanceof Integer i) {
            return Instant.ofEpochSecond(i.longValue());
        }
        if (raw instanceof Long l) {
            return Instant.ofEpochSecond(l);
        }
        return null;
    }
}
```

**Explicit limitations of the code:**

- Does not yet check `nbf`, `token_type`, client/grant state, revocation consistency, or AS caller authorization — those steps belong to the delegate/AS contract or another validator.
- Does not yet enforce scopes in the wrapper; Spring request authorization still checks authorities afterward.
- Does not yet strip PII from the principal; a later section covers authority/principal projection.
- There is no HTTP request, TLS certificate, or DPoP proof in `introspect(String)`; therefore do not use this class as a PoP verifier.
- It **requires `exp`, `iss`, and `aud` per the example contract**, even though RFC 7662 treats these fields as optional. Do not use it against an AS that does not provide them without updating the contract.
- For extreme `Long` epoch values, production code can bound the time domain and handle `DateTimeException` as a protocol error; do not let a parsing exception become an allow.
- Compare the issuer using an exact string match from the configured AS contract, not from a request header.

### 7.2. Why Not Check Only `active`?

Suppose a token is active but intended for Billing:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["billing-api"],
  "scope": "billing:write",
  "exp": 1893456900
}
```

If Orders only checks `active:true`, there is a risk of **cross-resource token substitution**. The wrapper must reject it before Spring Security creates an authenticated principal that could be used at Orders.

### 7.3. Timestamp Boundary

When `now == exp`, the token is no longer within the valid interval. `clock.instant().isBefore(expiry)` ensures it is not accepted at the exact expiration boundary.

If the AS has different clock skew/precision, align on a clock policy. **Do not add an arbitrary grace period after expiry** just to avoid 401s during load tests.

## 8. Customizing Scope-to-GrantedAuthority Mapping

`OAuth2AuthenticatedPrincipal` has attributes and `Collection<? extends GrantedAuthority>`. A standard Spring resource server maps scopes into `SCOPE_<scope>` authorities.

Example:

```text
scope từ AS:
    "orders:read orders:write payroll:admin"

Authorities an toàn cho Orders API:
    SCOPE_orders:read
    SCOPE_orders:write

Không grant:
    SCOPE_payroll:admin
    ROLE_ADMIN
```

### 8.1. Whitelist Principle, No Self-Privilege Escalation

A wrapper variant can **issue** a new `OAuth2AuthenticatedPrincipal` based on verified AS metadata with authorities belonging only to scopes recognized by Orders.

```java
import java.util.ArrayList;
import java.util.Collection;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;

static OAuth2AuthenticatedPrincipal limitAuthorities(
        OAuth2AuthenticatedPrincipal verified) {

    Set<String> allowed = Set.of("orders:read", "orders:write");
    Set<String> granted = parseScopes(verified.getAttribute("scope"));

    List<GrantedAuthority> auth = new ArrayList<>();
    for (String scope : allowed) {
        if (granted.contains(scope)) {
            auth.add(new SimpleGrantedAuthority("SCOPE_" + scope));
        }
    }

    // Để minh họa chỉ áp dụng ở route Bearer thuần
    // đã được kiểm tra issuer/audience/expiry trước.
    Map<String, Object> attributes = new LinkedHashMap<>();
    for (String key : List.of("iss", "aud", "exp", "scope")) {
        Object value = verified.getAttribute(key);
        if (value != null) {
            attributes.put(key, value);
        }
    }

    Object subject = verified.getAttribute("sub");
    Object clientId = verified.getAttribute("client_id");
    String principalName = subject instanceof String s && !s.isBlank()
        ? s
        : clientId instanceof String c && !c.isBlank()
            ? c : null;

    if (principalName == null) {
        throw new BadOpaqueTokenException("Required principal ID missing");
    }

    // Chỉ giữ định danh phù hợp; không copy email, username, risk score, jti.
    if (subject instanceof String s) {
        attributes.put("sub", s);
    } else if (clientId instanceof String c) {
        attributes.put("client_id", c);
    }

    return new DefaultOAuth2AuthenticatedPrincipal(
        principalName, attributes, auth);
}

static Set<String> parseScopes(Object value) {
    if (value instanceof String s) {
        if (s.isBlank()) return Set.of();
        return new java.util.HashSet<>(
            java.util.Arrays.asList(s.trim().split("\\s+")));
    }
    if (value instanceof Collection<?> entries) {
        Set<String> out = new java.util.HashSet<>();
        for (Object entry : entries) {
            if (!(entry instanceof String s) || s.isBlank()) {
                throw new BadOpaqueTokenException("Invalid scope metadata");
            }
            out.add(s);
        }
        return out;
    }
    return Set.of();
}
```

**You must import `BadOpaqueTokenException` as in the previous section if you put this snippet into a separate class.** This is an illustrative method snippet, not a standalone class that compiles with a single copy-paste.

**Normalization scope:** the illustrative parser converts string-form scopes into a set, so duplicate scopes do not automatically create extra authorities. If the AS–RS contract treats duplicate or malformed scopes as protocol errors, add explicit validation and unit tests; do not let unclassified parser errors turn into authenticated success.

### 8.2. Be Careful When “Reducing Scope” in Attributes

If the `scope` attribute still contains all granted scopes while authorities only contain Orders scopes, **authorization must use the restricted authorities**, not read the `scope` string from attributes and infer permissions independently. If you want to project `scope` as well, only return the **subset of granted scopes** and document a contract stating this is a scoped view, not the full token grant.

**Never add a scope that is not present in AS metadata** just because a route needs it.

### 8.3. Principal Name and Privacy

If `sub` is a global subject ID, it can enable correlation across multiple RSs. A system may issue a **resource-scoped subject reference** to mitigate this risk. However, do not generate a random name per request if business authorization needs a stable identity.

Recreating `DefaultOAuth2AuthenticatedPrincipal` only reduces fields stored on the RS; **it does not stop the AS from sending PII over the wire**. To reduce disclosure at the source, change the **AS introspection response projection** per caller.

## 9. Creating an AS-Backed Delegate and Registering the Bean Properly

The simplest approach is to let Spring Boot build the introspector from `spring.security.oauth2.resourceserver.opaquetoken.*` and use it in the Resource Server DSL when **no customization is needed**.

When a wrapper is needed, you must design **which bean creates the delegate** to avoid circular dependencies and auto-configuration backing off.

### 9.1. Clear Delegate Construction Example for Versions with a Nimbus Constructor

In some Spring Security 6.x versions, `NimbusOpaqueTokenIntrospector` can be used:

```java
import java.time.Clock;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.NimbusOpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

@Configuration
class IntrospectionConfiguration {

    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String uri,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String clientId,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String clientSecret) {

        OpaqueTokenIntrospector asDelegate =
            new NimbusOpaqueTokenIntrospector(uri, clientId, clientSecret);

        return new StrictOrdersIntrospector(
            asDelegate,
            "https://auth.example.test",
            "orders-api",
            Clock.systemUTC());
    }
}
```

**Version note:** the constructor/class above may differ or be deprecated/replaced in newer Spring Security versions; some versions support `SpringOpaqueTokenIntrospector` and other builders. Choose **an implementation supported by the documentation of the version you are running**. The goal of the snippet is to illustrate that **the delegate is created from a trusted URI/credentials**, then wrapped with a validator.

**Do not create an `OpaqueTokenIntrospector` wrapper bean with a constructor injecting an unqualified `OpaqueTokenIntrospector`** and expect Boot to still auto-create another delegate: if a custom bean is present, auto-config may not provide a delegate, leading to a circular dependency/ambiguous injection.

### 9.2. Wiring the Custom Bean into SecurityFilterChain

```java
import org.springframework.context.annotation.Bean;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.web.SecurityFilterChain;

@Bean
SecurityFilterChain ordersApiChain(
        HttpSecurity http,
        OpaqueTokenIntrospector opaqueTokenIntrospector) throws Exception {

    return http
        .securityMatcher("/api/orders/**")
        .authorizeHttpRequests(auth -> auth
            .anyRequest().hasAuthority("SCOPE_orders:read"))
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(opaque -> opaque
                .introspector(opaqueTokenIntrospector)))
        .build();
}
```

**The example chain has a matcher only for `/api/orders/**`**, so all other routes must be protected by another chain or a default deny policy. When copying code, add the necessary imports, configure appropriate CSRF/session settings, and test the actual filter chain.

### 9.3. Decorator Ordering

When combining validation, authority mapping, and caching:

```text
AS-backed introspector
    -> context validation
    -> authority mapping / data minimization
    -> optional scoped cache
    -> Resource Server

Ví dụ:
    cache lookup (key đã namespace)
       -> nếu miss: AS -> validation -> projection
       -> store chỉ verified result còn hạn
       -> mỗi request vẫn kiểm policy + sender proof cần thiết
```

**Where to place the cache depends on the contract**: if the cache sits **before** policy validation and the policy changes, stale metadata violating the new policy may be reused. If the cache sits **after** projection per RS caller, it must be namespaced by issuer/RS/tenant/policy version and support invalidation.

## 10. ConfigurationProperties for Custom Policy

Items like `expected-issuer`, `expected-audience`, and `cache-ttl` **are not general built-in keys** under `opaquetoken`. Place them in a project namespace:

```yaml
app:
  security:
    oauth:
      expected-issuer: https://auth.example.test
      expected-audience: orders-api
      allowed-scopes:
        - orders:read
        - orders:write
      cache-ttl: 5s
      max-inflight: 64
```

Define type-safe binding:

```java
import java.time.Duration;
import java.util.Set;
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.security.oauth")
public record OpaquePolicyProperties(
    String expectedIssuer,
    String expectedAudience,
    Set<String> allowedScopes,
    Duration cacheTtl,
    int maxInflight
) {}
```

It must be registered with `@EnableConfigurationProperties` or `@ConfigurationPropertiesScan`. **Merely declaring the record does not make the issuer/audience/cache policy active**; the validator, caching adapter, and concurrency limiter code must actually read those fields.

### 10.1. Startup Validation

Fail fast when:

- Expected issuer/audience is empty.
- Introspection URI is not HTTPS or the host is not in the allowlist.
- Caller credential is missing or uses the wrong client ID.
- `cacheTtl` is negative or too long relative to risk appetite.
- `maxInflight` is non-positive.
- Allowed scopes do not match the resource.
- A route requires sender constraints, but the pipeline has no proof verifier.
- A custom bean is created, but `SecurityFilterChain` does not use it.

Do not print secrets to prove configuration is loaded.

## 11. Customizing HTTP Transport: When the AS Does Not Use Basic or Needs Custom Timeouts

The AS may require:

- `client_secret_basic` or another registered authentication method.
- `private_key_jwt` with the RS's private key.
- Mutual TLS client authentication at the introspection endpoint.
- Internal proxy/CA and custom timeouts/pools.

Replacing the HTTP transport is **not** replacing business authorization. You can use an existing HTTP introspector if the framework supports configuring `RestOperations`/HTTP client, or write an RFC 7662-compliant **AS-backed adapter**, but only when truly necessary.

### 11.1. Transport Contract Must Be Accurate

```text
request:
    method: POST
    content-type: application/x-www-form-urlencoded
    field token: raw opaque token, form encoded
    authentication: RS caller credential theo AS contract
    transport: HTTPS + verified peer
response:
    parse JSON with bounds
    active must be boolean
    inactive => verified inactive (not auth success)
    malformed / timeout / 429 / 5xx => indeterminate, not success
```

`token_type_hint=access_token` is only a hint, **not proof of token type**.

### 11.2. Do Not Select the URL from the Request

Wrong:

```java
String uri = request.getHeader("X-Introspection-Url");
sendTokenAndClientSecret(uri, token);
```

When an attacker controls the host, the RS can leak both the bearer token and the RS caller credential via SSRF/redirect. Use only a trusted AS/issuer registry and **do not automatically follow redirects to unknown hosts** with Authorization/form body attached.

### 11.3. Timeouts and Retries

```text
connect timeout        <= request deadline
TLS handshake timeout  <= request deadline
read/response timeout  <= request deadline
retry attempts         bounded, backoff/jitter
max in-flight          bounded
response size          bounded
cache entries          bounded
```

The values must be wired **into the actual HTTP client/introspector**, not merely named as properties in YAML. Do not retry `active:false` tokens; HTTP 429/503 may require backoff per policy, but still must not create an authenticated principal.

## 12. Exception Taxonomy: Inactive, Unavailable, and Schema Errors

A custom introspector **should not catch everything** into a single “invalid token” label.

| Situation | Evidence | Safe Outcome |
| --- | --- | --- |
| AS returns HTTP 200 + `active:true`, valid metadata | Verified active | Return principal |
| AS returns HTTP 200 + `active:false` | Verified inactive | Authentication failure |
| Active, but wrong `aud`/`iss` | Invalid for RS | Authentication failure |
| Active token, but missing required contract field | Insufficient evidence | Authentication failure/protocol problem, do not grant |
| HTTP 401/403 due to invalid RS caller credentials | No conclusion on token | Fail closed; alert on config/RS identity |
| AS HTTP 429 | Unverified | Fail closed; backoff/limit |
| AS HTTP 5xx, DNS/TLS timeout | Unverified | Fail closed; transient error |
| Introspection JSON violates schema `active:"true"` | No valid evidence | Fail closed; protocol error |
| Invalid DPoP/mTLS proof | Invalid binding | Fail closed at request proof layer |
| Active token with valid scope, wrong owner/tenant | Not authorized to operate | Deny at business authorization |

**Not every AS error automatically becomes HTTP 503 under Spring defaults.** To return `401` for invalid credentials, `403` for missing scope, and `503` when verification is unavailable, you need **exception translation** and tests against the application's `SecurityFilterChain`/HTTP handlers.

### 12.1. Errors Can Be Categorized Without Leaking Tokens

Good log:

```json
{
  "event": "oauth.introspection_failed",
  "service": "orders-api",
  "reason": "as_timeout",
  "request_id": "req-404",
  "retryable": true
}
```

Do not log `Authorization`, client secrets, raw tokens, full introspection JSON, or principal PII. Do not use exception messages containing credential data.

## 13. Positive/Negative Cache: Customizing to Reduce Latency Without Dropping Revocation

An opaque access token can be revoked by the AS before `exp`. Caching introspection increases throughput, but introduces a **window where a revoked token is accepted** while the cache has not expired.

### 13.1. Safe Cache Duration

With `exp` in Unix seconds:

\[
TTL_{\mathrm{effective}}=\max(0,\min(TTL_{\mathrm{configured}},exp-now-margin))
\]

For example, `TTL_configured=20s`, 7 seconds remaining on the token, clock margin 1 second → the positive result should be cached for at most **6 seconds**.

If `exp` is absent when required by the RS contract, reject. If the AS/RS has a contract allowing no `exp`, a specified and verified TTL must be used; **do not assume an infinite token**.

### 13.2. Cache Keys Must Match the Trust Context

```text
cache_key =
  trusted_issuer_id + ":" +
  authenticated_rs_identity + ":" +
  expected_audience + ":" +
  tenant_context + ":" +
  policy_version + ":" +
  HEX(HMAC_SHA256(cache_secret, raw_token))
```

- Do not use raw bearer tokens as Redis keys or metric labels.
- Do not take issuer/audience/tenant from unverified headers.
- If the AS returns per-RS metadata, do not reuse RS A's full response at RS B.
- Policy version changes require cache invalidation or namespacing.
- Cached `cnf` does not replace proof verification on a new request.

### 13.3. Negative Cache and AS Incidents

Very short caching of `active:false` can reduce repeated queries for the same junk token; however:

- Do not negative-cache HTTP 429/503/timeouts as inactive tokens.
- Bound size and TTL because an attacker can send countless distinct tokens.
- Avoid long false-inactive windows when the AS has just issued a token and read replicas have not converged yet.
- Do not cache a response before context/policy validation finishes if the cache can be used by another caller.

### 13.4. Cache Decorator Pseudocode

```text
function introspect(token):
    key = scopedHmacCacheKey(token, issuer, rs, tenant, policyVersion)
    entry = cache.get(key)

    if entry != null AND entry.notExpired(trustedClock()):
        return validateCurrentPolicy(entry.principal)

    result = delegate.introspect(token)  // may reject or be unavailable
    checked = validateAndProject(result)

    ttl = min(configuredTtl, checked.exp - now - clockMargin)
    if ttl > 0:
        cache.put(key, checked, ttl, boundedCapacity)

    return checked

# AS unavailable + no fresh entry -> throw, never fabricate principal.
```

The `entry.notExpired` condition must consider **configured TTL, token expiry, and policy version**. If the cache holds sensitive data, access control, encryption/retention must be restricted per policy.

### 13.5. Cache and Revocation End-to-End

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Resource Server
    participant AS as Authorization Server
    participant DB as Token State

    C->>RS: Bearer T
    RS->>AS: Introspect T
    AS->>DB: Lookup state
    DB-->>AS: active=true
    AS-->>RS: active=true
    Note over RS: Cache active trong TTL cho phép
    C->>AS: Revoke T hợp lệ
    AS->>DB: Commit revoked
    DB-->>AS: Commit OK
    C->>RS: Gửi lại T
    Note over RS: Cache vẫn có thể fresh
    RS->>AS: Introspect sau cache expiry
    AS-->>RS: active=false
    RS-->>C: 401/deny
```

**HTTP 200 from a revocation endpoint does not prove all RSs have stopped accepting the token immediately.** You must measure **revocation enforcement lag** including AS replicas and RS caches. Near-instant revocation may require stronger invalidation/eventing/consistency, balanced against availability and throughput.

## 14. Single-Flight and Defending Against Introspection Floods

Attackers can send many random tokens to cause cache misses. An overly naive custom introspector (with no limits) can turn each external request into multiple queries to the AS/token store.

Load-shedding layers:

| Layer | How Load Is Reduced | Limitation |
| --- | --- | --- |
| Gateway | Rate limiting, header size bounds before authentication | IP-based limits have false positives |
| RS cache | Positive/negative cache with bounded TTL | Random tokens easily cause cache misses |
| RS introspector | Concurrency cap, deadline, single-flight | Single-flight only coalesces identical tokens |
| HTTP client | Pool bounds, timeouts, retry budget | Wrong retries cause amplification |
| AS | RS caller auth, per-RS quota/fair-share | Must not turn 429 into active |
| DB | Indexed/HMAC token lookup, read consistency | Stale replicas cause revocation delay |

**Important:** when the verification quota is exhausted, the RS must not substitute `active:true`. “AS busy” is **verification unavailable**, not a valid token.

## 15. mTLS and DPoP: The Hard Limit of introspect(String)

`OpaqueTokenIntrospector.introspect(String token)` only has the **token string**; it **does not have the full `HttpServletRequest`, TLS peer certificate, or DPoP header/proof**.

The AS may return metadata:

**mTLS-bound token — RFC 8705:**

```json
{
  "active": true,
  "aud": ["billing-api"],
  "cnf": {
    "x5t#S256": "BASE64URL_SHA256_DER_CLIENT_CERT"
  }
}
```

**DPoP-bound token — RFC 9449:**

```json
{
  "active": true,
  "aud": ["reports-api"],
  "cnf": {
    "jkt": "BASE64URL_RFC7638_JWK_THUMBPRINT"
  }
}
```

### 15.1. Separating Token State and Request Proof Validation

| Step | Data Source | Must Check |
| --- | --- | --- |
| Introspection | AS token state/metadata | `active`, issuer, audience, expiry, `cnf` |
| mTLS request validation | TLS verified peer cert | Thumbprint of the **current request's** cert matches `cnf.x5t#S256` |
| DPoP request validation | `DPoP` HTTP proof + access token | Signature, JWK thumbprint `cnf.jkt`, `htm`, `htu`, `iat`, `jti` replay, `ath`, and nonce if required |
| Business authorization | Authenticated principal + object policy | Scope, owner/tenant/transaction constraints |

**Do not say “since `cnf` is in the principal, the token already has proof-of-possession”**. That is only binding metadata, not per-request proof.

### 15.2. Do Not Downgrade Bound Tokens

Wrong:

```text
if cnf is present:
    verifyProof()
else:
    acceptBearer()
```

Right for routes requiring binding:

```text
if route.requiresBinding:
    require active token and correct cnf binding
    require verified proof/certificate for this request
    otherwise deny
```

If `cnf` is missing or the proof is invalid, **you must reject**. Do not treat this as a reason to drop mTLS/DPoP and try plain Bearer. Spring Security bearer opaque-token configuration **does not automatically ensure full DPoP verification**; profile-aware request filters/adapters and tests are required.

### 15.3. Gateway / Service Mesh

If TLS terminates at the gateway, the RS may only trust certificate identity forwarded by an **authenticated gateway/service mesh** over a protected internal channel with sanitized/overwritten headers. Do not trust `X-Client-Cert` sent directly by public clients.

DPoP proof `htu` must be computed from the **effective trusted target URI** per the RFC; do not trust an `X-Forwarded-Host` not controlled by the gateway to bypass URI binding.

## 16. Multi-Issuer, Multi-Audience, and Multi-Tenant

With opaque tokens, **the token string does not necessarily have a public format from which the RS can infer the issuer**. A system with multiple ASs/tenants should use:

- Separate `SecurityFilterChain`s by **server-controlled route**.
- `AuthenticationManagerResolver<HttpServletRequest>` with a trusted route/issuer registry.
- One or more pre-configured AS-backed introspectors per issuer.
- Separate cache namespaces per issuer/RS/tenant/policy version.
- Token audience validation for the right resource.
- Privacy-appropriate scoped subject/client references.

### 16.1. Preventing Token Exfiltration via Dynamic URLs

Do not do this:

```text
issuer = request.header["X-Issuer"]
introspectionUrl = issuer + "/introspect"
delegate = createIntrospector(introspectionUrl, sharedClientSecret)
```

An attacker can force the RS to send both the raw access token and the RS secret to their host. **Issuer routing must come from trusted configuration**, not from the raw token, query/headers, or unverified JWT-like substrings.

### 16.2. Cross-Context Cache Pollution

```text
Same token string T:
    AS A / Orders -> cache active=true
    AS B / Billing -> must NOT reuse AS A result
```

Even if token values rarely collide, **do not rely on collision improbability for tenant isolation**. Namespace caches by trust context.

## 17. Business Permissions Must Be Checked After Introspection

An opaque token may be active with:

```json
{
  "active": true,
  "aud": ["orders-api"],
  "scope": "orders:read",
  "sub": "user-42"
}
```

This tells the RS that the user has permission for the **action type of reading orders**. It does **not** prove the user is allowed to read another user's order.

Separate responsibilities:

1. The introspector verifies the token/metadata and restricts the principal.
2. Spring request/method authorization checks `SCOPE_orders:read`.
3. The business service checks `order.owner_id == authenticatedSubject` or the authoritative tenant policy.
4. Database queries should filter by tenant/owner rather than accepting a raw object ID and assuming validity.

**Stripping `sub` from the principal to reduce PII while still wanting to check object ownership will leave logic without required data.** A stable scoped subject reference is needed; do not remove identity mechanically.

## 18. Why You Should Not Write an HTTP Introspector from Scratch

A custom HTTP implementation is prone to errors in these areas:

- Sending the token in the query string, causing proxy logs/browser history to record it.
- Using GET instead of POST form per the RFC 7662 contract.
- Not authenticating the RS caller or sending the client secret to an arbitrary endpoint.
- Disabling TLS hostname verification.
- Treating HTTP 200 as an active token even when `active:false`.
- Accepting `active:"true"` as a truthy string.
- Deserializing JSON without size limits.
- Returning token metadata to unauthorized callers.
- Catching an AS outage and creating a principal.
- Retrying infinitely, causing an introspection storm.
- Logging the raw token in error messages.
- Misunderstanding that `exp` is Unix seconds on the wire and needs an adapter to normalize to `Instant`.

**Prefer standard implementations + decorators**. Only replace the HTTP client when there is a real requirement, backed by AS contract tests and a security peer review.

## 19. Do Not Turn the Introspector into a User Profile Database

Introspection results may include `sub`, `username`, `client_id`, `iat`, `jti`, scope, or custom metadata.

### 19.1. Which Fields Should Appear in the Principal?

| Field | When to Keep? | Risk if Kept Improperly |
| --- | --- | --- |
| `iss` | When needed for issuer trust/context | Endpoint/tenant confusion |
| `aud` | When needed for resource validity | Cross-resource token substitution |
| `scope` | When needed for authority mapping | Grant leakage outside the resource |
| `exp` | When needed for expiry/cache TTL | Accepting expired tokens |
| `sub` | When needed for user/object authorization | Cross-service user correlation |
| `client_id` | When needed for workload identity/quota/audit | Cross-service client correlation |
| `username`/email | Only when genuinely needed for a purpose/authorization | PII in logs/downstream |
| `jti` | Only when a profile strictly needs the token ID | Token tracking/metrics cardinality |
| `cnf` | When required by a sender-binding profile | Dropping it causes token downgrade |
| Raw token | **Never store in principal attributes** | Credential exposure |

**Minimization does not mean “delete everything”**, but keeping what is sufficient for security policy. For example, if Billing requires `cnf`, it must not be stripped in that route's projection.

### 19.2. Do Not Log the Entire Authentication

```java
// SAI:
log.info("Authentication: {}", SecurityContextHolder
    .getContext().getAuthentication());
```

An `Authentication` can contain tokens or sensitive principal attributes; log **outcome, route group, request ID, and reason enum** without credentials. Do not place raw tokens or token HMAC fingerprints in metric labels.

## 20. Unit Testing the Wrapper: Testing Context Correctly Without a Real AS

One advantage of the decorator pattern is that `StrictOrdersIntrospector` can be tested independently of the network. All that is needed is a delegate stub returning an `OAuth2AuthenticatedPrincipal` or throwing errors like the AS adapter.

### 20.1. Test Fixture with JUnit 5

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

import static org.junit.jupiter.api.Assertions.*;

class StrictOrdersIntrospectorTest {

    private static final Instant NOW =
        Instant.parse("2030-01-01T00:00:00Z");

    private static final Clock CLOCK =
        Clock.fixed(NOW, ZoneOffset.UTC);

    static OAuth2AuthenticatedPrincipal validPrincipal() {
        return new DefaultOAuth2AuthenticatedPrincipal(
            "orders-subject-7",
            Map.of(
                "iss", "https://auth.example.test",
                "aud", List.of("orders-api"),
                "scope", "orders:read",
                "sub", "orders-subject-7",
                "exp", NOW.plusSeconds(300)),
            List.of(new SimpleGrantedAuthority("SCOPE_orders:read"))
        );
    }

    static StrictOrdersIntrospector with(
            OpaqueTokenIntrospector delegate) {
        return new StrictOrdersIntrospector(
            delegate,
            "https://auth.example.test",
            "orders-api",
            CLOCK);
    }

    @Test
    void acceptsValidIssuerAudienceAndExpiry() {
        OpaqueTokenIntrospector delegate = token -> validPrincipal();
        assertNotNull(with(delegate).introspect("synthetic-active"));
    }

    @Test
    void rejectsWrongAudience() {
        OpaqueTokenIntrospector delegate = token ->
            new DefaultOAuth2AuthenticatedPrincipal(
                "orders-subject-7",
                Map.of(
                    "iss", "https://auth.example.test",
                    "aud", List.of("billing-api"),
                    "exp", NOW.plusSeconds(300)),
                List.of());

        assertThrows(
            BadOpaqueTokenException.class,
            () -> with(delegate).introspect("synthetic-active"));
    }

    @Test
    void rejectsExpiredAtExactBoundary() {
        OpaqueTokenIntrospector delegate = token ->
            new DefaultOAuth2AuthenticatedPrincipal(
                "orders-subject-7",
                Map.of(
                    "iss", "https://auth.example.test",
                    "aud", List.of("orders-api"),
                    "exp", NOW),
                List.of());

        assertThrows(
            BadOpaqueTokenException.class,
            () -> with(delegate).introspect("synthetic-expired"));
    }

    @Test
    void propagatesTransportOutageWithoutCreatingPrincipal() {
        IllegalStateException simulatedOutage =
            new IllegalStateException("synthetic network outage");
        OpaqueTokenIntrospector delegate = token -> {
            throw simulatedOutage;
        };

        IllegalStateException error = assertThrows(
            IllegalStateException.class,
            () -> with(delegate).introspect("synthetic-token"));
        assertSame(simulatedOutage, error);
    }

    @Test
    void rejectsUnexpectedSenderBindingOnBearerOnlyRoute() {
        OpaqueTokenIntrospector delegate = token ->
            new DefaultOAuth2AuthenticatedPrincipal(
                "orders-subject-7",
                Map.of(
                    "iss", "https://auth.example.test",
                    "aud", List.of("orders-api"),
                    "exp", NOW.plusSeconds(300),
                    "cnf", Map.of("jkt", "synthetic-jwk-thumbprint")),
                List.of());

        assertThrows(
            BadOpaqueTokenException.class,
            () -> with(delegate).introspect("synthetic-bound-token"));
    }
}
```

**Limitations:** these are **unit tests for the wrapper**; they do not verify that Spring's HTTP client uses the right authentication method, do not verify `active` from the AS, and do not run requests through the filter chain. `IllegalStateException` is only a simulated error and does not represent every exception type of a real HTTP adapter.

### 20.2. Small Test Matrix for `StrictOrdersIntrospector`

| Input from Delegate | Expected |
| --- | --- |
| Valid issuer, valid audience, future exp, no `cnf` | Return principal |
| `iss` missing | Reject |
| `iss` differs from expected | Reject |
| `aud` missing | Reject |
| `aud` is string `orders-api` | Accept if contract allows |
| `aud` contains `orders-api` in collection | Accept |
| `aud` only has `billing-api` | Reject |
| `exp` missing | Reject |
| `exp` equals `now` | Reject |
| `exp` is future `Instant` | Accept |
| `exp` is future `Long` Unix seconds | Accept |
| `exp` is arbitrary string | Reject per contract |
| `cnf` present in Bearer-only profile | Reject |
| Delegate throws error for inactive token | Propagate, do not create principal |
| Delegate throws error for AS outage | Propagate, do not create principal |

**Do not use an already-expired token in audience tests**: a request rejected due to expiry will not prove that audience validation works.

## 21. Testing Authority Mapping: Do Not Over-Grant Scopes/Roles

Cases to test separately with `limitAuthorities`/`parseScopes`:

- `scope="orders:read"` → only `SCOPE_orders:read`.
- `scope="orders:reader"` → **not** `SCOPE_orders:read`.
- `scope="orders:read payroll:admin"` → no `SCOPE_payroll:admin`.
- `scope=[]` → do not self-grant permissions.
- `scope` is an object instead of string/collection → do not grant permissions; if schema is required, reject.
- Duplicate `scope` → normalize or reject explicitly; do not let the cache hold inconsistent results.
- `scope` has invalid/empty entries → reject per contract.
- `client_id` from trusted AS metadata is used for workload policy; do not read client-supplied `X-Client-ID`.
- `ROLE_ADMIN` must not be created from `scope=admin` if policy does not allow it.
- If the principal needs `sub` for ownership, missing `sub` must be handled per contract, not replaced with a shared placeholder for all users.

### 21.1. A Condensed Unit Test

```java
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;

import static org.junit.jupiter.api.Assertions.*;

class AuthorityMappingTest {
    @Test
    void limitsAuthoritiesToResourceScopes() {
        var verified = new DefaultOAuth2AuthenticatedPrincipal(
            "orders-subject-7",
            Map.of(
                "sub", "orders-subject-7",
                "iss", "https://auth.example.test",
                "aud", List.of("orders-api"),
                "scope", "orders:read payroll:admin",
                "exp", java.time.Instant.parse("2030-01-01T00:10:00Z")
            ),
            List.of()
        );

        var mapped = limitAuthorities(verified);

        Set<String> names = mapped.getAuthorities().stream()
            .map(a -> a.getAuthority())
            .collect(java.util.stream.Collectors.toSet());

        assertEquals(Set.of("SCOPE_orders:read"), names);
        assertFalse(names.contains("SCOPE_payroll:admin"));
    }
}
```

This test assumes `limitAuthorities` is placed in a utility class to be called; imports/static imports and package wiring need to be added. The test must be run against the **real code**, not just copied assertions.

### 21.2. Token Scope Differs from Data Field Authority

If `verified.getAuthorities()` already contains `ROLE_ADMIN` from a faulty custom delegate, do not simply append `SCOPE_orders:read` to the old collection. **Build a new authorities list from verified metadata and the allowlist**; otherwise an over-privileged authority will remain.

## 22. HTTP Introspection Contract Tests with an AS Test Server

Unit tests do not prove the delegate calls the right AS or parses RFC 7662 properly. Separate HTTP integration tests are needed using WireMock, MockWebServer, or an isolated AS test server.

### 22.1. Checking the Request to the AS

```http
POST /oauth2/introspect HTTP/1.1
Host: as.test.example.test
Authorization: Basic <TEST_RS_CALLER_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<FORM_ENCODED_SYNTHETIC_TOKEN>
```

Tests must prove:

1. The URL/host is selected from config, not from the token/client header.
2. Method `POST`, body `application/x-www-form-urlencoded`.
3. RS caller credentials match the method required by the AS.
4. The token is in the form body, not passed in the URL query or logs.
5. TLS hostname/CA verification works properly.
6. The response parser distinguishes `active:true` and `active:false`.
7. `token_type_hint` is only a hint; a wrong hint must not be treated as proof of permission.
8. No auto-following redirects to an attacker host with credentials attached.
9. Response JSON size/schema bounds are enforced.
10. The AS returns per-RS caller metadata per authorization policy.

### 22.2. HTTP Responses to Simulate

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json

{"error":"temporarily_unavailable"}
```

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 3
```

**Do not lump all three together as “token expired”.** For 503/429, the AS has not reached a conclusion on the token; depending on the application's exception translation, the RS may return a temporary error, but it must never let the business handler proceed.

### 22.3. Synthetic Tokens and PII

Use synthetic tokens in tests, **do not use production credentials**. If secret redaction needs testing, use an independent marker and verify the marker does not appear in **application logs, proxy logs, APM exports, and test reports**.

## 23. MockMvc and Filter Chain: Integrating the Real Custom Introspector

An `OpaqueTokenIntrospector` bean existing in the Spring context **does not guarantee** that the route's actual `BearerTokenAuthenticationFilter` is using it.

Tests with `MockMvc` or a real HTTP server must traverse the right `SecurityFilterChain`:

```java
// PSEUDOCODE: cần MockMvc áp Spring Security filters,
// controller test, AS test server và cấu hình route phù hợp.

mockMvc.perform(get("/api/orders/123"))
    .andExpect(status().isUnauthorized());

mockMvc.perform(get("/api/orders/123")
        .header("Authorization", "Bearer synthetic-active-token"))
    .andExpect(status().isOk());

mockMvc.perform(post("/api/orders/123")
        .header("Authorization", "Bearer synthetic-read-only-token"))
    .andExpect(status().isForbidden());
```

**To test `403` caused by missing scope**, ensure the token is active, the audience is valid, it is not blocked earlier by CSRF (depending on the web model), and the business handler has no other errors. If `POST` returns 403 due to CSRF, that is **not** proof of safe scope mapping.

### 23.1. Do Not Rely Only on @WithMockUser

`@WithMockUser` helps test authorization at the service/controller level, but can **bypass the bearer token filter and introspection** by pre-populating the SecurityContext. You must add request tests with a real `Authorization: Bearer ...` header against an AS stub.

### 23.2. Wiring Tests Must Not Miss Chain Ordering

- `securityMatcher("/api/orders/**")` applies only to the matching path.
- If there is a `permitAll` chain or an improper `@Order`, the API may be matched earlier and bypass the introspector.
- If the custom `OpaqueTokenIntrospector` bean is unused, wrapper unit tests will still pass while HTTP E2E fails.
- If there are multiple ASs, test that each route uses the right manager/AS/caller credentials.
- If the app uses cookies, form login, or sessions, test which credential mechanism each route requires.

## 24. Testing Dependency Failures and Chaos

A healthy system can hide “fail-open” bugs that only surface when the AS/Redis experiences an outage.

### 24.1. Fault Injection Table

| Fault | Expectation |
| --- | --- |
| AS HTTP 500 | Do not grant access, record AS unavailable metric |
| AS HTTP 503 + Retry-After | Do not invoke handler, retry within budget |
| AS HTTP 429 | Do not cache false inactive |
| AS timeout | Do not return a fake principal |
| DNS failure | Do not fall back to an arbitrary host |
| Invalid TLS cert | Do not disable hostname validation |
| AS returns JSON without `active` | Do not treat token as active |
| AS returns `active:"true"` | Reject schema |
| AS returns active true missing required `aud` | Reject |
| AS returns past `exp` | Reject |
| Stale AS replica on revoke | Measure lag, do not allow extended caching |
| Cache backend outage | Do not return an unverified principal |
| Cache only has expired entry | Do not use stale active |
| Rate limit hit | Do not fall back to allow |
| DPoP replay store down | Do not skip replay prevention on required routes |
| Certificate header spoofing | Do not infer mTLS proof from public headers |

### 24.2. An AS Failure Is Not Necessarily 401

If the AS is unavailable, the token **may still be valid**; the RS simply cannot verify it. A `503` response may be appropriate if the API has its own handler/error taxonomy. **Do not claim that Spring automatically maps every HTTP introspector exception to 503**. Check actual behavior and avoid classifying an outage as a revoked token.

## 25. Many Cases Need Custom Transport Rather Than a Custom Principal

For example, an AS uses **mutual TLS client authentication** for the RS introspection caller:

```text
Resource Server (HTTP client with RS certificate)
    -> mTLS handshake
    -> AS introspection endpoint
    -> caller authenticated
    -> token state/metadata response
```

This differs from an **mTLS certificate-bound access token** presented by an API client to the RS:

| Relationship | Component Proving Identity | Purpose |
| --- | --- | --- |
| RS → AS introspection | RS client credential, mTLS, or private-key assertion | AS knows who is querying token state |
| OAuth client → RS resource request | Bearer token or token + sender proof/cert | RS knows the request holds a valid token |
| AS → RS metadata | Token status, audiences, scopes, `cnf` | RS enforces token policy |
| RS → Business layer | Authenticated principal and route policy | Authorization on specific resources |

**Enabling mTLS for the RS→AS connection does not automatically make the access token mTLS-bound** when the client calls the RS. Those are two separate trust boundaries.

### 25.1. Production HTTP Client Must Be Properly Configured

It may require:

- Client certificate and private key in a keystore/secret store.
- AS trust store and hostname verification.
- Connection/read timeouts, TLS handshake timeout.
- Redirect policy and proxy authentication separated from AS caller auth.
- Response size limits, JSON schema validation.
- Retry budget/backoff and circuit breaker.
- Credential rotation and synchronized rollout.
- Observability logging only outcomes/latency, never tokens/secrets.

**A TLS configuration for the embedded Spring Boot server does not implicitly apply to the introspector's HTTP client**. Check the exact version/wiring and test the real network path.

## 26. Comprehensive Test Matrix — Customizing the Introspector

The table below is a set of **illustrative test cases**; results are only considered passing when backed by corresponding tests/observations. Each ID can be mapped to a test class, issue, and runbook.

| # | Scenario | Required Assertion |
| ---: | --- | --- |
| 1 | Delegate returns principal with valid `iss/aud/exp` | Custom introspector returns principal |
| 2 | Empty token string | Reject without logging raw token |
| 3 | Null token from faulty adapter | Reject |
| 4 | Delegate returns null principal | Reject |
| 5 | AS returns `active:false` | No successful Authentication |
| 6 | AS returns HTTP 200 but `active` is missing | Do not grant access |
| 7 | AS returns `active:"true"` as a string | Reject schema |
| 8 | Non-existent token | 401 token invalid |
| 9 | Revoked token | Reject after enforcement window |
| 10 | Expired token | Reject |
| 11 | `iss` exact string match | Accept if other checks pass |
| 12 | `iss` missing | Reject per contract |
| 13 | `iss` from another issuer | Reject |
| 14 | `iss` of type number | Reject |
| 15 | `aud` string `orders-api` | Accept if contract allows |
| 16 | `aud` list containing `orders-api` | Accept |
| 17 | `aud` is `billing-api` | Reject |
| 18 | `aud` missing | Reject |
| 19 | `aud` of type map/number | Reject |
| 20 | Future `exp` Instant | Accept |
| 21 | Future `exp` Long Unix seconds | Accept |
| 22 | `exp` equal to now | Reject |
| 23 | `exp` in the past | Reject |
| 24 | `exp` missing | Reject if contract requires it |
| 25 | `exp` string not normalized by adapter | Reject per contract |
| 26 | Scope `orders:read` | Map to `SCOPE_orders:read` |
| 27 | Scope `orders:reader` | Do not map to read |
| 28 | Scope `payroll:admin` from AS | Do not grant payroll permission to Orders |
| 29 | Absent scope | Do not self-grant permissions |
| 30 | Scope with invalid value type | Do not create over-privileged authority |
| 31 | Scope with duplicate entries | Normalize/reject with explicit tests |
| 32 | Legacy delegate returns `ROLE_ADMIN` outside allowlist | Do not pass that authority through as-is |
| 33 | Custom mapping adds scope not present in AS | Test must fail |
| 34 | Missing `sub` on user-owned operation | Reject or fail object authorization per contract |
| 35 | Client Credentials without human `sub` | Do not fabricate a user identity |
| 36 | Principal has username/email from AS | Projection does not forward unneeded fields downstream |
| 37 | Logs serialize raw token | Secret scanner/test detects it |
| 38 | Logs serialize full principal | Privacy test detects it |
| 39 | AS credential is logged | Test/monitor reports leak |
| 40 | `cnf.jkt` present on Bearer-only route | Reject downgrade per example |
| 41 | DPoP-bound route missing `cnf.jkt` | Reject |
| 42 | DPoP proof wrong `ath` | Request proof verifier rejects |
| 43 | DPoP proof `jti` replayed across replicas | Replay store prevents repeat acceptance |
| 44 | mTLS-bound route missing cert | Reject |
| 45 | Token for cert A used with cert B | Reject |
| 46 | Client spoofs `X-Client-Cert` | Gateway/RS does not trust arbitrary header |
| 47 | AS HTTP 401 due to RS caller credential | Do not return principal |
| 48 | AS HTTP 403 due to introspection authorization | Do not leak token metadata |
| 49 | AS HTTP 429 | Do not cache false inactive |
| 50 | AS HTTP 503 | Do not fail-open |
| 51 | AS timeout | Do not fabricate an authenticated principal |
| 52 | AS returns huge JSON | Response body bound takes effect |
| 53 | AS returns redirect to unknown host | Do not send token/credentials to unknown host |
| 54 | AS certificate invalid | Do not skip TLS peer validation |
| 55 | Cache has active metadata within TTL | Use per policy, still check binding/request |
| 56 | Cache active past `exp` | Do not use |
| 57 | Cache active expired TTL, AS unavailable | Do not use stale |
| 58 | Negative cache flooded with random tokens | Bounded size/eviction |
| 59 | Cache key lacks issuer | Cross-issuer pollution test fails |
| 60 | Cache key lacks RS caller/policy version | Cross-caller data leak test fails |
| 61 | Token from AS A sent to AS B route | Do not send secret to wrong AS or grant access |
| 62 | Request header selects introspection URL | No SSRF/exfiltration |
| 63 | An AS-backed bean is shadowed by custom bean | Integration test sees the right delegate |
| 64 | Bean exists but another chain matches route | Protected route is still not bypassed |
| 65 | `@WithMockUser` test passes but bearer filter broken | E2E test must detect it |
| 66 | Active token lacks required scope for POST | 403 due to scope (not due to CSRF/expiry) |
| 67 | Valid scope but user in different tenant | Object authorization rejects |
| 68 | Client sends wrong-audience token with Orders-like scope | Audience validation rejects |
| 69 | Stale AS replica after revoke | Measure enforcement lag across all regions |
| 70 | Store rollback makes revoked token active again | State consistency test detects it |
| 71 | Introspector proxy has infinite retries | Retry budget/concurrency test fails |
| 72 | One RS token spraying overloads AS | Fair-share/load test protects other RSs |
| 73 | Scope policy change does not invalidate old cache | Versioning/invalidation test |
| 74 | Secret rotation C1→C2 | All instances use C2 before retiring C1 |
| 75 | HTTP transport uses wrong private CA | TLS test rejects |
| 76 | Spring Security upgrade changes introspector builder | Version compatibility tests detect it |
| 77 | RFC 7662 `active:false` response includes user metadata | AS minimization contract test fails |
| 78 | Token state has `exp` Unix seconds, adapter treats as milliseconds | Boundary test detects it |
| 79 | Same DPoP token but wrong proof on request after cache hit | Request-level proof is still checked |
| 80 | AS caller authorized for a different audience | Token metadata is not disclosed |

### 26.1. How to Determine True Test Coverage

- **Unit tests:** directly test validation/normalization/transformation logic; no AS HTTP required.
- **Integration tests:** test URI, RS caller credentials, RFC 7662 schema, TLS, and errors.
- **MVC/E2E tests:** traverse the bearer filter, AuthenticationManager, provider, introspector, and authorization.
- **Concurrent/chaos tests:** test cache, replay store, AS outage/replica lag, and load shedding.
- **Privacy tests:** check that tokens/PII do not enter logs, traces, error responses, or metrics.
- **Security review:** verify AS trust, issuer routing, scope/authority mapping, and data retention.

**A single HTTP 401 test does not prove the exact reason for rejection**; keep all other conditions valid when testing one validation predicate.

## 27. Gherkin Given–When–Then for Core Scenarios

```gherkin
Feature: Tùy biến OpaqueTokenIntrospector an toàn

  Scenario: Token active với đúng context được xác thực
    Given RS dùng AS-backed OpaqueTokenIntrospector
    And token T active có issuer auth.example.test
    And token T có aud=orders-api và exp tương lai
    When client gửi T đến Orders API
    Then custom validator chấp nhận metadata
    And Spring Security còn phải kiểm scope và object policy

  Scenario: Token active nhưng sai audience bị chặn
    Given token T còn active
    And token T có aud=billing-api
    And Orders chỉ chấp nhận aud=orders-api
    When Orders introspect T
    Then validator từ chối T
    And không tạo authenticated principal cho Orders

  Scenario: Delegate trả inactive không được khôi phục quyền
    Given AS trả {"active": false}
    When custom introspector gọi delegate
    Then introspection kết thúc bằng từ chối xác thực
    And không có authenticated principal giả

  Scenario: AS outage vẫn fail closed
    Given không có cache introspection còn hạn
    And AS HTTP 503 hoặc timeout
    When client gửi Bearer token đến protected API
    Then RS không cấp quyền truy cập
    And business handler không chạy

  Scenario: Phép ánh xạ scope không tạo quyền mới
    Given token active có scope orders:read payroll:admin
    And Orders chỉ cho phép orders:read và orders:write
    When custom introspector ánh xạ authorities
    Then principal chỉ có SCOPE_orders:read
    And không có SCOPE_payroll:admin hoặc ROLE_ADMIN

  Scenario: Cache có token metadata nhưng DPoP proof sai
    Given RS có cached active=true và cnf.jkt của T
    And request hiện tại chứa DPoP proof có ath sai
    When request đến route bắt buộc DPoP
    Then proof verifier từ chối
    And cached active không bỏ qua sender binding

  Scenario: AS trả token đã revoke qua replica stale
    Given T đã revoked tại nguồn có thẩm quyền
    And một replica đang chậm hội tụ
    When staging chạy revoke consistency test qua mọi vùng
    Then test đo và báo enforcement lag
    And rủi ro ngoài contract không bị che bởi cấu hình cache

  Scenario: Không dùng issuer URL từ header tự khai
    Given client gửi header X-Introspection-Url do attacker chọn
    When RS nhận opaque token
    Then RS chỉ dùng endpoint từ trusted registry/config
    And raw token và RS secret không bị gửi ra ngoài allowlist

  Scenario: Custom bean không biến protected API thành public
    Given Spring có nhiều SecurityFilterChain
    And một chain có custom OpaqueTokenIntrospector
    When request tới protected Orders route
    Then bearer filter thực sự chạy trên route đó
    And request thiếu token bị từ chối

  Scenario: Không lộ credential trong observability
    Given introspection HTTP client gọi AS bằng secret của RS
    When request thành công hoặc thất bại
    Then logs không chứa Bearer token, RS secret hoặc full introspection body
    And metrics chỉ có safe outcome/route dimensions
```

The Gherkin above describes desired behavior, not executable steps until fixtures, an AS stub, step definitions, and assertions are implemented.

## 28. Case Study: Three Resource Servers, One Authorization Server

**Architecture assumptions:**

- AS: `https://auth.example.test` issues opaque access tokens.
- **Orders API:** reads/modifies orders by user and tenant.
- **Billing API:** financial data, requires mTLS-bound tokens.
- **Reports API:** machine-to-machine Client Credentials, scope `reports:read`.
- AS returns metadata according to each RS introspection caller's permissions.
- Each RS has its own credentials and its own introspector/profile.
- Tokens have expiry and can be revoked; RSs cache according to risk appetite.

### 28.1. Correct Policy for Each RS

| RS | Introspection Caller | Required Metadata | Additional Checks |
| --- | --- | --- | --- |
| Orders | `orders-rs` | `active, iss, aud, scope, exp, sub` | User/object/tenant checks |
| Billing | `billing-rs` | `active, iss, aud, scope, exp, cnf.x5t#S256` | TLS cert binding + transaction policy |
| Reports | `reports-rs` | `active, iss, aud, scope, exp, client_id` if needed | Workload authorization/quota |

**Do not share a cached full principal across the three RSs** just because the token value is the same. The AS may return different metadata projections per caller.

### 28.2. Mistake 1: Reusing `StrictOrdersIntrospector` for Billing

The Orders wrapper in section 7 rejects `cnf` to protect the Bearer-only route. Bringing that exact wrapper to Billing will cause valid mTLS-bound tokens to be rejected, or the development team will fix it by removing the `cnf` check and **dropping proof verification altogether**.

Solution: **per-RS profiles**, with Billing's context validator and request-level proof layer. Do not use a boolean `ignoreBinding=true` that public callers could enable.

### 28.3. Mistake 2: Shared Permission Mapping Across All APIs

If the Orders mapper keeps `SCOPE_billing:write` from a multi-audience token, downstream code might accidentally treat it as permission at Billing when auth context is reused.

Solution: **resource-specific authority allowlists**, narrow scopes/audiences from token issuance, and cross-resource confusion tests.

### 28.4. Mistake 3: Stale AS Introspection Replica

The AS returns `active:true` from a replica 90 seconds after revocation, while the RS only caches for 5 seconds. Reducing TTL further does not restore consistency.

Solution: measure **end-to-end revoke lag**, adjust AS state reads/invalidation/versioning, and avoid “reading stale replicas” as an availability fallback for sensitive routes.

### 28.5. Mistake 4: Token Spraying and Retry Storm

An attacker changes the token on every request, driving cache hits near 0 and exhausting AS capacity. An adapter retrying 3 times per timeout makes it worse.

Solution: pre-auth rate limits, AS quotas per RS caller, concurrency caps, retry budgets, and circuit breakers. **Do not let requests pass when the budget is exhausted**.

## 29. Observability: Knowing What the Introspector Is Doing Without Leaking Data

Safe metrics may include:

- `oauth_introspection_requests_total` by RS, outcome enum.
- `oauth_introspection_duration_seconds` by trusted AS alias and route group.
- `opaque_token_validation_denied_total` by `wrong_audience`, `expired`, `wrong_issuer`, `binding_missing`.
- `introspection_unavailable_total` by `timeout`, `429`, `5xx`, `tls_error`.
- `opaque_introspection_cache_hit_ratio` and eviction count.
- `opaque_introspection_inflight` and rejected due to budget.
- `revocation_enforcement_lag_seconds` from AS commit to RS deny.
- `privacy_introspection_unexpected_fields_total` by field name allowlist.
- `security_policy_version` by deployment, with no secrets.

Do not use `sub`, `jti`, token fingerprint, raw token, DPoP `jti`, or email as Prometheus metric labels. They create both **high cardinality** and correlation identifiers.

### 29.1. What Should Tracing Limit?

Trace spans may store `service.name`, `route.template`, outcome, AS alias, latency, and error category. Do not attach full URLs containing query secrets, raw Authorization headers, introspection form bodies, client secrets, or full `OAuth2AuthenticatedPrincipal`.

### 29.2. Technical Audit and Business Audit Differ

- **Security audit:** records verification events and deny reasons using safe enums.
- **Business audit:** records authorized actions by subject/client scoped ID and object ID with proper retention.
- **Incident diagnostics:** may need separate token correlation, but must be protected by RBAC, a separate HMAC key, and short retention.

Do not turn the custom introspector into a place that logs all PII just for “investigation convenience”.

## 30. Anti-Patterns to Avoid

| Anti-Pattern | Consequence | Right Approach |
| --- | --- | --- |
| Catch `Exception` and create a default principal | **Fail-open** | Propagate error, do not grant access |
| Trust HTTP 200 without checking `active` | Accepts inactive tokens | Use AS-backed RFC 7662 adapter |
| Skip `aud` because “AS already checked active” | Tokens from other APIs are accepted | Audience validation or equivalent contract |
| Remove `iss` without AS trust binding | Issuer confusion | Trusted AS config + issuer policy |
| Skip `exp` and cache indefinitely | Expired tokens remain accepted | TTL bounded by expiry |
| Scope parser uses `contains("read")` | Wrongful privilege escalation | Tokenize scopes accurately |
| Add `ROLE_ADMIN` from a user-controlled field | Elevation of privilege | Trusted metadata + allowlist |
| Copy delegate authorities as-is without filtering | Permissions outside resource | Whitelist and tests |
| Return full database/token JSON as principal | Leaks PII/secrets | Minimal projection |
| Log raw token for debugging | Credential exposure | Safe request ID / outcome |
| Use plaintext `token` as Redis cache key | Token exposed in key listing | HMAC scoped key |
| Share cache across all issuers/tenants/RSs | Cross-context data leak | Cache namespaces |
| Cache 503 as `active:false` | False inactive, outage masked | Handle unavailable independently |
| Use stale active after cache expiry | Revoked tokens may slip through | Fail closed |
| Use client header to choose AS | SSRF + token/credential exfiltration | Trusted issuer registry |
| Disable TLS peer verification | MITM steals tokens/secrets | Trusted CA/hostname validation |
| Treat `cnf` in introspection as sufficient for DPoP | Skips request proof | Per-request proof verifier |
| Trust public `X-Client-Cert` | mTLS spoofing | Trusted gateway + verified cert |
| Per-pod DPoP replay cache | Replay across replicas | Atomic/shared replay policy |
| Rewrite entire provider just to check aud | Increases authentication bugs | Decorator introspector |
| Custom bean causes Boot to drop delegate | Startup error or wrong wiring | Explicit delegate / qualifier |
| Only unit test wrapper | Misses filter/AS caller/TLS | HTTP integration/E2E |
| Only use `@WithMockUser` | Does not test bearer introspection | Bearer-header integration tests |
| Treat 401 from AS as revoked token | Wrong incident diagnosis | Distinguish caller auth vs token state |
| Use one config for Billing and Orders | Wrong audience/binding profile | Per-resource policies |
| Run chaos tests with real credentials | Secret leakage and production impact | Synthetic test tokens |

## 31. Runbook: Safe Custom Introspector Rollout

### Before Writing Code

1. Finalize the AS–RS contract: caller identity, `active`, required metadata, aud, issuer, scope, exp, `cnf`.
2. Identify the route/profile: Bearer-only, mTLS-bound, or DPoP-bound; do not mix them indiscriminately.
3. Choose the smallest extension point: wrapper, HTTP transport, cache, or request proof filter.
4. Define policy for AS errors, cache TTL, revoke lag, and owners.
5. Review which data/PII is genuinely needed in the principal and logs.
6. Choose the test AS, synthetic tokens, and how to verify dependencies.

### During Implementation

1. Build the delegate on top of the framework when possible; do not invent unnecessary HTTP clients.
2. Add a validator from trusted config, failing closed when metadata is missing/invalid.
3. Restrict authorities to the set of permissions issued by the AS and recognized by the RS.
4. Ensure `SecurityFilterChain` uses the right bean/introspector.
5. Add a TTL-bounded cache if risk appetite permits; do not cache unavailable states.
6. Enable timeouts, concurrency limits, retry budgets, and AS quotas.
7. Keep `cnf` metadata if the profile requires proof; add a separate request verifier.
8. Protect secret manager/TLS trust/redirect policy.
9. Redact logs/metrics/tracing before running integration tests.

### Before Production Rollout

1. Unit tests for issuer/audience/exp/scope/authority/projection.
2. HTTP contract tests for AS `active:true/false`, caller 401, AS 429/503, malformed responses.
3. MockMvc/E2E tests for filter chain, 401 vs 403, object authorization.
4. Fault injection for AS outage, cache backend outage, replica lag.
5. Binding tests for mTLS cert mismatch and DPoP proof/replay if routes require them.
6. Privacy tests verifying tokens/secrets do not appear in logs/APM.
7. Canary per RS, comparing validation-deny rate, AS p99, cache hit ratio, resource SLO.
8. Prepare a rollback plan that does not disable validation.

### After Rollout

1. Measure actual revoke enforcement lag and compare against the contract.
2. Review config/AS credentials, cache, and policy version.
3. Monitor wrong-audience, parsing-error, and unavailable trends.
4. Audit data minimization, request traces, and secret rotation.
5. Re-run integration tests after Spring Security/Boot upgrades or AS implementation changes.
6. Re-evaluate the threat model if adding new issuers, RSs, or token profiles.

**Rollback does not mean reverting to an implementation that “lets requests pass on AS timeout”.** An emergency change may temporarily reduce functionality or return temporary errors, but must never lower authentication requirements for protected routes.

## 32. Implementation Quality Checklist

### Delegate and Trust Boundaries

- [ ] Introspection endpoint comes from trusted config/registry, not from raw token/headers.
- [ ] RS caller authentication/authorization is recognized by the AS.
- [ ] TLS peer hostname/CA validation is proper, no trust-all.
- [ ] Response `active` is checked as boolean; inactive does not create a principal.
- [ ] Timeouts, 429, 5xx, and malformed responses do not create an authenticated principal.
- [ ] Client secrets/tokens/PII do not appear in logs, exceptions, or metrics.
- [ ] If using custom transport, the AS HTTP POST form contract is tested.

### Validation and Authority Mapping

- [ ] Issuer context is valid and unverified `iss` is not trusted.
- [ ] Required audience is checked accurately per the AS–RS contract.
- [ ] `exp`, `nbf`, and token type/profile are handled per contract.
- [ ] Missing required metadata never results in granting access.
- [ ] Scope parser does not use substring matching.
- [ ] Authorities do not contain scopes/roles outside the granted set and resource allowlist.
- [ ] Principal ID for user/workload is stable, without unnecessary PII.
- [ ] Business object/tenant authorization still runs after Spring auth.

### Cache, Revocation, and Sender Binding

- [ ] Positive cache TTL does not exceed `exp`, with bounded entries.
- [ ] Negative cache bounds size/TTL and does not cache infrastructure errors.
- [ ] Cache key is scoped by issuer/RS/tenant/policy version, not raw token.
- [ ] Revoke lag is measured including AS replicas and RS caches.
- [ ] DPoP/mTLS tokens are not downgraded to Bearer.
- [ ] `cnf` and request proof/cert are verified on every request.
- [ ] DPoP replay prevention is distributed/atomic per profile.
- [ ] AS outage/cache miss does not fail-open.
- [ ] Rate/concurrency limits defend against token spraying and retry storms.

### Testing and Operations

- [ ] Validator unit tests use `Clock.fixed`, not relying on the system clock.
- [ ] Wrong audience/issuer/expiry are tested individually with all other conditions valid.
- [ ] HTTP integration tests cover introspection endpoint/credentials/TLS.
- [ ] MockMvc/E2E tests verify the real filter chain and bearer-token path.
- [ ] 401/403/outage tests are properly categorized.
- [ ] Multi-issuer/tenant data isolation and anti-SSRF tests exist.
- [ ] Token replay/binding tests exist if the app uses sender-constrained profiles.
- [ ] Privacy tests cover logs/APM/metrics and response bodies.
- [ ] Runbook, audit/owner, config version, canary, and rollback are in place.
- [ ] Regression tests run when upgrading Spring Security/AS versions.

## 33. Self-Check Questions

1. Where does `OpaqueTokenIntrospector` sit in the Spring Security Resource Server flow?
2. Why is Spring `AuthenticationManager` not an OAuth Authorization Server?
3. What data type does `OpaqueTokenIntrospector.introspect(String)` receive and what object type does it return?
4. Which field does RFC 7662 require to always be present? Why are other fields optional per the specification?
5. When should you wrap an introspector, and when do you need an HTTP transport adapter?
6. Why shouldn't you write an HTTP client from scratch just to add an audience check?
7. If the AS returns `active:true` but `aud=billing-api`, should Orders proceed?
8. If the Orders contract requires `iss` and the response omits it, what must be done?
9. How can `exp` on the wire and normalized `exp` in Java differ in data type?
10. Why is using `Clock.fixed` in expiry unit tests better than relying on the machine clock?
11. Should scope `orders:reader` produce `SCOPE_orders:read`?
12. Why must a custom authority mapper not copy `ROLE_ADMIN` from an unverified principal?
13. Should a token without `scope` be granted all permissions by default?
14. Why can `sub` be needed for object ownership while also being sensitive metadata?
15. Can you just strip PII from the Spring principal and consider AS introspection compliant with data minimization?
16. Why can a custom introspector bean cause Boot auto-configuration to back off?
17. When does the `NimbusOpaqueTokenIntrospector` constructor need version verification?
18. If the AS returns HTTP 200 with `active:false`, what is the authentication outcome?
19. How does AS HTTP 429 differ from an inactive token?
20. Why must you never fabricate a fake principal when the AS times out?
21. Why does a cache key need the issuer, RS caller, and policy version?
22. Can the positive cache TTL exceed `exp`?
23. When the AS revokes a token, why can an RS with a cache still temporarily accept it?
24. Why can a stale AS replica make revoke lag larger than the cache TTL?
25. Does single-flight prevent token spraying that uses many distinct tokens?
26. Can rate limiting replace sender proof for replay prevention?
27. Is `cnf.jkt` alone sufficient to prove the current request's DPoP proof?
28. Which TLS data must `cnf.x5t#S256` be compared against?
29. Why must you not trust `X-Client-Cert` sent by public clients?
30. What risks can dynamic issuer routing from `X-Issuer` cause?
31. Does `@WithMockUser` prove that the bearer filter/introspection actually runs?
32. Does a test returning 403 due to CSRF prove that scope authorization is correct?
33. Why should HTTP 401 caused by a wrong caller secret be tested separately from `active:false`?
34. During a Spring Security upgrade, which parts need regression tests?
35. What makes a custom introspector “fail closed yet operationally sound”?

## 34. Key Takeaways

**Customizing `OpaqueTokenIntrospector` should be a clearly scoped protective layer, not a way to bypass default authentication.** For opaque access tokens, let the AS/AS-backed delegate verify token state under RFC 7662, then use a wrapper to **constrain issuer, audience, expiry, scope/authorities, principal projection, and resource policy**.

**Do not escalate privileges from unverified metadata**, do not return fake principals on AS 429/503/timeouts, and do not treat HTTP 200 as an active token. Distinguish **invalid token**, **verification unavailable**, and **authenticated-but-not-authorized** for proper handling and monitoring.

**Introspection can cache token state but does not replace revocation correctness**: TTL must be finite and bounded by `exp`, cache keys must isolate trust contexts, never cache infrastructure errors as inactive tokens, and measure end-to-end revoke lag.

**`introspect(String token)` does not inherently have HTTP request proof**. mTLS/DPoP-bound tokens require both a verified `cnf` **and** the current request's certificate/proof, with replay protection where appropriate. Do not downgrade binding to Bearer.

**Safest practice:** trusted configuration and AS caller authentication → standard delegate → small validation wrapper → authority allowlist → request authorization/object policy → monitoring and tests. The closer custom code sits to the security boundary, the more it needs **negative tests, integration tests, fault injection, and privacy reviews**.

### Standards and Reference Guides

**Spring Security / Spring Boot:**

- [Spring Security Reference — Servlet OAuth2 Resource Server, Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): how to configure opaque-token introspection, `OpaqueTokenIntrospector`, and customization.
- [Spring Security Reference — Servlet Authentication Architecture](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html): `AuthenticationManager`, `ProviderManager`, providers, `SecurityContext`.
- [Spring Security Reference — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): authorities, scopes, and route authorization.
- [Spring Boot Reference — Spring Security](https://docs.spring.io/spring-boot/reference/web/spring-security.html): version-specific resource server auto-configuration.
- [Spring Boot Reference — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): properties, precedence, environment, and configuration binding.

**OAuth and Token Security Standards:**

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): scopes, access tokens, token endpoint, and client credentials.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer credential, `invalid_token`, and `insufficient_scope`.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, caller auth, metadata, and caching.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation and lifecycle.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): scoping tokens by resource/audience.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): certificate-bound tokens and `cnf.x5t#S256`.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): DPoP proof, `cnf.jkt`, `ath`/`jti`, and replay.
- [RFC 7638 — JSON Web Key (JWK) Thumbprint](https://www.rfc-editor.org/rfc/rfc7638): computing public JWK thumbprints for DPoP.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): modern OAuth security recommendations.
- [OWASP API Security Top 10 (2023)](https://owasp.org/API-Security/editions/2023/en/0x11-t10/): examples of BOLA and API authorization vulnerabilities.

*Endpoints, client credentials, epoch/TTL, Java code, JSON, cache keys, and test cases in this lesson are examples only. Standalone code snippets may require imports/wiring or API adjustments for the Spring Security version your project uses. This lesson is the STEP 4 drafting stage; technical Content QA/refactoring is performed in STEP 6.*
