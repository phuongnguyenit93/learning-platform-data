# Testing Access to Another User's or Tenant's Resources

## 1. Problem: Properly Logged-In Users Can Still Read Someone Else's Data

An API returns a document by identifier:

```http
GET /api/documents/101 HTTP/1.1
Authorization: Bearer <alices-access-token>
```

If the controller only checks that the caller **is logged in** and then calls `repository.findById(101)`, Alice can swap `101` for Bob's ID or another tenant's ID. This is an object-level access control flaw, commonly known as **Broken Object Level Authorization (BOLA)** or **Insecure Direct Object Reference (IDOR)**. Having an unpredictable ID, a valid JWT, or `ROLE_USER` does not automatically guarantee permission for **each individual resource**.

In multi-tenant systems, flaws can happen across two independent boundaries:

- **Owner boundary:** Alice and Bob belong to the same tenant, yet a document allows only its owner to read it.
- **Tenant boundary:** Alice in tenant `alpha` must never read records belonging to tenant `beta`, even when matching user ID, email, role, or having the document read scope.

This lesson belongs to the **Data and Isolation** chapter in the **SPRING_SECURITY_TESTING** module. We will verify data access policies using `spring-security-test`, `MockMvc`, and `WebTestClient`, mocked identities via `SecurityContext`, `@WithMockUser`, JWT/OAuth2/OIDC, along with HTTP **401/403/404/200** scenarios. The focus is not only "the API returns an error", but also **never reading, modifying, deleting, or disclosing another user's or tenant's data**.

After this lesson, learners will be able to:

1. Enforce access control at the **record level** instead of only checking broad roles/scopes.
2. Write queries that always include `tenantId` and `ownerSubject` when policy requires both.
3. Build Alice/Bob and alpha/beta tenant fixtures to test cross-access.
4. Explain when to deny with `403 Forbidden` versus returning `404 Not Found` to limit existence disclosure.
5. Test Servlet apps via `MockMvc` with `jwt()` and Reactive apps via `WebTestClient.mutateWith(mockJwt())`.
6. Verify **actual data impact** after PUT/PATCH/DELETE, not stopping at status codes.
7. Distinguish mock authentication from real JWT signature verification, tenant claims, and authority mapping through a real decoder.
8. Design test databases/fixtures so tests never mix data or depend on execution order.

## 2. Example Model and Authorization Contract

Consider a document management system. Each record has minimal fields:

| ID | Tenant | Owner (`ownerSubject`) | Document Title |
|---|---|---|---|
| `101` | `alpha` | `alice` | `alpha-alice-plan` |
| `102` | `alpha` | `bob` | `alpha-bob-budget` |
| `201` | `beta` | `alice` | `beta-alice-contract` |
| `202` | `beta` | `carol` | `beta-carol-notes` |

Here **two users share subject `alice` across two different tenants**. This dataset is chosen deliberately: if a query checks only `ownerSubject = alice` and forgets the tenant, the test will catch the bug.

Suppose the policy for `GET /api/documents/{id}` is:

- Caller must present an authenticated JWT.
- `Authentication` must hold authority `SCOPE_docs:read`.
- JWT must carry valid `sub` and `tenant_id` values from a trusted source.
- Only documents where **`document.tenantId = principal.tenant_id` and `document.ownerSubject = principal.sub`** may be read.
- For nonexistent documents **or** existing documents outside the allowed scope, return `404` per an existence-hiding policy.
- When unauthenticated: `401`. When authenticated yet missing the scope or required identity claim: `403`.

### 2.1. Expected Permission Matrix

| Caller | Tenant Claim | Authority | Requested ID | Outcome |
|---|---|---|---|---|
| Alice | `alpha` | `SCOPE_docs:read` | `101` | 200 |
| Alice | `alpha` | `SCOPE_docs:read` | `102` | 404: Bob's document in same tenant |
| Alice | `alpha` | `SCOPE_docs:read` | `201` | 404: Alice in another tenant |
| Alice | `beta` | `SCOPE_docs:read` | `201` | 200 |
| Bob | `alpha` | `SCOPE_docs:read` | `102` | 200 |
| Bob | `alpha` | `SCOPE_docs:read` | `101` | 404 |
| Alice | `alpha` | `SCOPE_profile` | `101` | 403: missing scope |
| Alice | missing `tenant_id` | `SCOPE_docs:read` | `101` | 403: incomplete identity info |
| Anonymous | — | — | `101` | 401 |
| Alice | `alpha` | `SCOPE_docs:read` | `999` | 404: nonexistent document |

This is an **illustrative application contract**, not a fixed HTTP rule for all systems. Another API might return `403` when an authenticated user lacks access to a resource. Regardless, maintain a consistent policy and never let status, body, or response timing leak out-of-scope documents.

### 2.2. Authorization Has Multiple Layers, Not One `if`

```mermaid
flowchart TD
    A["GET /api/documents/{id}"] --> B{"Valid Authentication?"}
    B -->|No| U["401 Unauthorized"]
    B -->|Yes| C{"Has SCOPE_docs:read?"}
    C -->|No| F["403 Forbidden"]
    C -->|Yes| D{"Trusted, valid sub and tenant_id?"}
    D -->|No| F
    D -->|Yes| E["Query ID + tenant_id + ownerSubject"]
    E -->|Not found| N["404 Not Found"]
    E -->|Record in scope| O["200 and permitted data"]
```

A role/scope only controls **functional capability**. A tenant- and owner-scoped query controls the **specific object**. Tests must verify both.

## 3. Tenant Identity Must Come from a Trusted Source

In this example, identity is read from the JWT authentication:

```java
String subject = jwt.getSubject();
Object tenantClaim = jwt.getClaim("tenant_id");
```

The `tenant_id` value is only trustworthy when:

1. The request passed through the Resource Server, verifying signature/token validity against issuer, audience, timestamps, and app rules.
2. The claim is issued or mapped by a trusted identity source and cannot be overridden by arbitrary caller input.
3. If the app permits **switching the active tenant**, switching checks real membership/roles—never trusting a browser-supplied tenant ID alone.
4. Mapping `sub` to an internal user respects the identity scope; many systems require the `(issuer, subject)` pair to avoid colliding users across issuers.

**Anti-pattern:**

```java
@GetMapping("/api/documents/{id}")
DocumentView read(@PathVariable Long id,
                  @RequestHeader("X-Tenant-Id") String tenantId) {
    // Wrong if X-Tenant-Id can be freely chosen by the client!
    return repository.findByIdAndTenantId(id, tenantId)
        .map(DocumentView::from)
        .orElseThrow();
}
```

The `X-Tenant-Id` header can be useful as a **tenant selection request**, not proof that the caller may access that tenant. When using a header, the server must cross-check the selection against the tenants the principal is truly granted, or derive the tenant from trusted authentication.

In `spring-security-test`, `jwt()` or `mockJwt()` helpers can set any `tenant_id` claim to build fixtures. Therefore mock tests **do not prove real token claims were properly issued and verified**. Add integration-level decoder/real-token tests.

## 4. Common Mistake: Looking Up by ID Before Checking Ownership

Code pattern that leads to IDOR:

```java
Document doc = repository.findById(id)
    .orElseThrow(() -> new ResponseStatusException(
        HttpStatus.NOT_FOUND));

return new DocumentView(doc.getId(), doc.getTitle());
```

Even if the endpoint has `.authenticated()` or `hasAuthority("SCOPE_docs:read")`, the code ignores tenant and owner.

An improvement that still carries risk:

```java
Document doc = repository.findById(id)
    .orElseThrow(() -> notFound());

if (!doc.getTenantId().equals(tenantFromJwt)
        || !doc.getOwnerSubject().equals(subjectFromJwt)) {
    throw notFound();
}

return new DocumentView(doc.getId(), doc.getTitle());
```

This can block unauthorized responses if checked carefully, yet it **loaded an out-of-scope record** into the application before evaluating permissions. Logging, caching, events, or misplaced mapping can still leak the data. For list/search/update/delete paths, post-query app-layer checks are even easier to miss.

**Prefer queries scoped to the user/tenant from the start.**

```java
Optional<Document> document =
    repository.findByIdAndTenantIdAndOwnerSubject(
        id, tenantId, subject);
```

Unless all three conditions match simultaneously, the repository never returns the record to the service. For systems with role hierarchies or complex policies, you may need dynamic predicates/specifications, database row-level security, or a dedicated policy layer. Regardless of technique, tests must prove **cross-tenant and cross-owner reads are denied**.

## 5. Servlet + JPA Example: Enforcing Permissions Inside the Query

This standalone sample uses Spring Boot 3, Java 17+, Spring MVC, Spring Security 6, and Spring Data JPA. H2 or Testcontainers can serve as the test database.

```kotlin
// build.gradle.kts — relevant dependencies
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")
    implementation("org.springframework.boot:spring-boot-starter-data-jpa")

    runtimeOnly("com.h2database:h2")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
```

### 5.1. Entity and Repository

```java
@Entity
@Table(name = "documents")
class Document {

    @Id
    private Long id;

    @Column(nullable = false)
    private String tenantId;

    @Column(nullable = false)
    private String ownerSubject;

    @Column(nullable = false)
    private String title;

    protected Document() {}

    Document(Long id, String tenantId,
             String ownerSubject, String title) {
        this.id = id;
        this.tenantId = tenantId;
        this.ownerSubject = ownerSubject;
        this.title = title;
    }

    Long getId() { return id; }
    String getTenantId() { return tenantId; }
    String getOwnerSubject() { return ownerSubject; }
    String getTitle() { return title; }
}
```

```java
interface DocumentRepository extends JpaRepository<Document, Long> {

    Optional<Document> findByIdAndTenantIdAndOwnerSubject(
        Long id,
        String tenantId,
        String ownerSubject
    );
}
```

Spring Data JPA derives the query from the method name. On a real schema, add indexes matching query patterns (`tenant_id`, `owner_subject`, `id`) and evaluate unique/primary keys for your tenant model. **Never** assume `id` is globally unique if production data uses a composite key `(tenant_id, id)`.

### 5.2. Service Verifying Claims and Returning Only In-Scope Documents

```java
@Service
class DocumentAccessService {

    private final DocumentRepository repository;

    DocumentAccessService(DocumentRepository repository) {
        this.repository = repository;
    }

    Optional<DocumentView> findVisible(Long id, Jwt jwt) {
        String subject = jwt.getSubject();
        Object tenantClaim = jwt.getClaim("tenant_id");

        if (subject == null || subject.isBlank()
                || !(tenantClaim instanceof String tenantId)
                || tenantId.isBlank()) {
            throw new AccessDeniedException(
                "Identity lacks required access attributes");
        }

        return repository
            .findByIdAndTenantIdAndOwnerSubject(
                id, tenantId, subject)
            .map(doc ->
                new DocumentView(doc.getId(), doc.getTitle()));
    }
}

record DocumentView(Long id, String title) {}
```

The rule here intentionally **fails closed**:

- Missing, blank, or non-`String` `tenant_id` → no data access.
- Missing or blank `sub` → no data access.
- Query strictly by `id`, `tenantId`, and `ownerSubject` together.
- DTO returns only permitted fields; never expose full entities with tenant/owner or unneeded sensitive fields.

`AccessDeniedException` is translated to 403 by Spring Security exception handling in the filter chain. If the project uses a custom `@ControllerAdvice` or custom exception mapping, tests must reflect the real contract.

### 5.3. Controller and SecurityFilterChain

```java
@RestController
@RequestMapping("/api/documents")
class DocumentController {

    private final DocumentAccessService access;

    DocumentController(DocumentAccessService access) {
        this.access = access;
    }

    @GetMapping("/{id}")
    ResponseEntity<DocumentView> get(
            @PathVariable Long id,
            @AuthenticationPrincipal Jwt jwt) {

        return access.findVisible(id, jwt)
            .map(ResponseEntity::ok)
            .orElseGet(() -> ResponseEntity.notFound().build());
    }
}
```

```java
@Configuration
@EnableWebSecurity
class DocumentSecurityConfig {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http)
            throws Exception {

        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(
                    HttpMethod.GET, "/api/documents/**")
                    .hasAuthority("SCOPE_docs:read")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.jwt(Customizer.withDefaults()))
            .sessionManagement(session ->
                session.sessionCreationPolicy(
                    SessionCreationPolicy.STATELESS))
            .csrf(AbstractHttpConfigurer::disable)
            .build();
    }
}
```

Typical packages/imports: `jakarta.persistence.*`, `org.springframework.data.jpa.repository.JpaRepository`, `org.springframework.security.oauth2.jwt.Jwt`, `org.springframework.security.access.AccessDeniedException`, `org.springframework.security.core.annotation.AuthenticationPrincipal`, `org.springframework.security.config.annotation.web.builders.HttpSecurity`, `org.springframework.security.web.SecurityFilterChain`, `org.springframework.security.config.http.SessionCreationPolicy`, `org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer`, `org.springframework.http.HttpMethod/ResponseEntity`, Spring MVC annotations, and `java.util.Optional`.

The illustration disables CSRF for a **stateless Bearer-token-only API**; apps using sessions/cookies or browsers must evaluate CSRF separately rather than copying blindly.

**Crucial point:** `SCOPE_docs:read` only addresses *functional permission to read documents*, whereas `findByIdAndTenantIdAndOwnerSubject` enforces *which specific record may be read*. Passing a scope test never substitutes for testing tenant/owner boundaries.

## 6. Building Data Fixtures That Distinguish Every Case

A good test suite does not only have "Alice owns a record". It **places distinct IDs across two owners and two tenants**, and reuses the same subject across two tenants to catch queries missing predicates.

### 6.1. Seeding Four Documents Before Each Test

```java
@Autowired
DocumentRepository repository;

@BeforeEach
void seedDocuments() {
    repository.deleteAll();

    repository.saveAll(List.of(
        new Document(101L, "alpha", "alice",
            "alpha-alice-plan"),
        new Document(102L, "alpha", "bob",
            "alpha-bob-budget"),
        new Document(201L, "beta", "alice",
            "beta-alice-contract"),
        new Document(202L, "beta", "carol",
            "beta-carol-notes")
    ));
}
```

This example uses an isolated H2 test database with fixtures seeded before each test. For parallel tests, avoid calling `deleteAll()` on a shared database because one test could wipe another test's data. Use separate test schemas/databases, per-class Testcontainers, appropriate transaction isolation, or non-conflicting seed/cleanup flows. Never use production data as fixtures.

### 6.2. Creating a JWT RequestPostProcessor per Identity

```java
private static RequestPostProcessor reader(
        String subject, String tenant) {
    return jwt()
        .jwt(token -> token
            .subject(subject)
            .claim("tenant_id", tenant))
        .authorities(
            new SimpleGrantedAuthority("SCOPE_docs:read"));
}
```

`jwt()` from `SecurityMockMvcRequestPostProcessors` attaches a mock JWT authentication to the mock Servlet request, letting tests focus on authorization. It **does not call `JwtDecoder`** and does not verify signatures, `iss`, `aud`, `exp`, or the authenticity of `tenant_id`.

Because `DocumentSecurityConfig` enables Resource Server JWT, the test context still needs a `JwtDecoder` bean or valid decoder/JWK set configuration to initialize the filter chain. You can provide a test-only decoder that rejects real tokens:

```java
@TestConfiguration
class DenyAllTestJwtDecoder {

    @Bean
    JwtDecoder jwtDecoder() {
        return token -> {
            throw new BadJwtException(
                "Signed JWT validation is tested separately");
        };
    }
}
```

When writing `@SpringBootTest` below, import this configuration in the test context (e.g., `@Import(DenyAllTestJwtDecoder.class)`). Tests using `with(jwt())` still construct mock authentication bypassing the decoder, whereas real bearer tokens will be rejected by this test decoder. **Never include this bean in production configuration.**

## 7. MockMvc: Verifying Access for Each Owner and Tenant

The following example assumes the context loads `DocumentSecurityConfig`, the JPA repository, service, controller, and test decoder, with an isolated test database.

```java
@SpringBootTest
@AutoConfigureMockMvc
@Import(DenyAllTestJwtDecoder.class)
class DocumentIsolationMvcTest {

    @Autowired
    MockMvc mvc;

    @Autowired
    DocumentRepository repository;

    @BeforeEach
    void seedDocuments() {
        repository.deleteAll();
        repository.saveAll(List.of(
            new Document(101L, "alpha", "alice",
                "alpha-alice-plan"),
            new Document(102L, "alpha", "bob",
                "alpha-bob-budget"),
            new Document(201L, "beta", "alice",
                "beta-alice-contract"),
            new Document(202L, "beta", "carol",
                "beta-carol-notes")
        ));
    }

    private static RequestPostProcessor reader(
            String subject, String tenant) {
        return jwt()
            .jwt(token -> token
                .subject(subject)
                .claim("tenant_id", tenant))
            .authorities(new SimpleGrantedAuthority(
                "SCOPE_docs:read"));
    }

    @Test
    void ownerWithinTenantCanReadOwnDocument()
            throws Exception {
        mvc.perform(get("/api/documents/101")
                .with(reader("alice", "alpha")))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.id").value(101))
            .andExpect(jsonPath("$.title")
                .value("alpha-alice-plan"));
    }

    @Test
    void otherOwnerInSameTenantCannotReadDocument()
            throws Exception {
        mvc.perform(get("/api/documents/102")
                .with(reader("alice", "alpha")))
            .andExpect(status().isNotFound());
    }

    @Test
    void sameSubjectFromAnotherTenantCannotReadDocument()
            throws Exception {
        mvc.perform(get("/api/documents/201")
                .with(reader("alice", "alpha")))
            .andExpect(status().isNotFound());
    }

    @Test
    void aliceInBetaCanReadOnlyHerBetaDocument()
            throws Exception {
        mvc.perform(get("/api/documents/201")
                .with(reader("alice", "beta")))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.title")
                .value("beta-alice-contract"));

        mvc.perform(get("/api/documents/101")
                .with(reader("alice", "beta")))
            .andExpect(status().isNotFound());
    }

    @Test
    void bobCanReadHisOwnDocumentButNotAlices()
            throws Exception {
        mvc.perform(get("/api/documents/102")
                .with(reader("bob", "alpha")))
            .andExpect(status().isOk());

        mvc.perform(get("/api/documents/101")
                .with(reader("bob", "alpha")))
            .andExpect(status().isNotFound());
    }

    @Test
    void nonexistentAndOutOfScopeUseSameStatus()
            throws Exception {
        mvc.perform(get("/api/documents/999")
                .with(reader("alice", "alpha")))
            .andExpect(status().isNotFound());

        mvc.perform(get("/api/documents/102")
                .with(reader("alice", "alpha")))
            .andExpect(status().isNotFound());
    }

    @Test
    void anonymousIsUnauthorized() throws Exception {
        mvc.perform(get("/api/documents/101"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void authenticatedWithoutReadScopeIsForbidden()
            throws Exception {
        mvc.perform(get("/api/documents/101")
                .with(jwt()
                    .jwt(token -> token
                        .subject("alice")
                        .claim("tenant_id", "alpha"))
                    .authorities(
                        new SimpleGrantedAuthority(
                            "SCOPE_profile"))))
            .andExpect(status().isForbidden());
    }

    @Test
    void missingTenantClaimIsForbidden()
            throws Exception {
        mvc.perform(get("/api/documents/101")
                .with(jwt()
                    .jwt(token -> token.subject("alice"))
                    .authorities(
                        new SimpleGrantedAuthority(
                            "SCOPE_docs:read"))))
            .andExpect(status().isForbidden());
    }
}
```

Static imports in the Servlet test: `SecurityMockMvcRequestPostProcessors.jwt`, `MockMvcRequestBuilders.get`, `MockMvcResultMatchers.status/jsonPath`. Other types: `RequestPostProcessor`, `SimpleGrantedAuthority`, `MockMvc`, `@BeforeEach`, `@Test`, `@Import`, `@SpringBootTest`, and `@AutoConfigureMockMvc`. On Spring Boot 3, use `jakarta.servlet` for Servlet APIs.

### 7.1. Two Particularly Valuable Tests

**Alice alpha reading Bob alpha's document:** tests the owner policy; checking tenant alone is not enough.

**Alice alpha reading Alice beta's document:** tests the tenant policy; checking subject alone is not enough.

Dropping either one lets a buggy implementation pass the remaining tests. Seeding Alice in both `alpha` and `beta` is an essential fixture technique to catch queries filtering only on `ownerSubject`.

### 7.2. Why Return 404 for Both "Missing" and "Not Permitted"?

Per our illustrative contract, Alice should not learn whether document `102` exists. The test checks that both ID `102` and `999` return 404. If the system returned 403 for `102` and 404 for `999`, a caller could infer document `102` exists despite lacking read permission.

A 404 policy only **reduces existence disclosure**, without guaranteeing all side channels are eliminated. Check response bodies, headers, timing, and caches as well. For APIs whose public contract explicitly returns 403 for forbidden resources, that choice can be accepted after risk assessment, provided tests document the policy clearly.

### 7.3. Verifying Filters and Verifying Data Are Two Separate Tasks

- `authenticatedWithoutReadScopeIsForbidden` primarily tests the **`SecurityFilterChain`** layer.
- Cross-owner/cross-tenant access tests verify the **service/repository** layer.
- The anonymous 401 test verifies the authentication entry point.
- Checking the valid record's title confirms the service read the **right data**, not just returned an empty 200.

`@WithMockUser(username = "alice")` is useful when policies only read `Authentication.getName()` and simple roles. However, `@WithMockUser` **does not construct a JWT containing `tenant_id`**. When the controller takes `@AuthenticationPrincipal Jwt` as in this example, `@WithMockUser` cannot replace `jwt()`. Pick the helper matching the **exact principal type** the app actually reads.

## 8. Beyond GET: PUT/PATCH/DELETE Must Also Verify Data Integrity

IDOR/BOLA frequently happens on write operations, not just reads. An API might return `403` or `404` while having already modified data **before checking permissions**. Thus a good test must verify **the database was not modified**.

### 8.1. Anti-Pattern: "Write First, Check Later"

```java
// Wrong: modifies the record first and checks permissions afterward.
Document doc = repository.findById(id).orElseThrow();
doc.setTitle(requestedTitle);
repository.save(doc);

if (!doc.getTenantId().equals(tenant)
        || !doc.getOwnerSubject().equals(subject)) {
    throw new AccessDeniedException("Forbidden");
}
```

Even if the exception triggers rollback inside a specific transaction, this pattern opens the door to side effects before authorization: publishing events, sending messages, inaccurate audits, outbound HTTP calls, or code running outside the transaction. Never rely on implicit rollback to justify checking permissions after writing.

### 8.2. Enforce Permissions Inside the Write Statement Itself

A tight control uses a scoped conditional update:

```java
interface DocumentRepository extends JpaRepository<Document, Long> {

    Optional<Document> findByIdAndTenantIdAndOwnerSubject(
        Long id, String tenantId, String ownerSubject);

    @Modifying
    @Query("""
        update Document d
           set d.title = :title
         where d.id = :id
           and d.tenantId = :tenantId
           and d.ownerSubject = :ownerSubject
        """)
    int renameIfOwned(
        @Param("id") Long id,
        @Param("tenantId") String tenantId,
        @Param("ownerSubject") String subject,
        @Param("title") String newTitle
    );
}
```

```java
@Transactional
void renameDocument(Long id, String newTitle,
                    String tenantId, String subject) {
    int updated = repository.renameIfOwned(
        id, tenantId, subject, newTitle);

    if (updated == 0) {
        throw new ResponseStatusException(
            HttpStatus.NOT_FOUND);
    }
}
```

The `updated == 0` branch unifies "record missing" and "out of scope" under the 404 policy. A single update statement containing tenant/owner predicates also reduces **check-then-act race** risks between reading permissions and writing.

Do the same for deletes: delete by key **plus tenant and owner**, then inspect affected rows. If the system supports document sharing, permission groups, tenant admins, or ownership transfers, the predicates must reflect those role policies rather than hardcoding owner-only everywhere.

### 8.3. Assert Both the Response and Post-Request State

Suppose the app exposes `PATCH /api/documents/102`. The test must read the record back from the repository **after** the request to confirm Bob's data did not change:

```java
@Test
void aliceCannotRenameBobsDocument() throws Exception {
    mvc.perform(patch("/api/documents/102")
            .with(reader("alice", "alpha"))
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"title\":\"hijacked\"}"))
        .andExpect(status().isNotFound());

    Document bob = repository.findById(102L)
        .orElseThrow();

    assertThat(bob.getTitle())
        .isEqualTo("alpha-bob-budget");
}
```

This is an **additional test once the PATCH endpoint is implemented**; the current config only illustrates GET, so add the `PATCH` matcher, controller/service, and JSON request handling matching policy before running. For stateless JWT Bearer APIs, CSRF may be disabled per an explicit security decision; if using cookies/sessions, tests must handle CSRF too.

Data-impact tests are equally needed for **DELETE** (record still exists) and **POST resource creation** (must not allow creating a record for another tenant by passing `tenantId` in the body).

## 9. Testing Lists, Searches, and Bulk Operations

Protecting a detail endpoint is insufficient if other paths still return cross-tenant data:

- `GET /api/documents` listing records.
- `GET /api/documents/search?q=...` keyword search.
- `GET /api/documents/export` CSV/Excel export.
- `GET /api/documents/{id}/attachments` accessing attachments.
- `POST /api/documents/batch` fetching or updating multiple IDs.
- GraphQL or WebSocket endpoints for the same resource type.
- Caches/read-models, audit trails, and event-driven projections.

### 9.1. Lists Must Filter Before Pagination

Conceptually sound example:

```java
Page<Document> findByTenantIdAndOwnerSubject(
    String tenantId,
    String ownerSubject,
    Pageable pageable
);
```

If code calls `findAll(pageable)` and filters in Java afterward, pages may omit valid records, total counts will be wrong, or pagination metadata will leak information. In multi-tenancy, the **count query** must apply the same permission predicates.

### 9.2. Batch Endpoints Must Filter Every Individual ID

A request might supply `[101, 102, 201]`. For Alice alpha, the result must include only document `101`, or reject the entire request if the API contract mandates atomic authorization. Tests must confirm **neither record `102` nor `201`** appears in the body, metadata, logs, events, or downloads.

Do not check only HTTP 200 for batch calls. Assert the exact set of returned IDs and the policy when the user includes an out-of-scope ID.

### 9.3. Cache Keys Must Carry Full Context

If a cache uses only `documentId` as the key while responses depend on the caller's tenant and permissions, cache-driven cross-tenant leakage can occur. Cache design must account for `tenantId`, subject/permissions, or proper cache partitioning. Tests alternating Alice → Bob → Alice on the same ID/path can catch cache-key bugs serving stale data.

## 10. Reactive: Applying the Same Policy with WebTestClient

In Spring WebFlux, HTTP security uses `SecurityWebFilterChain`, and repositories can return `Mono`/`Flux`. **Tenant and owner rules stay identical** when moving to Reactive; only pipeline declarations and the test client change.

### 10.1. Illustrative Reactive Repository and Service

If the app uses Spring Data R2DBC, the repository method can return `Mono<DocumentRow>`:

```java
interface ReactiveDocumentRepository
        extends ReactiveCrudRepository<DocumentRow, Long> {

    Mono<DocumentRow> findByIdAndTenantIdAndOwnerSubject(
        Long id, String tenantId, String ownerSubject);
}
```

Here `DocumentRow` represents a row mapped to the documents table in R2DBC with `getId()`/`getTitle()` getters; define `@Table`, `@Id`, and fields matching your driver. This is separate from the JPA entity in section 5.

```java
@Service
class ReactiveDocumentAccessService {

    private final ReactiveDocumentRepository repository;

    ReactiveDocumentAccessService(
            ReactiveDocumentRepository repository) {
        this.repository = repository;
    }

    Mono<DocumentView> findVisible(Long id, Jwt jwt) {
        String subject = jwt.getSubject();
        Object tenantClaim = jwt.getClaim("tenant_id");

        if (subject == null || subject.isBlank()
                || !(tenantClaim instanceof String tenantId)
                || tenantId.isBlank()) {
            return Mono.error(new AccessDeniedException(
                "Identity lacks required access attributes"));
        }

        return repository
            .findByIdAndTenantIdAndOwnerSubject(
                id, tenantId, subject)
            .map(doc ->
                new DocumentView(doc.getId(), doc.getTitle()));
    }
}
```

```java
@RestController
@RequestMapping("/api/documents")
class ReactiveDocumentController {

    private final ReactiveDocumentAccessService access;

    ReactiveDocumentController(
            ReactiveDocumentAccessService access) {
        this.access = access;
    }

    @GetMapping("/{id}")
    Mono<ResponseEntity<DocumentView>> get(
            @PathVariable Long id,
            @AuthenticationPrincipal Jwt jwt) {
        return access.findVisible(id, jwt)
            .map(ResponseEntity::ok)
            .defaultIfEmpty(ResponseEntity.notFound().build());
    }
}
```

The key point is **scoping the query at the repository**. Never call `findById(id)` and `filter(...)` after transforming the entity to a DTO or triggering side effects.

### 10.2. Illustrative `SecurityWebFilterChain`

```java
@Configuration
@EnableWebFluxSecurity
class ReactiveDocumentSecurityConfig {

    @Bean
    SecurityWebFilterChain apiSecurity(
            ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers(
                    HttpMethod.GET, "/api/documents/**")
                    .hasAuthority("SCOPE_docs:read")
                .anyExchange().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.jwt(Customizer.withDefaults()))
            .httpBasic(
                ServerHttpSecurity.HttpBasicSpec::disable)
            .formLogin(
                ServerHttpSecurity.FormLoginSpec::disable)
            .csrf(ServerHttpSecurity.CsrfSpec::disable)
            .build();
    }
}
```

In tests using `mockJwt()`, the application context must still supply a `ReactiveJwtDecoder` or matching JWKS config so Spring can initialize the security filter chain. You can provide a test bean rejecting real bearer tokens, just like in Servlet:

```java
@TestConfiguration
class DenyAllReactiveTestJwtDecoder {

    @Bean
    ReactiveJwtDecoder reactiveJwtDecoder() {
        return token -> Mono.error(new BadJwtException(
            "Signed token validation is tested separately"));
    }
}
```

Never use test-only decoder beans in production. To test Bearer headers and real JWT verification, write a separate integration test with a decoder trusting test signing keys.

### 10.3. WebTestClient with Distinct Identities per Request

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.MOCK
)
@AutoConfigureWebTestClient
@Import(DenyAllReactiveTestJwtDecoder.class)
class ReactiveDocumentIsolationTest {

    @Autowired
    WebTestClient client;

    // R2DBC fixtures must contain the same data:
    // 101: alpha/alice; 102: alpha/bob;
    // 201: beta/alice; 202: beta/carol.

    @Test
    void alphaAliceReadsHerDocument() {
        client.mutateWith(mockJwt()
                .jwt(jwt -> jwt
                    .subject("alice")
                    .claim("tenant_id", "alpha"))
                .authorities(
                    new SimpleGrantedAuthority(
                        "SCOPE_docs:read")))
            .get()
            .uri("/api/documents/101")
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .jsonPath("$.title")
            .isEqualTo("alpha-alice-plan");
    }

    @Test
    void alphaAliceCannotReadOtherTenantSameSubject() {
        client.mutateWith(mockJwt()
                .jwt(jwt -> jwt
                    .subject("alice")
                    .claim("tenant_id", "alpha"))
                .authorities(
                    new SimpleGrantedAuthority(
                        "SCOPE_docs:read")))
            .get()
            .uri("/api/documents/201")
            .exchange()
            .expectStatus().isNotFound();
    }

    @Test
    void alphaAliceCannotReadBobsDocument() {
        client.mutateWith(mockJwt()
                .jwt(jwt -> jwt
                    .subject("alice")
                    .claim("tenant_id", "alpha"))
                .authorities(
                    new SimpleGrantedAuthority(
                        "SCOPE_docs:read")))
            .get()
            .uri("/api/documents/102")
            .exchange()
            .expectStatus().isNotFound();
    }

    @Test
    void authenticatedWithoutScopeIsForbidden() {
        client.mutateWith(mockJwt()
                .jwt(jwt -> jwt
                    .subject("alice")
                    .claim("tenant_id", "alpha"))
                .authorities(
                    new SimpleGrantedAuthority("SCOPE_profile")))
            .get()
            .uri("/api/documents/101")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void anonymousIsUnauthorized() {
        client.get()
            .uri("/api/documents/101")
            .exchange()
            .expectStatus().isUnauthorized();
    }
}
```

Related types/functions: `WebTestClient`, `@SpringBootTest`, `@AutoConfigureWebTestClient`, `@Import`, `ReactiveJwtDecoder`, `Mono`; static import `SecurityMockServerConfigurers.mockJwt`.

The test **assumes the R2DBC database is already seeded** with the same four documents. Add explicit fixture seeding (migrations/test SQL or `@BeforeEach` using the reactive repository) when integrating into a project. If writing setup via `repository.deleteAll().thenMany(repository.saveAll(...)).then().block()`, call `block()` only on the **test setup thread**, never inside WebFlux handlers or event-loop threads.

When building the client directly from the application context instead of Boot autoconfiguration, call `apply(springSecurity())`:

```java
WebTestClient client = WebTestClient
    .bindToApplicationContext(applicationContext)
    .apply(springSecurity())
    .build();
```

`mockJwt()` attaches authentication only to a **mock WebFlux exchange**. When running `@SpringBootTest(webEnvironment = RANDOM_PORT)` over real HTTP, JVM-side mock authentication does not cross TCP; send a real signed bearer token and configure the matching `ReactiveJwtDecoder`.

## 11. Login Sessions and SecurityContext Do Not Automatically Enforce Tenant Isolation

`spring-security-test` offers several ways to construct authentication. Choose the helper matching the principal your app actually reads:

| Scenario | Servlet | Reactive | Limitation |
|---|---|---|---|
| Simple user/role | `@WithMockUser`, `with(user(...))` | `mockUser()` | Does not provide JWT tenant claims automatically |
| JWT resource server | `with(jwt())` | `mockJwt()` | Bypasses real JWT decoder, signature, issuer/audience |
| OAuth2 Login | `with(oauth2Login())` | `mockOAuth2Login()` | Does not run authorization-code flow |
| OIDC Login | `with(oidcLogin())` | `mockOidcLogin()` | Does not verify ID Token/UserInfo over the network |
| Custom Authentication | `with(authentication(...))` / `securityContext(...)` | `mockAuthentication(...)` | Must manually construct consistent principal/authorities |
| Real bearer JWT | `Authorization: Bearer ...` + `JwtDecoder` | Bearer header + `ReactiveJwtDecoder` | Verifies decoder/token when fully configured |

Cases to include in your test strategy:

1. **Fast object authorization tests** with mock JWT/OIDC/OAuth2: verify tenant/owner filters and app permissions.
2. **Real token and identity mapping tests:** valid issuer/audience, missing/wrong-type tenant, subject, signature, scope mapping; invalid tokens must be rejected before reaching the service.
3. **Real database tests:** do queries preserve tenant/owner predicates across list, update, delete, joins, and counts?
4. **Other-user data tests:** no code path may expose out-of-scope documents, metadata, or side effects.

With OIDC login, `sub` from an ID Token and user attributes may not correspond directly to a resource server `Jwt`. Applications must establish an explicit identity/tenant mapping policy; never arbitrarily use `getEmail()` as an owner key since email can change and is not guaranteed unique.

## 12. Test Isolation: Prevent Tests from Passing Due to Stale Data or Run Order

A BOLA test can return 404 **because the document is absent from the database**, rather than because tenant/owner access was properly blocked. To avoid false positives:

- Seed Bob's and `beta`'s documents at known IDs **before the test**.
- Confirm the fixture exists (via repository or test-only query) when testing 404 for out-of-scope documents.
- Include positive controls: Bob `alpha` can read ID `102`; Alice `beta` can read `201`.
- Never place all tests under a single admin `@WithMockUser` when anonymous or ordinary users must be tested.
- Never arbitrarily share test data across classes running in parallel.
- Tests for writes/deletes must assert repository state, not just HTTP status.

### 12.1. Why Are Positive Controls Mandatory?

Look at this test:

```java
mvc.perform(get("/api/documents/102")
        .with(reader("alice", "alpha")))
    .andExpect(status().isNotFound());
```

If document `102` was never seeded, this test still passes even if the service skips every owner check. Add:

```java
assertThat(repository.findById(102L)).isPresent();

mvc.perform(get("/api/documents/102")
        .with(reader("bob", "alpha")))
    .andExpect(status().isOk());

mvc.perform(get("/api/documents/102")
        .with(reader("alice", "alpha")))
    .andExpect(status().isNotFound());
```

Now the test proves **the document exists and its owner can access it, while anyone outside that scope cannot**.

### 12.2. Choosing the Right Data Isolation Mechanism

| Mechanism | Advantages | Limitations to Watch |
|---|---|---|
| Dedicated H2 in-memory DB for tests | Fast, simple seeding | Dialect and isolation may differ from production DB |
| Testcontainers with production-like DB | Catches query, schema, and RLS bugs accurately | Slower startup; must coordinate parallel fixtures |
| `@Transactional` on tests | Rolls back seeded data within the same transaction | With live servers/other threads, test transactions may not wrap requests |
| `@Sql` seed/cleanup | Explicit data separated from app logic | Must manage ordering, schema, and transactional mode |
| Independent dataset per test/tenant | Minimizes cross-test interference | Must clean up data and manage IDs/unique keys |

With `@SpringBootTest(webEnvironment = RANDOM_PORT)`, the HTTP server handles requests on different threads/transactions from the test. Never assume `@Transactional` on a test method rolls back server-committed changes. In real write tests, verify DB state and clean up via an independent mechanism.

### 12.3. Alternating User/Tenant Order Checks

A strong regression test can issue requests in alternating order: Alice `alpha` → Bob `alpha` → Alice `beta` → Alice `alpha`. This easily catches cache keys missing tenant, `SecurityContext` leaking across thread pools, or shared mutable fixtures. Even so, keep **each test independent** so outcomes never rely on the test runner's execution order.

## 13. Risks Beyond the JSON Response

### 13.1. Information Disclosure via Status, Size, or Timing

Returning 404 for out-of-scope documents closes one enumeration channel, yet responses can still leak information if:

- Error JSON includes the document title or owner.
- `ETag`, `Last-Modified`, or `Content-Length` headers differ for forbidden records.
- APIs return total counts, next IDs, autocomplete suggestions, or pagination offsets.
- Caches alter behavior depending on whether a restricted document exists.
- Processing time differs systematically between "does not exist" and "not permitted".

Do not turn unit tests into brittle timing side-channel measurements; assess risks deliberately and pair with appropriate security testing/analysis.

### 13.2. Mass Assignment When Clients Send Owner/Tenant in the Body

A payload may intentionally specify another owner or tenant:

```json
{
  "title": "New document",
  "tenantId": "beta",
  "ownerSubject": "carol"
}
```

When an API creates documents for regular users, the server must **assign tenant/owner from the authorized identity source**, never copying those two fields directly from the payload without authorization checks. For admin actions or ownership transfers, define explicit endpoints/policies and test negative cases.

### 13.3. Database Row-Level Security and Service Accounts

When using PostgreSQL Row-Level Security (RLS), test with the **database role and session settings matching production**. Tests running as superuser or a `BYPASSRLS` role bypass the policy. RLS is a defense-in-depth layer; it does not replace testing security filters, services, and queries.

For admins permitted to view multiple users within a single tenant, never drop all filters simply because `ROLE_ADMIN` is present. Clearly separate `TENANT_ADMIN` (scoped to the active tenant) from `GLOBAL_SUPPORT` (tightly controlled special access), and test both boundaries.

## 14. Common Bugs and Troubleshooting Guide

| Symptom | Likely Cause | Fix / Test |
|---|---|---|
| Alice can read Bob's document | Checked only `authenticated()` or tenant, forgot owner | Add `ownerSubject` to query and tests |
| Alice `alpha` can read Alice `beta`'s document | Query checked only subject | Add `tenantId` to every read/write path |
| 404 test passes despite buggy code | Document ID missing from fixture | Add positive control confirming owner can read |
| JWT present yet returns 403 | Missing `SCOPE_docs:read` or tenant claim | Separate scope tests from identity claim tests |
| Anonymous returns 302 instead of 401 | Form/OAuth2 entry point enabled | Test against the real security chain |
| `@WithMockUser` test has no tenant | Principal is not a `Jwt`, lacks claims | Use `jwt()`/`mockJwt()` or the matching identity fixture |
| Mock JWT passes yet production token is rejected | Mock skips decoder/signature/audience | Test signed test tokens via `JwtDecoder` |
| GET is safe yet PATCH modifies another record | Update lacked tenant/owner predicates or checked too late | Conditional update + assert DB unchanged |
| List page is empty yet total count leaks | Filtered after pagination | Filter inside both data and count queries |
| API returns 404 yet logs/events hold restricted data | Side effects occurred before authorization check | Move authorization before side effects |
| Tenant arbitrarily read from `X-Tenant-Id` | Trusted input without verifying membership | Validate tenant claim or trusted membership store |
| Cache keyed only by ID leaks data | Key omits tenant/permission context | Test alternating requests and fix cache key policy |
| `RANDOM_PORT` ignores `mockJwt` | Mock exchange authentication does not cross TCP | Send a real bearer token over HTTP |
| Tests fail intermittently | Shared DB/context fixtures under parallel runs | Isolate seeds/schemas and apply proper rollback/cleanup |

## 15. Comprehensive Practice Exercise

Based on the document table in section 2, implement and verify at least:

1. **Happy path:** Alice `alpha` with `SCOPE_docs:read` reads ID `101` → 200, body matches title.
2. **Same tenant, different owner:** Alice `alpha` reads ID `102` → 404; Bob `alpha` reads `102` → 200.
3. **Different tenant, same subject:** Alice `alpha` reads `201` → 404; Alice `beta` reads `201` → 200.
4. **Different tenant, different owner:** Bob `alpha` reads `202` → 404; Carol `beta` reads `202` → 200.
5. **Nonexistent:** Alice `alpha` reads `999` → 404; compare error contract with `102`/`201`.
6. **Missing authentication:** anonymous → 401 with Bearer entry point.
7. **Missing scope:** Alice `alpha` with `SCOPE_profile` but not `SCOPE_docs:read` → 403.
8. **Invalid or missing claims:** empty, numeric, or missing `tenant_id`; empty `sub` → denied.
9. **Unauthorized PATCH:** Alice `alpha` attempts to update ID `102` or `201` → denied, record unchanged.
10. **Unauthorized DELETE:** Alice `alpha` attempts to delete ID `102` or `201` → denied, record still exists.
11. **Spoofed tenant on creation:** payload requests tenant `beta` while principal belongs to `alpha` → denied or assigned tenant `alpha` per contract; never creates data in `beta` without authorization.
12. **Reactive:** repeat owner and tenant checks with `WebTestClient.mutateWith(mockJwt())`.
13. **Real tokens:** use a decoder and JWTs signed with test keys to test issuer, audience, `tenant_id`, and authority mapping—never production tokens.
14. **DB integration:** test on a production-like database covering list/pagination, counts, updates/deletes, joins, and caches.

### Checklist Before Marking PASS

- [ ] Bob's and tenant `beta`'s fixture records actually exist.
- [ ] Valid owners can read their own documents.
- [ ] Another user in the same tenant cannot read if policy is owner-only.
- [ ] Same subject in a different tenant remains isolated.
- [ ] Nonexistent and out-of-scope records follow the same chosen 404/403 policy.
- [ ] Missing scopes or identity claims result in denial, never falling back to a privileged default tenant.
- [ ] Zero out-of-scope updates/deletes, events, sensitive logs, or leaked metadata.
- [ ] Fixtures and `SecurityContext` have no test-order dependencies or shared mutable resources.
- [ ] Mock JWT test outcomes are never equated with real token verification.
- [ ] Every secondary API (list, search, export, attachments, batch) enforces the same tenant/owner policy.

**Completion criteria:** The test suite must prove **valid authentication and valid scope are still insufficient**; the application returns resources only when the caller satisfies **both tenant and object-level permissions**. Cross-user access, cross-tenant access, same-subject-in-another-tenant access, and unauthorized updates/deletes must all be blocked; tests must verify both **HTTP responses** and **data integrity**. With `MockMvc` and `WebTestClient`, clearly state the scope of mocked JWT/OAuth2/OIDC identities and add real decoder/database tests when proving end-to-end protection.
