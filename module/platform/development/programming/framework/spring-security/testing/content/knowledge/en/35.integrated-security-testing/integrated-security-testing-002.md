# Testing a Service with Resource-Owner @PreAuthorize

In a document management API, **being signed in** does not mean **being allowed to read or modify every document**. Alice owns `doc-a`; Bob owns `doc-b`. Both may hold `ROLE_USER`, yet Bob must be denied when reading `doc-a`. For updates, the owner must also hold `ROLE_EDITOR`. Failing to verify the relationship between principal and resource is commonly known as **Broken Object Level Authorization (BOLA)** or **Insecure Direct Object Reference (IDOR)**.

This is an **Integrated Practice** lesson in the **SPRING_SECURITY_TESTING** module. We will build a Servlet example using `@PreAuthorize` on a **Spring-managed service**, test it with JUnit, Mockito, `@WithMockUser`, and `MockMvc`, and then carry the design over to a Reactive application with `WebTestClient` and `StepVerifier`. The test suite must prove **allowed**, **unauthenticated**, **different owner**, **missing editor role**, and **authorized editor** scenarios. Fixtures such as `mockJwt()` and OAuth2/OIDC are also scoped properly: testing authorization given an identity, without claiming to verify the real authentication protocol.

## 1. Problem Statement and Completion Criteria

Assume the application has two records:

| Document ID | Owner | Initial Title |
| --- | --- | --- |
| `doc-a` | `alice` | `Plan A` |
| `doc-b` | `bob` | `Plan B` |

Business policy:

1. `GET /api/documents/{id}`: only an authenticated user **who is the owner** may read.
2. `PUT /api/documents/{id}`: only an authenticated user holding `ROLE_EDITOR` **and who is the owner** may rename the title.
3. Undeclared HTTP methods and endpoints: not automatically permitted.
4. `GET /api/health`: public.
5. The caller's User ID must come from the `Authentication` established by Spring Security, while the owner must be looked up from a **server-managed repository**. Never trust a client-supplied `owner` field or `X-User` header.

Acceptance matrix:

| Request | Principal | Authorities | Expected Result |
| --- | --- | --- | --- |
| GET doc-a | Alice | ROLE_USER | `200 OK` |
| GET doc-a | Bob | ROLE_USER | `403 Forbidden` |
| GET doc-a | Anonymous | None | `401 Unauthorized` in the sample Basic configuration |
| GET doc-b | Bob | ROLE_USER | `200 OK` |
| PUT doc-a | Alice | ROLE_USER, ROLE_EDITOR | `200 OK` |
| PUT doc-a | Alice | ROLE_USER | `403 Forbidden` |
| PUT doc-a | Bob | ROLE_EDITOR | `403 Forbidden` |
| PUT doc-b | Bob | ROLE_EDITOR | `200 OK` |

For PUT requests, a **valid CSRF token** must be sent because the sample Servlet configuration keeps CSRF enabled. Without a token, `403` may be returned by `CsrfFilter` **before** `@PreAuthorize` runs; a negative test would pass for the wrong reason.

~~~mermaid
flowchart TD
    A["GET/PUT /api/documents/{id}"] --> B["SecurityFilterChain"]
    B --> C{"Authenticated?"}
    C -->|No| U["401 with HTTP Basic"]
    C -->|Yes| D["DocumentController"]
    D --> E["Spring proxy of DocumentService"]
    E --> F{"@PreAuthorize"}
    F --> G["DocumentPolicy"]
    G --> H["Repository looks up owner by ID"]
    H --> I{"ownerId matches Authentication.getName()?"}
    I -->|No| X["AccessDeniedException -> HTTP 403"]
    I -->|Yes| R{"PUT has ROLE_EDITOR?"}
    R -->|No| X
    R -->|Yes or GET| J["Service executes, returns data"]
~~~

The diagram illustrates the authorization logic; filters also handle CSRF, exception translation, and the configured authentication entry point. For PUT with CSRF enabled, the request must pass CSRF before reaching the controller.

## 2. Choosing Security Boundaries: URLs Do Not Replace Services

A `SecurityFilterChain` can require `authenticated()` for all `/api/documents/**`. That rule only answers **who may enter the API area**; it does not know whether `doc-a` belongs to Alice or Bob without looking up data. `@PreAuthorize` on the service is valuable when the same service is invoked from an HTTP controller, another service, or an internal job.

| Protection Layer | Example | What Is Proven When Tested |
| --- | --- | --- |
| Servlet HTTP filter | `requestMatchers("/api/documents/**").authenticated()` | Anonymous requests do not enter the service |
| Method security | `@PreAuthorize("@documentPolicy.canRead(authentication, #p0)")` | Calls to the Spring bean are intercepted by policy |
| Domain policy | Compares repository-fetched owner with principal | Bob cannot read doc-a even when authenticated |
| Data write | Conditional update on owner/version | Does not overwrite the wrong record on concurrent ownership change |

Do not protect only at the controller and assume the service will always be called through that controller. Conversely, do not skip HTTP tests merely because the service has `@PreAuthorize`: an exposed public route, misordered filter chain, or misconfigured CSRF still creates risk.

In Spring Security Servlet, `@EnableMethodSecurity` activates modern method interceptors. For WebFlux applications, the equivalent configuration is `@EnableReactiveMethodSecurity` and policy expressions can rely on the Reactor SecurityContext; **do not use ThreadLocal-based lookups in a Reactive pipeline**.

## 3. Data Model and Repository: The Server Owns the Owner Field

To focus on security, the example uses a domain record and repository interface; tests can override the repository with Mockito:

~~~java
package example.documents;

import java.util.Optional;

public record Document(
        String id,
        String ownerId,
        String title) {}

public interface DocumentRepository {
    Optional<Document> findById(String documentId);
    Document save(Document document);
}
~~~

Sample documents:

~~~java
Document aliceDoc =
    new Document("doc-a", "alice", "Plan A");
Document bobDoc =
    new Document("doc-b", "bob", "Plan B");
~~~

In a real application, `DocumentRepository` may be backed by Spring Data JPA/JDBC, MongoDB, or another repository. **Never use objects in the HTTP body as the source of truth for owner**. The client supplies only the ID to locate the resource, while `ownerId` must come from server-controlled data.

To keep this sample self-contained, fast tests avoid a real database. An integration test of the policy should still ultimately prove that the actual query retrieves the right owner, applies tenant filters, and isolates persisted data.

## 4. DocumentPolicy: Combining Ownership and Authority

Create a dedicated Spring component to evaluate authorization. To prevent authorization flaws, the code must reject null authentication, anonymous tokens, invalid IDs, or missing repository records:

~~~java
package example.documents;

import java.util.Optional;
import org.springframework.security.authentication.AnonymousAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.stereotype.Component;

@Component("documentPolicy")
public class DocumentPolicy {
    private final DocumentRepository repository;

    public DocumentPolicy(DocumentRepository repository) {
        this.repository = repository;
    }

    public boolean canRead(Authentication auth, String documentId) {
        return isOwner(auth, documentId);
    }

    public boolean canRename(Authentication auth, String documentId) {
        return hasAuthority(auth, "ROLE_EDITOR")
            && isOwner(auth, documentId);
    }

    private boolean isOwner(Authentication auth, String documentId) {
        if (auth == null
                || !auth.isAuthenticated()
                || auth instanceof AnonymousAuthenticationToken
                || documentId == null
                || documentId.isBlank()) {
            return false;
        }

        return repository.findById(documentId)
            .map(document -> document.ownerId().equals(auth.getName()))
            .orElse(false);
    }

    private boolean hasAuthority(Authentication auth, String required) {
        if (auth == null) {
            return false;
        }
        return auth.getAuthorities().stream()
            .map(GrantedAuthority::getAuthority)
            .anyMatch(required::equals);
    }
}
~~~

Technical details:

- `Authentication.getName()` is the authenticated principal's name. In this example it matches `ownerId` in the database. In production, prefer a **stable, unforgeable, mapped internal user ID** rather than a mutable display name or email.
- `AnonymousAuthenticationToken` can report `isAuthenticated() == true`, so do not rely solely on `isAuthenticated()` when writing custom policies.
- `findById(...).orElse(false)` denies missing documents. For APIs that need to hide resource existence, returning `403` on wrong owner or missing resource can be an intentional choice. If the product requires `404`, design a consistent lookup/exception path; do not assume every application must use the same status code.
- `canRename` checks the authority **before** querying the repository. Alice with only USER is denied even though she owns the document. This does not waive ownership: a caller holding `ROLE_EDITOR` who is not the owner is still denied after the lookup.
- Spring Security's `hasRole("EDITOR")` checks `ROLE_EDITOR` by default; `hasAuthority("ROLE_EDITOR")` checks the exact string. A JWT with `scope=documents.write` usually maps to `SCOPE_documents.write` and **does not automatically become `ROLE_EDITOR`**.

For policies that check a tenant or organization, check both the immutable principal ID and the tenant ID from a trusted source. An ADMIN user in tenant B must not implicitly edit documents in tenant A.

## 5. DocumentService and @PreAuthorize

Place the annotation directly on the **business method**. Use `#p0` (first parameter) in SpEL so it does not depend on whether compiled bytecode retains parameter name metadata:

~~~java
package example.documents;

import org.springframework.http.HttpStatus;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

@Service
public class DocumentService {
    private final DocumentRepository repository;

    public DocumentService(DocumentRepository repository) {
        this.repository = repository;
    }

    @PreAuthorize("@documentPolicy.canRead(authentication, #p0)")
    public Document read(String id) {
        return repository.findById(id).orElseThrow(() ->
            new ResponseStatusException(
                HttpStatus.NOT_FOUND, "Document not found"));
    }

    @PreAuthorize("@documentPolicy.canRename(authentication, #p0)")
    public Document rename(String id, String newTitle) {
        Document current = repository.findById(id).orElseThrow(() ->
            new ResponseStatusException(
                HttpStatus.NOT_FOUND, "Document not found"));

        Document modified = new Document(
            current.id(), current.ownerId(), newTitle);
        return repository.save(modified);
    }
}
~~~

`@PreAuthorize` is not enforced by the Java compiler. It is applied via **Spring's method security interceptor/proxy**. Therefore:

1. `@EnableMethodSecurity` must be enabled.
2. Tests must inject the **Spring-managed `DocumentService` bean** rather than calling `new DocumentService(...)` if they intend to test the annotation.
3. Self-invocation such as `this.rename(...)` from another method inside the same class may **bypass the proxy**; design service boundaries appropriately.
4. A test calling `DocumentPolicy.canRead(...)` directly tests the policy logic, **but does not prove the service annotation is active**.

Before `read` or `rename` runs, Spring Security evaluates the expression. If the policy returns `false`, an `AccessDeniedException` is thrown; in an HTTP Servlet flow with `SecurityFilterChain`, the framework typically translates it to `403 Forbidden` for authenticated users.

**Race condition note:** `canRename` looks up the owner, and then `rename` reads the document again and saves. If ownership changes between those two points (time-of-check/time-of-use), this sample code alone does not prevent an unauthorized write. For sensitive data, use appropriate transactions and/or `UPDATE ... WHERE id = ? AND owner_id = ?`, optimistic locking, and tenant constraints. Unit tests do not prove database atomicity.

## 6. Configuring the Servlet Application with Method Security

The example below uses Spring Boot Servlet, HTTP Basic, and an in-memory user store to focus on authorization. The `{noop}secret` password is **for demos and tests only**; real systems require a proper password encoder, IdP, or real user store.

~~~java
package example.documents;

import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;
import org.springframework.security.web.SecurityFilterChain;

@SpringBootApplication
@EnableMethodSecurity
public class DocumentSecurityApplication {
    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/health").permitAll()
                .requestMatchers("/api/documents/**").authenticated()
                .anyRequest().denyAll())
            .httpBasic(Customizer.withDefaults())
            .formLogin(AbstractHttpConfigurer::disable)
            .build();
    }

    @Bean
    UserDetailsService users() {
        return new InMemoryUserDetailsManager(
            User.withUsername("alice")
                .password("{noop}secret")
                .roles("USER", "EDITOR")
                .build(),
            User.withUsername("bob")
                .password("{noop}secret")
                .roles("USER")
                .build());
    }
}
~~~

The controller only routes requests and delegates to the service:

~~~java
package example.documents;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

record RenameRequest(String title) {}

@RestController
@RequestMapping("/api")
public class DocumentController {
    private final DocumentService documents;

    public DocumentController(DocumentService documents) {
        this.documents = documents;
    }

    @GetMapping("/health")
    String health() {
        return "ok";
    }

    @GetMapping("/documents/{id}")
    Document read(@PathVariable String id) {
        return documents.read(id);
    }

    @PutMapping("/documents/{id}")
    Document rename(
            @PathVariable String id,
            @RequestBody RenameRequest body) {
        return documents.rename(id, body.title());
    }
}
~~~

Here the controller does not duplicate the owner policy. The HTTP filter blocks anonymous requests, `DocumentService` guards domain access, and the repository provides trusted ownership data. Production applications also need validation on `title`, consistent error representation, and length/path ID constraints.

### Example Dependencies

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
~~~

The test examples use `@MockitoBean`, a Spring Framework Test **6.2+** API (and corresponding Spring Boot versions, e.g., Boot 3.4+). On older Spring Boot versions, use `@MockBean` matching your runtime version; do not mix both mechanisms just to make test code compile.

In a real Java application, place public types in separate files such as `Document.java`, `DocumentRepository.java`, `DocumentPolicy.java`, `DocumentService.java`, `DocumentController.java`, and `DocumentSecurityApplication.java`; the snippets are presented sequentially for learning, not as a single Java file with multiple public classes. Example test layout:

~~~text
src/main/java/example/documents/
  Document.java
  DocumentRepository.java
  DocumentPolicy.java
  DocumentService.java
  DocumentController.java
  DocumentSecurityApplication.java

src/test/java/example/documents/
  DocumentPolicyUnitTest.java
  DocumentMethodSecurityTest.java
  DocumentHttpAuthorizationTest.java
~~~

## 7. Step One: Pure Unit Tests for DocumentPolicy

When testing only the ownership rule, **there is no need to start a Spring context**. Instantiate `DocumentPolicy` directly and mock the repository with Mockito. This test verifies the authorization algorithm, **not yet proving that `@PreAuthorize` is enforced by Spring**.

~~~java
package example.documents;

import java.util.Optional;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class DocumentPolicyUnitTest {
    @Mock
    DocumentRepository repository;

    DocumentPolicy policy;

    @BeforeEach
    void init() {
        policy = new DocumentPolicy(repository);
    }

    private Authentication auth(String name, String... authorities) {
        var granted = java.util.Arrays.stream(authorities)
            .map(SimpleGrantedAuthority::new)
            .toList();
        return UsernamePasswordAuthenticationToken.authenticated(
            name, "N/A", granted);
    }

    @Test
    void ownerMayReadTheirDocument() {
        when(repository.findById("doc-a"))
            .thenReturn(Optional.of(
                new Document("doc-a", "alice", "Plan A")));

        assertThat(policy.canRead(
            auth("alice", "ROLE_USER"), "doc-a")).isTrue();
    }

    @Test
    void anotherUserCannotReadTheDocument() {
        when(repository.findById("doc-a"))
            .thenReturn(Optional.of(
                new Document("doc-a", "alice", "Plan A")));

        assertThat(policy.canRead(
            auth("bob", "ROLE_USER"), "doc-a")).isFalse();
    }

    @Test
    void missingDocumentNeverGrantsAccess() {
        when(repository.findById("unknown"))
            .thenReturn(Optional.empty());

        assertThat(policy.canRead(
            auth("alice", "ROLE_USER"), "unknown")).isFalse();
    }

    @Test
    void nullAuthenticationIsNotAnOwner() {
        assertThat(policy.canRead(null, "doc-a")).isFalse();
        verifyNoInteractions(repository);
    }

    @Test
    void ownerWithoutEditorRoleCannotRename() {
        assertThat(policy.canRename(
            auth("alice", "ROLE_USER"), "doc-a")).isFalse();
        verifyNoInteractions(repository);
    }

    @Test
    void editorMustAlsoBeTheOwner() {
        when(repository.findById("doc-a"))
            .thenReturn(Optional.of(
                new Document("doc-a", "alice", "Plan A")));

        assertThat(policy.canRename(
            auth("bob", "ROLE_EDITOR"), "doc-a")).isFalse();
    }

    @Test
    void editorWhoOwnsDocumentCanRename() {
        when(repository.findById("doc-a"))
            .thenReturn(Optional.of(
                new Document("doc-a", "alice", "Plan A")));

        assertThat(policy.canRename(
            auth("alice", "ROLE_EDITOR"), "doc-a")).isTrue();
    }
}
~~~

Notice `auth(...)` creates a **fresh `Authentication` per call**, rather than sharing a static mutable principal across all tests. `verifyNoInteractions(repository)` in the missing-role case proves the policy short-circuits before querying data. These unit tests run fast and pinpoint policy bugs clearly, yet if `@PreAuthorize` were deleted from `DocumentService`, every unit test above would still pass.

## 8. Step Two: Testing the Interceptor on the Spring-Managed Service

This is the **core test**. Inject `DocumentService` from Spring and invoke the `@PreAuthorize`-annotated methods directly. `@WithMockUser` from Spring Security Test populates the `SecurityContext` per test; `@MockitoBean` replaces `DocumentRepository` with a stub providing isolated ownership data.

~~~java
package example.documents;

import java.util.Optional;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import static org.assertj.core.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

@SpringBootTest(classes = DocumentSecurityApplication.class)
class DocumentMethodSecurityTest {

    @Autowired
    DocumentService documents; // Spring bean, not new.

    @MockitoBean
    DocumentRepository repository;

    private final Document aliceDoc =
        new Document("doc-a", "alice", "Plan A");

    @Test
    @WithMockUser(username = "alice", roles = "USER")
    void ownerCanReadThroughSecuredService() {
        when(repository.findById("doc-a"))
            .thenReturn(Optional.of(aliceDoc));

        assertThat(documents.read("doc-a")).isEqualTo(aliceDoc);
        // Call 1: policy, Call 2: service fetches data to return.
        verify(repository, times(2)).findById("doc-a");
    }

    @Test
    @WithMockUser(username = "bob", roles = "USER")
    void otherUserIsDeniedBeforeServiceBodyRuns() {
        when(repository.findById("doc-a"))
            .thenReturn(Optional.of(aliceDoc));

        assertThatThrownBy(() -> documents.read("doc-a"))
            .isInstanceOf(AccessDeniedException.class);

        // Policy reads owner; service body must NOT run.
        verify(repository, times(1)).findById("doc-a");
        verify(repository, never()).save(any(Document.class));
    }

    @Test
    @WithMockUser(username = "alice", roles = "USER")
    void ownerWithoutEditorRoleCannotRename() {
        assertThatThrownBy(() ->
            documents.rename("doc-a", "New title"))
            .isInstanceOf(AccessDeniedException.class);

        verifyNoInteractions(repository);
    }

    @Test
    @WithMockUser(username = "bob", roles = "EDITOR")
    void editorWhoIsNotOwnerCannotRename() {
        when(repository.findById("doc-a"))
            .thenReturn(Optional.of(aliceDoc));

        assertThatThrownBy(() ->
            documents.rename("doc-a", "Unauthorized title"))
            .isInstanceOf(AccessDeniedException.class);

        verify(repository, times(1)).findById("doc-a");
        verify(repository, never()).save(any(Document.class));
    }

    @Test
    @WithMockUser(username = "alice", roles = {"USER", "EDITOR"})
    void ownerWithEditorRoleCanRename() {
        when(repository.findById("doc-a"))
            .thenReturn(Optional.of(aliceDoc));
        when(repository.save(any(Document.class)))
            .thenAnswer(call -> call.getArgument(0));

        Document result = documents.rename("doc-a", "Approved");

        assertThat(result.ownerId()).isEqualTo("alice");
        assertThat(result.title()).isEqualTo("Approved");
        verify(repository).save(argThat(doc ->
            doc.id().equals("doc-a")
                && doc.ownerId().equals("alice")
                && doc.title().equals("Approved")));
    }
}
~~~

### Why Is This a Test of @PreAuthorize Rather Than Just DocumentPolicy?

When `documents.read("doc-a")` is called, `documents` is a **bean wrapped by Spring Method Security's interceptor**, so `@documentPolicy.canRead(authentication, #p0)` is evaluated before the method body executes. For Bob, `AccessDeniedException` is thrown even though `DocumentService.read(...)` itself contains no `if(owner != currentUser)` check.

If you accidentally write:

~~~java
DocumentService raw = new DocumentService(repository);
raw.read("doc-a"); // Bypasses proxy: CANNOT test @PreAuthorize.
~~~

the call does not pass through the method-security interceptor. Even so, the `read` body still runs and queries the repository. That is an anti-pattern when testing annotations: manual instantiation fails to prove the method policy is enforced.

Another important point is that `@WithMockUser` **does not verify passwords**; it constructs an `Authentication` directly in the test. For method-level authorization, that is the appropriate isolation. To test HTTP authentication, add real Basic/Bearer request tests in the next section.

### Missing Document or Repository Error

In the sample policy, a nonexistent document causes `canRead(...)` to return `false`, resulting in `AccessDeniedException`. That is a **fail-closed** choice, though it may differ from an API contract that distinguishes `404` from `403`. When the repository throws an exception, the policy does not return `true`: execution aborts with the query error, and the HTTP status depends on the application's error handling rather than defaulting to `403`.

Additional tests should verify:

~~~java
@Test
@WithMockUser(username = "alice", roles = "USER")
void unknownIdIsNotAccessible() {
    when(repository.findById("does-not-exist"))
        .thenReturn(Optional.empty());

    assertThatThrownBy(() -> documents.read("does-not-exist"))
        .isInstanceOf(AccessDeniedException.class);
}
~~~

Place this method in `DocumentMethodSecurityTest`. Do not change `403` to `404` in a test before establishing the resource-existence disclosure policy.

## 9. Step Three: MockMvc Testing the Actual HTTP Path

A service with working method security still does not prove that anonymous HTTP requests are blocked, CSRF works, or security errors map to the right HTTP statuses. Use `@SpringBootTest` + `@AutoConfigureMockMvc` to load the controller, `SecurityFilterChain`, method interceptor, and Spring Security Test.

~~~java
package example.documents;

import java.util.Optional;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.httpBasic;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.put;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

@SpringBootTest(classes = DocumentSecurityApplication.class)
@AutoConfigureMockMvc
class DocumentHttpAuthorizationTest {

    @Autowired
    MockMvc mvc;

    @MockitoBean
    DocumentRepository repository;

    private final Document aliceDoc =
        new Document("doc-a", "alice", "Plan A");

    @Test
    void anonymousRequestIsRejectedByHttpFilter() throws Exception {
        mvc.perform(get("/api/documents/doc-a"))
            .andExpect(status().isUnauthorized());
        verifyNoInteractions(repository);
    }

    @Test
    void ownerCanReadViaHttp() throws Exception {
        when(repository.findById("doc-a"))
            .thenReturn(Optional.of(aliceDoc));

        mvc.perform(get("/api/documents/doc-a")
                .with(user("alice").roles("USER")))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.id").value("doc-a"))
            .andExpect(jsonPath("$.ownerId").value("alice"));
    }

    @Test
    void otherUserCannotReadViaHttp() throws Exception {
        when(repository.findById("doc-a"))
            .thenReturn(Optional.of(aliceDoc));

        mvc.perform(get("/api/documents/doc-a")
                .with(user("bob").roles("USER")))
            .andExpect(status().isForbidden());
    }

    @Test
    void ownerWithEditorRoleCanRenameViaHttp() throws Exception {
        when(repository.findById("doc-a"))
            .thenReturn(Optional.of(aliceDoc));
        when(repository.save(any(Document.class)))
            .thenAnswer(call -> call.getArgument(0));

        mvc.perform(put("/api/documents/doc-a")
                .with(user("alice").roles("USER", "EDITOR"))
                .with(csrf())
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"title\":\"New\"}"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.title").value("New"));

        verify(repository).save(any(Document.class));
    }

    @Test
    void ownerWithoutEditorRoleCannotRenameViaHttp()
            throws Exception {
        mvc.perform(put("/api/documents/doc-a")
                .with(user("alice").roles("USER"))
                .with(csrf())
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"title\":\"Cannot edit\"}"))
            .andExpect(status().isForbidden());

        verify(repository, never()).save(any(Document.class));
    }

    @Test
    void editorCannotRenameAnotherUsersDocument()
            throws Exception {
        when(repository.findById("doc-a"))
            .thenReturn(Optional.of(aliceDoc));

        mvc.perform(put("/api/documents/doc-a")
                .with(user("bob").roles("EDITOR"))
                .with(csrf())
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"title\":\"Unauthorized edit\"}"))
            .andExpect(status().isForbidden());

        verify(repository, never()).save(any(Document.class));
    }

    @Test
    void missingCsrfPreventsWriteEvenForOwner() throws Exception {
        mvc.perform(put("/api/documents/doc-a")
                .with(user("alice").roles("USER", "EDITOR"))
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"title\":\"New\"}"))
            .andExpect(status().isForbidden());

        verifyNoInteractions(repository);
    }

    @Test
    void realBasicCredentialsStillRequireOwnership()
            throws Exception {
        when(repository.findById("doc-a"))
            .thenReturn(Optional.of(aliceDoc));

        mvc.perform(get("/api/documents/doc-a")
                .with(httpBasic("bob", "secret")))
            .andExpect(status().isForbidden());

        mvc.perform(get("/api/documents/doc-a")
                .with(httpBasic("alice", "secret")))
            .andExpect(status().isOk());
    }

    @Test
    void incorrectBasicPasswordIsRejected() throws Exception {
        mvc.perform(get("/api/documents/doc-a")
                .with(httpBasic("alice", "wrong")))
            .andExpect(status().isUnauthorized());
    }
}
~~~

`httpBasic(...)` sends **credentials to the authentication filter** and uses the demo `UserDetailsService`; `user(...)` places a mock authentication in the request without checking passwords. The two test groups answer different questions. With form login, an unauthenticated user may receive a `302` redirect instead of `401`, depending on the authentication entry point. Do not impose the status codes from the sample Basic configuration on every application.

Spring Boot's `@AutoConfigureMockMvc` applies context filters by default. Avoid `@AutoConfigureMockMvc(addFilters = false)` when proving `SecurityFilterChain` works; that setting lets anonymous requests go straight to the controller. When building `MockMvcBuilders` manually, apply `springSecurity()` with the appropriate web application context.

## 10. Interpreting 401, 403, and 404 Correctly

| Result | Cause in Sample | Do Not Jump to Conclusions |
| --- | --- | --- |
| `200 OK` | Passed filter, method policy, and service succeeded | Does not prove real JWT/SAML/OIDC protocols |
| `401 Unauthorized` | Anonymous request or wrong Basic credentials | Does not mean wrong owner; service policy may not have run |
| `403 Forbidden` | Authenticated user with wrong owner, missing EDITOR, or missing CSRF on PUT | Insufficient to pinpoint the cause without control tests |
| `404 Not Found` | If the app intentionally returns 404 for missing IDs or hides existence | Not a mandatory outcome of `@PreAuthorize` |
| `5xx` | Repository failure or unmapped bug | Must not be turned into "access granted" |

A strong test does not just assert `403` — it also verifies **the method body did not execute**: in this lesson, `verify(repository, never()).save(...)` proves no write occurred when the caller lacked permission. For DELETE/UPDATE in real systems, also check database state after the request because code can sometimes write before throwing an error.

## 11. Step Four: Real Database Tests with Independent Data

When `DocumentRepository` is mocked, unit tests only prove the policy handles **stubbed outputs**. They do not prove the real query fetches the right owner, includes tenant filters, or prevents unauthorized UPDATE mutations.

An integration suite should use a dedicated test database, such as Testcontainers with PostgreSQL:

~~~text
test setup:
  INSERT (doc-a, owner=alice)
  INSERT (doc-b, owner=bob)

case A:
  login as alice
  GET doc-a -> 200

case B:
  login as bob
  GET doc-a -> 403

case C:
  login as bob + EDITOR
  PUT doc-a -> 403
  SELECT doc-a -> title unchanged

case D:
  login as alice + EDITOR
  PUT doc-a -> 200
  SELECT doc-a -> new title
~~~

To keep data deterministic during parallel runs, do not let multiple tests update the same `doc-a` without locking, namespacing, or resetting. Generate unique IDs per test, use proper transaction/cleanup logic, or reset schemas with a dedicated tool. `@Transactional` on a test method **does not reliably roll back** changes committed by a live HTTP request running in another transaction.

### Testing Update Atomicity

The policy in section 4 checks ownership before the service runs. If ownership can change concurrently, an additional data-layer safeguard is:

~~~sql
UPDATE documents
SET title = :newTitle
WHERE id = :documentId
  AND owner_id = :currentPrincipalId;
~~~

Then assert **affected row count equals 1** for a valid owner, and **equals 0** when the owner does not match. If the domain is multi-tenant, add the tenant predicate and optionally an optimistic version check. This is commit-time data protection complementing `@PreAuthorize`, not a replacement for service-layer permission tests.

## 12. Custom Principals: ownerId Need Not Equal Username

In our example, `Authentication.getName()` returns `alice`/`bob`, matching `Document.ownerId()`. Production applications typically store a stable **internal user ID** (e.g., `user-173`) instead of an email or display name. With OAuth2/OIDC/SAML, the external IdP subject may also need mapping to an internal user ID.

A domain-specific principal:

~~~java
import org.springframework.security.core.AuthenticatedPrincipal;

public record AccountPrincipal(
        String id,
        String displayName,
        String tenantId) implements AuthenticatedPrincipal {

    @Override
    public String getName() {
        return id;
    }
}
~~~

`Authentication.getName()` can then represent the internal `id` if the `Authentication` actually uses `AccountPrincipal` as its principal and honors that `getName()` contract. **Never assume every authentication provider follows that convention**: inspect the project's adapters/converters and write tests verifying which field serves as the owner key.

With `@WithMockUser(username="alice")`, the default principal is not `AccountPrincipal`. If the policy also requires `tenantId`, tests must construct the appropriate authentication/principal, such as a custom `@WithSecurityContext`:

~~~java
@Retention(RetentionPolicy.RUNTIME)
@Target({ElementType.METHOD, ElementType.TYPE})
@WithSecurityContext(factory = WithAccountFactory.class)
public @interface WithAccount {
    String id();
    String tenant();
    String[] roles() default {"USER"};
}

public final class WithAccountFactory
        implements WithSecurityContextFactory<WithAccount> {

    @Override
    public SecurityContext createSecurityContext(WithAccount data) {
        AccountPrincipal principal = new AccountPrincipal(
            data.id(), data.id(), data.tenant());

        var authorities = java.util.Arrays.stream(data.roles())
            .map(role -> new SimpleGrantedAuthority("ROLE_" + role))
            .toList();

        Authentication authentication =
            UsernamePasswordAuthenticationToken.authenticated(
                principal, "N/A", authorities);

        SecurityContext context = SecurityContextHolder.createEmptyContext();
        context.setAuthentication(authentication);
        return context;
    }
}
~~~

Required imports: `java.lang.annotation.*`, `WithSecurityContext`, `WithSecurityContextFactory`, `SecurityContext`, `SecurityContextHolder`, `Authentication`, `UsernamePasswordAuthenticationToken`, and `SimpleGrantedAuthority`. In Java, place public annotations/classes in separate files. The factory **must create a fresh `SecurityContext`** rather than mutating a shared static context during parallel runs.

A test for the internal principal can be written as:

~~~java
@Test
@WithAccount(id = "user-173", tenant = "tenant-a",
             roles = {"USER"})
void methodReceivesStableInternalPrincipalId() {
    Authentication auth =
        SecurityContextHolder.getContext().getAuthentication();

    assertThat(auth.getName()).isEqualTo("user-173");
    assertThat(auth.getPrincipal())
        .isInstanceOf(AccountPrincipal.class);
}
~~~

This only tests the **identity mapping fixture**. To test actual ownership, create a document with `ownerId = "user-173"`, stub the repository, and invoke `DocumentService.read(...)` through the Spring proxy. Asserting the principal name alone does not prove resource access control.

## 13. JWT Resource Server: Mocking Authorization Properly

If the API uses Bearer JWT instead of HTTP Basic, the security filter can validate tokens via `JwtDecoder` and produce a `JwtAuthenticationToken`. For a test **focused solely on owner + scope/role**, Spring Security Test provides `jwt()` for Servlet:

~~~java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.jwt;

@Test
void jwtSubjectMatchingOwnerCanRead() throws Exception {
    when(repository.findById("doc-a"))
        .thenReturn(Optional.of(
            new Document("doc-a", "alice", "Plan A")));

    mvc.perform(get("/api/documents/doc-a")
            .with(jwt().jwt(token -> token.subject("alice"))
                .authorities(
                    new SimpleGrantedAuthority(
                        "SCOPE_documents.read"))))
        .andExpect(status().isOk());
}
~~~

This uses `Authentication.getName()` from `JwtAuthenticationToken` to match owner Alice. It **does not** send a signed bearer string to a decoder, so it does not verify JWT signature, issuer, audience, or expiration. And it only holds when the API policy accepts `JwtAuthenticationToken` or maps it to an equivalent domain principal.

In the section 4 service example, `canRead` requires only ownership; `SCOPE_documents.read` is included in the fixture to reflect realistic identities, **not as an enforced condition of the sample policy**. If business rules require scopes, **add scope checks in the policy or HTTP chain** and write missing-scope tests too. Avoid writing a test with a scope and claiming scopes are verified if the code never checks them.

For renaming, the sample policy requires `ROLE_EDITOR`. A token with `scope=documents.write` under the default converter typically gets `SCOPE_documents.write`, **not `ROLE_EDITOR`**. If you want that JWT scope to allow PUT, deliberately update the policy or authority converter and test both branches.

When the goal is to verify real authentication:

1. Configure the JWT Resource Server with a dedicated test issuer/JWK/signing key.
2. Send a real `Authorization: Bearer ...` header via `MockMvc` or an HTTP client.
3. Assert JWTs with invalid signatures, expired timestamps, or wrong issuers receive `401`.
4. Assert Bob's valid JWT still receives `403` when accessing Alice's document.
5. Assert Alice's valid JWT with sufficient privileges receives `200`.

That is a different layer of integration testing from mocked `jwt()`. Do not mock `JwtDecoder` and conclude signature validation works.

### Post-Login OAuth2/OIDC/SAML

For OAuth2 Login/OIDC Login, `oauth2Login()` or `oidcLogin()` in Spring Security Test can construct post-callback authentication to test downstream authorization. For SAML2 Servlet, a suitable `Saml2Authentication` can be supplied via `authentication(...)` when the application expects a SAML principal.

These fixtures help test owner/role rules **after login**, but do not execute redirects, authorization code/PKCE, ID token validation, SAML assertion verification, or real session persistence. When the external subject differs from the internal user ID, test the **identity mapping mechanism** separately; a fixture hardcoded to Alice can hide production mapping bugs.

## 14. Reactive Applications: Methods Returning Mono and Async Policies

In WebFlux, `SecurityContext` flows through the **Reactor Context** rather than a standard ThreadLocal. When using R2DBC or Reactive Mongo repositories, ownership checks should be asynchronous, avoiding `.block()` on the event loop.

Here is the parallel Reactive version for **a separate WebFlux application** — do not mix it with Servlet `DocumentSecurityApplication` in the same test context:

~~~java
public interface ReactiveDocumentRepository {
    Mono<Document> findById(String id);
}

@Component("reactiveDocumentPolicy")
public class ReactiveDocumentPolicy {
    private final ReactiveDocumentRepository repository;

    public ReactiveDocumentPolicy(ReactiveDocumentRepository repository) {
        this.repository = repository;
    }

    public Mono<Boolean> canRead(Authentication auth, String id) {
        if (auth == null
                || !auth.isAuthenticated()
                || auth instanceof AnonymousAuthenticationToken
                || id == null || id.isBlank()) {
            return Mono.just(false);
        }

        return repository.findById(id)
            .map(doc -> doc.ownerId().equals(auth.getName()))
            .defaultIfEmpty(false);
    }
}

@Service
public class ReactiveDocumentService {
    private final ReactiveDocumentRepository repository;

    public ReactiveDocumentService(ReactiveDocumentRepository repository) {
        this.repository = repository;
    }

    @PreAuthorize("@reactiveDocumentPolicy.canRead(authentication, #p0)")
    public Mono<Document> read(String id) {
        return repository.findById(id);
    }
}
~~~

Place these Java types in **separate files**; imports include `Mono`, `Authentication`, `AnonymousAuthenticationToken`, `@Component`, `@Service`, and `@PreAuthorize`. In modern Spring Security Reactive, method-security expressions may return `Mono<Boolean>` and are evaluated when the reactive chain is subscribed. Enable `@EnableReactiveMethodSecurity` in the WebFlux application configuration.

Example security chain:

~~~java
@Configuration
@EnableWebFluxSecurity
@EnableReactiveMethodSecurity
class ReactiveDocumentSecurity {

    @Bean
    SecurityWebFilterChain chain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/api/documents/**").authenticated()
                .anyExchange().denyAll())
            .httpBasic(Customizer.withDefaults())
            .formLogin(ServerHttpSecurity.FormLoginSpec::disable)
            .build();
    }
}
~~~

Unlike Servlet's `@EnableMethodSecurity`, WebFlux uses `@EnableReactiveMethodSecurity`. `ReactiveDocumentPolicy` also does not call `SecurityContextHolder.getContext()`; Spring Security supplies authentication through the reactive method security expression. If a service needs to read identity directly inside a pipeline, use `ReactiveSecurityContextHolder.getContext()`.

### StepVerifier: Testing Reactive Service Method Security

~~~java
@SpringBootTest(
    classes = ReactiveDocumentApplication.class,
    properties = "spring.main.web-application-type=reactive"
)
class ReactiveDocumentMethodTest {
    @Autowired
    ReactiveDocumentService documents;

    @MockitoBean
    ReactiveDocumentRepository repository;

    @Test
    @WithMockUser(username = "alice", roles = "USER")
    void ownerMayRead() {
        Document doc =
            new Document("doc-a", "alice", "Plan A");
        when(repository.findById("doc-a"))
            .thenReturn(Mono.just(doc));

        StepVerifier.create(documents.read("doc-a"))
            .expectNext(doc)
            .verifyComplete();
    }

    @Test
    @WithMockUser(username = "bob", roles = "USER")
    void otherUserIsDeniedByReactiveMethodSecurity() {
        when(repository.findById("doc-a"))
            .thenReturn(Mono.just(
                new Document("doc-a", "alice", "Plan A")));

        StepVerifier.create(documents.read("doc-a"))
            .expectError(AccessDeniedException.class)
            .verify();
    }
}
~~~

This example assumes a `ReactiveDocumentApplication` WebFlux Boot application scanning `ReactiveDocumentSecurity`, `ReactiveDocumentService`, and `ReactiveDocumentPolicy`; you can create a separate `@SpringBootApplication` for the Reactive branch. Imports include `reactor.test.StepVerifier`, `@WithMockUser`, `@MockitoBean`, `Mono`, and Mockito stubbing. Do not run these tests in a Servlet project alongside Servlet `SecurityFilterChain` classes.

**Key difference:** with Reactive method security, a publisher does not execute until subscribed. `StepVerifier` both subscribes and verifies completion/errors; calling `documents.read("doc-a")` without subscribing **is not enough to prove** the policy ran.

### WebTestClient: Reactive HTTP Protection

If the WebFlux application has a `GET /api/documents/{id}` controller calling `ReactiveDocumentService.read`, HTTP tests can be written as:

~~~java
@Test
void aliceCanReadDocumentThroughWebFluxSecurity() {
    when(repository.findById("doc-a"))
        .thenReturn(Mono.just(
            new Document("doc-a", "alice", "Plan A")));

    webTestClient.mutateWith(mockUser("alice").roles("USER"))
        .get().uri("/api/documents/doc-a")
        .exchange()
        .expectStatus().isOk()
        .expectBody()
        .jsonPath("$.ownerId").isEqualTo("alice");
}

@Test
void bobIsDeniedByReactiveService() {
    when(repository.findById("doc-a"))
        .thenReturn(Mono.just(
            new Document("doc-a", "alice", "Plan A")));

    webTestClient.mutateWith(mockUser("bob").roles("USER"))
        .get().uri("/api/documents/doc-a")
        .exchange()
        .expectStatus().isForbidden();
}
~~~

Place these methods in a class annotated with `@SpringBootTest(webEnvironment = MOCK, properties = "spring.main.web-application-type=reactive")`, `@AutoConfigureWebTestClient`, `@Autowired WebTestClient webTestClient`, and `@MockitoBean ReactiveDocumentRepository repository`. WebFlux test support must attach `SecurityWebFilterChain`; a client bound only to a controller without security filters does not prove HTTP security works.

`mockUser()` and `mockJwt()` for `WebTestClient` test authorization of mock principals in the Reactor Context. To test real JWTs, send a Bearer string through `ReactiveJwtDecoder`; to test CSRF on POST/PUT, apply `csrf()` matching your WebFlux setup with dedicated positive/negative tests.

## 15. Mistakes That Cause False Greens in @PreAuthorize Tests

### Testing Only DocumentPolicy and Skipping the Interceptor

A call like:

~~~java
assertThat(policy.canRead(alice, "doc-a")).isTrue();
~~~

verifies the ownership algorithm, **but does not** prove `@PreAuthorize` exists on the method or is enabled. Always maintain at least one test invoking the **Spring-managed service** with `@WithMockUser` and expecting `AccessDeniedException` when unauthorized. If `@EnableMethodSecurity` is removed, the direct bean test must catch the regression.

### Instantiating with new or Self-Invocation

~~~java
// Does not go through Spring proxy.
DocumentService service = new DocumentService(repository);
service.rename("doc-a", "bypass");
~~~

When invoked this way, `@PreAuthorize` does not run. Self-invocation `this.rename(...)` inside `DocumentService` can also bypass the proxy. With proxy-based Spring AOP, test security at an **injected bean** boundary and avoid designs relying on self-invocation to enforce access checks.

### Mocking the Very Policy Under Test

~~~java
@MockitoBean
DocumentPolicy documentPolicy;

// If canRead is stubbed to return true for every ID:
when(documentPolicy.canRead(any(), anyString()))
    .thenReturn(true);
~~~

This can be appropriate in a test **focused purely on controller mapping**, but it is **counterproductive** if the test is named "Bob cannot read Alice's document". It disables the very ownership logic the test claims to prove. In our main examples, only the repository is mocked; `DocumentPolicy` and `DocumentService` remain real beans.

### Checking Only Status 403

A `PUT` without CSRF returns `403` even when the user is authorized. To prove **missing EDITOR**, include a valid `csrf()`. To prove **wrong owner**, the caller should hold EDITOR so the role check does not short-circuit first. Structuring tests this way isolates the exact reason for denial.

### Putting All Rules in Filters and Forgetting the Service

A `GET /api/documents/{id}` requiring only `authenticated()` lets both Alice and Bob reach the controller. If the service lacks annotations or policies, users can probe other users' IDs. Testing the service directly as Bob provides additional proof that the **business boundary** remains protected even for callers not entering through the URL.

### Checking Ownership Only from the Request Body

A client can send:

~~~json
{
  "documentId": "doc-a",
  "ownerId": "bob",
  "title": "Unauthorized edit"
}
~~~

A payload claiming `ownerId` is `"bob"` does not make Bob the owner. The policy must query `DocumentRepository.findById("doc-a")` and compare against the verified `Authentication`. In our demo, the PUT body only accepts `title`, leaving no owner field for the client to tamper with.

### Failing to Verify That Writes Were Prevented

If `@PreAuthorize` is misordered or bypassed, a test checking only HTTP status might miss side effects. Always use:

~~~java
verify(repository, never()).save(any(Document.class));
~~~

for denied cases. In database integration tests, re-query the record and confirm `title`, `ownerId`, and version/audit columns were untouched when the caller lacked permission.

### Sharing Authentication, Mocks, or Data Between Tests

Never create a `static SecurityContext` or mutable principal and swap its roles before each test. Use per-method `@WithMockUser` or freshly constructed fixtures. With `@MockitoBean` in a cached Spring context, stub per test and prevent parallel tests from mutating the same mock without isolation. If a real repository shares a database, give each test its own document IDs or tenant.

### Confusing Owner 403 with Missing Document

The `isOwner(...)` policy currently returns `false` when an ID is missing, so an authenticated user may receive `403` for a nonexistent ID. Spring Data does not automatically emit `404`; if the product defines a different contract, design the policy and exception strategy to match and test it explicitly. Avoid leaking resource existence via unintended differences in status, timing, or error messages.

### Comparing Username Without Checking Tenant

In multi-tenant or multi-IdP systems, two distinct users might share the same display name. Use a stable internal principal ID and a trusted tenant ID. Once `tenant` is added to `Document`, test that an editor in tenant A **cannot modify** a document in tenant B even if display names collide.

### Ownership Changing Between Check and Write

`@PreAuthorize` checks permissions **before method entry**, but does not turn multiple repository operations into a single atomic transaction. Test data races/optimistic locking at the database layer and use owner-conditional updates if resources can change ownership.

## 16. Consolidated CI Test Matrix

| Test Case | Spring Context? | Tooling | Primary Evidence |
| --- | --- | --- | --- |
| Policy: valid owner | No | JUnit + Mockito | `canRead` returns true |
| Policy: wrong owner | No | JUnit + Mockito | `canRead` returns false |
| Policy: missing role | No | JUnit + Mockito | `canRename` false, repo not called |
| Method: owner reads | Yes | `@WithMockUser` + Spring bean | Method interceptor allows |
| Method: Bob reads doc-a | Yes | `@WithMockUser` + AssertJ | `AccessDeniedException` |
| Method: non-owner EDITOR | Yes | `@WithMockUser` + Mockito verify | `save` never called |
| HTTP: anonymous GET | Yes | MockMvc | `401` in Basic demo |
| HTTP: owner GET | Yes | MockMvc + `user()` | `200` and expected body |
| HTTP: Bob GET doc-a | Yes | MockMvc + `user()` | `403` from method policy |
| HTTP: Alice valid PUT | Yes | MockMvc + `csrf()` | `200`, saves expected data |
| HTTP: missing EDITOR | Yes | MockMvc + `csrf()` | `403`, no save |
| HTTP: missing CSRF | Yes | MockMvc | `403` before service |
| HTTP: Basic wrong password | Yes | MockMvc + `httpBasic()` | `401` from authentication |
| Mocked JWT | Yes | MockMvc `jwt()` | Permission under mock JWT principal |
| Real signed JWT | Yes | Bearer HTTP + `JwtDecoder` | Signature/issuer/expiry and permission |
| Reactive method: wrong owner | Yes | `@WithMockUser` + `StepVerifier` | Reactive `AccessDeniedException` |
| Reactive HTTP: Bob GET doc-a | Yes | `WebTestClient` + `mockUser()` | `403` through WebFlux chain |
| Real database: wrong-owner UPDATE | Yes | Integration test | Row count 0, data unchanged |

Not every code change needs to run the entire E2E suite in one JVM. In CI, unit + method + HTTP policy tests can run in the fast pipeline, while database and real auth protocol tests run in a dedicated integration stage. However, **negative authorization tests** should run frequently to catch BOLA/IDOR regressions early.

## 17. Step-by-Step Workflow

### Phase A — Verify Policy Logic with Unit Tests

1. Create `Document` and `DocumentRepository`.
2. Implement `DocumentPolicy.canRead(...)` and `canRename(...)`.
3. Test valid owner, wrong owner, missing ID, anonymous, missing EDITOR, and valid EDITOR.
4. Maintain tests for both "right owner but missing role" **and** "right role but wrong owner".

Exit criteria: every condition is verified with isolated repository fixtures and `Authentication` instances; tests fail clearly when any condition changes.

### Phase B — Verify Method Security

1. Enable `@EnableMethodSecurity`.
2. Add `@PreAuthorize` to `DocumentService.read` and `rename`.
3. Inject the service bean in `@SpringBootTest` and replace the repository with `@MockitoBean`.
4. Use `@WithMockUser` and assert `AccessDeniedException` on violations.
5. Verify `repository.save(...)` does not run in denied cases.

Exit criteria: temporarily removing the annotation or disabling method security **must cause at least one negative test to fail**, proving the security interceptor is active.

### Phase C — Verify HTTP Layer

1. Use `@AutoConfigureMockMvc` with filters enabled.
2. Send anonymous GET: `401` under the Basic demo.
3. Send Alice/Bob via `user(...)`: `200`/`403` matching ownership.
4. Send PUT with valid CSRF: only role + owner succeeds in saving.
5. Send PUT without CSRF: `403`, confirming the cause is CSRF rather than ownership.
6. Send valid and invalid Basic headers: verify the demo's real authentication provider.

Exit criteria: tests prove **HTTP filters + method security + repository lookup** work together properly. Do not attach `@WithMockUser` to requests expected to be anonymous.

### Phase D — Verify Data Layer and Real Mechanisms

1. Replace the mock repository with a test database holding isolated data.
2. Test nonexistent IDs and the 403/404 contract.
3. Execute an UPDATE for the wrong owner and verify zero rows change.
4. Add tenant ID, stable principal ID, and ownership transfer handling.
5. If using OAuth2/OIDC/JWT, test identity mappers and real tokens/flows in the appropriate suite.

Exit criteria: not only does "HTTP return the right status", but persisted data after the request remains accurate with no cross-owner or cross-tenant leakage.

## 18. Extension Exercises

1. **Same role, different owner:** Give Bob `ROLE_EDITOR`, verify Bob cannot edit Alice's `doc-a` yet can edit his own `doc-b`. Why is `hasRole("EDITOR")` alone insufficient?
2. **Same owner, different role:** Give Alice only `ROLE_USER`, verify Alice reads `doc-a` successfully but receives `403` when renaming.
3. **Prove controller does not own the policy:** Add a new endpoint calling `DocumentService.read`. Use MockMvc and direct service tests to prove wrong-owner calls still return `403`.
4. **Remove @EnableMethodSecurity:** On a controlled test branch, observe which negative service tests stop catching errors and why.
5. **Self-invocation:** Add a method in `DocumentService` calling `this.rename(...)`; demonstrate the risk of bypassing the proxy and redesign the bean boundary.
6. **Nonexistent resource:** Request `doc-unknown`. Compare the fail-closed 403 policy with a resource-hiding 404 API design and choose one consistent contract.
7. **Internal-ID principal:** Replace `alice` with `user-173` in `ownerId` and write `@WithSecurityContext` to supply the corresponding `AccountPrincipal`.
8. **Add tenancy:** Extend `Document` and the policy to enforce matching tenants. Test that a user with the same display name in another tenant cannot read across tenants.
9. **Repository failure:** Make `findById` throw an exception; verify the request does not return `200` and causes no write side effects. Separate infrastructure errors from authorization denials.
10. **CSRF:** Have the owner/EDITOR call PUT without a token and observe `403`; add `csrf()` and observe `200`. Explain why a single `403` test is insufficient.
11. **Bearer JWT:** Use `jwt()` with Alice/Bob subjects and authorities. Next, create a JWT signed with a test key, send a real Bearer header, and verify an invalid signature returns `401`.
12. **WebFlux:** Convert owner lookup to `Mono<Boolean>` and the service to `Mono<Document>`. Use `StepVerifier` to verify the reactive method interceptor and `WebTestClient` to verify HTTP policy.
13. **Database race:** Change `doc-a`'s owner after the pre-check; apply an owner/version-conditional update so the stale request cannot write.
14. **CI mutation:** Try removing `@PreAuthorize` or making `document.ownerId().equals(auth.getName())` always return true. Which test suite fails? If none fails, add an appropriate negative test.

### Target Outcomes

After completing this practice, learners should be able to prove that a **Spring-managed service bean with `@PreAuthorize` is actively blocked by Spring Security before touching data**, rather than only proving a helper like `canRead` returns the right boolean. The test suite should cover **valid/wrong owner, sufficient/missing role, anonymous, CSRF, and properly scoped HTTP Basic/mock JWT fixtures**, while also asserting **no unauthorized writes occur**. For WebFlux, learners should understand shifting to Reactor Context and verifying publishers with `StepVerifier`/`WebTestClient`. When real tokens or IdPs are used, a dedicated protocol integration suite is needed instead of extrapolating from mock identities.

### References

- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html)
- [Spring Security — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html)
- [Spring Security — Method Security Testing](https://docs.spring.io/spring-security/reference/servlet/test/method.html)
- [Spring Security — MockMvc Testing](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/index.html)
- [Spring Security — MockMvc CSRF Testing](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/csrf.html)
- [Spring Security — Reactive Method Security](https://docs.spring.io/spring-security/reference/reactive/authorization/method.html)
- [Spring Security — Reactive WebTestClient Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/index.html)
- [Spring Security — OAuth2 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html)
