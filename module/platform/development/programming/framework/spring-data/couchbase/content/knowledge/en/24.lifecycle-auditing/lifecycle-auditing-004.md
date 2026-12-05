# Validating Data with Bean Validation at the Right Boundaries in Spring Data Couchbase

Couchbase stores flexible JSON documents: two documents in the same collection can omit fields, use different data types, or be written by multiple applications. **Spring Data Couchbase** has an entity mapping mechanism and supports **Bean Validation** to check constraints such as required fields, length, format, and cross-field relationships. However, placing `@NotBlank` on a property **does not mean every write to Couchbase Server will be blocked when data is invalid**.

Choosing the **validation boundary** matters just as much as choosing annotations: HTTP input, service methods, business objects before persistence, Spring Data lifecycle hooks, or data read from a collection written by another system. A check placed too late may allow side effects to already happen; a check placed only in a controller can be bypassed by a batch job; a check placed incorrectly in a callback can accidentally block legacy data during migration.

This lesson belongs to the **Lifecycle and Auditing** chapter of the `SPRING_DATA_COUCHBASE` module. We design validation for the Couchbase access layer covering document mapping, repositories, `CouchbaseTemplate`, SQL++ queries, scope/collection control, auditing, CAS, TTL, transactions, and reactive APIs.

**Goals after this lesson:**

- Distinguish **data shape validation**, **business invariants**, **authorization**, and **persistence constraints when writing to Couchbase**.
- Use `jakarta.validation`, `@Valid`, `@Validated`, and `Validator` properly according to the Spring Boot version.
- Know when to use `ValidatingCouchbaseEventListener` and when to validate explicitly in services/`BeforeConvertCallback`.
- Avoid mistaking `BeforeSaveEvent` for a default callback or a mandatory rule enforced across all SDK calls.
- Handle differences between create, update, PATCH, message consumers, and reactive pipelines.
- Write tests proving invalid data **is not persisted**, even when bypassing the controller.

## 1. Four types of checks often mixed together

Consider an order creation request:

```json
{
  "customerId": "customer::42",
  "status": " confirmed ",
  "items": [
    { "sku": "SKU-123", "quantity": 2 }
  ]
}
```

There are four distinct questions:

| Question | Example | Boundary where it should be handled |
| --- | --- | --- |
| **Input validation** | Is `customerId` non-blank, `items` non-empty, `quantity > 0`? | Request DTO or message schema immediately upon receipt. |
| **Normalization and domain invariants** | Is `" confirmed "` normalized to `CONFIRMED`; can state `NEW` transition to `CONFIRMED`? | Domain/service before writing. |
| **Authorization and tenant isolation** | Does the caller have permission to create an order for the selected tenant? | Security/service before accessing the repository. |
| **Persistence validation** | Does the entity prepared for write satisfy minimal document constraints? | A pre-write guard or a properly registered validation listener/callback. |

A single `@NotBlank` annotation does not answer all four questions. For example, `@Pattern(regexp = "CONFIRMED|NEW")` only checks the shape of the status code; it does not know whether a `CANCELLED` order is allowed to be confirmed again.

**Principle:** place constraints at *the boundary where data can still be safely rejected* and ensure all paths needing protection pass through that boundary.

## 2. Validation lifecycle from API to document

Reference flow:

```mermaid
flowchart TD
    A["HTTP / Kafka / Job / CLI"] --> B["Deserialize input"]
    B --> C["Validate DTO / message"]
    C --> D["Authentication + authorization + tenant"]
    D --> E["Domain rules / normalize"]
    E --> F["Entity / command ready to write"]
    F --> G["Pre-write guard or Spring Data lifecycle validation"]
    G --> H["MappingCouchbaseConverter"]
    H --> I["KV insert / replace / upsert"]
    I --> J{"Mutation succeeded?"}
    J -->|No| K["CAS / RBAC / timeout / resource error"]
    J -->|Yes| L["Document stored in target collection"]
```

This is a **conceptual** diagram and does not claim every hook always runs in the exact order of those boxes. For instance, `ValidatingCouchbaseEventListener` is a listener for **`BeforeSaveEvent`**, i.e., after conversion, whereas a custom `BeforeConvertCallback` runs before conversion. If choosing a listener, actual ordering and event dispatch must be verified in the application context.

At each boundary, explicitly document **who is responsible**:

1. The controller verifies the payload matches the API format.
2. The service verifies access permissions, business rules, and command validity.
3. The persistence boundary verifies the final entity satisfies minimal schema constraints before writing.
4. Couchbase Server enforces the chosen KV/CAS/transaction properties; it **does not automatically run Java Bean Validation**.

## 3. Preparing dependencies and choosing the right javax/jakarta namespace

### 3.1. Spring Boot 3.x and above

Modern Bean Validation APIs use the `jakarta.validation` package. In a dependency-managed Spring Boot project, you typically need:

```groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-couchbase")
    implementation("org.springframework.boot:spring-boot-starter-validation")
}
```

The validation starter brings in an implementation such as Hibernate Validator via dependency management. Having API annotations **without an execution provider** can cause validation not to run as expected.

Common imports:

```java
import jakarta.validation.Valid;
import jakarta.validation.Validator;
import jakarta.validation.ConstraintViolation;
import jakarta.validation.ConstraintViolationException;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.Size;
import jakarta.validation.constraints.Positive;
import jakarta.validation.constraints.Pattern;
```

`@Validated` is a Spring annotation, not part of `jakarta.validation`:

```java
import org.springframework.validation.annotation.Validated;
```

### 3.2. Spring Boot 2.x / older Spring Data Couchbase

Some legacy projects use `javax.validation.*`. The `ValidatingCouchbaseEventListener` Javadoc in Spring Data Couchbase 4.4 declares a constructor accepting `javax.validation.Validator`; Javadoc 5.x/6.x declares `jakarta.validation.Validator`.

| Illustrative platform line | Bean Validation package | Note |
| --- | --- | --- |
| Spring Boot 2.x / Spring Framework 5 | `javax.validation` | Verify BOM and provider compatible with older Spring Data Couchbase. |
| Spring Boot 3.x / Spring Framework 6 | `jakarta.validation` | Do not copy `javax` imports verbatim from older articles. |
| Spring Data Couchbase 5.x/6.x | `jakarta.validation.Validator` for validating listener | Check Javadoc of **your resolved dependency version**. |

Do not mix `javax.validation.constraints.NotBlank` and `jakarta.validation.Validator` in the same model and expect the provider to process them identically. When upgrading Spring Boot/Spring Data, update imports, providers, custom constraints, and tests together.

### 3.3. Verifying a provider is present

Seeing `@Valid` in source code does not prove a provider is active. You can write an integration test with a violating DTO and confirm the endpoint returns an error, or inject `jakarta.validation.Validator` and check `validator.validate(...)` on invalid data.

In Spring Boot 3, HTTP validation and method validation rely on the Bean Validation provider in the application context. **Do not conclude every `repository.save` validates automatically just because web controllers have `@Valid`**; persistence behavior also depends on configured validating listeners/hooks.

## 4. HTTP boundary: validate request DTOs instead of exposing entities

Avoid binding `OrderDocument` directly in a controller and letting clients control properties such as ID, `@Version`/CAS, tenant ID, or auditing timestamps.

Order creation DTO:

```java
package example.shop.api;

import java.util.List;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.Positive;
import jakarta.validation.constraints.Size;

public record CreateOrderRequest(
    @NotBlank
    @Size(max = 120)
    String customerId,

    @NotBlank
    @Size(max = 32)
    String status,

    @NotEmpty
    List<@Valid CreateOrderItemRequest> items
) {
    public record CreateOrderItemRequest(
        @NotBlank String sku,
        @Positive int quantity
    ) {}
}
```

If the API requires clients to supply `quantity`, using `Integer` with `@NotNull` and `@Positive` distinguishes “omitted” from `0` more clearly than primitive `int`.

Controller:

```java
package example.shop.api;

import jakarta.validation.Valid;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
public class OrderController {

    private final OrderApplicationService orders;

    public OrderController(OrderApplicationService orders) {
        this.orders = orders;
    }

    @PostMapping
    public ResponseEntity<String> create(
            @Valid @RequestBody CreateOrderRequest request) {

        String id = orders.create(request);
        return ResponseEntity.ok(id);
    }
}
```

`OrderApplicationService` is an application business service, not a built-in Spring Data class. The controller above omits authentication; production requires proper security and authorization configuration.

In modern Spring MVC, `@Valid @RequestBody` typically triggers request object validation and errors may manifest as `MethodArgumentNotValidException`. If a method has constraints directly on parameters/return values, **method validation** may run and throw `HandlerMethodValidationException`. Design exception handling for **both** rather than catching only one.

### What DTO validation can and cannot do

`@NotBlank` checks that string content is not purely whitespace; `@Size` checks bounds; `@Positive` checks positive numbers. They do not prove `customerId` actually exists in Couchbase, do not verify ownership, do not guarantee inventory stock, and do not stop requests forging tenant IDs.

If the JSON payload cannot be parsed or has mismatched types, an error may occur **before Bean Validation** during deserialization. That is a separate input error category requiring its own clean response.

## 5. How do @NotNull, @NotEmpty, @NotBlank, and @Valid differ?

| Annotation | Applies to | Key detail to remember |
| --- | --- | --- |
| `@NotNull` | References, objects, collections | Does not require strings to be non-empty or lists to have elements. |
| `@NotEmpty` | String, array, collection, map | Disallows empty; a string containing only spaces still passes. |
| `@NotBlank` | `CharSequence` | Rejects null and whitespace-only strings. |
| `@Size(min, max)` | String, collection, map, array | `null` is generally allowed, so pair with `@NotNull`/`@NotBlank` if needed. |
| `@Email` | Email address format | Does not prove mailbox exists; null may pass without `@NotBlank`. |
| `@Positive` | Numeric types | Must be greater than 0; for nullable types, add `@NotNull`. |
| `@Pattern` | String against regex | Only checks regex syntax, not business state transitions. |
| `@Valid` | Nested properties/objects | **Triggers cascading**, is not itself a null/size constraint. |

Example:

```java
public record OrderLine(
    @NotBlank String sku,
    @NotNull @Positive Integer quantity
) {}

public record OrderPayload(
    @NotEmpty List<@Valid OrderLine> lines
) {}
```

If `@Valid` is omitted on the nested item, annotations on `OrderLine` may not be evaluated when validating `OrderPayload`. Write a test with `sku=""` inside an element to confirm cascading actually works.

## 6. Service boundary: method validation and domain invariants

Data does not always arrive via HTTP. There may be message consumers, scheduled jobs, admin CLIs, or internal services. Therefore, if a service public method needs to enforce common constraints, Spring method validation can provide a supporting layer.

Example:

```java
package example.shop.application;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

import org.springframework.stereotype.Service;
import org.springframework.validation.annotation.Validated;

@Service
@Validated
public class OrderCommandService {

    private final OrderRepository orders;

    public OrderCommandService(OrderRepository orders) {
        this.orders = orders;
    }

    public void process(
            @NotBlank String authorizedTenantId,
            @NotNull @Valid CreateOrderCommand command) {

        // Check authorization/domain rules in the flow
        // before calling repository; never trust tenantId from client.
        // ...
    }
}
```

`CreateOrderCommand` and `OrderRepository` must be defined/injected in your project. Avoid misinterpreting `authorizedTenantId` in the example as proof of permissions: **string validation is not authorization**.

Practical implementation points:

- `@Validated` on a service class enables Spring method validation via proxy/AOP when a provider is configured.
- **Self-invocation**: a method inside the same bean calling another method directly may bypass the proxy, so do not rely on `@Validated` as the sole barrier for all code paths.
- Avoid private methods or non-Spring-managed objects if relying on proxy-based method validation.
- For HTTP controllers in Spring Framework 6.1+, validation is integrated directly; you do not need `@Validated` on controller classes in every case.
- Service-level validation only protects **calls routed through the service**; repositories or SDKs called directly elsewhere can still bypass it.

### Domain invariants must use current state

For example, only allowing an order to transition from `NEW` to `CONFIRMED`:

```java
public static void requireCanConfirm(OrderDocument order) {
    if (!"NEW".equals(order.getStatus())) {
        throw new IllegalStateException(
            "Only NEW orders can be confirmed"
        );
    }
}
```

This is a **business rule**, not something to express solely with `@Pattern(regexp = "NEW|CONFIRMED")`. The annotation checks whether the status belongs to an allowed set, but cannot know the previous state or who is permitted to transition it.

If you need to verify a customer exists, stock is sufficient, or a SKU is still active, the service must read the related documents from the right keyspace. That is cross-document validation and requires considering CAS/transactions under concurrent requests.

## 7. Normalizing before validating canonical values

Suppose the client sends:

```text
status = " confirmed "
```

You can:

1. **Reject non-canonical input** at the API (requiring uppercase/no spaces).
2. **Accept input and normalize** to `CONFIRMED` before applying domain/persistence constraints.

Which choice fits depends on the API contract. Do not accidentally mutate semantically sensitive values like passwords, case-sensitive identifiers, or cryptographic signatures.

A deterministic normalizer:

```java
import java.util.Locale;
import java.util.Set;

public final class OrderStatusNormalizer {

    private static final Set<String> ALLOWED =
        Set.of("NEW", "CONFIRMED", "CANCELLED");

    private OrderStatusNormalizer() {}

    public static String normalize(String raw) {
        if (raw == null) {
            throw new IllegalArgumentException("status required");
        }

        String value = raw.trim().toUpperCase(Locale.ROOT);

        if (!ALLOWED.contains(value)) {
            throw new IllegalArgumentException(
                "Unsupported status: " + value
            );
        }

        return value;
    }
}
```

If entity constraints require `@Pattern(regexp = "NEW|CONFIRMED|CANCELLED")`, ensure **the normalizer runs before final entity validation**. For instance, a DTO permits strings with whitespace, the service normalizes, and then the persistence guard validates the normalized value.

Idempotency:

```text
normalize(normalize(x)) == normalize(x)
```

is helpful for retries and transactions. However, a pure normalizer has no responsibility to send emails, write audit events, or call brokers.

## 8. Persistence boundary: Bean Validation on entities

A Couchbase entity can carry constraints independent of DTOs:

```java
package example.shop.persistence;

import java.time.Instant;
import java.util.List;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Positive;
import jakarta.validation.constraints.Size;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.LastModifiedDate;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.repository.Scope;
import org.springframework.data.couchbase.repository.Collection;

@Document
@Scope("commerce")
@Collection("orders")
public class OrderDocument {

    @Id
    private String id;

    @NotBlank
    @Size(max = 120)
    private String customerId;

    @NotBlank
    @Pattern(regexp = "NEW|CONFIRMED|CANCELLED")
    private String status;

    @NotEmpty
    private List<@Valid Item> items;

    @Version
    private long version;

    @CreatedDate
    private Instant createdAt;

    @LastModifiedDate
    private Instant updatedAt;

    public OrderDocument() {}

    // Getters, setters, and constructors omitted.

    public record Item(
        @NotBlank String sku,
        @Positive int quantity
    ) {}
}
```

In this example:

- `@Id` manages the **document key**, not a constraint proving write permission.
- `@Version` manages CAS/optimistic locking.
- `@CreatedDate`/`@LastModifiedDate` are auditing metadata.
- `@NotBlank`/`@Pattern`/`@NotEmpty` are Bean Validation constraints.
- `@Valid` on `items` elements enables nested entity validation.
- `@Scope` and `@Collection` specify the location **within the bucket used by the repository/Template**.

**Important:** Bean Validation annotations on an entity specify **constraints to check when a Validator is invoked**. Couchbase Server knows nothing about this Java class and does not automatically reject violating JSON if another client writes directly.

## 9. Couchbase-specific API: ValidatingCouchbaseEventListener

Spring Data Couchbase provides the class:

```java
org.springframework.data.couchbase.core.mapping.event.ValidatingCouchbaseEventListener
```

This is an **application event listener** extending `AbstractCouchbaseEventListener<Object>`. Modern Javadoc defines the constructor:

```java
ValidatingCouchbaseEventListener(
    jakarta.validation.Validator validator
);
```

The listener overrides `onBeforeSave(Object source, CouchbaseDocument doc)`, making it suitable for validating entities before Spring Data-initiated mutations. If constraints are violated, the designed save flow can throw `ConstraintViolationException`.

### 9.1. Registering in a manually configured Spring Data application

If the application **does not already have Spring Boot auto-registering the listener**, you can declare a bean:

```java
import jakarta.validation.Validator;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.couchbase.core.mapping.event.ValidatingCouchbaseEventListener;

@Configuration
public class CouchbaseValidationConfiguration {

    @Bean
    ValidatingCouchbaseEventListener couchbaseValidationListener(
            Validator validator) {

        return new ValidatingCouchbaseEventListener(validator);
    }
}
```

This snippet applies to versions using `jakarta.validation.Validator`; on older 4.x lines, check `javax.validation.Validator` and corresponding dependencies.

### 9.2. Do not register twice if Spring Boot already configures it

Some Spring Boot versions include auto-configuration creating `ValidatingCouchbaseEventListener` **when a suitable Validator bean exists**, e.g., configuration using `@ConditionalOnSingleCandidate(Validator.class)`. Therefore, the safe procedure is:

1. Identify your resolved Spring Boot/Spring Data Couchbase version.
2. Check whether `ApplicationContext` already contains `ValidatingCouchbaseEventListener`.
3. Only define the bean yourself if it is absent and your application strategy requires it.
4. Write an integration test: calling `repository.save(invalidEntity)` must be blocked at the expected point.

Having two listeners of the same type can run validation twice, causing duplicate logs/metrics and confusing diagnostics. Conversely, an application constructing Templates/configuration manually in a non-standard way may **not** receive the listener via default auto-configuration.

### 9.3. Limitations due to the application event mechanism

`ValidatingCouchbaseEventListener` uses `BeforeSaveEvent`, not a direct Couchbase Server mechanism. If the application configures `ApplicationEventMulticaster` to run listeners **asynchronously**, validation may no longer act as a synchronous barrier before the mutation. For mandatory constraints that must block writes, use a deterministic pre-write guard (in the service or an appropriate synchronous callback) and **test against your actual event configuration**.

Do not rely on the listener to police direct SDK writes, SQL++ `UPDATE`, imports/ETL, or server-side expiry.

## 10. Synchronous alternative: explicit validation via Validator before writing

For a service that must guarantee invalid data never leaves the business layer, you can call `jakarta.validation.Validator` directly:

```java
package example.shop.application;

import java.util.Set;

import jakarta.validation.ConstraintViolation;
import jakarta.validation.ConstraintViolationException;
import jakarta.validation.Validator;

import org.springframework.stereotype.Component;

@Component
public class OrderEntityGuard {

    private final Validator validator;

    public OrderEntityGuard(Validator validator) {
        this.validator = validator;
    }

    public void requireValid(OrderDocument entity) {
        Set<ConstraintViolation<OrderDocument>> errors =
            validator.validate(entity);

        if (!errors.isEmpty()) {
            throw new ConstraintViolationException(errors);
        }
    }
}
```

The service validates the **normalized** instance:

```java
public void createNewOrder(OrderDocument order) {
    order.setStatus(
        OrderStatusNormalizer.normalize(order.getStatus())
    );

    entityGuard.requireValid(order);
    orderRepository.save(order);
}
```

This is an **illustrative method** of a service with `entityGuard` and `orderRepository` dependencies; class/constructor boilerplate is omitted.

Benefits:

- Guarantees validation runs **before the save call** on this service path.
- Independent of event publishing mechanisms or async listeners.
- Easy to unit test validation errors without Couchbase.
- Supports validating constraints **by group** when intentional.

Limitation: callers invoking the repository directly and **bypassing the service** can still write invalid data. If that is possible, add a shared guard layer/architectural enforcement or a pre-convert callback, and test all write paths.

## 11. BeforeConvertCallback: a guard when all Spring Data saves must be protected

Couchbase provides `BeforeConvertCallback<T>`:

```java
T onBeforeConvert(T entity, String collection);
```

It is an **EntityCallback** whose returned result is used by the framework before mapping. You can combine normalization and validation in one callback, keeping the order between the **two steps inside the callback** explicit:

```java
package example.shop.persistence;

import java.util.Set;

import jakarta.validation.ConstraintViolation;
import jakarta.validation.ConstraintViolationException;
import jakarta.validation.Validator;

import org.springframework.data.couchbase.core.mapping.event.BeforeConvertCallback;
import org.springframework.stereotype.Component;

@Component
public class OrderBeforeConvertValidation
        implements BeforeConvertCallback<OrderDocument> {

    private final Validator validator;

    public OrderBeforeConvertValidation(Validator validator) {
        this.validator = validator;
    }

    @Override
    public OrderDocument onBeforeConvert(
            OrderDocument entity, String collection) {

        entity.setStatus(
            OrderStatusNormalizer.normalize(entity.getStatus())
        );

        Set<ConstraintViolation<OrderDocument>> errors =
            validator.validate(entity);

        if (!errors.isEmpty()) {
            throw new ConstraintViolationException(errors);
        }

        return entity;
    }
}
```

**Notes:**

- `@Component` must be scanned in the Spring context used by the repository/Template.
- Do not send emails, write audit events, or call external APIs inside the callback.
- `collection` is only the collection name; do not use it as proof the caller is authorized for a tenant.
- If auditing also modifies the entity, check callback ordering and avoid placing a mandatory constraint on an auditing field **before auditing populates it**.
- Another `ValidatingCouchbaseEventListener` may exist: in that case both the guard and listener may validate. Pick one strategy and avoid unnecessary duplicate overhead.
- This callback belongs to the **imperative API**; reactive paths need the corresponding reactive callback.
- Does not guarantee direct SDK calls, SQL++ DML, or bulk operations pass through the hook.

### Why not use BeforeSaveEvent to modify entities?

Application events depend on `ApplicationEventMulticaster`; when configured asynchronously, listener timing relative to the mutation is non-deterministic. `EntityCallback` is better suited when **ordered entity modifications** are needed. Even when using Bean Validation in an existing event listener, understand the event dispatch path and verify it is synchronous when treated as a mandatory barrier.

## 12. Validation Groups: create, update, and schema versions

An object may have different constraints on creation versus update.

Defining group markers:

```java
public interface OnCreate {}
public interface OnUpdate {}
```

Illustrative DTO:

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

public record WriteOrderRequest(

    @NotBlank(groups = {OnCreate.class, OnUpdate.class})
    @Size(max = 32, groups = {OnCreate.class, OnUpdate.class})
    String status,

    @NotNull(groups = OnUpdate.class)
    String orderId
) {}
```

Controller selecting groups:

```java
import org.springframework.validation.annotation.Validated;

@PostMapping("/orders")
public void create(
    @Validated(OnCreate.class) @RequestBody WriteOrderRequest body) {
    // ...
}

@PutMapping("/orders/{id}")
public void update(
    @PathVariable String id,
    @Validated(OnUpdate.class) @RequestBody WriteOrderRequest body) {
    // ...
}
```

These controller methods/annotations are illustrative only; production requires a full controller class, web imports, authorization, and verifying the path ID **matches** the domain command. Usually it is cleaner to use **separate DTOs for create and update** instead of one DTO overloaded with complex groups.

**Important note about groups:** when calling `validator.validate(entity, OnCreate.class)`, constraints belonging only to the default `Default` group may **not** run unless you include them in the evaluated group. Design explicit group inheritance/sequences or specify all applicable groups.

A default `ValidatingCouchbaseEventListener` normally validates against the **Default group**; do not assume it knows whether a request is a create or update to apply a different group.

## 13. PATCH is not PUT: handle partial updates carefully

A PATCH payload:

```json
{
  "status": "CONFIRMED"
}
```

typically omits `customerId`, `items`, and other fields. Applying **full-entity** `@NotBlank` constraints directly to a PATCH DTO upon deserialization causes omitted fields to appear null and wrongly fail the request.

A safe design:

1. Accept a PATCH DTO containing only editable fields, distinguishing **omitted** from **explicitly null** if semantics require.
2. Validate syntax of provided values.
3. Load the existing document from the right collection/tenant.
4. Check authorization and update preconditions.
5. Apply the patch to the existing entity, **forbidding arbitrary edits to `tenantId`/CAS/`id`**.
6. Normalize the new state.
7. Validate the **entire merged entity** with Bean Validation.
8. Save with CAS/optimistic locking.
9. Handle retries via load → merge → revalidate, never blindly retrying a stale entity.

Thus, **“null field” is not always an error** on a PATCH DTO; yet the final entity before save can still be required to satisfy `@NotNull`.

### Design flaw example

```java
// Unsafe: if fields omitted in PATCH are set to null,
// this can accidentally wipe valid data on an existing entity.
repository.save(requestMapper.toEntity(patchRequest));
```

Do not map a partial entity straight into `save()` to replace the whole document without loading current state first.

## 14. Nested validation and cross-field constraints

Bean Validation supports validating nested objects via `@Valid`:

```java
public record ShippingAddress(
    @NotBlank String street,
    @NotBlank String countryCode
) {}

public record OrderDeliveryRequest(
    @NotNull @Valid ShippingAddress address
) {}
```

You can define custom constraints for relationships between **fields within the same object**, such as `deliveryDate` must be after `orderDate`; that is an object-level or domain validation concern.

However, the following rules **cannot** be solved purely by local constraints:

- Does the customer ID exist in the `customers` collection?
- Is the SKU still active with sufficient inventory?
- Is the email unique across the entire tenant?
- Is the caller authorized to change payment details?
- Are an order and an inventory document updated atomically?

These are cross-document or authorization checks requiring services, transactions, or key design. Couchbase does not have simple relational unique constraints across arbitrary SQL++ queries; when uniqueness is needed, consider **deterministic document keys and atomic insert operations**, or appropriate transaction/coordination design. Running a SQL++ `SELECT` checking “email does not exist” before `INSERT` **does not prevent race conditions on its own**.

## 15. Which phase does ValidatingCouchbaseEventListener run in?

In modern Spring Data Couchbase, the listener provides:

```java
void onBeforeSave(Object source, CouchbaseDocument document);
```

To understand its role, compare hooks:

| Hook | When | Can modify the entity being written per contract? |
| --- | --- | --- |
| `BeforeConvertCallback<T>` | Before converter builds document representation | **Yes**: returns new/modified entity. |
| `BeforeSaveEvent<T>` | After building storage representation, before mutation via Spring Data | Do not rely on listeners for ordered entity mutation. |
| `ValidatingCouchbaseEventListener` | Listener for `BeforeSaveEvent` | **Validates** entity, not a normalizer. |
| `AfterSaveEvent<T>` | Post-save observation on supported paths | Too late to act as a pre-write guard. |
| `AfterConvertCallback<T>` | After reading/materializing entity | Useful to enrich object in JVM, does not auto-persist. |

If a normalizer runs in `BeforeConvertCallback`, `ValidatingCouchbaseEventListener` on `BeforeSaveEvent` can validate the normalized value along that Spring Data flow. However, if another listener mutates entities or the event multicaster is asynchronous, test against your exact running configuration.

**Do not use `AfterConvertCallback` to “fix up” invalid data and assume the JSON in Couchbase was repaired.** That is the read phase; persisting fixes requires a new mutation with authorization/CAS checks.

## 16. Reactive validation: use reactive callbacks or service guards

Reactive Spring Data Couchbase uses `ReactiveCouchbaseRepository`/`ReactiveCouchbaseTemplate`. The reactive callback is `ReactiveBeforeConvertCallback<T>` returning `Publisher<T>`.

Non-blocking validation example:

```java
package example.shop.persistence;

import java.util.Set;

import jakarta.validation.ConstraintViolation;
import jakarta.validation.ConstraintViolationException;
import jakarta.validation.Validator;

import org.springframework.data.couchbase.core.mapping.event.ReactiveBeforeConvertCallback;
import org.springframework.stereotype.Component;

import reactor.core.publisher.Mono;

@Component
public class ReactiveOrderGuard
        implements ReactiveBeforeConvertCallback<OrderDocument> {

    private final Validator validator;

    public ReactiveOrderGuard(Validator validator) {
        this.validator = validator;
    }

    @Override
    public Mono<OrderDocument> onBeforeConvert(
            OrderDocument entity, String collection) {

        entity.setStatus(
            OrderStatusNormalizer.normalize(entity.getStatus())
        );

        Set<ConstraintViolation<OrderDocument>> errors =
            validator.validate(entity);

        if (!errors.isEmpty()) {
            return Mono.error(
                new ConstraintViolationException(errors)
            );
        }

        return Mono.just(entity);
    }
}
```

The callback above runs local Bean Validation with no network calls. `Mono` is a subtype of `Publisher`. If the normalizer can throw, ensure validation errors propagate cleanly through the reactive pipeline and verify with tests.

### Do not block the event loop

Never place blocking DB queries or blocking HTTP calls inside a custom `ConstraintValidator` or reactive callback. If a rule must query an external service, move it to **service-layer business validation** using reactive APIs or appropriate orchestration.

Example routing in a reactive service:

```java
public Mono<OrderDocument> saveChecked(
        OrderDocument order) {

    return Mono.defer(() -> {
        entityGuard.requireValid(order);
        return reactiveOrderRepository.save(order);
    });
}
```

This is an illustrative approach; if normalization must precede `entityGuard`, call the normalizer explicitly or use ordered callbacks. `Mono.defer` ensures validation runs upon subscription and re-runs on retry/resubscribe. Therefore, validation must **not contain non-repeatable side effects**.

Do not treat creating a `Mono` as proof data was validated/saved; use `StepVerifier` in integration tests to subscribe.

## 17. Access paths that can bypass Spring Data Bean Validation

| Write path | Does validation run automatically? | Control strategy |
| --- | --- | --- |
| HTTP `@Valid @RequestBody` | Yes if provider/web config is valid | Protects request syntax; does not protect other write paths. |
| Service bean `@Validated` | Yes if invocation goes through proxy and method validation works | Enforces service contract; watch out for self-invocation. |
| `CouchbaseRepository.save(entity)` | Possible via `ValidatingCouchbaseEventListener` if registered/supported | Test bean presence and save error on invalid entity. |
| `CouchbaseTemplate.upsertById(Entity.class)...one(entity)` | Possible via corresponding lifecycle | Integration test on actual Template. |
| `ReactiveCouchbaseRepository.save` | Must verify reactive path and registered callbacks | Can use `ReactiveBeforeConvertCallback` and test subscriber. |
| Java SDK `collection.upsert(id, JsonObject)` | **Does not** trigger JVM Bean Validation/Spring Data callbacks | Dedicated validator/application guard in service/job. |
| Direct SQL++ `UPDATE/INSERT/DELETE` | **Does not** run per-entity Spring Data callbacks | Validation/schema policy in DML path, controlled queries. |
| XDCR, import/ETL, migration | **Does not** automatically run listeners in the Spring app | Dedicated validation in import pipeline; data reconciliation. |
| Server-side TTL document deletion | Not a Spring Data save/delete operation | Separate expiry policy and monitoring. |

**Consequence:** if you require a guarantee that “every document has a valid `status`,” adding a callback only in application A is insufficient when application B or an SDK script writes to the same collection.

## 18. Data read from Couchbase may be invalid

A collection may contain old documents, documents written by another version, or data imported before you added new constraints.

Example:

```json
{
  "status": "X",
  "customerId": "",
  "items": []
}
```

When a repository reads this, the Spring Data converter may still instantiate the entity if the JSON technically matches mapping. **Persistence validation on save does not automatically imply validation on read**.

There are three options depending on business needs:

1. **Reject on read at critical boundaries:** when data must be strictly valid before billing or confirmation, validate the entity after reading and reject processing if violated.
2. **Quarantine/report:** during migration, record IDs of invalid documents for cleanup/reconciliation.
3. **Compatibility adapter:** accept old schemas in a controlled way, converting them to the new domain model before executing business logic.

Avoid wiring an `AfterConvertCallback` that unconditionally throws on every legacy document and accidentally breaks reporting reads without a migration plan.

### Separating integrity checks from mapping

You can define a helper:

```java
public OrderDocument requireValidStoredOrder(
        OrderDocument document, Validator validator) {

    Set<ConstraintViolation<OrderDocument>> violations =
        validator.validate(document);

    if (!violations.isEmpty()) {
        throw new ConstraintViolationException(violations);
    }

    return document;
}
```

This snippet belongs in a service/domain guard and needs imports for `java.util.Set`, `jakarta.validation.*`, and `OrderDocument`'s package. Use it at **read boundaries** requiring valid data, not indiscriminately on every query/projection.

## 19. Validation does not replace CAS, indexes, TTL, or transactions

### 19.1. CAS and optimistic locking

Couchbase uses CAS per document. Spring Data `@Version` helps guard against stale updates. Validation can confirm `quantity > 0` before saving, yet a concurrent request can change stock or status after your check.

When consistency under concurrency is needed:

1. Read the document and CAS/version.
2. Check domain invariants against current state.
3. Apply changes.
4. Validate the resulting entity.
5. Save with CAS or inside an appropriate transaction.
6. On conflict, load → revalidate → retry within bounds.

Never infinitely retry the same stale entity/version. `@Version` is an opaque CAS value, not an application-managed counter.

### 19.2. SQL++ indexes are not constraints

Indexes accelerate queries by `status` or `customerId`. They do not enforce `@NotBlank` or `@Pattern` from Java entities.

Query:

```sql
SELECT META(o).id AS documentId, o.status
FROM `shop`.`commerce`.`orders` AS o
WHERE o.status = "CONFIRMED";
```

may skip documents with invalid statuses, but **does not mean invalid documents were blocked on write**. If you use queries to check uniqueness or current state, also consider scan consistency and race conditions.

### 19.3. TTL and auditing

`@CreatedDate` is creation timestamp metadata; TTL/expiry is an expiration policy. `@NotNull` on `createdAt` may depend on auditing having populated the field in the right phase. Do not force create DTOs to include client-supplied `createdAt`.

A document expiring on the server does not pass through Java Bean Validation or Spring Data delete callbacks.

### 19.4. Transactions and side effects

A validator only determines whether data is valid at the moment of inspection. It does not create transactions across multiple documents, ensure an audit event is written alongside an order, or guarantee an email is sent once. Use Couchbase transactions/outbox/workflows when business rules require them.

If transactions retry, validation logic should be deterministic and avoid calling external services inside a `ConstraintValidator` or callback.

## 20. Tenant isolation and security: which boundaries cannot be replaced?

A DTO with `@NotBlank String tenantId` does not stop a caller from passing another tenant's ID. `@Pattern(regexp = "tenant_[a-z0-9]+")` only validates **shape**, not permissions.

Correct flow:

```text
Authenticated principal
  -> requested tenant ID
  -> verify current membership + permissions
  -> resolve trusted tenant registry
  -> select bucket.scope.collection
  -> domain + Bean Validation
  -> write with appropriate CAS/transaction
```

Especially with a shared collection storing `tenantId`, every query/read/write must be scoped to the authorized tenant. Never pass untrusted input scope/collection names directly into `CouchbaseTemplate.inScope(...)` or SQL++ `FROM`.

If a 403 or 404 occurs after DTO validation succeeds, do not blame “Bean Validation not working”; that is likely authorization or keyspace routing.

## 21. Designing validation errors and API responses

An API should distinguish:

| Error group | Example | Response handling |
| --- | --- | --- |
| Payload parse/format | Wrong JSON type or malformed structure | 400 with input error. |
| DTO Bean Validation | Blank `customerId`, `quantity <= 0` | 400 or API-contract status, reporting only safe field names. |
| Method validation | `@NotBlank` on service/controller parameter | Framework validation error mapped to consistent response. |
| Domain rule | `CANCELLED` status cannot be re-confirmed | 409/422 per API design, not confused with syntax errors. |
| Authorization | Caller lacks tenant permissions | 403 or appropriate resource-hiding policy. |
| CAS conflict | Entity updated concurrently | 409, or controlled retry. |
| Persistence validation | Event listener/guard throws `ConstraintViolationException` | Controlled logging; map if input-driven, avoid leaking internal data. |
| Resource/Query Service | Missing scope/collection/index, timeout | Distinct infrastructure error; do not turn into “invalid field.” |

To avoid leaking sensitive information, do not return raw entities/JSON, tokens, internal keyspaces, or technical exception messages to clients. For `ConstraintViolation`, return field paths and controlled messages; localize messages if needed.

A `@RestControllerAdvice` should handle at least all input validation paths your application uses; do not catch every exception and return a generic 400, which masks infrastructure failures.

## 22. Unit testing Bean Validation without Couchbase Server

JUnit 5 example using a real `Validator` from the provider:

```java
import jakarta.validation.Validation;
import jakarta.validation.Validator;
import example.shop.api.CreateOrderRequest;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.junit.jupiter.api.Assertions.assertFalse;

class CreateOrderValidationTest {

    private static final jakarta.validation.ValidatorFactory FACTORY =
        Validation.buildDefaultValidatorFactory();

    private static final Validator VALIDATOR = FACTORY.getValidator();

    @AfterAll
    static void closeFactory() {
        FACTORY.close();
    }

    @Test
    void rejectBlankCustomer() {
        var invalid = new CreateOrderRequest(
            "  ",
            "NEW",
            java.util.List.of(
                new CreateOrderRequest.CreateOrderItemRequest(
                    "SKU-1", 2
                )
            )
        );

        assertFalse(VALIDATOR.validate(invalid).isEmpty());
    }

    @Test
    void acceptSyntacticallyValidRequest() {
        var valid = new CreateOrderRequest(
            "customer::42",
            "NEW",
            java.util.List.of(
                new CreateOrderRequest.CreateOrderItemRequest(
                    "SKU-1", 2
                )
            )
        );

        assertTrue(VALIDATOR.validate(valid).isEmpty());
    }
}
```

The example initializes `ValidatorFactory` once per test class, obtains a real `Validator` from the provider, and closes the factory afterward. The key is testing with a **real provider**, not mocking `Validator` to always return an empty set.

Add a test for nested invalid items (`sku=""`, `quantity=0`) to confirm `List<@Valid ...>` actually cascades.

## 23. Integration test proving the repository blocks invalid data

Validator unit tests cannot prove `ValidatingCouchbaseEventListener` was registered by Spring Boot or that the Template emits events. Integration tests should use a Couchbase test instance and a near-production context.

Scenario:

1. Provision bucket `shop`, scope `commerce`, collection `orders`.
2. Enable the Bean Validation provider and confirm the listener or callback bean exists per your chosen strategy.
3. Create an `OrderDocument` with `customerId="  "` or `status="INVALID"`.
4. Call `orderRepository.save(invalid)` within the real `ApplicationContext`.
5. Assert the expected validation exception, and verify Java SDK `collection.exists(id)` returns false.
6. Call `couchbaseTemplate.upsertById(...)` to verify the Template path used by the app.
7. Test a successful write with a valid entity and inspect the JSON independently via the Java SDK.
8. If using `ReactiveCouchbaseRepository`, also test with `StepVerifier`.
9. Run a test using the SDK directly to intentionally write invalid data in the test environment; confirm it is **not blocked by Spring Data's Java listener**, making the protection boundary explicit.

Pseudo-code:

```java
String id = "it::invalid::" + java.util.UUID.randomUUID();

OrderDocument invalid = new OrderDocument();
invalid.setId(id);
invalid.setCustomerId("  ");
invalid.setStatus("NEW");

org.junit.jupiter.api.Assertions.assertThrows(
    jakarta.validation.ConstraintViolationException.class,
    () -> orderRepository.save(invalid)
);

boolean exists = sdk.bucket("shop")
    .scope("commerce")
    .collection("orders")
    .exists(id)
    .exists();

org.junit.jupiter.api.Assertions.assertFalse(exists);
```

This is a **test body**, assuming the entity has setters and `OrderRepository` and `sdk` are injected/initialized; the collection and Bean Validation listener must be configured. Because exception translation varies across Spring Data/Spring Boot versions, you may need to assert the cause chain or a version-specific wrapper; never catch all exceptions and pass.

### Verifying the bean is registered

You can verify in the test context that **exactly one** `ValidatingCouchbaseEventListener` bean exists if your strategy relies on it. If using a callback-based pre-save guard instead, verify the `BeforeConvertCallback` bean is scanned and actually invoked.

A strong test should **fail loudly if the Bean Validation listener/callback is disabled**, rather than only calling `Validator.validate(...)` manually.

## 24. Reactive integration tests and subscription

Example:

```java
import reactor.test.StepVerifier;

StepVerifier.create(
    reactiveOrderRepository.save(invalid)
)
.expectErrorMatches(error ->
    error instanceof jakarta.validation.ConstraintViolationException
        || hasValidationCause(error)
)
.verify();
```

`hasValidationCause(error)` is a **custom application test helper** for walking the cause chain, not a built-in Reactor API. Do not use this snippet without defining the helper. Ensure the test asserts the exact error type rather than letting any exception pass.

Also verify the document **does not exist** in the collection after the publisher errors. With reactive callbacks, validation happens upon subscription; creating a `Mono` without subscribing tests nothing.

If validation logic depends on user/tenant, avoid passing it through mutable `ThreadLocal` without context propagation. Pass authorized info explicitly from the service or use proper Reactor/Spring Security context.

## 25. Test matrix and regression checks on upgrade

| Test | Path | What to prove |
| --- | --- | --- |
| V01 | `@Valid @RequestBody` | Invalid DTO returns appropriate input error. |
| V02 | Nested `List<@Valid Item>` | Invalid item is detected. |
| V03 | Service `@Validated` | Calls through proxy are blocked; do not rely on self-invocation. |
| V04 | Programmatic `Validator.validate` | Entity constraints are applied accurately. |
| V05 | `ValidatingCouchbaseEventListener` | Properly configured bean exists and blocks invalid save. |
| V06 | `BeforeConvertCallback` guard | Normalize → validate → nothing written on failure. |
| V07 | `CouchbaseTemplate` | Template write path is also protected if required by design. |
| V08 | Reactive callback | Publisher errors on subscribe for invalid entity. |
| V09 | Direct SDK | No false assumption that Spring listeners block SDK writes. |
| V10 | SQL++ UPDATE | Direct DML does not trigger per-entity validation events. |
| V11 | PATCH | Merge then validate full entity without clearing omitted fields. |
| V12 | Create/update groups | Right group runs without unintentionally skipping `Default`. |
| V13 | Tenant isolation | Valid DTO from wrong-tenant user is still rejected. |
| V14 | CAS race | On conflict, reload/revalidate against fresh state. |
| V15 | Legacy data | Old schema-invalid documents handled per compatibility/migration plan. |

Each test should use unique IDs, isolated fixtures, never run against a production cluster, and use the Java SDK as an **independent oracle** to verify persistence results.

## 26. Common errors and fixes

| Symptom | Likely cause | Solution |
| --- | --- | --- |
| Entity has `@NotBlank` yet repository still saves invalid data | No listener/guard active, or API path bypasses it | Check Bean Validation beans, lifecycle, and integration tests. |
| `@Valid` on DTO has no effect | Missing provider, wrong `javax/jakarta` import, or misplaced annotation | Add validation starter, check provider and binding. |
| `ValidatingCouchbaseEventListener` registered twice | Both manual declaration and Boot auto-configuration | Inspect bean graph, pick one strategy. |
| Validation listener logs error yet document still saves | Async event multicaster or non-blocking path | Place synchronous guard before write; check event config. |
| Method validation skipped when called within same service | Self-invocation bypasses AOP proxy | Call through proxy/bean or validate explicitly at service boundary. |
| PATCH DTO fails for missing required entity fields | Applying full-entity constraints to partial payload | Use a PATCH DTO, merge into loaded entity, then validate. |
| Nested item constraints ignored | Missing `@Valid` on nested element/property | Add cascading and unit tests. |
| Validating create group drops common constraints | `Default` group does not run automatically when specifying custom group | Define group inheritance/sequence or specify groups explicitly. |
| Entity audit field `createdAt` is null before save | Auditing has not populated it at the checked phase | Avoid premature `@NotNull` on audit fields or verify ordering. |
| Validating listener skips SDK upsert | Direct SDK bypasses Spring Data | Validate in job/service before SDK call. |
| SQL++ update creates constraint-violating values | Server DML does not invoke JVM Bean Validation | Enforce policy in DML/migration scripts and test data. |
| Repository query returns schema-invalid data | Validation on save does not imply validation on read | Add read-boundary integrity checks for sensitive flows. |
| `@Email` accepts null | Format constraint permits null | Pair with `@NotBlank` if email is required. |
| Duplicate customer/email after two requests | Existence check query raced | Design deterministic keys/atomic insert or transactions. |
| Validator makes HTTP call and blocks requests | Custom constraint performs external I/O | Move business checks to service with timeouts/circuit breakers. |
| Multi-tenant data slips past validation | Tenant ID pattern is not authorization | Check membership, permissions, and keyspace before DB. |
| CAS conflict returned as “validation error” | Mixing distinct error categories | Classify conflicts, infrastructure, and validation clearly. |

## 27. Applied questions

**Question 1.** An entity has `@NotBlank String status`. Calling Java SDK `collection.upsert(id, JsonObject.create().put("status", ""))`—is it guaranteed to be rejected?

**Answer:** No. Direct Java SDK calls know nothing about Spring Data entity Bean Validation. Validate at the SDK write path or via other system controls.

**Question 2.** Does `@Valid @RequestBody` alone protect a scheduled job that saves entities?

**Answer:** No. Jobs do not pass through controllers. You need service-level guards or persistence validation for required write paths.

**Question 3.** Which validation listener class does Spring Data Couchbase provide?

**Answer:** `ValidatingCouchbaseEventListener`, running on `BeforeSaveEvent` when registered in the Spring context and when Spring Data publishes the event. Some Spring Boot versions auto-configure this bean.

**Question 4.** Why validate in `BeforeConvertCallback` or the service if validation must block mutations?

**Answer:** Those are synchronous, controllable checkpoints before the write. An asynchronous mapping event listener cannot guarantee blocking the mutation in time.

**Question 5.** If a DTO sends `status = " confirmed "` and the entity has `@Pattern(regexp = "CONFIRMED|NEW")`, what should you do?

**Answer:** Align on the API contract: either reject non-canonical input at the DTO, or normalize before running final entity validation.

**Question 6.** Why are `@NotNull` and `@Valid` often paired on a required nested object?

**Answer:** `@NotNull` requires the object to be present; `@Valid` triggers validation of constraints inside the object when present.

**Question 7.** A PATCH containing only `status` is rejected due to `customerId=null`. Where is the bug?

**Answer:** Full-entity constraints are likely being applied directly to the partial DTO. Merge the patch onto the loaded entity and then validate the full state.

**Question 8.** Does a `@Validated` service automatically validate when method A calls method B on the same bean?

**Answer:** Not guaranteed. With AOP proxies, self-invocation typically bypasses the proxy. Design clear boundaries or validate explicitly.

**Question 9.** Does Bean Validation guarantee email uniqueness when two concurrent requests create users?

**Answer:** No. That is a cross-document concurrency constraint; use appropriate key/insert design or transactions.

**Question 10.** Why shouldn't `@CreatedDate` be used as a marker for when a document expires?

**Answer:** Audit timestamps and TTL/expiry are two different mechanisms. Spring Data auditing does not replace Couchbase server expiry policies.

## 28. Code review checklist

- [ ] Validation boundaries identified for HTTP, message consumers, services, repositories, SDK, and migrations.
- [ ] Correct `jakarta.validation` or `javax.validation` package matches dependency version.
- [ ] Real Bean Validation provider present, not just API annotations.
- [ ] Controllers validate DTOs rather than binding all entity/auditing/CAS fields directly from clients.
- [ ] Nested objects/collections have `@Valid` in the right places.
- [ ] `@NotBlank`, `@NotEmpty`, and `@NotNull` are not confused.
- [ ] Authorization/tenant routing happens before DB access; syntactically valid `tenantId` does not mean authorized.
- [ ] Business state transitions are enforced in services/aggregates.
- [ ] Canonical normalization is ordered cleanly before final entity validation.
- [ ] Create/update/PATCH are separated; PATCH merges and validates the complete entity.
- [ ] If using `ValidatingCouchbaseEventListener`, know who creates the bean and ensure no duplicate registration.
- [ ] If event multicaster is async, do not treat the listener as a mandatory write barrier.
- [ ] If using `BeforeConvertCallback`, keep validation pure, avoiding side effects and blocking I/O.
- [ ] Reactive callbacks use the right interface and are tested with subscribers.
- [ ] Dedicated policies exist for direct SDK, SQL++ DML, ETL, and legacy data.
- [ ] Indexes, CAS, transactions, and TTL are not treated as Bean Validation.
- [ ] Unit tests cover the provider and integration tests prove invalid entities are not persisted.
- [ ] API responses separate input, domain, authorization, CAS, and infrastructure errors.
- [ ] Negative tests cover cross-tenant access and concurrent write races.
- [ ] On Spring Boot/Spring Data upgrades, re-run `javax/jakarta`, listener registration, and method validation tests.

## Conclusion

**Bean Validation is effective when placed at the right boundaries with an active enforcement mechanism.** Use `@Valid` on request DTOs, `@Validated` or explicit validators in services, domain rules for business decisions, and an appropriate persistence guard/listener when blocking invalid entities from reaching Couchbase. Spring Data Couchbase offers `ValidatingCouchbaseEventListener`, but verify bean registration, event-emitting API paths, and dispatch mode before relying on it as a write barrier.

When using `BeforeConvertCallback`, prioritize **deterministic normalization followed by validation**, avoiding external calls or executing business transactions inside it. In shared-collection/multi-tenant setups, syntactic validation does not replace access control; for SQL++, direct SDK calls, imports/ETL, and legacy data, add complementary boundaries. Finally, tests must prove invalid data **never appears in the target `bucket.scope.collection`**, rather than merely checking that an annotation exists in source code.

## References

1. [Spring Data Couchbase — Modeling Entities: Validation](https://docs.spring.io/spring-data/couchbase/reference/6.0/couchbase/entity.html): validation annotation examples, `LocalValidatorFactoryBean`, `ValidatingCouchbaseEventListener`, and save errors.
2. [Spring Data Couchbase — ValidatingCouchbaseEventListener Javadoc](https://docs.spring.io/spring-data/couchbase/reference/6.0/api/java/org/springframework/data/couchbase/core/mapping/event/ValidatingCouchbaseEventListener.html): `jakarta.validation.Validator` constructor and `onBeforeSave` method.
3. [Spring Data Couchbase 4.4 — ValidatingCouchbaseEventListener Javadoc](https://docs.spring.io/spring-data/couchbase/docs/4.4.16/api/org/springframework/data/couchbase/core/mapping/event/ValidatingCouchbaseEventListener.html): `javax.validation.Validator` signature for older lines.
4. [Spring Data Couchbase — BeforeConvertCallback Javadoc](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/core/mapping/event/BeforeConvertCallback.html): pre-conversion entity callback and return type.
5. [Spring Data Commons — Entity Callbacks](https://docs.spring.io/spring-data/commons/reference/entity-callbacks.html): callbacks vs. application events, bean registration, and synchronous/reactive differences.
6. [Spring Framework — Validation in Spring MVC](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-validation.html): `@Valid`, `@Validated`, method validation, and exceptions.
7. [Spring Boot — Validation](https://docs.spring.io/spring-boot/3.5/reference/io/validation.html): Bean Validation providers and method validation.
8. [Jakarta Validation Specification](https://jakarta.ee/specifications/bean-validation/3.1/): constraints, groups, cascaded validation, and validation rules.
9. [Spring Data Couchbase — Repository Support](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): repositories/KV/SQL++ and entity mapping.
