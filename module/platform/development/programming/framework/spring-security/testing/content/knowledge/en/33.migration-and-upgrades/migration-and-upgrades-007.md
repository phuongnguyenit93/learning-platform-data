# Migrating `@MockBean` and `@SpyBean` to the New API When Required by the Target Branch

In the **Migration and Upgrades** chapter of the **SPRING_SECURITY_TESTING** module, one change that directly affects test suites is moving from **Spring Boot Test's** built-in Mockito annotations to **Spring Framework Test's bean override** mechanism. Tests previously using `@MockBean` or `@SpyBean` may need to move to `@MockitoBean` or `@MockitoSpyBean` when the upgrade branch supports the new API and dependency policies require it. This is **not a bulk search-and-replace rename**: packages, attributes, bean existence preconditions, bean selection by name/`@Qualifier`, and `ApplicationContext` caching all need attention.

For **SPRING_SECURITY_TESTING**, more important than making tests compile is **preserving evidence of authentication, authorization, and HTTP protection**. After upgrading, Servlet/`MockMvc` and Reactive/`WebTestClient` tests must continue verifying anonymous requests, insufficient-permission users, authorized users, right-typed JWT/OAuth2/OIDC principals, and disallowed side effects. A test returning `200 OK` because it accidentally mocked out the security filter, method security, or service under verification is a failed upgrade even if every annotation migrated cleanly.

## 1. When is migrating the annotation actually necessary?

The two annotation families come from different origins:

| API | Package | Purpose |
| --- | --- | --- |
| `@MockBean` | `org.springframework.boot.test.mock.mockito.MockBean` | Mock a bean in the Spring Boot test context (legacy API) |
| `@SpyBean` | `org.springframework.boot.test.mock.mockito.SpyBean` | Spy a real bean in the Spring Boot test context (legacy API) |
| `@MockitoBean` | `org.springframework.test.context.bean.override.mockito.MockitoBean` | Override/create a Mockito mock bean via Spring Framework Test |
| `@MockitoSpyBean` | `org.springframework.test.context.bean.override.mockito.MockitoSpyBean` | Wrap an existing bean with a Mockito spy via Framework Test |

**Key version milestone:** Spring Framework **6.2** introduced the test bean override mechanism with `@MockitoBean` and `@MockitoSpyBean`. Spring Boot **3.4** adopts Framework 6.2 and marks `@MockBean`/`@SpyBean` as deprecated, slated for removal in Boot **4.0**. Thus branches upgrading to a stack whose Spring Framework Test supports the new API can migrate incrementally; older branches lacking this API **cannot simply swap imports and compile**. For any target branch, verify the actual BOM/dependencies, deprecation policy of that version, and compilation outcomes—never guess from the Java version number.

| Target branch | Sound decision |
| --- | --- |
| Maintenance branch still on older Boot/Framework lacking `@MockitoBean` | Keep `@MockBean`/`@SpyBean` until upgrading dependencies or adopting a compatibility strategy |
| Boot 3.4+ branch with Framework 6.2+, where the new API exists | Migrate test groups incrementally, especially if the goal is clearing deprecated APIs |
| Branch moving to a Boot generation where the old API is removed | Migrate to the compatible Framework API before completing the upgrade |
| Multi-branch codebase maintaining two dependency baselines | Avoid cherry-picking new imports onto unsupported branches; plan split commits or test abstractions if needed |

**Core message of this lesson's title:** migrate **only when the target branch requires and supports it**. Never touch a stable branch merely because you saw a deprecation on another branch, and never alter dependencies/builds outside approved scope.

## 2. Understanding mock beans vs plain Mockito mocks

Mockito's `@Mock` creates a mock in the **test class**, without automatically replacing the bean injected into Spring controllers or services. `@MockitoBean` creates or overrides a **bean inside the Spring Test `ApplicationContext`**. That is the fundamental difference in HTTP testing:

```java
@Mock
DocumentReader reader; // Mockito field only: does not replace Spring's bean.

@MockitoBean
DocumentReader springReader; // Bean used inside the test ApplicationContext.
```

For example, `@WebMvcTest` loads a controller needing `DocumentReader`. Declaring only `@Mock DocumentReader` leaves the controller missing its dependency or using another bean, failing context startup or talking to the wrong collaborator. `@MockitoBean` solves the **test context** problem—it does not grant a request an authorized principal.

Do not mock the core components your test is meant to verify:

- **Do not mock** `SecurityFilterChain`, `SecurityWebFilterChain`, or authorization services when testing their own rules.
- **Do not mock** `JwtDecoder` and claim signature/`exp`/`iss` are verified; `jwt()`/`mockJwt()` already bypass validation.
- **Do not mock** repositories when the goal is verifying transactions, SQL constraints, and real committed side effects.
- **You may mock** an out-of-scope I/O port (email, notifications, external pricing service) so responses and permissions still execute across the real pipeline.

## 3. Before and after syntax: simple mock case

Example of a Servlet slice test on a legacy branch:

```java
import org.springframework.boot.test.mock.mockito.MockBean;

@WebMvcTest(DocumentsController.class)
class DocumentsControllerTest {
    @Autowired MockMvc mvc;

    @MockBean
    DocumentReader reader;
}
```

When the target branch supports Spring Framework Test Bean Override, use:

```java
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@WebMvcTest(DocumentsController.class)
class DocumentsControllerTest {
    @Autowired MockMvc mvc;

    @MockitoBean
    DocumentReader reader;
}
```

At a simple level, the two tests look equivalent: the controller gets a `DocumentReader` collaborator replaced by a Mockito mock. However, check for differences if multiple beans exist, qualifiers are present, parent/child contexts are used, beans come from a `FactoryBean`, or legacy code used Boot-specific annotation attributes.

### Using a spy instead of a mock

```java
// Legacy (Spring Boot Test):
@SpyBean
AuditRecorder auditRecorder;

// New (Spring Framework Test):
@MockitoSpyBean
AuditRecorder auditRecorder;
```

New API import:

```java
import org.springframework.test.context.bean.override.mockito.MockitoSpyBean;
```

A spy still invokes **real logic by default** while allowing Mockito call verification. This differs sharply from a mock, whose unstubbed methods return default values. Because spies can trigger **real side effects**, be cautious around transactions, event publishing, emails, or networked services.

## 4. Different bean creation/replacement rules between mock and spy

The Framework API uses distinct bean override strategies:

| Scenario | `@MockitoBean` | `@MockitoSpyBean` |
| --- | --- | --- |
| Exactly one matching bean exists | Replaces it with a Mockito mock | Wraps the existing bean with a Mockito spy |
| No matching bean found | Can create a new mock bean by default | **Does NOT** create a real bean to spy; requires an existing bean |
| Multiple beans of same type | Needs `@Qualifier`, explicit name, or disambiguation | Must target **exactly one** bean |
| Must guarantee old bean existed | Use `enforceOverride = true` | WRAP nature inherently requires an existing bean |
| Prototype / non-singleton bean | Do not assume free overriding; check bean override rules | Spy requires an eligible bean, normally singleton |

`@MockitoBean` defaults to the **REPLACE_OR_CREATE** strategy: if no bean is found, it can **create** a mock. This is convenient in `@WebMvcTest`/`@WebFluxTest` because slices exclude services and repositories from the context. In an **integration test**, however, it can mask a configuration change that dropped a required bean.

To catch missing-bean regressions in an integration context:

```java
@SpringBootTest
class ExternalGatewayIntegrationTest {
    // If the ExternalGateway bean does not exist, the test context must fail.
    @MockitoBean(enforceOverride = true)
    ExternalGateway gateway;
}
```

`enforceOverride = true` switches intent to **REPLACE**: fail if no bean exists instead of silently creating one. **Do not apply this flag mechanically in controller slice tests**, where collaborators are intentionally omitted from component scanning. `@MockitoSpyBean` uses the **WRAP** strategy: exactly one existing bean must be present to wrap, so if an old test relied on Boot's spy creating a bean from scratch, redesign the fixture.

### Implications for beans created by FactoryBean

Framework bean override has specific rules for beans originating from a `FactoryBean`. Mocks typically replace **the factory-produced object** with a mock of that target type; spies require a real object to wrap. Verify behavior on beans such as client proxies, persistence proxies, or factory beans rather than assuming the new annotation name behaves identically. Never attach a spy to a bean that triggers unwanted side effects or cannot be initialized safely in tests.

## 5. Selecting beans by name, qualifier, and field name

If the context has multiple beans implementing the same interface:

```java
interface NotificationGateway {
    void deliver(String message);
}

@Bean("emailGateway")
NotificationGateway emailGateway() {
    return message -> { /* Fixture: do not send real email. */ };
}

@Bean("smsGateway")
NotificationGateway smsGateway() {
    return message -> { /* Fixture: do not send real SMS. */ };
}
```

A field `@MockitoBean NotificationGateway gateway` can be **ambiguous**, since Spring does not know which bean to override. Be explicit:

```java
@MockitoBean(name = "emailGateway")
NotificationGateway emailGateway;
```

Or combine the field with a qualifier:

```java
@MockitoBean
@Qualifier("smsGateway")
NotificationGateway smsGateway;
```

The field name can serve as a **fallback** qualifier when multiple candidates exist. That also affects **`ApplicationContext` cache reuse**: two tests with identical intent but different field names can produce different qualifier/cache keys, causing Spring to spin up extra contexts. Standardize field names to match target beans rather than arbitrarily naming them `mock1`, `mock2` across a large suite.

For `@MockitoBean` at the **class level** instead of on fields, use `types`:

```java
@MockitoBean(types = {ExternalPricingClient.class, NotificationGateway.class})
@SpringBootTest
class BulkOverrideTest {
    // Provides mock beans for declared types without needing fields.
}
```

When identifying beans by **name** at the class level, follow the Framework Test version's constraints on `name` and `types` (one name identifies a single bean/type). Do not copy `@MockBean(classes = ...)` directly if the `classes` attribute does not exist on the new annotation.

### Context hierarchy

In apps using `@ContextHierarchy`, overrides can affect multiple context levels unless scoped. The Framework API provides `contextName` to bind an override to a specific context level. If an application has a parent context holding authentication providers and a child context holding MVC controllers, verify **which layer owns the bean you mock**. Accidentally replacing a parent security bean can render the entire authorization test suite meaningless.

## 6. Comparing attributes: do not rename mechanically

Several attributes differ between legacy Spring Boot Test APIs and new Spring Framework Test APIs. The table below is a **starting point for review**, not a substitute for checking the exact annotation signatures in your branch's locked dependencies:

| Configuration intent | Legacy Boot `@MockBean`/`@SpyBean` | New Framework `@MockitoBean`/`@MockitoSpyBean` |
| --- | --- | --- |
| Mock a field bean | `@MockBean` | `@MockitoBean` |
| Spy a field bean | `@SpyBean` | `@MockitoSpyBean` |
| Select bean by name | `name` or field name/qualifier | `name`, `@Qualifier`, or fallback field name |
| Select multiple types at class level | `classes`/`value` (per legacy annotation) | `types` |
| Mockito default `Answers` | `answer` on mock | `answers` on mock |
| Auto-reset between tests | `reset` | `reset` using the framework package's enum type |
| Mock only if bean already exists | Legacy API semantics | `@MockitoBean(enforceOverride = true)` |
| Boot spy proxy options | Options like `proxyTargetAware` in legacy API | Do not assume 1-to-1 options; review AOP/proxies |
| Spy override mode | Per Spring Boot Test behavior | WRAP existing bean; does not create a real bean when absent |

Example specifying Mockito's smart-null answers on a mock:

```java
// Legacy branch:
@MockBean(answer = Answers.RETURNS_SMART_NULLS)
RemoteDirectory directory;

// Branch using Spring Framework Test:
@MockitoBean(answers = Answers.RETURNS_SMART_NULLS)
RemoteDirectory directory;
```

Reset enums may share names like `AFTER`, `BEFORE`, `NONE`, yet live in **different Java packages**. If legacy code imports `org.springframework.boot.test.mock.mockito.MockReset`, update it to `org.springframework.test.context.bean.override.mockito.MockReset` where required by the new annotation. If tests define custom meta-annotations containing `reset` or `proxyTargetAware`, update the meta-annotation itself for the new branch; editing only test fields at callsites is not enough.

## 7. Reset, test isolation, and context lifecycle

Mocks in Spring Test are normally **reset by default after each test method**. Even so, never rely on method A running before method B or stubbing leaking from an earlier test:

```java
@MockitoBean
DocumentReader reader;

@Test
void documentIsReturned() {
    given(reader.read("doc-a")).willReturn("fixture-a");
    // Run request and assert body inside this same test.
}
```

If you intentionally set reset to `NONE` to share stubbing across multiple requests within **the same test method**, clean up state properly and document why. Avoid scattering `@DirtiesContext` just to mask leaking mock/spy state; it slows the suite dramatically. Changing `@MockitoBean` names/qualifiers/metadata across test classes alters cache keys, creating extra application contexts in CI.

With parallel tests, **never share mutable mocks that concurrent tests re-stub**. If tests share a cached context holding the same mock instance, two parallel methods can overwrite each other's stubbings or interaction verifications. Isolate contexts, avoid parallelizing tests mutating the same mock, or design read-only/per-test fixtures.

## 8. Servlet/MockMvc: keep real HTTP security while upgrading mocks

Consider an endpoint reading documents from `DocumentReader`:

```java
interface DocumentReader {
    String read(String id);
}

@RestController
class DocumentsController {
    private final DocumentReader reader;

    DocumentsController(DocumentReader reader) {
        this.reader = reader;
    }

    @GetMapping("/api/documents/{id}")
    String getDocument(@PathVariable String id) {
        return reader.read(id);
    }
}
```

A **bearer JWT API** security chain requiring `SCOPE_documents.read`:

```java
@Configuration
class DocumentsHttpSecurity {
    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/documents/**")
                    .hasAuthority("SCOPE_documents.read")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth -> oauth
                .jwt(Customizer.withDefaults()))
            .build();
    }
}
```

Example test using the **new annotation to mock only the collaborator**, while keeping the filter chain and security rules real:

```java
@WebMvcTest(controllers = DocumentsController.class)
@Import(DocumentsHttpSecurity.class)
class DocumentsControllerSecurityTest {

    @Autowired MockMvc mvc;

    // Slice test does not scan real services: mock is created in context.
    @MockitoBean DocumentReader reader;

    // Resource server config needs a decoder bean to build the chain.
    // jwt() bypasses this decoder; this is NOT a decoder-validation test.
    @MockitoBean JwtDecoder decoder;

    @Test
    void readerWithAuthorityCanRead() throws Exception {
        given(reader.read("doc-10")).willReturn("fixture-content");

        mvc.perform(get("/api/documents/doc-10")
                .with(jwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_documents.read"))))
            .andExpect(status().isOk())
            .andExpect(content().string("fixture-content"));

        verify(reader).read("doc-10");
    }

    @Test
    void anonymousIsRejectedBeforeReader() throws Exception {
        mvc.perform(get("/api/documents/doc-10"))
            .andExpect(status().isUnauthorized());

        verifyNoInteractions(reader);
    }

    @Test
    void authenticatedButMissingAuthorityIsRejected() throws Exception {
        mvc.perform(get("/api/documents/doc-10")
                .with(jwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_other.read"))))
            .andExpect(status().isForbidden());

        verifyNoInteractions(reader);
    }
}
```

Common static imports come from `SecurityMockMvcRequestPostProcessors.jwt`, `MockMvcRequestBuilders.get`, `MockMvcResultMatchers`, Mockito `given`, `verify`, `verifyNoInteractions`, and JUnit 5 `@Test`. Boot test slices require `spring-security-test`, `spring-test`, and properly configured Spring Security MVC. If you construct `MockMvcBuilders` manually instead of using Spring Boot test auto-configuration, apply `springSecurity()` so the filter chain participates in requests.

Because the endpoint only handles GET, CSRF does not affect these tests. If switching to POST with cookie/session authentication, preserve and test CSRF per policy; **never disable CSRF just to turn migration tests green**.

### What this test does NOT prove

`@MockitoBean JwtDecoder` only satisfies context startup; because `.with(jwt())` injects a synthetic JWT principal, the test skips JWT signature, `exp`, `nbf`, and issuer/audience validation. To test the real decoder, write a separate test with a real `JwtDecoder` sending `Authorization: Bearer <signed-test-JWT>`. Never mock out the decoder with `@MockitoBean` in that decoder test.

Another warning: if `@PreAuthorize` sits **on a method of `DocumentReader` or a mocked service**, calling the mock bypasses the real logic and interceptor under test. The example above deliberately places **URL authorization rules on the real `SecurityFilterChain`** so 401/403 outcomes are meaningful; method security tests must keep the protected bean/service real and mock only downstream collaborators.

## 9. Reactive/WebTestClient: keep real WebFilter chains and Monos

In WebFlux, the logic is analogous, using `SecurityWebFilterChain`, `WebTestClient`, and services returning `Mono`:

```java
interface ReactiveDocumentReader {
    Mono<String> read(String id);
}

@RestController
class ReactiveDocumentsController {
    private final ReactiveDocumentReader reader;

    ReactiveDocumentsController(ReactiveDocumentReader reader) {
        this.reader = reader;
    }

    @GetMapping("/api/documents/{id}")
    Mono<String> getDocument(@PathVariable String id) {
        return reader.read(id);
    }
}

@Configuration
@EnableWebFluxSecurity
class DocumentsReactiveSecurity {
    @Bean
    SecurityWebFilterChain webSecurity(ServerHttpSecurity http) {
        return http.authorizeExchange(auth -> auth
                .pathMatchers(HttpMethod.GET, "/api/documents/**")
                    .hasAuthority("SCOPE_documents.read")
                .anyExchange().denyAll())
            .oauth2ResourceServer(oauth -> oauth
                .jwt(Customizer.withDefaults()))
            .build();
    }
}
```

```java
@WebFluxTest(controllers = ReactiveDocumentsController.class)
@Import(DocumentsReactiveSecurity.class)
class ReactiveDocumentsControllerSecurityTest {
    @Autowired WebTestClient client;

    @MockitoBean ReactiveDocumentReader reader;
    @MockitoBean ReactiveJwtDecoder decoder;

    @Test
    void authorizedReactiveRequestReturnsBody() {
        when(reader.read("doc-10"))
            .thenReturn(Mono.just("fixture-content"));

        client.mutateWith(mockJwt().authorities(
                new SimpleGrantedAuthority("SCOPE_documents.read")))
            .get().uri("/api/documents/doc-10")
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class).isEqualTo("fixture-content");

        verify(reader).read("doc-10");
    }

    @Test
    void missingScopeIsForbidden() {
        client.mutateWith(mockJwt().authorities(
                new SimpleGrantedAuthority("SCOPE_other.read")))
            .get().uri("/api/documents/doc-10")
            .exchange()
            .expectStatus().isForbidden();

        verifyNoInteractions(reader);
    }
}
```

Spring Boot's `@WebFluxTest` typically auto-configures `WebTestClient` for slice tests. When creating a client manually from the application context, use `WebTestClient.bindToApplicationContext(context).apply(springSecurity()).configureClient().build()` and import the real security chain. A pure `bindToController` client bypasses security filters; a 200 response there proves nothing about authorization.

With `WebTestClient.bindToServer()` sending HTTP over a socket, `mockJwt()` does not transmit principals across the network. Supply a real bearer JWT fixture accepted by the server's decoder. If Reactive services use method security, enable `@EnableReactiveMethodSecurity`, keep the proxied bean real, and use `StepVerifier` to assert `onNext`/`onError` at the method layer—not merely that a `Mono` was returned.

## 10. `@MockitoSpyBean`: verifying interactions while running real code

A spy fits when you need to observe **a real bean's** behavior, while avoiding spies on objects with uncontrolled side effects. Example test recorder:

```java
@Component
class AuditRecorder {
    private final AtomicInteger writes = new AtomicInteger();

    void record(String eventName) {
        writes.incrementAndGet();
    }

    int writeCount() {
        return writes.get();
    }
}
```

When `AuditRecorder` is already a bean in the test context:

```java
@MockitoSpyBean
AuditRecorder auditRecorder;

@Test
void successfulRequestRecordsOneEvent() throws Exception {
    int before = auditRecorder.writeCount();

    mvc.perform(get("/api/audit-fixture")
            .with(user("fixture-reader").roles("USER")))
        .andExpect(status().isOk());

    verify(auditRecorder).record("READ");
    assertEquals(before + 1, auditRecorder.writeCount());
}
```

This snippet assumes the test app has `/api/audit-fixture` calling `auditRecorder.record("READ")`, security config permits `ROLE_USER`, and no concurrent request touches the recorder. `verify` checks the invocation while the counter checks the **real logic's** side effect. Under parallel tests, isolate beans/counters by request ID to prevent interference.

**Spy stubbing note:**

```java
// Dangerous when the real method has side effects: this line calls it for real.
when(auditRecorder.writeCount()).thenReturn(10);

// Prefer syntax that avoids calling the real method during stubbing:
doReturn(10).when(auditRecorder).writeCount();
```

Never spy directly on `SecurityFilterChain`, `JwtDecoder`, or a service under `@PreAuthorize` testing just to make tests pass. Spies and AOP proxies interact subtly: confirm calls route through the real Spring proxy, method security executes, and 401/403/200 outcomes remain intact. If you do not need to observe real bean interactions, a clean mock collaborator is usually simpler and safer.

## 11. How do tests fail when annotations are migrated incorrectly?

| Symptom | Possible cause | What to inspect |
| --- | --- | --- |
| IDE cannot find `@MockitoBean` | Spring Framework Test does not support it yet or wrong import | Check `spring-test` version, import new Framework package |
| Context reports missing bean when using spy | `@MockitoSpyBean` needs an existing bean to WRAP | Include the real bean in context or use a mock in slices |
| Context reports multiple candidates of same type | Bean override lacks explicit name/qualifier | Use `name`/`@Qualifier`, verify the right bean is overridden |
| Post-migration, context boots despite missing config bean | `@MockitoBean` defaults to REPLACE_OR_CREATE | Use `enforceOverride=true` in integration tests expecting an existing bean |
| Test returns 200 despite insufficient permissions | Security filters detached or security/protected service accidentally mocked | Check real security chain and 401/403 negative tests |
| `@PreAuthorize` test fails to block | Method security disabled or service replaced by mock | Keep real service, enable method security, invoke via proxy |
| Expired JWT test still passes | Mock `JwtDecoder`/`jwt()` skips validation | Send test-signed JWT through real decoder |
| Spy triggers real I/O during stubbing | `when(spy.method())` invoked the real method | Use `doReturn/doThrow` and avoid spying unisolated I/O |
| CI slows down after migration | Different bean qualifiers/field names altered context caching | Standardize field names/qualifiers and context fixtures |
| Parallel tests interfere with each other | Shared mutable mock/spy stubbing, changed reset behavior | Isolate tests and lifecycles or disable parallel sharing of that context |

A useful technique is an **intentional mutation check in a test environment**: temporarily change the URL rule `hasAuthority("SCOPE_documents.read")` to `permitAll()` and confirm insufficient-permission tests **fail**. If they still pass, the suite is not protecting what it claims. Never commit intentionally weakened security rules; this is an assertion-strength check, not a fix.

## 12. Branch-scoped upgrade workflow instead of sweeping edits

A solid workflow for large projects:

1. **Scope the work:** identify target branch, Spring Boot/Framework Test BOM, Mockito/JUnit, and deprecation policy. If the new API does not exist, do not migrate imports yet.
2. **Classify tests:** Servlet `@WebMvcTest`, Reactive `@WebFluxTest`, `@SpringBootTest`, method security, decoder/introspection/OIDC integration. Each loads beans differently.
3. **Migrate one representative slice:** swap `@MockBean` to `@MockitoBean` for pure collaborators; check imports and attributes (`classes`→`types`, `answer`→`answers`) where used.
4. **Migrate spies separately:** verify real beans exist, no unwanted side effects occur, and AOP/proxies and Mockito interactions remain accurate.
5. **Keep security real:** never replace security chains or policy beans under test; continue testing anonymous, insufficient-permission, and authorized paths.
6. **Verify bean selection:** with multiple beans, use exact names/qualifiers; consider `enforceOverride=true` in integration tests to detect vanished beans.
7. **Verify test isolation/caching:** mock resets, single-test runs, and full-suite runs; ensure no ordering or parallelism bugs.
8. **Run regressions:** Servlet MockMvc, Reactive WebTestClient, `@PreAuthorize`, and real token/IdP tests in their own group. **Do not** treat compilation and 200s as sufficient.
9. **Review diffs:** ensure only imports/annotations/attributes changed; never delete negative cases, weaken authorization, or disable CSRF for migration.
10. **Preserve rollback capability:** commit small changes by test type/branch for easy bisecting if context caching or proxy behavior shifts.

For suites heavy on class-level `@MockBean` or composed meta-annotations, build a per-case mapping table before running search-and-replace. Broad replacements can silently drop behaviors like mock names or reset policies while still compiling cleanly.

## 13. Post-migration security regression matrix

| Scenario | Test tool | Post-upgrade expectation |
| --- | --- | --- |
| Anonymous hits Bearer endpoint | MockMvc or WebTestClient, no mock principal | 401 or entry point per contract; collaborator never called |
| User with JWT principal missing `SCOPE_documents.read` | `jwt()`/`mockJwt()` | 403; service returning protected data is never called |
| Authorized user | Valid JWT fixture, stubbed reader mock | 200 and expected body; reader called once |
| URL rule allows, yet method security denies | Real service with `@PreAuthorize` | Method interceptor not bypassed; 403 per HTTP handling |
| Expired/invalid-signature token | Test-signed Bearer JWT and real decoder | Authentication fails; no mock principal used |
| Opaque token `active:false` | Introspection HTTP stub | Authentication fails |
| OIDC bad nonce/issuer | Provider stub, real callback | Login session not established |
| Denied write operation | Real repository/database test, unrelated externals mocked | Zero unauthorized side effects |
| Spy collaborator running real code | `@MockitoSpyBean` on existing bean | Interaction verified and side effect matches without duplication |

Whenever a test uses `@MockitoBean` on a service holding `@PreAuthorize` rules, this matrix must include **another test using the real service** to ensure method security was not lost. Mocking isolates collaborators; it is never a substitute for verifying the security pipeline.

## 14. Hands-on exercise: migrating Servlet and Reactive HTTP-protected tests

Prepare a test project on a Spring Boot branch verified to support the new annotations. Build two sample `GET /api/documents/{id}` APIs: a Servlet controller and a WebFlux controller (in separate apps/test contexts), each requiring `SCOPE_documents.read`. Provide `DocumentReader`/`ReactiveDocumentReader` as mockable collaborators while keeping security configuration real.

1. **Verify versions:** record target Boot and Framework Test versions, confirming `@MockitoBean`/`@MockitoSpyBean` packages import cleanly before editing.
2. **Migrate a mock:** change `@MockBean DocumentReader reader` to `@MockitoBean DocumentReader reader`. In `@WebMvcTest`, keep the default REPLACE_OR_CREATE because the service is excluded from the slice.
3. **Run the Servlet HTTP triad:** anonymous 401, JWT principal missing scope 403, JWT principal with scope 200 and expected body; assert `verifyNoInteractions(reader)` in both denied cases.
4. **Migrate Reactive:** repeat with `@WebFluxTest`, `@MockitoBean ReactiveDocumentReader`, `Mono.just(...)`, and `WebTestClient`. Verify the real `SecurityWebFilterChain` runs.
5. **Select bean by name:** add two implementations of an interface and use `@MockitoBean(name = "...")`; prove unrelated beans are untouched.
6. **Verify `enforceOverride`:** in an integration test with an existing real bean, enable `@MockitoBean(enforceOverride = true)`; temporarily remove the bean and confirm context startup fails.
7. **Migrate a spy:** use `@MockitoSpyBean` on an existing `AuditRecorder`, verify calls, and confirm real logic executes. Use `doReturn` when stubbing methods with side effects.
8. **Ensure mocks do not mask security:** keep a `@PreAuthorize` test on a real service; temporarily drop the authority and confirm denial.
9. **Verify real authentication mechanisms:** test decoder/opaque introspection/OIDC callbacks separately; do not mock the authenticating component in those tests.
10. **Verify CI:** run the full suite with real parallelism, check lifecycle/reset/context cache; ensure failure logs contain no credentials, secrets, or raw tokens.

### Completion criteria

- Migrated only when the target branch provides compatible Spring Framework Test APIs.
- No legacy Boot test annotations remain in migrated scope; attributes and names/qualifiers are mapped accurately.
- Understand **REPLACE_OR_CREATE** on `@MockitoBean` vs **WRAP** on `@MockitoSpyBean`; use `enforceOverride` where missing beans must fail fast.
- Servlet and Reactive suites retain both **allowed and denied** cases (200/401/403), verifying bodies or side effects.
- Security beans and interceptors under test are not mocked away; real service/method security tests exist.
- Mocks/spies reset cleanly and remain safe across tests; the suite runs reliably in CI.
- Mock decoders or mock principals are never used to claim signatures, issuers, nonces, or HTTP introspection were verified.

## Key takeaways

**Migrating `@MockBean`/`@SpyBean` to `@MockitoBean`/`@MockitoSpyBean` changes how Spring Test overrides beans—it is not merely an annotation rename.** First verify your target branch and versions; then check syntax, bean names, qualifiers, reset behavior, and the difference between creating mocks and wrapping real beans with spies. In **SPRING_SECURITY_TESTING**, keep the security filters and method security under verification **real**, mock only true collaborators, and rerun HTTP 200/401/403 assertions on MockMvc/WebTestClient. Compiling is only the first step; tests protect the application only when unauthorized requests remain blocked and authorized requests keep returning accurate results after the upgrade.
