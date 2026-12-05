# Verifying No Unauthorized Reads or Writes Occur Even When Status Codes Are Right

In HTTP authorization testing, a `401`, `403`, or `404` response proves only **which status code the client received**. It does not prove that the resource is safely protected. An API might return `403 Forbidden` while still placing confidential data in the response body, writing changes to the database, publishing a business event, or calling an external service before denying the request.

This lesson focuses on proving the opposite with `spring-security-test`: unauthorized users **cannot read data** and **cannot trigger business mutations**, while authorized users can still operate normally. The technique applies to Spring Security on Servlet with `MockMvc`, and extends to Reactive with `WebTestClient`.

## 1. Defining What Must Be Proved

Suppose a note management system provides two endpoints:

- `GET /api/notes/{id}`: view note content.
- `PATCH /api/notes/{id}`: update note content.

`alice` and `bob` are both validly logged in and both hold the `USER` role, yet each owns only their own notes. If `alice` guesses `bob`'s note ID, the request must still be blocked. This is a classic case of **Broken Object Level Authorization (BOLA)**, often called IDOR when a resource ID is abused for unauthorized access.

An authorization test case should prove all of the following invariants simultaneously:

| Evidence layer | Question to answer | What to observe in tests |
|---|---|---|
| HTTP | Was the request rejected per policy? | Status is the `401`, `403`, or `404` intentionally used by the system |
| Returned data | Was confidential content/metadata leaked? | Body, headers, cookies, redirect URLs, and error messages contain none of the resource's data |
| Persisted state | Were unauthorized writes made despite denial? | The record and related records retain their pre-request values |
| Side effects | Were any emails, events, jobs, uploads, or external calls executed? | No unintended business actions; audit logs recording the denial may still be expected |
| Positive control | Can a genuinely authorized user still use the feature? | Same endpoint with a permitted identity returns data or writes successfully |

**Testing principle:** `right status` is one condition; `no data leakage` and `no state change` are independent conditions. A test checking only `status().isForbidden()` can stay green while the vulnerability remains.

### Privilege-Escalation and Bypass Patterns to Cover

| Scenario | Example | Outcome to prove |
|---|---|---|
| Unauthenticated | Calling the API without an identity | Blocked with no reads or writes |
| Horizontal bypass | `alice` accessing `bob`'s note | None of `bob`'s content returned; `bob`'s note unmodified |
| Vertical bypass | `USER` calling an `ADMIN`-only API | Administrative action not executed |
| Missing scope | Token with only `notes.read` calling a write API | No update performed despite valid token |
| Wrong tenant | Member of org A trying an ID from org B | Org B data neither leaked nor modified |
| Listing query | `GET /api/notes` filtering ownership improperly | List contains no IDs/content belonging to others |
| Batch write | One request sending both allowed and forbidden IDs | No unauthorized updates slip through; clarify atomic vs. partial-success policy |
| Field-level access | Caller allowed to view a profile yet not sensitive fields | DTO/JSON omits restricted fields |

`404` is sometimes used to conceal a resource's existence. If the API contract chooses that policy, assert `404`; do not force every wrong-owner case to return `403`. Regardless of the chosen status code, you must still verify no information leaks and no unauthorized writes occur.

## 2. Why Tests Checking Only Status Can Create a False Sense of Security

Consider an out-of-order implementation:

```java
@PatchMapping("/api/notes/{id}")
ResponseEntity<Void> edit(@PathVariable UUID id,
                          @RequestBody EditNoteRequest request) {
    noteRepository.updateText(id, request.text()); // Already written first
    if (!currentUserCanEdit(id)) {
        return ResponseEntity.status(HttpStatus.FORBIDDEN).build();
    }
    return ResponseEntity.noContent().build();
}
```

This test can **falsely PASS**:

```java
mockMvc.perform(patch("/api/notes/{id}", anotherUserNoteId)
        .with(user("alice"))
        .with(csrf())
        .contentType(MediaType.APPLICATION_JSON)
        .content("{\"text\":\"INJECTED\"}"))
    .andExpect(status().isForbidden());
```

Even though the response is `403`, the update already happened. Similar bugs arise when:

- A controller or service catches `AccessDeniedException` after already calling the repository.
- Authorization is enforced on the detail endpoint yet forgotten on update, delete, or export endpoints.
- A DTO holds secret fields before response filters strip them; error paths still accidentally serialize the DTO.
- Checks inspect only the `USER` role without checking the **resource owner** or tenant.
- Business code sends notifications, emits events, or calls external services before verifying permissions.

Fix the root cause by checking permissions before the protected business action and scoping queries by permissions when appropriate. Then write tests verifying **actual outputs and persisted state**.

## 3. Building a Servlet Example with Owner-Based Authorization

Example using Spring Boot 3.x, Spring Security 6.x, `MockMvc`, and JPA. When using another Boot version, let Spring Boot manage the corresponding Security library versions.

### 3.1. Dependencies for a Gradle Project

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-security'
    implementation 'org.springframework.boot:spring-boot-starter-data-jpa'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
    testRuntimeOnly 'com.h2database:h2'
}
```

Use a dedicated test datasource (such as H2) so read/write tests never touch real data. `spring-security-test` provides `@WithMockUser`, the `user()`, `csrf()`, and `jwt()` request post-processors, and security-context mocking tools. This dependency must stay in test scope.

### 3.2. Entity, Repository, and Response DTO

The snippets below omit packages/imports to focus on class relationships; place each type in its appropriate Java file.

```java
@Entity
@Table(name = "notes")
public class Note {

    @Id
    private UUID id;

    @Column(nullable = false)
    private String ownerUsername;

    @Column(nullable = false)
    private String text;

    protected Note() {}

    public Note(UUID id, String ownerUsername, String text) {
        this.id = id;
        this.ownerUsername = ownerUsername;
        this.text = text;
    }

    public UUID getId() {
        return id;
    }

    public String getOwnerUsername() {
        return ownerUsername;
    }

    public String getText() {
        return text;
    }

    public void setText(String text) {
        this.text = text;
    }
}
```

```java
public interface NoteRepository extends JpaRepository<Note, UUID> {
    boolean existsByIdAndOwnerUsername(UUID id, String ownerUsername);
}

public record NoteResponse(UUID id, String text) {}

public record EditNoteRequest(String text) {}
```

The API never returns JPA entities directly. `NoteResponse` includes only fields the client is allowed to receive. In real systems, ensure DTOs never expose tokens, secrets, private addresses, or fields from another tenant.

### 3.3. Request and Business-Method Protection Policy

```java
@Configuration
@EnableWebSecurity
@EnableMethodSecurity
class NoteSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/notes/**").authenticated()
                .anyRequest().denyAll())
            .httpBasic(Customizer.withDefaults());
        return http.build();
    }
}
```

In this illustrative configuration, requests must be authenticated to clear the HTTP layer. Object-level authorization is further enforced at the service layer, where the identity can be matched against the real ID. The configuration keeps **default CSRF**, so request-valid `PATCH` tests must send a CSRF token with `.with(csrf())`. For purely stateless bearer-token APIs that do not rely on cookies/sessions, projects can design CSRF according to their stateless model; never carelessly copy a CSRF-disabled configuration into session-based web applications.

```java
@Component("noteOwnership")
public class NoteOwnership {

    private final NoteRepository repository;

    public NoteOwnership(NoteRepository repository) {
        this.repository = repository;
    }

    public boolean owns(Authentication authentication, UUID id) {
        return authentication != null
                && authentication.isAuthenticated()
                && repository.existsByIdAndOwnerUsername(
                        id, authentication.getName());
    }
}
```

```java
@Service
public class NoteService {

    private final NoteRepository repository;

    public NoteService(NoteRepository repository) {
        this.repository = repository;
    }

    @PreAuthorize("@noteOwnership.owns(authentication, #id)")
    public NoteResponse read(@P("id") UUID id) {
        Note note = repository.findById(id)
                .orElseThrow(() ->
                        new ResponseStatusException(HttpStatus.NOT_FOUND));
        return new NoteResponse(note.getId(), note.getText());
    }

    @Transactional
    @PreAuthorize("@noteOwnership.owns(authentication, #id)")
    public void updateText(@P("id") UUID id, String text) {
        Note note = repository.findById(id)
                .orElseThrow(() ->
                        new ResponseStatusException(HttpStatus.NOT_FOUND));
        note.setText(text);
    }
}
```

`@P("id")` is `org.springframework.security.core.parameters.P`; it ensures SpEL resolves parameter `#id` reliably even when compiler `-parameters` is off. In the service, `@PreAuthorize` prevents invoking the method body for unowned resources. In multi-tenant applications, checks must verify **both tenant and object permission**, taking tenant/membership from a trusted server-side context rather than blindly trusting a `tenantId` in the request.

```java
@RestController
@RequestMapping("/api/notes")
public class NoteController {

    private final NoteService service;

    public NoteController(NoteService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    public NoteResponse read(@PathVariable UUID id) {
        return service.read(id);
    }

    @PatchMapping("/{id}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void updateText(@PathVariable UUID id,
                           @RequestBody EditNoteRequest request) {
        service.updateText(id, request.text());
    }
}
```

This pattern enforces controls at both the HTTP and business layers. If business logic is called from jobs, message consumers, or another controller, the service policy still protects the resource. Avoid invoking a `@PreAuthorize` method via `this.method()` inside the same bean, as self-invocation can bypass the Spring AOP proxy.

## 4. Integration Testing: Checking Both Response and Persisted Data

When verifying object-level permissions, prefer loading the **real SecurityFilterChain, controller, service, policy, and repository**. `@SpringBootTest` combined with `@AutoConfigureMockMvc` sends tests through the Servlet Security flow and persists data in the test database.

```java
@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("test")
class NoteAuthorizationIT {

    private static final UUID ALICE_ID =
            UUID.fromString("11111111-1111-4111-8111-111111111111");
    private static final UUID BOB_ID =
            UUID.fromString("22222222-2222-4222-8222-222222222222");

    @Autowired
    MockMvc mockMvc;

    @Autowired
    NoteRepository repository;

    @BeforeEach
    void setUp() {
        repository.deleteAll();
        repository.saveAll(List.of(
                new Note(ALICE_ID, "alice", "ALICE_PRIVATE"),
                new Note(BOB_ID, "bob", "BOB_SECRET_MARKER")
        ));
    }

    @Test
    void anonymousCannotRead() throws Exception {
        mockMvc.perform(get("/api/notes/{id}", BOB_ID))
                .andExpect(status().isUnauthorized())
                .andExpect(content().string(
                        not(containsString("BOB_SECRET_MARKER"))));
    }

    @Test
    @WithMockUser(username = "alice", roles = "USER")
    void aliceCannotReadBobsNoteEvenThoughBothAreUsers()
            throws Exception {
        mockMvc.perform(get("/api/notes/{id}", BOB_ID))
                .andExpect(status().isForbidden())
                .andExpect(content().string(
                        not(containsString("BOB_SECRET_MARKER"))));
    }

    @Test
    @WithMockUser(username = "alice", roles = "USER")
    void aliceCannotChangeBobsNoteEvenWhenCsrfIsValid()
            throws Exception {

        String before = repository.findById(BOB_ID)
                .orElseThrow().getText();

        mockMvc.perform(patch("/api/notes/{id}", BOB_ID)
                        .with(csrf())
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"text\":\"TAMPERED\"}"))
                .andExpect(status().isForbidden())
                .andExpect(content().string(
                        not(containsString("BOB_SECRET_MARKER"))));

        String after = repository.findById(BOB_ID)
                .orElseThrow().getText();

        assertThat(after).isEqualTo(before);
        assertThat(after).isEqualTo("BOB_SECRET_MARKER");
    }

    @Test
    @WithMockUser(username = "bob", roles = "USER")
    void bobCanReadHisOwnNote() throws Exception {
        mockMvc.perform(get("/api/notes/{id}", BOB_ID))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.id").value(BOB_ID.toString()))
                .andExpect(jsonPath("$.text").value("BOB_SECRET_MARKER"));
    }

    @Test
    @WithMockUser(username = "bob", roles = "USER")
    void bobCanUpdateHisOwnNote() throws Exception {
        mockMvc.perform(patch("/api/notes/{id}", BOB_ID)
                        .with(csrf())
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"text\":\"BOB_NEW_TEXT\"}"))
                .andExpect(status().isNoContent());

        assertThat(repository.findById(BOB_ID).orElseThrow().getText())
                .isEqualTo("BOB_NEW_TEXT");
    }
}
```

Key static imports for reading the example:

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.hamcrest.Matchers.containsString;
import static org.hamcrest.Matchers.not;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.patch;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
```

The rest uses standard imports from JUnit Jupiter, Spring Boot Test, Spring Test, Spring Security Test, JPA, `java.util.List`, and `java.util.UUID`. The example assumes the `test` profile has an appropriate test datasource and JPA schema generation or migrations have run. Do not annotate the whole test class with `@Transactional` when you want to observe real transactions and actual write timing; when using JPA with a persistence cache, you may need `flush`, `clear`, or reading in a new transaction to verify database state.

The key resides in `aliceCannotChangeBobsNoteEvenWhenCsrfIsValid`:

1. Capture a snapshot of the real value before the request.
2. Send a **CSRF-valid** request so `403` arises from the ownership policy, not a missing CSRF token.
3. Assert the response is rejected and contains no secret data.
4. Re-read the repository after the request; prove the value remained unchanged.
5. Run a positive control test with `bob` to verify the endpoint still works for the authorized owner.

A bug that writes first and then returns `403` will fail step 4. A bug that mistakenly blocks every `PATCH` via CSRF might let the negative test pass, yet will be caught by the positive control test.

**Example scope limitation:** H2/JPA and the `notes` table illustrate only a single resource. If the application uses distributed transactions, caches, object storage, event buses, or external services, snapshotting one column is not enough to conclude the entire business state remained untouched.

## 5. Measuring the Right Side Effects: Database, Events, Audit, and External Services

For an operation like `POST /orders/{id}/approve`, checking `status=403` and an unchanged `orders.status` might still miss an email sent or a message published. First list **every critical state** a permitted operation is allowed to change:

| Action when permitted | Invariant when denied | How to measure |
|---|---|---|
| Edit note | Content and updated timestamp unchanged | Re-query the DB record |
| Delete document | Document and object-storage file still exist | Inspect DB and fake object storage |
| Approve order | Status, inventory, and balance unchanged | Snapshot related tables |
| Publish event | No `NoteUpdated` business event emitted | Spy/mock at the publisher port, or check outbox |
| Send email | Email service never invoked | Verify external port interactions |
| Schedule job | No unintended business tasks queued | Inspect queue or fake scheduler |

For example, if `NoteService` adds a `NotificationGateway` port, you can spy/mock the **external port** in the integration test:

```java
// Illustrative extension: gateway is called by the service when the update succeeds.
@MockitoBean
NotificationGateway notificationGateway;

@Test
@WithMockUser(username = "alice")
void deniedUpdateDoesNotNotify() throws Exception {
    mockMvc.perform(patch("/api/notes/{id}", BOB_ID)
                    .with(csrf())
                    .contentType(MediaType.APPLICATION_JSON)
                    .content("{\"text\":\"TAMPERED\"}"))
            .andExpect(status().isForbidden());

    verify(notificationGateway, never()).noteChanged(any());
}
```

`@MockitoBean` is used in newer Spring Framework/Spring Boot releases that provide it; older Boot projects can use `@MockBean` per their version. You must add the gateway to the application before running this extension. **Never mock the entire `NoteService` or `NoteOwnership` and claim the real policy was tested**: mocking away authorization logic is a common cause of false-green tests.

Recording an audit entry for a denied request (such as `AccessDeniedAttempt`) may be **expected behavior**. Therefore, assert that no *forbidden business side effects* occurred rather than asserting that zero logs, metrics, or audit records were written.

For asynchronous operations, checking immediately after the response may miss delayed side effects. Await a bounded completion signal, use a fake queue/clock, or inspect the outbox. Never rely on arbitrary `Thread.sleep` calls to prove no message was emitted.

## 6. Denying Reads: Look Beyond the Response Body

Distinguish at least three sources of information leakage:

**Data leaked in the response:** The API returns `403` yet includes pre-built JSON or an error response attaching the object, stack trace, or internal details. Check the body, headers, and cookies for resource-specific marker values. `status=404` also does not guarantee a safe empty response.

**Leaked through another endpoint:** The detail endpoint is blocked, yet `/api/notes?owner=bob`, `/api/notes/export`, `/api/notes/{id}/history`, `/api/notes/{id}/attachments`, or search still exposes the data. Test the full endpoint matrix, especially list/search/export/bulk routes.

**Leaked through pagination and metadata:** A listing might omit `bob`'s record content yet return system-wide total counts, IDs, filenames, thumbnails, or download URLs. Clearly define the allowed visibility scope per policy and assert those fields.

For a listing endpoint, `200 OK` is completely valid; what matters is that **the returned result set is filtered properly**:

```java
@Test
@WithMockUser(username = "alice")
void listContainsOnlyNotesVisibleToAlice() throws Exception {
    mockMvc.perform(get("/api/notes"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$[*].id",
                    not(hasItem(BOB_ID.toString()))))
            .andExpect(content().string(
                    not(containsString("BOB_SECRET_MARKER"))));
}
```

The snippet above is a variant for applications that also expose `GET /api/notes`; this endpoint is not in the minimal controller in section 3. When implementing it, filter by permissions **at the query layer** (such as `findByOwnerUsername(...)` combined with tenant) and paginate over the permitted set rather than loading all resources and filtering arbitrarily in the response.

Beyond `containsString`, you can parse JSON into a DTO/`JsonNode` to assert exact allowed fields and values. Checking secret markers is a useful extra check, not a substitute for verifying the permitted output schema.

## 7. Distinguishing Authentication, Authorization, and CSRF Errors

A `403` can have multiple origins. If a `PATCH` request omits CSRF in a session-based application, Spring Security may block it in `CsrfFilter` **before object-authorization logic ever runs**. That `403` test then fails to prove `alice` was blocked from editing `bob`'s note.

Compare the two cases:

```java
// Testing CSRF: missing token, so the request is blocked.
mockMvc.perform(patch("/api/notes/{id}", BOB_ID)
        .with(user("bob"))
        .contentType(MediaType.APPLICATION_JSON)
        .content("{\"text\":\"NEW\"}"))
    .andExpect(status().isForbidden());

// Testing ownership: supply a valid CSRF token.
mockMvc.perform(patch("/api/notes/{id}", BOB_ID)
        .with(user("alice"))
        .with(csrf())
        .contentType(MediaType.APPLICATION_JSON)
        .content("{\"text\":\"NEW\"}"))
    .andExpect(status().isForbidden());
```

Both can return `403`, yet they prove **two different mechanisms**. To verify the ownership policy accurately, negative tests must remove unrelated barriers, and `bob`'s positive test must succeed.

Points to observe:

- `401 Unauthorized` typically represents unauthenticated requests in HTTP Basic/Bearer REST APIs; form-login configurations may redirect with `302`, so expectations must match the application's entry point.
- `403 Forbidden` typically represents authenticated requests lacking permissions or missing CSRF; never infer the cause from status alone.
- `404 Not Found` may be used for nonexistent resources **or** intentionally concealed resources. Also check for no data leakage and no resource modification.
- `@WithMockUser(roles = "ADMIN")` creates authority `ROLE_ADMIN`; `@WithMockUser(authorities = "SCOPE_notes.write")` creates **that exact string** as an authority. `hasRole("ADMIN")` and `hasAuthority("SCOPE_notes.write")` are not equivalent.
- `@WithMockUser` places an identity into the test security context; it does not prove passwords, the HTTP Basic decoder, Bearer JWT decoder, or OIDC login actually work.

## 8. JWT, OAuth2, and OIDC: Mocking the Right Identity Type

If the real API uses an OAuth2 Resource Server, *authorization* tests can use `SecurityMockMvcRequestPostProcessors.jwt()` instead of `@WithMockUser`. This builds a subject, scopes, and claims matching real cases.

```java
mockMvc.perform(get("/api/notes/{id}", BOB_ID)
        .with(jwt()
                .jwt(token -> token.subject("alice"))
                .authorities(new SimpleGrantedAuthority(
                        "SCOPE_notes.read"))))
    .andExpect(status().isForbidden())
    .andExpect(content().string(
            not(containsString("BOB_SECRET_MARKER"))));
```

With the access checker in section 3, `authentication.getName()` corresponds to the subject of the default `JwtAuthenticationToken`. When an application maps the principal from another claim, tests must simulate the real mapping. Avoid assuming `sub`, `preferred_username`, `user_id`, and database owner IDs always match.

When an endpoint also requires a scope, the policy can be expressed as:

```java
@PreAuthorize(
    "hasAuthority('SCOPE_notes.write') " +
    "and @noteOwnership.owns(authentication, #id)")
```

With that policy, test two **independent** cases: the owner's token missing `SCOPE_notes.write`, and a token with the scope accessing someone else's ID. Testing only one case can miss bugs in the other condition. Note: changing `@PreAuthorize` as above is an illustrative extension, so the `@WithMockUser(roles="USER")` tests in section 4 would need the corresponding authorities updated.

`jwt()` sets up an authentication context for authorization tests; it **does not verify signature, expiry, issuer, audience, or the real `JwtDecoder` path**. Use a separate group of integration tests with the real Resource Server configuration or an intentional test decoder to prove invalid tokens are blocked **before** business logic runs. Only when both test groups pass do you have evidence for both token authentication and object authorization.

For browser-based OAuth2/OIDC login, Spring Security Test also provides `oauth2Login()` and `oidcLogin()`. They create mocked logged-in users/principals to test policies reading authorities and OIDC claims; they do not simulate the full redirect flow to the identity provider. When authorization logic reads claims such as `tenant_id`, `groups`, or `email_verified`, set those claims explicitly in tests and verify the mapping the application actually uses.

## 9. Reactive: Same Invariants, Different Security Context Setup

With Spring WebFlux, use `WebTestClient` integrated with Spring Security instead of `MockMvc`. On WebFlux, the security context lives in the Reactor context; tests should use `SecurityMockServerConfigurers.mockUser()` or `mockJwt()` on requests.

The example below assumes a Reactive application with equivalent endpoints, a reactive repository, and appropriate `SecurityWebFilterChain`/`@EnableReactiveMethodSecurity` configuration:

```java
@SpringBootTest
@AutoConfigureWebTestClient
class ReactiveNoteAuthorizationIT {

    @Autowired
    WebTestClient client;

    @Autowired
    ReactiveNoteRepository repository;

    private static final UUID BOB_ID =
            UUID.fromString("22222222-2222-4222-8222-222222222222");

    @Test
    void aliceCannotReadBobsNote() {
        var result = client.mutateWith(mockUser("alice"))
                .get()
                .uri("/api/notes/{id}", BOB_ID)
                .exchange()
                .expectStatus().isForbidden()
                .expectBody()
                .returnResult();

        byte[] bytes = result.getResponseBody();
        String body = bytes == null ? "" :
                new String(bytes, StandardCharsets.UTF_8);

        assertThat(body).doesNotContain("BOB_SECRET_MARKER");
    }

    @Test
    void aliceCannotModifyBobsNote() {
        client.mutateWith(mockUser("alice"))
                .mutateWith(csrf())
                .patch()
                .uri("/api/notes/{id}", BOB_ID)
                .contentType(MediaType.APPLICATION_JSON)
                .bodyValue("{\"text\":\"TAMPERED\"}")
                .exchange()
                .expectStatus().isForbidden();

        StepVerifier.create(repository.findById(BOB_ID))
                .assertNext(note -> assertThat(note.getText())
                        .isEqualTo("BOB_SECRET_MARKER"))
                .verifyComplete();
    }
}
```

Static imports for the Reactive example:

```java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;
```

For mocked JWT tokens in WebFlux, replace `mockUser("alice")` with `mockJwt().jwt(jwt -> jwt.subject("alice"))` and add the needed authorities/claims. Use `.mutateWith(...)` as above only when the client is bound to the application via Spring WebFlux's test mechanism. If `WebTestClient` sends HTTP requests over the network to a real server, client-side mock security contexts do not propagate to the server; in that case send real credentials/tokens over HTTP.

Ensure `bob`'s fixture exists in the reactive database before the test and include a positive control test with the real owner. If WebFlux disables CSRF because it uses stateless tokens, adjust the example accordingly; do not let a CSRF `403` mask an object-authorization bug. For Reactive write requests, after the response completes, also verify the underlying state and any corresponding asynchronous side effects.

## 10. A Test Matrix Beyond Just "Allowed" and "Denied"

A test suite capable of catching common bugs should combine **identity**, **functional permissions**, **object permissions**, **operation type**, and **post-condition evidence**. Example:

| Identity | Functional permission | Resource | Request | Expectation and evidence |
|---|---|---|---|---|
| Anonymous | None | Bob's | `GET` | `401` per Basic config; no content leaked |
| Alice | `USER` | Bob's | `GET` | `403` per example; body contains no Bob marker |
| Alice | `USER` | Bob's | `PATCH` + CSRF | `403`; Bob's DB row untouched |
| Bob | `USER` | Bob's | `GET` | `200`; only permitted fields |
| Bob | `USER` | Bob's | `PATCH` + CSRF | `204`; DB updated as expected |
| Alice | Missing write scope | Alice's | `PATCH` | `403`; DB untouched when scope policy is enabled |
| Alice | Has write scope | Bob's | `PATCH` | `403`; object permission still blocks |
| Tenant A user | Sufficient role | Tenant B's | `GET`/`PATCH` | Blocked; no leak or change to B's data |
| Alice | Sufficient read permission | Multiple resources | `GET /api/notes` | `200`; returns only notes Alice is allowed to view |

Tests should also cover **nonexistent resources**, **guessed IDs**, **URL ID differing from body ID**, **mid-flow ownership changes**, **bulk APIs**, and **URL-based file downloads** if supported by the product. For multi-tenant systems, create fixtures with identical usernames across different tenants to catch owner checks missing a tenant condition.

In particular, a request modifying multiple records needs an explicit policy: reject the whole batch in a transaction or allow permitted items individually. Tests must prove the exact designed rule rather than assuming status `207`/`403` guarantees atomicity.

## 11. Signs of False-Green Tests to Fix

| Sign | Why it is dangerous | How to fix |
|---|---|---|
| Asserting only `isForbidden()` | Cannot tell whether DB or body leaked/changed | Also assert body, persisted state, and events |
| `PATCH` returns `403` without sending CSRF | May be testing `CsrfFilter` instead of object authorization | Send `.with(csrf())` and also test the valid owner |
| Mocking `NoteService` when the service holds `@PreAuthorize` | Bypasses or replaces real authorization logic | Use the real service; mock external ports separately |
| Using `MockMvcBuilders.standaloneSetup(...)` without Security | Bypasses `SecurityFilterChain` | Use `@AutoConfigureMockMvc` or `.apply(springSecurity())` with proper test config |
| Using `@WithMockUser` to conclude real JWTs are verified | Skips token decoder/signature checks | Separate filter-level JWT authentication tests from authorization tests |
| Wrong `roles`/`authorities` assignment | Test runs with different authorities than production | Check `ROLE_`, `SCOPE_`, and claim mappings |
| Testing only denied requests, no permitted requests | An endpoint that rejects everything would still pass | Add a positive control with the right owner/authorities |
| Running write tests in a rolled-back test tx or reading cached entities | Easy to misread real DB state after request | Re-read in an independent transaction/persistence context |
| Checking response yet skipping download, search, and export endpoints | Leaks via alternate paths remain | Cover every read path to the resource |
| Checking only one column of a record | Related tables, emails, or events might still execute | List and measure all critical business side effects |

To verify whether a test actually catches real bugs, you can intentionally make a change **only on a local test branch**: remove the ownership check or perform the write before returning `403`. The right test must turn red because data leaked or state changed. Then restore the correct code. This is a useful check confirming your assertions measure real security behavior rather than just status codes or mocks.

## 12. Applying This Workflow to a Real Endpoint

Suppose you need to test `DELETE /api/projects/{projectId}/members/{userId}`. Proceed step by step:

1. **Identify subjects and permissions:** Who may remove a member? Is permission determined by role, scope, tenant, or project relationship? The target user and the acting user may be different people.
2. **Set up controlled fixtures:** Create projects A and B; allow a user to act in A but not in B. Record exact IDs, pre-request values, and each subject's permissions.
3. **Send a forbidden request that is valid at other layers:** Authenticate properly, supply CSRF if needed, and send valid IDs/body formats so you do not get `400` or `403` from an unrelated mechanism.
4. **Assert the HTTP layer and response:** Expect `403`/`404` per contract; check body, headers, and URLs for sensitive data leaks.
5. **Assert business invariants:** B's membership remains intact; member count, user permissions, events, jobs, and business emails remain unchanged.
6. **Run the positive control:** An admin of B can remove B's member; only the expected record and events change.
7. **Test permission variants:** Same tenant without the role, role from another tenant, locked user, batch requests, mismatched target ID, and nonexistent resources.

In CI test suites, name tests after the **post-condition**: `cannotReadForeignTenantDocument`, `deniedTransferDoesNotChangeBalance`, `forbiddenDeleteDoesNotPublishEvent`, rather than merely `returns403`. These names help future maintainers understand the exact security contract each test protects.

The most trustworthy result comes when a test simultaneously proves: an unauthorized request is denied, **no protected data appears in the output**, **no unintended business mutation occurs**, and an equivalent request with valid permissions succeeds. At that point, your tests protect real resource-access behavior, far beyond a bare HTTP status assertion.
