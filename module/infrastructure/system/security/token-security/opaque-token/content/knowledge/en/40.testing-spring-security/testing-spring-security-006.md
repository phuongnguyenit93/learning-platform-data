# Testing Authority Mapping

**Chapter:** Testing Spring Security  
**Lesson:** Testing authority mapping  
**Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
**Language:** English

When a Resource Server (RS) uses **opaque access tokens** in OAuth 2.0, Spring Security can invoke **Token Introspection (RFC 7662)** on the Authorization Server (AS), receive verified metadata, and construct an `Authentication` containing `OAuth2AuthenticatedPrincipal` and **`GrantedAuthority`** instances. Those authorities are used by `hasAuthority(...)`, `hasAnyAuthority(...)`, or `@PreAuthorize(...)` to allow or deny actions. A small bug while turning `scope` into authorities can let a read-only token write, a Billing token be used at Orders, or a user receive an ungranted `ROLE_ADMIN`.

The **Testing authority mapping** lesson aims to design a test suite that accurately verifies **what permissions AS-sourced metadata maps into in Spring Security**, separates token authentication from task authorization, and guarantees mapping **never self-escalates privileges** when encountering invalid/missing metadata or tokens from another Resource Server. The topic sits within the `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN` module: understanding opaque access tokens, comparing with JWT, introspection, scope, audience, expiration, revocation, caching, and fault tolerance.

> **Principle:** `active:true` is only one condition of token verification. An authority must be created from a **verified grant permitted by Resource Server policy**; an active token does not automatically become `ROLE_ADMIN` or a default permission set. **Authority mapping tests must check permissions that are NOT created**, not only permissions that are created.

**Example assumptions:** Spring Boot 3.x, Spring Security 6.x, Java 17+, JUnit 5, and MockMvc; exact versions may vary in classes/constructors and auto-configuration. Code is illustrative and must be compiled, tested, and cross-checked against the real project's AS–RS contract. All URIs, subjects, scopes, and tokens in this lesson are **synthetic data**, using no production credentials. `SPECIAL_NOTE` supplies no extra content constraints.

## Learning objectives

1. Understand `OAuth2AuthenticatedPrincipal`, `GrantedAuthority`, `BearerTokenAuthentication`, and where mapping happens in the opaque token authentication path.
2. Distinguish `scope` in RFC 7662 responses from authorities used in Spring Security and unrelated default `ROLE_*`.
3. Test **exact scope matching**, the `SCOPE_` prefix, case sensitivity, missing scope, duplicate/near-match scopes, malformed metadata, and ungrounded added authorities.
4. Build an **allowlist policy per Resource Server**, issuer, audience, token profile, and application-permitted authorities.
5. Write unit tests with synthetic AS-verified principals without overstating test scope.
6. Write Spring Security MockMvc tests using `opaqueToken()` or real `Authorization: Bearer` and understand the difference.
7. Test AS HTTP `active:true`/`active:false`, caller authentication, error schemas, revocation/expiry, and pre-mapping policy layers.
8. Verify HTTP routes, method security, domain authorization, and accurate 401/403 causes.
9. Test Client Credentials workload permissions, mTLS/DPoP-bound tokens, caching, and multi-RS policy rollouts.
10. Build a test matrix, Gherkin scenarios, release gates, telemetry, and a runbook for misgranted-privilege reports.

---

## 1. Where does authority mapping sit in the authentication path?

```mermaid
flowchart TD
    C["OAuth client presents Bearer opaque token"] --> FILTER["BearerTokenAuthenticationFilter"]
    FILTER --> PROVIDER["OpaqueTokenAuthenticationProvider"]
    PROVIDER --> INT["OpaqueTokenIntrospector"]
    INT --> AS["AS RFC 7662 /introspect"]
    AS -->|"active:true + metadata"| INT
    INT --> POLICY["Validate issuer / audience / exp / profile"]
    POLICY --> MAP["Normalize verified scope -> GrantedAuthority"]
    MAP --> AUTH["BearerTokenAuthentication / SecurityContext"]
    AUTH --> HTTP["HTTP hasAuthority / hasRole"]
    HTTP --> METHOD["@PreAuthorize / method checks"]
    METHOD --> DOMAIN["Tenant, order ownership, domain authorization"]
    DOMAIN --> DATA["Protected operation"]
```

The diagram reflects the conceptual flow of a **Spring Security Servlet OAuth2 Resource Server**; exact ordering depends on configuration, custom converters, filter chains, and method-security interceptors. `OpaqueTokenIntrospector` verifies the token and supplies a principal; the provider builds Authentication for the request. **Authority mapping is part of establishing SecurityContext for an already-verified token, not a substitute for verifying the token.**

### 1.1. Terminology

| Concept | Meaning | Required tests |
| --- | --- | --- |
| Opaque token | Bearer credential string that does not self-describe trusted information | Do not self-parse to extract roles |
| `active` | Token status Boolean per AS (RFC 7662) | Distinguish true/false |
| `scope` | Grant scope issued by AS; in RFC 7662 responses it is a space-delimited string | Normalize per contract, exact-match |
| `aud` | Resource/audience the token is intended for | Verify exact Orders/Billing |
| `OAuth2AuthenticatedPrincipal` | Principal + attributes + granted authorities after introspection | Inspect attributes/authorities |
| `GrantedAuthority` | Permission Spring AuthorizationManager/annotations can consume | Assert exact authority set |
| `SCOPE_orders:read` | Authority convention created from scope `orders:read` | Must not be auto-created when scope is absent |
| `ROLE_ADMIN` | Role authority convention (`hasRole("ADMIN")`) | Do not infer from active/sub/username |
| `SecurityContext` | Authentication of the current request | Test request isolation, no cross-request leaks |
| Domain permission | Tenant, owner, object state, policy | Test separately after scope |

### 1.2. `active:true` does not auto-create `SCOPE_admin`

An introspection response:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["orders-api"],
  "sub": "user-42",
  "client_id": "orders-web",
  "scope": "orders:read",
  "exp": 1893456900
}
```

For the Orders API, expected authorities may be:

```text
[SCOPE_orders:read]
```

**Not**:

```text
[ROLE_USER, ROLE_ADMIN, SCOPE_orders:write, SCOPE_payments:approve]
```

unless there is an independently verified policy/grant source for each other authority. Having username `admin@example.test` or a client ID containing “admin” is not a role grant source.

## 2. Default Spring Security mapping and what to verify in practice

In typical Spring Security opaque token setups, the introspector converts scopes into authorities prefixed with **`SCOPE_`**. For example, metadata `scope = "orders:read orders:write"` can yield:

```text
SCOPE_orders:read
SCOPE_orders:write
```

Across implementations/versions, wire `scope` may be normalized in principal attributes as a String or a Collection; **check the actual response of the implementation in use**, rather than assuming every version/adapter shares the same internal representation. Default behavior can also be completely replaced by a custom `OpaqueTokenIntrospector`.

### 2.1. Do not confuse scopes and roles

- `hasAuthority("SCOPE_orders:read")` looks for the exact authority string `SCOPE_orders:read`.
- `hasRole("ADMIN")` usually looks for authority `ROLE_ADMIN`, not `SCOPE_ADMIN`.
- `hasAuthority("orders:read")` **does not auto-prepend** `SCOPE_`, so it is usually wrong if authorities are prefixed.
- `hasAnyAuthority("SCOPE_orders:read", "SCOPE_orders:write")` permits one of the specific strings.
- `@PreAuthorize("hasAuthority('SCOPE_orders:read')")` checks authority at the method boundary when method security is enabled.

**Mapping tests** should check both the **authority set** and **route/method decisions**: a right authority set can still be misused by matchers/annotations.

### 2.2. `GrantedAuthority#getAuthority()` is usually a String

In examples using `SimpleGrantedAuthority`, one can assert:

```java
Set<String> names = principal.getAuthorities().stream()
    .map(GrantedAuthority::getAuthority)
    .collect(Collectors.toSet());

assertEquals(Set.of("SCOPE_orders:read"), names);
```

This snippet assumes a `principal` from a valid test fixture and corresponding imports. If using a custom authority object returning `null`, never silently turn it into a wildcard permission; define a handling contract.

### 2.3. Why retest after every version upgrade?

Updating Spring Security/Boot or the AS can change adapters, principal attributes, constructors/builders, exception types, or auto-configuration. Test suites should safeguard **observable security behavior**: no new permissions granted, inactive tokens rejected, route/method policies still catching properly, rather than merely asserting fixed class names.

## 3. Standard OAuth scopes: parse accurately, never match substrings

RFC 6749 describes scopes as tokens separated by **ASCII spaces** on the wire. Some adapters return a Collection instead of a String after normalization; applications must choose the input schema per the AS–RS contract.

### 3.1. Exact scope matching comparison table

| Verified `scope` | Grants `SCOPE_orders:read`? | Why |
| --- | --- | --- |
| `orders:read` | Yes | Exact match |
| `orders:read orders:write` | Yes | Exact element present |
| `orders:reader` | **No** | Similar prefix yet not equal |
| `orders:read-extra` | **No** | Not the same token |
| `ORDERS:READ` | **No** | Case-sensitive unless policy specifies otherwise |
| `orders:read,orders:write` | **No** | One scope token containing a comma, not two space-delimited scopes |
| `orders` | **No** | Do not infer action from resource name |
| `payments:approve` | **No** | Does not belong to Orders read |
| Empty/missing | **No** | No default-grant |
| Malformed object type | **No** | Do not convert arbitrarily to String |

Tests should **keep other conditions valid** (issuer, audience, exp, subject, token active) to prove failure stems from scope mapping rather than wrong audience/expiry.

### 3.2. Wrong approach: substring

```java
boolean unsafe = scopeText.contains("orders:read");
```

`"orders:reader"` also contains `"orders:read"`, easily causing **privilege escalation**.

### 3.3. Right approach: normalize into a scope set then compare by equality

```java
Set<String> verified = Set.of("orders:read", "orders:write");
boolean canRead = verified.contains("orders:read");
```

`verified` must come from a **trusted AS response**, not client-sent data such as `X-Scopes` or a body field.

### 3.4. Case, whitespace, and Unicode

- If the AS returns standard wire scopes, split on **ASCII space**, do not automatically treat commas as separators.
- If an adapter yields a Collection, type-check every element.
- `orders:read` and `Orders:Read` differ if the application contract is case-sensitive.
- Do not call `toLowerCase()` to merge grants not defined as equivalent by the AS.
- Do not auto-accept wildcard `orders:*` as `orders:write` if the AS–RS contract has no wildcard semantics.
- Narrow naming regexes (`[A-Za-z0-9:._-]+`) may be valid within a **project**, yet do not describe RFC 6749's full scope-token grammar. Tests separate **local policy** from standard requirements.

## 4. Permissions at RS must enforce issuer, audience, and profile boundaries

Do not check scope only while dropping other validations. A Billing token may happen to contain the string `orders:read` yet must not be accepted at Orders if `aud` is wrong.

### 4.1. Three layers of conditions

```text
Authentication candidate from AS:
    active == true
    issuer == trusted AS
    audience contains current resource
    token is not expired
    token profile/sender constraint valid

Mapping:
    granted scopes (AS verified)
    ∩ scopes recognized by current RS policy
    => SCOPE_* authorities

Authorization:
    route/method required authority
    + tenant/object permission
    => decision
```

### 4.2. `aud` is a critical boundary

Example AS response:

```json
{
  "active": true,
  "aud": ["billing-api"],
  "scope": "orders:read",
  "exp": 1893456900
}
```

Despite having scope `orders:read`, Orders **must reject the token** if `aud` must contain `orders-api` per contract. Checking audience **before creating a principal for Orders** prevents mapping from wrong-resource tokens.

### 4.3. Issuer and multi-AS

Opaque tokens have no self-readable issuer claim; AS/issuer must come from **server-side trusted configuration**, never inferred from unverified prefixes or a client-declared HTTP header. Test scenarios where the same token string under different AS contexts never shares principals or cache entries.

### 4.4. User tokens and Client Credentials

`sub` can be a user subject; workload Client Credentials tokens may rely on `client_id` and a dedicated AS profile. `client_id=orders-web` is an OAuth client application, **not automatically** a human user ID. Tests must not auto-grant `ROLE_USER` to a workload token just because `active:true`. User-only/workload-only routes must enforce the right token profile.

## 5. Test pyramid for authority mapping

| Test layer | Proves | Does not prove |
| --- | --- | --- |
| **Pure unit mapping** | Verified input → exact authority set | Real AS returns `active:true` |
| **Introspector decorator unit** | Delegate principal → RS policy/mapping | AS HTTP semantics |
| **Spring MockMvc `opaqueToken()`** | HTTP/method authorization with synthetic authorities | Mapping inside production introspector |
| **Spring context with mocked introspector** | Bearer filter receives authorities from fake delegate | RFC 7662 caller/active parsing |
| **AS HTTP contract + real Bearer MockMvc** | HTTP introspection active/inactive → RS principal/authorization | Production AS state consistency |
| **E2E with test AS instance** | Issue token → introspect → API → revoke | All multi-region races/chaos |
| **Chaos & cache** | Availability, stale state, policy rollout, load | Any bug if over-mocked |

**A complete test suite needs both “is mapping right?” and “did scope grants truly come from the AS?”.** Use exact test names and document each layer's limits.

## 6. Test fixtures and expected authorities

Illustrative system:

| API | Expected audience | Scope for GET | Scope for POST/approve |
| --- | --- | --- | --- |
| Orders | `orders-api` | `orders:read` | `orders:write` |
| Billing | `billing-api` | `payments:read` | `payments:approve` |
| Reports | `reports-api` | `reports:read` | `reports:export` |

Create synthetic token fixtures:

| Token | AS `active` | Scope | Audience | Expected authorities at Orders |
| --- | --- | --- | --- | --- |
| `T_READ` | true | `orders:read` | orders-api | `SCOPE_orders:read` |
| `T_WRITE` | true | `orders:write` | orders-api | `SCOPE_orders:write` |
| `T_READ_WRITE` | true | `orders:read orders:write` | orders-api | Both read/write |
| `T_PREFIX` | true | `orders:reader` | orders-api | Empty |
| `T_CASE` | true | `ORDERS:READ` | orders-api | Empty |
| `T_PAYMENT` | true | `payments:approve` | orders-api | Empty |
| `T_WRONG_AUD` | true | `orders:read` | billing-api | Reject before mapping |
| `T_EXPIRED` | true yet `exp` in past | `orders:read` | orders-api | Reject |
| `T_INACTIVE` | false | Any | any | No principal |
| `T_NO_SCOPE` | true | absent | orders-api | Empty |
| `T_CLIENT_WORKLOAD` | true | `orders:write` | orders-api | Per workload/profile policy, do not assume user |
| `T_BOUND` | true | `orders:read` | orders-api | Grant none if missing required mTLS/DPoP proof |

### 6.1. Fix time

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

static final Instant T0 =
    Instant.parse("2030-01-01T00:00:00Z");
static final Clock FIXED =
    Clock.fixed(T0, ZoneOffset.UTC);
```

In unit tests, set `exp=T0.plusSeconds(300)`. Avoid fixed “near-future” dates in tests that will run for years without clock injection.

### 6.2. Vary one property per test

When testing that `orders:reader` does not grant read, keep:
- `active=true`;
- trusted issuer;
- Orders audience;
- future expiry;
- valid identity.

When testing issuer/audience, keep `scope=orders:read` to prove **an active token with the right scope is still rejected when trust context is wrong**.

## 7. Setting up the Spring Security test project

A reference Maven configuration:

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
  <!-- HTTP AS stub only; use a version managed by your build. -->
  <dependency>
    <groupId>org.wiremock</groupId>
    <artifactId>wiremock</artifactId>
    <scope>test</scope>
  </dependency>
</dependencies>
```

If the Spring Boot BOM does not manage `org.wiremock:wiremock`'s version, declare a compatible version explicitly; this is a **dependency illustration**, not a complete `pom.xml`.

### 7.1. Opaque token configuration

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-rs
          client-secret: ${OAUTH2_RS_INTROSPECTION_SECRET}
```

Never store production client secrets in the repository. These properties enable the default introspection path yet **do not automatically guarantee all custom issuer/audience/expiry policies** across every Spring Security version and AS profile. When policy requires them, configure validators and tests.

### 7.2. SecurityFilterChain

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

@Configuration
class OrdersWebSecurity {

    @Bean
    SecurityFilterChain ordersApi(
            HttpSecurity http,
            OpaqueTokenIntrospector ordersIntrospector)
            throws Exception {

        return http
            .securityMatcher("/api/orders/**")
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(opaque ->
                    opaque.introspector(ordersIntrospector)))
            .build();
    }
}
```

This is a Java Servlet example. Other routes need their own chain/default-deny. CSRF policy should match the API mode: for browser cookie-based sessions, do not disable CSRF globally; for stateless Bearer-only APIs, decide/test explicitly.

### 7.3. Ordering and bean policy warnings

- `securityMatcher` only protects matching patterns; if a `permitAll` chain catches requests earlier, authority mapping will not run as expected.
- A custom `@Bean OpaqueTokenIntrospector` may cause Boot to skip creating the default bean; construct a real AS-backed delegate and avoid circular dependencies.
- If multiple AS/RS chains or introspector beans exist, use explicit `@Qualifier`/ordering rather than picking beans arbitrarily.
- Never place a unit-test fake introspector into production startup as a fallback.

## 8. Java: AS-backed decorator validating context then mapping authorities

For strict control over mapping, an application can wrap an `OpaqueTokenIntrospector` decorator **around a delegate** that calls the AS. The delegate must have verified `active:true`; the decorator checks issuer, audience, expiry, and token profile before constructing the **minimal authority set**. Unit tests can mock the delegate, yet runtime **must never** use a fake delegate returning principals for arbitrary tokens.

**Example contract:** Orders API trusts `https://auth.example.test`, `aud` must contain `orders-api`, token `exp` is unexpired; `scope` may be a wire String or adapter-normalized Collection. Only the Bearer-only profile is accepted; if `cnf` is present, the example rejects it so DPoP/mTLS proof is never bypassed accidentally.

```java
import java.time.Clock;
import java.time.DateTimeException;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Collection;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class OrdersAuthorityMappingIntrospector
        implements OpaqueTokenIntrospector {

    private static final Set<String> ALLOWED_SCOPES =
        Set.of("orders:read", "orders:write");

    private final OpaqueTokenIntrospector asDelegate;
    private final Clock clock;
    private final String issuer;
    private final String audience;

    public OrdersAuthorityMappingIntrospector(
            OpaqueTokenIntrospector asDelegate,
            Clock clock,
            String issuer,
            String audience) {
        this.asDelegate = Objects.requireNonNull(asDelegate);
        this.clock = Objects.requireNonNull(clock);
        this.issuer = Objects.requireNonNull(issuer);
        this.audience = Objects.requireNonNull(audience);
        if (issuer.isBlank() || audience.isBlank()) {
            throw new IllegalArgumentException(
                "Issuer and audience required");
        }
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        if (token == null || token.isBlank()) {
            throw new BadOpaqueTokenException("Missing token");
        }

        // AS-backed delegate phải reject active:false/unavailable.
        OAuth2AuthenticatedPrincipal verified =
            asDelegate.introspect(token);

        if (verified == null) {
            throw new BadOpaqueTokenException(
                "AS principal missing");
        }

        if (!issuer.equals(verified.getAttribute("iss"))) {
            throw new BadOpaqueTokenException("Wrong issuer");
        }

        if (!audienceMatches(
                verified.getAttribute("aud"), audience)) {
            throw new BadOpaqueTokenException("Wrong audience");
        }

        Instant exp = asExpiry(verified.getAttribute("exp"));
        if (exp == null || !clock.instant().isBefore(exp)) {
            throw new BadOpaqueTokenException("Expired/missing exp");
        }

        // Demo này chỉ chấp nhận Bearer-only profile.
        if (verified.getAttribute("cnf") != null) {
            throw new BadOpaqueTokenException(
                "Sender-bound token requires proof pipeline");
        }

        String sub = asName(verified.getAttribute("sub"));
        String clientId = asName(verified.getAttribute("client_id"));
        String name = sub != null ? sub : clientId;
        if (name == null) {
            throw new BadOpaqueTokenException("Identity missing");
        }

        Set<String> verifiedScopes =
            normalizeScopes(verified.getAttribute("scope"));
        Set<String> approvedScopes = new LinkedHashSet<>();
        List<GrantedAuthority> granted = new ArrayList<>();

        for (String scope : List.of("orders:read", "orders:write")) {
            if (ALLOWED_SCOPES.contains(scope)
                    && verifiedScopes.contains(scope)) {
                approvedScopes.add(scope);
                granted.add(new SimpleGrantedAuthority(
                    "SCOPE_" + scope));
            }
        }

        // Không copy ROLE_ADMIN/authorities khác từ delegate.
        Map<String, Object> attributes = new LinkedHashMap<>();
        attributes.put("iss", issuer);
        attributes.put("aud", List.of(audience));
        attributes.put("exp", exp);
        attributes.put("scope", String.join(" ", approvedScopes));
        if (sub != null) attributes.put("sub", sub);
        if (clientId != null) attributes.put("client_id", clientId);

        return new DefaultOAuth2AuthenticatedPrincipal(
            name, attributes, granted);
    }

    static boolean audienceMatches(Object raw, String expected) {
        if (raw instanceof String single) {
            return expected.equals(single);
        }
        if (raw instanceof Collection<?> multiple) {
            return multiple.stream().anyMatch(
                s -> s instanceof String value
                    && expected.equals(value));
        }
        return false;
    }

    static Instant asExpiry(Object raw) {
        try {
            if (raw instanceof Instant instant) return instant;
            if (raw instanceof Long seconds)
                return Instant.ofEpochSecond(seconds);
            if (raw instanceof Integer seconds)
                return Instant.ofEpochSecond(seconds.longValue());
        } catch (DateTimeException invalid) {
            throw new BadOpaqueTokenException("Malformed expiry");
        }
        return null;
    }

    static Set<String> normalizeScopes(Object raw) {
        if (raw == null) return Set.of();
        Set<String> result = new LinkedHashSet<>();

        if (raw instanceof String text) {
            if (text.isEmpty()) return result;
            if (text.indexOf('\t') >= 0
                    || text.indexOf('\r') >= 0
                    || text.indexOf('\n') >= 0) {
                throw new BadOpaqueTokenException(
                    "Invalid scope separators");
            }
            for (String scope : text.trim().split(" +")) {
                validateLocalScope(scope);
                result.add(scope);
            }
            return result;
        }

        if (raw instanceof Collection<?> scopes) {
            for (Object item : scopes) {
                if (!(item instanceof String scope)) {
                    throw new BadOpaqueTokenException(
                        "Scope item not String");
                }
                validateLocalScope(scope);
                result.add(scope);
            }
            return result;
        }

        throw new BadOpaqueTokenException(
            "Unsupported scope metadata");
    }

    private static String asName(Object raw) {
        return raw instanceof String s && !s.isBlank()
            ? s : null;
    }

    private static void validateLocalScope(String s) {
        // Hẹp hơn RFC 6749 scope-token: Orders naming policy.
        if (!s.matches("[A-Za-z0-9:._-]+")) {
            throw new BadOpaqueTokenException(
                "Invalid Orders scope syntax");
        }
    }
}
```

### 8.1. Protected invariants

1. `asDelegate` already checked AS active status; never synthesize an active principal on HTTP 503/timeout.
2. Issuer/audience/expiry are checked **before** authority mapping.
3. String scopes are matched identically after normalization; never `contains(...)`.
4. Never copy `ROLE_ADMIN`, `SCOPE_payments:approve`, or client headers into Orders authorities.
5. `client_id` and `sub` act as identity per profile, never inferring roles automatically.
6. Bound tokens need dedicated request proofs; the Bearer-only demo rejects `cnf`.
7. Output attributes are a minimal projection, omitting unnecessary AS PII.

### 8.2. `active` does not necessarily remain in principal attributes

An `OpaqueTokenIntrospector` may drop the `active` field after checking `active:true` and constructing the principal. Hence `principal.getAttribute("active")==null` is not proof the token is inactive. **AS HTTP response active true/false tests** must run against a real delegate, not inferred from an attribute post-mapping.

### 8.3. Adapting to real applications

Illustrative code does not yet check `nbf`, tenant-specific grants, rate limits, AS transport/TLS, JSON payload size, or token size. Nor does it implement caching, revocation propagation, DPoP/mTLS proof pipelines, or domain authorization. `exp` is optional per RFC 7662 yet required by the example Orders contract. The scope regex is an **Orders naming convention**, not a universal OAuth requirement. When integrating, compile and run tests against the locked Spring version.

## 9. Unit tests: assert both granted and ungranted permissions

Use a synthetic principal assumed verified by the AS, with a `ROLE_ADMIN` intentionally injected into the delegate to prove mapping **does not copy permissions beyond policy**.

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;
import org.junit.jupiter.api.Test;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import static org.junit.jupiter.api.Assertions.*;

class OrdersAuthorityMappingIntrospectorTest {
    static final Instant NOW =
        Instant.parse("2030-01-01T00:00:00Z");
    static final Clock CLOCK =
        Clock.fixed(NOW, ZoneOffset.UTC);

    static OAuth2AuthenticatedPrincipal fixture(Object scope) {
        var attrs = new LinkedHashMap<String, Object>();
        attrs.put("iss", "https://auth.example.test");
        attrs.put("aud", List.of("orders-api"));
        attrs.put("exp", NOW.plusSeconds(300));
        attrs.put("sub", "user-42");
        attrs.put("client_id", "orders-web");
        attrs.put("scope", scope);
        return new DefaultOAuth2AuthenticatedPrincipal(
            "user-42", attrs,
            List.of(new SimpleGrantedAuthority("ROLE_ADMIN")));
    }

    static OrdersAuthorityMappingIntrospector mapper(
            OpaqueTokenIntrospector delegate) {
        return new OrdersAuthorityMappingIntrospector(
            delegate, CLOCK,
            "https://auth.example.test", "orders-api");
    }

    static Set<String> authorities(OAuth2AuthenticatedPrincipal p) {
        return p.getAuthorities().stream()
            .map(GrantedAuthority::getAuthority)
            .collect(Collectors.toSet());
    }

    @Test
    void readTokenOnlyGetsReadAuthority() {
        var p = mapper(t -> fixture("orders:read"))
            .introspect("T_READ");
        assertEquals(Set.of("SCOPE_orders:read"), authorities(p));
        assertFalse(authorities(p).contains("ROLE_ADMIN"));
        assertFalse(authorities(p).contains("SCOPE_orders:write"));
    }

    @Test
    void twoScopesProduceExactlyTwoAuthorities() {
        var p = mapper(t -> fixture(
            "orders:read orders:write"))
            .introspect("T_BOTH");
        assertEquals(Set.of(
            "SCOPE_orders:read", "SCOPE_orders:write"),
            authorities(p));
    }

    @Test
    void adapterNormalizedCollectionAlsoWorks() {
        var p = mapper(t -> fixture(
            List.of("orders:read", "orders:write")))
            .introspect("T_COLLECTION");
        assertEquals(Set.of(
            "SCOPE_orders:read", "SCOPE_orders:write"),
            authorities(p));
    }

    @Test
    void lookalikeScopeMustNotMatch() {
        var p = mapper(t -> fixture("orders:reader"))
            .introspect("T_PREFIX");
        assertTrue(authorities(p).isEmpty());
    }

    @Test
    void upperCaseScopeMustNotMatch() {
        var p = mapper(t -> fixture("ORDERS:READ"))
            .introspect("T_UPPER");
        assertTrue(authorities(p).isEmpty());
    }

    @Test
    void unrecognizedPaymentScopeCannotEscalateOrders() {
        var p = mapper(t -> fixture("payments:approve"))
            .introspect("T_PAYMENT");
        assertTrue(authorities(p).isEmpty());
    }

    @Test
    void noScopeDoesNotDefaultToRead() {
        var attrs = new LinkedHashMap<>(fixture("orders:read")
            .getAttributes());
        attrs.remove("scope");
        var source = new DefaultOAuth2AuthenticatedPrincipal(
            "user-42", attrs, List.of());
        var p = mapper(t -> source).introspect("T_NO_SCOPE");
        assertTrue(authorities(p).isEmpty());
    }

    @Test
    void malformedScopeTypeCannotCreateAuthorities() {
        assertThrows(BadOpaqueTokenException.class,
            () -> mapper(t -> fixture(Map.of("role","admin")))
                .introspect("T_BAD_SCOPE"));
    }

    @Test
    void inactiveFromDelegateCannotCreatePrincipal() {
        var m = mapper(t -> {
            throw new BadOpaqueTokenException("Inactive");
        });
        assertThrows(BadOpaqueTokenException.class,
            () -> m.introspect("T_INACTIVE"));
    }
}
```

**Unit test limitation:** the fake delegate above **performs no RFC 7662 POST** and can construct principals for any token String. The tests only prove the decorator does not escalate privileges from the fixture. To prove AS active=true/false, the **HTTP contract + Bearer integration tests** below are mandatory.

### 9.1. Testing one predicate requires keeping other conditions valid

When testing that `orders:reader` does not grant read, the fixture must pass issuer, audience, expiry, identity, and AS delegate. If the test also has the wrong audience, the exception fires before mapping and the suite never actually exercises the substring bug.

### 9.2. Compare authority sets instead of List ordering

Authorization relies on exact authority membership, so `Set<String>` is generally more stable than `List`. Do not rely on iteration order of hash collections unless business policy truly requires ordering (usually undesirable).

## 10. Negative unit tests for issuer, audience, and expiry

```java
// Các trích đoạn trong cùng package với fixture()/mapper() ở trên.
// Có thể nhập chúng vào test class đó.

@Test
void activeReadTokenWithBillingAudienceIsRejected() {
    var attrs = new LinkedHashMap<>(
        fixture("orders:read").getAttributes());
    attrs.put("aud", List.of("billing-api"));
    var fromAs = new DefaultOAuth2AuthenticatedPrincipal(
        "user-42", attrs, List.of());

    assertThrows(BadOpaqueTokenException.class, () ->
        mapper(t -> fromAs).introspect("T_WRONG_AUD"));
}

@Test
void activeReadTokenWithWrongIssuerIsRejected() {
    var attrs = new LinkedHashMap<>(
        fixture("orders:read").getAttributes());
    attrs.put("iss", "https://other-as.example.test");
    var fromAs = new DefaultOAuth2AuthenticatedPrincipal(
        "user-42", attrs, List.of());

    assertThrows(BadOpaqueTokenException.class, () ->
        mapper(t -> fromAs).introspect("T_WRONG_ISS"));
}

@Test
void expirationAtNowRejects() {
    var attrs = new LinkedHashMap<>(
        fixture("orders:read").getAttributes());
    attrs.put("exp", NOW);
    var fromAs = new DefaultOAuth2AuthenticatedPrincipal(
        "user-42", attrs, List.of());

    assertThrows(BadOpaqueTokenException.class, () ->
        mapper(t -> fromAs).introspect("T_EXPIRED"));
}
```

These tests assume JUnit, Spring principal, and `LinkedHashMap` imports from `OrdersAuthorityMappingIntrospectorTest`, rather than being a standalone Java file with complete imports. When turning into real code, keep `Clock.fixed` for deterministic `exp==now` tests; **never use `Thread.sleep`** to test expiry.

### 10.1. Missing metadata differs from malformed metadata

- `iss` null/missing/wrong type → reject if Orders contract requires.
- `aud` null/missing/Map that is not a valid audience → reject.
- `exp` null/missing/expired/wrong units → reject per contract.
- `scope` null → **grant nothing**, may still create an authenticated principal if policy allows.
- `scope` Map/Collection containing non-String elements → reject.
- Both `client_id`/`sub` missing → reject when principal identity is required.

**RFC 7662 mandates only the `active` field in responses**; the fields above may be required **by Orders policy** rather than a universal AS obligation under the RFC.

## 11. Testing SecurityContext and permission leaks between requests

`Authentication.getAuthorities()` is the permission set Spring uses to authorize. When request A with token `T_WRITE` finishes and request B with `T_READ` arrives, A's `SCOPE_orders:write` **must not exist** in B's context.

### 11.1. Bugs to prevent

- Custom caches storing a mutable `Authentication` shared across requests.
- ThreadLocal SecurityContext manipulated by a custom filter without clearing.
- Async executors copying SecurityContext and reusing it for the wrong request.
- Test setups reusing mutable principals or mocks across methods.
- “Default user” fallback when tokens are invalid.
- A RoleHierarchy/custom authority mapper adding privileges via unapproved naming.

### 11.2. Sequential and concurrent request tests

```text
Request A: token write
Expected: SCOPE_orders:write (not read unless granted)

Request B: token read
Expected: SCOPE_orders:read (not write)

Request C: token inactive
Expected: no authenticated principal

Then repeat B and C on reused server threads and async jobs.
Never observe write authority in request B/C.
```

Spring Security normally manages SecurityContext lifecycle with filters, yet **custom code** can break isolation. Test method security and side-effect protection at the same time.

## 12. MockMvc `opaqueToken()` only tests authorization with given authorities

Spring Security Test provides `SecurityMockMvcRequestPostProcessors.opaqueToken()`, letting you construct a synthetic `Authentication` in a MockMvc request.

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

// Trong Spring-enabled MockMvc test với order/tenant fixture hợp lệ:
mockMvc.perform(get("/api/orders/123")
        .with(opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_orders:read"))))
    .andExpect(status().isOk());
```

**Important:** `opaqueToken()` inserts an Authentication from the test helper; it does not necessarily run `OpaqueTokenIntrospector`, makes no AS HTTP call, and does not verify active/issuer/audience/exp at runtime. It tests **consumption of authorities in Spring authorization**, **not production authority mapping**.

### 12.1. Read vs write routes

```java
// PSEUDOCODE: MockMvc, controller và domain fixtures đã cấu hình.
mockMvc.perform(get("/api/orders/123")
        .with(opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_orders:read"))))
    .andExpect(status().isOk());

mockMvc.perform(post("/api/orders/123")
        .with(opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_orders:read"))))
    .andExpect(status().isForbidden());

mockMvc.perform(post("/api/orders/123")
        .with(opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_orders:write"))))
    .andExpect(status().isOk());
```

**Beware of CSRF:** POST 403 may stem from CSRF rather than missing `SCOPE_orders:write`. In apps with CSRF protection, supply valid CSRF test setup when testing scope; never simply disable CSRF across the app for test convenience.

### 12.2. Helper attributes do not prove runtime mapping

```java
.with(opaqueToken().attributes(attrs ->
    attrs.put("scope", "orders:write")))
```

Do not assume this reproduces the production mapper from an AS wire response. When testing route policy, pass explicit authorities; when testing **real mapping**, send `Authorization: Bearer` through the AS-backed introspector and assert the resulting Authentication.

### 12.3. `@WithMockUser` tests role rules, not OAuth scope mapping

`@WithMockUser(roles="ADMIN")` typically creates UsernamePasswordAuthenticationToken with `ROLE_ADMIN`, proving no AS scope at all. State mocked coverage explicitly in test names and never use it to replace RFC 7662 HTTP tests.

### 12.4. Negative control against `permitAll`

A request to a protected Orders endpoint **without Authorization and without `opaqueToken()` helper** must be rejected. If the route still returns 200, filter chain/matchers may not protect properly; all earlier helper-based 200 tests lose validity.

## 13. Testing with real AS HTTP: mapping after `active:true`

A proper HTTP test must use an **AS-backed delegate** to prove `active:true` is parsed and scopes truly flow from HTTP responses into authorities. Do not merely mock `OpaqueTokenIntrospector` at runtime, as it can mask AS caller credential bugs, field types, and active=false.

### 13.1. Introspection request

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <SYNTHETIC_ORDERS_RS_CALLER_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<FORM_ENCODED_SYNTHETIC_OPAQUE_TOKEN>
```

On the wire, `scope` is typically a **String** separated by ASCII spaces per RFC 7662; the Java principal may normalize to a collection. Tests must cover the actual representation of the project's AS and adapter version.

### 13.2. AS active true

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "sub": "user-42",
  "client_id": "orders-web",
  "exp": 1893456900
}
```

Expected after delegate + Orders decorator:

```text
OAuth2AuthenticatedPrincipal name: user-42
getAuthorities(): [SCOPE_orders:read]
NOT present: SCOPE_orders:write
NOT present: ROLE_ADMIN
NOT present: SCOPE_payments:approve
```

### 13.3. WireMock test example with actual HTTP delegate

The `NimbusOpaqueTokenIntrospector` API is used in some Spring Security 6.x releases, though certain versions mark it deprecated or offer replacement implementations. **Check actual version Javadoc**; changing adapters must not drop observable behavior tests.

```java
import com.github.tomakehurst.wiremock.WireMockServer;
import java.time.Instant;
import java.util.Set;
import java.util.stream.Collectors;
import org.junit.jupiter.api.Test;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.oauth2.server.resource.introspection.NimbusOpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static org.junit.jupiter.api.Assertions.*;

class AsScopeMappingHttpContractTest {

    @Test
    void asActiveReadScopeProducesReadNotWriteAuthority() {
        WireMockServer as = new WireMockServer(
            wireMockConfig().dynamicPort());
        as.start();
        try {
            long exp = Instant.now()
                .plusSeconds(300).getEpochSecond();

            String activeJson = """
                {
                  "active": true,
                  "iss": "https://auth.example.test",
                  "aud": ["orders-api"],
                  "scope": "orders:read",
                  "sub": "user-42",
                  "exp": %d
                }
                """.formatted(exp);

            as.stubFor(post(urlEqualTo("/introspect"))
                .withRequestBody(
                    containing("token=synthetic-read"))
                .willReturn(okJson(activeJson)));

            OpaqueTokenIntrospector delegate =
                new NimbusOpaqueTokenIntrospector(
                    as.baseUrl() + "/introspect",
                    "orders-rs", "synthetic-secret");

            var mapper = new OrdersAuthorityMappingIntrospector(
                delegate,
                java.time.Clock.systemUTC(),
                "https://auth.example.test", "orders-api");

            var verified = mapper.introspect("synthetic-read");

            Set<String> authorities =
                verified.getAuthorities().stream()
                    .map(GrantedAuthority::getAuthority)
                    .collect(Collectors.toSet());

            assertEquals(Set.of("SCOPE_orders:read"), authorities);

            as.verify(1, postRequestedFor(
                urlEqualTo("/introspect"))
                .withRequestBody(
                    containing("token=synthetic-read")));
        } finally {
            as.stop();
        }
    }
}
```

This test uses **synthetic** test tokens and a local HTTP loopback AS stub to test protocol, not proving production TLS. In long-lived suites, inject a controlled `Clock`/`exp` mark or use `Instant.now().plusSeconds(...)` with sufficient headroom for short HTTP tests. Never let token expiry fixtures drift into the past over the years.

### 13.4. AS returns `active:false`

```json
{"active": false}
```

An HTTP 200 containing false must cause the delegate **not to return an authenticated principal**. Depending on the Spring Security implementation, the exception may be `BadOpaqueTokenException` or an appropriate `OAuth2AuthenticationException` type. Test the **essence** (no authenticated principal/no authorization), rather than forcing every adapter version to throw one exact subclass if the contract does not promise it.

### 13.5. AS caller authentication is a separate boundary

Test POST requests using the exact RS caller identity per the AS contract, usually Basic or mTLS/private key JWT. Wrong caller secret → AS HTTP 401; that **is not** authoritative proof the token is active=false. The RS must never construct a principal from the token when caller authentication fails.

### 13.6. Form encoding, TLS, and SSRF

- Tokens containing `+`, `&`, `=` must be properly `application/x-www-form-urlencoded`.
- Do not send tokens in GET URL query strings.
- The AS endpoint comes from trusted server config, never from client-sent `X-Issuer`/`X-Introspection-URI`.
- HTTPS/TLS peer certificate/hostname validation in staging/production; loopback WireMock tests do not replace production TLS tests.
- Never log Bearer tokens or Basic credentials.

## 14. Spring integration: real Bearer header traversing SecurityFilterChain

`with(opaqueToken())` is very useful for testing authorization yet skips runtime mapping. An **in-app end-to-end** test should send `Authorization: Bearer synthetic-read` to Orders, letting Spring Security call the test AS, and then routes consume the real authorities.

### 14.1. Test flow

```mermaid
sequenceDiagram
    autonumber
    participant TEST as MockMvc / SpringBootTest
    participant RS as Orders Resource Server
    participant AS as WireMock Test AS
    TEST->>RS: GET /api/orders/123 + Bearer synthetic-read
    RS->>AS: POST /introspect synthetic-read (RS caller auth)
    AS-->>RS: HTTP 200 active:true scope:orders:read
    RS->>RS: Verify issuer/aud/exp + map authority
    RS->>RS: hasAuthority(SCOPE_orders:read)
    RS->>RS: Tenant/order ownership
    RS-->>TEST: 200 allowed
    TEST->>AS: Verify one real AS introspection HTTP call
```

### 14.2. MockMvc fragment

```java
// @SpringBootTest + @AutoConfigureMockMvc, AS test server,
// real SecurityFilterChain/OrdersAuthorityMappingIntrospector,
// domain fixtures và CSRF policy phải được cấu hình.
// Không dùng .with(opaqueToken()) trong test này.

mockMvc.perform(get("/api/orders/123")
        .header("Authorization", "Bearer synthetic-read"))
    .andExpect(status().isOk());

mockMvc.perform(post("/api/orders/123")
        .header("Authorization", "Bearer synthetic-read"))
    .andExpect(status().isForbidden());

mockMvc.perform(get("/api/orders/123")
        .header("Authorization", "Bearer synthetic-inactive"))
    .andExpect(status().isUnauthorized());

mockMvc.perform(get("/api/orders/123"))
    .andExpect(status().isUnauthorized());
```

You cannot simply paste this fragment into an empty JUnit file and expect it to run. It needs test configuration pointing the test AS URL to the AS-backed delegate, controller/service domain fixtures, proper test context, and request-count assertions. The `200` assertion only holds if order 123 actually belongs to the test user per domain policy.

### 14.3. How to prove the mapper **actually ran**

- WireMock verifies the introspection POST with the exact synthetic token sent.
- Spy/counter on `OrdersAuthorityMappingIntrospector` or test-only audit hook confirms invocation.
- Token `scope=orders:read` → GET passes, POST missing write denies.
- Changing AS response to `scope=orders:reader` → GET denies even though token remains `active:true`.
- Changing AS response to `aud=billing-api` → token rejected at RS.
- Changing AS response to `active:false` → no principal.
- Missing token yet GET returns 200 → test catches `permitAll`/matcher bug.

### 14.4. Authenticated vs authorized: 401 and 403

| Fixture | Authentication | GET Orders authorization | Expected |
| --- | --- | --- | --- |
| Missing token | No credential | None | 401 |
| AS `active:false` | Rejected | Does not run | 401 |
| AS `active:true`, wrong aud | Rejected per RS policy | Does not run | 401 (typically) |
| Active right aud/exp, no scope | Principal without read | Deny | 403 |
| Active right aud, `orders:read` | Read principal | Allow if right owner | 200 |
| Active read calling POST write | Read principal | Deny | 403 |
| Active read yet wrong tenant | Read principal | Domain deny | 403/404 per policy |
| AS unavailable and cache miss | Could not verify | Does not run | Fail closed; status per exception handling |

**CSRF warning:** a POST 403 may come from CSRF, proving nothing about missing write scope. To test scope, satisfy CSRF if applicable and ensure other business policies pass.

## 15. Method security: `@PreAuthorize` must also have the right authority

Not just HTTP filters: permissions must be enforced on services/methods when `@EnableMethodSecurity` is present.

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
class OrdersApplicationService {

    @PreAuthorize("hasAuthority('SCOPE_orders:read')")
    public String readOrder(String orderId) {
        return "authorized-order-" + orderId;
    }

    @PreAuthorize("hasAuthority('SCOPE_orders:write')")
    public void updateOrder(String orderId) {
        // Persist via domain service after ownership validation.
    }
}
```

In the project, enable `@EnableMethodSecurity` on configuration when relying on method-level security. Method security only runs when methods are invoked through the Spring-managed proxied bean (under standard proxy mode); **self-invocation** within the same object can bypass advice.

### 15.1. Test through the Spring proxy

Test a controller calling the real `OrdersApplicationService` bean with `opaqueToken().authorities(...)`:
- GET/read token → service `readOrder` allowed.
- POST/read token → `updateOrder` method denied, no side effects.
- POST/write token → scope check passes, yet domain owner/tenant must still pass.
- Internal service call `this.updateOrder(...)` must not be assumed to traverse the method interceptor; design/test transaction boundaries properly.

### 15.2. Do not confuse `hasRole` with `hasAuthority`

`@PreAuthorize("hasRole('ADMIN')")` typically checks `ROLE_ADMIN`. `@PreAuthorize("hasAuthority('SCOPE_orders:read')")` checks the OAuth scope authority. If custom `GrantedAuthorityDefaults` alters the role prefix, tests must reflect that configuration; avoid assuming `hasRole("orders:read")` is right for OAuth scopes.

### 15.3. Method authorization and object ownership differ

`readOrder(String orderId)` in the example only checks scope; production needs domain permission checks by owner/tenant, not just `SCOPE_orders:read`. Test that route/method passes yet wrong-owner orders still deny per domain policy.

## 16. Role hierarchy, custom roles, and privilege escalation

Spring Security supports RoleHierarchy and custom authority mapping. One authority can **implicitly imply** another via role hierarchy, so testing cannot stop at `principal.getAuthorities()` when an app has hierarchical policies.

### 16.1. Case study: flawed role hierarchy

Suppose configuration is:

```text
ROLE_ADMIN > ROLE_USER
```

This may be a valid business policy if `ROLE_ADMIN` comes from a trusted source. Yet if code maps **every active token** to `ROLE_USER` and RoleHierarchy/custom authorization lets any user perform privileged actions, that is a design flaw. Test:
- Active token missing scope → does not auto-gain `ROLE_USER` unless policy permits.
- Token `scope=admin` does not auto-become `ROLE_ADMIN` unless the AS–RS contract defines that mapping.
- Client named `admin-cli` does not auto-become admin.
- RoleHierarchy must not turn `SCOPE_orders:read` into `SCOPE_orders:write` unless policy explicitly specifies and security review approves.

### 16.2. If the application needs role mapping

Define an explicit table:

| Trusted source | Target authority | Validation |
| --- | --- | --- |
| AS scope `orders:read` | `SCOPE_orders:read` | Issuer/aud/expiry pass |
| AS scope `orders:write` | `SCOPE_orders:write` | Issuer/aud/expiry pass |
| Trusted internal RBAC grant (versioned, TTL) | `ROLE_ORDERS_MANAGER` | Role source verified, per-tenant |
| Untrusted `X-Role: ADMIN` | **No authority** | Ignore/reject |
| AS attribute `username=admin` | **No authority** | Username is not a grant |
| Unknown custom claim `roles` | **No authority by default** | Use only when AS–RS contract is explicit with validator |

If combining AS scopes with Directory RBAC, **the two sources have distinct freshness/revocation/invalidation**. Test cached RBAC and cached active tokens separately; never turn a directory outage into implicit admin.

## 17. Input fuzzing and malformed metadata

Invalid data types must not create privileges through arbitrary coercion.

| Delegate input `scope` | Expectation |
| --- | --- |
| `null` | Empty or reject per RS policy, grant nothing |
| `""` | Empty |
| `"orders:read"` | Read |
| `"orders:read orders:write"` | Read + write |
| `"orders:read  orders:write"` | Accepted if AS–RS normalization allows multiple spaces |
| `"orders:reader"` | Does not grant read |
| `"orders:read,orders:write"` | Do not auto-split on commas |
| `"ORDERS:READ"` | Do not auto-lowercase |
| `"orders:read\torders:write"` | Reject if policy allows only ASCII space separators |
| `List.of("orders:read","orders:write")` | Accept per adapter collection contract |
| `List.of("orders:read", 123)` | Reject |
| `Map.of("scope", "orders:write")` | Reject |
| `true` or `1` | Reject |
| `"admin"` | Does not create `ROLE_ADMIN` |
| `"ROLE_ADMIN"` | Does not create Spring `ROLE_ADMIN` |
| `"*"` | Grants no wildcard |
| `"orders:*"` | Do not infer all Orders actions if policy lacks wildcards |
| 50,000 scope tokens | Reject/bound input and AS response size |
| Unicode confusable glyphs | Do not unexpectedly normalize into a trusted scope |

### 17.1. Testing malformed `scope` must not make parsers fail-open

```java
// PSEUDOCODE:
assertThrows(BadOpaqueTokenException.class, () ->
    mapper.introspect("T_BAD_SCOPE_TYPE"));

assertFalse(
    mappedAuthoritiesFor("T_UNRECOGNIZED_SCOPE")
        .contains("SCOPE_orders:write"));
```

Exceptions/empty authorities are two choices depending on policy, yet **never returning new privileges**. Test AS field type limits and application parser input boundaries.

### 17.2. Avoid “creative” normalization

Do not convert `"orders:read,orders:write"` into two scopes unless the AS–RS contract defines comma delimiters. Do not apply `toLowerCase` to signed scopes, or strip punctuation creating new scopes. Security-sensitive canonicalization requires explicit specification and tests.

## 18. AS HTTP errors: mapping must not run when token is unverified

This tests the link between **status validation** and **authority mapping**.

### 18.1. AS outcomes

| AS response | Verification state | Authority mapping |
| --- | --- | --- |
| HTTP 200 + `active:true` | Candidate verified | After RS context checks |
| HTTP 200 + `active:false` | Inactive | **Map no authorities** |
| HTTP 200 + `active:"true"` String | Protocol error | Map none |
| HTTP 200 missing `active` | Protocol error | Map none |
| HTTP 401 wrong RS caller secret | Caller authentication failure | Map none |
| HTTP 403 caller not allowed to introspect | Caller authorization failure | Map none |
| HTTP 429 Retry-After | AS overloaded | Do not map from error response |
| HTTP 503/timeout | AS unavailable | Grant no new principal |
| TLS hostname mismatch | Transport trust failure | Do not skip TLS checks |
| Malformed/oversized JSON | Invalid response | Reject/bound |

### 18.2. Never write a “fallback authority”

```java
// SAI NGHIÊM TRỌNG:
try {
    return asDelegate.introspect(token);
} catch (Exception unavailable) {
    return principalWith("ROLE_USER"); // Fail-open.
}
```

When AS is unavailable and there is no **fresh cached evidence** permitted by policy, RS must fail closed. Test both HTTP status and **protected business side effects = 0**. Never mask AS errors by synthesizing `SCOPE_orders:read`.

### 18.3. HTTP 401 and 403 at protected APIs

- Missing/expired/revoked token or wrong issuer/audience: usually **401** via Bearer authentication entry point.
- Active token with right context yet missing scope: usually **403**, `insufficient_scope` per RFC 6750 when applicable.
- Active with sufficient scope yet wrong tenant/owner: 403 or 404 per data disclosure policy.
- AS unavailable: may be 503 via custom exception handler; **do not assert Spring always returns 503 by default**.

## 19. Client Credentials and workload authorities

Tokens issued under `client_credentials` may carry `client_id=reports-worker`, without necessarily having a human `sub`. The system may grant `reports:export` to the workload per AS grant and audience, yet **must not auto-assign `ROLE_USER`**.

### 19.1. Separate profile tests

- Orders user token: verified issuer + subject + `orders:read`; user-only routes permit if tenant/owner match.
- Reports workload token: verified issuer + client ID + `reports:export`; machine-only routes permit if workload policy passes.
- Workload token attempting to call user-only Orders endpoint → deny even if active.
- User token attempting to call machine-only batch operation → deny if policy allows workloads only.
- Client ID string matching a user subject on another issuer → do not merge identities.

### 19.2. Authority mapping by grant profile if contract requires

If the same scope name has different semantics for users vs service accounts, mapping solely by scope string may be too broad. Design a **token profile** from trusted AS metadata/contracts, and test that:
```text
user + orders:write       => allowed on user workflow if policy passes
service + orders:write    => denied on user-only workflow
service + reports:export  => allowed on approved batch workflow
unknown profile           => denied / not granted
```

Do not infer token type arbitrarily from `sub` presence/absence; ASs may populate `sub` on workload tokens depending on profile.

## 20. Multiple Resource Servers: Orders authorities are invalid at Billing

This is a core scenario when one AS issues opaque tokens for multiple services.

```mermaid
flowchart LR
    AS["Authorization Server"] --> O["Orders: aud orders-api"]
    AS --> B["Billing: aud billing-api"]
    AS --> R["Reports: aud reports-api"]
    O --> OA["SCOPE_orders:read/write"]
    B --> BA["SCOPE_payments:read/approve"]
    R --> RA["SCOPE_reports:read/export"]
```

*Scope and audience names in the diagram are illustrative conventions; authorization must rely on AS-verified metadata.*

### 20.1. Testing context isolation

- Token `aud=orders-api,scope=orders:read` → Orders may map, Billing must reject.
- Token `aud=billing-api,scope=payments:approve` → Billing may map if policy/proof passes; Orders rejects.
- Multi-audience token → each RS must verify exact audience and resource-specific scope policy.
- Same token string from a different issuer → do not use cache/principals mapped under issuer A.
- Cache key includes issuer/AS caller/audience/policy profile; **do not** use a global token-only map.
- AS may return different metadata depending on the authenticated introspection caller; never share a raw principal between Orders/Billing.

### 20.2. Testing metadata privacy

AS caller Orders may see `sub`, while Billing may see minimized metadata only. Redis/central brokers must not let Billing read Orders' cached principal without authorization. Test Redis ACLs, namespaces, and caller-specific AS response contracts.

### 20.3. Identical scope names across two RSs are not equivalent

If two RSs both use `read`, a `scope=read` token still requires **audience restriction** to prevent cross-resource substitution. Do not let `SCOPE_read` from Orders act as a pass into Billing when audience/trust context differs.

## 21. Sender-constrained tokens: mapping does not replace DPoP/mTLS proof

A token may be `active:true` with scope `payments:approve` yet **must not be used** without proving possession:

- mTLS certificate-bound token with `cnf.x5t#S256`: compare against the actual verified client certificate on the request.
- DPoP-bound token with `cnf.jkt`: compare against the public-key thumbprint of the DPoP proof, verifying signature, `htm`, `htu`, `iat`, `jti` replay, `ath`, and nonce if required.

### 21.1. `OpaqueTokenIntrospector.introspect(String)` does not know current proof

This interface only receives the raw access token string; scope mapping can occur **before** verifying the current request's certificate/DPoP proof. Hence:
1. Resource Servers must have a dedicated verified sender-proof request filter/pipeline when using bound tokens.
2. Never store `proof_verified=true` inside cached token authorities for reuse across requests.
3. If bound profiles are not yet supported, reject metadata containing `cnf` as in the sample code, never treating the token as an unbound bearer.
4. Test that a cache hit with an invalid current proof still rejects.

### 21.2. mTLS AS caller differs from mTLS-bound access tokens

An RS may use mTLS to **call AS introspection**; that authenticates the RS caller, not proving the client presented the right certificate when using the access token at Billing. Test the two TLS connections/trust boundaries separately.

## 22. Authority mapping and positive introspection cache

When an RS caches verified `active:true` along with scopes/authorities to reduce AS load, **freshness**, **policy version**, and **revocation** must also be tested. An authority valid during an earlier introspection **is not proof permissions have not changed since**.

### 22.1. Caching metadata vs caching final decisions

| Cache | Source of truth | Stale window | Tests |
| --- | --- | --- | --- |
| AS token-status/`active` evidence | AS | From cache fill until deadline/revocation | TTL, exp, revoke |
| Scope/authorities projection | AS grants + RS mapping policy | Scope grant/policy may change | Policy version, invalidation |
| Tenant membership | Directory/identity service | User removed from tenant | Separate membership freshness |
| Object authorization | Domain store | Ownership/status changes | Request-level domain checks |

Never cache `Authentication(ALLOW order-123)` as if it were token status. A `SCOPE_orders:read` only states the user has that class of read permission, not that they may read **every order**.

### 22.2. TTL cap

For positive active evidence:

\[
TTL_{\mathrm{effective}} \le
\max\left(0,\min\left(
TTL_{\mathrm{AS}}, TTL_{\mathrm{RS}},
TTL_{\mathrm{risk}}, exp-now-margin
\right)\right)
\]

where `TTL_AS` is used only when the AS contract actually supplies/permits it; never invent it. If `exp` is mandatory per RS policy yet absent, do not positive-cache indefinitely. `cacheUntil` must be an **absolute** deadline, never refreshed on read hits.

### 22.3. Testing policy changes

```text
t0: Policy v7 maps orders:read -> SCOPE_orders:read
t1: Token T verified by AS; principal cached until t0+5s
t2: Deploy policy v8 changes allowed scopes or role mapping
t3: A pod with policy v8 sees T

Expected:
  v8 must not trust v7 cached authorities without re-evaluation.
  Cache namespace/policy version must isolate old values.
  Authz rules for v8 must be tested on new and old pods.
```

If the cache stores normalized scopes instead of final authorities, RS must still remap under the active policy. If the cache stores principals/authorities, version and invalidate when policies change. **Never** use long TTLs to avoid cold-miss overhead during rollouts.

### 22.4. Testing revocation/expiry

- AS revokes T → `active:false` on fresh introspection.
- Cached principal may be stale within approved TTL; measure **revocation enforcement lag** from revoke commit to RS denial.
- Cache past deadline + AS timeout → serve no stale authorities.
- Redis L2 promoted to Caffeine L1 near expiry → do not reset TTL.
- Token `exp` passed → reject even if backend has not evicted yet.
- Stale AS replica post-revoke → may return `active:true` and refresh authorities; require consistency/invalidation tests.
- Invalidation event deletes key then delayed AS response writes back → **stale-fill race**, test fencing/versioning if architecture supports it.

### 22.5. Do not use a global token → authority cache

Orders and Billing may share an AS yet differ in audience/caller/policy. Cache keys must separate **issuer, introspection caller, audience, token profile, and mapping policy version**, with raw tokens HMACed using a dedicated key; never log bearers or HMAC fingerprints. A cached `SCOPE_orders:read` **is not** evidence for Billing.

## 23. Testing permission updates when the AS changes grants

Not every permission change is a token revocation:
- The AS may alter `scope`/consent/grants dynamically or revoke the token.
- The directory may change tenant membership.
- The application may change its scope/role mapping table.
- Domain policy may change which objects belong to a user.

### 23.1. Testing reduced grants

```text
AS at t0:
    T active=true, scopes=[orders:read,orders:write]
RS:
    authorities=[SCOPE_orders:read,SCOPE_orders:write]

AS at t1:
    T remains active, but AS policy revokes orders:write
RS after freshness boundary:
    expected authorities=[SCOPE_orders:read]
    POST requiring write must deny
```

**Note:** whether an AS can update grants of an active access token without revoking depends on the implementation. Use this test only when the AS contract supports it; if token scopes are immutable, the right security reaction may be **revoke token + issue new token**. Never write assertions contradicting the AS token model.

### 23.2. Testing revoked Directory permissions

If a Spring custom mapper merges AS scopes with RBAC roles:
- Token active `orders:read` yet user loses `ROLE_ORDERS_MANAGER` → manager operations must deny after membership freshness bound.
- Directory outage → do not mock manager role to boost availability.
- User switches tenants → do not reuse cached membership from the previous tenant.
- Identity sources must be namespaced by verified issuer and tenant.

### 23.3. Classifying authority provenance for auditing

```text
authority: SCOPE_orders:read
provenance: AS verified scope
validation: active + issuer + audience + exp
mapping policy: orders-v7

authority: ROLE_ORDERS_MANAGER
provenance: trusted internal RBAC
validation: subject + tenant + role source version
mapping policy: orders-rbac-v4
```

This is an **audit concept**, not requiring every `GrantedAuthority` String to embed provenance. For transparency, keep provenance in protected audit metadata, never logging full principals/PII.

## 24. Negative controls: proving tests actually catch bugs

A trustworthy authority mapping test must **fail when the mapper breaks**. Negative controls:

1. Change AS scope `orders:read` → `orders:reader`: GET must deny.
2. Change `orders:write` → `payments:approve`: Orders POST must deny.
3. Omit `aud=orders-api`: token must reject per Orders contract.
4. Omit `iss`: token must reject if issuer field is required.
5. Set `exp=now`: token must reject before mapping.
6. Set AS `active:false`: create no principal.
7. Make AS return HTTP 503: no fallback `SCOPE_orders:read`.
8. Send request without Bearer: protected endpoint denies.
9. Add client header `X-Role: ADMIN`: creates no `ROLE_ADMIN`.
10. Remove `@EnableMethodSecurity` (on a test branch) and verify method tests catch it.
11. Temporarily change `hasAuthority("SCOPE_orders:write")` to `permitAll` in mutation testing: suite must catch it.
12. Add a fake `ROLE_ADMIN` to the delegate principal: final Orders mapping must not copy it.

### 24.1. A test named “shouldMapReadScope” is not enough

An assertion like:

```java
assertTrue(authorities.contains("SCOPE_orders:read"));
```

can pass even if the mapper also grants `SCOPE_orders:write` and `ROLE_ADMIN`. For least-privilege policy tests, prefer:

```java
assertEquals(
    Set.of("SCOPE_orders:read"),
    authorities);
```

**Asserting the exact entire permission set** detects both missing and excess privileges. In role-hierarchy or multi-source RBAC tests, the expected set should contain **the exact verified sources**.

### 24.2. Mutation testing is valuable

Intentionally disable one validator on a test branch:
- issuer check;
- audience check;
- expiry check;
- scope allowlist;
- method-security annotation.

If the suite stays green, that is a **test coverage gap** despite high line coverage. Mutate only in test environments; never ship disabled code to production.

## 25. Property-based and fuzz testing the authority mapper

Beyond specific examples, the mapper has **useful mathematical properties** for property-based tests.

### 25.1. No elevation

Given a valid trust context, let `G` be the set of verified AS scopes and `A` be the mapped authority set. If policy allows only `orders:read`/`orders:write`:

\[
A \subseteq \{
\text{SCOPE\_orders:read},
\text{SCOPE\_orders:write}
\}
\]

No `ROLE_ADMIN`, `SCOPE_payments:approve`, or authorities originating from user-supplied headers.

### 25.2. Exact scope preservation

With `f(G)=\{SCOPE\_s \mid s \in G \cap Allowlist\}`, properties:

- `f(∅)=∅`.
- `f({orders:reader})=∅`.
- `f({orders:read})={SCOPE_orders:read}`.
- `f({orders:read,orders:read})` does not produce two distinct grants.
- `f(G ∪ {unrelated}) = f(G)` when unrelated is outside the allowlist.
- `G1 ⊆ G2 ⇒ f(G1) ⊆ f(G2)` when policy is fixed, adding no deny/role-hierarchy semantics.

This model applies specifically to a **scope-only allowlist mapper**. If policy has explicit denies or special ABAC rules, monotonicity may not hold, so test per defined semantics rather than imposing a false property.

### 25.3. Generating bad inputs

Property-based generators should produce:
- Strings with prefixes near `orders:read`;
- case permutations;
- tabs/newlines/commas and Unicode confusables;
- scope Collections mixing numbers/Maps/nulls;
- arrays with thousands of items;
- random/missing/wrong-type issuer/audience;
- exp seconds/milliseconds/overflow;
- overly long subject/client IDs;
- 100 concurrent differing requests;
- malformed AS JSON.

Bound generator input size/time so tests do not self-inflict memory DoS. No malformed data **may produce elevated authorities**.

### 25.4. Metamorphic tests

Reordering scopes in `orders:write orders:read` → authority set unchanged. Adding out-of-allowlist scopes → Orders privileges unchanged. Changing AS caller/issuer/audience context → requests must revalidate, never reusing principals from an old context.

## 26. Concurrency, context isolation, and test flakiness

### 26.1. SecurityContext must not leak across threads

If using a custom async executor or manually storing `SecurityContext` in ThreadLocal, test multiple requests/on reused threads:
- request A has `SCOPE_orders:write`;
- request B has only `SCOPE_orders:read`;
- request C is inactive/missing token.

Never observe A's write authority in B or C. Spring Security filter chains normally clear context, yet custom code can still leak.

### 26.2. Mock scope fixtures must be immutable

Tests running in parallel must not mutate a shared principal's `Map<String,Object>` or `List<GrantedAuthority>`. Construct fresh fixtures per test, avoiding static `SecurityContextHolder` caches. Clean up state in `@AfterEach` when setting SecurityContext manually.

### 26.3. Clock and expiry

Use `Clock.fixed`/controllable tickers instead of long `Thread.sleep`. Test `now==exp`, `now>exp`, missing `exp`, and expired cache separately. HTTP contract tests may use `Instant.now().plusSeconds(300)` in short tests yet still must verify timezone/clock skew for production policy.

### 26.4. Mappings and concurrency

Mappers should be stateless or use immutable configuration only. Never mutate `expectedAudience`/allowlist fields from an HTTP request and reuse a singleton bean; that can cause request A to grant authorities using B's policy.

### 26.5. Load/capacity testing

When many random opaque tokens arrive, cache miss rates spike and the AS faces overload; test admission, rate limits, AS caller quotas, bounded retries, and max in-flight. **Never resolve overload by giving unverified tokens a default authority**.

## 27. Privacy and telemetry when testing mapping

Metadata fields can be sensitive: `sub`, `client_id`, `username`, `jti`, `scope`, tenant IDs, and `cnf`. The test harness must not introduce new data leaks.

### 27.1. Do not log raw tokens or full Authentication

Avoid:
- Raw `Authorization: Bearer ...`.
- Introspection POST body `token=...`.
- AS caller `Authorization: Basic ...`.
- Full `OAuth2AuthenticatedPrincipal`.
- HMAC token fingerprint as a metric label.
- DPoP proof/jti or certificate body in logs.
- AS error stack traces dumping full HTTP headers.
- Redis keys/values containing raw tokens/PII.

### 27.2. Safe event log

```json
{
  "event": "oauth.authority_mapping",
  "resource_server": "orders",
  "result": "mapped",
  "authority_count": 1,
  "policy_version": "orders-v7",
  "source": "as_introspection",
  "request_id": "req-618"
}
```

Do not log exact tokens/sessions/subject IDs into high-cardinality metrics; if incident identity auditing is needed, use a **protected audit store** with retention/access policies.

### 27.3. Metrics

| Example metric | Safe labels | Purpose |
| --- | --- | --- |
| `oauth_authority_mapping_total` | RS, policy, outcome | Success/reject |
| `oauth_authority_mapping_reject_total` | RS, reason enum | Missing/scope type/context errors |
| `oauth_as_introspection_total` | AS alias, caller alias, verdict category | Active/inactive/error |
| `oauth_as_introspection_latency_seconds` | AS alias, RS | p95/p99 |
| `oauth_scope_denied_total` | Route group | Insufficient authority |
| `oauth_domain_denied_total` | Resource group | Owner/tenant checks |
| `oauth_sender_proof_denied_total` | Proof type/reason | mTLS/DPoP mismatch |
| `oauth_cache_stale_rejected_total` | RS, tier | TTL/exp enforcement |
| `oauth_revoke_lag_seconds` | Region, RS | Revoke commit → deny |
| `oauth_introspection_inflight` | RS | AS load |

### 27.4. Testing redaction

Send synthetic marker `SYNTHETIC_TEST_BEARER_MARKER` (not a production token) through test AS/RS and verify logs/CI artifacts **contain no marker**. Do not print full logs containing secrets to stdout on test failures; report safe file paths/reasons for authorized investigators.

## 28. Matrix of 80 authority mapping test scenarios

This table lists **test requirements to implement**, not implying 80 automated tests have already been run. In CI, each ID needs a test name, verification tier (unit/contract/MockMvc/E2E/chaos), expected, actual, owner, and evidence. Cases in the table should use synthetic tokens and deterministic fixtures.

| # | Test scenario | Mandatory assertion |
| ---: | --- | --- |
| 1 | AS `active:true`, Orders scope `orders:read` | Only `SCOPE_orders:read` |
| 2 | AS `active:true`, Orders scope `orders:write` | Only `SCOPE_orders:write` |
| 3 | AS `active:true`, both read and write | Exact two authorities |
| 4 | `orders:read` repeated twice | Authority set grants no extra privilege |
| 5 | Scope read/write order reversed | Authority outcome unchanged |
| 6 | `orders:reader` | Does not grant read |
| 7 | `orders:read-extra` | Does not grant read |
| 8 | `ORDERS:READ` | Does not auto-lowercase to read |
| 9 | `orders:read,orders:write` | Does not auto-split on commas |
| 10 | `orders:read` plus `payments:approve` | Does not map payment permission to Orders |
| 11 | Scope missing `null` | No default read/write |
| 12 | Scope empty `""` | Grants no authority |
| 13 | Scope whitespace-only | Grants none and handled per parser policy |
| 14 | Scope contains tab/newline delimiter | Reject if Orders contract allows ASCII spaces only |
| 15 | Standard RFC 7662 Scope String | Parsed into scope tokens |
| 16 | Scope Collection from AS adapter | Parsed per adapter contract |
| 17 | Scope Collection containing Integer | Reject malformed |
| 18 | Scope is Map/Object | Reject |
| 19 | Scope is Boolean | Reject |
| 20 | Very long scope/thousands of elements | Bounded input; no privilege escalation |
| 21 | Scope contains Unicode confusable | Never normalizes to a trusted scope |
| 22 | Scope `ROLE_ADMIN` | Does not create Spring `ROLE_ADMIN` |
| 23 | Scope `admin` | Does not auto-create `ROLE_ADMIN` |
| 24 | Scope `orders:*` | Does not infer write when wildcard is undefined |
| 25 | Delegate principal has `ROLE_ADMIN` | Mapper does not copy outside allowlist |
| 26 | Delegate has `SCOPE_payments:approve` | Not copied to Orders |
| 27 | Client sends `X-Role: ADMIN` | Header grants no authority |
| 28 | Client sends `X-Scopes: orders:write` | Not used as AS scope |
| 29 | Active token right issuer | Eligible for mapping after other checks |
| 30 | Active token wrong issuer | Reject before mapping |
| 31 | `iss` missing when contract requires | Reject |
| 32 | Same token string in two AS contexts | No cross-issuer principal/cache |
| 33 | Active token right `aud=orders-api` | Eligible for Orders mapping |
| 34 | Active token only `aud=billing-api` | Reject at Orders |
| 35 | `aud` Collection containing Orders | Exact audience membership |
| 36 | `aud` missing/wrong type | Reject per Orders contract |
| 37 | Multi-audience token | Check contract and scope per RS |
| 38 | Valid Orders scope yet Billing audience | Grant no Orders principal |
| 39 | Future `exp` | Eligible if other checks pass |
| 40 | `exp==now` | Reject |
| 41 | Past `exp` | Reject |
| 42 | `exp` missing per Orders contract | Reject |
| 43 | `exp` Unix seconds on AS wire | Normalized accurately |
| 44 | `exp` milliseconds interpreted as seconds | Test catches it |
| 45 | `exp` wrong type String/Map | Contract reject |
| 46 | Future `nbf` in profile requiring nbf | Reject |
| 47 | AS HTTP 200 `active:true` | Verified candidate mapped |
| 48 | AS HTTP 200 `active:false` | No authenticated principal |
| 49 | AS HTTP 200 missing `active` | Protocol reject |
| 50 | AS HTTP 200 `active:"true"` String | Reject |
| 51 | AS HTTP 401 wrong caller credentials | Map no authorities |
| 52 | AS HTTP 403 caller not allowed to introspect | Map none/leak no metadata |
| 53 | AS HTTP 429 | Create no authorities from error |
| 54 | AS HTTP 503/timeout | Fail closed if lacking fresh evidence |
| 55 | AS malformed JSON | Create no principal |
| 56 | AS TLS peer hostname mismatch | Transport reject |
| 57 | AS redirect to untrusted host | Do not send token/secret |
| 58 | HTTP form encoding request with `+&=` chars | Send token properly |
| 59 | Client header `X-Issuer` choosing AS | No SSRF/token exfiltration |
| 60 | MockMvc `opaqueToken().authorities(read)` | GET read policy passes if right owner |
| 61 | MockMvc read scope calling POST write | 403 due to missing authority (valid CSRF) |
| 62 | MockMvc write scope calling POST write | Scope check passes, domain policy still runs |
| 63 | `with(opaqueToken())` passes yet AS not called | Do not claim introspection coverage |
| 64 | `@WithMockUser` passes yet mapper bypassed | Do not claim OAuth scope mapping |
| 65 | Real Bearer header + AS active read | Mapper runs and authorities accurate |
| 66 | Real Bearer header + AS inactive | Protected route 401/no side effects |
| 67 | Missing Bearer header on protected route | 401, catches `permitAll` |
| 68 | HTTP 403 due to CSRF | Do not confuse with missing scope |
| 69 | Method `@PreAuthorize(read)` with read token | Allows method call if proxy active |
| 70 | Method `@PreAuthorize(write)` with read token | Denies and zero write side effects |
| 71 | Self-invocation bypasses method advice | Regression test catches |
| 72 | Token has right authority yet wrong tenant | Domain authorization denies |
| 73 | Client Credentials workload token on user-only route | Reject per token profile |
| 74 | User token on workload-only route | Reject per token profile |
| 75 | mTLS-bound token with wrong certificate | Request-level proof rejects |
| 76 | DPoP-bound token wrong `ath`/replayed `jti` | Request-level proof rejects |
| 77 | Cached v7 scope policy used after v8 rollout | Do not reuse stale mapped authorities |
| 78 | Cache expires/AS down or revoked | Create no authority from stale evidence |
| 79 | Two requests write then read on reused thread | No write authority leak |
| 80 | Logs/metrics/CI contain raw bearer/HMAC fingerprint | Privacy test fails |

### 28.1. Prioritizing release gates

**P0 (mandatory before release):** active true/false, exact scope mapping, no elevation, issuer/audience/exp, protected routes without token, real Bearer tests, AS-unavailable fail-closed, and no credential leaks.

**P1 by system:** method security/role hierarchy, workload profiles, cross-RS isolation, cache policy version/revocation, DPoP/mTLS proofs, concurrency, and AS caller privacy.

**P2 extended:** large property-based fuzzing, multi-region fault injection, load/stress, mutation testing, and deep observability. For payment/high-risk APIs, some P1/P2 items become P0 blockers per security policy.

### 28.2. Test matrix does not mean tests have run

Each ID requires a `NOT_IMPLEMENTED`, `PASS`, or `FAIL` status grounded in **test execution evidence**. This Markdown file is instructional documentation, not a substitute for CI output or production quality certification.

### 28.3. Exact denial conditions

A 403 on POST can result from CSRF, missing scope, or domain policy. Unit scope mapper tests should assert exact Sets; HTTP scope tests must keep CSRF and object ownership valid; domain tests must have the right scope yet wrong owner. Otherwise, the suite can stay “green” even when the mapper never ran.

## 29. Gherkin: scopes mapped accurately, excess permissions blocked

```gherkin
Feature: Spring Security authority mapping từ opaque token introspection

  Scenario: Orders read token chỉ có read authority
    Given AS xác minh token T active cho orders-api
    And AS trả scope orders:read, issuer đúng, expiry tương lai
    When Spring Security introspect T qua Bearer request thật
    Then Authentication có đúng SCOPE_orders:read
    And Authentication không có SCOPE_orders:write
    And Authentication không có ROLE_ADMIN

  Scenario: Scope gần giống không được tạo read authority
    Given AS xác minh T active với scope orders:reader
    And T có issuer, audience, expiry hợp lệ
    When RS map authorities
    Then RS không tạo SCOPE_orders:read
    And GET Orders endpoint yêu cầu read phải bị từ chối

  Scenario: Unknown scope không thay privilege của Orders
    Given T active có scope payments:approve
    And audience vẫn là orders-api để isolate scope check
    When RS map verified scopes theo Orders policy
    Then RS không tạo SCOPE_orders:write
    And RS không tạo ROLE_ADMIN

  Scenario: Active token sai audience bị chặn trước mapping
    Given AS trả active true và scope orders:read cho T
    And aud chỉ có billing-api
    When T đến Orders API
    Then Orders từ chối credential
    And không tạo Orders authorities

  Scenario: Missing scope không tự cấp quyền
    Given AS trả active true và không có scope
    And issuer, audience, expiry vẫn hợp lệ
    When Orders xử lý T
    Then không có SCOPE_orders:read hay SCOPE_orders:write
    And route yêu cầu read bị deny

  Scenario: Token active false không thể tạo principal
    Given AS HTTP 200 trả active false
    When client gọi protected Orders endpoint với T
    Then không có authenticated principal
    And handler nghiệp vụ không chạy

  Scenario: AS đang down không được cấp default role
    Given AS trả HTTP 503
    And không có fresh token evidence trong cache
    When client gửi T với Authorization Bearer
    Then RS không tạo ROLE_USER hoặc SCOPE_orders:read
    And protected operation không chạy

  Scenario: MockMvc opaqueToken helper không kiểm AS mapping
    Given test sử dụng opaqueToken post processor có SCOPE_orders:read
    When route GET Orders được chấp nhận
    Then kết quả chỉ chứng minh route authorization với synthetic authority
    And suite riêng vẫn kiểm Bearer HTTP và AS introspection thật

  Scenario: Method security chặn write khi chỉ có read scope
    Given token T chỉ có SCOPE_orders:read
    And Spring method security đã được bật
    When request đi qua service có PreAuthorize yêu cầu SCOPE_orders:write
    Then method call bị từ chối
    And không có DB write

  Scenario: Read scope không cho đọc order của tenant khác
    Given AS active và T có SCOPE_orders:read
    And order 123 thuộc tenant không hợp lệ với subject T
    When client gọi GET /api/orders/123
    Then domain authorization từ chối
    And không trả dữ liệu order

  Scenario: Bound token không thể bỏ request proof
    Given AS trả active true với scope payments:approve và cnf metadata
    And current request thiếu mTLS certificate hoặc DPoP proof hợp lệ
    When Billing xử lý token
    Then sender-proof verifier từ chối
    And cached scope authority không làm request được chấp nhận

  Scenario: Cache policy version đổi không tạo quyền cũ
    Given positive token cache chứa authorities đã map ở policy orders-v7
    And Orders đã triển khai policy orders-v8
    When T đến Orders v8
    Then RS không reuse cached authorities v7 trái policy hiện hành
    And T được revalidate hoặc remap an toàn

  Scenario: Không rò quyền từ request trước
    Given request A đã được cấp SCOPE_orders:write
    When request B với token chỉ có orders:read chạy trên reused thread
    Then request B không có SCOPE_orders:write
    And current Authentication chỉ thuộc request B

  Scenario: Log không chứa token hoặc principal đầy đủ
    Given client gửi synthetic access token marker
    When AS và RS xác minh scope và cấp đúng authority
    Then logs và metrics chỉ ghi safe outcome/route/policy
    And không chứa raw token, caller secret hoặc full principal
```

These scenarios are **not yet executable tests** without step definitions, AS stub/test instance, Spring context, fixtures, clock control, and assertions. When turning into automated tests, clearly document whether “scope input” comes from a **verified AS response** or solely a mock principal.

## 30. Case study: Orders / Billing / Reports

**Simulated system:**
- AS at `https://auth.example.test` supports RFC 7662 and RFC 7009.
- Orders API: audience `orders-api`; scopes `orders:read`/`orders:write`.
- Billing API: audience `billing-api`; scopes `payments:read`/`payments:approve`; approval endpoint requires bound tokens.
- Reports API: audience `reports-api`; scopes `reports:read`/`reports:export`; Client Credentials workload profile.
- Each RS has its own introspection caller identity, policy version, and schema.

### 30.1. A — Orders user token read

AS returns `active:true`, right issuer, Orders audience, `scope=orders:read`, future exp. Mapper produces **only `SCOPE_orders:read`**; GET on an order belonging to the user's tenant passes. If the request tries POST write, it denies.

**Test oracles:** AS HTTP response, resulting `GrantedAuthority` Set, HTTP authorization, and domain ownership. Never assert GET 200 alone.

### 30.2. B — Lookalike read scope

Active token has `scope=orders:reader`. If the mapper uses `String.contains("orders:read")`, GET may pass wrongly. Exact-equality unit tests, real AS Bearer tests, and negative controls must catch this bug.

### 30.3. C — Billing token sent to Orders

Token has `aud=billing-api` and `scope=payments:approve`. Orders rejects prior to mapping, even if AS returns `active:true`. Never use a shared `token→principal` cache letting `SCOPE_payments:approve` be interpreted as Orders permissions.

### 30.4. D — Scope changes yet stale cache remains

AS or role policy withdraws `orders:write`; one Orders pod still has a cached principal from version v7. Test cache version/TTL/revocation lag; writes must deny after the permitted freshness boundary. If AS token scopes are immutable, revoke the token and issue a new one per model rather than assuming AS modifies scopes live.

### 30.5. E — Billing bound approval

AS returns `active:true, scope=payments:approve` and `cnf`. Billing must verify the certificate/proof on the **current request**, rather than merely mapping `SCOPE_payments:approve` from cached metadata and executing payouts. Test missing/cert mismatch/DPoP replay and zero-payment side effects.

### 30.6. F — Reports workload token

Reports batch has `client_id=reports-worker`, `scope=reports:export`. The token does not automatically get human `ROLE_USER`. Mapper per Reports profile permits `SCOPE_reports:export`, yet user-only routes must not accept machine tokens unless policy allows.

### 30.7. G — AS outage

AS returns HTTP 503 with no fresh verified cache. Never create a principal with `ROLE_USER` or default `SCOPE_*`. Fail closed with zero side effects; audit `as_unavailable` separately from `active:false`.

### 30.8. Acceptance criteria

- Verified scopes map accurately without auto-granting extra authorities.
- Issuer/audience/exp/profile checked prior to mapping.
- AS `active:false`/unavailable creates no successful Authentication.
- HTTP and method security consume exact `SCOPE_*`.
- Domain tenant/object permissions remain independent.
- No improper cross-RS authority/cached principal reuse.
- Cache expiry/policy version/revoke lag meet risk SLOs.
- mTLS/DPoP proofs are never bypassed.
- No token/PII/caller credential leaks in telemetry.
- Unit, HTTP contract, and real Bearer E2E tests provide accurately scoped evidence.

## 31. Anti-patterns when testing authority mapping

| Anti-pattern | Why dangerous | Test/remediation |
| --- | --- | --- |
| Asserting only that desired authority **is present** | Excess authorities may exist | Assert exact Set |
| Using `String.contains("orders:read")` | `orders:reader` also matches | Exact scope tokens |
| Auto-lowercasing all scopes | Merges distinct-semantics grants | Case-sensitive match |
| Arbitrarily splitting scopes by comma | Creates grants AS never issued | Contract-specific parser |
| Scope `admin` auto-becomes `ROLE_ADMIN` | Privilege escalation | Explicit verified RBAC mapping |
| `active:true` token auto-becomes `ROLE_USER` | Grants unissued permissions | No implicit roles |
| Copying all `getAuthorities()` from untrusted delegate | Role injection | RS allowlist/projection |
| Email/username containing “admin” creates role | Attribute spoofing | Grant source verification |
| Taking `X-Roles`/`X-Scopes` from client | Untrusted input | Ignore/reject |
| `client_id` treated as human `sub` | Identity confusion | Profile-aware mapping |
| Workload token auto-gets `ROLE_USER` | Machine→user privilege confusion | Workload policy |
| Treating `hasRole("orders:read")` equal to `hasAuthority("SCOPE_orders:read")` | Wrong prefix | Test Spring authorization semantics |
| RoleHierarchy lets write imply from read | Privilege escalation | Hierarchy policy review + tests |
| Skipping issuer validation | Cross-AS substitution | Trusted issuer check |
| Skipping audience validation | Cross-RS substitution | Exact aud check |
| Skipping expiry check | Expired tokens accepted | Fixed-clock boundary tests |
| Treating HTTP 200 introspection as active | 200 can be `active:false` | Boolean active test |
| AS 503 mapped to default read authority | Fail-open | Fail closed |
| Production fake introspector returning principal for any token | Authentication bypass | Runtime AS-backed delegate |
| Calling `with(opaqueToken())` an “AS integration test” | Skips introspection | Real Bearer HTTP tests |
| Calling `@WithMockUser` a “scope mapping test” | Mock roles not from AS | Test within proper scope |
| `permitAll` route making mock tests always green | Auth untested | Negative no-token test |
| HTTP 403 from CSRF called scope denial | False test confidence | Isolate CSRF/scope |
| `@PreAuthorize` test calling self-invocation | Method advice may skip | Proxy-aware service test |
| Checking controller only, skipping method policy | Missing defense layer | Method-security integration |
| Cached authorities lacking policy version | v7 grants used in v8 | Invalidation/remapping |
| Infinite positive cache TTL | Revoke/expiry bypass | Absolute freshness |
| Token-only Redis cache shared across RSs | Cross-audience authorities | Scoped HMAC key/ACL |
| Reusing cached `proof_verified` | DPoP/mTLS bypass | Per-request proof |
| SecurityContext not cleared in async code | Cross-request authority leak | Concurrency tests |
| Logging full Authentication/principal | Token/PII leak | Minimal safe telemetry |
| HMAC token fingerprint used as metric label | Correlation/high cardinality | Safe enum labels |
| Not testing `active:false` | Fake delegates go undetected | AS contract negatives |
| Retrying inactive tokens continuously | AS load amplification | Do not retry verified inactive |
| Token spraying without limits | AS resource exhaustion | Rate/in-flight budgets |
| Counting code coverage only | Trust boundaries untested | Mutation/contract/chaos |
| No SLA for revoke/role updates | Unknown stale privilege window | End-to-end measurement |

### 31.1. Review rule

When reviewing a custom mapper, ask three questions first:

1. **Where did this authority come from?** If provenance cannot be traced to an AS scope or trusted role source, do not grant it.
2. **In which context is it usable?** Issuer, audience, RS caller, token profile, tenant, and mapping version must be pinned down.
3. **Is it still fresh?** Token expiry, AS revocation, cache deadlines, role/membership changes, and policy rollouts can make a previously valid authority stale.

## 32. Integrating authority-mapping tests into CI/CD

### 32.1. Tier 1 — Unit tests on every commit

Run:

1. String/Collection scope inputs, exact matches, and near-matches.
2. No default authority on missing scope.
3. No copying roles outside the allowlist from delegate.
4. Issuer/audience/exp/type/identity validations.
5. Pure cache TTL functions and key namespacing if present.
6. Property-based no-elevation and input bounds.
7. Deterministic clocks, independent of test order.

**Goal:** fast, deterministic, with failure messages clear enough to investigate.

### 32.2. Tier 2 — Spring Security/AS integration on pull requests

Run:

1. AS HTTP `active:true/false` contract, caller credentials.
2. RFC 7662 POST form encoding, AS 401/403/429/503/timeout.
3. Real Bearer header → introspector → mapped authority.
4. Spring `hasAuthority` GET/POST, 401/403.
5. `@PreAuthorize` and self-invocation guards when using method security.
6. Negative controls: no token, wrong audience, malformed scope, extra role.
7. Cache TTL/caller/audience/policy version tests when caching exists.
8. Redaction and CI artifact secret scanning.

**Do not** use `opaqueToken()` only and label the whole suite integration. Helper-based tests remain useful, yet a group passing through a real AS-backed delegate is essential.

### 32.3. Tier 3 — Staging E2E/chaos by risk

- Real AS issuance and revocation tests in a test environment.
- Measure revoke→RS denial, role/membership changes.
- Multi-RS/region and stale AS replica scenarios.
- DPoP/mTLS proof validation when profiles require.
- AS/Redis outages, token spraying, single-flight load.
- Cache/policy version/role hierarchy upgrade regressions.
- HTTP/TLS/proxy header spoofing tests.
- Monitoring/privacy contracts: no raw tokens, safe outcomes.

### 32.4. Test isolation and secrets

- Test-only AS caller credentials from secret manager/test env.
- Fresh synthetic tokens, never reusing production tokens.
- Controlled clocks, dynamic HTTP test ports, per-run Redis namespaces.
- Clean `SecurityContext` in tests with manual injection.
- Never configure WireMock to return `active:true` by default for any token.
- Never dump introspection POST bodies into CI artifacts on failure.
- Never fault-inject production AS/Redis without an approved procedure.
- Record CI `PASS` only after tests run; uncovered areas stay `NOT_COVERED`.

## 33. Runbook when misgranted permissions are reported

### 33.1. Common symptoms

- Token with `orders:read` only executes POST write.
- Token with `scope=orders:reader` still reads Orders.
- Billing token works at Orders.
- Inactive/expired token still carries `SCOPE_orders:write`.
- AS 503 yet app self-grants `ROLE_USER`.
- Workload token becomes a human principal.
- Request B receives `ROLE_ADMIN` or `SCOPE_orders:write` from request A.
- Policy changed yet cache retains authorities from the old version.
- DPoP/mTLS token still accepted when current proof is invalid.

### 33.2. Ordered investigation

1. Identify route/method, RS, policy version, region, and timestamp via safe identifiers; **never ask for real bearer tokens in tickets/chats**.
2. Inspect `SecurityFilterChain` ordering/`securityMatcher`, `permitAll`, and default-deny.
3. Check trusted AS endpoint, caller identity, HTTP `active` response, and metadata projection.
4. Check issuer/audience/exp/token profile prior to mapping.
5. Check normalized scopes and exact GrantedAuthority Set; never log full tokens/PII.
6. Check custom mappers, RoleHierarchy, `GrantedAuthorityDefaults`, AuthenticationProvider, converters, and test-only beans.
7. Check `@EnableMethodSecurity`, proxy/self-invocation, and method annotations.
8. Check tenant/object ownership/ABAC from the domain store.
9. Check cache `verifiedAt/cacheUntil`, policy version, AS replica consistency, and revocation event delivery.
10. If bound token, check proof/certificate of the **current request**, not a cached flag.
11. Reproduce with a synthetic AS test token and exact expected authorities.
12. Measure blast radius, revoke/disable tokens/grants/roles as needed, and store a redacted audit timeline.

### 33.3. Remediation without lowering security

- Revoke erroneous roles/permissions at the authoritative source and invalidate related caches/role projections.
- If tokens were compromised/revoked, act through authoritative AS revocation.
- If positive cache is stale, consider reducing/disabling TTL for affected resources **with AS capacity checks**.
- Never replace AS errors with fallback success principals.
- Never add `permitAll` or default `ROLE_USER` to restore availability.
- Never disable TLS hostname verification or AS caller auth to “fix” tests.
- Rerun real Bearer/AS HTTP suites, method security, and negative controls before rollout.
- If the incident spans multiple RSs/regions, measure actual denial across all regions, not just AS responses.

### 33.4. Rollback

Rollbacks must **preserve or tighten** issuer/audience/expiry checks, allowlists, and fail-closed behavior. If rolling back v8→v7, separate/invalidate cached v8/v7 authorities per policy. Never restore principal snapshots from Redis backups without evaluating expiry/revocation.

## 34. Pre-release checklist

### AS/trust and metadata

- [ ] AS introspection HTTP `active:true/false` tested with a real delegate.
- [ ] HTTP 200 active false creates no Authentication.
- [ ] AS caller authentication/authorization matches profile.
- [ ] AS 401/403/429/503/timeout/TLS errors create no fake authorities.
- [ ] Issuer/audience/exp checked before mapping.
- [ ] Scope String/Collection schemas tested per AS–RS contract.
- [ ] Never use raw tokens or issuer URLs self-declared by clients.

### Mapping and Spring Security

- [ ] `scope=orders:read` produces **exactly** `SCOPE_orders:read`.
- [ ] `scope=orders:write` produces **exactly** `SCOPE_orders:write`.
- [ ] `orders:reader`/`ORDERS:READ`/comma scopes are not normalized into read.
- [ ] Missing scope does not auto-create read/write.
- [ ] Unknown/malformed scopes grant no permissions outside allowlist.
- [ ] `ROLE_ADMIN` from client headers/usernames/unknown claims is not copied.
- [ ] `hasAuthority` vs `hasRole`/`RoleHierarchy` semantics tested explicitly.
- [ ] `@PreAuthorize` method checks run through Spring proxy where applicable.
- [ ] SecurityFilterChain matcher/ordering has negative no-token tests.
- [ ] `opaqueToken()`/`@WithMockUser` tests are labeled as mocked coverage.
- [ ] Real Bearer HTTP mapping integration test exists.
- [ ] 401/403 accurately distinguished by cause (scope/CSRF/domain).
- [ ] Protected handlers/DB side effects do not execute on denial.
- [ ] Domain tenant/order ownership still verified independently.

### Time/cache/profile

- [ ] `exp==now`/expired/missing expiry tested per contract.
- [ ] Positive cache TTL does not exceed exp/risk/AS bounds.
- [ ] L1/L2 keep absolute deadlines, no sliding refreshes.
- [ ] Cache key/caller/audience/policy version separated per RS.
- [ ] Policy/role changes invalidate/remap cached authorities.
- [ ] AS outage + expired cache always fails closed.
- [ ] Revoke enforcement lag has SLO and E2E tests.
- [ ] User and workload token profiles separated properly.
- [ ] DPoP/mTLS bound tokens have request proof verification tests.
- [ ] Async requests leak no SecurityContext/authorities.

### Test engineering/privacy

- [ ] Test fixtures are synthetic and clocks deterministic.
- [ ] Unit, AS contract, MockMvc, and E2E labeled accurately.
- [ ] Negative controls and property-based no-elevation exist.
- [ ] CI uses no production access tokens/secrets.
- [ ] Logs/metrics/CI artifacts expose no bearer tokens/PII.
- [ ] AS/Redis/token spraying fault/load scenarios tested per risk.
- [ ] Spring Security/version upgrades have regression tests.
- [ ] Release gates, runbook, and rollback have clear owners.
- [ ] Mark PASS only with execution evidence.

## 35. Self-check questions

1. By what mechanism do opaque tokens verify state with the AS?
2. How does `active:true` differ from `GrantedAuthority`?
3. What authority String does `scope=orders:read` usually produce in Spring Security?
4. How does `hasRole("ADMIN")` differ from `hasAuthority("SCOPE_orders:read")`?
5. Why should tests assert the **exact Set** of authorities?
6. Should `orders:reader` map to `SCOPE_orders:read`?
7. Is `ORDERS:READ` automatically equivalent to `orders:read`?
8. Should comma-separated scopes be split automatically into two grants?
9. Should missing scope grant default read?
10. Can `active:true` with Billing audience be used at Orders?
11. Why are issuer checks needed when multiple ASs exist?
12. Is `exp==now` still valid under the Orders contract?
13. `scope` is optional per RFC 7662, yet how might an app require it?
14. Why not copy `ROLE_ADMIN` from a synthetic delegate principal?
15. What is a trusted source for adding `ROLE_ORDERS_MANAGER`?
16. Is client header `X-Role` trustworthy for granting authorities?
17. Why isn't `client_id` automatically a human user ID?
18. What profiles must be tested for user tokens vs workload Client Credentials tokens?
19. How can a fake `OpaqueTokenIntrospector` hide active-validation vulnerabilities?
20. What can the `opaqueToken()` post-processor test, and what can it not?
21. Does `@WithMockUser` run AS introspection?
22. How to prove an AS HTTP POST actually occurred?
23. Why can HTTP 200 introspection still be inactive?
24. Does AS 401 from wrong RS caller secret prove the user token is inactive?
25. What should AS HTTP 503 lead to in authority mapping?
26. Why is a negative test without Authorization needed on protected routes?
27. How does POST 403 from CSRF differ from 403 from missing scope?
28. Does Spring Security `@PreAuthorize` work on self-invocation?
29. When is `@EnableMethodSecurity` required?
30. How can RoleHierarchy alter effective privileges?
31. Does having the right authority guarantee order ownership?
32. Are tenant membership changes reflected in AS `active`?
33. What does a mapped-authorities cache need during a policy v7→v8 rollout?
34. Why must cached active never live past `exp`?
35. How do stale AS replicas after revocation affect authorities?
36. How does a stale-fill race happen?
37. Do DPoP/mTLS tokens need proof on every request?
38. Why doesn't `introspect(String token)` automatically verify the current certificate/proof?
39. Does an HMAC cache key protect Redis value integrity by itself?
40. Why avoid logging HMAC token fingerprints in metrics?
41. How is the no-elevation property written for a scope-only mapper?
42. Why shouldn't adding an unrelated scope grant extra Orders permissions?
43. What must tests for malformed `scope` objects ensure?
44. How can concurrency cause SecurityContext to leak permissions?
45. Which fixture fields should wrong issuer/audience tests keep valid?
46. What should be measured besides cache hit ratio to evaluate security?
47. Which test layers must rerun when upgrading Spring Security?
48. Does a 403 status code alone prove scope denial?
49. During a misgranted-privilege incident, what must a rollback never do?
50. What constitutes a safe and thorough authority-mapping test suite?

## 36. Takeaways

**Authority mapping is the boundary between an AS-verified token and the actions Spring Security permits at the Resource Server.** An `active:true` opaque token does not mean just any permission is granted. Spring typically represents OAuth scopes with `SCOPE_*` authorities; custom mappers must ensure authorities originate strictly from **verified grants** and the **RS's own policy**.

Invariants:

- `active:true` is merely one verification condition; issuer/audience/expiry/profile must also hold.
- `scope` needs exact token matching, no substring/case-folding/assumed wildcards.
- Assert the **entire authority set**, including permissions that **must not** be created.
- Never copy `ROLE_ADMIN`/cross-RS scopes/roles from sources not verified by the AS or an authoritative RBAC system.
- `hasAuthority("SCOPE_orders:read")` differs from `hasRole("ADMIN")`, and method security must be tested separately.
- `opaqueToken()` and `@WithMockUser` help test synthetic authorization, without proving runtime AS-backed mapping.
- Real Bearer HTTP + AS contract tests prove `active:true/false` tokens are handled accurately.
- AS timeouts/503 or expired caches must never construct fallback success principals.
- Authority caches must enforce absolute expiry, audience/caller isolation, and mapping policy versions.
- Valid scope grants do not replace per-request tenant/owner/object checks or DPoP/mTLS proofs.
- Logs and CI must never leak raw bearer tokens, caller secrets, or PII.

```text
Client Bearer opaque token T
    -> trusted AS RFC 7662 introspection
    -> active:true? otherwise reject
    -> issuer/audience/exp/profile validations
    -> normalize AS verified scopes
    -> intersect with RS allowlist and policy version
    -> create minimal SCOPE_* GrantedAuthorities
    -> Spring Security HTTP/method authorization
    -> tenant/object policy + request sender proof
    -> protected operation OR deny
```

**A successful test does not just see the desired permissions; it proves no permissions were granted beyond verified evidence and permitted policy.**

### Standards and references

**OAuth, scopes, and token security:**

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, metadata, scope, RS caller, and caching considerations.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): scope syntax, grants, and access tokens.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer requests, `invalid_token`, `insufficient_scope`.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking tokens/grants before expiry.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource/audience restrictions.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): certificate-bound proofs.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): `cnf.jkt`, proofs, `ath`, `jti`.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth security BCP.

**Spring Security, testing, and RBAC:**

- [Spring Security Reference — Servlet OAuth2 Resource Server, Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): introspection and scope authorities.
- [Spring Security Reference — Testing OAuth 2.0](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): MockMvc `opaqueToken()` test helper.
- [Spring Security Reference — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): `hasAuthority`/`hasRole`.
- [Spring Security Reference — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): `@PreAuthorize`, proxy behavior.
- [Spring Security Reference — Authentication Architecture](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html): `Authentication`, `GrantedAuthority`, and `SecurityContext`.
- [Spring Boot Reference — Spring Security](https://docs.spring.io/spring-boot/reference/web/spring-security.html): configuration/auto-configuration.
- [JUnit 5 User Guide](https://junit.org/junit5/docs/current/user-guide/): unit tests and assertions.
- [WireMock — Request Matching](https://wiremock.org/docs/request-matching/): AS HTTP contract stubs and request verification.
- [OWASP API Security Top 10 2023](https://owasp.org/API-Security/editions/2023/en/0x11-t10/): broken object-level authorization.

*Tokens, issuers, endpoints, scopes, code, SLOs, test cases, and policy versions are examples. Before production, verify the AS–RS contract, Spring Security version, implement and run real tests, and complete the STEP 6 domain Content QA/refactor round. STEP 4 only authors the Markdown lesson for the assigned topic.*
