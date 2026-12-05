# SpEL Expressions, Parameter Names, and the -parameters Compiler Option

## 1. Why Do Parameter Names Affect Authorization Decisions?

In the **Method Security** chapter of the **SPRING_SECURITY_TESTING** module, learners verify authentication, authorization, and real HTTP protection using `spring-security-test` on Servlet and Reactive applications. Many policies depend not only on the caller's roles or authorities, but also on the **specific arguments** passed to the service.

For example, a user with the `document:read` authority may only read documents belonging to their tenant; a user with `invoice:approve` may only approve invoices belonging to an authorized branch. To write policies close to business rules, we want SpEL expressions to reference parameters like `#documentId`, `#tenantId`, or `#invoice`.

Spring Security needs to know parameter names at runtime to bind those variables. Names in source code are not always automatically retained in bytecode. Depending on the Spring Framework/Spring Security version and compilation setup, you can use:

- Parameter names recorded into metadata via the `javac -parameters` option.
- Spring Security's `@P` annotation to name a parameter explicitly.
- Spring Data's `@Param` annotation when that library is on the classpath.
- Positional aliases such as `#p0` and `#a0` when parameter names are not required.

After this lesson, you will be able to:

- Understand how `DefaultSecurityParameterNameDiscoverer` discovers parameter names for method security expressions.
- Configure Maven or Gradle to compile with `-parameters`.
- Use `@P` and Spring Data's `@Param` when explicit naming is needed, including on interfaces.
- Distinguish parameter names, parameter positions, and special variables such as `authentication`, `principal`, `returnObject`, and `filterObject`.
- Test expressions with `@WithMockUser`, `MockMvc`, and `WebTestClient`.
- Diagnose failures after upgrading to Spring Framework 6.1+, where debug symbols are no longer a fallback for parameter name discovery.

> **Version scope:** The main examples use Spring Security 6.5.x, Spring Framework 6.2.x, and Spring Boot 3.x. Spring Framework 6.1 removed `LocalVariableTableParameterNameDiscoverer`, so when expressions reference parameter names without a naming annotation, compile with `-parameters`. In Spring Security 7.1, the old `P` annotation in `org.springframework.security.access.method` is deprecated in favor of `org.springframework.security.core.parameters.P`; the sections below highlight the version-specific import difference.

## 2. What Does SpEL See in Method Security?

`@PreAuthorize`, `@PostAuthorize`, `@PreFilter`, and `@PostFilter` use SpEL expressions. Expressions are evaluated within a method invocation context, where Spring Security supplies authentication, arguments, and results.

Example:

~~~java
@PreAuthorize("hasAuthority('document:read') and #documentId != null")
public DocumentView read(String documentId) {
    // ...
}
~~~

The expression has two conditions:

1. `Authentication` must contain the exact authority `document:read`.
2. The `#documentId` variable must be non-null.

The `#` prefix before a parameter name is significant: it denotes a variable in `EvaluationContext`. If Spring Security cannot resolve the name `documentId` from metadata or an annotation, the expression cannot use that name as expected.

Common variables and objects:

| Syntax | Meaning |
|---|---|
| `#documentId` | Value of the parameter named `documentId`, if that name is discovered. |
| `#p0` | First parameter by position, zero-based index. |
| `#a0` | Positional alias for the first parameter; equivalent to `#p0` in this context. |
| `authentication` | Current `Authentication` object. |
| `principal` | Principal associated with `Authentication`. |
| `returnObject` | Return value used in `@PostAuthorize`. |
| `filterObject` | Current element evaluated in `@PreFilter`/`@PostFilter`. |
| `@documentPolicy` | Spring bean named `documentPolicy`, whose methods can be called in SpEL. |

Not every variable is valid in every annotation. For instance, `returnObject` only makes sense during post-authorization; `filterObject` is used when filtering elements. Method parameter names are used when the expression needs to inspect inputs.

A few brief examples:

~~~java
// Based on the parameter named documentId.
@PreAuthorize("hasAuthority('document:read') and #documentId != null")

// Based on the first parameter, independent of bytecode names.
@PreAuthorize("@documentPolicy.canRead(authentication, #p0)")

// Based on both parameters by name.
@PreAuthorize("#tenantId == authentication.name and #operation == 'READ'")

// Combining input parameter and returned object.
@PostAuthorize("returnObject.owner == #username")
~~~

SpEL is part of security configuration, not a place to concatenate arbitrary request strings. Never construct expressions by interpolating client-supplied data into a SpEL string for evaluation; keep expressions static in annotations or under controlled configuration.

## 3. How Does Spring Security Discover Parameter Names?

Spring Security uses **`DefaultSecurityParameterNameDiscoverer`** to resolve parameter names for method security. In Spring Security 6.5, the documentation describes the main strategies in order:

1. If a parameter carries Spring Security's `@P` annotation, the annotation's value is used as the parameter name.
2. If Spring Data's `@Param` annotation is present on the parameter, the annotation's value is used.
3. If the code was compiled with `-parameters`, Spring uses the Java reflection API to read parameter names. This works for both classes and interfaces.
4. In older supported framework combinations, parameter names could be read from debug symbols. However, Spring Framework 6.1 removed `LocalVariableTableParameterNameDiscoverer`; therefore do not rely on debug symbols as a fallback for Spring Framework 6.1+ applications.

You can visualize this as:

~~~mermaid
flowchart TD
    A["Method Security needs parameter name"] --> B{"Is @P on parameter?"}
    B -- "Yes" --> C["Use name in @P"]
    B -- "No" --> D{"Is Spring Data @Param present?"}
    D -- "Yes" --> E["Use name in @Param"]
    D -- "No" --> F{"Does bytecode have -parameters?"}
    F -- "Yes" --> G["Read name via Java reflection"]
    F -- "No" --> H["Older versions may try debug symbols"]
    H --> I["Spring Framework 6.1+ removed LVT fallback"]
~~~

**Practical recommendation:** For Spring Framework 6.1 and later, enable `-parameters` on Java modules whose method security expressions reference parameter names. If you want expression names to remain stable across Java variable renames or when declaring methods on interfaces, use `@P` on referenced parameters.

Do not confuse an IDE displaying variable names in a debugger with Java reflection being able to read parameter names. Debuggers can use separate debug information; Spring Framework 6.1+ requires proper metadata or a supported annotation.

## 4. Enabling the `-parameters` Compiler Option

The `-parameters` option tells the compiler to store parameter names in class-file metadata. At runtime, calling `Parameter.getName()` returns the original name and `Parameter.isNamePresent()` returns `true`.

### 4.1. Maven

With Maven, configure `maven-compiler-plugin`:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <configuration>
                <parameters>true</parameters>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

If the project already manages plugin versions via the Spring Boot parent or `pluginManagement`, there is no need to add a separate version unless required. Crucially, the `parameters` setting must apply to the main source compile phase containing the security-annotated services.

### 4.2. Gradle Kotlin DSL

In `build.gradle.kts`:

~~~kotlin
tasks.withType<JavaCompile>().configureEach {
    options.compilerArgs.add("-parameters")
}
~~~

### 4.3. Gradle Groovy DSL

In `build.gradle`:

~~~groovy
tasks.withType(JavaCompile).configureEach {
    options.compilerArgs.add("-parameters")
}
~~~

Place the configuration in the module containing the protected classes. In a multi-module build, enable the flag in the module containing the services/interfaces with method security annotations; enabling it only in the test module will not add metadata to already-compiled service classes.

After changing compiler options, recompile the relevant classes to generate updated metadata. With incremental builds or stale IDE outputs, run a clean build appropriate to the project to avoid testing old bytecode.

### 4.4. Checking Metadata at Runtime

You can inspect it with Java reflection:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.lang.reflect.Method;
import java.lang.reflect.Parameter;

import org.junit.jupiter.api.Test;

class ParameterMetadataTest {

    @Test
    void compilerPreservesMethodParameterNames() throws Exception {
        Method method = DocumentService.class
            .getMethod("readByName", String.class);

        Parameter parameter = method.getParameters()[0];

        assertTrue(parameter.isNamePresent());
        assertEquals("documentId", parameter.getName());
    }
}
~~~

This test only checks whether bytecode stores the name. It does not prove SpEL or method security actually used that name. To prove the full path, write a test invoking the real Spring bean and confirming the expression allows valid arguments and denies invalid ones.

## 5. Using `@P` for Explicit Naming

Spring Security's `@P` annotation lets you assign an explicit alias to a parameter. This is useful when:

- You cannot control compiler flags of a module or library.
- A method is declared on an interface that needs stable parameter names.
- You want to keep Java variable names different from names used in policies.
- You want expressions decoupled from Java variable refactoring.

### 5.1. Imports by Spring Security Version

With Spring Security 6.5.x, use:

~~~java
import org.springframework.security.access.method.P;
~~~

Example:

~~~java
import org.springframework.security.access.method.P;
import org.springframework.security.access.prepost.PreAuthorize;

@PreAuthorize("hasAuthority('document:read') and #id != null")
public DocumentView read(@P("id") String documentId) {
    // ...
}
~~~

In the expression, the name used is `#id`, even though the Java variable is `documentId`.

With Spring Security 7.1, `org.springframework.security.access.method.P` is deprecated; use the new package:

~~~java
import org.springframework.security.core.parameters.P;
~~~

The annotation serves the same purpose:

~~~java
@PreAuthorize("hasAuthority('document:read') and #id != null")
public DocumentView read(@P("id") String documentId) {
    // ...
}
~~~

When upgrading a project, do not blindly change imports if the actual version on the classpath does not yet provide the new class. Follow the Javadoc of the exact Spring Security artifact in use.

### 5.2. Multiple Parameters Requiring Explicit Names

If an expression references multiple parameters, assign an alias to every parameter used:

~~~java
// Import P from the package matching your Spring Security version.
@PreAuthorize(
    "hasAuthority('document:read') and " +
    "#tenant == authentication.name and " +
    "#documentId != null"
)
public DocumentView read(
        @P("tenant") String tenantId,
        @P("documentId") String id) {
    // ...
}
~~~

In the example, the expression names are `tenant` and `documentId`; the Java variables are `tenantId` and `id`. Aliasing makes the contract between annotation and method clear.

An important detail: annotation-based discoverers may resolve names for a method based on the supported annotations present. If only one parameter is annotated with `@P` while the expression also references another parameter by name, the unannotated parameter's name may not be discovered as expected. The safe approach is to alias every referenced parameter or use `-parameters` to supply names for the entire method.

## 6. Using Spring Data `@Param` When Spring Data Is Present

If the application already uses Spring Data, `DefaultSecurityParameterNameDiscoverer` also recognizes Spring Data's `@Param` annotation:

~~~java
import org.springframework.data.repository.query.Param;
import org.springframework.security.access.prepost.PreAuthorize;

@PreAuthorize("#owner == authentication.name")
Document findContactByOwner(@Param("owner") String ownerName);
~~~

In the expression, the name used is `#owner`, even though the Java variable is `ownerName`.

Do not add Spring Data just to get `@Param` if the application does not use it. In a service without Spring Data, `@P` or `-parameters` is the cleaner choice. Avoid accidentally importing a similarly named `Param` annotation from an unrelated library; Spring Security only recognizes parameter-name annotations configured in its discoverer.

## 7. Positional Aliases: `#p0` and `#a0`

When business naming is unnecessary, an expression can access arguments by zero-based index:

~~~java
@PreAuthorize("@documentPolicy.canRead(authentication, #p0)")
public DocumentView read(String id) {
    // ...
}
~~~

Or:

~~~java
@PreAuthorize("@documentPolicy.canRead(authentication, #a0)")
public DocumentView read(String id) {
    // ...
}
~~~

`#p0` and `#a0` both refer to the first parameter. For multi-parameter methods, `#p1`/`#a1` refer to the second parameter and `#p2`/`#a2` to the third.

| Method parameter | Positional alias |
|---|---|
| First parameter | `#p0` or `#a0` |
| Second parameter | `#p1` or `#a1` |
| Third parameter | `#p2` or `#a2` |

The advantage of this approach is that parameter names do not need to be stored in bytecode. The drawback is that the expression is coupled to parameter order; adding or reordering parameters can make the policy hard to read or point to the wrong value. For clear business concepts such as `documentId`, `tenantId`, or `ownerId`, named parameters or `@P` are usually easier to maintain.

Do not use `#p0` to avoid understanding a method's signature. When a method takes several `String` parameters, positional indices make it very easy for readers to mistake which ID is being checked.

## 8. Complete Example: Policy by `documentId`

This example combines a named parameter, `@P`, a policy bean, and direct tests. Ownership data is looked up server-side; never trust an `ownerId` sent by the client.

First, enable method security in the application context:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
public class MethodSecurityConfig {
}
~~~

### 8.1. Model and Policy Bean

~~~java
// DocumentView.java
public class DocumentView {

    private final String id;
    private final String owner;

    public DocumentView(String id, String owner) {
        this.id = id;
        this.owner = owner;
    }

    public String getId() {
        return id;
    }

    public String getOwner() {
        return owner;
    }
}
~~~

~~~java
// DocumentPolicy.java
import java.util.Map;

import org.springframework.security.core.Authentication;
import org.springframework.stereotype.Component;

@Component("documentPolicy")
public class DocumentPolicy {

    private final Map<String, String> ownerByDocument = Map.of(
        "doc-1", "alice",
        "doc-2", "bob"
    );

    public boolean canRead(Authentication authentication, String documentId) {
        if (authentication == null || documentId == null) {
            return false;
        }

        String owner = ownerByDocument.get(documentId);
        return owner != null && owner.equals(authentication.getName());
    }
}
~~~

### 8.2. Service Using `-parameters`

The first method relies on the Java name `documentId` preserved by the compiler flag:

~~~java
// DocumentService.java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class DocumentService {

    @PreAuthorize(
        "hasAuthority('document:read') and " +
        "@documentPolicy.canRead(authentication, #documentId)"
    )
    public DocumentView readByName(String documentId) {
        return new DocumentView(documentId, "alice");
    }
}
~~~

For `#documentId` to work, `DocumentService` must be compiled with `-parameters`. Without that metadata or a naming annotation, Spring Framework 6.1+ cannot extract names from `LocalVariableTable` as older versions did.

### 8.3. Service Using `@P`

The second method names the expression variable independently of the Java variable name:

~~~java
import org.springframework.security.access.method.P;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class ExplicitDocumentService {

    @PreAuthorize(
        "hasAuthority('document:read') and " +
        "@documentPolicy.canRead(authentication, #id)"
    )
    public DocumentView read(@P("id") String rawDocumentKey) {
        return new DocumentView(rawDocumentKey, "alice");
    }
}
~~~

The import above is for Spring Security 6.5.x. If the project uses Spring Security 7.1+, change the import to `org.springframework.security.core.parameters.P`.

In the example, `#id` is the alias declared via `@P("id")`; `rawDocumentKey` is the Java name and does not need to match the alias.

## 9. Testing with `@WithMockUser`

Tests must invoke the Spring-injected service so calls pass through the method-security proxy. The tests below prove the same expression handles both parameters and principals properly.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.test.context.support.WithMockUser;

@SpringBootTest
class DocumentParameterSecurityTest {

    @Autowired
    DocumentService documents;

    @Autowired
    ExplicitDocumentService explicitDocuments;

    @Test
    @WithMockUser(username = "alice", authorities = "document:read")
    void namedParameterAllowsAliceToReadOwnedDocument() {
        DocumentView result = documents.readByName("doc-1");

        assertEquals("doc-1", result.getId());
    }

    @Test
    @WithMockUser(username = "bob", authorities = "document:read")
    void namedParameterDeniesDifferentOwner() {
        assertThrows(AccessDeniedException.class,
            () -> documents.readByName("doc-1"));
    }

    @Test
    @WithMockUser(username = "alice", authorities = "document:write")
    void namedParameterDeniesMissingAuthority() {
        assertThrows(AccessDeniedException.class,
            () -> documents.readByName("doc-1"));
    }

    @Test
    @WithMockUser(username = "alice", authorities = "document:read")
    void explicitAliasAllowsAliceToReadOwnedDocument() {
        DocumentView result = explicitDocuments.read("doc-1");

        assertEquals("doc-1", result.getId());
    }

    @Test
    @WithMockUser(username = "bob", authorities = "document:read")
    void explicitAliasDeniesDifferentOwner() {
        assertThrows(AccessDeniedException.class,
            () -> explicitDocuments.read("doc-1"));
    }
}
~~~

These tests provide two layers of proof:

- The `readByName` tests verify `documentId` is discovered from bytecode compiled with `-parameters`.
- The `ExplicitDocumentService` tests verify the `id` alias supplied by `@P`, independent of the Java variable name `rawDocumentKey`.

If the expression is changed to `#wrongName` or the compiler flag is removed from the service module, the corresponding tests must fail. That tests real configuration rather than just inspecting `build.gradle` or `pom.xml`.

### Testing with Positional Aliases

You can add a method using `#p0`:

~~~java
@PreAuthorize(
    "hasAuthority('document:read') and " +
    "@documentPolicy.canRead(authentication, #p0)"
)
public DocumentView readByPosition(String key) {
    return new DocumentView(key, "alice");
}
~~~

Then use `@WithMockUser(username = "alice", authorities = "document:read")` to invoke `readByPosition("doc-1")` successfully, and principal `bob` to confirm denial. This test demonstrates that `#p0` does not require stored parameter names.

## 10. Using Parameters with `@PostAuthorize`, `@PreFilter`, and `@PostFilter`

Parameter discovery is not limited to `@PreAuthorize`.

### 10.1. `@PostAuthorize`

An expression can combine an input parameter and the return value:

~~~java
@PostAuthorize(
    "returnObject.owner == authentication.name and " +
    "returnObject.id == #documentId"
)
public DocumentView readDocument(String documentId) {
    // ...
}
~~~

Here `returnObject` is the returned value; `#documentId` is the method parameter. The name `documentId` must be discovered via `-parameters`, `@P`, or a corresponding mechanism. To reference by position instead, use `#p0`.

### 10.2. `@PreFilter` and `filterTarget`

When a method takes multiple collections, `filterTarget` identifies which collection to filter:

~~~java
@PreFilter(
    value = "filterObject.owner == authentication.name",
    filterTarget = "documents"
)
public void importDocuments(
        List<Document> documents,
        List<String> labels) {
    // ...
}
~~~

When specifying `documents` in `filterTarget`, Spring must be able to discover that parameter name. Enable `-parameters` or annotate with `@P` matching your version. When annotating parameters on multi-parameter methods, ensure every parameter the framework needs to resolve has a clear name.

### 10.3. `@PostFilter`

`@PreFilter`/`@PostFilter` use `filterObject` for the current element; they do not replace `#documentId` with a parameter variable. However, a method can still reference parameter names inside the expression if the policy needs to combine input arguments with each element:

~~~java
@PostFilter(
    "filterObject.tenantId == #tenantId and " +
    "filterObject.owner == authentication.name"
)
public List<Document> findVisible(String tenantId) {
    // ...
}
~~~

Here `#tenantId` is the method parameter and `filterObject` is the current result element. Both data sources must be checked by the policy; do not assume element filtering automatically protects unrelated data.

## 11. `MockMvc` and `WebTestClient`: Parameters Coming from Requests

In an HTTP request, the controller receives a path variable or request parameter and forwards the value to the service. Parameter discovery happens on the **protected method**, not from variable names in the URL.

Example controller:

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

    @GetMapping("/{id}")
    public DocumentView read(@PathVariable String id) {
        return documents.readByName(id);
    }
}
~~~

`MockMvc` verifies that the service receives the right `id` and the SpEL expression evaluates accurately:

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class DocumentParameterHttpTest {

    @Autowired
    MockMvc mvc;

    @Test
    void ownerCanReadDocument() throws Exception {
        mvc.perform(get("/documents/doc-1")
                .with(user("alice").authorities(
                    new org.springframework.security.core.authority.SimpleGrantedAuthority(
                        "document:read"))))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.id").value("doc-1"));
    }

    @Test
    void anotherUserGetsForbidden() throws Exception {
        mvc.perform(get("/documents/doc-1")
                .with(user("bob").authorities(
                    new org.springframework.security.core.authority.SimpleGrantedAuthority(
                        "document:read"))))
            .andExpect(status().isForbidden());
    }
}
~~~

These statuses assume the HTTP filter chain lets requests reach the controller and the real service has method security enabled. If a URL policy blocks before the controller, a 403 test does not prove the parameter reached the service; pair it with direct service tests.

On WebFlux, the same parameter discovery principles apply to protected methods. Reactive `SecurityContext` propagates via Reactor Context, so use `WebTestClient` with `mockUser` to test requests and subscriptions:

~~~java
import org.springframework.security.access.method.P;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Mono;

@Service
public class ReactiveDocumentService {

    @PreAuthorize(
        "hasAuthority('document:read') and " +
        "@documentPolicy.canRead(authentication, #documentId)"
    )
    public Mono<DocumentView> read(@P("documentId") String id) {
        return Mono.just(new DocumentView(id, "alice"));
    }
}
~~~

In the Reactive example for Spring Security 6.5.x, import `@P` from `org.springframework.security.access.method.P`. When using Spring Security 7.1+, use the new package `org.springframework.security.core.parameters.P`. The `WebTestClient` test requires a WebFlux controller calling `ReactiveDocumentService` and a matching `SecurityWebFilterChain`; use `mockUser("alice").authorities(...)` for the allowed case and `mockUser("bob")` for the denied case.

Minimal configuration and controller example for a separate WebFlux application:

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
    SecurityWebFilterChain webFilterChain(ServerHttpSecurity http) {
        return http.authorizeExchange(exchange -> exchange
            .anyExchange().permitAll()).build();
    }
}
~~~

~~~java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
public class ReactiveDocumentController {

    private final ReactiveDocumentService documents;

    public ReactiveDocumentController(ReactiveDocumentService documents) {
        this.documents = documents;
    }

    @GetMapping("/reactive/documents/{id}")
    public Mono<DocumentView> read(@PathVariable String id) {
        return documents.read(id);
    }
}
~~~

`WebTestClient` integration test:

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
class ReactiveDocumentParameterTest {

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
            .expectStatus().isOk()
            .expectBody()
            .jsonPath("$.id").isEqualTo("doc-1");
    }

    @Test
    void anotherUserIsDenied() {
        client.mutateWith(mockUser("bob").authorities(
                new SimpleGrantedAuthority("document:read")))
            .get().uri("/reactive/documents/doc-1")
            .exchange()
            .expectStatus().isForbidden();
    }
}
~~~

Here `permitAll()` only lets requests reach the controller to isolate method authorization for the lesson; it does not bypass `@EnableReactiveMethodSecurity`. Real applications need a `SecurityWebFilterChain` matching their own requirements.

Do not call a `Mono` and leave it unsubscribed in direct tests: the publisher must be subscribed to so Reactive method security runs within the proper Reactor Context. `WebTestClient` subscribes automatically on `exchange`; pure service tests can use `StepVerifier` with a test security context.

## 12. Common Errors and How to Diagnose Them

| Symptom | Cause | How to fix |
|---|---|---|
| `#documentId` does not evaluate as expected. | Bytecode lacks parameter names and the method has no naming annotation. | Enable `-parameters` or use `@P`/`@Param`. |
| Project worked on an older framework but fails after upgrading to Spring Framework 6.1. | Project relied on debug symbols/`LocalVariableTableParameterNameDiscoverer`. | Compile with `-parameters`; do not rely on the removed LVT fallback. |
| Reflection returns `arg0` instead of `documentId`. | `Parameter.isNamePresent()` is `false`. | Check compiler options on the module containing the service and recompile classes. |
| `@P` import does not exist after upgrading Spring Security. | Annotation package changed/deprecated by version. | Spring Security 6.5 uses `org.springframework.security.access.method.P`; Spring Security 7.1 uses `org.springframework.security.core.parameters.P`. |
| One parameter has `@P`, yet another parameter's name is not found. | `AnnotationParameterNameDiscoverer` may only return names for annotated parameters. | Place `@P` on every referenced parameter or use `-parameters` for the whole method. |
| `#p0` works while `#documentId` fails. | Positional aliases need no name metadata; `documentId` was not discovered. | Enable `-parameters` or add an explicit alias. |
| `#p1` points to the wrong data. | Parameter indices are zero-based or the method signature changed. | Verify parameter order; prefer named aliases when a method has multiple parameters of the same type. |
| `@WithMockUser` test allows even an invalid ID. | Test is not calling the Spring-proxied bean, policy bean wrongly returns `true`, or expression uses the wrong parameter. | Inject the real service, add negative tests, and check the policy bean. |
| `MockMvc` test returns 403 even when the method allows access. | URL rule or CSRF blocks the request before reaching the service. | Inspect the filter chain and call the service directly to isolate SpEL. |
| JWT test has authentication, yet policy denies access. | Principal name or authorities in the token differ from test assumptions. | Inspect actual `Authentication#getName` and `GrantedAuthority` values; mock the exact data needed. |
| Interface method does not discover names from debug symbols. | Interfaces do not carry an implementation's `LocalVariableTable`, and newer frameworks removed LVT fallback. | Use `-parameters` or `@P` on the interface/method. |

When an expression errors out, investigate in order: check the method signature, verify the variable name used in the expression, confirm the version-appropriate `@P` import, verify compiler options were applied, and confirm the test calls the bean through the Spring proxy. Never change an expression to an arbitrary variable just to make a test green without knowing what value that variable references.

## 13. Practice Exercises and Completion Criteria

1. Create a method with `@PreAuthorize` referencing `#documentId`. Run a reflection test to check `Parameter.isNamePresent()` and the actual parameter name.
2. Enable `-parameters` in Maven or Gradle. Recompile the module containing the service and prove that tests referencing `documentId` work.
3. Create a method using `@P("id")` with a Java variable named `rawDocumentKey`. Prove the `#id` expression still works.
4. If your project uses Spring Data, try `@Param("owner")` and verify Spring Security discovers the name `owner`.
5. Try `#p0` and `#a0` on a method compiled without `-parameters`. Compare with `#documentId` and explain why positional aliases still work.
6. Create a method with two parameters referenced in the same expression. Use `@P` on each parameter or `-parameters`; verify that annotating a single parameter does not cause the other parameter's name to go missing.
7. Create a `MockMvc` endpoint passing a path variable into the service and verify a user with `document:read` can read `doc-1` while others are denied.
8. On WebFlux, use `ReactiveDocumentService` and `WebTestClient` with `mockUser` to verify expressions referencing `documentId` within Reactor Context.
9. Upgrade an experimental branch from an older framework to Spring Framework 6.1+, remove reliance on debug symbols, and verify the fix with `-parameters` or `@P`.

**Completion criteria:** Learners can explain how Spring Security discovers parameter names, properly configure `-parameters` on the module compiling the service, use `@P`/`@Param` or `#p0`/`#a0` when appropriate, and prove SpEL expressions allow/deny based on the exact input values using tests against real Spring beans.

## References

- [Spring Security 6.5 — Method Security: Using Method Parameters](https://docs.spring.io/spring-security/reference/6.5/servlet/authorization/method-security.html)
- [Spring Security 6.5 — DefaultSecurityParameterNameDiscoverer API](https://docs.spring.io/spring-security/reference/6.5/api/java/org/springframework/security/core/parameters/DefaultSecurityParameterNameDiscoverer.html)
- [Spring Security 6.5 — AnnotationParameterNameDiscoverer API](https://docs.spring.io/spring-security/reference/6.5/api/java/org/springframework/security/core/parameters/AnnotationParameterNameDiscoverer.html)
- [Spring Security 6.5 — Migrating to Spring Security 7: Compile With -parameters](https://docs.spring.io/spring-security/reference/6.5/migration-7/authorization.html)
- [Spring Framework 6.2 — MethodBasedEvaluationContext API](https://docs.spring.io/spring-framework/docs/6.2.15/javadoc-api/org/springframework/context/expression/MethodBasedEvaluationContext.html)
- [Spring Security 7.1 — P annotation API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/access/method/P.html)
