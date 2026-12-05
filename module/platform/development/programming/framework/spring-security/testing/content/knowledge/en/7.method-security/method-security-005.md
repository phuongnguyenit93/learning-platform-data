# @PreFilter, @PostFilter, and Retained or Removed Data

## 1. The Problem: One Call Processing Multiple Objects with Different Permissions

In the **Method Security** chapter of the **SPRING_SECURITY_TESTING** module, learners verify authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive applications. Beyond deciding whether a call is allowed to run, an application sometimes needs to filter individual elements in a dataset.

For instance, a user submits a list of documents for batch processing. Some documents belong to that user, while others belong to someone else. Or a service queries multiple documents and only a subset may be shown to the current principal. When a policy needs to **keep valid elements and remove invalid ones**, Spring Security provides:

- **`@PreFilter`**: evaluates each element of a collection parameter before the method body runs.
- **`@PostFilter`**: evaluates each element of the return value after the method body has executed.

Both annotations filter using SpEL expressions. The **`filterObject`** variable represents the element currently being evaluated; expressions typically use **`authentication.name`**, authorities, or a policy bean call.

After this lesson, you will be able to:

- Distinguish input/output element filtering from whole-invocation authorization checks.
- Write **`@PreFilter`** for input collections and specify **`filterTarget`** when there are multiple collection parameters.
- Write **`@PostFilter`** for returned collections and understand how **`Map.Entry`**, arrays, and streams are handled.
- Test retained data, removed data, empty sets, and multiple principals using **`@WithMockUser`**.
- Use `MockMvc` and `WebTestClient` to verify HTTP paths in Servlet and Reactive applications.
- Recognize the risks of in-memory filtering, partial batch processing, unsuitable collections, and side effects occurring before **`@PostFilter`** finishes.

> **Versions and data types:** The main examples use Spring Security 6.x, Spring Boot 3.x, Java, and JUnit 5. Reference Guide 6.5 lists collections, maps, arrays, and streams for filtering mechanisms; specifically, the `PreFilter` 6.5.11 Javadoc describes the filter target as a non-null `Collection` supporting `remove`, and explicitly notes that arrays are not supported. For stable examples, the Servlet section uses collections for **`@PreFilter`**; verify the Javadoc of your exact resolved version before using other containers. **`@PostFilter`** in the Reference Guide includes examples for collections, maps, arrays, and open streams.

## 2. Filtering Individual Elements vs. Denying the Whole Call

Distinguish three levels of decision-making:

| Mechanism | Timing | Outcome when an element fails the condition |
|---|---|---|
| **`@PreAuthorize`** | Before the method body runs | Denies the entire call; the method does not run. |
| **`@PreFilter`** | Before the method body runs | Removes non-matching elements from the filtered parameter; the method still runs with the remaining elements. |
| **`@PostFilter`** | After the method returns a result | Removes non-matching elements from the result returned to the caller; the method has already run. |

High-level flow:

~~~mermaid
flowchart TD
    A["Caller sends list"] --> B["Spring method-security proxy"]
    B --> C["@PreFilter: evaluate filterObject per element"]
    C --> D["Filtered input list"]
    D --> E["Execute method body"]
    E --> F["Result list"]
    F --> G["@PostFilter: evaluate filterObject per element"]
    G --> H["Return only retained elements"]
~~~

For example, principal Alice submits three documents: `doc-1` owned by Alice, `doc-2` owned by Bob, and `doc-3` owned by Alice. With **`filterObject.owner == authentication.name`**, **`@PreFilter`** passes `doc-1` and `doc-3` into the method; `doc-2` is removed. If the method returns both Alice's and Bob's documents, **`@PostFilter`** sends only Alice's documents back to the caller.

Important point: neither annotation **automatically throws `AccessDeniedException` just because an element is removed**. If every element is removed, the method can still run with an empty collection, or the caller receives an empty collection. When business rules require "rejecting the whole batch if even one element is unauthorized," validate the entire input upfront with an appropriate policy/validator and explicitly throw a business error or deny authorization; do not treat **`@PreFilter`** as an all-or-nothing mechanism.

## 3. Conditions for the Annotations to Execute

In a Servlet application, enable method security via a configuration class loaded by Spring:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
public class MethodSecurityConfig {
}
~~~

**`@EnableMethodSecurity`** activates interceptors for **`@PreAuthorize`**, **`@PostAuthorize`**, **`@PreFilter`**, and **`@PostFilter`** under modern default configuration. Spring Boot Starter Security alone does not automatically enable method-level authorization.

The service must be a Spring bean, and callers must invoke it via a Spring-injected bean reference. The example below bypasses the proxy, so there is no guarantee filtering will apply:

~~~java
DocumentService service = new DocumentService();
service.processBatch(documents);
~~~

Similarly, an internal **`this.processBatch(...)`** call within the same bean can bypass the Spring AOP proxy. Verify by injecting the service into the test context and calling the real bean. Calling a Java method directly in a plain unit test does not prove the method-security interceptor is working.

## 4. `filterObject` and SpEL Expressions

**`filterObject`** is the special variable representing the current element under evaluation. For a collection of documents:

~~~java
@PreFilter("filterObject.owner == authentication.name")
public List<Document> processBatch(List<Document> documents) {
    // Receives only documents whose owner matches the principal.
    return new ArrayList<>(documents);
}
~~~

For each element, Spring evaluates **`filterObject.owner == authentication.name`**. If true, the element is kept; if false, it is removed. **`owner`** here is a JavaBean property backed by **`getOwner()`**.

Several illustrative expressions:

~~~java
// Keep only objects belonging to the current principal.
@PreFilter("filterObject.owner == authentication.name")

// Keep only documents with an allowed label.
@PostFilter("filterObject.classification != 'INTERNAL'")

// Keep elements when the caller has read authority.
@PostFilter("hasAuthority('document:read')")

// Check read permission via a policy bean.
@PostFilter("@documentPolicy.canRead(authentication, filterObject.id)")
~~~

The last expression is useful when the policy is more complex than a property comparison. **`documentPolicy`** must be a Spring bean with that name, and its logic should be tested independently. If an expression accesses a nonexistent property, calls a misspelled bean name, or returns a type that cannot be converted to boolean, the invocation can fail at runtime.

Do not take `owner`, `tenantId`, or `classification` from client-supplied data and treat it as a trusted source. Elements must be checked against server-side business data or a policy bean enforcing trustworthy permission checks.

## 5. `@PreFilter` with Input Collections

### 5.1. Simple Service Example

Use a small document class:

~~~java
// Document.java
import com.fasterxml.jackson.annotation.JsonCreator;
import com.fasterxml.jackson.annotation.JsonProperty;

public class Document {

    private final String id;
    private final String owner;
    private final String title;

    @JsonCreator
    public Document(
            @JsonProperty("id") String id,
            @JsonProperty("owner") String owner,
            @JsonProperty("title") String title) {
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

A service receiving a collection and returning the elements the method body actually received:

~~~java
// DocumentBatchService.java
import java.util.ArrayList;
import java.util.List;

import org.springframework.security.access.prepost.PreFilter;
import org.springframework.stereotype.Service;

@Service
public class DocumentBatchService {

    @PreFilter("filterObject.owner == authentication.name")
    public List<Document> processBatch(List<Document> candidates) {
        // Illustrates business logic seeing only the filtered data.
        return new ArrayList<>(candidates);
    }
}
~~~

If the caller is Alice and sends a list containing documents belonging to both Alice and Bob, the method only receives elements whose owner is Alice. Because there is only one collection parameter to filter, **`filterTarget`** does not need to be declared.

**Choosing a suitable collection:** The Javadoc for **`@PreFilter`** requires the filter target to be a non-null **`Collection`** supporting **`remove`**. Using a mutable collection such as **`ArrayList`** is therefore a clear choice for examples:

~~~java
List<Document> submitted = new ArrayList<>(List.of(
    new Document("doc-1", "alice", "Plan A"),
    new Document("doc-2", "bob", "Plan B"),
    new Document("doc-3", "alice", "Plan C")
));
~~~

Do not assume every collection can be filtered. **`List.of(...)`**, **`Collections.unmodifiableList(...)`**, and certain immutable collections do not satisfy the mutability contract required by **`@PreFilter`**. Do not rely on passing an immutable collection and hoping Spring replaces it identically across every version. Check your implementation and use an appropriate collection.

### 5.2. Multiple Collection Parameters and `filterTarget`

When a method accepts multiple collection parameters, Spring needs to know which collection is the filter target. Use **`filterTarget`** to specify the parameter name:

~~~java
import java.util.ArrayList;
import java.util.List;

import org.springframework.security.access.method.P;
import org.springframework.security.access.prepost.PreFilter;
import org.springframework.stereotype.Service;

@Service
public class DocumentImportService {

    @PreFilter(
        value = "filterObject.owner == authentication.name",
        filterTarget = "documents"
    )
    public List<Document> importDocuments(
            @P("documents") List<Document> documents,
            List<String> requestedTags) {

        // documents has been filtered; requestedTags remains unchanged.
        return new ArrayList<>(documents);
    }
}
~~~

In this example, only the **`documents`** parameter is filtered. **`requestedTags`** is unaffected by that expression. **`@P("documents")`** declares the parameter name for Spring Security; the project also needs an appropriate parameter-name retention setup, such as compiling with **`-parameters`**, according to your version's parameter-resolution mechanism.

If **`filterTarget`** is omitted or wrong when multiple collection parameters exist, Spring may fail to identify which parameter to filter and throw an error at invocation time. This is an error that tests targeting the actual method signature should catch.

### 5.3. Outcome When Every Element Is Removed

For Alice, if the collection contains only Bob's documents, the expression retains zero elements. The method is still invoked with an empty collection. That is element-filtering behavior, not whole-call denial.

This suits batch-import workflows designed to accept valid items. However, if the system must guarantee atomic batch processing, validate all elements before starting work and reject the batch if any element is invalid. If the method writes to a database, use transactions for the allowed business work; transactions do not replace authorization decisions.

## 6. `@PostFilter` with Returned Collections

**`@PostFilter`** evaluates each element after the method has run and before the result is returned to the caller:

~~~java
// DocumentQueryService.java
import java.util.ArrayList;
import java.util.List;

import org.springframework.security.access.prepost.PostFilter;
import org.springframework.stereotype.Service;

@Service
public class DocumentQueryService {

    @PostFilter("filterObject.owner == authentication.name")
    public List<Document> findAll() {
        // Simulated data: some belonging to Alice, some belonging to Bob.
        List<Document> result = new ArrayList<>();
        result.add(new Document("doc-1", "alice", "Plan A"));
        result.add(new Document("doc-2", "bob", "Plan B"));
        result.add(new Document("doc-3", "alice", "Plan C"));
        return result;
    }
}
~~~

When Alice calls **`findAll()`**, the caller receives only `doc-1` and `doc-3`. The method body has already executed and constructed the three-element list before the interceptor applied the filter expression.

Data types described in the Reference Guide:

| Return type | What `filterObject` represents | Notes |
|---|---|---|
| **`Collection<Document>`** | Each **`Document`** | Most common form. |
| **`Map<String, Document>`** | Each **`Map.Entry`** | Access values via **`filterObject.value`**; keys via **`filterObject.key`**. |
| **`Document[]`** | Each **`Document`** | **`@PostFilter`** creates a new array containing only retained elements. |
| **`Stream<Document>`** | Each **`Document`** | Stream must remain open during filtering and can only be consumed once. |

Map filtering example:

~~~java
import java.util.LinkedHashMap;
import java.util.Map;

@PostFilter("filterObject.value.owner == authentication.name")
public Map<String, Document> findByKeys() {
    Map<String, Document> result = new LinkedHashMap<>();
    result.put("a", new Document("doc-1", "alice", "Plan A"));
    result.put("b", new Document("doc-2", "bob", "Plan B"));
    return result;
}
~~~

Because **`filterObject`** is a **`Map.Entry`**, the expression must use **`filterObject.value.owner`**. Writing **`filterObject.owner`** does not match the element type being evaluated. To inspect the key, use **`filterObject.key`**.

Array example:

~~~java
@PostFilter("filterObject.owner == authentication.name")
public Document[] findArray() {
    return new Document[] {
        new Document("doc-1", "alice", "Plan A"),
        new Document("doc-2", "bob", "Plan B")
    };
}
~~~

For arrays, the filtered result is a new array. For **`Stream`**, keep the stream open until filtering and consumption complete; do not reuse an already consumed stream.

**Note on shared collections:** Never directly return a mutable collection shared in a cache or across multiple requests and rely on filtering. Return a fresh result per call (e.g., a copy from the repository/cache). This prevents filtering for one principal from mutating data read by another caller, and avoids depending on the identity or mutability of the underlying collection.

Wrappers such as **`Optional<T>`** or **`Page<T>`** are not simple collections listed among supported containers. Do not attach **`@PostFilter`** to arbitrary return types assuming Spring will automatically filter inner elements. For **`Page<T>`**, filter at the data query level so pagination, total counts, and ordering remain accurate.

## 7. Testing with `@WithMockUser`

Tests must invoke the real bean from the Spring context. The example below combines **`DocumentBatchService`** and **`DocumentQueryService`** from above:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collectors;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.test.context.support.WithMockUser;

@SpringBootTest
class DocumentFilteringTest {

    @Autowired
    DocumentBatchService batchService;

    @Autowired
    DocumentQueryService queryService;

    @Test
    @WithMockUser(username = "alice")
    void preFilterKeepsOnlyDocumentsOwnedByAlice() {
        List<Document> input = new ArrayList<>(List.of(
            new Document("doc-1", "alice", "A"),
            new Document("doc-2", "bob", "B"),
            new Document("doc-3", "alice", "C")
        ));

        List<Document> processed = batchService.processBatch(input);

        assertEquals(
            List.of("doc-1", "doc-3"),
            processed.stream()
                .map(Document::getId)
                .collect(Collectors.toList())
        );
    }

    @Test
    @WithMockUser(username = "alice")
    void postFilterReturnsOnlyDocumentsOwnedByAlice() {
        List<Document> visible = queryService.findAll();

        assertEquals(
            List.of("doc-1", "doc-3"),
            visible.stream()
                .map(Document::getId)
                .collect(Collectors.toList())
        );
    }

    @Test
    @WithMockUser(username = "bob")
    void postFilterReturnsOnlyDocumentsOwnedByBob() {
        List<Document> visible = queryService.findAll();

        assertEquals(
            List.of("doc-2"),
            visible.stream()
                .map(Document::getId)
                .collect(Collectors.toList())
        );
    }

    @Test
    @WithMockUser(username = "carol")
    void postFilterCanReturnAnEmptyCollection() {
        assertTrue(queryService.findAll().isEmpty());
    }
}
~~~

These tests show that the same method can return different subsets depending on **`authentication.name`**. In particular, the test for principal Carol verifies a valid empty result when no elements belong to that user.

**`@WithMockUser`** populates a test `Authentication` in `SecurityContext`. It is well suited for testing authorization/filter expressions with a predefined username and authorities; it does not verify passwords, JWT signatures, or login against a real identity provider. If an expression also requires **`hasAuthority('document:read')`**, declare that authority in the annotation, such as **`@WithMockUser(username = "alice", authorities = "document:read")`**.

### Testing `filterTarget`

For methods with multiple collection parameters, add a test calling the exact signature **`importDocuments(documents, requestedTags)`** and verify that only **`documents`** is filtered. Populate recognizable items in the second collection to confirm it remains untouched. If parameter names are not resolved by Spring or **`filterTarget`** is wrong, the test will expose the error when the method is called.

### Verifying the Method Body Receives Filtered Data

A test can assert the batch size observed inside the method body. For example, the service records **`documents.size()`** on a dependency or returns the elements it received. The test must call through the Spring-proxied bean. Do not only call a custom filtering helper in a unit test, as that does not verify the **`@PreFilter`** interceptor.

## 8. HTTP Servlet Testing with `MockMvc`

To test the path from HTTP to the service, the controller injects the real beans:

~~~java
import java.util.List;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/documents")
public class DocumentController {

    private final DocumentBatchService batchService;
    private final DocumentQueryService queryService;

    public DocumentController(
            DocumentBatchService batchService,
            DocumentQueryService queryService) {
        this.batchService = batchService;
        this.queryService = queryService;
    }

    @GetMapping
    public List<Document> findAll() {
        return queryService.findAll();
    }

    @PostMapping("/batch")
    public List<Document> process(@RequestBody List<Document> documents) {
        return batchService.processBatch(documents);
    }
}
~~~

To isolate method filtering in this exercise, the HTTP filter chain can permit requests to reach the controller. This example is not a complete production configuration:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class DemoHttpSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth.anyRequest().permitAll())
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
~~~

`MockMvc` test with Spring Boot 3.x:

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class DocumentFilteringHttpTest {

    @Autowired
    MockMvc mvc;

    @Test
    void getDocumentsReturnsOnlyCurrentUsersDocuments() throws Exception {
        mvc.perform(get("/documents").with(user("alice")))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$[0].id").value("doc-1"))
            .andExpect(jsonPath("$[1].id").value("doc-3"))
            .andExpect(jsonPath("$[2]").doesNotExist());
    }

    @Test
    void postBatchProcessesOnlyOwnedDocuments() throws Exception {
        String payload = """
            [
              {"id":"doc-1","owner":"alice","title":"A"},
              {"id":"doc-2","owner":"bob","title":"B"}
            ]
            """;

        mvc.perform(post("/documents/batch")
                .with(user("alice"))
                .with(csrf())
                .contentType(MediaType.APPLICATION_JSON)
                .content(payload))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$[0].id").value("doc-1"))
            .andExpect(jsonPath("$[1]").doesNotExist());
    }
}
~~~

**`GET`** in the example does not need a CSRF token; **`POST`** includes **`csrf()`** so the CSRF filter does not block it before reaching the controller. These tests assume the HTTP config and controller above. In a real application, URL policies may require authentication, CSRF, bearer tokens, or custom handlers; HTTP statuses depend on that configuration.

If you use **`@WebMvcTest`** and mock the services, you only check that the controller calls the mock as expected; you do not prove **`@PreFilter`** or **`@PostFilter`** on the real service works. To verify method security, use a Spring context with real service beans, or design a test slice importing the full method-security infrastructure and real services.

## 9. Reactive WebFlux and `WebTestClient`

Spring Security Reactive has dedicated interceptors for **`@PreFilter`** and **`@PostFilter`**. On WebFlux, enable reactive method security and ensure `Authentication` is present in Reactor Context. The example below uses **`Flux<Document>`**: **`@PreFilter`** filters each element of the input publisher before the service processes it; **`@PostFilter`** filters each element of the returned publisher before the caller receives it.

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableReactiveMethodSecurity;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;

@Configuration
@EnableWebFluxSecurity
@EnableReactiveMethodSecurity(useAuthorizationManager = true)
public class ReactiveSecurityConfig {
}
~~~

Reactive service:

~~~java
import org.springframework.security.access.prepost.PostFilter;
import org.springframework.security.access.prepost.PreFilter;
import org.springframework.stereotype.Service;

import reactor.core.publisher.Flux;

@Service
public class ReactiveDocumentService {

    @PreFilter("filterObject.owner == authentication.name")
    public Flux<Document> processBatch(Flux<Document> candidates) {
        // The publisher is already filtered before entering the method body.
        return candidates;
    }

    @PostFilter("filterObject.owner == authentication.name")
    public Flux<Document> findAll() {
        return Flux.just(
            new Document("doc-1", "alice", "Plan A"),
            new Document("doc-2", "bob", "Plan B"),
            new Document("doc-3", "alice", "Plan C")
        );
    }
}
~~~

WebFlux controller:

~~~java
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import reactor.core.publisher.Flux;

@RestController
@RequestMapping("/reactive/documents")
public class ReactiveDocumentController {

    private final ReactiveDocumentService service;

    public ReactiveDocumentController(ReactiveDocumentService service) {
        this.service = service;
    }

    @GetMapping(produces = MediaType.APPLICATION_JSON_VALUE)
    public Flux<Document> findAll() {
        return service.findAll();
    }

    @PostMapping(
        path = "/batch",
        consumes = MediaType.APPLICATION_JSON_VALUE,
        produces = MediaType.APPLICATION_JSON_VALUE
    )
    public Flux<Document> process(@RequestBody Flux<Document> documents) {
        return service.processBatch(documents);
    }
}
~~~

In a complete Reactive configuration, a **`SecurityWebFilterChain`** is needed. To isolate method filtering in this exercise, requests are permitted to reach the controller:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
public class DemoReactiveHttpConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchange -> exchange
                .anyExchange().permitAll())
            .build();
    }
}
~~~

Test with `WebTestClient` and reactive `mockUser`:

~~~java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;

import java.util.List;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.http.MediaType;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest
class ReactiveDocumentFilteringTest {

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
    void postFilterKeepsOnlyAliceDocuments() {
        client.mutateWith(mockUser("alice"))
            .get().uri("/reactive/documents")
            .exchange()
            .expectStatus().isOk()
            .expectBodyList(Document.class)
            .value(documents -> {
                org.junit.jupiter.api.Assertions.assertEquals(
                    List.of("doc-1", "doc-3"),
                    documents.stream().map(Document::getId).toList()
                );
            });
    }

    @Test
    void preFilterRemovesBobDocumentBeforeProcessing() {
        List<Document> input = List.of(
            new Document("doc-1", "alice", "A"),
            new Document("doc-2", "bob", "B")
        );

        client.mutateWith(mockUser("alice"))
            .post().uri("/reactive/documents/batch")
            .contentType(MediaType.APPLICATION_JSON)
            .bodyValue(input)
            .exchange()
            .expectStatus().isOk()
            .expectBodyList(Document.class)
            .hasSize(1)
            .value(documents ->
                org.junit.jupiter.api.Assertions.assertEquals(
                    "doc-1", documents.get(0).getId()
                )
            );
    }
}
~~~

These tests require the application to actually run WebFlux and load **`ReactiveSecurityConfig`**, **`DemoReactiveHttpConfig`**, the controller, and the service. **`@EnableReactiveMethodSecurity(useAuthorizationManager = true)`** is the configuration used in the 6.x example; check your exact version's annotation if using a different Spring Security line. `WebTestClient` sends the request and subscribes to the publisher, enabling observation of the filtered elements. When testing **`Flux`** directly, use `StepVerifier` or a subscriber in the appropriate Reactor Context; simply creating a publisher without subscribing will not observe results.

Do not mix Servlet **`@EnableMethodSecurity`** and **`@EnableReactiveMethodSecurity`** in the same example and guess which mechanism is running. Choose the exact application type and security context for the stack under test.

## 10. Common Errors and How to Fix Them

| Symptom | Cause | How to check/fix |
|---|---|---|
| Method receives elements not owned by the principal. | Method security not enabled, bean not proxied, or test instantiated service with **`new`**. | Inject the real bean and write a test with one valid and one invalid element. |
| **`@PreFilter`** throws an error when passing a collection. | Collection does not support **`remove`**, target is `null`, or `filterTarget` is invalid. | Pass a mutable collection, avoid `null`, and specify **`filterTarget`** accurately. |
| Multiple collection parameters exist and Spring cannot tell which to filter. | Missing **`filterTarget`**. | Specify the target parameter name and verify Spring resolves parameter names. |
| All elements are removed, yet the method still executes. | This is the semantics of element-wise filtering. | If the whole batch must be rejected, use all-or-nothing authorization/validation. |
| **`@PostFilter`** returns an empty list. | No elements satisfy the expression. | Check principal, owner data, and authorities; confirm whether an empty result is expected. |
| **`Map`** is not filtered properly. | **`filterObject`** is a **`Map.Entry`**, while the expression treats it as a direct entity. | Use **`filterObject.value.owner`** or **`filterObject.key`**. |
| `Stream` fails or yields no data. | Stream is already closed or was consumed before filtering. | Return a fresh stream, keep it open until the caller consumes it, and do not reuse streams. |
| **`Page<T>`** or another wrapper fails. | Return type is not a supported container. | Filter in the repository/query layer instead of applying **`@PostFilter`** to a wrapper. |
| `MockMvc` returns 403 without running the service filter. | CSRF or a URL rule blocked the request before reaching the controller. | Send CSRF when needed and test the service directly using the real bean. |
| WebFlux test returns all elements despite the annotation. | Wrong reactive method-security config or missing Reactor `SecurityContext`. | Use reactive security config and `WebTestClient` **`mockUser()`**/**`springSecurity()`**. |
| One request's results affect another request. | Method returns a shared mutable collection or shared cached data. | Return a separate copy per invocation; never pass shared cache instances through filtering. |

## 11. When Should Filtering Happen in the Data Layer?

**`@PostFilter`** is convenient for small datasets, but it does not replace conditional data queries. Suppose a database holds 100,000 documents and a principal may only read 200 of them. If the repository loads all 100,000 records and **`@PostFilter`** discards most of them in memory, the application wastes query, network, heap, and CPU resources on data the caller cannot access.

With pagination, the problem is even clearer. If the repository fetches the first 20 records and **`@PostFilter`** keeps only 2, the caller receives a 2-item page even though many valid documents exist on subsequent pages. Total record counts, page counts, and sorting no longer reflect the dataset the user is allowed to see.

Therefore:

- Use **`@PreFilter`** for moderately sized input batches when business logic intentionally strips individual elements before processing.
- Use **`@PostFilter`** for small result sets or where service-layer filtering is genuinely a clean boundary.
- For large queries, tenant isolation, ACLs, or pagination, push owner/tenant/permission predicates down into the repository or query layer.
- For all-or-nothing write operations, validate all permissions before executing; never let silent filtering produce unintended partial batch writes.
- Avoid letting filtered-out data appear in logs, caches, events, or secondary responses before filtering completes.

A policy bean can help keep access logic consistent, yet if the policy queries per element over a large list, N+1 queries still occur. Consider batch ID queries, joins, or data-layer predicates.

## 12. Practice Exercises and Completion Criteria

1. Create **`Document`**, **`DocumentBatchService`**, and **`DocumentQueryService`**; enable **`@EnableMethodSecurity`**.
2. With **`@PreFilter`**, send a collection containing Alice's and Bob's documents as principal Alice. Prove the method body receives only Alice's documents.
3. Add a second collection parameter and specify **`filterTarget`**. Verify the second collection is not filtered.
4. Try passing a collection that does not support **`remove`**, observe the behavior in your version, and adjust the input to a suitable collection.
5. With **`@PostFilter`**, return a list for Alice/Bob/Carol and verify each principal receives only matching elements. Test the empty-result case.
6. Create a method returning **`Map<String, Document>`** and use **`filterObject.value.owner`**. Compare against accessing **`filterObject.owner`** to understand why the evaluated element is a **`Map.Entry`**.
7. Create a controller and test `GET`/`POST` with `MockMvc`. For `POST`, send a valid CSRF token so HTTP filter errors are not confused with method filtering results.
8. On WebFlux, use **`Flux<Document>`**, reactive method security, and `WebTestClient` to verify input **`@PreFilter`** and output **`@PostFilter`** under a mock principal.
9. Evaluate a paginated endpoint and explain why filtering after fetching a page breaks page sizes and total counts; propose a repository-level predicate instead.

**Completion criteria:** Learners prove that valid elements are retained, invalid elements are removed at the proper stage, and element-wise filtering is clearly distinguished from whole-call denial. Tests must invoke real Spring beans or `WebTestClient`/`MockMvc` integrated with stack-appropriate security, including both principals yielding non-empty results and principals yielding empty results.

## References

- [Spring Security 6.5 — Method Security (Servlet)](https://docs.spring.io/spring-security/reference/6.5/servlet/authorization/method-security.html)
- [Spring Security 6.5 — Reactive Method Security](https://docs.spring.io/spring-security/reference/6.5/reactive/authorization/method.html)
- [Spring Security 6.5.11 — PreFilter API](https://docs.spring.io/spring-security/reference/6.5/api/java/org/springframework/security/access/prepost/PreFilter.html)
