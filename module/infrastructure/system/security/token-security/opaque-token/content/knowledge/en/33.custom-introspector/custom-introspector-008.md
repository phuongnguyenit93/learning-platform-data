# Adding Principal Attributes

**Chapter:** Custom introspector  
**Lesson:** Adding Principal Attributes  
**Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN

This lesson guides how to **add controlled attributes to `OAuth2AuthenticatedPrincipal`** when a Spring Security Resource Server receives an **opaque access token** and verifies the token via **OAuth 2.0 Token Introspection (RFC 7662)**. The goal is not just writing `attributes.put(...)`, but answering: **where does the attribute come from, is it trusted, which identity is it bound to, what is it used for, and could it unintentionally become access permission or sensitive data?**

Module context: **Authorization Server (AS)** manages the opaque token lifecycle; **Resource Server (RS)** uses introspection to learn whether the token is active, along with its scope, audience, expiry, and metadata that the AS permits it to see. Spring Security converts the result into a principal/authorities before applying authorization. Adding principal attributes is a **post-verification data enrichment operation**, not a way to replace the AS, mint new scopes, or bypass revocation checks.

> **Principle:** only place a value into the principal when the provider has authority over that value, the identity is accurately linked, and adding the attribute **does not create ungranted privileges**. If an attribute is required to grant access but cannot be verified, you must **deny or withhold that access**, never “default admin”.

**Version scope:** Java 17+ examples use Spring Boot 3.x / Spring Security 6.x Servlet Resource Server configuration style. Some implementation names, constructors, or DSLs may differ across versions; always check the Javadoc of the actual dependency set. Examples use **synthetic** AS/URL/token/identity values and contain no production credentials.

## Objectives After This Lesson

1. Distinguish `principal`, `attributes`, `authorities`, `credentials`, OAuth `scope`, and business authorization.
2. Understand the exact insertion point of a custom `OpaqueTokenIntrospector` in the opaque token verification path.
3. Classify attributes **verified by the AS**, **derived by the RS from verified data**, **returned by a trusted internal source**, and **self-asserted by the client**.
4. Implement the decorator `delegate.introspect(token) → validate → enrich → project → new principal`.
5. Protect fields `iss`, `sub`, `client_id`, `aud`, `exp`, `scope`, `cnf` from unauthorized overwrite.
6. Add fields such as `app:tenant_id`, `app:account_tier`, `app:policy_version` with clear data types and lifecycles.
7. Read principal attributes from controllers and method/service policies without turning a claim into an over-privileged authority.
8. Handle lookup failures, caching, revocation, identity mapping, multi-tenant, PII, and observability fail-closed.
9. Write unit/integration/MockMvc tests and govern Spring Security upgrades.

---

## 1. Why Add Principal Attributes?

An introspection response only contains **token metadata that the AS knows and is permitted to disclose**. The RS application may need additional **domain-specific** context.

For example, the Orders API receives a token:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "sub": "orders-subject-741",
  "client_id": "web-orders",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1893456900
}
```

Orders wants to return results scoped by tenant, but the AS **does not manage business tenant membership**. Trusted data may reside in Orders' **Tenant Directory**:

```text
(issuer=https://auth.example.test, sub=orders-subject-741)
    -> tenant_id = tenant-12
    -> account_tier = standard
    -> membership_revision = 91
```

A custom introspector can build a new principal:

```text
principal.name                   = orders-subject-741
principal.attributes["iss"]      = https://auth.example.test
principal.attributes["sub"]      = orders-subject-741
principal.attributes["aud"]      = [orders-api]
principal.attributes["scope"]    = orders:read
principal.attributes["exp"]      = ...
principal.attributes["app:tenant_id"]    = tenant-12
principal.attributes["app:account_tier"] = standard
principal.attributes["app:policy_version"] = 91

principal.authorities            = [SCOPE_orders:read]
```

**Key distinction:** `app:tenant_id` comes from an authoritative Directory, **not because the AS granted a new scope**. The decision to access an order must still check subject/tenant/object according to policy.

### 1.1. Practical Needs for Adding Attributes

- **Verified** tenant identifier to look up data by tenant.
- Identity type: `user` or `workload` to select the appropriate policy.
- Internal account ID via a stable mapping from issuer/subject.
- Local policy revision for cache checking and auditing.
- **Non-sensitive** feature eligibility for business logic, if the source is trusted and has a contract.
- Resource-scoped subject reference to reduce cross-service PII correlation.
- Bounded organization membership summary, if truly needed at the RS.

### 1.2. What Not to Do

- Copy `X-Tenant-ID` or `X-Role` into a trusted principal without verification.
- Add `role=ADMIN`/`SCOPE_orders:write` because an endpoint needs that permission.
- Replace `sub` with an ID sent by the request client or use an unverified email as the identity key.
- Mark a token active merely because the Directory returned a membership.
- Store the raw access token or RS introspection secret in attributes.
- Attach a full user profile to the principal “just in case”.
- Default `tenant_id=public` or `tier=premium` when a lookup returns an error, if the value affects authorization.

## 2. Token Path and Where the Custom Introspector Participates

```mermaid
flowchart TD
    C["OAuth Client"] -->|"Authorization: Bearer T"| BF["BearerTokenAuthenticationFilter"]
    BF --> MANAGER["AuthenticationManager / ProviderManager"]
    MANAGER --> PROVIDER["OpaqueTokenAuthenticationProvider"]
    PROVIDER --> CUSTOM["EnrichingOpaqueTokenIntrospector"]
    CUSTOM --> BASE["AS-backed OpaqueTokenIntrospector"]
    BASE -->|"POST /introspect"| AS["Trusted Authorization Server"]
    AS --> TS[("Token & Grant State")]
    TS --> AS
    AS -->|"active + token metadata"| BASE
    BASE --> VERIFIED["Verified OAuth2AuthenticatedPrincipal"]
    VERIFIED --> CHECK["Validate issuer, audience, expiry & profile"]
    CHECK -->|"Trusted issuer + subject"| DIR["Tenant Directory / policy source"]
    DIR --> ENRICH["Add app:* attributes, preserve identity"]
    ENRICH --> PRINCIPAL["New minimal OAuth2AuthenticatedPrincipal"]
    PRINCIPAL --> PROVIDER
    PROVIDER --> CTX["BearerTokenAuthentication / SecurityContext"]
    CTX --> AUTHZ["Scope + tenant + object authorization"]
```

The safe order is:

1. The filter receives the Bearer credential.
2. The manager/provider selects how to verify the opaque token.
3. The **delegate introspector** authenticates the RS caller with the AS, sends the token, requires `active:true`, and obtains a principal.
4. The wrapper checks required issuer/audience/expiry/binding profile.
5. The wrapper determines the **authoritative identity key**.
6. The wrapper reads the exact business attributes from a **trusted service** with least-privilege access.
7. The wrapper creates a **new principal** containing required metadata and enriched attributes, with authorities not exceeding AS grants.
8. Spring creates a successful `Authentication`, and then the authorization layer checks route/method/object.

**Do not look up the Directory before verifying the token is active:** doing so can leak identity existence, increase load, and open an enumeration vector from junk tokens.

## 3. The Interface and Objects to Distinguish

Abbreviated contract:

```java
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;

public interface OpaqueTokenIntrospector {
    OAuth2AuthenticatedPrincipal introspect(String token);
}
```

**Concepts:**

| Object | Meaning | Risk if confused |
| --- | --- | --- |
| `OpaqueTokenIntrospector` | Verifies the token and returns a principal from a trusted source | Turning domain lookup into a token verifier |
| `OAuth2AuthenticatedPrincipal` | Name, attributes, and authorities after verification | Treating attributes as a public profile |
| `DefaultOAuth2AuthenticatedPrincipal` | Implementation used to build a new principal | Creating an “active” principal before the delegate checks |
| `BearerTokenAuthentication` | `Authentication` representing a verified bearer token | Full serialization may expose credentials |
| `GrantedAuthority` | Permission Spring Security uses in authorization | Creating a new authority from a client-supplied field |
| `scope` | OAuth access token privilege verified by the AS | Confusing it with a local business role |
| `app:tenant_id` | RS attribute verified from a domain source | Using it as unconditional access permission |
| `AuthenticationManager` | Coordinates authentication providers | Mistaking it for the OAuth Authorization Server |
| `AuthorizationManager` | Makes permission decisions at route/method | Skipping ownership/tenant checks in the service |

**Attributes are not authorities.** An attribute `app:account_tier="premium"` is not automatically `SCOPE_payments:approve` and does not grant `ROLE_ADMIN`.

## 4. Attribute Provenance and Trust Levels

Before adding a field, build a **provenance** table.

| Source | Example | Can be placed in trusted principal? | Conditions |
| --- | --- | --- | --- |
| **Verified AS introspection** | `iss`, `sub`, `client_id`, `aud`, `scope`, `exp` | Yes, within contract | Delegate and AS caller auth are valid, `active:true` |
| **Deterministically derived from verified metadata** | `app:identity_kind` based on token profile | Yes, with clear policy | Do not infer grant type from ambiguous values |
| **Authoritative domain service** | `app:tenant_id` from Tenant Directory | Yes, after verifying linkage | Query by issuer+subject, ACL, consistency, TTL |
| **Fresh cache of a trusted source** | Membership revision 91 | Yes, within policy | Key/TTL/invalidations match trust context |
| **Public HTTP request** | `X-Tenant-ID`, `X-Role`, query `role=admin` | **Not directly** | Only input to verify against the principal |
| **Unsanitized proxy header** | `X-Verified-User`, `X-Client-Cert` | No | Only trust gateway assertions verified over a protected channel |
| **Cookie/browser local storage** | `preferredOrganization` | Not as security evidence | May serve as a selection, must check membership |
| **Profile lookup without provenance** | Email from a third-party service | Should not be used to grant access | Requires an identity binding/verification contract |

### 4.1. “Verified by AS” Does Not Mean All Claims Suffice for Access

The AS returns `sub`, `scope`, `aud`; it only knows identity and token grants. The RS needs a domain source if it wants to check `order.owner_id` or tenant membership. Do not use `client_id` as a human subject or use `sub` as an organization ID without a contract.

### 4.2. Provenance Should Be Clear via Key Namespacing

```text
AS namespace (giữ semantics OAuth):
    iss, aud, sub, client_id, scope, exp, iat, cnf

RS application namespace:
    app:tenant_id
    app:identity_kind
    app:account_tier
    app:membership_revision
```

The `app:*` key is an **illustrative internal convention**, not a standard OAuth key or a namespace automatically understood by Spring. Its advantage is avoiding overwriting a claim carrying semantics defined by the AS.

## 5. Base Metadata Must Not Be Arbitrarily Overwritten

Sensitive fields include:

- `active`: the AS determines token state; the wrapper must not change false to true.
- `iss`: identifies the issuer, not taken from user input.
- `aud`: restricts which resource server may receive the token.
- `exp`/`nbf`: token lifetime, must not be extended to keep cache.
- `sub`/`client_id`: identity binding; changing arbitrarily can cause account confusion.
- `scope`: AS-granted privileges; must not add missing scopes.
- `cnf`: binds the token to a certificate/public key; stripping it causes sender-constraint downgrade.
- `jti`: token identifier, potentially sensitive/correlatable; must not be altered and claimed that revocation is handled.

**Incorrect pattern:**

```java
Map<String, Object> attributes =
    new HashMap<>(verified.getAttributes());

attributes.put("scope", "orders:read orders:write"); // SAI!
attributes.put("sub", request.getHeader("X-User"));  // SAI!
attributes.put("exp", Instant.now().plusSeconds(3600)); // SAI!
```

**Appropriate pattern:** take validated metadata, place local claims under `app:*`, build a minimal projection, and only create permitted authorities from verified scopes.

### 5.1. Collision Is Not Just Name Duplication

A Java `Map.put("tenant_id", value)` looks harmless but can overwrite a `tenant_id` returned by the AS, while other services interpret it with a different meaning. Use a separate namespace, or **detect collisions and reject** if the system uses standardized extension claims.

### 5.2. Do Not Change `principal.name` Without Reason

`DefaultOAuth2AuthenticatedPrincipal` has a `name` separate from attributes. If you change `name` from `sub` to email or display name, downstream code may use `Authentication.getName()` as an authorization key and cause **identity confusion**. Keep `name` stable per contract; if a display name is needed, use a separate non-security field and avoid exposing PII.

## 6. Design the Use Case Properly Before Writing Code

Assume the **Orders API** uses:

- Trusted AS issuer: `https://auth.example.test`.
- Required token audience: `orders-api`.
- Verified `sub`: subject ID namespaced by issuer.
- Required `exp`: token has not expired.
- Scope `orders:read` or `orders:write` granted by the AS.
- Local Directory provides a **current tenant membership** and account tier; the primary model is **one active tenant per subject** to avoid ambiguous tenant selection.
- Custom introspector only accepts Bearer tokens without `cnf`; sender-constrained routes require a separate pipeline.
- Business service continues to verify the exact order owner/tenant.
- Directory unavailable on a tenant-required route → **do not grant access**, do not assume a default tenant.

### 6.1. Define the Data Contract

| Field | Authoritative source | Required? | Rules |
| --- | --- | --- | --- |
| `iss` | AS | Yes in example | Exact trusted issuer |
| `sub` | AS | Yes for example user flow | Nonblank, namespaced by issuer |
| `aud` | AS | Yes | Must contain `orders-api` |
| `exp` | AS | Yes | Instant or integer Unix seconds, must be in the future |
| `scope` | AS | Yes for scope-gated routes | Parse accurately, no elevation |
| `app:tenant_id` | Tenant Directory | Yes on protected Orders routes | Membership proof for `(iss, sub)` |
| `app:account_tier` | Tenant Directory | Optional for display; required if used in policy | Enum allowlist; no default premium |
| `app:membership_revision` | Directory | Yes when using cache/invalidation | Nonnegative version, not token state |
| `cnf` | AS profile metadata | Absent in Bearer-only profile | Bound routes use a separate pipeline |

RFC 7662 **only requires `active` in the response**; the remaining fields are optional per the standard. Therefore, the “required” items above are **Orders' own contract**, not a claim that every AS must return them all.

## 7. Verify-Then-Enrich Model

The custom introspector can be understood as a **Decorator**:

```mermaid
flowchart TD
    A["introspect(raw token)"] --> DELEGATE["delegate.introspect(token)"]
    DELEGATE --> ASOK{"AS xác minh token active?"}
    ASOK -->|"Không / unavailable"| FAIL["Throw; no authenticated principal"]
    ASOK -->|"Có"| V["Check issuer, aud, exp, token profile"]
    V --> VALID{"Context hợp lệ?"}
    VALID -->|Không| DENY["Deny, no enrichment lookup"]
    VALID -->|Có| KEY["Form verified identity key: issuer + sub"]
    KEY --> D["Tenant Directory lookup"]
    D --> FOUND{"Membership valid + fresh?"}
    FOUND -->|Không| ERR["Deny / unavailable according to policy"]
    FOUND -->|Có| MAP["Map allowlisted app:* attributes"]
    MAP --> PRINC["Build minimal principal with original grants"]
    PRINC --> POLICY["Request and object authorization"]
```

**Three design points:**

1. **Delegate first, enrich second**: do not perform profile lookups for fake/junk tokens.
2. **Validation before domain lookup**: tokens with the wrong audience/issuer must not query the Directory.
3. **Enrichment is not yet a grant**: tenant metadata helps business authorization scope the object, without minting `ROLE_ADMIN` or OAuth scopes.

## 8. Basic Spring Boot Resource Server Configuration

### 8.1. Dependencies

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

Dependencies must match the Spring Boot/Spring Security version the application runs. The examples below belong to **Servlet**, not WebFlux Reactive.

### 8.2. Properties Connecting to the AS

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

`client-id`/`client-secret` here are credentials of the **RS introspection caller** to authenticate with the AS, not the API caller's bearer token. Secrets must be injected from runtime/secret manager; never commit real secrets, never disable TLS validation.

### 8.3. SecurityFilterChain and Scopes

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class OrdersApiSecurity {

    @Bean
    SecurityFilterChain ordersApi(HttpSecurity http) throws Exception {
        return http
            .securityMatcher("/api/orders/**")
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

**Note:** the `/api/orders/**` matcher does not protect any other routes; the system needs separate filter chains and appropriate default-deny. CSRF must be evaluated based on **browser cookie/session vs. bearer-only mechanism**; do not arbitrarily disable CSRF for every application.

**Adding principal attributes does not replace route authorization**. An active token with a valid tenant attribute but missing `orders:write` is still denied on POST by `hasAuthority`.

## 9. Type-Safe Directory Contract

Instead of passing the entire `HttpServletRequest` into the Directory, look up by the **verified identity from the AS**.

```java
public record VerifiedSubject(String issuer, String subject) {}

public record MembershipSnapshot(
    String tenantId,
    AccountTier tier,
    long revision) {}

public enum AccountTier {
    STANDARD, PREMIUM
}

public interface TenantDirectory {
    // Có thể trả null khi membership không tồn tại;
    // lỗi transport phải ném exception riêng, KHÔNG giả null.
    MembershipSnapshot findActiveMembership(VerifiedSubject subject);
}
```

**API design example:** these are application-defined types. In production, prefer `Optional<MembershipSnapshot>` or a result type distinguishing **NOT_FOUND** and **UNAVAILABLE** rather than an ambiguous `null`.

### 9.1. Why Does the Identity Key Include the Issuer?

`sub="123"` from issuer A can be completely different from `sub="123"` from issuer B. The Directory key must use `(trusted_issuer, sub)` or a registry-scoped identity, not just a short ID string.

### 9.2. Do Not Use Email as an Authorization Key

Emails can change, be reused, be unverified, or appear across multiple issuers. If the Directory maps from email instead of a stable subject, you must prove identity binding and prevent account takeover. A user-visible email can be part of a display profile, but should not be the default unique security key.

### 9.3. More Complex Multi-Tenant Models

If a user belongs to multiple tenants, `introspect(String token)` **has no request context** to select the target tenant. Do not pick the “first tenant” and treat it as all of them. You can project a **bounded list of memberships** with clear provenance and revision, and then at request authorization verify that the selected tenant is in the membership; or perform the domain lookup per request in the authorization layer. This lesson illustrates **single-active-tenant** to keep the code testable.

## 10. Java: Custom Introspector Adding Allowlisted Attributes

The following class demonstrates the full flow **verify → enrich attributes → build principal**. It **does not alter the AS response**, does not verify the AS in place of the delegate, and does not mint new authorities from the Directory.

```java
import java.time.Clock;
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

public final class EnrichingOrdersIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final TenantDirectory directory;
    private final Clock clock;

    private final String trustedIssuer;
    private final String expectedAudience;

    private static final Set<String> RESOURCE_SCOPES =
        Set.of("orders:read", "orders:write");

    public EnrichingOrdersIntrospector(
            OpaqueTokenIntrospector delegate,
            TenantDirectory directory,
            Clock clock,
            String trustedIssuer,
            String expectedAudience) {
        this.delegate = Objects.requireNonNull(delegate);
        this.directory = Objects.requireNonNull(directory);
        this.clock = Objects.requireNonNull(clock);
        this.trustedIssuer = Objects.requireNonNull(trustedIssuer);
        this.expectedAudience = Objects.requireNonNull(expectedAudience);
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        // Việc xác minh active, TLS và caller authentication
        // thuộc AS-backed delegate. Failures phải propagate.
        OAuth2AuthenticatedPrincipal verified =
            delegate.introspect(token);

        if (verified == null) {
            throw new BadOpaqueTokenException("Principal unavailable");
        }

        String issuer = requiredString(
            verified.getAttribute("iss"), "iss");
        if (!trustedIssuer.equals(issuer)) {
            throw new BadOpaqueTokenException("Issuer not accepted");
        }

        String subject = requiredString(
            verified.getAttribute("sub"), "sub");

        if (!audienceMatches(
                verified.getAttribute("aud"), expectedAudience)) {
            throw new BadOpaqueTokenException("Audience not accepted");
        }

        Instant expiry = parseExpiry(
            verified.getAttribute("exp"));

        if (expiry == null || !clock.instant().isBefore(expiry)) {
            throw new BadOpaqueTokenException(
                "Token expired or exp unavailable");
        }

        // Profile này chỉ nhận Bearer thuần.
        // Bound token cần route/proof verifier riêng.
        if (verified.getAttribute("cnf") != null) {
            throw new BadOpaqueTokenException(
                "Sender-constrained token needs proof verification");
        }

        Set<String> verifiedScopes =
            parseScopes(verified.getAttribute("scope"));

        // Query bằng identity đã kiểm chứng, KHÔNG bằng request header.
        MembershipSnapshot membership =
            directory.findActiveMembership(
                new VerifiedSubject(issuer, subject));

        if (membership == null
                || membership.tenantId() == null
                || membership.tenantId().isBlank()
                || membership.tier() == null
                || membership.revision() < 0) {
            throw new BadOpaqueTokenException(
                "Required membership unavailable");
        }

        // Với policy single-active-tenant được công bố.
        Map<String, Object> attributes = new LinkedHashMap<>();
        attributes.put("iss", issuer);
        attributes.put("sub", subject);
        attributes.put("aud", List.of(expectedAudience));
        attributes.put("exp", expiry);

        // Chỉ giữ scope đã cấp và phù hợp resource.
        Set<String> allowedScopes = new LinkedHashSet<>();
        List<GrantedAuthority> authorities = new ArrayList<>();
        for (String scope : RESOURCE_SCOPES) {
            if (verifiedScopes.contains(scope)) {
                allowedScopes.add(scope);
                authorities.add(
                    new SimpleGrantedAuthority("SCOPE_" + scope));
            }
        }
        attributes.put("scope", String.join(" ", allowedScopes));

        // app:* là namespace RIÊNG của Resource Server.
        attributes.put("app:tenant_id", membership.tenantId());
        attributes.put("app:account_tier", membership.tier().name());
        attributes.put(
            "app:membership_revision", membership.revision());
        attributes.put("app:identity_kind", "user");

        // Giữ name ổn định theo trusted subject.
        // Không copy email/username hoặc full Directory record.
        return new DefaultOAuth2AuthenticatedPrincipal(
            subject, attributes, authorities);
    }

    static String requiredString(Object raw, String field) {
        if (!(raw instanceof String s) || s.isBlank()) {
            throw new BadOpaqueTokenException(
                "Required token field invalid: " + field);
        }
        return s;
    }

    static boolean audienceMatches(Object raw, String expected) {
        if (raw instanceof String s) {
            return expected.equals(s);
        }
        if (raw instanceof Collection<?> items) {
            return items.stream().anyMatch(
                item -> item instanceof String s
                    && expected.equals(s));
        }
        return false;
    }

    static Instant parseExpiry(Object raw) {
        // Một số Spring adapters normalize exp thành Instant.
        if (raw instanceof Instant time) {
            return time;
        }
        // RFC 7662 exp dạng NumericDate: Unix SECONDS.
        if (raw instanceof Integer s) {
            return Instant.ofEpochSecond(s.longValue());
        }
        if (raw instanceof Long s) {
            return Instant.ofEpochSecond(s);
        }
        return null;
    }

    static Set<String> parseScopes(Object raw) {
        if (raw == null) {
            return Set.of();
        }
        Set<String> parsed = new LinkedHashSet<>();
        if (raw instanceof String text) {
            if (text.isBlank()) {
                return Set.of();
            }
            for (String part : text.trim().split(" +")) {
                validateScope(part);
                parsed.add(part);
            }
            return parsed;
        }
        // Hỗ trợ AS-backed adapters normalize scope thành collection.
        if (raw instanceof Collection<?> values) {
            for (Object value : values) {
                if (!(value instanceof String s)) {
                    throw new BadOpaqueTokenException(
                        "Invalid scope metadata");
                }
                validateScope(s);
                parsed.add(s);
            }
            return parsed;
        }
        throw new BadOpaqueTokenException(
            "Unsupported scope representation");
    }

    private static void validateScope(String scope) {
        // Naming convention hẹp của Orders, KHÔNG phải toàn bộ RFC 6749.
        if (!scope.matches("[A-Za-z0-9:._-]+")) {
            throw new BadOpaqueTokenException("Invalid scope syntax");
        }
    }
}
```

### 10.1. Technical Assumptions to Understand Before Copying

- **AS-backed delegate is mandatory:** if a custom-built delegate returns a principal without checking `active`, the wrapper does not make it safe. Transport/caller authentication and RFC 7662 must be tested.
- `iss`/`sub`/`aud`/`exp` are **required by Orders' contract**, even though many fields are optional in RFC 7662. For another AS, an equivalent must be defined.
- The code only accepts **Bearer-only profile** and actively rejects when `cnf` is present; if the app uses mTLS/DPoP, a separate binding pipeline is needed.
- `scope` may be normalized from a string to a list by a Spring implementation; the code supports both under a checked contract. The scope name regex is narrower than general valid OAuth syntax: adjust it to match the AS profile without granting permissions outside policy.
- `RESOURCE_SCOPES` is an allowlist, **not a source of new scopes**. Do not copy `verified.getAuthorities()` wholesale because it may contain roles/scopes outside RS policy.
- `app:tenant_id` comes from the Directory, not caller input; **one active tenant per subject** is an assumption of the example.
- `MembershipSnapshot` may contain many fields; project only the three values actually needed. If tier affects access, check a separate eligibility policy; tier does not automatically create `SCOPE_orders:write`.
- The snippet does not bound input length, body size, or Directory response size; production requires bounds at HTTP/adapter, timeouts, permission checks, and caching.
- If `Instant.ofEpochSecond` receives an out-of-range number, treat the parser error as a **verification failure**, do not catch and grant access.
- To prevent time-of-check/time-of-use, the business service must still evaluate membership/tenant policy consistently at the time of performing sensitive operations.

### 10.2. Why Build a New Principal Instead of Mutating the Old Map?

An `OAuth2AuthenticatedPrincipal` may hold an unmodifiable map. Even if the map is mutable, mutating it directly can cause **shared-state contamination**, especially when a delegate/cache reuses principals. A new `LinkedHashMap` and `DefaultOAuth2AuthenticatedPrincipal` establish an **independent projection** from the source data.

### 10.3. Why Not Copy the Old Authorities Verbatim?

If the system's delegate returns `ROLE_ADMIN` or `SCOPE_payroll:admin`, Orders should not blindly retain them. The code rebuilds authorities from verified scopes **intersected with Orders' allowlist**. A mapper may narrow permissions, never elevate them.

## 11. Registering the Custom Introspector in Spring Security

To use the custom principal, you need the **right bean and the right SecurityFilterChain**. There are two paths: either let Spring Boot auto-build the default AS-backed introspector from properties, or have the application **explicitly build the AS-backed delegate** and wrap it with `EnrichingOrdersIntrospector`.

### 11.1. Building the Delegate Explicitly

Example for **Spring Security 6.x versions that still support this constructor**:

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
            String endpoint,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String clientId,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String clientSecret,
            TenantDirectory directory) {

        OpaqueTokenIntrospector delegate =
            new NimbusOpaqueTokenIntrospector(
                endpoint, clientId, clientSecret);

        return new EnrichingOrdersIntrospector(
            delegate, directory, Clock.systemUTC(),
            "https://auth.example.test", "orders-api");
    }
}
```

**Version note:** the `NimbusOpaqueTokenIntrospector` class/constructor may be deprecated or replaced by another implementation/builder in some Spring Security versions. Always choose the AS-backed implementation according to the actual Javadoc/dependencies. The example illustrates **trusted delegate → decorator**, without guaranteeing the code runs unmodified on every version.

### 11.2. Forcing the Filter Chain to Use the Right Bean

```java
@Bean
SecurityFilterChain ordersChain(
        HttpSecurity http,
        OpaqueTokenIntrospector introspector) throws Exception {

    return http
        .securityMatcher("/api/orders/**")
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders:read")
            .requestMatchers(HttpMethod.POST, "/api/orders/**")
                .hasAuthority("SCOPE_orders:write")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(opaque -> opaque.introspector(introspector)))
        .build();
}
```

This is a method inside a configuration that already has imports/bean wiring; a separate chain or default-deny is needed for routes outside `/api/orders/**`. Only real HTTP Bearer tests prove that the filter actually uses the custom bean.

### 11.3. Circular Dependency and Auto-Configuration

When declaring a custom `OpaqueTokenIntrospector` bean, some Spring Boot auto-configurations may stop creating the default delegate. Do not create a wrapper whose constructor injects a bean of the **same type without distinguishing the delegate** and assume Boot will still auto-create it. Circular dependencies or the filter chain using the wrong bean can easily occur. Create the delegate explicitly/with qualifiers and test startup + integration.

### 11.4. Singleton Introspector Must Be Thread-Safe

Many requests can invoke the same introspector concurrently. Do not store `currentTenant`, `lastSubject`, raw tokens, or request context in instance fields; use local variables and immutable principal snapshots. Do not use a single mutable Map shared across requests.

## 12. Reading Principal Attributes in Controllers and Services

A principal returned by the custom introspector can be placed by Spring into `SecurityContext` after bearer token authentication.

### 12.1. @AuthenticationPrincipal

```java
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class TenantDemoController {
    @GetMapping("/api/orders/internal-tenant")
    String demoTenant(
            @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal) {
        if (principal == null) {
            throw new IllegalStateException("Authentication required");
        }
        return principal.getAttribute("app:tenant_id");
    }
}
```

**This is an internal demo.** Do not return the tenant ID or full attributes via a production API without authorization to disclose them; `getAttribute` may be null under a different profile and the controller should handle it per contract.

### 12.2. @PreAuthorize Using Authorities and Domain Policy

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
class OrderService {
    @PreAuthorize(
        "hasAuthority('SCOPE_orders:read') and " +
        "@orderAccessPolicy.canRead(authentication, #orderId)")
    public OrderDto getOrder(String orderId) {
        return loadAuthorizedOrder(orderId);
    }
}
```

Requires `@EnableMethodSecurity`. `orderAccessPolicy` is an application bean in which the policy uses `app:tenant_id` from the **verified principal** and checks ownership of each order. `OrderDto`/`loadAuthorizedOrder` require their own code. With self-invocation through a Spring proxy, method security may not run as intended; integration tests are needed for real call paths.

### 12.3. Do Not Only Compare a Tenant String

```java
import org.springframework.security.core.Authentication;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;

public boolean canRead(
        Authentication auth, String orderId) {
    if (auth == null || !auth.isAuthenticated()) return false;

    if (!(auth.getPrincipal()
            instanceof OAuth2AuthenticatedPrincipal principal)) {
        return false;
    }

    Object tenant = principal.getAttribute("app:tenant_id");
    if (!(tenant instanceof String verifiedTenant)
            || verifiedTenant.isBlank()) {
        return false;
    }

    // Query subject + tenant đã được xác minh từ Directory.
    return ordersRepository.existsAccessibleTo(
        orderId, verifiedTenant, principal.getName());
}
```

This is a **policy excerpt**, not a complete class with all collaborators/imports. For write operations, bind ownership/tenant into the transaction/UPDATE conditions to prevent **time-of-check/time-of-use (TOCTOU)**.

## 13. Attributes Do Not Automatically Become Authorities

`app:account_tier=PREMIUM` is **data**, not automatically a permission:

```text
Token được AS cấp:
  scope = "orders:read"

Directory xác minh:
  app:tenant_id = "tenant-12"
  app:account_tier = "PREMIUM"

Authorities hợp lệ từ scope:
  SCOPE_orders:read

KHÔNG tự thêm:
  SCOPE_orders:write
  ROLE_ADMIN
  PAYMENTS_APPROVE
```

If business logic wants to grant premium users access to a separate feature, it can check **simultaneously** scope, tier, tenant, and resource. When tier affects sensitive transactions, membership freshness must be accounted for; do not trust a cached tier indefinitely.

### 13.1. When Can a GrantedAuthority Be Created From a Local Source?

Only when the local source is the **authoritative source** for granting the relevant permission, the mapping has a clear policy, and it does not exceed the token's scope/audience. A safe way is taking the **intersection**:

```text
effective_capability =
    verified_token_grants
    INTERSECT
    resource_policy
    INTERSECT
    local_entitlement_policy

NOT:
    token_grants UNION client_header_role UNION default_admin
```

Local business roles may require a dedicated `AuthorizationManager`/ABAC rather than being forced into OAuth `SCOPE_*`, especially when the AS scope does not represent that permission.

### 13.2. Optional Attributes for Display

A field such as UI theme color or display tier may be omitted when the Directory is unavailable **only when it does not participate in authorization**. There must be no default `premium` or `active_member=true` when the field affects permissions. Separate presentation lookups from the security-enrichment path if possible.

## 14. Type Contract, Namespace, and Collision Prevention

Spring does not enforce a schema for custom principal attributes. You should publish the **name, type, provenance, lifetime, and scope of use**:

| Field | Java type | Source | Security meaning |
| --- | --- | --- | --- |
| `iss` | String | AS | Trusted issuer identity |
| `sub` | String | AS | User identity key |
| `client_id` | String | AS | OAuth client identity |
| `aud` | String/Collection | AS/adapter | Resource restriction |
| `scope` | String/Collection | AS/adapter | Token grants |
| `exp` | Instant/Unix seconds | AS/adapter | Token lifetime |
| `cnf` | Profile-specific Map | AS | Sender binding evidence |
| `app:tenant_id` | String | Directory | Tenant membership evidence |
| `app:account_tier` | Validated enum String | Directory | Business entitlement data |
| `app:membership_revision` | Long | Directory | Consistency/cache invalidation |
| `app:identity_kind` | Enum String | Verified token profile | Select user/workload policy |

`app:*` is an **application convention**, not a Spring/OAuth standard.

**Type confusion:** do not use `String.valueOf(value)` to accept any object as a tenant ID. Validate type/length/format and reject when security-critical metadata has the wrong type. Do not put a mutable Directory collection directly into the principal; create a defensive snapshot.

**Collision:** avoid `attributes.putAll(verified.getAttributes()); attributes.putAll(directoryRecord);` when keys can overlap. Only project **allowlisted fields**, or reject collisions. Never overwrite `iss/sub/scope/aud/exp/cnf`.

## 15. User Principals and Client Credentials Differ

### 15.1. User Flow

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "sub": "user-scoped-42",
  "client_id": "orders-web",
  "aud": ["orders-api"],
  "scope": "orders:read"
}
```

Directory lookup uses `(iss, sub)`; `client_id` is the ID of the OAuth client application, **not the user ID**.

### 15.2. Workload Flow

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "client_id": "inventory-batch-worker",
  "aud": ["orders-api"],
  "scope": "orders:sync"
}
```

Do not fabricate `sub=guest` and feed it into the user Tenant Directory. Use a **Workload Registry** keyed by `(issuer, client_id)` and a separate profile. If the AS includes `sub` for machine tokens, do not rely solely on field presence/absence to classify: use a token profile/grant type contract verified by the AS.

### 15.3. Preventing Identity Collision

`sub="42"` from issuer A and issuer B can belong to two different people. The Directory key and principal identity context must include the trusted issuer or a canonical scoped identity, not just the ID string. For workloads, the registry key must preserve the issuer/caller namespace.

## 16. Multi-Tenant: One User, Multiple Memberships

The code sample in section 10 assumes **one active tenant per subject**. In real systems, a user may belong to tenants A and B with different roles.

Do not pick the “first tenant” from the Directory and use it for every request. Two reasonable architectures:

1. Principal holds a **bounded trusted membership summary + revision**, while request-level authorization checks the target tenant and role against the membership and ensures freshness.
2. Principal holds only the trusted identity key, and the authorization layer **looks up membership for the resource's tenant** at the request/action boundary.

`OpaqueTokenIntrospector.introspect(String)` does not receive `HttpServletRequest`, so you should not read `X-Tenant-ID` via thread-local/request context to choose a tenant inside a shared singleton introspector.

Do not confuse the target tenant in the URL/header with permission to access it; authoritative membership/delegation must be checked. The membership list is also sensitive data and must not be accidentally exposed via APIs/metrics.

## 17. ABAC and When to Verify Attributes

Attribute-Based Access Control can combine principal, action, resource, and environment:

```text
allow read report if:
  token active and aud=reports-api
  AND SCOPE_reports:read
  AND app:account_tier=PREMIUM from trusted source
  AND report.tenant_id is permitted for actor
  AND report.classification <= allowed_data_class
  AND membership freshness meets policy
```

Distinguish:

- **Stable token-scoped facts:** can be placed in the introspector.
- **Rapidly changing membership:** requires very short cache/invalidation or lookup at the authorization layer.
- **Object ownership:** must be checked at service/database.
- **Request-specific proof:** checked in the request filter/authorization, not just inside `introspect(String)`.
- **Quotas/balance:** usually require atomic transactional authorization.
- **Delayed background jobs:** re-verify permissions at execution time, do not use a principal snapshot from hours earlier.

If the rate of change is high, enrichment in the introspector may be the **wrong abstraction** even though the code is easy to write.

## 18. When Directory Lookup Fails

Do not conflate “no membership” with “Directory did not respond”. The two situations have different semantics.

| Directory outcome | Meaning | How to handle security-critical attributes |
| --- | --- | --- |
| `FOUND` | Membership is active and data is valid | Proceed |
| `NOT_FOUND` | Subject has no membership per contract | Deny route/tenant access |
| `SUSPENDED` | Membership is suspended | Deny |
| `UNAVAILABLE` | Timeout/5xx/network error | **Do not grant access**; transient error |
| `MALFORMED` | Snapshot has wrong type/schema | Deny and alert |
| `STALE` | Snapshot exceeds freshness limit | Refresh or deny |
| `CONFLICT` | Multiple memberships in a single-tenant profile | Deny, fix model |
| `OPTIONAL_MISSING` | Display-only field absent | May omit field if it does not affect authorization |

Wrong:

```java
try {
    return directory.findActiveMembership(key);
} catch (Exception error) {
    return new MembershipSnapshot(
        "public", AccountTier.PREMIUM, 0);
}
```

This can be a **privilege escalation**.

### 18.1. Exception Taxonomy at the HTTP Boundary

- AS reports `active:false` → usually `401 invalid_token`.
- Token is active, subject lacks tenant membership → usually authorization `403` if policy is separated after authentication.
- If membership is required to construct the principal, the custom introspector can reject at the authentication stage, but needs a distinct reason so `active:false` is not confused with “no business permission”.
- Directory timeout/AS outage → **insufficient evidence**; may return `503` via a dedicated exception handler if required by contract, **do not assume Spring maps it that way by default**.
- Do not catch all HTTP 429/503 responses and cache them as `active:false`.

## 19. Caching Token Validity Differs From Caching Directory Membership

Two independent sources of truth:

1. **Authorization Server:** token active/expiry/revocation/scope/audience/binding.
2. **Directory:** membership, tenant, tier, suspension, revision.

If caching the enriched principal, the combined TTL must not exceed **any** bounded source:

\[
TTL_{\mathrm{enriched}} \leq
\min(TTL_{\mathrm{tokenEvidence}},TTL_{\mathrm{membership}}, exp-now-margin)
\]

Example:

```text
Token remaining lifetime: 80s
Introspection positive cache TTL: 15s
Membership cache TTL: 5s
Clock safety margin: 1s
Effective enriched-principal TTL: <= 5s
```

### 19.1. Cache Key and Namespace

```text
token_cache_key =
    trusted_issuer_id + ":" + rs_identity + ":" +
    expected_audience + ":" + principal_profile + ":" +
    policy_version + ":" +
    HEX(HMAC_SHA256(cache_secret, raw_opaque_token))

membership_cache_key =
    trusted_issuer_id + ":" + verified_subject + ":" +
    membership_policy_version
```

Do not use the raw access token as a Redis key/log/metric label. The HMAC secret has its own dedicated purpose and rotation plan. Do not cache an Orders principal for reuse in Billing, or across another issuer with a colliding subject.

### 19.2. Do Not Cache Infrastructure Errors as Business Decisions

- AS-verified `active:false` may be negative-cached briefly and boundedly.
- Directory `NOT_FOUND` has its own TTL/policy, not automatically treated as an inactive token.
- AS/Directory 429, 503, timeouts, and TLS failures must **not** be cached as negative security verdicts.
- If policy version or Directory revision changes, invalidate or version the cache.
- Positive cache must not exceed expiry/revocation SLA/suspension propagation.
- During a cache backend outage, do not auto-grant access or use stale active entries past their limit.

## 20. Token Revocation Differs From Membership Suspension

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant RS as Orders Resource Server
    participant AS as Authorization Server
    participant DIR as Tenant Directory
    C->>RS: Bearer T
    RS->>AS: Introspect T
    AS-->>RS: active=true, sub, scope, aud, exp
    RS->>DIR: Lookup issuer + sub
    DIR-->>RS: tenant-12 active, revision 91
    Note over RS: Cache enriched evidence đúng TTL
    DIR->>DIR: Suspend tenant membership, revision 92
    C->>RS: Gửi lại T
    Note over RS: Revision 91 có thể còn trong TTL
    RS->>DIR: Refresh khi TTL hết/invalidation
    DIR-->>RS: suspended, revision 92
    RS-->>C: Deny tenant operation
    Note over AS: Token có thể vẫn active nếu chưa revoke
```

AS revoking a token and Directory suspending a membership are **two independent changes**. The RS must measure enforcement lag for both. Reducing token cache TTL does not automatically fix Directory replica lag; reducing membership TTL does not fix stale AS replicas.

Token `exp` and `membership_valid_until` have different semantics: do not treat membership expiration as token expiration. For long-running high-risk operations, reauthorize at the transaction/actual execution boundary.

## 21. Sender-Constrained Tokens and Limitations of Principal Enrichment

`OpaqueTokenIntrospector.introspect(String token)` only receives the **token string**; it does not directly receive `HttpServletRequest`, DPoP proofs, or the verified TLS client certificate.

The AS may return binding metadata:

**mTLS-bound access token (RFC 8705):**

```json
{
  "active": true,
  "aud": ["billing-api"],
  "scope": "payments:read",
  "cnf": {"x5t#S256": "BASE64URL_SHA256_DER_CLIENT_CERT"}
}
```

**DPoP-bound access token (RFC 9449):**

```json
{
  "active": true,
  "aud": ["reports-api"],
  "scope": "reports:read",
  "cnf": {"jkt": "BASE64URL_RFC7638_JWK_THUMBPRINT"}
}
```

### 21.1. Adding a Tenant Attribute Alone Cannot Verify the Token Presenter

- Introspection proves the AS confirms token state and `cnf`.
- mTLS proof requires the verified client certificate **of the current request** to match `cnf.x5t#S256`.
- DPoP proof requires verifying signature/JWK, `cnf.jkt`, `htm`, `htu`, `iat`, `jti` replay, `ath`, and nonce when required.
- Business object authorization requires scope + principal + tenant/owner policy.

An `app:sender_verified=true` field set by the introspector **without knowing the current request proof** is forged evidence. On routes requiring bound tokens, do not strip `cnf` when projecting the principal, and do not accept the token as plain Bearer if proof is missing.

### 21.2. If TLS Terminates at the Gateway

The gateway/mesh must verify the TLS peer certificate and pass identity/proof over an **authenticated protected channel**, sanitizing any `X-Client-Cert` header that a public client could forge. Never read a client header and set `app:mtls_valid=true`.

### 21.3. Distinguish the Two mTLS Sessions

| Channel | Client proving identity | Meaning |
| --- | --- | --- |
| **RS → AS** introspection | RS uses mTLS/client secret/private-key assertion | AS knows who is allowed to query tokens |
| **OAuth client → RS** protected API | Client proves possession of the bound access token | RS verifies the presenter is the legitimate sender |

Using mTLS to authenticate the **RS introspection caller** does not automatically make access tokens mTLS-bound at the API.

## 22. TLS, Transport, and Preventing Token Exfiltration

An opaque token is a **secret credential**. It is not safe to log simply because the RS cannot decode it itself.

The AS-backed delegate must:

1. Call the HTTPS introspection endpoint **from trusted config**.
2. Verify TLS peer certificate, hostname, and trust chain, and never use trust-all.
3. Authenticate the RS caller according to the AS contract.
4. Send the token in a POST `application/x-www-form-urlencoded` body, never in the URL query.
5. Restrict redirects; never send the token/RS credential to an out-of-allowlist host.
6. Validate response JSON `active` and required fields; bound body size/schema.
7. Configure connect/read timeouts, concurrency caps, and bounded retry/backoff/circuit breaker.
8. Never log Authorization Basic headers, bearer tokens, full introspection bodies, or Directory credentials.

**SSRF anti-pattern:**

```java
String endpoint = request.getHeader("X-Issuer") + "/introspect";
sendTokenAndClientSecret(endpoint, token); // SAI
```

An attacker could cause the RS to leak both the raw token and client secret. The issuer/AS endpoint must be selected from a **server-controlled** registry/route, not from an unverified token header. With multiple issuers, separate filter chains or a resolver with a trusted mapping are typically needed.

## 23. Data Minimization: Adding Attributes While Keeping Data Minimal

An AS introspection response may include `username`, email, `sub`, `client_id`, `jti`, scope, and additional profile info. The Directory may also store phone numbers, addresses, organizations, and financial status.

**Wrong:** adding the entire record to the principal just because the Directory was called:

```java
attributes.putAll(directoryRecord.toMap()); // SAI: không whitelist.
```

**Right:** include **fields with a clear reason for use** such as `app:tenant_id`, `app:membership_revision`, and tier if needed. Do not store the full record, raw token, email, or secret merely for debugging.

### 23.1. A Field Can Be PII Even If It Looks Like Only an ID

`sub`, `app:tenant_id`, `jti`, or token fingerprints can allow **correlation** across services and requests. Restrict logs, metrics, retention, and who has access to view them. If the UI needs a profile, use a separate API governed by consent/access policy.

### 23.2. Data Minimization at the AS and Directory

Projecting at the RS only reduces data in SecurityContext; it **does not stop the AS/Directory from transmitting excess data over the network**. Design per-caller allowlists for AS introspection responses and minimal projections in the Directory.

### 23.3. Auditing Provenance

You can record field **name/provenance/version** such as “`app:tenant_id` sourced_from TenantDirectory policy v4”, without writing the actual tenant ID into metrics. If business auditing requires knowing actor/tenant, use an audit store with appropriate RBAC/retention; do not serialize the full principal into exceptions.

## 24. Observability Without Exposing Sensitive Data

Useful metrics/telemetry:

- `oauth_introspection_requests_total` by safe outcomes.
- `oauth_introspection_duration_seconds` by trusted AS alias.
- `principal_enrichment_lookup_duration_seconds` by Directory alias.
- `principal_enrichment_result_total` by `found`, `missing`, `suspended`, `unavailable`, `invalid_schema`.
- `principal_enrichment_cache_hit_ratio` and evictions.
- `authorization_denied_total` by reason `missing_scope`, `tenant_mismatch`, `membership_suspended`.
- `token_revocation_enforcement_lag_seconds` and `membership_suspension_enforcement_lag_seconds`.
- `principal_attribute_contract_violations_total` by field category (no values).
- `introspection_inflight`/`directory_inflight` and dependency error rate.

Example structured log:

```json
{
  "event": "principal_enrichment_failed",
  "service": "orders-api",
  "route_group": "orders-read",
  "reason": "directory_unavailable",
  "request_id": "req-593",
  "policy_version": "v4"
}
```

**Do not use** `sub`, raw tokens, `jti`, DPoP `jti`, email, tenant ID, or HMAC token fingerprints as Prometheus labels; doing so both creates identity correlation risk and blows up cardinality. Avoid logging raw `Authentication` or `principal.getAttributes()`.

## 25. Unit Testing the Introspector With JUnit 5: Verifying Added Data

Advantage of the decorator: you can stub the delegate and Directory to test **without a real AS**. However, unit tests **do not prove** that the RFC 7662 HTTP client works.

### 25.1. Fixture With a Fixed Clock

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import java.util.Map;
import java.util.Set;

import org.junit.jupiter.api.Test;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

import static org.junit.jupiter.api.Assertions.*;

class EnrichingOrdersIntrospectorTest {

    static final Instant NOW =
        Instant.parse("2030-01-01T00:00:00Z");

    static final Clock FIXED_CLOCK =
        Clock.fixed(NOW, ZoneOffset.UTC);

    static OAuth2AuthenticatedPrincipal activePrincipal() {
        return new DefaultOAuth2AuthenticatedPrincipal(
            "orders-subject-741",
            Map.of(
                "iss", "https://auth.example.test",
                "sub", "orders-subject-741",
                "aud", List.of("orders-api"),
                "scope", "orders:read",
                "exp", NOW.plusSeconds(300),
                "email", "should-not-be-copied@example.test"
            ),
            List.of(new SimpleGrantedAuthority("ROLE_ADMIN"))
        );
    }

    static EnrichingOrdersIntrospector wrapper(
            OpaqueTokenIntrospector delegate,
            TenantDirectory directory) {

        return new EnrichingOrdersIntrospector(
            delegate, directory, FIXED_CLOCK,
            "https://auth.example.test", "orders-api");
    }

    static TenantDirectory validDirectory() {
        return key -> {
            assertEquals(
                new VerifiedSubject(
                    "https://auth.example.test", "orders-subject-741"),
                key);
            return new MembershipSnapshot(
                "tenant-12", AccountTier.STANDARD, 91L);
        };
    }

    @Test
    void addsTenantAndTierWithoutPrivilegeElevation() {
        var introspector = wrapper(
            token -> activePrincipal(), validDirectory());

        var result = introspector.introspect("synthetic-active");

        assertEquals("orders-subject-741", result.getName());
        assertEquals("tenant-12",
            result.getAttribute("app:tenant_id"));
        assertEquals("STANDARD",
            result.getAttribute("app:account_tier"));
        assertEquals(91L,
            result.getAttribute("app:membership_revision"));

        Set<String> authorities = result.getAuthorities().stream()
            .map(a -> a.getAuthority())
            .collect(java.util.stream.Collectors.toSet());

        assertEquals(Set.of("SCOPE_orders:read"), authorities);
        assertFalse(result.getAttributes().containsKey("email"));
    }

    @Test
    void rejectsMissingMembership() {
        TenantDirectory absent = key -> null;
        assertThrows(BadOpaqueTokenException.class, () ->
            wrapper(token -> activePrincipal(), absent)
                .introspect("synthetic-active"));
    }

    @Test
    void propagatesDirectoryOutageWithoutFakePrincipal() {
        IllegalStateException outage =
            new IllegalStateException("synthetic directory outage");

        TenantDirectory unavailable = key -> {
            throw outage;
        };

        IllegalStateException observed = assertThrows(
            IllegalStateException.class,
            () -> wrapper(token -> activePrincipal(), unavailable)
                .introspect("synthetic-active"));

        assertSame(outage, observed);
    }

    @Test
    void rejectsWrongAudienceBeforeDirectoryLookup() {
        var wrong = new DefaultOAuth2AuthenticatedPrincipal(
            "orders-subject-741",
            Map.of(
                "iss", "https://auth.example.test",
                "sub", "orders-subject-741",
                "aud", List.of("billing-api"),
                "scope", "orders:read",
                "exp", NOW.plusSeconds(300)),
            List.of()
        );

        TenantDirectory mustNeverBeCalled = key -> {
            fail("Directory must not be queried for wrong audience");
            return null;
        };

        assertThrows(BadOpaqueTokenException.class, () ->
            wrapper(token -> wrong, mustNeverBeCalled)
                .introspect("synthetic-active"));
    }
}
```

The code uses `TenantDirectory`, `VerifiedSubject`, and `MembershipSnapshot` from the previous section. Because `VerifiedSubject` is a record, `equals` in the fixture compares both issuer and subject. `Clock.fixed` makes expiry testing deterministic.

### 25.2. Important Assertions Beyond the Happy Path

- `app:tenant_id` matches the Directory, not an HTTP header.
- `app:account_tier` has a valid type/enum, no default premium.
- `app:membership_revision` matches the snapshot, nonnegative.
- `sub`/principal name is not replaced by email/display name.
- `ROLE_ADMIN` is not copied from the delegate.
- Scopes outside Orders do not create authorities outside the RS.
- Directory **must not be called** when issuer/audience/exp validation fails.
- If the delegate throws inactive/error, the wrapper propagates it and does not call the Directory.
- If the Directory is unavailable, do not return cached/fake membership beyond policy.
- Local attributes must not overwrite `scope`, `aud`, `iss`, `exp`, or `cnf`.

### 25.3. Do Not Use Unit Tests to Conclude AS Caller Authentication Is Correct

The stub `token -> activePrincipal()` **directly returns a principal treated as verified**, whereas production must only do so **after RFC 7662 introspection**. Run the HTTP contract tests in the next section to prove the real verification path.

## 26. Testing Malformed Metadata and Boundary Conditions

A unit test matrix dedicated to validation/parsers:

| Input | Expected |
| --- | --- |
| `iss` matches expected string | Continue |
| `iss` missing | Reject |
| `iss` differs from expected | Reject |
| `sub` nonblank | Directory lookup using `(iss, sub)` |
| `sub` missing or blank | Reject before lookup |
| `aud` String `orders-api` | Match if allowed by contract |
| `aud` list containing `orders-api` | Match |
| `aud` containing only `billing-api` | Reject before lookup |
| `aud` wrong type | Reject |
| `exp` future `Instant` | Continue |
| `exp` future integer Unix seconds | Continue |
| `exp` equal to `now` | Reject |
| `exp` in the past | Reject |
| `exp` unnormalized String | Reject |
| `scope` absent | Do not grant scopes |
| `scope` String with two scopes | Parse and allowlist |
| `scope` collection from adapter | Accept only String elements matching contract |
| `scope` containing non-Orders permission | Do not create authorities outside resource |
| `scope` duplicate | Do not elevate privileges due to duplicates |
| `scope="orders:reader"` | Do not create `SCOPE_orders:read` |
| `cnf` present in Bearer-only profile | Reject |
| `app:tenant_id` from lookup null/empty | Reject protected profile |
| `revision` negative | Reject |
| `tier` null/invalid enum | Reject |
| Directory returns two memberships for single-tenant profile | Deny model conflict |
| Directory infrastructure error | Fail closed, no fake identity |

**Notable point:** the strict regex in the Java example has a narrower naming convention than full RFC 6749 `scope-token`. It fits the **illustrative Orders contract**, not the entire OAuth ecosystem; before production, verify the AS contract and Spring adapter implementation.

## 27. RFC 7662 HTTP/AS → Principal Integration Tests

Unit tests do not prove the delegate verified token active status, AS caller credentials, or TLS. HTTP integration tests are required with **WireMock, MockWebServer, or a test Authorization Server**.

### 27.1. Request Must Follow the Protocol

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.test.example.test
Authorization: Basic <SYNTHETIC_RS_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<FORM_ENCODED_SYNTHETIC_OPAQUE_TOKEN>
```

Assertions:

- Endpoint/host comes from trusted config; not selected by a client header.
- RS caller authentication matches the AS contract.
- Uses POST form-urlencoded and TLS verification; never puts token/secret in the query URL.
- Response JSON `active` must be a boolean.
- `active:false` does not create an authenticated principal and does not call the Directory.
- `active:true` precedes issuer/audience/exp checks and Directory lookup.
- AS HTTP 401/403 caller auth failure ≠ inactive token.
- AS 429/503/timeout → no principal created, no bogus negative cache.
- Body size/JSON schema/redirect/proxy behavior are bounded.

### 27.2. Testing an Active Response

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "sub": "orders-subject-741",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1893456900
}
```

### 27.3. Testing an Inactive Response

```json
{"active": false}
```

**HTTP 200 + `active:false` is an inactive token**, not a valid token. Do not query the Directory before the AS gives an active verdict.

### 27.4. Testing HTTP Errors Independently

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json

{"error":"temporarily_unavailable"}
```

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 3
```

This is **verification unavailable**, not an authoritative inactive token. Do not cache it as `active:false`, and do not return a fake authenticated principal to preserve availability.

## 28. MockMvc Testing Both Filter Chain and Business Authorization

Having a custom `OpaqueTokenIntrospector` bean in the Spring context **is not enough to prove** the real filter chain uses that bean. HTTP tests are needed:

```java
// PSEUDOCODE: MockMvc cần Spring Security filters,
// AS test server, Tenant Directory stub và Orders controller.

mockMvc.perform(get("/api/orders/123"))
    .andExpect(status().isUnauthorized());

mockMvc.perform(get("/api/orders/123")
        .header("Authorization", "Bearer synthetic-active-read-token"))
    .andExpect(status().isOk());

mockMvc.perform(post("/api/orders/123")
        .header("Authorization", "Bearer synthetic-active-read-token"))
    .andExpect(status().isForbidden());

mockMvc.perform(get("/api/orders/other-tenant-order")
        .header("Authorization", "Bearer synthetic-active-read-token"))
    .andExpect(status().isForbidden());
```

**Do not assume 403 proves scope mapping**: 403 can occur due to CSRF, ownership, or other method security. Fixtures must keep all other conditions valid and verify the exact cause. Under a privacy policy, wrong tenant may return 404 instead of 403 to avoid leaking object existence.

### 28.1. `@WithMockUser` Only Tests Part of the Flow

`@WithMockUser` pre-populates the SecurityContext; it **does not prove** that `Authorization: Bearer` → introspection → enrichment → principal executed. At least one E2E request traversing the real Bearer filter is required.

### 28.2. Do Not Skip Negative Route Coverage

Test multiple `SecurityFilterChain`s, `securityMatcher`s, and chain ordering; there must be no broad `permitAll` matcher matching before Orders routes and bypassing principal enrichment.

### 28.3. Verify Principal Attributes Are Not Leaked

After an API HTTP 200, the response body contains only the authorized business DTO. Do not return `principal.attributes` with `sub`/`app:tenant_id`/`exp` by default. Test logs/APM with synthetic markers to detect secret or PII leaks.

## 29. Chaos/Fault-Injection: Adding a Dependency Requires Adding a Fault-Tolerance Strategy

Faults must be tested individually:

| Dependency | Fault | Expected behavior |
| --- | --- | --- |
| AS | HTTP 500/503 | Do not verify, do not enrich |
| AS | HTTP 429 | Bounded backoff, no fake active |
| AS | TLS/hostname invalid | Do not disable certificate verification |
| AS | HTTP 200, `active:false` | Do not call Directory |
| AS | HTTP 200, missing `active` | Protocol error, no principal |
| AS | Token wrong audience | Deny before Directory lookup |
| Directory | HTTP 503 | No default membership |
| Directory | Timeout | Do not grant tenant access |
| Directory | Stale snapshot | Revalidate/deny |
| Directory | Conflicting memberships | Deny single-tenant contract |
| Cache | Positive token expired | Do not use stale entry |
| Cache | Membership revision stale | Invalidate/recheck |
| Cache | Unavailable | No auto-grant |
| Gateway | Spoofed tenant/cert headers | Do not trust client input |
| Multi-AS | User-provided `X-Issuer` | No SSRF/token exfiltration |
| DPoP | `jti` replay | Request proof verifier denies |
| mTLS | Cert mismatch | Bound token rejected |
| Logs | Raw bearer in APM | Privacy test fails |
| High traffic | 1,000 random tokens | AS concurrency/rate budget |
| High traffic | Directory lookup storm | Bounded cache/single-flight/quotas |

### 29.1. Single-Flight Only Coalesces the Same Key

If 300 requests carry the same token and miss the principal enrichment cache, a single introspection/Directory lookup can be coalesced where appropriate. However, 300 different random tokens still cause cache misses; **pre-auth rate limits, concurrency caps, and AS caller quotas** are required.

### 29.2. Retries Must Not Amplify Load Uncontrolled

At 1,000 cache misses/s, 3 retries each, and multiple RS instances, the AS/Directory can suffer load amplification. Retry budgets, deadlines, circuit breakers, backoff/jitter, and request admission control are part of safety — **not a reason to fail-open**.

## 30. Matrix of 80 Test Cases for Adding Principal Attributes

Each row is a **verification requirement**, not automatically considered a test already executed. Map test IDs to unit/integration/E2E/fault-injection tests and record results in the project's pipeline.

| # | Test Scenario | Expected |
| ---: | --- | --- |
| 1 | AS verifies active token with valid issuer/audience/exp | Delegate returns verified principal |
| 2 | Directory returns active single-tenant membership | Adds correct `app:tenant_id` |
| 3 | Directory returns tier `STANDARD` | Adds `app:account_tier=STANDARD` |
| 4 | Directory returns tier `PREMIUM` | Does not automatically add `SCOPE_orders:write` |
| 5 | Directory returns revision 91 | Stores `app:membership_revision=91` |
| 6 | Token has `scope=orders:read` | Creates only `SCOPE_orders:read` |
| 7 | Token has `scope=orders:read orders:write` | Creates both corresponding authorities |
| 8 | Token has `scope=orders:reader` | Does not infer `orders:read` |
| 9 | Token has `scope=payroll:admin` | Does not create Payroll authority in Orders |
| 10 | Delegate attached `ROLE_ADMIN` outside policy | Does not copy that role |
| 11 | AS returns no scope | Does not auto-grant permissions |
| 12 | `scope` empty String | Creates no authority |
| 13 | `scope` String collection normalized per contract | Parses each scope exactly |
| 14 | `scope` is an object/map | Rejects schema-invalid metadata |
| 15 | `scope` has duplicate entries | Adds no extra permission from duplicates |
| 16 | `scope` similar/different case | Does not normalize into wrong permission |
| 17 | Token `active:false` | Does not call Directory, creates no principal |
| 18 | AS HTTP 200 missing `active` | Does not treat token as active |
| 19 | AS returns `active:"true"` as String | Rejects protocol error |
| 20 | Unissued random token | Does not enrich identity |
| 21 | Revoked token | Does not issue principal after enforcement window |
| 22 | Token expired at `now==exp` | Rejected |
| 23 | `exp` missing when required by contract | Rejected |
| 24 | `exp` is a future `Instant` | Accepted if other conditions are valid |
| 25 | `exp` Integer/Long Unix seconds | Normalized with correct unit |
| 26 | `exp` wrong type/string | Rejected or normalized per contract, never guessed |
| 27 | `iss` absent | Rejected before Directory |
| 28 | `iss` from another issuer | Rejected before Directory |
| 29 | `aud` does not contain Orders API | Rejected before Directory |
| 30 | `aud` wrong type | Rejected |
| 31 | `sub` empty | Does not query Directory with blank identity |
| 32 | `sub` missing in user profile | Rejected per contract |
| 33 | Identical `sub` string across two issuers | Lookup does not mix identities |
| 34 | `client_id` from AS in workload profile | Uses Workload Registry with right trust context |
| 35 | Client-sent `X-User` | Does not change principal `sub` |
| 36 | Client-sent `X-Tenant-ID` | Does not directly assign `app:tenant_id` |
| 37 | Client-sent `X-Role=ADMIN` | Does not create `ROLE_ADMIN` |
| 38 | `X-Issuer` containing attacker URL | No SSRF/token exfiltration |
| 39 | Directory lookup by verified issuer+subject | Correct key/provenance |
| 40 | Token has wrong audience | Directory is not called |
| 41 | Directory returns `NOT_FOUND` | Does not set a default tenant |
| 42 | Directory returns `SUSPENDED` | Does not grant tenant access |
| 43 | Directory timeout | Does not create a principal with fake membership |
| 44 | Directory HTTP 503 | Does not cache as inactive membership indefinitely |
| 45 | Directory returns malformed tenant ID | Rejected |
| 46 | Directory returns invalid tier | Rejected or omitted if optional and non-authoritative |
| 47 | Directory returns negative revision | Rejected |
| 48 | Directory returns two tenants in single-tenant profile | Rejects model conflict |
| 49 | User belongs to multiple tenants requesting tenant B | Request authorization verifies membership B |
| 50 | User belongs to tenant A, requests tenant B order | Domain authorization denies |
| 51 | Token has valid scope but different owner | Denies at object level |
| 52 | `app:account_tier` changes while cache is valid | Enforcement meets freshness/SLA |
| 53 | Membership suspended while token remains active | Denied after propagation window |
| 54 | AS revokes token while Directory remains active | Token validity still denies |
| 55 | AS replica stale after revoke | Measures revoke enforcement lag |
| 56 | Directory replica stale after suspend | Measures membership enforcement lag |
| 57 | Positive enriched cache exceeds `exp` | Not used |
| 58 | Enriched TTL exceeds membership TTL | Not used |
| 59 | Token cache key missing issuer/RS audience | Test catches cross-context reuse |
| 60 | Membership cache key missing identity namespace | Test catches cross-issuer collision |
| 61 | Stale cache policy version | Invalidated/reprojected before use |
| 62 | Cache backend outage | Does not fail-open |
| 63 | AS HTTP 429/503/timeout | No principal created, no negative-cache as inactive |
| 64 | Directory HTTP 429/503/timeout | No fake membership created |
| 65 | Positive cache hit with mTLS token but wrong cert | Request binding still rejected |
| 66 | Positive cache hit with DPoP token but wrong proof | Request proof still rejected |
| 67 | Replayed DPoP `jti` across two RS instances | Replay store/policy prevents replay |
| 68 | Client spoofs `X-Client-Cert` | Spoofed mTLS proof not accepted |
| 69 | Introspection URI altered via request header | Token/secret not sent to unknown host |
| 70 | AS TLS certificate hostname mismatch | Connection rejected |
| 71 | Very large introspection body/Directory response | Size bounds prevent memory DoS |
| 72 | Raw Bearer token appears in logs | Privacy test fails |
| 73 | Full `OAuth2AuthenticatedPrincipal` logged | Privacy test fails |
| 74 | Full Directory record serialized into attributes | Projection test fails |
| 75 | Excess email, username copied into principal | Field allowlist test fails |
| 76 | Cached principal mutated via map in another request | Immutable projection/thread-safety test |
| 77 | Custom bean not used by `SecurityFilterChain` | Bearer E2E test catches it |
| 78 | `@WithMockUser` passes while introspection is broken | Real HTTP Bearer test catches it |
| 79 | POST returns 403 due to CSRF rather than tenant/scope | Test identifies exact cause |
| 80 | Spring Security upgrade changes introspector/attributes converter | Regression contract tests catch it |

### 30.1. Categorizing Test Evidence

- **Unit tests:** mapping, type/provenance, key collision, required attributes, authorities allowlist, clock, Directory errors.
- **AS HTTP contract tests:** `active`, introspection caller authentication, TLS, JSON schema, metadata normalization.
- **Spring MVC/E2E tests:** filter chain, correct bean, controller principal, route scope, tenant/object policy.
- **Concurrency/chaos tests:** cache, directory lag, AS timeout, token spraying, revocation, membership suspension.
- **Privacy tests:** raw credentials do not appear in request logs, APM, metrics, error responses, or support dumps.
- **Security review:** authoritative data source, issuer namespace, multi-tenant design, rate/timeout, proof-of-possession.

**A standalone 401 or 403 test does not prove the cause**. For instance, to test wrong-tenant policy, keep the token active, issuer/aud/scope/exp valid, Directory membership verified, and verify the business handler actually denied due to the object's tenant.

## 31. Gherkin: Adding Principal Attributes From an Authoritative Source

```gherkin
Feature: Thêm principal attribute khi introspect opaque token

  Scenario: User token hợp lệ được enrich tenant attribute
    Given AS xác minh token T active cho orders-api
    And T có issuer auth.example.test và subject orders-subject-741
    And Tenant Directory trả tenant-12 với revision 91
    When custom OpaqueTokenIntrospector introspect T
    Then principal có app:tenant_id bằng tenant-12
    And principal có app:membership_revision bằng 91
    And principal chỉ có authorities do AS cấp và Orders cho phép

  Scenario: Token inactive không được lookup Directory
    Given AS trả {"active": false} cho T
    When client gửi T tới Orders API
    Then RS từ chối credential
    And Tenant Directory không được gọi
    And không có principal được làm giàu

  Scenario: Token sai issuer không được dùng identity mapping
    Given AS-backed metadata có iss không thuộc trusted issuer
    When wrapper xác minh metadata
    Then wrapper từ chối
    And Directory không được gọi bằng subject từ issuer sai

  Scenario: Client header không được giả mạo tenant
    Given AS cấp T cho orders-subject-741
    And Directory trả tenant-12
    And client gửi X-Tenant-ID bằng tenant-admin
    When Orders xử lý request
    Then app:tenant_id vẫn là tenant-12
    And client không tự nhận quyền tenant-admin

  Scenario: Tier không tạo write scope
    Given token T chỉ có scope orders:read
    And Directory trả account_tier PREMIUM
    When custom introspector tạo authorities
    Then chỉ có SCOPE_orders:read
    And không có SCOPE_orders:write hoặc ROLE_ADMIN

  Scenario: Membership bị suspend sau khi token được cấp
    Given token T vẫn active tại AS
    And Directory đã suspend membership của subject
    When client dùng T để đọc protected Order
    Then RS từ chối theo tenant policy
    And không suy token inactive nếu AS chưa nói vậy

  Scenario: Directory timeout không được tạo tenant mặc định
    Given AS xác minh T active
    And Directory timeout
    When RS cần tenant attribute để cấp quyền
    Then không có membership principal thành công
    And business operation không chạy

  Scenario: User có nhiều tenants phải được kiểm theo object
    Given user thuộc tenant-A và tenant-B
    And request muốn đọc order của tenant-B
    When authorization đánh giá request
    Then membership tenant-B được xác minh riêng
    And không chọn tenant-A chỉ vì đứng đầu danh sách

  Scenario: DPoP proof sai dù token và tenant đều hợp lệ
    Given token T active và Directory trả tenant đúng
    And T yêu cầu DPoP binding
    And request proof có ath sai
    When RS xác minh request
    Then request bị từ chối
    And cached principal không bỏ qua proof

  Scenario: Principal không làm lộ thông tin dư thừa
    Given AS/Directory có email, username và profile fields
    When RS tạo principal
    Then principal chỉ chứa allowlisted fields
    And logs không chứa raw token, secret hay full profile

  Scenario: Chính sách đổi thì enriched cache phải invalid
    Given cache có principal theo membership policy revision 91
    And Directory đổi membership revision sang 92
    When resource cần kiểm quyền với revision mới
    Then RS không dùng stale authorization vượt freshness policy
```

Scenarios are **behavioral specifications**, not executable tests without fixtures, step definitions, and assertions.

## 32. Case Study: Orders, Billing, Reports

**Illustrative architectural assumptions:**

- AS serves opaque access tokens at `https://auth.example.test`.
- Each RS has a **dedicated introspection caller**, reading only metadata matching its audience/caller permission.
- Orders needs `sub` and tenant membership from the Tenant Directory.
- Billing needs mTLS-bound tokens, `cnf`, and transaction authorization.
- Reports typically receives Client Credentials tokens with `client_id`, and looks up a separate workload policy.
- AS holds revocation state; Directory holds membership/suspension state.

| RS | Required AS metadata | Required local attribute | Subsequent validation |
| --- | --- | --- | --- |
| Orders | `active, iss, sub, aud, scope, exp` | `app:tenant_id`, optional tier/revision | Order owner/tenant policy |
| Billing | `active, iss, aud, scope, exp, cnf` | App-local transaction policy context | Verified client cert + transaction authorization |
| Reports | `active, iss, client_id, aud, scope, exp` | `app:workload_group` from Workload Registry | Workload quota/access policy |

### 32.1. Valid Case

The AS verifies T is active with `scope=orders:read`. The wrapper checks issuer/audience/exp, and the Directory returns `tenant-12`. The new principal has `app:tenant_id=tenant-12` and `SCOPE_orders:read`. An HTTP GET to an order of tenant-12 passes if object policy allows; an order of tenant-13 is denied.

### 32.2. Wrong Case: Using the Directory to Compensate for Scope

The AS returns only `orders:read`, while the Directory says account_tier PREMIUM. If a developer adds `SCOPE_orders:write` to “reflect the tier”, a premium user could write data even though the AS did not grant write to the token. **Solution:** tier policy is an **additional** condition and must not bypass token scopes.

### 32.3. Wrong Case: Merging User and Workload Lookups

Reports batch uses `client_id=reports-job` and has no human `sub`. If code defaults `sub=guest` and queries the Tenant Directory, every workload could be assigned to a shared tenant. **Solution:** separate identity profiles, Workload Registry, and authorization policy.

### 32.4. Wrong Case: Directory Outage Renders the Entire API Unavailable

If every request must query the Directory, a healthy AS alone is not enough for Orders to run when the Directory times out. You can design short-TTL caching, admission control, bulkheads, or move membership checks to business authorization for routes that genuinely need them. **Do not** skip membership verification to keep returning 200 OK.

### 32.5. Wrong Case: Cache Mixing Principals Across Resources

If a Redis key relies only on the raw token and stores the entire enriched principal, another RS could accidentally receive Orders' `app:tenant_id` and authorities. **Solution:** key by issuer, RS identity, audience, identity profile, policy version, and HMAC token; project AS responses per caller.

### 32.6. Wrong Case: mTLS Binding Stripped During Enrichment

A Billing token has `cnf.x5t#S256`, but the wrapper projects attributes containing only `iss, aud, exp, tenant`; if the request verifier relies on `cnf`, the token can be downgraded. **Solution:** the bound-token pipeline must preserve/verify `cnf` and the verified TLS cert on every request, or reject unsupported profiles.

## 33. Anti-Patterns to Avoid

| Anti-pattern | Consequence | Mitigation |
| --- | --- | --- |
| Calling Directory before checking AS `active` | Enumeration/DoS/identity leak | Verify token first |
| Taking tenant from `X-Tenant-ID` without verification | Tenant spoofing | Look up trusted membership |
| Taking role from `X-Role` | Privilege escalation | Trusted metadata + policy |
| Replacing `sub` with email | Identity confusion | Stable scoped subject |
| Keying Directory by `sub` only without issuer | Cross-issuer collision | Composite issuer+subject |
| `putAll` full Directory record into principal | PII/secret leak | Allowlisted projection |
| Overwriting `scope` to add missing write | Elevation of privilege | Map scope from AS only |
| Copying all delegate authorities | Role/scope leak | Resource allowlist |
| Overwriting `exp` to extend TTL | Expired token accepted | Preserve expiry |
| Dropping `cnf` on a bound token | Sender-binding downgrade | Separate PoP validation |
| Defaulting tier PREMIUM when Directory errors | Unauthorized feature access | Fail closed |
| Merging NOT_FOUND and UNAVAILABLE into one result | Incorrect negative caching | Error taxonomy |
| Caching enriched principal past token `exp` | Expired token still accepted | Combined TTL |
| Caching membership longer than suspension SLA | Suspended user still authorized | Invalidate/freshness |
| Sharing cache across Orders/Billing/Reports | Cross-resource metadata leak | Scoped namespaces |
| Using raw token as cache key | Credential exposure | Scoped HMAC key |
| Using principal as a full user profile | Privacy/retention risk | Separate profile API |
| Serializing `Authentication` into logs | Token/PII leak | Structured allowlist events |
| Using singleton mutable `currentTenant` | Cross-request state leakage | Immutable local results |
| Reading request headers in singleton introspector | Coupled, untrusted request context | Request authorization layer |
| Taking issuer URL from arbitrary token/header | SSRF/token exfiltration | Trusted registry |
| Disabling TLS certificate validation | MITM credential leak | Proper trust store |
| AS timeout → fake principal | Fail-open | Deny/unavailable |
| Directory timeout → fake membership | Privilege escalation | Deny/unavailable |
| Unit tests only mocking active principal | RFC 7662/HTTP untested | Integration AS tests |
| Testing `@WithMockUser` and calling it opaque token E2E | Skips bearer validation | HTTP Bearer test |
| Treating CSRF 403 as scope/tenant deny | False test confidence | Verify exact cause |
| Adding `app:tenant_id` without checking order | BOLA/IDOR | Domain object authorization |

## 34. Custom Principal Attribute Implementation Runbook

### Before Coding

1. Identify the **attributes actually needed**: name, type, retention, owner, data classification, and consumer.
2. Mark which attributes are **security-critical** and which are display-only.
3. Confirm the AS–RS introspection contract: caller auth, `active`, required issuer/sub/aud/exp/scope/cnf.
4. Define the authoritative Directory/registry and identity key (issuer + subject/client).
5. Finalize domain policies for tenant/member, user vs. workload, and single/multi-tenant.
6. Finalize freshness SLA, Directory cache TTL, revocation, and suspension propagation.
7. Decide whether enrichment truly belongs in the introspector or if lookup should be placed at the authorization layer.

### During Implementation

1. Configure a trusted AS-backed delegate over TLS.
2. Call `delegate.introspect(token)` before the Directory.
3. Validate issuer, audience, expiry, and token profile; reject if evidence is missing.
4. Look up the Directory using the verified stable identity key.
5. Distinguish NOT_FOUND, SUSPENDED, UNAVAILABLE, and MALFORMED.
6. Add only allowlisted `app:*` fields; do not overwrite token metadata.
7. Keep `OAuth2AuthenticatedPrincipal.getName()` stable per contract.
8. Create authorities only from verified scopes/resource policy.
9. Preserve sender-binding metadata if the route requires it; verify requests independently.
10. Ensure `SecurityFilterChain` uses the right custom bean.

### Before Rollout

1. Run JUnit unit tests for validation/enrichment/error handling.
2. Run HTTP contract tests for AS introspection and Directory lookup.
3. Run MockMvc/E2E tests through the real Bearer filter.
4. Test 401 inactive, 403 insufficient_scope, 403/404 tenant mismatch, and outages separately.
5. Test cache TTL, `exp`, revocation, suspension, multi-issuer, and multi-tenant.
6. Test TLS/redirect anti-SSRF and mTLS/DPoP bound profiles if used.
7. Test secrets/PII redaction, logs/metrics/cardinality.
8. Canary deploy, monitor AS+Directory p95/p99 and authorization deny rates.
9. Have a rollback plan that does not weaken security policy.

### After Rollout

1. Measure both kinds of lag: token revocation and membership suspension.
2. Review the principal field allowlist and what information appears in diagnostics.
3. Monitor AS and Directory concurrency/connection budgets.
4. Rotate caller credentials, Directory access identities, and HMAC cache secrets per policy.
5. Re-run regression tests when upgrading Spring Security/Boot or changing the AS schema.

**During an incident, never “temporarily” set `permitAll`, drop tenant checks, or let the custom introspector build a default principal.** Prioritize fixing dependency/capacity issues and keep protected routes fail-closed.

## 35. Pre-Production Checklist

### Trust and Data Sources

- [ ] AS introspection URL is fixed in trusted configuration and uses HTTPS.
- [ ] RS introspection caller is authenticated and authorized for metadata.
- [ ] Token is `active:true` before Directory lookup.
- [ ] Issuer/audience/expiry/profile fields are validated per contract.
- [ ] Directory is queried by verified identity + issuer.
- [ ] Client headers/query/cookies cannot create trusted attributes.
- [ ] User and workload identity profiles are clearly separated.

### Principal Projection and Authorization

- [ ] Only defined `app:*` fields are present, with type/provenance/version.
- [ ] `iss/sub/client_id/aud/scope/exp/cnf` are never overwritten.
- [ ] Principal name is stable; email/display name is never used as a security key.
- [ ] Full Directory/AS records or credentials are never copied.
- [ ] Authorities/token scopes not granted by the AS are never added.
- [ ] Spring route/method authorization still checks `SCOPE_*`.
- [ ] Business object/tenant ownership is checked independently.
- [ ] Multi-tenant membership is not chosen arbitrarily.
- [ ] mTLS/DPoP proof is still verified per request if required by the profile.

### Resilience, Cache, and Privacy

- [ ] Directory NOT_FOUND is distinct from UNAVAILABLE.
- [ ] No fallback tenant/tier/role elevates privileges.
- [ ] Combined cache TTL does not exceed token expiry, membership freshness, or policy.
- [ ] Cache keys are partitioned by issuer/RS/audience/profile/policy.
- [ ] AS/Directory 429/503/timeouts do not produce an authenticated principal.
- [ ] Bounded HTTP timeouts, retries, concurrency, and cache capacity are configured.
- [ ] Revoke/suspension lag is measured against SLA.
- [ ] Logs/traces/metrics contain no raw tokens, PII, or full principals.
- [ ] Actuator env/configprops are not publicly exposed.

### Testing and Operations

- [ ] Unit tests cover enrichment output and no-elevation.
- [ ] Unit tests verify Directory is not called for invalid tokens.
- [ ] HTTP contract tests cover `active:true/false` and AS/Directory failures.
- [ ] MockMvc/E2E tests target the right SecurityFilterChain.
- [ ] Tests cover scope/tenant/object authorization for the exact causes.
- [ ] Anti-SSRF, TLS trust, and replay tests exist for relevant profiles.
- [ ] Canary/rollback, owner, and incident runbook exist.
- [ ] Regression tests run on AS schema/Directory contract/Spring version changes.

## 36. Self-Check Questions

1. What components does `OAuth2AuthenticatedPrincipal` contain?
2. How do principal attributes differ from `GrantedAuthority`?
3. Why is `app:tenant_id` not automatically equivalent to `SCOPE_orders:write`?
4. Why must the token be introspected before looking up the Directory?
5. Why should the Directory identity key include both issuer and subject?
6. Is `client_id` the human user ID in every grant?
7. Which field does RFC 7662 require in an introspection response?
8. If the AS does not return `aud` but the RS requires an audience check, what must be done?
9. Why must `iss`, `sub`, `exp`, or `scope` not be overwritten?
10. What problem does the `app:*` key namespace solve?
11. When is a principal attribute for display only and not for authorization?
12. Why does a Directory tier of PREMIUM not automatically add `ROLE_ADMIN`?
13. When can a local entitlement source participate in domain authorization?
14. Why must the principal's name remain stable?
15. When the Directory returns multiple tenants, should the first tenant be used?
16. Does `OpaqueTokenIntrospector.introspect(String)` have enough request context to pick a tenant?
17. Why must a multi-tenant request verify the object's tenant?
18. Which field does `@AuthenticationPrincipal` allow a controller to access?
19. Why should all principal attributes not be returned to a public API?
20. In what configuration scenarios can `@PreAuthorize` be bypassed by self-invocation?
21. How does Directory NOT_FOUND differ from a timeout?
22. When the Directory times out, why should you not create a default `tenant=public`?
23. Why distinguish an inactive token from a suspended membership?
24. Can an enriched principal be cached longer than token `exp`?
25. If membership TTL is shorter than introspection TTL, how is the combined TTL calculated?
26. What risks exist when keying the cache by raw token?
27. Why must issuer A's cache not be reused for issuer B even if the subject string collides?
28. Why does lowering AS cache TTL not necessarily reduce Directory suspension lag?
29. Which certificate must `cnf.x5t#S256` bind to?
30. Does `cnf.jkt` prove a valid DPoP request proof?
31. Why does RS caller mTLS differ from certificate-bound access tokens?
32. When a gateway forwards `X-Client-Cert`, what trust condition is required?
33. Does a unit test with a stub delegate prove `active:false` is handled?
34. Does `@WithMockUser` prove real bearer introspection?
35. Why does a 403 POST caused by CSRF not prove a missing scope?
36. In an Orders/Billing/Reports system, why should a full principal cache not be shared?
37. Which metrics detect a Directory lookup outage?
38. Why should subject/token fingerprints not be used as Prometheus labels?
39. When should adding fields in the introspector be dropped in favor of looking up in the service?
40. What conditions allow confirming that custom principal enrichment is safe?

## 37. Key Takeaways

**Adding principal attributes is not adding permissions.** In Spring Security OAuth2 Resource Server, an opaque token must be verified by the AS first. A custom `OpaqueTokenIntrospector` can **wrap the delegate**, check issuer/audience/expiry, retrieve data from an authoritative Directory/registry, and build a new `OAuth2AuthenticatedPrincipal` with **minimal `app:*` attributes**.

**Attributes must have provenance, type, trust boundaries, and a freshness contract.** Do not use client headers as trusted tenant/role, do not overwrite `sub/scope/aud/exp/cnf`, and do not copy the entire user profile. Authorities must still correspond to token grants and resource policy; reading an order still requires business tenant/ownership authorization.

**Both state sources must be valid simultaneously:** token validity from the AS and membership from the Directory. An enriched principal cache must not outlive either one, and AS/Directory unavailability **must not fabricate permissions**. mTLS/DPoP require proof on the current request and are not verified simply by an attribute.

**Reliable implementation path:**

```text
Bearer token
    -> AS-backed introspection (RFC 7662)
    -> issuer/audience/expiry/profile validation
    -> trusted issuer+subject / issuer+client identity
    -> authoritative Directory lookup
    -> minimal app:* enrichment
    -> verified token scope -> SCOPE_* authorities
    -> SecurityContext
    -> request/method + object/tenant authorization
```

When choosing enrichment, always consider **putting the right data in the right layer**: stable/short-lived attributes can live in the principal; object-level, transactional, current-request, or real-time membership permissions belong in the authorization/domain layer.

### Standards and References

**Spring Security and Spring Boot:**

- [Spring Security Reference — Servlet OAuth2 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): introspection configuration, custom `OpaqueTokenIntrospector`, and principal.
- [Spring Security Reference — Authentication Architecture](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html): `AuthenticationManager`, `AuthenticationProvider`, `SecurityContext`.
- [Spring Security Reference — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): authority/routing policy.
- [Spring Security Reference — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): `@EnableMethodSecurity`, `@PreAuthorize`.
- [Spring Boot Reference — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): properties, profiles, secret injection, and config precedence.
- [Spring Boot Reference — Spring Security](https://docs.spring.io/spring-boot/reference/web/spring-security.html): resource-server auto-configuration.

**OAuth and Related Standards:**

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): clients, grants, access tokens, and scope.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer token, `invalid_token`, and `insufficient_scope`.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, `sub`/`client_id`, scope, audience, expiry, and introspection caller authorization.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation lifecycle.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource/audience restriction.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS binding and `cnf.x5t#S256`.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): DPoP `cnf.jkt`, proof verification, and replay.
- [RFC 7638 — JSON Web Key (JWK) Thumbprint](https://www.rfc-editor.org/rfc/rfc7638): thumbprints used in DPoP.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth security best practices.
- [OWASP API Security Top 10 (2023)](https://owasp.org/API-Security/editions/2023/en/0x11-t10/): Broken Object Level Authorization and security controls for APIs.

*URIs, subjects, tenants, tokens, Java code, TTLs, and test data are examples only. Writing Markdown in STEP 4 confirms technical content completion and does not replace the Content QA/specialized refactoring round in STEP 6 after subsequent learning-material steps.*
