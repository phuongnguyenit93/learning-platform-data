# Eligible Repository Requirements and Handling Nonexistent IDs

An endpoint accepting `/articles/42` can ask Spring MVC to pass an `Article` object directly into the controller method. That syntax is concise, but it only works when the type conversion infrastructure finds an eligible repository, converts the string `42` into the ID type, and succeeds in looking up the object. When no record exists, the conversion result also does not automatically carry the application's full HTTP error policy.

In the **Web Parameters** chapter of **Spring Data Commons**, this lesson explains the conditions for using a repository to resolve a domain object from an ID and how to handle not-found cases. Commons provides the abstraction and integration mechanism; mapping, derived queries, projections, access permissions, and query capabilities still must be verified against the storage module in use.

## 1. Two Ways to Accept an ID at the Web Boundary

With the same URL, a controller can accept the ID explicitly:

```java
@GetMapping("/articles/{id}")
ArticleView get(@PathVariable("id") Long id) {
    return articleService.requireView(id);
}
```

Or accept the domain object via Spring Data Web's conversion mechanism:

```java
@GetMapping("/articles/{id}")
ArticleView get(@PathVariable("id") Article article) {
    return ArticleView.from(article);
}
```

These are two alternatives, not two mappings to register simultaneously. `ArticleService`, `ArticleView`, and the `Article` entity belong to the illustrative application. The example assumes the entity has a `Long` ID and appropriate properties.

In the first approach, the controller/service explicitly decides when to query and what to do when no data is found. In the second approach, the entity lookup may occur while Spring MVC resolves arguments, before entering the controller method body.

This difference affects query observability, transaction boundaries, permission checks, and how errors are represented.

## 2. What Conversion Chain Does DomainClassConverter Execute?

In Spring MVC's Spring Data Web infrastructure, `DomainClassConverter` can use repository metadata and the conversion service to convert an input value into a domain object.

Conceptual path:

```text
String in URL: "42"
    ↓ convert to Article's ID type
Long: 42
    ↓ invoke find-by-ID via eligible repository
Optional<Article>
    ↓ extract object or no value
Article or null conversion result
    ↓ Spring MVC continues resolving the argument
Controller argument or binding error per declaration and configuration
```

There are two independent questions:

1. Can the input be converted to the ID type?
2. Does the repository find a domain object with that ID?

`abc` is not a valid `Long`. Conversely, `999999` can be a completely valid `Long` that corresponds to no record. The two situations need distinct handling contracts.

The converter does not automatically run arbitrary business queries defined by the application. For instance, having a `findByIdAndPublishedTrue(...)` method does not cause the converter to replace the standard find-by-ID operation with that method.

## 3. Conditions for a Repository to Participate in Domain Object Resolution

### 3.1. Spring Data Web Infrastructure Must Be Enabled

The examples in this lesson use Spring MVC and Spring Data Web. With explicit configuration, support can be enabled via:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.web.config.EnableSpringDataWebSupport;

@Configuration
@EnableSpringDataWebSupport
class DataWebConfiguration {
}
```

An appropriate Spring Boot application may already be auto-configured. Understand the active configuration before adding duplicate configuration or replacing the conversion service manually.

Simply adding `@PathVariable` or declaring a repository interface is not enough to guarantee the full conversion path is registered in Spring MVC.

### 3.2. The Repository Must Be Created and Discoverable

The interface must be instantiated by the appropriate Spring Data module as a repository bean in the application context. An interface outside repository scanning scope, missing module configuration, or merely a base interface without a concrete bean will not automatically become a source for entity lookups.

Basic contract example:

```java
import org.springframework.data.repository.CrudRepository;

interface ArticleRepository extends CrudRepository<Article, Long> {
}
```

The mapping of `Article` must be valid for the application's persistence module. Do not use one module's mapping annotations and assume every other module understands them.

`CrudRepository<Article, Long>` supplies domain type metadata, ID type metadata, and the CRUD contract featuring `findById`. This is the contract referenced by Spring Data Web documentation for repositories participating in domain class conversion.

### 3.3. Appropriate Find-by-ID Capability Is Required

A repository serving only sorting or pagination does not automatically provide the full CRUD contract. In modern Spring Data generations, `PagingAndSortingRepository` does not extend `CrudRepository`.

If the application needs both capabilities, choose or combine appropriate interfaces for the version in use. Specifically for the converter, do not infer that having `findAll(Pageable)` gives you full capability to look up domain objects by ID.

A custom interface declaring only a method that looks like `findById` must also be checked against the repository and invoker mechanisms of the corresponding version. Do not treat name similarity as proof that every Spring Data Web mechanism will discover and use it like a standard `CrudRepository`.

### 3.4. The ID Type Must Be Convertible from Input

If the repository uses a `Long` ID, the conversion service must be able to convert strings to `Long`. With `UUID`, the string must match UUID format. With value objects or composite IDs, the application may need a custom converter or a separate argument resolution strategy.

A URL that looks like an ID does not prove the repository's ID type is `String`. Repository domain/ID metadata is the basis for the conversion path.

## 4. Distinguishing Related Repository Types

| Contract or component kind | What to verify |
|---|---|
| Synchronous `CrudRepository<T, ID>` | Valid repository bean exists, metadata is right, and find-by-ID works |
| Synchronous interface extending a module's CRUD contract | Check inheritance hierarchy and actual module configuration |
| Standalone `PagingAndSortingRepository<T, ID>` | Do not assume it has CRUD or qualifies for this conversion path |
| Base repository with `@NoRepositoryBean` | Needs a concrete repository created; base interface is not an independent data access bean |
| Application-written DAO/service | Not automatically used just because it has a method taking an ID |
| `ReactiveCrudRepository<T, ID>` | Do not treat as a synchronous equivalent replacement for the MVC mechanism illustrated |
| Coroutine repository | Do not assume MVC converter will call suspend functions or collect Flow |

This lesson does not ask you to switch a reactive application to synchronous repositories. With WebFlux or a coroutine/reactive access path, use the appropriate resolution mechanism and asynchronous composition approach. Do not insert `block()` just to force a reactive flow to look like the MVC example.

Spring Data Commons creates shared abstractions, but it does not make transactions, drivers, queries, or web capabilities uniform across all modules.

## 5. How Does a Nonexistent ID Travel Through the Converter?

The `CrudRepository.findById(id)` contract returns `Optional<T>`:

```java
Optional<Article> result = repository.findById(id);
```

When no object exists, the result is `Optional.empty()`. In the domain class conversion path, the absence of an entity can become a `null` conversion result.

From there, Spring MVC must still apply the argument contract, including whether the argument is required. For a required `@PathVariable`, a `null` result after conversion can be treated as a missing value after conversion, such as going through `MissingPathVariableException` in Spring MVC versions with this mechanism.

Therefore, do not use the presence of `DomainClassConverter` as proof that a nonexistent ID always receives HTTP 404 matching the application's error structure. Define an explicit policy rather than relying implicitly on binding errors.

Three layers to separate:

| Layer | Question |
|---|---|
| Type conversion | Can the input string represent the ID type? |
| Repository access | Is there a matching object or an object within query scope? |
| HTTP contract | Which status code and error payload represent that situation? |

Repositories do not return HTTP status codes. Nor can the converter know the API's full existence, authorization, and resource exposure policies on its own.

## 6. The Explicit Approach: Accepting the ID and Looking Up in a Service

For endpoints requiring a clear error contract, accepting the ID and querying in a service is easy to follow.

Controller:

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/articles")
class ArticleController {

    private final ArticleQueryService service;

    ArticleController(ArticleQueryService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    ArticleView get(@PathVariable("id") Long id) {
        return service.requireView(id);
    }
}
```

Service:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class ArticleQueryService {

    private final ArticleRepository repository;

    ArticleQueryService(ArticleRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public ArticleView requireView(Long id) {
        Article article = repository.findById(id)
                .orElseThrow(() -> new ArticleNotFoundException(id));

        return ArticleView.from(article);
    }
}
```

Supporting illustrative types:

```java
final class ArticleNotFoundException extends RuntimeException {

    ArticleNotFoundException(Long id) {
        super("Article not found with ID " + id);
    }
}

record ArticleView(Long id, String title) {

    static ArticleView from(Article article) {
        return new ArticleView(article.getId(), article.getTitle());
    }
}
```

The example assumes `Article` has `getId()` and `getTitle()`, and a suitable transaction manager is configured. `readOnly = true` expresses a transaction policy/hint for the active infrastructure; it is not an authorization check and does not guarantee every data store optimizes identically.

Converting to a DTO inside the service bounds the returned data and clarifies where properties are accessed. If the entity has lazy associations, actively choose an appropriate query, fetch strategy, or projection; the two-field DTO above does not automatically solve all lazy loading issues.

## 7. Mapping Not-Found Errors to HTTP 404

An advice can map business exceptions to a stable response:

```java
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.method.annotation.MethodArgumentTypeMismatchException;

@RestControllerAdvice
class ArticleErrorAdvice {

    @ExceptionHandler(ArticleNotFoundException.class)
    ResponseEntity<ApiError> notFound(ArticleNotFoundException exception) {
        return ResponseEntity.status(HttpStatus.NOT_FOUND)
                .body(new ApiError(
                        "ARTICLE_NOT_FOUND",
                        "Article not found"));
    }

    @ExceptionHandler(MethodArgumentTypeMismatchException.class)
    ResponseEntity<ApiError> invalidParameter(
            MethodArgumentTypeMismatchException exception) {
        return ResponseEntity.status(HttpStatus.BAD_REQUEST)
                .body(new ApiError(
                        "INVALID_PARAMETER",
                        "Parameter does not match required format"));
    }
}

record ApiError(String code, String message) {
}
```

The second handler covers mismatch errors received within the advice's scope, not solely article IDs. In a larger application, place it in a shared error policy or scope the advice appropriately.

With this model:

```http
GET /api/articles/abc
```

`abc` cannot be converted to `Long`, so the service is never called with a valid ID. The example's error contract is HTTP 400.

```http
GET /api/articles/999999
```

The ID converts validly but the repository returns empty, so the service throws `ArticleNotFoundException`; the advice returns HTTP 404.

Do not return raw exception messages containing internal details in responses. Error codes and public messages should be a contract controlled by the application.

## 8. If You Still Want to Accept the Domain Object in the Controller

In Spring MVC versions that support a `null` post-conversion value for non-required arguments, you can allow `null` and map the error yourself:

```java
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.server.ResponseStatusException;

@GetMapping("/api/articles/{id}")
ArticleView getConverted(
        @PathVariable(name = "id", required = false) Article article) {

    if (article == null) {
        throw new ResponseStatusException(
                HttpStatus.NOT_FOUND,
                "Article not found");
    }

    return ArticleView.from(article);
}
```

This is an alternative inside a controller that already has Spring Data Web and an eligible repository. Do not register a duplicate mapping alongside the controller in Section 6.

`required = false` here allows handling a missing argument value after resolution/conversion; it does not make the `/{id}` segment of the route optional. Whether `/api/articles` matches another handler is still determined by the application's mappings.

This approach still has limitations:

- If the ID string is malformed, conversion fails before entering the controller body; the `if (article == null)` block does not handle all input errors.
- The entity lookup already ran during argument resolution. The transaction boundary of a service called afterward does not retroactively cover that lookup.
- Tenant checks, publication status, and access permissions must be designed separately.
- Receiving the entity does not create an existence snapshot for subsequent write operations.

If an endpoint has multiple business policies, accepting the ID explicitly and performing a scoped query in a service is usually easier to control.

Do not write a global handler turning every `MissingPathVariableException` into 404. Another exception in the same family can reflect a mapping declaration mistake or argument resolution bug. Distinguish the actual cause, including post-conversion missing flags if your version provides them.

## 9. Tenancy and Access Permissions Change What "Not Found" Means

A record may exist in the database yet not belong to the current tenant. If the application only calls `findById(id)` and returns the entity, the shorthand conversion path can drop a critical scoping condition.

A tenant-scoped repository contract might be:

```java
import java.util.Optional;
import java.util.UUID;

import org.springframework.data.repository.CrudRepository;

interface ArticleRepository extends CrudRepository<Article, Long> {

    Optional<Article> findByIdAndTenantId(Long id, UUID tenantId);
}
```

The example assumes the domain has a `tenantId` property of type `UUID` and the module supports the corresponding derived query. The service must obtain the tenant from the resolved identity context, then execute the scoped query:

```java
Article article = repository.findByIdAndTenantId(id, currentTenantId)
        .orElseThrow(() -> new ArticleNotFoundException(id));
```

`currentTenantId` must come from the application's tenant resolution mechanism. Do not treat an arbitrary tenant ID in the request as proof of access permission.

Depending on the API contract, an out-of-scope resource may be returned as not found to avoid disclosing its existence, or follow a different access-denial policy. What matters is keeping a consistent policy and a properly scoped query.

Declaring `findByIdAndTenantId` does not make `DomainClassConverter` choose that method automatically. If you want tenant-scoped domain object resolution right at the web layer, you need a deliberate customization mechanism or a different design; do not assume repository metadata already contains tenant policy.

Web security filters may run before argument resolution. Even so, an authorization check written only inside the controller body definitely executes after the converter has already looked up the entity for that argument. Identify where policies are enforced rather than looking at annotations on the controller and assuming no query ran earlier.

## 10. Errors That Must Not Be Lumped Into 404

| Situation | Nature | How to handle |
|---|---|---|
| `abc` for a `Long` ID | Cannot convert ID type | Input error per contract, usually 400 |
| Valid ID, no record | No object within query scope | 404 if the API chooses that policy |
| Invalid UUID string | Malformed ID representation | Input error, without concluding entity existence |
| Repository bean not created | Configuration/infrastructure error | Fix configuration; do not disguise as nonexistent resource |
| No converter for custom ID | Missing conversion path | Add conversion or accept ID under an explicit contract |
| Database timeout or lost connection | Unable to query | Infrastructure error policy; do not turn into 404 |
| Entity exists but user lacks permission | Access decision | Follow application's 403/404 policy |
| Entity deleted before later write | Data contention | Handle per operation result and consistency requirements |

Do not catch every exception and return not found:

```java
// Anti-pattern to avoid.
try {
    return repository.findById(id)
            .map(ArticleView::from)
            .orElseThrow(() -> new ArticleNotFoundException(id));
} catch (RuntimeException exception) {
    throw new ArticleNotFoundException(id);
}
```

This pattern turns connection failures, mapping bugs, or programming errors into a false claim that the article does not exist. It also destroys signals needed for monitoring and incident response.

Only map empty results per the `Optional` contract; handle other error categories with their corresponding policies.

## 11. Do Not Mechanically Call existsById Before findById

A common implementation pattern:

```java
if (!repository.existsById(id)) {
    throw new ArticleNotFoundException(id);
}

Article article = repository.findById(id)
        .orElseThrow(() -> new ArticleNotFoundException(id));
```

If the ultimate goal is to read the entity, a separate existence check can add extra query work without eliminating the chance that the result changes between the two steps.

The object could be deleted after `existsById` but before `findById`. Conversely, data could appear after the first check. The standard approach for a read path is running the needed query once and handling an empty result:

```java
Article article = repository.findById(id)
        .orElseThrow(() -> new ArticleNotFoundException(id));
```

`existsById` still has a role when business logic genuinely only needs an existence check. It is not a lock guaranteeing the entity continues to exist and does not replace transactions, constraints, or the data store's concurrency controls.

When updating or deleting, having read successfully beforehand also does not prove the subsequent operation will succeed. Handle write outcomes, optimistic locking, and error policies per module.

## 12. Metadata, Multiple Repositories, and Multiple Modules

The conversion path relies on the link between domain type, ID type, and repository provided by the application context. Therefore, generic or scanning errors are not merely syntax issues.

Verify:

| Component | What must match |
|---|---|
| Controller argument | The domain type the application intends to resolve |
| Repository metadata | Correct domain type and ID type |
| Entity mapping | Module's rules for recognizing IDs and data |
| Conversion service | Able to convert web value to ID |
| Repository bean | Created by the right module and selectable |

If multiple repositories manage the same domain type, configure selection according to your version/module mechanism. Do not rely on the controller variable name to pick the repository.

`@Qualifier` used to distinguish dependency injection or `Pageable`/`Sort` groups does not automatically define repository selection rules for all `DomainClassConverter` domain arguments. Annotations with the same name may be read by different framework components in different contexts; identify which component is performing the selection.

In multi-module Spring Data applications, keep repository and mapping boundaries clear. Do not infer that a domain type can be automatically loaded from any store just because Commons shares the `Repository` interface.

## 13. A Loaded Domain Object Is Not an Arbitrary Projection

A controller accepting `Article` via the converter is asking to resolve a domain object. That does not automatically turn the call into an optimized projection or a derived query returning the exact DTO for the screen.

If the screen only needs a few fields and the application already has a projection query, consider accepting the ID and invoking that query explicitly in a service. Projection capabilities, custom queries, and data loading behavior depend on the module, query type, and how mapping is configured.

Also do not return an entity directly just because it is already available in the controller parameter. A response DTO defines public data and reduces coupling to how entities get serialized.

For data-modifying endpoints, an entity resolved from an ID does not replace a request DTO. The resource ID, update payload, permissions, and persistence result are components that must be handled explicitly. Having Spring MVC populate the argument does not call `save` or complete the update workflow.

## 14. Contract Verification Scenarios

You can use the following scenarios when integrating endpoints:

| Request or condition | What to observe |
|---|---|
| Well-formed ID, entity exists | Successful response and correct DTO |
| Well-formed ID, entity does not exist | Explicit 404 with published error code |
| Malformed ID | Input error, not confused with not found |
| Business-invalid ID, e.g., negative if forbidden | Constraint checked per contract, not just type conversion |
| Missing ID segment in URL | Check actual routing, do not confuse with empty repository result |
| Entity belongs to another tenant | Follows access policy and returns no out-of-scope data |
| Repository not scanned | Detect configuration error, do not fake a 404 |
| Data store unreachable | Distinguish infrastructure error from nonexistent data |
| Multiple repositories for domain | Confirm repository selection matches design |
| Entity deleted between read and write | Handle contention per persistence outcome |

These are learning and contract verification scenarios; they do not substitute for choosing proper configuration, transaction managers, or storage modules.

When diagnosing, trace the chain in order: did the route match, did ID conversion succeed, which repository was chosen, was the result empty, and which exception mapped to the HTTP response? Tracing boundary by boundary avoids fixing the wrong query when the real cause is conversion or advice.

## 15. Self-Check Exercises

### Scenario 1: Repository Only Extends PagingAndSortingRepository

A controller wants to accept `Article` from a path variable and assumes that because the repository supports pagination, it automatically has all CRUD operations.

**Analysis:** Do not infer ID lookup capability from pagination capability. Check the version's inheritance hierarchy, the right repository contract, created beans, and domain/ID metadata.

### Scenario 2: Valid ID but No Entity Exists

An endpoint accepts a domain object and lacks an explicit error policy. Clients receive a binding error instead of the expected 404 response.

**Analysis:** The converter looking up by ID can return a `null` conversion result; Spring MVC also applies required-argument rules. Either accept the ID and handle `Optional.empty()` in a service, or explicitly design null acceptance and return 404.

### Scenario 3: findByIdAndTenantId Exists, Yet Converter Still Uses Find by ID

The application adds a tenant-scoped derived query and assumes every `Article` resolution is now tenant-restricted.

**Analysis:** The converter does not pick business methods automatically by name. Explicitly invoke the tenant-scoped query or build a custom resolution mechanism with an appropriate policy.

### Scenario 4: Catching All Repository Errors and Returning 404

The database lost connection, yet the API returns `ARTICLE_NOT_FOUND`.

**Analysis:** The application conflated "no result" with "unable to execute query". Only empty results per contract should map to not found; infrastructure errors must preserve their own semantics.

### Scenario 5: Placing Transaction on a Service Called from an Entity-Accepting Controller

The controller receives `Article` via the converter and passes the entity to a transactional service.

**Analysis:** A transaction starting in the service does not retroactively wrap the converter's entity load that happened before entering the controller. If the read needs the same transaction as business logic, move ID lookup inside the appropriate service boundary.

### Scenario 6: Assuming Writes Will Succeed Because existsById Passed

An existence check passes, then the entity is deleted by another request.

**Analysis:** An existence check is an observation at a single point in time. Handle the outcome of the subsequent operation and use consistency/concurrency mechanisms appropriate to the module, rather than treating `existsById` as a long-lived existence guarantee.

When using repositories to resolve web parameters, keep technical prerequisites and business policies clear: the repository must be eligible, the ID must be convertible, the query must be properly scoped, and empty results must map to an intentional HTTP contract. Accepting the ID explicitly in a service is a helpful choice when an endpoint needs simultaneous control over authorization, transactions, and not-found errors.
