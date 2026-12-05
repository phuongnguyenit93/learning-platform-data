# Testing Missing-Permission Failures

## 1. Error contract: deny for the right reason **and** produce zero business side effects

In a Spring Modulith system, the `reports` module exposes the API `ExportCommands.requestExport(reportId)`. A caller holding only `reports.read` permission must not create an export job, even if it knows the report UUID or is allowed to import the module's public interface. **Testing "missing permission" cannot stop at seeing HTTP 403**: you must prove the request was rejected **for the right reason** and created no job, emitted no event, and sent no broker message.

The topic **"Testing Missing-Permission Failures"** sits in the **Security testing** chapter of the `SPRING_MODULITH_VERIFICATION_TESTING` module. The module builds skills in verifying module boundaries with `ApplicationModules.verify()`, dependency rules, `@ApplicationModuleTest`, event/database/integration testing, and CI quality gates. This lesson dives into **negative authorization tests** at the **public Java API** and **HTTP security filter chain** boundaries, without repeating introductory authentication topics.

**Concrete contract for this example:**

- An authenticated caller with authority `SCOPE_reports.export` → permitted to invoke `ExportCommands`; creates an export job and publishes `ExportRequested`.
- An authenticated caller **without** `SCOPE_reports.export` → `AccessDeniedException` at the Java method boundary; over HTTP, **403 Forbidden** per the example filter chain.
- An HTTP request **without authentication** → **401 Unauthorized** via the example's HTTP Basic entry point.
- An authenticated POST request **missing a CSRF token** → **403** from the CSRF filter before reaching the controller; **do not conclude** that `@PreAuthorize` executed.
- Every denied path → **never calls `ExportJobPort.enqueue(...)`, never publishes `ExportRequested`**, and never leaks internal details in error bodies.

```mermaid
flowchart TD
    HTTP["POST /api/reports/{id}/exports"] --> AUTHN{"Authenticated principal?"}
    AUTHN -->|"No"| U["401; no job/event"]
    AUTHN -->|"Yes"| CSRF{"Valid CSRF when policy requires?"}
    CSRF -->|"No"| F1["403 from filter; no job/event"]
    CSRF -->|"Yes"| API["reports.ExportCommands.requestExport"]
    API --> PERM{"SCOPE_reports.export?"}
    PERM -->|"No"| F2["AccessDeniedException / HTTP 403"]
    PERM -->|"Yes"| JOB["ExportJobPort.enqueue"]
    JOB --> EVENT["ExportRequested event"]
    F2 --> NONE["No job / no event"]
```

**Distinguishing the two failure surfaces:**

| Layer | How does missing permission manifest? | Stronger proof than status alone |
| --- | --- | --- |
| **Java public module API** | `AccessDeniedException` or subtype in current Spring Security | Invoke **real bean/proxy**; assert port not called and no event emitted |
| **HTTP via Spring Security** | 401/403 depending on authentication, CSRF, and policy | Assert status, trigger path, zero side effects, and safe error body |
| **Async event/broker consumer** | No HTTP status; must reject/quarantine/DLT per policy | Assert no business effect; proper retry/ack/offset handling |

**Core invariant:** a standalone 403 is a **symptom**, not proof that method security protected business logic. A strong test must fail if a reviewer intentionally deletes `@PreAuthorize` while keeping HTTP/CSRF configuration intact.

## 2. Self-contained example: public API, export job, and business event

Illustrative Java layout:

```text
com.example.shop
├── ShopApplication.java
└── reports
    ├── ExportCommands.java
    ├── ExportRequested.java
    └── internal
        ├── ReportExportService.java
        ├── ReportExportHttpController.java
        ├── ExportJobPort.java
        ├── InMemoryExportJobPort.java
        └── ReportSecurityConfiguration.java
```

The **public module API** lives in the `reports` root package, while the job store and implementation live in `reports.internal`:

```java
// src/main/java/com/example/shop/reports/ExportCommands.java
package com.example.shop.reports;

import java.util.UUID;

public interface ExportCommands {
    void requestExport(UUID reportId);
}
```

```java
// src/main/java/com/example/shop/reports/ExportRequested.java
package com.example.shop.reports;

import java.util.UUID;

public record ExportRequested(
        UUID reportId,
        String requestedBy
) {
}
```

Internal port (the test's observation point for side effects):

```java
// src/main/java/com/example/shop/reports/internal/ExportJobPort.java
package com.example.shop.reports.internal;

import java.util.UUID;

interface ExportJobPort {
    void enqueue(UUID reportId, String requestedBy);
}
```

An in-memory adapter solely so the example bootstraps without external infrastructure:

```java
// src/main/java/com/example/shop/reports/internal/
// InMemoryExportJobPort.java
package com.example.shop.reports.internal;

import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import org.springframework.stereotype.Component;

@Component
class InMemoryExportJobPort implements ExportJobPort {

    private final ConcurrentMap<UUID, String> jobs =
            new ConcurrentHashMap<>();

    @Override
    public void enqueue(UUID reportId, String requestedBy) {
        jobs.putIfAbsent(reportId, requestedBy);
    }
}
```

**Note:** this adapter is **not** a production job queue. It lacks database durability, an outbox, transactions, retries, or processing state. When verifying "zero DB/broker side effects" in production, use an integration test against real adapters and infrastructure rather than extrapolating from mocks below.

### Service protected at the Java method boundary

```java
// src/main/java/com/example/shop/reports/internal/
// ReportExportService.java
package com.example.shop.reports.internal;

import com.example.shop.reports.ExportCommands;
import com.example.shop.reports.ExportRequested;
import java.util.Objects;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.stereotype.Service;

@Service
class ReportExportService implements ExportCommands {

    private final ExportJobPort jobs;
    private final ApplicationEventPublisher events;

    ReportExportService(
            ExportJobPort jobs,
            ApplicationEventPublisher events) {
        this.jobs = jobs;
        this.events = events;
    }

    @Override
    @PreAuthorize("hasAuthority('SCOPE_reports.export')")
    public void requestExport(UUID reportId) {
        Objects.requireNonNull(reportId, "reportId");

        String requestedBy = SecurityContextHolder
                .getContext()
                .getAuthentication()
                .getName();

        jobs.enqueue(reportId, requestedBy);

        events.publishEvent(new ExportRequested(
                reportId, requestedBy
        ));
    }
}
```

**Execution order is intentional for testing:** authorization advice rejects before entering the method body; therefore neither `jobs.enqueue` nor `events.publishEvent` runs when authority is missing.

Pitfall to avoid: if policy sits only on the REST controller, another module can inject `ExportCommands` and call it directly via Java without passing through the HTTP filter chain. Therefore, permissions must be checked at the **public module API method** (or corresponding domain policy) and tested on the Java path too.

To build a real system, also enforce authorization on the **specific reportId / owner / tenant**, quotas, resource state, and consistent enqueue+event semantics. Those invariants do not alter this lesson's primary goal: **missing authority must produce zero business effects**.

## 3. Method security and HTTP exception translation must both be enabled

Example security configuration:

```java
// src/main/java/com/example/shop/reports/internal/
// ReportSecurityConfiguration.java
package com.example.shop.reports.internal;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.method
        .configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration(proxyBeanMethods = false)
@EnableMethodSecurity
class ReportSecurityConfiguration {

    @Bean
    SecurityFilterChain reportFilterChain(HttpSecurity http)
            throws Exception {
        return http
                .authorizeHttpRequests(auth ->
                        auth.anyRequest().authenticated())
                .httpBasic(Customizer.withDefaults())
                .build();
    }
}
```

Key aspects of this configuration:

1. `@EnableMethodSecurity` enables `@PreAuthorize` on Spring-managed beans.
2. `httpBasic(...)` supplies an authentication entry point so unauthenticated requests receive **401**.
3. `authorizeHttpRequests(...authenticated())` requires an authenticated principal on HTTP endpoints, **but does not check export scope itself**. Scope is enforced on the service.
4. CSRF **remains enabled** by default for POST requests; valid HTTP tests must include `csrf()`. This example does not represent every stateless bearer/OAuth2 API deployment.
5. Spring Security can return 403 for both **CSRF failures** and **method authorization failures**. Tests must therefore be designed to distinguish the two causes.

Controller:

```java
// src/main/java/com/example/shop/reports/internal/
// ReportExportHttpController.java
package com.example.shop.reports.internal;

import com.example.shop.reports.ExportCommands;
import java.util.UUID;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/reports")
class ReportExportHttpController {

    private final ExportCommands exports;

    ReportExportHttpController(ExportCommands exports) {
        this.exports = exports;
    }

    @PostMapping("/{reportId}/exports")
    public ResponseEntity<Void> request(
            @PathVariable("reportId") UUID reportId) {
        exports.requestExport(reportId);
        return ResponseEntity.accepted().build();
    }
}
```

The HTTP test in section 5 uses `MockMvc` with **real Spring Security filters**, while supplying principals via `spring-security-test`. No real password, live identity provider, or active bearer token is needed to test **missing permissions**.

### Do not lump 401, 403, and business errors together

| Case | Authentication state | Expectation under example config |
| --- | --- | --- |
| No principal on POST + valid CSRF | Unauthenticated | **401** from Basic entry point |
| Authenticated principal lacking export authority + valid CSRF | Authenticated | **403** from `@PreAuthorize` |
| Authenticated principal with export authority + valid CSRF | Authenticated | **202** |
| Authenticated authorized principal, missing CSRF token | Authenticated | **403** at filter; method never ran |
| Malformed UUID in path | May be authenticated | Usually **400**, not a permission error |
| Report does not exist, caller has export authority | Authenticated/authorized | 404/409 per business API contract; demo does not look up reports |

In production apps with custom entry points or exception handlers, JSON error bodies and statuses can differ. **Mandatory rule:** specify the contract and test against the real configuration, never hardcoding "all failures = 403."

## 4. `@ApplicationModuleTest`: testing missing permission at the public Java API

A Java module caller does not go through the HTTP filter chain. To test `@PreAuthorize` directly, use Spring Modulith's `@ApplicationModuleTest` with an **injected Spring bean**, never `new ReportExportService(...)`.

Example in `reports.internal` so it can access the package-private `ExportJobPort`:

```java
// src/test/java/com/example/shop/reports/internal/
// ExportPermissionModuleTests.java
package com.example.shop.reports.internal;

import static org.assertj.core.api.Assertions.assertThat;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

import com.example.shop.reports.ExportCommands;
import com.example.shop.reports.ExportRequested;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.test.context.support.WithAnonymousUser;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.context.event.ApplicationEvents;
import org.springframework.test.context.event.RecordApplicationEvents;

@ApplicationModuleTest
@RecordApplicationEvents
class ExportPermissionModuleTests {

    @Autowired
    ExportCommands api;

    @Autowired
    ApplicationEvents publications;

    @MockitoBean
    ExportJobPort jobs;

    @Test
    @WithMockUser(
        username = "bob",
        authorities = "SCOPE_reports.read"
    )
    void missingExportPermissionThrowsAndProducesNoEffects() {
        UUID reportId = UUID.randomUUID();

        assertThrows(
                AccessDeniedException.class,
                () -> api.requestExport(reportId)
        );

        verifyNoInteractions(jobs);
        assertThat(publications.stream(ExportRequested.class)
                .toList()).isEmpty();
    }

    @Test
    @WithAnonymousUser
    void anonymousModuleCallerCannotRequestExport() {
        UUID reportId = UUID.randomUUID();

        assertThrows(
                AccessDeniedException.class,
                () -> api.requestExport(reportId)
        );

        verifyNoInteractions(jobs);
        assertThat(publications.stream(ExportRequested.class)
                .toList()).isEmpty();
    }

    @Test
    @WithMockUser(
        username = "alice",
        authorities = "SCOPE_reports.export"
    )
    void allowedCallerDoesCreateJobAndPublishEvent(
            Scenario scenario) {
        UUID reportId = UUID.randomUUID();

        scenario.stimulate(
                    () -> api.requestExport(reportId)
                )
                .andWaitForEventOfType(ExportRequested.class)
                .matching(event ->
                        event.reportId().equals(reportId)
                                && event.requestedBy().equals("alice"))
                .toArrive();

        verify(jobs).enqueue(reportId, "alice");
    }
}
```

### Where is this stronger than plain unit tests?

- `@ApplicationModuleTest` boots the `reports` module as recognized by Spring Modulith.
- `@WithMockUser` provides a fake authentication in `SecurityContext`; no production passwords or JWTs needed.
- `ExportCommands` is a **Spring-managed bean**, so `@PreAuthorize` runs through its proxy.
- `@MockitoBean` replaces the real enqueue port (Spring Framework 6.2+; older versions use the compatible mock bean mechanism).
- `@RecordApplicationEvents` captures Spring application events; negative tests assert no event **was published**.
- The positive test `Scenario.stimulate(...)` proves the use case actually emits the event; with only negative tests, an "always deny" service would slip through.

**Limitation:** mocking the port does not prove a production database/outbox or broker has zero effects under a different runtime config. It proves **method-security enforcement at the module boundary** and side-effect ordering along the active code path.

**Exception note:** with `@WithAnonymousUser`, Spring Security Test installs an anonymous authentication with anonymous authority, lacking `SCOPE_reports.export`; method advice denies it. When `SecurityContext` is absent altogether or a custom exception handler is installed, the Java-layer exception type can differ. Never write overly broad assertions like `assertThrows(Exception.class)`; distinguish causes per the test context's contract.

## 5. MockMvc integration: distinguish **401/403/202** and check side effects

HTTP tests must pass through the filter chain, controller, Spring-managed service, and event bus. Here we mock only `ExportJobPort` to observe whether the method body **was mistakenly executed**.

```java
// src/test/java/com/example/shop/reports/internal/
// ReportExportDeniedHttpIT.java
package com.example.shop.reports.internal;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.anonymous;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

import com.example.shop.reports.ExportRequested;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.context.event.ApplicationEvents;
import org.springframework.test.context.event.RecordApplicationEvents;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
@RecordApplicationEvents
class ReportExportDeniedHttpIT {

    @Autowired
    MockMvc mvc;

    @Autowired
    ApplicationEvents publications;

    @MockitoBean
    ExportJobPort jobs;

    @Test
    void authenticatedReaderWithoutExportScopeGets403()
            throws Exception {
        UUID reportId = UUID.randomUUID();

        mvc.perform(post("/api/reports/{reportId}/exports", reportId)
                .with(user("bob").authorities(
                        new SimpleGrantedAuthority(
                                "SCOPE_reports.read")))
                .with(csrf()))
                .andExpect(status().isForbidden());

        verifyNoInteractions(jobs);
        assertThat(publications.stream(ExportRequested.class)
                .toList()).isEmpty();
    }

    @Test
    void anonymousRequestGets401AndNoEffects()
            throws Exception {
        UUID reportId = UUID.randomUUID();

        mvc.perform(post("/api/reports/{reportId}/exports", reportId)
                .with(anonymous())
                .with(csrf()))
                .andExpect(status().isUnauthorized());

        verifyNoInteractions(jobs);
        assertThat(publications.stream(ExportRequested.class)
                .toList()).isEmpty();
    }

    @Test
    void writerWithScopeGets202AndCreatesEffect()
            throws Exception {
        UUID reportId = UUID.randomUUID();

        mvc.perform(post("/api/reports/{reportId}/exports", reportId)
                .with(user("alice").authorities(
                        new SimpleGrantedAuthority(
                                "SCOPE_reports.export")))
                .with(csrf()))
                .andExpect(status().isAccepted());

        verify(jobs).enqueue(reportId, "alice");
        assertThat(publications.stream(ExportRequested.class)
                .toList()).anySatisfy(event -> {
                    assertThat(event.reportId()).isEqualTo(reportId);
                    assertThat(event.requestedBy()).isEqualTo("alice");
                });
    }

    @Test
    void validPermissionButMissingCsrfAlsoGets403()
            throws Exception {
        UUID reportId = UUID.randomUUID();

        mvc.perform(post("/api/reports/{reportId}/exports", reportId)
                .with(user("alice").authorities(
                        new SimpleGrantedAuthority(
                                "SCOPE_reports.export"))))
                .andExpect(status().isForbidden());

        verifyNoInteractions(jobs);
        assertThat(publications.stream(ExportRequested.class)
                .toList()).isEmpty();
    }
}
```

**Prerequisites to run the snippet:**

- Java 17+, Spring Boot + Spring Web/Security + `spring-security-test`, Spring Modulith test, JUnit Jupiter, Mockito, and `@SpringBootApplication` in `com.example.shop`. The example uses `Stream.toList()`, requiring a Java version that supports it.
- `@MockitoBean` is available from Spring Framework 6.2+; older projects use the corresponding replacement.
- `ReportSecurityConfiguration`, the controller, and `ReportExportService` are actually scanned by Spring.
- Section 3's security filter chain **keeps CSRF enabled and uses HTTP Basic**. If production uses stateless bearer tokens with a different CSRF policy, adapt tests to that real filter chain.
- `@RecordApplicationEvents` and `ApplicationEvents` come from Spring Test; the default synchronous event publisher ensures post-HTTP-request assertions observe publications.
- Spring Test resets mocks and event recorders per test method; tests must never depend on execution order.

### Reading results without misinterpretation

| Test | HTTP status | `ExportJobPort` | `ExportRequested` | What it actually proves |
| --- | --- | --- | --- | --- |
| Bob lacks export scope, **with CSRF** | **403** | Not called | Not emitted | Scope restriction on the method API is enforced |
| Anonymous, **with CSRF** | **401** | Not called | Not emitted | Authentication entry point rejects |
| Alice has scope, **with CSRF** | **202** | Called properly | Event emitted | Real positive path works |
| Alice has scope, **without CSRF** | **403** | Not called | Not emitted | CSRF filter blocks, **not** the scope check |

This structure deliberately pairs **positive and negative controls**. If `@PreAuthorize` is deleted, Bob's missing-permission test enters the method body and **fails** (typically getting 202 and calling the port), whereas the missing-CSRF test still gets 403. That prevents confusing 403s across the two layers.

**This is not a JWT signature test.** Spring Security Test's `user(...)` injects a fake principal into MockMvc without checking real HTTP Basic passwords or an OAuth2 resource server. For JWT apps, separately test the decoder, issuer, audience, and claim mapping; this lesson focuses on *missing permission once authenticated*.

## 6. Why 403 can be a "false green": root causes and diagnosis

A test with only:

```java
mvc.perform(post("/api/reports/{reportId}/exports", id))
        .andExpect(status().isForbidden());
```

**Does not verify method permissions**, because a request lacking `csrf()` can be rejected upfront by the CSRF filter. In other apps, HTTP 403 can also originate from a URL-level rule, a gateway, or a custom filter, without service `@PreAuthorize` ever running.

Common sources to separate:

| Observation | Possible source | How tests isolate it |
| --- | --- | --- |
| HTTP 403 when CSRF is missing | `CsrfFilter` | Add `csrf()` to test method authorization; test CSRF separately |
| HTTP 403 even with `SCOPE_reports.export` | Missing role in URL matcher or converter mis-maps scope | Check filter chain and GrantedAuthorities; add positive control |
| HTTP 403 on Java API call | Spring method-security `AccessDeniedException` | `@ApplicationModuleTest` + invoke injected API |
| HTTP 401 when test assumed authenticated | Missing principal or rejected token | Check authn mechanism, token parsing/entry point |
| HTTP 404 before reaching service | Wrong URL/controller mapping or anti-enumeration policy | Check handler mapping and positive test |
| HTTP 400 | Invalid UUID / request validation | Supply valid UUID; assert validation separately |
| HTTP 500 | Broad exception handler or dependency failure | Test policy/error mapping; never convert all errors to 403 |

**Diagnostic steps when a missing-permission test fails to go red:**

1. Confirm the test targets the **exact endpoint** with Spring Security filters enabled; `@AutoConfigureMockMvc(addFilters = false)` disables filter verification.
2. Include `csrf()` when testing authorization to avoid false 403s from CSRF.
3. Supply an authenticated principal holding only `SCOPE_reports.read`; do not use anonymous when testing **missing scope**.
4. Grant the **exact `SCOPE_reports.export`** to the positive control and confirm the request succeeds.
5. Call `ExportCommands` through the Spring bean in module tests; never use `new ReportExportService(...)`.
6. Confirm `@EnableMethodSecurity` is loaded in both **test and production**.
7. Assert **no job enqueued and no event emitted**; checking only status misses execution-order bugs.
8. Inspect the JUnit report to verify negative cases actually executed in the runner.

### Authority differs from role

`hasAuthority('SCOPE_reports.export')` compares **exact strings**. `@WithMockUser(roles="ADMIN")` typically generates `ROLE_ADMIN`, **not** `SCOPE_reports.export`. A user called "admin" in a UI does not automatically receive export authority in the backend.

If business rules allow ADMIN to bypass scope checks, **define that policy branch explicitly** and write both allow and deny tests. Never patch tests by giving fake users every permission just to get green builds.

## 7. Safe error responses: do not expose permission graphs or report data

For callers lacking permission, error bodies must not leak:

- Internal Java class/package names, stack traces, SQL, or repository implementations.
- Details such as "this report belongs to user X / tenant Y" if the caller cannot view that metadata.
- Tokens, secrets, Authorization headers, or full request contexts.
- Resource existence status if anti-enumeration policies require hiding it.

In a simple HTTP Basic setup, 403 responses may have an empty body. If the project uses `ProblemDetail` or a JSON error contract, return a **generic error code** (`ACCESS_DENIED`) or minimal reviewed content, never echoing `exception.getMessage()` straight to clients.

Add a non-disclosure check inside **the same `ReportExportDeniedHttpIT`**:

```java
@Test
void forbiddenResponseDoesNotExposeInternalDetails()
        throws Exception {
    UUID reportId = UUID.randomUUID();

    var result = mvc.perform(
            post("/api/reports/{reportId}/exports", reportId)
                    .with(user("bob").authorities(
                            new SimpleGrantedAuthority(
                                    "SCOPE_reports.read")))
                    .with(csrf()))
            .andExpect(status().isForbidden())
            .andReturn();

    String body = result.getResponse().getContentAsString();

    assertThat(body)
            .doesNotContain(
                    "ReportExportService",
                    "InMemoryExportJobPort",
                    "at com.example.shop",
                    "java.lang.",
                    "SqlException"
            );

    verifyNoInteractions(jobs);
}
```

**Limitation:** "does not contain a few substrings" is a check of limited value. In apps with a JSON error contract, assert an **exact field allow-list** and specified error code/HTTP status, and also test that sensitive details do not leak into logs or headers. Never rely on exception message wording as an API contract if it can vary across Spring Security versions.

### Should denied attempts write a security audit?

Yes—**security denial audits** and **business events** are two distinct things. A denied attempt may record a minimal security audit entry—for instance request ID, authenticated actor, action code, and reason category. However, it must **never** emit `ExportRequested` or enqueue a job.

In this lesson, `ExportRequested` is a **business event for a succeeded action**, not an event recording a permission denial. Do not rename and reuse the same event for both allow and deny, as it complicates testing and risks triggering downstream consumers incorrectly.

When testing logs or audits, use **synthetic** principals and markers, never putting production credentials into tests. Never log bearer tokens, sensitive claims, or full reports merely to explain a 403.

## 8. Side effects in database, outbox, and events: where to block and how far to test

`verifyNoInteractions(jobs)` proves the body did not call the port on the code path under test. With production adapters, however, side effects can happen at multiple points:

```mermaid
sequenceDiagram
    participant Caller as Unprivileged caller
    participant Proxy as Method-security proxy
    participant UseCase as ReportExportService
    participant DB as DB / outbox
    participant Broker as Broker
    Caller->>Proxy: requestExport(reportId)
    Proxy-->>Caller: AccessDeniedException (deny)
    Note over UseCase,Broker: Must not run enqueue/INSERT/outbox/publish
```

When a complex command both writes data and publishes events, ordering matters: authorization checks must occur **before mutations**. Relying only on `@PostAuthorize` for side-effecting commands is dangerous: the method body may have already written data before post-authorization denies.

In real systems with databases or an outbox:

- Assert **no new `export_jobs` rows** exist for the denied caller's `reportId`.
- Assert **no corresponding outbox/event publications** exist.
- Assert report rows remain unchanged if job preparation touches metadata.
- If any branch opens a transaction before authorization checks, test actual commit/rollback behavior to ensure **no partial writes**.
- If async listeners or Kafka are used, a negative test checking only "no message immediately" is insufficient; verify the stimulus completed, match correlation IDs, and wait/observe with bounded deadlines.
- Confirm error handlers never accidentally publish `ExportRequested` from exception paths.

Example **schema/checks to write in DB integration tests** with a durable adapter, not the `InMemoryExportJobPort` from section 2:

```sql
-- After a denied request with a dedicated reportId:
SELECT COUNT(*) AS leaked_jobs
FROM export_jobs
WHERE report_id = :forbidden_report_id;

-- After a denied request with a correlation ID:
SELECT COUNT(*) AS leaked_outbox
FROM outbox_events
WHERE correlation_id = :denied_request_id;
```

The table names above are **illustrative**, not Spring Modulith's default schema. Use the actual tables and schema managed by your application. If using Spring Modulith's Event Publication Registry, check the specific storage adapter and version in use; do not assume one table name across all implementations.

**Strength of negative tests:** mock verification → proves the port was not called; DB integration → proves no data committed; broker integration → proves no unauthorized message was published. Never infer downstream safety solely from an earlier layer.

### Distinguishing 403 from nonexistent business resources

A caller with export permission on a missing report may receive 404; a caller **lacking permission to observe existence** may receive 403 or 404 per privacy policy. What matters is **never disclosing unauthorized data**, and testing permissions against real objects/resources when policy requires it.

A test using only a nonexistent `reportId` might pass because code failed inside the repository, **not because permissions were checked**. Therefore, missing-scope tests should use a valid `reportId` in integration fixtures, or mock ports such that executing the body would produce an observable side effect.

## 9. Events, async, and cross-module callers: no HTTP 403 on every path

A listener from another module may invoke `reports.ExportCommands` in Java; Kafka consumers or scheduled workers may also call it. These callers **bypass the HTTP filter chain**, so there is no 401/403 status code for the call itself. When method security denies them, they receive a Java exception.

```mermaid
flowchart TD
    A["HTTP controller"] --> PUB["reports.ExportCommands"]
    B["analytics module caller"] --> PUB
    C["Kafka / async worker"] --> PUB
    PUB --> CHECK{"Spring method-security policy"}
    CHECK -->|"Allow"| JOB["Queue export + business event"]
    CHECK -->|"Deny"| EX["AccessDeniedException"]
    EX --> HTTP["HTTP caller: exception translation → 403"]
    EX --> WORKER["Worker: reject/quarantine/retry policy"]
```

**Common risks:**

- `@EventListener`/`@Async`, Kafka/RabbitMQ consumers, or schedulers run on threads lacking an HTTP `SecurityContext`. Never assign `ADMIN` automatically when authentication is null just to suppress exceptions.
- If a legitimate worker needs to trigger exports, define an explicit, **tested** service identity, authority, and policy; never strip `@PreAuthorize` from the public API.
- An `actorId` field in a message **is not authentication**. Consumers must verify message origin/permissions and apply appropriate policies before mutating.
- An `AccessDeniedException` in a Kafka listener does not turn into an HTTP 403; configure an error handler and retry/quarantine/DLT/ack or offset policy. Never retry permanent permission errors forever.
- If an event listener publishes a business event before downstream authorization executes, data may already have leaked or unauthorized work started.
- With `@TransactionalEventListener(AFTER_COMMIT)`, rolled-back tests may never fire events; do not infer permissions are protected from that.

**Testing properly by boundary:**

| Caller | Required test | Missing-permission expectation |
| --- | --- | --- |
| Java public module API | `@ApplicationModuleTest` + `@WithMockUser` | `AccessDeniedException`; no job/event |
| HTTP request | `@SpringBootTest` + MockMvc filters | 403 when authenticated lacks scope; no job/event |
| Anonymous HTTP | MockMvc unauthenticated with valid CSRF | 401 with example Basic entry point |
| Background worker | Test worker/service identity and policy | Exception handled per workflow; no business effect |
| Kafka/RabbitMQ | Broker integration + authn/trust policy | Proper reject/quarantine/ack; no export emitted |
| Database/outbox | Real adapter integration test | No new rows, no unauthorized publications |

**Never fix missing-permission errors by bypassing interceptors for internal module callers.** "In the same process" describes code co-location, not data authorization.

## 10. Negative test suite capable of catching regressions

| ID | Scenario | Expected | No-side-effect proof |
| --- | --- | --- | --- |
| N1 | Authenticated Bob holds only `SCOPE_reports.read` | **403** over HTTP, `AccessDeniedException` in Java | No enqueue/export event |
| N2 | Anonymous HTTP + valid CSRF | **401** with example HTTP Basic | No enqueue/export event |
| N3 | Authenticated Alice holds `SCOPE_reports.export` | **202** | Exactly one enqueue and event with right actor |
| N4 | Alice has scope but lacks CSRF | **403** from CSRF filter | No enqueue/export event |
| N5 | `@WithMockUser(roles="ADMIN")` when policy requires `SCOPE_reports.export` | **Deny**, unless explicit policy exists | No enqueue/export event |
| N6 | Permission annotation deleted | **N1 must fail** | Test catches unauthorized body execution |
| N7 | `@EnableMethodSecurity` not loaded | **N1/module test must fail** | Never assert only context boot |
| N8 | ControllerAdvice mishandles `AccessDeniedException` | **HTTP contract test must fail** | Never return wrong 200/500 |
| N9 | Wrong endpoint or test omits CSRF | Positive control must fail; pinpoint 403 source | Never misdiagnose as missing scope |
| N10 | API checks permission after enqueuing | Negative test must fail | Enqueue/event fires before deny |
| N11 | Worker lacks identity | Fails closed per worker policy | Never auto-grant ADMIN |
| N12 | Real DB/outbox adapter runs on denied request | DB integration must fail | Zero new rows/publications |

### Minimal mutation tests to run on an experimental branch

**Experiment A:** temporarily remove `@PreAuthorize` from `ReportExportService.requestExport`. Expected outcome:

- Missing-authority module test **fails**, because the method runs without throwing `AccessDeniedException`.
- Bob's missing-scope HTTP test **fails**, because `authorizeHttpRequests(...authenticated())` lets Bob through and the service creates the job.
- Alice's positive test still passes; this is why happy-path tests alone are insufficient.

**Experiment B:** keep `@PreAuthorize`, but **remove `csrf()`** from the HTTP negative test. The test may still pass with 403 even if method security is disabled. This exposes a **false positive** from the CSRF filter; restore `csrf()` when testing scope.

**Experiment C:** change the annotation to `@PostAuthorize` and let the body enqueue before denying. The negative test must fail via `verifyNoInteractions(jobs)` or DB state assertions. Do not treat "it threw an exception" as enough if transactions/side effects are not rolled back.

### Avoid overly broad assertions

```java
// Weak: passes on NPE, validation errors, repository failures...
assertThrows(Exception.class, () -> api.requestExport(reportId));
```

Use types appropriate to the context:

```java
// Java module API test through the Spring proxy:
assertThrows(
        AccessDeniedException.class,
        () -> api.requestExport(reportId)
);

// Combined with:
verifyNoInteractions(jobs);
```

At the HTTP boundary, assert `status().isForbidden()` **after** configuring an authenticated principal lacking scope and providing valid CSRF. Include completion/observable checks along the business path to avoid "no event only because processing had not finished."

## 11. CI quality gate checklist for missing-permission failures

Tests only matter when the build runner **actually executes them** and branch protection blocks regressions.

```mermaid
flowchart TD
    PR["Pull request"] --> ARCH["ApplicationModules.verify()"]
    ARCH -->|"Fail"| STOP["Required check fails"]
    ARCH -->|"Pass"| MOD["@ApplicationModuleTest: denied Java API"]
    MOD -->|"Fail"| STOP
    MOD -->|"Pass"| WEB["MockMvc 401/403/202 + CSRF distinction"]
    WEB -->|"Fail"| STOP
    WEB -->|"Pass"| EFFECT["No DB/outbox/broker side effects if applicable"]
    EFFECT -->|"Fail"| STOP
    EFFECT -->|"Pass"| OK["Required checks pass"]
```

Review checklist:

- **Permission contract:** exact authorities listed; unauthenticated clearly separated from lacking authority.
- **Module method:** `@EnableMethodSecurity` is actually loaded, `@PreAuthorize` sits on the public API service; tests call the **Spring bean/proxy**, never `new`.
- **Java negative test:** asserts `AccessDeniedException` (or specified subtype), never catching bare `Exception`.
- **HTTP negative test:** authenticated missing scope **with CSRF** → 403; anonymous with CSRF → 401 per example entry point.
- **Positive control:** authenticated with sufficient scope and CSRF → 202; job and business event match principal.
- **Zero side effects:** missing permission never enqueues, never emits `ExportRequested`, and never writes to DB/outbox or sends broker records.
- **Error body:** no stack traces, package/internal class names, tokens, or unauthorized owner/tenant details; error contract tested when published.
- **CSRF distinction:** missing CSRF tests **CSRF**, not `@PreAuthorize`.
- **Authority mapping:** `roles`/`ROLE_` not confused with `authorities`/`SCOPE_`; JWT claim converters tested separately when using a resource server.
- **Async/broker:** when callers lack HTTP context, explicit identity/policy exists, denials follow worker error policy, and no ADMIN fallback is used.
- **Architectural gate:** `ApplicationModules.verify()` checks inter-module dependencies, **not** permissions automatically.
- **CI discovery:** JUnit reports confirm suites ran; `ReportExportDeniedHttpIT` needs Maven Failsafe or a Gradle integrationTest task if integration tests are separated.
- **Required checks:** failing tests are never silenced with `@Disabled` or `continue-on-error: true`; never supply real credentials just to test permissions.

Reference commands, depending on build configuration:

```bash
./mvnw test
./mvnw verify

./gradlew test
./gradlew check
```

**Never assume** `mvn test` ran `*IT` classes. Check Surefire/Failsafe or Gradle verification tasks, executed test counts, and CI logs. If suites do not run, a "green build" does not protect authorization.

### Self-check comprehension

**Question 1.** A POST test omits CSRF and gets 403. Does that prove `@PreAuthorize` denied permission?

**No.** `CsrfFilter` can block before the controller. Use an authenticated user lacking scope **with `csrf()`**, plus a positive control with sufficient scope.

**Question 2.** A module test invokes `new ReportExportService(...)` under `@WithMockUser` and sees the service execute. Does that mean method security is broken?

**No.** `new` bypasses the Spring proxy. Tests verifying annotation enforcement must inject `ExportCommands` from the context.

**Question 3.** An HTTP 403 occurs, yet `export_jobs` already gained a new row. Should the test pass?

**No.** Missing-permission failures must prevent side effects. Fix authorization/transaction ordering and test the real DB/outbox.

**Question 4.** Alice has `SCOPE_reports.export` in one test but only `ROLE_USER` in another. Why can behavior differ?

**Because the authority strings differ.** `hasAuthority('SCOPE_reports.export')` is not satisfied by `ROLE_USER` alone. Tests must declare exact authorities and verify claim mapping separately.

**Conclusion:** For missing-permission failures, verify both **the right failure surface** (`AccessDeniedException` at the public Java API, 401/403 in HTTP by root cause) and **zero business side effects** (no jobs, events, DB writes, or broker messages). `@ApplicationModuleTest` protects Spring method security at module boundaries; MockMvc separates authentication, authorization, and CSRF; integration tests additionally verify real transactions and events. Combine with `ApplicationModules.verify()` and CI quality gates so permission bugs never silently return as a Spring Modulith application evolves.
