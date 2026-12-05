# Ownership Permissions, Helper Beans, or PermissionEvaluator

## 1. From Roles to Per-Object Permissions

In the **Method Security** chapter of the **SPRING_SECURITY_TESTING** module, learners verify authentication, authorization, and real HTTP protection using `spring-security-test` on Servlet and Reactive applications. Many business rules cannot be decided solely by a role or general authority. A user may be allowed to read their own documents but not someone else's; an editor may edit articles within an assigned scope; an administrator may have broader access according to a defined policy.

This is **object-level authorization**: access decisions depend on the specific business object, such as the document's owner, tenant, state, or ACL.

Spring Security supports several ways to express these policies:

- **Helper bean in SpEL**: call a Java method such as `@documentAccess.canRead(authentication, #documentId)`. This is flexible, easy to unit test, and well suited when logic needs data queries or multiple business conditions.
- **`PermissionEvaluator`**: implement two `hasPermission` overloads to evaluate permissions on a loaded object or on an ID + target-type pair. Once registered, annotations can use `hasPermission(...)`.
- **ACL module**: a specialized option when the system needs to store and manage per-object permission lists using Spring Security's ACL model.

This lesson focuses on the first two options, then introduces where ACL fits. After this lesson, you will be able to:

- Write ownership policies based on `Authentication` and trusted server-side data.
- Invoke a helper bean from `@PreAuthorize` to keep business logic in Java.
- Implement `PermissionEvaluator` and understand both overloads of `hasPermission`.
- Register an evaluator on `DefaultMethodSecurityExpressionHandler`.
- Test owner, non-owner, missing-authority, and admin access using `@WithMockUser`.
- Verify over HTTP with `MockMvc` and apply the same mindset in WebFlux using a reactive expression returning `Mono<Boolean>`.
- Avoid trusting client-sent owner data, filtering too late, or using a synchronous evaluator to run blocking database queries in a Reactive pipeline.

> **Version scope:** Servlet examples use Spring Security 6.5.x, Spring Boot 3.x, and Java 17+. Configuration is based on `@EnableMethodSecurity` and `MethodSecurityExpressionHandler`. WebFlux uses `@EnableReactiveMethodSecurity` and Reactor Context. `PermissionEvaluator` is a synchronous API; the Reactive section demonstrates a helper bean returning `Mono<Boolean>` rather than running blocking queries on the event loop.

## 2. The Ownership Policy in This Example

We use two sample documents:

| ID | Owner | Required authority |
|---|---|---|
| `doc-1` | `alice` | `document:read` to read, `document:write` to edit |
| `doc-2` | `bob` | `document:read` to read, `document:write` to edit |

Policy chosen for this lesson:

1. Regular users can only read documents they own if they hold `document:read`.
2. Regular users can only edit documents they own if they hold `document:write`.
3. `ROLE_ADMIN` can read and edit any document.
4. Nonexistent documents, unsupported target types, unrecognized permissions, or invalid authentication are all denied.

These are **illustrative rules**, not Spring Security defaults. Real applications must explicitly determine whether admin roles can bypass tenant/owner rules. If tenant isolation is a strict boundary, even admins may need to belong to the corresponding tenant.

Decision diagram:

~~~mermaid
flowchart TD
    A["Service call via Spring proxy"] --> B["Get Authentication"]
    B --> C{"Valid principal?"}
    C -- "No" --> X["Deny"]
    C -- "Yes" --> D["Load document from server data source"]
    D --> E{"Document exists and type valid?"}
    E -- "No" --> X
    E -- "Yes" --> F{"ROLE_ADMIN?"}
    F -- "Yes" --> G["Allow READ/WRITE per policy"]
    F -- "No" --> H{"Is owner?"}
    H -- "No" --> X
    H -- "Yes" --> I{"Has matching authority?"}
    I -- "Yes" --> J["Allow"]
    I -- "No" --> X
~~~

**Do not use a client-claimed owner** to make access decisions. If a request sends JSON like `{ "id": "doc-1", "owner": "alice" }`, the caller can alter `owner` to match their own name. Policies must load the owner from a server-side repository or ACL store using the object's ID.

## 3. Preparing the Model and Repository

Enable method security in the application context:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
public class MethodSecurityConfig {
}
~~~

The expressions below reference parameter names like `#documentId` and `#document`. Therefore, the module containing the service must be compiled with `-parameters` or explicitly annotated with `@P` per your Spring Security version. For example, Maven can enable:

~~~xml
<configuration>
    <parameters>true</parameters>
</configuration>
~~~

With Gradle:

~~~kotlin
tasks.withType<JavaCompile>().configureEach {
    options.compilerArgs.add("-parameters")
}
~~~

JavaBean model example:

~~~java
// Document.java
public class Document {

    private final String id;
    private final String owner;
    private final String title;

    public Document(String id, String owner, String title) {
        this.id = id;
        this.owner = owner;
        this.title = title;
    }

    public String getId() {
        return id;
    }

    public String getOwner() {
        return owner;
    }

    public String getTitle() {
        return title;
    }
}
~~~

Repository simulating server-side data:

~~~java
// DocumentRepository.java
import java.util.Map;
import org.springframework.stereotype.Repository;

@Repository
public class DocumentRepository {

    private final Map<String, Document> documents = Map.of(
        "doc-1", new Document("doc-1", "alice", "Plan A"),
        "doc-2", new Document("doc-2", "bob", "Plan B")
    );

    public Document findById(String id) {
        return documents.get(id);
    }
}
~~~

The `Map` is only for a self-contained example; real applications use a database or storage service. The repository returns `null` if the ID does not exist. All policies below deny `null` values to avoid accidentally granting access to missing objects.

## 4. First Approach: Helper Bean in SpEL

Spring Security allows calling methods on a Spring bean inside expressions. This is often the most approachable option when a policy contains Java logic, queries repositories, checks multiple conditions, or needs reuse across services.

### 4.1. Extracting Permission Logic into a Policy Bean

~~~java
// DocumentPermissionPolicy.java
import java.util.Set;

import org.springframework.security.authentication.AnonymousAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.stereotype.Component;

@Component
public class DocumentPermissionPolicy {

    private static final Set<String> SUPPORTED_PERMISSIONS =
        Set.of("READ", "WRITE");

    private final DocumentRepository documents;

    public DocumentPermissionPolicy(DocumentRepository documents) {
        this.documents = documents;
    }

    public boolean isAllowed(
            Authentication authentication,
            String documentId,
            String targetType,
            String permission) {

        if (!Document.class.getSimpleName().equals(targetType)) {
            return false;
        }

        Document document = documents.findById(documentId);
        return isAllowed(authentication, document, permission);
    }

    public boolean isAllowed(
            Authentication authentication,
            Document document,
            String permission) {

        if (!isValidPrincipal(authentication)
                || document == null
                || permission == null
                || !SUPPORTED_PERMISSIONS.contains(permission)) {
            return false;
        }

        if (hasAuthority(authentication, "ROLE_ADMIN")) {
            return true;
        }

        if (!authentication.getName().equals(document.getOwner())) {
            return false;
        }

        return switch (permission) {
            case "READ" -> hasAuthority(authentication, "document:read");
            case "WRITE" -> hasAuthority(authentication, "document:write");
            default -> false;
        };
    }

    private boolean isValidPrincipal(Authentication authentication) {
        return authentication != null
            && authentication.isAuthenticated()
            && !(authentication instanceof AnonymousAuthenticationToken);
    }

    private boolean hasAuthority(Authentication authentication, String expected) {
        return authentication.getAuthorities().stream()
            .map(GrantedAuthority::getAuthority)
            .anyMatch(expected::equals);
    }
}
~~~

The policy receives `Authentication`, an ID or object, the permission type, and data from the repository. Any unrecognized case returns `false`. The example uses strings `READ`/`WRITE` for readability; larger projects may use an enum or dedicated permission type while still validating unsupported inputs.

### 4.2. Named Bean to Invoke from SpEL

~~~java
// DocumentAccess.java
import org.springframework.security.core.Authentication;
import org.springframework.stereotype.Component;

@Component("documentAccess")
public class DocumentAccess {

    private final DocumentPermissionPolicy policy;

    public DocumentAccess(DocumentPermissionPolicy policy) {
        this.policy = policy;
    }

    public boolean can(
            Authentication authentication,
            String documentId,
            String permission) {

        return policy.isAllowed(
            authentication,
            documentId,
            Document.class.getSimpleName(),
            permission
        );
    }
}
~~~

Using the bean in an annotation:

~~~java
@PreAuthorize("@documentAccess.can(authentication, #documentId, 'READ')")
public Document readWithBean(String documentId) {
    return repository.findById(documentId);
}
~~~

The name `documentAccess` in the expression must match the bean name. The parameter name `documentId` must be discovered by Spring per your project's configuration; enable `-parameters` or use `@P` according to your Spring Security version.

### 4.3. When to Choose a Helper Bean?

Helper beans fit well when:

- The policy has multiple conditional branches or needs to call several repositories.
- You want to unit test the policy as an independent Java class without running SpEL.
- You need to reuse the same decision across multiple services or annotation types.
- You want controlled logging/auditing or to return extra internal decision context.

Never let a policy bean return `true` when the repository errors out, a document is not found, or an unfamiliar permission appears. If the system needs to distinguish "not found" from "forbidden," design the response/exception in the service or controller layer; do not turn lookup failures into granted access.

## 5. Second Approach: Implementing `PermissionEvaluator`

`PermissionEvaluator` is the strategy called by the expression system when an expression uses `hasPermission`. It defines two overloads:

~~~java
public interface PermissionEvaluator {

    boolean hasPermission(
        Authentication authentication,
        Object targetDomainObject,
        Object permission
    );

    boolean hasPermission(
        Authentication authentication,
        Serializable targetId,
        String targetType,
        Object permission
    );
}
~~~

The two overloads correspond to two expression forms:

~~~java
// When the domain object is already loaded:
@PreAuthorize("hasPermission(#document, 'READ')")
public Document readLoaded(Document document) {
    return document;
}

// When only ID and target type are available:
@PreAuthorize("hasPermission(#documentId, 'Document', 'READ')")
public Document readById(String documentId) {
    return repository.findById(documentId);
}
~~~

The ID form is useful when the caller only has an object key and the evaluator needs to load data to verify it. The object form is useful when the object has already been loaded from a trusted source before authorization is evaluated.

**Caution with the object overload:** do not take a client-supplied DTO, trust its `owner`/`tenant` fields, and pass it to `hasPermission`. Only pass objects loaded or verified server-side; otherwise, a caller can construct a fake object to bypass the check.

### 5.1. Implementing Both Overloads

~~~java
// DocumentPermissionEvaluator.java
import java.io.Serializable;

import org.springframework.security.access.PermissionEvaluator;
import org.springframework.security.core.Authentication;
import org.springframework.stereotype.Component;

@Component
public class DocumentPermissionEvaluator implements PermissionEvaluator {

    private final DocumentPermissionPolicy policy;

    public DocumentPermissionEvaluator(DocumentPermissionPolicy policy) {
        this.policy = policy;
    }

    @Override
    public boolean hasPermission(
            Authentication authentication,
            Object targetDomainObject,
            Object permission) {

        if (!(targetDomainObject instanceof Document document)) {
            return false;
        }

        String permissionName = supportedPermission(permission);
        if (permissionName == null) {
            return false;
        }

        return policy.isAllowed(authentication, document, permissionName);
    }

    @Override
    public boolean hasPermission(
            Authentication authentication,
            Serializable targetId,
            String targetType,
            Object permission) {

        if (targetId == null) {
            return false;
        }

        String permissionName = supportedPermission(permission);
        if (permissionName == null) {
            return false;
        }

        return policy.isAllowed(
            authentication,
            targetId.toString(),
            targetType,
            permissionName
        );
    }

    private String supportedPermission(Object permission) {
        if (!(permission instanceof String value)) {
            return null;
        }

        return switch (value) {
            case "READ", "WRITE" -> value;
            default -> null;
        };
    }
}
~~~

This implementation denies non-`Document` objects, `null` IDs, unsupported permissions, invalid principals, missing documents, and unauthorized callers. It delegates business logic to `DocumentPermissionPolicy` so the SpEL bean and `PermissionEvaluator` enforce the exact same rules.

Do not call `permission.toString()` to accept arbitrary objects indiscriminately. Explicit conversion ensures only defined permissions pass through the policy.

### 5.2. Registering the Evaluator with `MethodSecurityExpressionHandler`

Creating a `PermissionEvaluator` bean alone is not enough for `hasPermission` to automatically use it. You must attach the evaluator to `DefaultMethodSecurityExpressionHandler`:

If you already created the minimal `MethodSecurityConfig` class in section 3, **replace that class's contents** with the configuration below; do not declare a duplicate class with the same name.

~~~java
// MethodSecurityConfig.java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.access.PermissionEvaluator;
import org.springframework.security.access.expression.method.DefaultMethodSecurityExpressionHandler;
import org.springframework.security.access.expression.method.MethodSecurityExpressionHandler;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
public class MethodSecurityConfig {

    @Bean
    static MethodSecurityExpressionHandler methodSecurityExpressionHandler(
            PermissionEvaluator permissionEvaluator) {

        DefaultMethodSecurityExpressionHandler handler =
            new DefaultMethodSecurityExpressionHandler();

        handler.setPermissionEvaluator(permissionEvaluator);
        return handler;
    }
}
~~~

The `@Bean` method is declared `static` so Spring publishes the expression handler before initializing internal method security configurations. This is an important configuration detail in the modern `@EnableMethodSecurity` model.

If your application already defines a `MethodSecurityExpressionHandler` to configure `RoleHierarchy`, a trust resolver, or other customizations, merge the settings into **a single handler**. Do not register multiple beans of the same type assuming Spring will automatically combine their settings.

Without a custom evaluator configured, Spring Security uses a default evaluator that denies all permissions for `hasPermission`. That is safe-by-default behavior; do not assume merely creating a `@Component implements PermissionEvaluator` replaces the default evaluator.

### 5.3. Using `hasPermission` in a Service

~~~java
// DocumentService.java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class DocumentService {

    private final DocumentRepository repository;

    public DocumentService(DocumentRepository repository) {
        this.repository = repository;
    }

    @PreAuthorize(
        "@documentAccess.can(authentication, #documentId, 'READ')"
    )
    public Document readWithBean(String documentId) {
        return repository.findById(documentId);
    }

    @PreAuthorize(
        "hasPermission(#documentId, 'Document', 'READ')"
    )
    public Document readWithPermissionEvaluator(String documentId) {
        return repository.findById(documentId);
    }

    @PreAuthorize(
        "hasPermission(#document, 'READ')"
    )
    public Document readLoadedDocument(Document document) {
        // Call only from internal flows that loaded/verified the object from the server.
        return document;
    }
}
~~~

The first two methods express the same policy via different extension points. `readWithBean` invokes a named bean in SpEL; `readWithPermissionEvaluator` invokes the standard strategy via `hasPermission`. `readLoadedDocument` illustrates the object overload and should not be exposed directly as an endpoint accepting arbitrary DTOs.

## 6. Choosing a Helper Bean or `PermissionEvaluator`?

| Criterion | Helper bean in SpEL | `PermissionEvaluator` |
|---|---|---|
| Invocation syntax | `@documentAccess.can(...)` | `hasPermission(...)` |
| Extension point | Any Java bean | Standard Spring Security strategy |
| Best suited for | Custom business policies, multiple conditions | Domain object permissions by permission name |
| Reusability | Callable from many annotations or services | Reusable across expressions using `hasPermission` |
| Configuration | Register bean and invoke from SpEL | Requires configuring `MethodSecurityExpressionHandler` |
| Testing | Unit test bean and integration test method security | Unit test both overloads and integration test `hasPermission` |
| Common risk | SpEL expressions become hard to read if overloaded with logic | Forgetting to register evaluator or mishandling `targetType`/`permission` |

**Choose a helper bean** when policies carry specific business semantics, such as `canApproveInvoice`, `canReadDocument`, or `belongsToTenant`. Method names make expressions readable and Java classes are easy to test.

**Choose `PermissionEvaluator`** when the application has a uniform permission model across many domain objects and wants expressions like `hasPermission(target, permission)`. This fits especially well when integrating Spring Security ACL or a dedicated permission store.

The two approaches are not mutually exclusive. This example has both call `DocumentPermissionPolicy` to avoid maintaining two divergent copies of the logic. In a real project, pick one primary call site per policy so readers know where to edit when permission rules change.

## 7. Testing Policies and Method Security with `@WithMockUser`

### 7.1. Testing the Policy Bean Directly

Because `DocumentPermissionPolicy` is a plain Java class, it can be unit tested independently of SpEL. Example using `TestingAuthenticationToken`:

~~~java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.TestingAuthenticationToken;
import org.springframework.security.core.Authentication;

class DocumentPermissionPolicyTest {

    private final DocumentRepository repository = new DocumentRepository();
    private final DocumentPermissionPolicy policy =
        new DocumentPermissionPolicy(repository);

    @Test
    void ownerWithReadAuthorityCanRead() {
        Authentication alice = new TestingAuthenticationToken(
            "alice", "password", "document:read"
        );

        assertTrue(policy.isAllowed(
            alice, "doc-1", "Document", "READ"
        ));
    }

    @Test
    void anotherUserCannotReadDocument() {
        Authentication bob = new TestingAuthenticationToken(
            "bob", "password", "document:read"
        );

        assertFalse(policy.isAllowed(
            bob, "doc-1", "Document", "READ"
        ));
    }

    @Test
    void unknownDocumentIsDenied() {
        Authentication alice = new TestingAuthenticationToken(
            "alice", "password", "document:read"
        );

        assertFalse(policy.isAllowed(
            alice, "missing", "Document", "READ"
        ));
    }
}
~~~

`TestingAuthenticationToken` here merely constructs an `Authentication` for unit tests. It does not check passwords or real authentication flows. For the method security tests in the next section, `@WithMockUser` populates `SecurityContext` via Spring Security Test.

### 7.2. Testing the Real Service Through the Spring Proxy

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.test.context.support.WithMockUser;

@SpringBootTest
class DocumentObjectAuthorizationTest {

    @Autowired
    DocumentService documents;

    @Autowired
    DocumentRepository repository;

    @Test
    @WithMockUser(username = "alice", authorities = "document:read")
    void ownerCanReadThroughHelperBean() {
        assertEquals(
            "doc-1",
            documents.readWithBean("doc-1").getId()
        );
    }

    @Test
    @WithMockUser(username = "alice", authorities = "document:read")
    void ownerCanReadThroughPermissionEvaluator() {
        assertEquals(
            "doc-1",
            documents.readWithPermissionEvaluator("doc-1").getId()
        );
    }

    @Test
    @WithMockUser(username = "bob", authorities = "document:read")
    void nonOwnerIsDeniedByHelperBean() {
        assertThrows(AccessDeniedException.class,
            () -> documents.readWithBean("doc-1"));
    }

    @Test
    @WithMockUser(username = "bob", authorities = "document:read")
    void nonOwnerIsDeniedByPermissionEvaluator() {
        assertThrows(AccessDeniedException.class,
            () -> documents.readWithPermissionEvaluator("doc-1"));
    }

    @Test
    @WithMockUser(username = "alice", authorities = "document:write")
    void ownerWithoutReadAuthorityIsDenied() {
        assertThrows(AccessDeniedException.class,
            () -> documents.readWithPermissionEvaluator("doc-1"));
    }

    @Test
    @WithMockUser(username = "admin", roles = "ADMIN")
    void adminCanReadAnotherUsersDocument() {
        assertEquals(
            "doc-2",
            documents.readWithPermissionEvaluator("doc-2").getId()
        );
    }

    @Test
    @WithMockUser(username = "bob", authorities = "document:read")
    void loadedObjectOverloadChecksTrustedDomainObject() {
        Document document = repository.findById("doc-2");

        assertEquals(
            "doc-2",
            documents.readLoadedDocument(document).getId()
        );
    }

    @Test
    @WithMockUser(username = "alice", authorities = "document:read")
    void loadedObjectOverloadRejectsDifferentOwner() {
        Document document = repository.findById("doc-2");

        assertThrows(AccessDeniedException.class,
            () -> documents.readLoadedDocument(document));
    }
}
~~~

These tests require `@EnableMethodSecurity`, `DocumentPermissionEvaluator`, and `MethodSecurityExpressionHandler` to be loaded in the Spring context. They invoke the injected `DocumentService` rather than calling `new`; thus the method-security proxy genuinely evaluates the annotations.

Cases proven:

- Alice with `document:read` reads `doc-1` through both the helper bean and the evaluator.
- Bob with the same authority does not own `doc-1` and is denied.
- Alice with `document:write` but missing `document:read` cannot read.
- `ROLE_ADMIN` is permitted to read Bob's document under the illustrative rules.
- The object overload lets Bob read his own `doc-2` object and denies Alice from reading that same object.

If the handler bean is omitted or `PermissionEvaluator` is not registered, tests using `hasPermission` must fail; this is a vital negative check to catch a forgotten evaluator setup.

### 7.3. Testing Both Overloads of the Evaluator

Add direct unit tests for `DocumentPermissionEvaluator` to verify:

- `null` objects are denied.
- Non-`Document` objects are denied.
- `null` `targetId` is denied.
- `targetType` other than `Document` is denied.
- Permissions outside `READ`/`WRITE` are denied.
- Principals who are neither the owner nor `ROLE_ADMIN` are denied.

These cases prevent bugs from invalid expressions or unexpected inputs. Do not test only the admin happy path, because admin privileges can mask a broken ownership check.

## 8. Testing Over HTTP with `MockMvc`

The controller simply passes the ID from the URL to the service. The service remains responsible for ownership-based authorization.

~~~java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/documents")
public class DocumentController {

    private final DocumentService documents;

    public DocumentController(DocumentService documents) {
        this.documents = documents;
    }

    @GetMapping("/{id}/bean")
    public Document readWithBean(@PathVariable String id) {
        return documents.readWithBean(id);
    }

    @GetMapping("/{id}/evaluator")
    public Document readWithEvaluator(@PathVariable String id) {
        return documents.readWithPermissionEvaluator(id);
    }
}
~~~

To isolate method authorization in this exercise, allow requests to reach the controller and use a request post-processor to supply a mock principal:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class DemoHttpSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .anyRequest().permitAll())
            .build();
    }
}
~~~

`MockMvc` test with Spring Boot 3.x:

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class DocumentObjectAuthorizationHttpTest {

    @Autowired
    MockMvc mvc;

    @Test
    void ownerCanReadWithPermissionEvaluator() throws Exception {
        mvc.perform(get("/documents/doc-1/evaluator")
                .with(user("alice").authorities(
                    new SimpleGrantedAuthority("document:read"))))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.id").value("doc-1"));
    }

    @Test
    void anotherUserGetsForbidden() throws Exception {
        mvc.perform(get("/documents/doc-1/evaluator")
                .with(user("bob").authorities(
                    new SimpleGrantedAuthority("document:read"))))
            .andExpect(status().isForbidden());
    }

    @Test
    void ownerCanReadWithHelperBean() throws Exception {
        mvc.perform(get("/documents/doc-1/bean")
                .with(user("alice").authorities(
                    new SimpleGrantedAuthority("document:read"))))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.owner").value("alice"));
    }
}
~~~

These assertions assume the filter chain lets requests reach the controller, the controller calls the real service, and method-security configuration is loaded. Global `permitAll()` is only for isolating method security in this lesson; real applications still need authentication and proper URL rules. With form login, HTTP Basic, or bearer tokens, unauthenticated responses may differ.

Do not use `@WebMvcTest` with a mocked `DocumentService` and claim `PermissionEvaluator` works. Such a slice test only proves the controller calls the mock. To verify object-level authorization, invoke the real service bean in `@SpringBootTest` and use `MockMvc` as an additional check on the request path.

## 9. ACL: When Fine-Grained Per-Object Permissions Are Needed

If each document has multiple principals or groups with different permissions, a simple owner + authority policy may no longer suffice. For example:

- Alice can READ and WRITE `doc-1`.
- Bob can only READ `doc-1`.
- The `auditors` group can READ multiple documents.
- Some permissions are inherited from a parent container or folder.

This problem fits an **Access Control List (ACL)**. Spring Security ACL provides a model storing relationships among objects, SIDs (principals or authorities), and permissions. `AclPermissionEvaluator` implements `PermissionEvaluator` so `hasPermission` expressions query the ACL store.

At the configuration level, the ACL evaluator is also attached to `MethodSecurityExpressionHandler`:

~~~java
@EnableMethodSecurity
@Configuration
public class AclMethodSecurityConfig {

    @Bean
    static MethodSecurityExpressionHandler expressionHandler(
            AclPermissionEvaluator aclPermissionEvaluator) {

        DefaultMethodSecurityExpressionHandler handler =
            new DefaultMethodSecurityExpressionHandler();

        handler.setPermissionEvaluator(aclPermissionEvaluator);
        return handler;
    }
}
~~~

Then the service can be written as:

~~~java
@PreAuthorize("hasPermission(#documentId, 'Document', 'READ')")
public Document read(String documentId) {
    return repository.findById(documentId);
}
~~~

In this case, `AclPermissionEvaluator` looks up permissions from `AclService` and the corresponding ACL setup. Merely creating the evaluator without configuring ACL persistence, object identities, SID strategies, permission mappings, and required schemas does not yield a working ACL system.

Do not introduce ACL into a small application that only needs ownership and two permissions (`READ`/`WRITE`). A policy bean or custom `PermissionEvaluator` is usually simpler. Choose ACL when you genuinely need data-level permission relationships across many objects.

## 10. WebFlux: Using a Policy Bean Returning `Mono<Boolean>`

`PermissionEvaluator` exposes two synchronous methods returning `boolean`. If an implementation calls a blocking repository, it can block the event loop in a Reactive application. Therefore, do not copy a synchronous evaluator with blocking queries directly into WebFlux.

Spring Security Reactive supports beans in SpEL returning `Mono<Boolean>` to integrate authorization decisions into the Reactor pipeline. You can read `Authentication` from `ReactiveSecurityContextHolder` inside the publisher:

~~~java
// ReactiveDocumentRepository.java
import reactor.core.publisher.Mono;

public interface ReactiveDocumentRepository {
    Mono<Document> findById(String id);
}
~~~

Reactive policy:

~~~java
import org.springframework.security.authentication.AnonymousAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.stereotype.Component;

import reactor.core.publisher.Mono;

@Component("reactiveDocumentAccess")
public class ReactiveDocumentAccess {

    private final ReactiveDocumentRepository documents;

    public ReactiveDocumentAccess(ReactiveDocumentRepository documents) {
        this.documents = documents;
    }

    public Mono<Boolean> canRead(String documentId) {
        return ReactiveSecurityContextHolder.getContext()
            .flatMap(context -> Mono.justOrEmpty(context.getAuthentication()))
            .filter(this::isValidPrincipal)
            .flatMap(authentication ->
                documents.findById(documentId)
                    .map(document ->
                        document.getOwner().equals(authentication.getName())
                        && hasAuthority(authentication, "document:read")
                    )
            )
            .defaultIfEmpty(false);
    }

    private boolean isValidPrincipal(Authentication authentication) {
        return authentication != null
            && authentication.isAuthenticated()
            && !(authentication instanceof AnonymousAuthenticationToken);
    }

    private boolean hasAuthority(Authentication authentication, String expected) {
        return authentication.getAuthorities().stream()
            .anyMatch(authority -> expected.equals(authority.getAuthority()));
    }
}
~~~

Reactive service:

~~~java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Mono;

@Service
public class ReactiveDocumentService {

    private final ReactiveDocumentRepository documents;

    public ReactiveDocumentService(ReactiveDocumentRepository documents) {
        this.documents = documents;
    }

    @PreAuthorize("@reactiveDocumentAccess.canRead(#documentId)")
    public Mono<Document> read(String documentId) {
        return documents.findById(documentId);
    }
}
~~~

WebFlux configuration:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableReactiveMethodSecurity;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
@EnableReactiveMethodSecurity
public class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchange -> exchange
                .anyExchange().permitAll())
            .build();
    }
}
~~~

In the example, `reactiveDocumentAccess` returns `Mono<Boolean>`, and Spring Security Reactive evaluates the result within Reactor Context. Never call `block()` inside a policy; use a Reactive Repository/WebClient and keep the entire data flow reactive.

The `WebTestClient` test requires a WebFlux controller calling `ReactiveDocumentService.read(id)`, an application context loading the configuration above, and the test security configurer:

~~~java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest
class ReactiveDocumentAuthorizationTest {

    @Autowired
    ApplicationContext context;

    WebTestClient client;

    @BeforeEach
    void setUp() {
        client = WebTestClient.bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient()
            .build();
    }

    @Test
    void ownerCanRead() {
        client.mutateWith(mockUser("alice").authorities(
                new SimpleGrantedAuthority("document:read")))
            .get().uri("/reactive/documents/doc-1")
            .exchange()
            .expectStatus().isOk();
    }

    @Test
    void nonOwnerIsDenied() {
        client.mutateWith(mockUser("bob").authorities(
                new SimpleGrantedAuthority("document:read")))
            .get().uri("/reactive/documents/doc-1")
            .exchange()
            .expectStatus().isForbidden();
    }
}
~~~

This is an integration template: the project needs a `ReactiveDocumentController` with `GET /reactive/documents/{id}`, a reactive repository returning `doc-1` owned by `alice`, and the WebFlux configuration above. `WebTestClient` subscribes to the publisher so the authorization decision is observed. For pure service tests, use `StepVerifier` and populate the corresponding Reactor `SecurityContext`.

**Key limitation:** `PermissionEvaluator` is a synchronous API and is not an automatic adapter for a Reactive Repository. In WebFlux, use a custom bean returning `Mono<Boolean>` as shown above or a `ReactiveAuthorizationManager` when more complex policies are needed. Never call blocking repositories from SpEL just to reuse a Servlet evaluator.

## 11. Common Errors and How to Handle Them

| Symptom | Possible cause | How to handle |
|---|---|---|
| `hasPermission` always denies even though a `@Component PermissionEvaluator` exists. | Evaluator was not attached to `MethodSecurityExpressionHandler`. | Register `DefaultMethodSecurityExpressionHandler` and call `setPermissionEvaluator`. |
| Spring ignores the custom expression handler. | Handler was published too late or multiple competing handlers exist. | Declare the bean `static`; combine role hierarchy and evaluator into one handler. |
| SpEL bean is not found. | Bean name in the annotation does not match the component name. | Use `@Component("documentAccess")` and invoke `@documentAccess`. |
| Authorized owner is still denied. | `Authentication.name` differs from `owner`, or authority string does not match. | Check username and `GrantedAuthority` in tests. |
| Non-owner can read. | Policy trusts client-sent owner or skips ownership checks. | Load owner from a server-side repository and write cross-principal tests with the same authority. |
| Unrecognized permission is granted. | Evaluator converts arbitrary permission objects with `toString` or defaults to allow. | Accept only defined `READ`/`WRITE` values; return `false` for everything else. |
| Wrong `targetType` is still processed. | Evaluator does not check object type. | Compare `targetType` against supported types before querying. |
| `null` object causes SpEL error. | Expression or evaluator does not handle `null`. | Reject `null` inside the evaluator/policy; consider explicit null guards in expressions. |
| Admin accidentally crosses tenant boundaries. | Admin override rule is written too broadly. | Clarify whether tenant is a strict boundary or admin has system-wide access; test both. |
| Direct service test sees no `AccessDeniedException`. | Service created with `new` or self-invocation bypassed the proxy. | Inject the bean from Spring context and call via the proxied bean. |
| `MockMvc` returns 403 without running the policy. | Filter chain or CSRF blocked the request before the method. | Pair direct service tests with HTTP requests; inspect URL/CSRF configuration. |
| WebFlux blocks or loses authentication. | Policy calls a blocking repository or reads `SecurityContext` from Servlet `ThreadLocal`. | Use a Reactive Repository, `ReactiveSecurityContextHolder`, and `Mono<Boolean>`. |
| Nonexistent data is permitted. | Policy treats lookup failure as allow or skips null checks. | Enforce fail-closed behavior for missing IDs/targets. |

## 12. Practice Exercises and Completion Criteria

1. Create `DocumentRepository` containing `doc-1` for Alice and `doc-2` for Bob. Build `DocumentPermissionPolicy` with `READ`/`WRITE` permissions and the `ROLE_ADMIN` rule described above.
2. Create the `DocumentAccess` bean and use `@PreAuthorize("@documentAccess.can(authentication, #documentId, 'READ')")`. Verify Alice is allowed and Bob is denied.
3. Implement `DocumentPermissionEvaluator` with both overloads: loaded object and ID + `targetType`. Reject `null`, unsupported `targetType`, and invalid permissions.
4. Register the evaluator via a `static` `MethodSecurityExpressionHandler` bean. Try removing the configuration to observe `hasPermission` denying by default.
5. Use `@PreAuthorize("hasPermission(#documentId, 'Document', 'READ')")` and verify equivalent behavior to the helper bean.
6. Write `@SpringBootTest` tests with `@WithMockUser` for owner, non-owner, missing authority, and `ROLE_ADMIN`. Call the real service bean so calls go through the proxy.
7. Use `MockMvc` to verify 200 for the owner and 403 for a non-owner on endpoints calling the real service.
8. Test the `hasPermission(#document, 'READ')` overload using an object loaded from the server-side repository; never accept arbitrary objects from clients.
9. With WebFlux, create a policy bean returning `Mono<Boolean>` that reads `Authentication` from `ReactiveSecurityContextHolder`, then use `WebTestClient` with `mockUser` to test owner/non-owner cases.
10. If your application requires per-principal/group ACLs across many objects, study `AclPermissionEvaluator` and `AclService`; clarify schema, SID, permission mapping, and caching before implementation.

**Completion criteria:** The test suite must prove that an owner with the right authority is allowed, another user with the same authority is denied, an owner lacking the authority is denied, and admin privileges obey their defined scope. Both helper beans and `PermissionEvaluator` must be tested through the Spring method-security proxy; HTTP tests must go through the real controller. In Reactive, decisions must run inside Reactor Context using non-blocking publishers.

## References

- [Spring Security 6.5 — Method Security](https://docs.spring.io/spring-security/reference/6.5/servlet/authorization/method-security.html)
- [Spring Security 6.5.11 — PermissionEvaluator API](https://docs.spring.io/spring-security/reference/6.5/api/java/org/springframework/security/access/PermissionEvaluator.html)
- [Spring Security 6.5 — Domain Object Security (ACLs)](https://docs.spring.io/spring-security/reference/6.5/servlet/authorization/acls.html)
- [Spring Security 6.5 — Reactive Method Security](https://docs.spring.io/spring-security/reference/6.5/reactive/authorization/method.html)
