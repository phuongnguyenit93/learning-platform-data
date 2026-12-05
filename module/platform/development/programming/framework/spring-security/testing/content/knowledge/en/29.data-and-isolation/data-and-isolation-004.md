# Test Factories for UserDetails, Jwt, OidcUser, and Domain Data

A good Spring Security test must tell the reader **who is calling the API, what permissions they hold, which record they are requesting, and why the outcome should be allowed or denied**. If every test manually builds dozens of claims, authorities, users, and domain records, a typo or unclear default can make a test pass for the wrong reason. If mutable objects are reused across tests, execution order can alter the results.

In the **Data and Isolation** chapter of the **SPRING_SECURITY_TESTING** module, we build **test factories** for `UserDetails`, `Jwt`, `OidcUser`, and domain objects; then we use them across `MockMvc`, `WebTestClient`, `@WithMockUser`/`SecurityContext`, and mock JWT/OAuth2/OIDC helpers. The module's goal is to verify authentication, authorization, and real HTTP protection on both **Servlet** and **Reactive** applications. This lesson focuses on meaningful, reproducible test data that never mixes user or tenant state across cases.

## 1. What Problem Do Test Factories Solve?

A **test factory** is a method or class dedicated to creating **fixtures**—data fed into a test—with deterministic defaults and intentionally varied parameters. It differs from production factories: the goal here is to help readers spot the differences between scenarios and avoid verbose test setup.

Instead of repeating in every test:

```java
var user = User.withUsername("alice")
        .password("{noop}test-password")
        .authorities("ROLE_READER")
        .build();
// Repeated nearly identically for bob, admin, locked user...
```

We use names that express intent:

```java
UserDetails alice = UserDetailsFixtures.reader("alice");
UserDetails bob = UserDetailsFixtures.withAuthorities(
        "bob", "ROLE_GUEST");
Jwt tenantAJwt = JwtFixtures.invoiceReader("alice", "tenant-a");
OidcUser staff = OidcUserFixtures.employee(
        "staff-101", "tenant-a");
Invoice invoice = InvoiceFixtures.aDraftInvoice()
        .tenant("tenant-a")
        .owner("alice")
        .build();
```

The factories in the snippets below use **dummy data** designed solely for testing, never production identifiers or secrets.

| Object | What the Factory Should Control | Bugs Tests Often Mask |
|---|---|---|
| `UserDetails` | username, dummy password, locked/disabled state, authorities | Mixing up `ROLE_...` and `SCOPE_...`; wrong principal |
| `Jwt` | subject, issuer, audience, tenant claim, scopes, timestamps | Claim present yet authority not converted; unverified token |
| `OidcUser` | subject, issuer, audience, ID token claims, UserInfo, authorities | Confusing ID token with API JWT; user missing required claim |
| Domain data | ID, tenant, owner, status, amount, associations | Test changes principal without changing data; leaking another tenant's data |
| Shared state | time, data store, session, cache, security context | Test passes alone but fails in the full suite |

### Four Design Principles

1. **Clear intent:** factory names communicate who the user is, which tenant they belong to, and what permissions they hold.
2. **One variable per test:** when testing a tenant error, keep scope and record unchanged; only vary the principal's or data's tenant.
3. **Fresh fixture per call:** never return a global mutable object that multiple tests modify.
4. **Never fabricate trust:** a `Jwt` or `OidcUser` constructed by a factory is **not** a token whose signature/issuer was verified over HTTP.

```mermaid
flowchart TD
    A["Factory: UserDetails / Jwt / OidcUser"] --> B["Identity + authorities + claims"]
    C["Factory: Invoice / domain data"] --> D["Tenant + owner + status"]
    B --> E["Single test scenario"]
    D --> E
    E --> F{"Which layer is being tested?"}
    F -->|"Authorization"| G["MockMvc / WebTestClient with mock principal"]
    F -->|"Domain policy"| H["Service test with dedicated fixture"]
    F -->|"Token verification"| I["Real decoder + test keys or mock IdP"]
    G --> J["Compare allow / deny controls"]
    H --> J
    I --> J
```

## 2. Factory Placement and Dependencies

For a Spring Boot project on Java 17+, you can place factories **exclusively in the test source set**, for example:

```text
src/test/java/com/example/testing/fixtures/
    UserDetailsFixtures.java
    JwtFixtures.java
    OidcUserFixtures.java
    InvoiceFixtures.java
src/test/java/com/example/testing/
    InvoiceServiceTest.java
    InvoiceMvcSecurityTest.java
    InvoiceWebFluxSecurityTest.java
```

This layout illustrates organization; this lesson **does not create additional files in the repository**. The goal is to keep test data and dummy secrets out of production artifacts.

The examples assume matching dependencies are present:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-security")
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")
    implementation("org.springframework.boot:spring-boot-starter-oauth2-client")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
```

Servlet apps also need Spring Web MVC; Reactive apps need Spring WebFlux. **You do not need to add both web starters to one app** just to run every snippet: the Servlet and Reactive examples represent two alternative test setups. If testing `Mono`/`Flux` directly with `StepVerifier`, you need `reactor-test` (already provided by many Spring Boot test configurations through dependency management).

## 3. UserDetailsFixtures: Username, Roles, and Account Status

`UserDetails` typically serves username/password authentication and business APIs expecting a user-type principal. Build a factory with minimal defaults:

```java
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetails;

public final class UserDetailsFixtures {

    private UserDetailsFixtures() {}

    public static UserDetails reader(String username) {
        return withAuthorities(username, "ROLE_READER");
    }

    public static UserDetails withAuthorities(
            String username, String... authorities) {
        return User.withUsername(username)
                .password("{noop}test-password")
                .authorities(authorities)
                .build();
    }

    public static UserDetails disabledReader(String username) {
        return User.withUsername(username)
                .password("{noop}test-password")
                .authorities("ROLE_READER")
                .disabled(true)
                .build();
    }

    public static UserDetails lockedReader(String username) {
        return User.withUsername(username)
                .password("{noop}test-password")
                .authorities("ROLE_READER")
                .accountLocked(true)
                .build();
    }
}
```

`{noop}test-password` is a **dummy password solely for fixtures**, not a recommendation to store plaintext passwords in production. When testing real login/password flows, use `PasswordEncoder` with the app's authentication mechanism; when only testing authorization with a mock principal, password verification usually does not run.

### Roles vs. Authorities

- `hasRole("READER")` normally looks for the `ROLE_READER` authority.
- `hasAuthority("ROLE_READER")` checks that exact string.
- `hasAuthority("SCOPE_invoices.read")` checks a scope authority, which is **not synonymous** with `ROLE_READER`.

Because the factory above uses `.authorities(...)` instead of `.roles(...)`, tests control the exact authority string Spring Security receives. This is handy for building cases missing a specific authority.

### Using UserDetails in MockMvc

```java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;

mockMvc.perform(get("/api/profile")
        .with(user(UserDetailsFixtures.reader("alice"))))
        .andExpect(status().isOk());
```

In WebFlux, use the Reactive API:

```java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockUser;

webTestClient
    .mutateWith(mockUser(UserDetailsFixtures.reader("alice")))
    .get().uri("/api/profile")
    .exchange()
    .expectStatus().isOk();
```

These snippets assume the endpoint exists, the client runs through the matching security filters, and `ROLE_READER` is permitted. They test authorization with a **mocked principal**, not whether a password was verified against a database or LDAP.

### @WithMockUser and @WithUserDetails

`@WithMockUser` does not call the factory directly:

```java
@Test
@WithMockUser(username = "alice", authorities = "ROLE_READER")
void readerCanAccessProfile() throws Exception {
    mockMvc.perform(get("/api/profile"))
            .andExpect(status().isOk());
}
```

If you want the annotation to fetch `UserDetails` from a configured repository/service, use `@WithUserDetails("alice")` with a test `UserDetailsService` backed by the factory:

```java
@Bean
UserDetailsService testUserDetailsService() {
    return username -> {
        if ("alice".equals(username)) {
            return UserDetailsFixtures.reader("alice");
        }
        throw new UsernameNotFoundException(username);
    };
}
```

However, `@WithUserDetails` requires the appropriate test execution listener and `UserDetailsService`. In standalone `Mono` unit tests outside a `WebFilter`, the annotation does not automatically propagate the principal across every Reactor subscription; in that case use `ReactiveSecurityContextHolder.withAuthentication(...)`.

**Caution:** the `disabledReader` factory only sets `UserDetails.isEnabled() == false`. If you pass that user to `.with(user(...))` or `mockUser(...)`, the helper can build an authenticated `Authentication` **without running disabled-account checks**. To prove locked/disabled users cannot log in, test the real `AuthenticationManager`/`UserDetailsService`/password mechanism.

## 4. JwtFixtures: Controlling Claims and Time

A `Jwt` test fixture is an object holding headers, a token value, and claims; it can build a `JwtAuthenticationToken` without calling JWKS. We pick fixed timestamps so tests are reproducible:

```java
import java.time.Instant;
import java.util.List;
import org.springframework.security.oauth2.jwt.Jwt;

public final class JwtFixtures {

    private static final Instant ISSUED_AT =
            Instant.parse("2025-01-01T00:00:00Z");
    private static final Instant EXPIRES_AT =
            Instant.parse("2035-01-01T00:00:00Z");
    private static final String ISSUER =
            "https://identity.example.test/realms/testing";

    private JwtFixtures() {}

    public static Jwt invoiceReader(
            String subject, String tenantId) {
        return forTenant(subject, tenantId, "invoices.read");
    }

    public static Jwt invoiceWriter(
            String subject, String tenantId) {
        return forTenant(subject, tenantId, "invoices.write");
    }

    public static Jwt forTenant(
            String subject, String tenantId, String scope) {
        return Jwt.withTokenValue(
                    "fixture-" + subject + "-" + tenantId + "-" + scope)
                .header("alg", "RS256")
                .subject(subject)
                .issuedAt(ISSUED_AT)
                .expiresAt(EXPIRES_AT)
                .claim("iss", ISSUER)
                .claim("aud", List.of("invoice-api"))
                .claim("tenant_id", tenantId)
                .claim("scope", scope)
                .build();
    }
}
```

The factory **creates a fresh `Jwt` on every call**. `tokenValue` and `alg=RS256` in the snippet are illustrative metadata, **not a compact JWT with a valid RS256 signature**. When testing with `jwt()` or `mockJwt()`, the framework builds a mock authentication from this object; it does not automatically verify signatures or issuers.

Why use fixed timestamps? If a factory calls `Instant.now()` in every test, snapshots are not completely deterministic, and `exp`/`nbf` boundary cases can become flaky. When genuinely testing expired tokens, control `Clock`/validators or relative times with clear margins; **changing `exp` in a mock JWT does not ensure a decoder will run**.

### Using JwtFixtures in Servlet

```java
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.jwt;

mockMvc.perform(get("/api/invoices/inv-100")
        .with(jwt()
            .jwt(JwtFixtures.invoiceReader("alice", "tenant-a"))
            .authorities(new SimpleGrantedAuthority(
                    "SCOPE_invoices.read"))))
        .andExpect(status().isOk());
```

### Using JwtFixtures in WebFlux

```java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockJwt;

webTestClient
    .mutateWith(mockJwt()
        .jwt(JwtFixtures.invoiceReader("alice", "tenant-a"))
        .authorities(new SimpleGrantedAuthority(
            "SCOPE_invoices.read")))
    .get().uri("/api/invoices/inv-100")
    .exchange()
    .expectStatus().isOk();
```

Here, the test **explicitly grants** `SCOPE_invoices.read`. It proves HTTP authorization by authority, **not** that the production converter will translate `"scope": "invoices.read"` into that authority. Write a dedicated unit test for `JwtAuthenticationConverter`/reactive converter or a Bearer token integration test through a real decoder when you need to verify conversion.

### Intentional Variants

```java
Jwt sameTenant = JwtFixtures.invoiceReader(
        "alice", "tenant-a");
Jwt otherTenant = JwtFixtures.invoiceReader(
        "alice", "tenant-b");
Jwt wrongScope = JwtFixtures.invoiceWriter(
        "alice", "tenant-a");
```

Keeping `subject=alice` across all three cases separates **tenant mismatch** from **identity mismatch**. If you change subject, scope, tenant, and invoice all at once, a 403 status does not reveal which policy failed.

## 5. OidcUserFixtures: ID Token, UserInfo, and Authorities

`OidcUser` is typically the principal after an **OIDC Login**, not the same type as a Resource Server's `JwtAuthenticationToken`. An OIDC factory needs an ID token with enough claims for the code to read identity; UserInfo can be added when business logic depends on data from the UserInfo endpoint.

```java
import java.time.Instant;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.oidc.OidcIdToken;
import org.springframework.security.oauth2.core.oidc.OidcUserInfo;
import org.springframework.security.oauth2.core.oidc.user.DefaultOidcUser;
import org.springframework.security.oauth2.core.oidc.user.OidcUser;

public final class OidcUserFixtures {

    private static final Instant ISSUED_AT =
            Instant.parse("2025-01-01T00:00:00Z");
    private static final Instant EXPIRES_AT =
            Instant.parse("2035-01-01T00:00:00Z");

    private OidcUserFixtures() {}

    public static OidcUser employee(
            String subject, String tenantId) {
        return build(subject, tenantId, true);
    }

    public static OidcUser withoutEmail(
            String subject, String tenantId) {
        return build(subject, tenantId, false);
    }

    private static OidcUser build(
            String subject, String tenantId, boolean includeEmail) {
        Map<String, Object> claims = new LinkedHashMap<>();
        claims.put("sub", subject);
        claims.put("iss", "https://identity.example.test/realms/staff");
        claims.put("aud", List.of("portal-web"));
        claims.put("tenant_id", tenantId);
        if (includeEmail) {
            claims.put("email", subject + "@example.test");
        }

        OidcIdToken idToken = new OidcIdToken(
                "id-token-fixture-" + subject,
                ISSUED_AT,
                EXPIRES_AT,
                Map.copyOf(claims));

        return new DefaultOidcUser(
                List.of(new SimpleGrantedAuthority("ROLE_EMPLOYEE")),
                idToken,
                "sub");
    }
}
```

Here `DefaultOidcUser` is constructed from a mock `OidcIdToken` with `sub` as the principal name attribute. We get **plausible OIDC data to test principal-reading code**, without verifying signatures, nonces, issuers, or audiences via a real OIDC login.

If a controller relies on `UserInfo`, you can extend the factory:

```java
OidcIdToken idToken = /* ID token fixture with sub=staff-101 */;
OidcUserInfo userInfo = new OidcUserInfo(Map.of(
        "sub", "staff-101",
        "preferred_username", "alice",
        "department", "sales"));

OidcUser user = new DefaultOidcUser(
        List.of(new SimpleGrantedAuthority("ROLE_EMPLOYEE")),
        idToken,
        userInfo,
        "sub");
```

This snippet is an **additional illustration**, assuming an `idToken` variable is properly built in the factory. In OIDC, the `sub` in the ID token and UserInfo must match; tests should intentionally check that consistency. Do not dump all claims into an arbitrary map and forget whether the real app reads them from the ID token or UserInfo.

### Using OidcUserFixtures in Servlet and Reactive

```java
// MockMvc, Servlet
mockMvc.perform(get("/account")
        .with(oidcLogin().oidcUser(
            OidcUserFixtures.employee("staff-101", "tenant-a"))))
        .andExpect(status().isOk());
```

```java
// WebTestClient, Reactive
webTestClient
    .mutateWith(mockOidcLogin().oidcUser(
        OidcUserFixtures.employee("staff-101", "tenant-a")))
    .get().uri("/account")
    .exchange()
    .expectStatus().isOk();
```

These snippets assume a controller protecting `/account` exists and allows `ROLE_EMPLOYEE`. `oidcLogin()` and `mockOidcLogin()` create a mock principal to test **post-login** logic without going through browser redirects, token endpoints, JWKS, or real ID token validation.

If an API uses Bearer JWTs and a controller expects `@AuthenticationPrincipal Jwt`, do not substitute `OidcUser` on the grounds that both "contain a JWT". Resource Server and OIDC Login principal types represent **two distinct authentication contexts**.

## 6. InvoiceFixtures: Building Domain Data Independently of Identity

An authorization test does not only need a user. It also needs an **accessed resource** with a well-defined tenant, owner, and status. Suppose an application manages invoices; an invoice has:

```java
enum InvoiceStatus {
    DRAFT, ISSUED, PAID
}

record Invoice(
        String id,
        String tenantId,
        String ownerId,
        long amountCents,
        InvoiceStatus status) {
}
```

Using a `record` keeps domain data immutable at the simple-field level; without setters, tests cannot accidentally mutate a shared object. If your production model uses mutable entities, the factory should still **create a fresh entity on every call**.

The factory below returns a **fresh builder per scenario**:

```java
public final class InvoiceFixtures {

    private InvoiceFixtures() {}

    public static Builder aDraftInvoice() {
        return new Builder();
    }

    public static final class Builder {
        private String id = "inv-100";
        private String tenantId = "tenant-a";
        private String ownerId = "alice";
        private long amountCents = 129_900L;
        private InvoiceStatus status = InvoiceStatus.DRAFT;

        private Builder() {}

        public Builder id(String value) {
            this.id = value;
            return this;
        }

        public Builder tenant(String value) {
            this.tenantId = value;
            return this;
        }

        public Builder owner(String value) {
            this.ownerId = value;
            return this;
        }

        public Builder amountCents(long value) {
            this.amountCents = value;
            return this;
        }

        public Builder status(InvoiceStatus value) {
            this.status = value;
            return this;
        }

        public Invoice build() {
            return new Invoice(
                id, tenantId, ownerId, amountCents, status);
        }
    }
}
```

The name `aDraftInvoice()` signals that **the default is a draft invoice**. If a test needs an issued invoice, it calls `status(InvoiceStatus.ISSUED)` instead of retyping every field.

### Domain Data Must Reflect the Test's Purpose

```java
Invoice owned = InvoiceFixtures.aDraftInvoice()
        .id("inv-100")
        .tenant("tenant-a")
        .owner("alice")
        .build();

Invoice anotherTenant = InvoiceFixtures.aDraftInvoice()
        .id("inv-200")
        .tenant("tenant-b")
        .owner("alice")
        .build();

Invoice anotherOwner = InvoiceFixtures.aDraftInvoice()
        .id("inv-300")
        .tenant("tenant-a")
        .owner("bob")
        .build();
```

The three invoices represent **different denial reasons**: wrong tenant and wrong owner are two independent rules, even though both end in HTTP 403 (or 404 to conceal record existence by design). Keeping `amountCents` and `status` identical prevents financial policies from interfering with the test.

Do not declare a `static final Invoice` as a mutable fixture and change `tenantId` across tests. With the record above, the object has no setters, but the builder is mutable: **never share the same `Builder` instance across tests/threads**.

## 7. Testing Data Policies: Checking Both User and Resource

Suppose the domain rule states: only the invoice owner in the right tenant may read it. Scope `invoices.read` is checked by HTTP security **before** the service runs the owner/tenant policy. An illustrative service:

```java
import java.util.Objects;
import java.util.Optional;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.oauth2.jwt.Jwt;

interface InvoiceLookup {
    Optional<Invoice> findById(String id);
}

final class InvoiceReadService {

    private final InvoiceLookup lookup;

    InvoiceReadService(InvoiceLookup lookup) {
        this.lookup = lookup;
    }

    Invoice read(String invoiceId, Jwt jwt) {
        Invoice invoice = lookup.findById(invoiceId)
                .orElseThrow(() ->
                    new IllegalArgumentException("Invoice not found"));

        boolean sameTenant = Objects.equals(
                invoice.tenantId(),
                jwt.getClaimAsString("tenant_id"));
        boolean sameOwner = Objects.equals(
                invoice.ownerId(),
                jwt.getSubject());

        if (!sameTenant || !sameOwner) {
            throw new AccessDeniedException(
                "Invoice access denied");
        }
        return invoice;
    }
}
```

This is an **illustrative policy**, not a complete authorization model. A real application might have accountant permissions to read team invoices, multiple owner types, or opt to return 404 instead of 403 to avoid record disclosure. Do not adopt this policy in production without matching business requirements.

### Isolated Unit Test Without a Database

```java
import java.util.Map;
import java.util.Optional;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;
import static org.junit.jupiter.api.Assertions.assertThrows;

class InvoiceReadServiceTest {

    private static InvoiceReadService serviceFor(Invoice invoice) {
        Map<String, Invoice> rows =
                Map.of(invoice.id(), invoice);
        InvoiceLookup lookup = id ->
                Optional.ofNullable(rows.get(id));
        return new InvoiceReadService(lookup);
    }

    @Test
    void ownerInSameTenantCanRead() {
        Invoice invoice = InvoiceFixtures.aDraftInvoice().build();
        var service = serviceFor(invoice);

        var result = service.read(
                invoice.id(),
                JwtFixtures.invoiceReader("alice", "tenant-a"));

        assertThat(result).isEqualTo(invoice);
    }

    @Test
    void sameUserInOtherTenantCannotRead() {
        Invoice invoice = InvoiceFixtures.aDraftInvoice().build();
        var service = serviceFor(invoice);

        assertThrows(AccessDeniedException.class,
                () -> service.read(
                    invoice.id(),
                    JwtFixtures.invoiceReader(
                        "alice", "tenant-b")));
    }

    @Test
    void otherUserInSameTenantCannotRead() {
        Invoice invoice = InvoiceFixtures.aDraftInvoice().build();
        var service = serviceFor(invoice);

        assertThrows(AccessDeniedException.class,
                () -> service.read(
                    invoice.id(),
                    JwtFixtures.invoiceReader(
                        "bob", "tenant-a")));
    }
}
```

Each test creates a **fresh `Invoice`, `Map`, `InvoiceLookup`, and `Service`**. There is no static repository for another case to overwrite. The "same user, other tenant" test intentionally keeps `subject=alice`; the "other user, same tenant" test intentionally keeps `tenant-a`. This control structure isolates why the policy denies access.

### Data and Identity Matrix

| Principal | JWT Tenant | Invoice Owner | Invoice Tenant | Policy Outcome |
|---|---|---|---|---|
| alice | tenant-a | alice | tenant-a | Allowed to read |
| alice | tenant-b | alice | tenant-a | Denied due to tenant |
| bob | tenant-a | alice | tenant-a | Denied due to owner |
| bob | tenant-b | alice | tenant-a | Denied on both tenant and owner; do not use to isolate a single bug |
| alice | *missing claim* | alice | tenant-a | Denied; no default tenant fallback |

Avoid tests that merely rename the test to "other tenant" while the fixture still puts both principal and invoice in `tenant-a`. Such a test passes without actually testing tenant isolation.

## 8. MockMvc: Using Factories to Separate Scope from Data Access Rights

Suppose the real endpoint `GET /api/invoices/{id}` passes through:

1. Spring Security checking HTTP authority `SCOPE_invoices.read`.
2. Controller extracting the authenticated JWT principal.
3. Service checking the invoice's tenant and owner.

In a test class configured with `MockMvc`, `SecurityFilterChain`, and a **per-case isolated** data store, tests can be written as:

```java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

@Test
void allowedScopeAndSameTenantCanReadInvoice() throws Exception {
    invoiceRepository.save(
        InvoiceFixtures.aDraftInvoice()
            .tenant("tenant-a")
            .owner("alice")
            .build());

    mockMvc.perform(get("/api/invoices/inv-100")
            .with(jwt()
                .jwt(JwtFixtures.invoiceReader(
                    "alice", "tenant-a"))
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_invoices.read"))))
            .andExpect(status().isOk());
}
```

The missing-scope case must change only the **authority**:

```java
@Test
void writeOnlyUserCannotReadInvoice() throws Exception {
    invoiceRepository.save(
        InvoiceFixtures.aDraftInvoice().build());

    mockMvc.perform(get("/api/invoices/inv-100")
            .with(jwt()
                .jwt(JwtFixtures.invoiceWriter(
                    "alice", "tenant-a"))
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_invoices.write"))))
            .andExpect(status().isForbidden());
}
```

The wrong-tenant case preserves the valid read scope:

```java
@Test
void readerFromAnotherTenantCannotReadInvoice()
        throws Exception {
    invoiceRepository.save(
        InvoiceFixtures.aDraftInvoice()
            .tenant("tenant-a")
            .owner("alice")
            .build());

    mockMvc.perform(get("/api/invoices/inv-100")
            .with(jwt()
                .jwt(JwtFixtures.invoiceReader(
                    "alice", "tenant-b"))
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_invoices.read"))))
            .andExpect(status().isForbidden());
}
```

The methods above are **illustrative snippets to drop into an integration test with matching endpoint, repository, and security rules**; they will not run standalone without a sample app. `invoiceRepository.save(...)` also assumes your project's repository provides a `save` method.

Important: `jwt()` **does not call a real decoder**. It lets you test HTTP authorities and domain policies independently. If the app intentionally returns 404 for cross-tenant record access, adjust the 403 assertion to match that contract and still verify no data leaks. Always include a same-tenant/same-owner positive control to confirm the request wasn't blocked by a routing error or missing dependency.

### Can `@WithMockUser` Replace JwtFixtures?

If a controller declares `@AuthenticationPrincipal Jwt jwt` or casts the principal to `Jwt`, you **cannot** substitute `@WithMockUser`: the generated principal is typically a username/password user without a `tenant_id` claim. Use `jwt()` when the API is protected by a JWT Resource Server; use `oidcLogin()` for OIDC Login principals; use `@WithMockUser` when the production code only needs user/roles.

## 9. WebTestClient: Same Data, Different Way to Attach Authentication

In WebFlux, the equivalent syntax uses `mockJwt()`, not MockMvc's `.with(jwt())`:

```java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockJwt;

@Test
void reactiveReaderCanAccessSameTenantInvoice() {
    invoiceTestRepository.put(
        InvoiceFixtures.aDraftInvoice()
            .tenant("tenant-a")
            .owner("alice")
            .build());

    webTestClient
        .mutateWith(mockJwt()
            .jwt(JwtFixtures.invoiceReader(
                "alice", "tenant-a"))
            .authorities(new SimpleGrantedAuthority(
                "SCOPE_invoices.read")))
        .get().uri("/api/invoices/inv-100")
        .exchange()
        .expectStatus().isOk();
}
```

This snippet is also a **sample method for a WebFlux integration test** with an isolated `invoiceTestRepository` per test (such as an in-memory adapter) and a real `SecurityWebFilterChain`. Never reference an arbitrary repository name in production code without providing its implementation.

The denied case preserves the authority:

```java
webTestClient
    .mutateWith(mockJwt()
        .jwt(JwtFixtures.invoiceReader(
            "alice", "tenant-b"))
        .authorities(new SimpleGrantedAuthority(
            "SCOPE_invoices.read")))
    .get().uri("/api/invoices/inv-100")
    .exchange()
    .expectStatus().isForbidden();
```

**Request isolation note:** configure `mutateWith(...)` per test/request; do not reuse a client already configured with another case's principal as a global shared mutable fixture. Also, if the app uses multiple `WebFilterChain`s or method security, ensure the test actually exercises the right security filter chain.

### Testing Reactive Services Outside HTTP

When testing a publisher directly without an HTTP exchange, use `ReactiveSecurityContextHolder`:

```java
Authentication alice = new JwtAuthenticationToken(
        JwtFixtures.invoiceReader("alice", "tenant-a"),
        List.of(new SimpleGrantedAuthority(
            "SCOPE_invoices.read")));

Mono<String> currentUser =
        ReactiveSecurityContextHolder.getContext()
            .map(context ->
                context.getAuthentication().getName());

StepVerifier.create(currentUser.contextWrite(
        ReactiveSecurityContextHolder.withAuthentication(alice)))
    .expectNext("alice")
    .verifyComplete();
```

`contextWrite(...)` attaches the security context to the **subscription created by StepVerifier**. It does not establish a logged-in session/`WebSession` and is not an HTTP authorization test. To verify owner/tenant policy in a reactive service, retrieve the JWT or principal from Reactor Context in the service and test the data branches as in section 7.

## 10. Test Factories Must Guarantee Isolation at Every Layer

| Stateful Layer | Cross-Test Leakage Risk | Mitigation |
|---|---|---|
| Java fixtures | Shared mutable builders, static maps/claims, mutated objects | Construct fresh objects; use records, `Map.copyOf`, `List.copyOf` |
| Thread-bound security context | Test manually sets `SecurityContextHolder` without clearing | Clean up in `@AfterEach` if set manually; prefer test helpers |
| Reactor Context | Manual `subscribe()`, sharing `cache()`d publishers with user data | Attach context per subscription; never cache identity data on singletons |
| MockMvc HTTP session | Another request inadvertently reuses a logged-in session | Fresh session for independent tests; reuse only when intentionally testing persistence |
| WebFlux WebSession | Cookies or `WebSession` leftover from previous test | Dedicated client/session, never share cookie jars arbitrarily |
| Database | Records with same ID/tenant from earlier test | Rollback/cleanup, fixture namespaces, reset seed data |
| Cache / authorized client store | Stale cached authorities/tokens/tenants | Reset or configure isolated store, clear exact keys |
| Clock / randomness | Tests depend on wall-clock time or random IDs | Fixed clock, descriptive and uniquely scoped IDs as needed |
| External IdP / JWKS | Live network calls, unstable key/token caches | Local stub/mock server and fresh decoder when needed |

### Isolating SecurityContextHolder in Synchronous Tests

When a unit test **manually manipulates** `SecurityContextHolder`, it must clear the state afterward, especially since JUnit reuses threads:

```java
@AfterEach
void clearManualSecurityContext() {
    SecurityContextHolder.clearContext();
}
```

Spring Security Test has mechanisms that automatically manage context for annotations/test listeners; you do not need to manually set static context when using `@WithMockUser`. The `clearContext()` line above is for situations where a test deliberately mutates the context via manual APIs.

In Reactive code, `ReactiveSecurityContextHolder.clearContext()` only transforms Reactor Context within a publisher chain; it does **not erase** state stored in `WebSession`/repositories across other requests.

## 11. Isolating Databases and HTTP Sessions Properly

A common misconception is thinking `@Transactional` on a test class always rolls back **all changes**. That holds for operations inside a matching **test-managed transaction**, but does not guarantee rollback of operations executed by an HTTP server running on another thread or process. For example:

- `MockMvc` on the same test thread can often participate in the test-managed transaction, depending on how controllers/services execute and transaction boundaries.
- `WebTestClient` hitting a real server with `@SpringBootTest(webEnvironment = RANDOM_PORT)` can trigger separate **server-side** transactions; rolling back the test transaction does not roll back the transaction on the other side.
- Reactive repositories have their own asynchronous transaction management; imperative `@Transactional` on a test is not a universal fix for every reactive pipeline.

Therefore, for database tests choose an explicit strategy: dedicated test schemas/databases, per-test cleanup, verified transactions within the right boundaries, or isolated suite containers/databases. For integration tests with a real server, seed data via proactive repository setup and delete the exact created IDs after the test, or reset the database through a deterministic procedure.

### Strategy: Separating Fixtures by ID

```java
Invoice invoice = InvoiceFixtures.aDraftInvoice()
        .id("inv-invoice-access-001")
        .tenant("tenant-test-a")
        .owner("alice")
        .build();
```

Meaningful IDs help diagnose failures. However, if tests run in parallel writing IDs to a shared database, use per-test namespaces or isolated stores. Do not scatter `UUID.randomUUID()` everywhere reflexively: randomness avoids ID collisions but makes failure logs hard to reproduce. When needed, derive IDs from the test case plus a deterministic execution-scope suffix.

For fake repositories in unit tests, the simplest pattern is **a dedicated Map per test**:

```java
Invoice invoice = InvoiceFixtures.aDraftInvoice().build();
Map<String, Invoice> stored = Map.of(invoice.id(), invoice);
InvoiceLookup lookup = id -> Optional.ofNullable(stored.get(id));
```

No data outside the test can affect this immutable `Map`. When testing writes, create a new fake repository per test and reset it in setup instead of sharing a static mutable map.

### When You Genuinely Need a Session Across Two Requests

A successful OIDC Login test may need to preserve the same cookie/session between the authorization redirect and the callback. That is **different** from accidentally sharing a session between two independent tests. Separate them deliberately:

| Goal | Session / Cookie |
|---|---|
| Independent role/tenant test | Create fresh, never depend on another test's session |
| Two requests within the same login session | Explicitly preserve the session within **the same test** |
| Logout test | Start with an authenticated session, log out, verify the next request is rejected |
| Concurrent users test | Two separate sessions, two separate principals, no shared `SecurityContext` |

Do not use `@Order` so Test A "logs in on behalf of" Test B. Every test must prepare its own preconditions.

## 12. Using Clock, Default Data, and Variants Safely

Implicit values frequently make tests flaky:

| Source of Variance | Example | Mitigation |
|---|---|---|
| Wall-clock time | Token expires at the exact second of execution | `Clock.fixed(...)` for services/validators that support it |
| Default timezone | Payment date flips between UTC and local time | `Instant`/`ZoneOffset.UTC` or an explicit zone |
| Random UUIDs | Asserting full response strings containing non-deterministic IDs | Fixed fixture IDs for isolated tests, namespaced for shared DBs |
| Collection ordering | Asserting the first authority on an unordered collection | Assert set membership or sort before comparing |
| Test execution order | Previous case mutated default data | Fresh factories and explicit cleanup |
| Decoder/IdP caches | Offline JWKS test still uses cached keys | Fresh decoder/cache when testing key-fetching paths |

Example controlling business time:

```java
Clock testClock = Clock.fixed(
        Instant.parse("2030-02-01T12:00:00Z"),
        ZoneOffset.UTC);

Instant now = Instant.now(testClock);
assertThat(now).isEqualTo(
        Instant.parse("2030-02-01T12:00:00Z"));
```

This uses `java.time.Clock`, without changing the JVM-wide clock. Services using a test clock must accept `Clock` via constructor or test configuration. Never assert against `LocalDate.now()` of the CI machine if behavior depends on date and timezone.

**Important boundary of JwtFixtures:** `expiresAt(...)` on a factory-built `Jwt` object keeps data consistent, but `jwt()`/`mockJwt()` do not necessarily invoke `JwtDecoder` or token validators. Thus never write "expired token returns 401" simply by passing a `Jwt` fixture with a past `exp` and expecting the mock to reject it. To test validation, use a real decoder with a controlled clock/policy or unit-test the validator directly.

## 13. Factories Let You Express Negative Cases Without "Accidentally Granting Access"

Each factory should keep denied variants readable. For example:

```java
// Passing control: read scope, matching user and tenant.
Jwt allowed = JwtFixtures.invoiceReader(
        "alice", "tenant-a");

// Change only tenant; scope and subject remain valid.
Jwt wrongTenant = JwtFixtures.invoiceReader(
        "alice", "tenant-b");

// Change only subject; scope and tenant remain valid.
Jwt wrongOwner = JwtFixtures.invoiceReader(
        "bob", "tenant-a");

// Change only scope; remaining attributes stay valid.
Jwt wrongScope = JwtFixtures.invoiceWriter(
        "alice", "tenant-a");
```

In HTTP tests, separately control the authorities attached to `Authentication`:

```java
// HTTP policy requires SCOPE_invoices.read.
mockMvc.perform(get("/api/invoices/inv-100")
        .with(jwt()
            .jwt(wrongScope)
            .authorities(new SimpleGrantedAuthority(
                    "SCOPE_invoices.write"))))
    .andExpect(status().isForbidden());
```

If you pass `wrongScope` yet explicitly attach `SCOPE_invoices.read` in the helper, HTTP security may still allow the request because the **mock authority** granted read access. That is not a Spring Security bug; it is a fixture/test design mistake creating **conflicting claims and authorities**.

Keep claims and authorities consistent in most tests. When you want to test the real converter, write a **dedicated test** setting claims and letting the app's converter derive authorities, rather than manually injecting authorities and claiming the converter works.

### Missing-Claim and Fail-Closed

Bad-data tests must be able to omit critical claims. For instance, building a mock JWT without `tenant_id`:

```java
Jwt noTenant = Jwt.withTokenValue("fixture-no-tenant")
        .header("alg", "RS256")
        .subject("alice")
        .issuedAt(Instant.parse("2025-01-01T00:00:00Z"))
        .expiresAt(Instant.parse("2035-01-01T00:00:00Z"))
        .claim("scope", "invoices.read")
        .build();

assertThrows(AccessDeniedException.class,
        () -> service.read("inv-100", noTenant));
```

This snippet belongs in the `InvoiceReadService` test from section 7, where `service` holds invoice `inv-100` in `tenant-a`. Since `jwt.getClaimAsString("tenant_id")` is `null`, the comparison against the invoice's tenant fails. **Never default to `tenant-a` when the claim is missing**; such a fallback turns a broken identity payload into unauthorized access.

## 14. Layering Tests to Avoid Over-Claiming

```mermaid
flowchart TB
    A["Factories only create test data"] --> B{"Verification goal?"}
    B -->|"Business access rules"| C["Service + InvoiceFixtures + JwtFixtures"]
    B -->|"HTTP authorization"| D["MockMvc jwt() / WebTestClient mockJwt()"]
    B -->|"OIDC principal mapping"| E["oidcLogin() / mockOidcLogin()"]
    B -->|"Password authentication"| F["AuthenticationManager + UserDetailsService"]
    B -->|"JWT signature/issuer/audience"| G["JwtDecoder + test signing keys/JWKS"]
    B -->|"OIDC Code flow"| H["Mock IdP + callback/token exchange"]
```

| Test Using Factory | What It Proves | What It Does Not Prove |
|---|---|---|
| `UserDetailsFixtures` + `user()` | Controller/rule sees mock user and authorities | Password encoder, account lock in authentication provider |
| `JwtFixtures` + `jwt()` | HTTP authorization with built claims/authorities | Signature, issuer/audience, JWKS, Bearer token parsing |
| `JwtFixtures` + `mockJwt()` | Reactive authorization with mock JWT principal | `ReactiveJwtDecoder` and network JWKS |
| `OidcUserFixtures` + `oidcLogin()` | Post-login logic reading `OidcUser`/claims | Browser redirect, ID token signature, nonce/token endpoint |
| `InvoiceFixtures` + fake repository | Owner/tenant business policy, DB-free | Transactions, query filters, database unique constraints |
| Factory + isolated DB test | Entity mapping, repository queries, seeded isolation | HTTP permissions if security filters are not wired |

Layering ensures each test fails for one clear reason. If the goal is checking tenant rules, you do not need an integration test calling a live OIDC provider. Conversely, if the goal is validating JWT signatures, testing with `JwtFixtures` and `mockJwt()` **skips the very component under test**.

## 15. Common Fixture Design Mistakes

| Symptom | Cause | Fix |
|---|---|---|
| Test passes alone but fails in full suite | Static mutable fixture, leftover DB/cache/session from prior test | Fresh fixtures, isolated repository, controlled cleanup |
| "Other tenant" test still returns 200 | Principal and invoice accidentally share the same tenant | Change only the tenant ID and inspect fixture values |
| Missing-scope test still returns 200 | Claim differs yet test helper still attaches allowed authority | Align claims and authorities; never over-grant permissions |
| Disabled-user test still enters controller | Helper mocked Authentication, bypassing login provider | Test real provider/`AuthenticationManager` if testing account lock |
| Expired-token test still returns 200 | `mockJwt()` does not invoke JWT validation | Test decoder/validator with a deterministic clock |
| OIDC test has email while production lacks it | Fixture defaults email in every case | Add `withoutEmail(...)` and test fallback handling |
| Cross-tenant invoice read test misses bug | Repository stub only ever returns matching-tenant invoices | Build domain data independently of principal, test negative case |
| Test relies on earlier test logging in | Shared `MockHttpSession`/`WebSession` across independent cases | New session per test; share only intentionally |
| Test changes issuer and claims signature failed | JWT factory only swaps claim, does not verify signature | Separate token validation from policy tests |
| Reactive test observes another principal | Cached publisher holds identity or detached subscription | Never cache user data; attach Reactor Context per subscription |

## 16. Checklist for Completing a Test Factory

Before adopting a shared factory across the module, verify:

1. Does every call return a fresh object/collection or an immutable object, sharing no mutable state?
2. Do factory names express clear intent such as `invoiceReader`, `withoutEmail`, or `aDraftInvoice`?
3. Is default data dummy data with no production credentials/PII and no unintended admin privileges?
4. Can it build cross-tenant, cross-owner, wrong-scope, missing-role, and missing-claim variants?
5. Do `sub`, `tenant_id`, `ownerId`, and `iss`/`aud` in control cases align with the policy under test?
6. Is the distinction clear between the `scope` claim and the actual `GrantedAuthority` attached by test helpers?
7. Is the right principal type used for the context: `UserDetails`, `Jwt`, or `OidcUser`?
8. Do tests manually clean up DB/cache/session/`SecurityContext` when needed with no execution-order dependency?
9. Is a fixed clock used for time-based rules so expiration never causes non-deterministic results?
10. Are passing controls paired with denied tests, varying only one condition per case?
11. Are mock-principal tests separated from real password provider, JWT decoder, and OIDC callback/token-exchange verification?

## 17. Lab Exercise

Build a test suite for a multi-tenant invoice API. Invoices have `id`, `tenantId`, `ownerId`, `amountCents`, and `status`. HTTP GET requires `SCOPE_invoices.read`, while the service allows only the owner in the same tenant to read a record.

1. Write `UserDetailsFixtures` producing a reader, a user missing roles, and a locked user. Explain why testing authorization with `user()` differs from real password authentication testing.
2. Write `JwtFixtures` producing mock tokens for `alice/tenant-a` with read scope, write scope, and an `alice/tenant-b` variant. Never use production tokens.
3. Write `OidcUserFixtures` with ID token claims `sub`, `iss`, `aud`, `tenant_id`; add a variant missing `email`.
4. Write `InvoiceFixtures` returning a fresh builder per call; create one invoice owned by `alice/tenant-a` and another owned by `bob/tenant-a`.
5. Test the service policy using an isolated fake repository: `alice/tenant-a` can read, `alice/tenant-b` is denied, `bob/tenant-a` is denied. Keep one variable changing per test.
6. Use `MockMvc.jwt()` to verify the endpoint permits `SCOPE_invoices.read` and denies `SCOPE_invoices.write`; add a valid-scope wrong-tenant case.
7. Write the equivalent Reactive test using `WebTestClient.mutateWith(mockJwt())`; explain why Servlet's `jwt()` does not fit.
8. Use `oidcLogin()` or `mockOidcLogin()` to test a controller consuming `OidcUser`; add a test for the missing `email` field.
9. Write a case receiving a `Jwt` missing `tenant_id`, ensuring the service rejects it instead of falling back to a default tenant.
10. Run tests in varied orders and in parallel in an appropriate environment; prove no static mutable fixture, session, or cache leaks identity.
11. Propose separate tests for JWT signature/issuer using a real decoder, OIDC callbacks using a mock IdP, and locked-user login using an authentication provider; do not substitute mock factories.

**Completion criteria:** factories clarify **identity, authorities, claims, and domain resources**; each scenario has isolated fixtures, positive controls, and single-variable negative cases. HTTP tests use the appropriate Servlet/Reactive helpers; data tests enforce tenant/owner; real token tests are separated from mock-principal tests. The suite has no execution-order dependencies and does not accidentally grant access through overly broad defaults.
