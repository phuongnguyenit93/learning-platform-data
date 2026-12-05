# Distinguishing Security Tests from Architectural Verification

## 1. One application, two completely different kinds of questions

In the **SPRING_MODULITH_VERIFICATION_TESTING** module, we verify application **architectural boundaries** using `ApplicationModules` and inter-module dependency rules; alongside `@ApplicationModuleTest`, event testing, database testing, integration testing, and CI quality gates to prevent regressions. In the **Security testing** chapter, distinguishing **security tests** from **architectural verification** determines which tests actually protect access control.

Two sample questions:

- **Architecture:** "Does the `billing` module illegally depend on `identity.internal` or create a dependency cycle with `order`?"
- **Security:** "Can user `alice` lacking `billing:read` or not owning invoice B read invoice B?"

Even though both can use JUnit 5 and return green/red results, these two checks **observe completely different properties**.

| Perspective | Architectural verification | Security test |
| --- | --- | --- |
| **Subject** | Code dependency graph, API/internal package boundaries, module rules | **Authentication** behavior, **authorization**, data isolation, HTTP/method/event policies |
| **Inputs** | Bytecode/classes, module declarations, allowed dependencies | Principal/authority, resource ID, request, token, SecurityContext, data |
| **Typical check** | `ApplicationModules.of(Application.class).verify()` | `@WithMockUser`, `MockMvc`, method security, negative authorization assertions |
| **Pass signal** | Zero violations of configured module rules | Right principal allowed; wrong principal denied; no data/side effects leaked |
| **Excels at catching** | Internal package imports, module cycles, dependencies outside allow-list | Broken access control, IDOR/BOLA, missing authority, misconfigured filter chain/CSRF |
| **Does not prove** | Runtime authorization enforcement; 401/403; tenant data isolation | Module dependency DAG or ban on importing `identity.internal` |
| **Needs Docker?** | No | Not mandatory; only needed when claims depend on real DB/broker/token infrastructure |

**Core message:** **being architecturally valid does not mean authorization is safe**, and a passing security test also **does not prove** the system honors module boundaries.

A module can use only `identity`'s public API and still return someone else's invoice by mistake. Conversely, an endpoint can enforce roles accurately while `billing` illegally imports `identity.internal.JwtSecretLoader`.

### Do not equate "security" with "running with Spring Security"

A test annotated with `@WithMockUser` proves nothing if the actual method **lacks** an authorization interceptor or the test invokes a mock instead of the protected bean. A `MockMvc` test returning HTTP 200 proves nothing about 401/403 without **negative cases**.

This lesson uses **one unified use case—reading an owner's invoice**—to separate three pieces of evidence:

1. Module structure is intact.
2. The service rejects principals lacking permission or not owning the invoice.
3. The HTTP filter chain returns 401/403 properly on invalid requests.

## 2. Build a risk matrix: the bugs to catch determine the test type

Before writing tests, create a **security evidence sheet**: the claim, the failure mode to catch, and an oracle strong enough to refute false claims.

| Claim | Failure mode to catch | Appropriate test | Oracle |
| --- | --- | --- | --- |
| `billing` does not import `identity.internal.*` | Developer accesses another module's internal implementation | Architectural verification | `verify()` throws violation |
| `billing` depends only on permitted modules | Dependency added outside `allowedDependencies` | Architectural verification | `verify()` throws violation |
| Only users with `billing:read` can call the service | `@PreAuthorize` removed or method security disabled | **Method security test on Spring proxy** | Missing authority → `AccessDeniedException` |
| User A cannot read B's invoice | Only role checked, owner/tenant forgotten | **Object-level authorization test** | A with role still denied on B's invoice |
| Unauthenticated requests cannot fetch invoices | HTTP filter chain leaves endpoint open | **MockMvc + real SecurityFilterChain** | Anonymous GET → HTTP 401 with HTTP Basic |
| Authenticated user lacking authority is blocked | Wrong request matcher or overly broad `permitAll` | MockMvc + security filters | HTTP 403 |
| POST missing CSRF token is blocked (when CSRF enabled) | CSRF filter accidentally disabled | MockMvc with/without `csrf()` | 403 or policy-compliant outcome |
| JWT with bad signature/issuer/audience is rejected | Misconfigured decoder/validator | Resource-server integration with signed/invalid tokens | HTTP 401 and no business call |
| Broker events cannot spoof users | Listener trusts `userId` in payload | Security test at consumer/command boundary | Forged principal fails policy |
| DB queries never leak other tenants | Repository omits `tenant_id` predicate | DB integration/authorization test | Results belong only to permitted tenant |

**Decisive point:** `ApplicationModules.verify()` does not inspect HTTP requests, JWT claims, or logged-in users. It checks **module structural rules**, rather than executing an authentication/authorization flow.

Conversely, `@WithMockUser` only populates a fake test identity in Spring `SecurityContext`. It **does not** analyze module cycles, nor does it verify JWT signatures, token expiration, or issuers.

### Diagram for choosing the right evidence

```mermaid
flowchart TD
    A["Claim to prove"] --> B{"Inter-module dependency rule?"}
    B -->|"Yes"| C["ApplicationModules.verify()"]
    B -->|"No"| D{"Permission on service/object?"}
    D -->|"Yes"| E["Spring method security + principal + negative cases"]
    D -->|"No"| F{"HTTP authentication/filter?"}
    F -->|"Yes"| G["MockMvc + production SecurityFilterChain"]
    F -->|"No"| H{"Token/DB/broker/integration?"}
    H -->|"Yes"| I["Integration test with relevant dependency"]
    H -->|"No"| J["Redefine threat and oracle"]
    C --> K["CI architecture gate"]
    E --> L["CI security behavior gate"]
    G --> L
    I --> L
```

A quality test must **state explicitly what it does not prove**. For example, an HTTP 403 check on a missing role does not prove IDOR safety: a user holding `billing:read` could still read someone else's invoice if ownership checks are missing.

## 3. Architectural verification: verifying boundaries, not running authorization

Spring Modulith discovers application modules from package structure and enforces default verification rules via `ApplicationModules.verify()`. Per official documentation, the main rule groups include:

- Dependencies between modules must not form **cycles**.
- External modules may access only another module's **public API package** or published named interfaces, never arbitrarily importing internal packages.
- When `@ApplicationModule(allowedDependencies = ...)` is declared, dependencies outside the allow-list are rejected.

### 3.1. JUnit architecture test independent of Docker and Spring Context

Suppose the application entry class is `com.acme.Application`:

`src/test/java/com/acme/ModuleBoundariesTests.java`:

```java
package com.acme;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleBoundariesTests {

    @Test
    void modulesRespectDeclaredBoundaries() {
        ApplicationModules.of(Application.class).verify();
    }
}
```

**What is proven:**

- The module graph does not violate structural rules enforced by `verify()`.
- No `@SpringBootTest`, no fake users, no datasource, and no Docker needed.
- If `billing` imports a class in an unpublished internal package of `identity`, the check must fail (unless the module is explicitly declared "open" or has an intentionally configured architectural exception).

**What is NOT proven:** that controllers have a registered `SecurityFilterChain`, that `@EnableMethodSecurity` is active, that anonymous users are blocked, or that user A cannot view invoice B.

### 3.2. Anti-example: code obeying import rules yet still insecure

```java
package com.acme.billing;

// Assume this is identity's public API:
import com.acme.identity.CurrentUser;

class InvoiceLookup {

    private final CurrentUser currentUser;

    InvoiceLookup(CurrentUser currentUser) {
        this.currentUser = currentUser;
    }

    // Logic bug: checks only login, fails to verify
    // whether invoice.ownerId equals currentUser.id.
    Invoice loadAnyInvoice(java.util.UUID id) {
        return findInvoiceById(id);
    }
}
```

`findInvoiceById(...)` in this snippet is an **illustrative** business method. Importing `CurrentUser` via public API can be completely valid architecturally; the method still suffers from **Broken Object Level Authorization (BOLA/IDOR)**.

### 3.3. Negative verification for architecture rules

On an isolated experimental branch:

1. Temporarily add an import of `com.acme.identity.internal.*` into the `billing` module.
2. Run `ModuleBoundariesTests` and confirm it fails due to the architectural violation.
3. Revert the change.
4. Re-run and confirm it passes.

Never do this directly on a shared branch or leave intentional bugs in production code.

**Limitation:** custom ArchUnit rules can check for the presence of annotations like `@PreAuthorize` in certain locations, yet **the presence of an annotation does not prove the runtime interceptor works or the policy is correct**. Security behavior must be tested by execution.

## 4. Unified use case: reading an invoice by authority and owner

Suppose the `billing` module exposes `GET /api/invoices/{id}`. Security policy:

- Unauthenticated users cannot read (HTTP 401 with HTTP Basic in the illustrative config).
- Authenticated users **without the `billing:read` authority** are blocked (HTTP 403).
- Users with `billing:read` may read only **invoices they own**.
- Service calls from internal code must obey the same policy, not just controller requests.

### 4.1. Domain and repository contract

`src/main/java/com/acme/billing/Invoice.java`:

```java
package com.acme.billing;

import java.util.UUID;

public record Invoice(UUID id, String owner, long amountCents) {}
```

`src/main/java/com/acme/billing/InvoiceRepository.java`:

```java
package com.acme.billing;

import java.util.Optional;
import java.util.UUID;

public interface InvoiceRepository {
    Optional<Invoice> findById(UUID id);
}
```

The repository is a **port**. In method-security tests, we mock the repository to deterministically return invoices owned by `alice` or `bob`. That check **does not need a real DB** because the claim is authorization. Real DB/tenant query tests must be written separately when the risk lies in SQL.

### 4.2. The service as a key enforcement point

`src/main/java/com/acme/billing/InvoiceQueries.java`:

```java
package com.acme.billing;

import java.util.NoSuchElementException;
import java.util.UUID;

import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.stereotype.Service;

@Service
public class InvoiceQueries {

    private final InvoiceRepository repository;

    public InvoiceQueries(InvoiceRepository repository) {
        this.repository = repository;
    }

    @PreAuthorize("hasAuthority('billing:read')")
    public Invoice byId(UUID id) {
        Invoice invoice = repository.findById(id)
                .orElseThrow(() ->
                        new NoSuchElementException("Invoice not found"));

        Authentication current =
                SecurityContextHolder.getContext()
                        .getAuthentication();

        // Object-level check: having the authority is not enough.
        if (current == null
                || !invoice.owner().equals(current.getName())) {
            throw new AccessDeniedException(
                    "Not permitted to read this invoice");
        }

        return invoice;
    }
}
```

We deliberately use **two layers of checks**:

1. `@PreAuthorize` blocks users lacking the authority early.
2. Ownership check blocks users who have the authority yet **do not own the invoice**.

This prevents the mistake of testing only role checks while omitting `owner`/`tenant`. In multi-tenant applications, policies can be richer—for instance checking both tenant membership and scoped resource permissions; never trust a client-supplied `ownerId`.

### 4.3. Enabling method security via production configuration

`src/main/java/com/acme/billing/BillingMethodSecurity.java`:

```java
package com.acme.billing;

import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration(proxyBeanMethods = false)
@EnableMethodSecurity
class BillingMethodSecurity {
}
```

**Note:** Spring Boot Starter Security **does not automatically enable method-level authorization**. `@EnableMethodSecurity` or equivalent configuration is required. Without the interceptor active, placing `@PreAuthorize` on a method allows service calls to run as plain methods.

Tests must invoke `InvoiceQueries` through its **Spring-managed proxy**. Using `new InvoiceQueries(mockRepository)`, self-invocation, or non-proxied method calls bypasses `@PreAuthorize`. Direct unit tests can verify ownership logic, but **do not prove method security**.

## 5. `@ApplicationModuleTest`: testing runtime authorization at the module boundary

Below is the core test suite of this lesson. It starts no HTTP server and needs no Docker, yet **boots the real Spring module and method-security interceptor**.

### 5.1. Test dependencies

Use starters matching your project version: `spring-modulith-starter-test`, `spring-boot-starter-test`, `spring-boot-starter-security`, and `spring-security-test`. With `@MockitoBean`, Spring Framework **6.2+** is required. Compatible Spring Boot 3.4/3.5 + Spring Modulith is one option; projects on Spring Boot 4 may have different packages for some HTTP test annotations shown later.

### 5.2. JUnit example covering all four allow/deny branches

`src/test/java/com/acme/billing/InvoiceAuthorizationModuleTests.java`:

```java
package com.acme.billing;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.BDDMockito.given;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

import java.util.Optional;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.aop.support.AopUtils;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Import;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.test.context.support.WithAnonymousUser;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@ApplicationModuleTest
@Import(BillingMethodSecurity.class)
class InvoiceAuthorizationModuleTests {

    @Autowired InvoiceQueries queries;

    @MockitoBean InvoiceRepository repository;

    @Test
    void securityAdviceIsActuallyActive() {
        // Guard against false passes from invoking an unproxied bean.
        assertThat(AopUtils.isAopProxy(queries)).isTrue();
    }

    @Test
    @WithMockUser(username = "alice",
                  authorities = "billing:read")
    void ownerWithReadAuthorityCanRead() {
        UUID id = UUID.randomUUID();
        Invoice invoice = new Invoice(id, "alice", 42_000);

        given(repository.findById(id))
                .willReturn(Optional.of(invoice));

        assertThat(queries.byId(id)).isEqualTo(invoice);
        verify(repository).findById(id);
    }

    @Test
    @WithMockUser(username = "alice",
                  authorities = "billing:write")
    void missingReadAuthorityIsDeniedBeforeRepositoryCall() {
        UUID id = UUID.randomUUID();

        assertThatThrownBy(() -> queries.byId(id))
                .isInstanceOf(AccessDeniedException.class);

        verifyNoInteractions(repository);
    }

    @Test
    @WithMockUser(username = "alice",
                  authorities = "billing:read")
    void readerCannotReadAnotherOwnersInvoice() {
        UUID id = UUID.randomUUID();

        given(repository.findById(id))
                .willReturn(Optional.of(
                        new Invoice(id, "bob", 42_000)));

        assertThatThrownBy(() -> queries.byId(id))
                .isInstanceOf(AccessDeniedException.class);

        verify(repository).findById(id);
    }

    @Test
    @WithAnonymousUser
    void anonymousIsDenied() {
        assertThatThrownBy(() ->
                queries.byId(UUID.randomUUID()))
                .isInstanceOf(AccessDeniedException.class);

        verifyNoInteractions(repository);
    }
}
```

**Expected outcomes:**

| Test | Input | Oracle |
| --- | --- | --- |
| Proxy active | Spring bean `InvoiceQueries` | `AopUtils.isAopProxy(...) == true` |
| Owner allowed | `alice` with `billing:read`, invoice owner `alice` | Returns the exact invoice |
| Missing authority | `alice` with only `billing:write` | `AccessDeniedException` **before** calling repo |
| IDOR/BOLA | `alice` has read authority, invoice owner `bob` | `AccessDeniedException` after checking owner |
| Anonymous | Anonymous authentication | Denied without querying repo |

**Why is this a security test rather than architectural verification?** It establishes real principals in `SecurityContext`, invokes the service's **Spring proxy**, and observes allow/deny outcomes as principals or resources vary.

**Why is architectural verification still needed?** Not a single line above analyzes module cycles or internal package imports. Same-package mocks do not prove module boundaries are respected.

### Conditions to prevent false-green results

- `BillingMethodSecurity` above is **production configuration** imported into the test; never invent a weaker policy just to pass tests.
- `@MockitoBean InvoiceRepository` replaces the repository, **not** `InvoiceQueries` which is the subject under test.
- `@WithMockUser` supplies a fake user, not validating passwords, token signatures, or database users.
- Stubbed `alice/bob` ownership data serves **policy tests**; SQL tenant-isolation tests must use a real repository/database when proving queries filter by tenant properly.
- `AopUtils.isAopProxy` only detects whether a proxy exists; **it does not replace** negative tests. A proxy might exist solely for transactions or other advice.

If a test merely asserts `queries.byId(id) != null` as an admin, accidentally deleting `@PreAuthorize` will not fail it. The negative tests here force actual policy enforcement.

## 6. MockMvc: testing the HTTP filter chain, not just the service method

Tests in section 5 exercise method security but **do not** pass through the Servlet `SecurityFilterChain`. An unauthenticated HTTP request can be handled differently by the filter chain than a direct Java call to the service. We need a dedicated check at the **transport boundary**.

### 6.1. Controller returning a DTO without exposing excess data

`src/main/java/com/acme/billing/InvoiceController.java`:

```java
package com.acme.billing;

import java.util.UUID;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/invoices")
public class InvoiceController {

    private final InvoiceQueries queries;

    public InvoiceController(InvoiceQueries queries) {
        this.queries = queries;
    }

    @GetMapping("/{id}")
    public InvoiceView get(@PathVariable UUID id) {
        Invoice invoice = queries.byId(id);
        return new InvoiceView(
                invoice.id(), invoice.amountCents());
    }

    public record InvoiceView(UUID id, long amountCents) {}
}
```

The controller does not decide ownership itself—it delegates to `InvoiceQueries` so both HTTP entry points and Spring beans invoking the service through its proxy enforce the same policy.

### 6.2. Production filter chain applied to the right paths

`src/main/java/com/acme/billing/BillingHttpSecurity.java`:

```java
package com.acme.billing;

import static org.springframework.security.config.Customizer.withDefaults;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration(proxyBeanMethods = false)
@EnableWebSecurity
class BillingHttpSecurity {

    @Bean
    SecurityFilterChain billingChain(HttpSecurity http)
            throws Exception {

        http.authorizeHttpRequests(auth -> auth
                .requestMatchers(
                        HttpMethod.GET, "/api/invoices/**")
                .hasAuthority("billing:read")
                .anyRequest().authenticated())
            .httpBasic(withDefaults());

        return http.build();
    }
}
```

This configuration is **illustrative for HTTP Basic** so anonymous GETs clearly yield `401`. Production projects using OAuth2/JWT, sessions, or multiple `SecurityFilterChain` beans must use their **real configuration**; never alter production config just to match an example.

### 6.3. `@WebMvcTest` + MockMvc with both positive and negative controls

Example imports for **Spring Boot 3.4/3.5** use `org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest`. Spring Boot 4 uses the new package `org.springframework.boot.webmvc.test.autoconfigure.WebMvcTest`; pick the package matching your project's BOM.

`src/test/java/com/acme/billing/InvoiceHttpSecurityTests.java`:

```java
package com.acme.billing;

import static org.mockito.BDDMockito.given;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.context.annotation.Import;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(InvoiceController.class)
@Import(BillingHttpSecurity.class)
class InvoiceHttpSecurityTests {

    @Autowired MockMvc mvc;

    @MockitoBean InvoiceQueries queries;

    @Test
    void anonymousGetReturns401() throws Exception {
        UUID id = UUID.randomUUID();

        mvc.perform(get("/api/invoices/{id}", id))
                .andExpect(status().isUnauthorized());

        verifyNoInteractions(queries);
    }

    @Test
    void authenticatedUserWithoutReadAuthorityGets403()
            throws Exception {
        UUID id = UUID.randomUUID();

        mvc.perform(get("/api/invoices/{id}", id)
                .with(user("alice").authorities(
                        new SimpleGrantedAuthority(
                                "billing:write"))))
                .andExpect(status().isForbidden());

        verifyNoInteractions(queries);
    }

    @Test
    void readerIsAllowedThroughFilterChain() throws Exception {
        UUID id = UUID.randomUUID();

        given(queries.byId(id))
                .willReturn(new Invoice(id, "alice", 42_000));

        mvc.perform(get("/api/invoices/{id}", id)
                .with(user("alice").authorities(
                        new SimpleGrantedAuthority(
                                "billing:read"))))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.id")
                        .value(id.toString()))
                .andExpect(jsonPath("$.amountCents")
                        .value(42_000));
    }
}
```

**What this check actually measures:**

- Anonymous request → **401** via HTTP Basic entry point and policy.
- Authenticated user lacking authority → **403**.
- Authorized user → request reaches controller and returns the expected DTO.

**Intentional limitation:** `@WebMvcTest` over a **mocked `InvoiceQueries`** verifies **HTTP authorization/filtering**. It **does not** prove object ownership logic in the service; section 5 provides a dedicated test for that. With only this MockMvc test, an IDOR bug in `InvoiceQueries` would be masked by the mock.

### Ensure security filters are actually installed

`@WebMvcTest` normally auto-configures `MockMvc` with security filters when the right dependencies are present. If building `MockMvc` manually via `MockMvcBuilders.standaloneSetup(...)`, intentionally integrate `springSecurity()`/the filter chain; otherwise tests may accidentally **bypass security**.

Tests should import **production `BillingHttpSecurity`**, never defining a `permitAll()` filter chain in tests and calling the result security regression protection.

## 7. Three security gaps architecture tests cannot fill

Even when `ApplicationModules.verify()` and tests in sections 5–6 are green, you must still identify **other** risks according to your threat model.

### 7.1. CSRF when the application uses sessions/cookies

With Spring Security CSRF enabled and state-changing endpoints (POST/PUT/DELETE), MockMvc can verify:

```java
// Applies when the app ACTUALLY exposes
// POST /api/invoices/{id}/approve and CSRF is enabled.

mvc.perform(post("/api/invoices/{id}/approve", id)
        .with(user("alice").authorities(
                new SimpleGrantedAuthority("billing:approve"))))
        .andExpect(status().isForbidden());

mvc.perform(post("/api/invoices/{id}/approve", id)
        .with(user("alice").authorities(
                new SimpleGrantedAuthority("billing:approve")))
        .with(csrf()))
        .andExpect(status().is2xxSuccessful());
```

Additional static imports: `MockMvcRequestBuilders.post` and `SecurityMockMvcRequestPostProcessors.csrf`. This snippet is an **extension template for real endpoints**, not runnable against the GET-only controller in section 6.

**Do not conclude every REST API requires CSRF:** stateless bearer-token systems not relying on browser cookies may choose another policy per their threat model. When testing CSRF, use the **production `SecurityFilterChain`**, never toggling CSRF arbitrarily to make assertions pass.

### 7.2. JWT simulation does not prove signature validation

With Spring Security resource servers, MockMvc supports:

```java
mvc.perform(get("/api/invoices/{id}", id)
        .with(jwt().authorities(
                new SimpleGrantedAuthority("SCOPE_billing.read"))))
        .andExpect(status().isOk());
```

This is a **template when the project already configures a resource server and endpoint policy**; do not apply it verbatim to the HTTP Basic/`billing:read` policy in section 6. Import `SecurityMockMvcRequestPostProcessors.jwt`.

`jwt()` builds a **fake JWT for authorization testing**, bypassing real signature verification via `JwtDecoder`. It is useful for testing claims/authority mapping and permissions, **not** for proving signatures, issuers, audiences, expiration, or JWK rotation of production tokens.

To prove **token validation**, write a separate check sending validly and invalidly signed tokens through the **real** security filter chain/resource-server configuration, using a real decoder/validator and trusted test keys (or a controlled test issuer container). The expected oracle is typically `401` for invalid tokens, never authenticated.

### 7.3. Object ownership differs from request authorization

A user holding `billing:read` can still access `GET /api/invoices/{idOfBob}` if the service or repository forgets ownership checks. `requestMatchers(...).hasAuthority("billing:read")` is **coarse-grained authorization**; it does not cover object-level access.

The test in section 5 catches that bug when `InvoiceQueries.byId(id)` executes under `@WithMockUser(username="alice")` and the repository returns an invoice owned by `bob`.

If the risk is **SQL tenant scoping**, tests must again use a real repository/database: mocking `InvoiceRepository` to return a fake invoice can prove the service's owner guard, **not** `WHERE tenant_id = ?` queries or PostgreSQL row-level security.

## 8. Module tests, events, and asynchronous security boundaries

Spring Modulith `@ApplicationModuleTest` runs the current module (default `STANDALONE`), or adds dependencies per bootstrap mode. It provides a module testing environment yet **does not automatically ensure** HTTP security config, method-security config, and actor context are all present.

### 8.1. Mistake: using module tests to replace HTTP tests

```java
@ApplicationModuleTest
class BillingModuleTests {
    @Autowired InvoiceQueries queries;
}
```

The class above **does not by default prove** that `/api/invoices/**` requests pass through the right HTTP security filter. The test invokes the service via Java, bypassing HTTP filters. Use `MockMvc`/Servlet tests when claims involve 401/403 status codes, route matchers, CSRF, or authentication entry points.

### 8.2. Mistake: mocking the service under test so method security never runs

```java
@ApplicationModuleTest
class BillingAuthorizationTests {

    @MockitoBean InvoiceQueries queries; // Mocking the very subject under test!
}
```

When `InvoiceQueries` is mocked, `@PreAuthorize`, ownership checks, and production side effects do not execute. To test method security, **inject the real `InvoiceQueries`**, mocking only repositories or external ports **outside the claim**.

### 8.3. Event listeners do not automatically inherit principals

`@ApplicationModuleListener` typically executes **asynchronously and after commit**. `SecurityContextHolder` commonly uses ThreadLocal storage, so `@WithMockUser` on the JUnit thread **does not guarantee** the principal automatically transfers to the listener thread.

```mermaid
sequenceDiagram
    participant T as JUnit thread / alice
    participant B as Billing command
    participant P as Event publisher
    participant L as Async module listener
    participant D as Database

    T->>B: Command(id) under principal alice
    B->>B: Authenticate + authorize resource
    B->>P: Publish approved domain event
    P->>L: After commit, different thread
    Note over L: No alice SecurityContext by default
    L->>D: Process event per contract and idempotency
```

Therefore **never** write listeners that implicitly rely on `SecurityContextHolder.getContext().getAuthentication().getName()` and assume `@WithMockUser` tests proved it works on an async executor.

Clear division of responsibilities:

1. **Entry point/command**: authenticate and authorize the actor before publishing events.
2. **Event contract**: carry approved business data and appropriate correlation/tenant IDs; any actor ID for auditing must come from a **trusted source**, not an unverified client-supplied string.
3. **Consumer/listener**: validate data and system permissions matching the event's trust level, idempotency, and resource ownership; never "borrow" privileges from another user thread.
4. **Tests**: verify unauthorized users **produce zero** events/DB mutations; valid events are processed properly by listeners; forged events from untrusted sources are never accepted by default.

If the application genuinely needs to propagate security contexts across threads, implement it with appropriate `DelegatingSecurityContext...`/executor mechanisms and test it separately. Context propagation can create **privilege leakage risks** if thread pools or contexts are not cleaned up properly.

### Which claim requires which test?

| Claim | Appropriate test |
| --- | --- |
| Cannot call billing command without authority | Method security/module test |
| Anonymous HTTP requests are blocked | MockMvc filter-chain test |
| No event is published if command is denied | Security + event publication assertion at command boundary |
| Listener handles approved events properly | `Scenario`/integration test checking event ID/DB state |
| Async listener has expected SecurityContext | Dedicated propagation/clearing test, never inferred from `@WithMockUser` |
| Only allowed module APIs are accessed | `ApplicationModules.verify()` |

## 9. Negative testing: proving the two quality gates do not mask each other's bugs

A strong suite deliberately asks: **if the target defect occurs, which check must fail?**

| Hypothetical change on experimental branch | Architectural verification | Security tests |
| --- | --- | --- |
| `billing` illegally imports `identity.internal.SecretProvider` | **FAIL** | May still pass |
| Cycle `billing → order → billing` introduced | **FAIL** | May still pass |
| `@PreAuthorize` deleted from `InvoiceQueries.byId` | May pass | **Missing-authority negative test FAILS** |
| `invoice.owner()` ownership check removed | May pass | **Cross-owner test FAILS** |
| GET invoices matcher changed to `permitAll()` | May pass | **MockMvc anonymous 401 test FAILS** |
| `hasAuthority("billing:read")` replaced with `authenticated()` | May pass | **MockMvc 403 test FAILS** |
| `@EnableMethodSecurity` removed from production context | May pass | Method-security test must fail if using real production config |
| SQL filter `WHERE tenant_id=?` deleted | May pass | DB/tenant isolation integration test must fail |
| Simulated JWT via `jwt()` while prod token validator is broken | May pass | JWT simulation **may pass**; token-validation integration needed |

**Safe practice:** perform mutations on an isolated branch, run the right tests, revert the code, and re-run. Never disable security intentionally in production or on a shared branch.

### Two false-green patterns to watch for

**False green 1 — Test has a user but lacks the interceptor:**

```java
@WithMockUser(authorities = "billing:read")
@Test
void happyPathOnly() {
    assertThat(queries.byId(id)).isNotNull();
}
```

If `@PreAuthorize` is deleted or `@EnableMethodSecurity` is off, this positive test still passes. That is why you need cases where **missing authority is denied** and tests run through the Spring proxy.

**False green 2 — HTTP security test mocks only the service:**

```java
@MockitoBean InvoiceQueries queries;
```

If a test merely sends GET with the right role and receives 200 from a mock, it does not test IDOR inside `InvoiceQueries`. You need both **module-level service authorization tests** and **HTTP filter tests**, or a deliberate full-path integration test.

### Avoid testing "by annotation inventory"

An ArchUnit rule requiring `@PreAuthorize` on every controller can be a useful **convention guard** in a codebase, yet it misses global request authorization, custom annotations, service-layer security, or methods bypassing AOP proxies. Nor does it verify per-object permissions.

**Distinction:** static conventions help **spot suspicious gaps**; behavioral tests prove allow/deny behavior at runtime.

## 10. CI quality gates, checklist, and exercises

### 10.1. Layering quality gates

```mermaid
flowchart LR
    A["Commit / PR"] --> B["Module structure verify"]
    B --> C["Service authorization tests"]
    C --> D["HTTP filter-chain tests"]
    D --> E["Tenant / JWT / event integration where risky"]
    E --> F["CI PASS"]
```

| Gate | Test suite | Docker | Required signal |
| --- | --- | --- | --- |
| **Architecture** | `ApplicationModules.verify()` | No | Zero dependency cycles / internal accesses |
| **Method security** | `@ApplicationModuleTest` + `@WithMockUser`/`@WithAnonymousUser` | Not required | Missing authority and cross-owner both denied |
| **HTTP security** | `@WebMvcTest` + production `SecurityFilterChain` + `MockMvc` | No | Anonymous 401, missing authority 403, valid user 200 |
| **Data/tenant** | Repository/query on real DB or RLS policy | May need Testcontainers | Zero rows leaked from other tenants |
| **Token validation** | Resource server + real test keys/decoder | Depends on setup | Invalid/expired/wrong-issuer tokens return 401 |
| **Event/integration** | Command security + listener + storage/broker | When claim needs it | Denied commands cause zero side effects; listeners process properly |

**Never let mandatory security tests become SKIPPED just because Docker is missing if the threat involves real databases or brokers.** Separate Docker-free gates from infrastructure-backed gates and verify executed test counts in reports.

### 10.2. Required dependencies for the example

Depending on the Spring Boot BOM, the test suites use:

- `org.springframework.modulith:spring-modulith-starter-test` for `@ApplicationModuleTest`.
- `org.springframework.boot:spring-boot-starter-test`, JUnit 5, Mockito, AssertJ.
- `org.springframework.boot:spring-boot-starter-security` and `org.springframework.security:spring-security-test`.
- Spring Web MVC starter/test auto-configuration for `@WebMvcTest` and `MockMvc`.
- Spring Framework 6.2+ when using `@MockitoBean`.

**Versions must match**; with Spring Boot 4, some starters/modules and MVC test annotation packages differ from Boot 3.x. Never mix imports from two major versions. Examples are authored as logic and API patterns; compilation/execution was not run while writing this content.

### 10.3. Self-check checklist

- [ ] **Two independent gates** exist: module architecture and authorization behavior.
- [ ] Architecture test calls `ApplicationModules.of(Application.class).verify()` on the real application class.
- [ ] Architecture tests are never treated as a "security pass" merely because module dependencies are valid.
- [ ] Method security is enabled in **production configuration**, not just in tests.
- [ ] Service under test is a **real Spring bean via proxy**, never `new` or `@MockitoBean` on the subject itself.
- [ ] Cases cover valid permission, missing permission, anonymous, and **valid permission with wrong owner/tenant**.
- [ ] Not asserting only HTTP 200; includes 401/403 or equivalent per the real entry point.
- [ ] `MockMvc` includes security filters and imports the production `SecurityFilterChain`.
- [ ] MockMvc tests that mock the service accurately state their scope: HTTP boundary only, not service IDOR.
- [ ] JWT simulation is never used as proof of signature or token validation.
- [ ] CSRF is verified whenever part of the threat model; never disabled arbitrarily in tests.
- [ ] SecurityContext in async listeners has dedicated tests if the app requires propagation.
- [ ] Data/tenant isolation tests use a real DB when claims rely on SQL/RLS.
- [ ] CI inspects test reports to avoid a green gate where all tests were skipped.
- [ ] At least one **negative mutation** has been tried for each gate type.

### 10.4. Practice exercises

1. **Classify claims:** What test types and oracles are needed for "`billing` does not import `identity.internal`" vs. "`alice` cannot read `bob`'s invoice"?
2. **Structure:** Write `ModuleBoundariesTests` using `ApplicationModules.verify()`. Introduce an illegal import on a test branch and observe the failure.
3. **Method authorization:** Remove `@PreAuthorize` from `InvoiceQueries.byId`. Which test in section 5 must fail?
4. **Enable method security:** Remove `@EnableMethodSecurity` from production config. Why might positive tests stay green? Which negative case catches it?
5. **IDOR:** Given `@WithMockUser(username="alice", authorities="billing:read")`, repository returns `bob`'s invoice. What exception is expected?
6. **Proxy:** Replace the Spring-injected service with `new InvoiceQueries(mockRepo)`. Which security evidence is lost?
7. **HTTP:** Change `GET /api/invoices/**` to `permitAll()`. Which MockMvc tests must fail?
8. **401/403:** Explain the difference between anonymous 401 (HTTP Basic) and authenticated missing-authority 403.
9. **Mock subject:** Why does `@MockitoBean InvoiceQueries` in `@WebMvcTest` fail to catch ownership bugs in the service?
10. **CSRF:** On an invoice-mutating POST with CSRF enabled, what is expected from two requests differing by `csrf()`?
11. **JWT:** Why does Spring Security Test's `jwt()` not prove valid token signatures?
12. **Async events:** Why does `@ApplicationModuleListener` not automatically receive `@WithMockUser`'s principal from the JUnit thread?
13. **Tenant DB:** If SQL omits `WHERE tenant_id=?`, is the mocked-repository method test in section 5 enough to catch it? What test is needed?
14. **CI:** Design two stages running architecture and security tests; which criteria prevent a false-green pipeline?
15. **Review:** A module obeys `allowedDependencies` yet leaves its API open to every authenticated user. Why can `verify()` pass while the product remains insecure?

**Hints:** (1) structural vs. runtime; (2) internal import; (3) missing-authority; (4) interceptor not activated; (5) `AccessDeniedException`; (6) AOP proxy; (7) anonymous/missing authority; (8) unauthenticated vs. authenticated without permission; (9) subject replaced with mock; (10) 403 when token missing vs. policy behavior when valid; (11) JWT simulation bypasses crypto validation; (12) thread-local context; (13) real repository/database; (14) required executed counts and fail-on-missing; (15) dependency rules are not access-control rules.

### 10.5. Official reference documentation

- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): dependency cycles, internal package access, and allowed dependencies rules.
- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest`, bootstrap scopes, and `@MockitoBean` for out-of-module collaborators.
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): `@EnableMethodSecurity`, `@PreAuthorize`, AOP proxies, and method-level authorization.
- [Spring Security — Testing Method Security](https://docs.spring.io/spring-security/reference/servlet/test/method.html): `@WithMockUser`, `@WithAnonymousUser`, and SecurityContext in tests.
- [Spring Security — Testing Spring MVC Security](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/setup.html): integrating the Spring Security filter chain into MockMvc.
- [Spring Security — Authorizing HTTP Servlet Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): request matchers and `SecurityFilterChain`.
- [Spring Security — CSRF in MockMvc](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/csrf.html): `csrf()` and negative tests.
- [Spring Security — OAuth2/JWT MockMvc Testing](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): `jwt()`, claims, authorities, and limitations compared to signature validation.
- [Spring Boot — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html): `@WebMvcTest`, `MockMvc`, and Spring test slices.
- [Spring Framework — MockitoBean](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-mockitobean.html): bean override strategy and test scoping.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): `@ApplicationModuleListener`, asynchronous after-commit events, and the publication registry.
