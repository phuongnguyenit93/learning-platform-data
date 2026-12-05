# Ordered, @Order, and Callback Ordering

## 1. Why Can Functionally Correct Callbacks Still Behave Incorrectly?

Suppose an order receives a customer code `" cus-000123 "`. One callback normalizes the code to `"CUS-000123"`, while another callback validates the code against a required pattern. Both are correct in isolation, yet if validation runs before normalization, valid data can be rejected unintentionally.

In the **Lifecycle and Callbacks** chapter of the **SPRING_DATA_COMMONS** module, this lesson explains how to use `Ordered` and `@Order` to express processing order. The goal is to understand Spring Data's shared callback chain while respecting the boundaries of checkpoints and the storage module actually invoking callbacks.

Order should be described through explicit relationships: normalize before validating; validate before steps observing already-valid data. Looking only at a list of numbers without knowing what state each step expects makes configuration hard to maintain.

| Callback | Expected Input | Step Output |
| --- | --- | --- |
| Normalize | Customer code may contain whitespace or lowercase letters | Code in canonical representation |
| Validate | Already-normalized code | Valid entity or explicit error |
| Observe | Entity having passed earlier steps | Continues with the current result |

If steps have no dependency relationship, you may not need to impose a specific order between them. If one step depends on the output of another, express that relationship through configuration and verify the behavior.

## 2. Understanding the Callback Chain Before Choosing an Order

### 2.1. Later Callbacks Receive the Previous Callback's Result

`EntityCallback<T>` binds to a domain type via generics. Multiple matching callbacks are invoked sequentially, and the result of the previous callback becomes the input to the next callback. Ordering can be declared using `Ordered` or `@Order`. [EntityCallback API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/mapping/callback/EntityCallback.html).

```mermaid
flowchart LR
    A[Input entity] --> B[Normalize: order 20]
    B --> C[Validate: order 40]
    C --> D[Observe: order 60]
    D --> E[Checkpoint resulting entity]
```

With immutable objects, the normalization callback can return a new instance. The validation callback must see that instance. The caller must also continue using the final result rather than discarding it and reusing the original object.

### 2.2. Selecting the Callback Set Before Sorting

Not every callback in the application participates in a single list. The infrastructure also evaluates the callback type and compatible entity type. A callback for `Customer` does not automatically run for `PurchaseOrder`; an after-save callback is not in the same checkpoint as a before-convert callback.

Commons' callback discovery implementation filters matching callbacks and then uses `AnnotationAwareOrderComparator` to sort the list. This is a detail to understand the mechanism, not an internal API that application code should invoke directly. [EntityCallbackDiscoverer Source](https://raw.githubusercontent.com/spring-projects/spring-data-commons/main/src/main/java/org/springframework/data/mapping/callback/EntityCallbackDiscoverer.java).

Before changing an order value, verify that the callback is actually registered, selected for the domain type, and invoked at the checkpoint being observed.

## 3. Order Value Rules

### 3.1. Lower Numbers Have Higher Priority

Among regular callbacks using `Ordered` or `@Order`, smaller order numbers are processed before larger ones. Negative values are valid; `0` is not a special boundary switching to a different mechanism.

`Ordered.HIGHEST_PRECEDENCE` corresponds to `Integer.MIN_VALUE`, and `Ordered.LOWEST_PRECEDENCE` corresponds to `Integer.MAX_VALUE`. Callbacks with the same order have no guaranteed relative order. [Ordered API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/Ordered.html).

| Value | Interpretation Within a Regular Order Group |
| --- | --- |
| `-100` | Runs before `0` |
| `0` | Runs before `20` |
| `20` | Runs before `40` |
| `40` | Runs before `60` |
| `LOWEST_PRECEDENCE` | Lowest priority in the corresponding comparator mechanism |

Do not compute `HIGHEST_PRECEDENCE - 1` or `LOWEST_PRECEDENCE + 1`: these are integer boundaries and arithmetic can overflow. Usually a small set of numbers with gaps between steps is sufficient to express application relationships.

### 3.2. Callbacks Without a Declared Order

An object providing no order is treated by the comparator as having `LOWEST_PRECEDENCE`. With multiple objects at that same level, do not rely on bean name order, class name, or source-code declaration order to build business logic. [OrderComparator API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/OrderComparator.html).

If two callbacks both use order `40` and one requires the result of the other, the configuration does not sufficiently express the requirement. Happening to run in the desired order on the current machine does not constitute a contract worth relying on.

### 3.3. Exception to Recognize: PriorityOrdered

`PriorityOrdered` is prioritized by the comparator ahead of the regular `Ordered` group. If an application introduces this type into the chain, you cannot simply lump every number into a single ascending list and ignore priority tiers.

The examples in this lesson do not use `PriorityOrdered`. For regular business callbacks, start with `Ordered` or `@Order` and inspect infrastructure callbacks in the same checkpoint before extending priority mechanisms.

## 4. Ordered: Order as an Instance Property

A callback can implement `org.springframework.core.Ordered` and return a value from `getOrder()`:

```java
@Override
public int getOrder() {
    return 20;
}
```

This approach fits when the order must be determined from configuration passed into the constructor, or when you want the contract visible directly on the callback class.

Even though order can be computed per instance, do not change the value per entity, per request, or on every call to `getOrder()`. A comparator needs consistent values during sorting; callback order is not a per-record business branching tool.

If different behavior is needed by collection, tenant, or order type, handle that condition inside the callback or in an explicit orchestrating component. Keep order stable for the running configuration.

## 5. @Order: Ordering Metadata on the Callback Class

For example, a callback class may declare:

```java
@Order(40)
public final class ValidateCustomerCodeCallback {
    // Implement the appropriate callback interface of the module in use.
}
```

This snippet only illustrates annotation placement; a complete example with an interface and actual method appears in the next section.

`@Order` provides the same numeric semantics as `Ordered`; the annotation's default value is `LOWEST_PRECEDENCE`. The annotation does not dictate singleton initialization order in the Spring container. [Order API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/annotation/Order.html).

For entity callbacks, placing the annotation on the concrete implementation class keeps metadata attached to the callback object. Do not confuse `@Order` on a callback method with the annotation on the class: the dispatcher sorts callback objects, not arbitrary methods inside a class.

`@Order` on a `@Bean` method plays a role in certain Spring sorting mechanisms, such as collection injection. Do not infer that every entity callback discovery path uses factory-method metadata the same way. When you need an explicit callback contract, use `Ordered` on the instance or `@Order` on the class and verify the actual registration path in your version.

### If a Class Has Both Ordered and @Order

`AnnotationAwareOrderComparator` prioritizes the value from an instance implementing `Ordered` over the static annotation value. [AnnotationAwareOrderComparator API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/annotation/AnnotationAwareOrderComparator.html).

For example, a class with `@Order(5)` whose `getOrder()` returns `40` will be compared using `40` in that mechanism. Do not intentionally maintain two conflicting numbers; maintainers can easily read the annotation and draw the wrong conclusion.

## 6. Complete Example with MongoDB's BeforeConvertCallback

### 6.1. Scope of the Example

Commons provides the entity callbacks infrastructure, while concrete checkpoint interfaces belong to data modules. The example below uses Spring Data MongoDB's `BeforeConvertCallback<T>`, which has the method `onBeforeConvert(T entity, String collection)`. [BeforeConvertCallback API](https://docs.spring.io/spring-data/mongodb/docs/current/api/org/springframework/data/mongodb/core/mapping/event/BeforeConvertCallback.html).

The program uses Java 17 and Spring Data MongoDB along with compatible Spring dependencies. It calls the dispatcher in memory to observe ordering; it does not open a MongoDB connection or test actual save operations.

```java
import java.util.Locale;
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.data.mapping.callback.EntityCallbacks;
import org.springframework.data.mongodb.core.mapping.event.BeforeConvertCallback;

public class CallbackOrderDemo {

    public record PurchaseOrder(String id, String customerCode) {
    }

    public static final class CallbackOrders {
        public static final int NORMALIZE = 20;
        public static final int VALIDATE = 40;
        public static final int OBSERVE = 60;

        private CallbackOrders() {
        }
    }

    public static final class NormalizeCustomerCodeCallback
            implements BeforeConvertCallback<PurchaseOrder>, Ordered {

        @Override
        public PurchaseOrder onBeforeConvert(
                PurchaseOrder entity, String collection) {
            System.out.println("20 normalize");

            if (entity.customerCode() == null) {
                throw new IllegalArgumentException("Customer code is required");
            }

            String normalized = entity.customerCode()
                    .strip()
                    .toUpperCase(Locale.ROOT);

            return new PurchaseOrder(entity.id(), normalized);
        }

        @Override
        public int getOrder() {
            return CallbackOrders.NORMALIZE;
        }
    }

    @Order(CallbackOrders.VALIDATE)
    public static final class ValidateCustomerCodeCallback
            implements BeforeConvertCallback<PurchaseOrder> {

        @Override
        public PurchaseOrder onBeforeConvert(
                PurchaseOrder entity, String collection) {
            System.out.println("40 validate");

            if (entity.customerCode() == null
                    || !entity.customerCode().matches("CUS-[0-9]{6}")) {
                throw new IllegalArgumentException("Invalid customer code");
            }

            return entity;
        }
    }

    @Order(CallbackOrders.OBSERVE)
    public static final class ObserveCustomerCodeCallback
            implements BeforeConvertCallback<PurchaseOrder> {

        @Override
        public PurchaseOrder onBeforeConvert(
                PurchaseOrder entity, String collection) {
            System.out.println("60 observe: " + entity.customerCode());
            return entity;
        }
    }

    public static void main(String[] args) {
        EntityCallbacks callbacks = EntityCallbacks.create(
                new ObserveCustomerCodeCallback(),
                new ValidateCustomerCodeCallback(),
                new NormalizeCustomerCodeCallback());

        PurchaseOrder original = new PurchaseOrder("order-1", " cus-000123 ");

        PurchaseOrder result = callbacks.callback(
                BeforeConvertCallback.class, original, "orders");

        System.out.println("original: [" + original.customerCode() + "]");
        System.out.println("result: [" + result.customerCode() + "]");
    }
}
```

Expected output when running the example:

```text
20 normalize
40 validate
60 observe: CUS-000123
original: [ cus-000123 ]
result: [CUS-000123]
```

The callbacks are passed into the dispatcher in reverse of the desired processing order. The order values, rather than the argument position in the registration call, express the required relationship.

### 6.2. Why This Example Needs the Return Value

`NormalizeCustomerCodeCallback` creates a new record. The validator receives the new record and observes the already-normalized code. `original` still keeps the input string; `result` is the object that must be used going forward.

`EntityCallbacks` provides the API to create a dispatcher, register callbacks, and invoke matching callbacks with the entity and checkpoint-specific arguments. [EntityCallbacks API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/mapping/callback/EntityCallbacks.html).

Do not replace the dispatcher call with direct calls to validator then normalizer expecting `@Order` to magically reorder Java calls. The annotation is only applied by components that use the sorting mechanism.

### 6.3. A Meaningful Out-of-Order Experiment

If you place the validator at `10`, it inspects the unnormalized string and rejects the example input. That is not a bug in `@Order`: the configuration asked the validator to run before the normalizer.

To observe thoroughly, also test input `"CUS-ABC"`. Even with the right order, the validator must still fail because normalization does not turn structurally invalid data into valid data. Ordering does not replace business validation.

## 7. Registering Callbacks in a Spring Application

In a MongoDB application with a properly configured template and application context, the callback classes above can be registered via `@Bean`. Place the configuration class below in the same package as the example, or add appropriate imports when splitting packages.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class PurchaseOrderCallbackConfiguration {

    @Bean
    CallbackOrderDemo.NormalizeCustomerCodeCallback normalizeCustomerCode() {
        return new CallbackOrderDemo.NormalizeCustomerCodeCallback();
    }

    @Bean
    CallbackOrderDemo.ValidateCustomerCodeCallback validateCustomerCode() {
        return new CallbackOrderDemo.ValidateCustomerCodeCallback();
    }

    @Bean
    CallbackOrderDemo.ObserveCustomerCodeCallback observeCustomerCode() {
        return new CallbackOrderDemo.ObserveCustomerCodeCallback();
    }
}
```

Another option is annotating the implementation classes with `@Component` and ensuring the package is scanned. Choose one registration approach, avoiding accidentally creating multiple instances for the same function via both component scanning and factory methods.

Store infrastructure can pick up entity callback beans from the application context; specific integration and checkpoints are handled by the module. [Spring Data Commons: Entity Callbacks](https://docs.spring.io/spring-data/commons/reference/entity-callbacks.html).

The `PurchaseOrder` example above serves dispatcher observation. When using it as a MongoDB-persisted domain type, add mapping configuration, collection name, and ID policy per the application. Registering callbacks does not create those configurations automatically.

For callbacks needing explicit ordering and clear domain-type filtering, a concrete implementation class is usually more convenient than a lambda. A lambda cannot carry the annotation metadata of a class you declare, so do not treat it as an equivalent substitute for an `@Order`-annotated class.

## 8. Order Does Not Change Lifecycle Checkpoints

### 8.1. Sorting Within a Single Stage

Consider a simplified MongoDB save flow:

```mermaid
flowchart TD
    A[Entity] --> B[BeforeConvert: matching callbacks are sorted]
    B --> C[Map entity to Document]
    C --> D[BeforeSave: matching callbacks are sorted]
    D --> E[Store write operation]
    E --> F[AfterSave: matching callbacks are sorted]
```

The diagram omits events and internal steps to focus on checkpoints. A `BeforeSaveCallback` with order `-1000` still belongs to the stage after mapping to a document; it does not move ahead of a `BeforeConvertCallback` with order `1000`.

Therefore, the first question is "at which checkpoint does data need to change?", and only afterward "in what order do callbacks within that checkpoint run?".

### 8.2. Modifying the Entity After Mapping May Not Modify Stored Data

In MongoDB, `BeforeSaveCallback` receives both the entity and the `Document`; this checkpoint occurs after conversion. Changing a persistent property on the entity here does not automatically re-convert the already-built document. The API advises using `BeforeConvertCallback` when modifying the entity before conversion. [BeforeSaveCallback API](https://docs.spring.io/spring-data/mongodb/docs/current/api/org/springframework/data/mongodb/core/mapping/event/BeforeSaveCallback.html).

This is why the customer-code normalization example uses `BeforeConvertCallback`. Picking a tiny order number for a callback at the wrong checkpoint does not fix a mapping-timing issue.

### 8.3. Matching Names Across Stores Do Not Mean Identical Contracts

Interfaces, extra arguments, and operations that actually trigger callbacks can differ among MongoDB, JDBC, R2DBC, and other modules. Do not take MongoDB's signature accepting `String collection` and apply it to another store's callback.

For JPA, inspect the JPA provider's callback and listener mechanisms alongside Spring Data JPA integration. Do not infer that a JPA entity listener is sorted by Commons' dispatcher merely because the application has a Spring Data Commons dependency.

## 9. Coordinating with Auditing and Infrastructure Callbacks

An application may have more callbacks than just the classes written by the development team. Auditing, validation, or module-registered components must also be considered when designing the chain.

For example, Spring Data MongoDB's `AuditingEntityCallback` is a `BeforeConvertCallback` implementing `Ordered`; the linked API documentation notes a default value of `100`. [AuditingEntityCallback API](https://docs.spring.io/spring-data/mongodb/docs/current/api/org/springframework/data/mongodb/core/mapping/event/AuditingEntityCallback.html).

If auditing is enabled and its actual order remains `100`, a regular callback at `50` runs before it, while one at `150` runs after it within the same priority tier and checkpoint. This is a conditional MongoDB example, not a universal auditing constant across all modules.

A requirement like "validate that the last-modified date field was populated by auditing" must verify all three points: auditing is enabled, the validation callback sits at the right checkpoint, and actual ordering places it after auditing.

Conversely, if a callback after auditing creates a new entity but forgets to copy audit fields, audit data can be lost. Changing order cannot rescue a copy operation that drops fields. With immutable objects, every step must preserve all state outside its own modification responsibility.

The application's order-constants table should document the rationale for relationships with infrastructure callbacks and be re-checked when upgrading modules or changing configuration. Do not fill every numeric gap with callbacks that have no real business dependency.

## 10. Reactive Flows: Ordering Lives Inside the Publisher Chain

Synchronous and reactive callbacks belong to their respective APIs. A synchronous template uses synchronous callbacks; a reactive implementation uses reactive callbacks. Placing `@Order` on a synchronous callback does not automatically make it join a reactive pipeline.

MongoDB's `ReactiveBeforeConvertCallback` returns a `Publisher<T>` emitting the entity to continue processing. [ReactiveBeforeConvertCallback API](https://docs.spring.io/spring-data/mongodb/docs/current/api/org/springframework/data/mongodb/core/mapping/event/ReactiveBeforeConvertCallback.html).

Example illustrating only a reactive callback normalizing the same domain from the previous program:

```java
import java.util.Locale;
import org.springframework.core.Ordered;
import org.springframework.data.mongodb.core.mapping.event.ReactiveBeforeConvertCallback;
import reactor.core.publisher.Mono;

public final class ReactiveNormalizeCustomerCodeCallback
        implements ReactiveBeforeConvertCallback<CallbackOrderDemo.PurchaseOrder>,
                   Ordered {

    @Override
    public Mono<CallbackOrderDemo.PurchaseOrder> onBeforeConvert(
            CallbackOrderDemo.PurchaseOrder entity, String collection) {
        return Mono.fromSupplier(() -> {
            if (entity.customerCode() == null) {
                throw new IllegalArgumentException("Customer code is required");
            }

            String code = entity.customerCode().strip().toUpperCase(Locale.ROOT);
            return new CallbackOrderDemo.PurchaseOrder(entity.id(), code);
        });
    }

    @Override
    public int getOrder() {
        return CallbackOrderDemo.CallbackOrders.NORMALIZE;
    }
}
```

To achieve the same normalize-then-validate flow, you must add a reactive validator with a corresponding order; the synchronous validator in the earlier example does not automatically fill that role.

`ReactiveEntityCallbacks.callback(...)` returns a `Mono` and invokes matching callbacks upon subscription. [ReactiveEntityCallbacks API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/mapping/callback/ReactiveEntityCallbacks.html).

Do not call `subscribe()` inside a callback to launch a task detached from the returned publisher. Doing so means callback order does not guarantee that side task completes before the next callback. Chain required work into the returned publisher.

Also do not use `block()` to force a reactive flow synchronous merely to preserve order. Inspect result signals, errors, and completion inside the pipeline itself. A publisher emitting no entity cannot be treated as equivalent to "keep entity unchanged".

## 11. Things Order Does Not Guarantee

| Common Misinference | Contract to Understand Properly |
| --- | --- |
| Small order makes bean initialize earlier | Initialization order depends on dependencies and container mechanisms |
| Two callbacks with same order follow class name | No guaranteed relative order for business logic to rely on |
| Small order moves callback to an earlier checkpoint | Checkpoint is determined by callback type and store flow |
| AfterSave means transaction committed | Must evaluate transaction boundaries and after-commit mechanisms separately |
| Callback handles all update or bulk statements | Must check which module operations actually trigger callbacks |
| Callback order also sorts application events | Event listeners and entity callbacks are separate mechanisms |
| Direct calls to two methods are still reordered by @Order | Direct Java calls run in the written call sequence |
| Later callback always receives the initial instance | The chain passes the return value of the previous callback |

An after-save callback should not be treated as a guarantee that a single external notification can be sent with certainty that data has committed. If external actions must be tied to transactions or deduplicated, design appropriate application-level mechanisms; a single order number provides none of those guarantees.

Similarly, callback ordering on one entity does not create global ordering across all entities in `saveAll`, concurrent requests, or separate subscriptions. If business requirements demand serializing multiple operations, a dedicated orchestration design is needed.

## 12. When a Callback Fails, Returns Null, or Re-Runs

When an entity callback throws an error, the processing chain stops at that callback and the error propagates to the caller per the callback mechanism. [EntityCallback API on Error Handling](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/mapping/callback/EntityCallback.html).

In the example, if the validator rejects the customer code, a downstream observer is not the place to keep processing the invalid record as if it were valid. If errors need recording, perform that in the layer responsible for handling failures.

Synchronous callbacks must return an appropriate entity; do not return null to represent "no change". Return the input entity itself if the step makes no modifications.

Order also does not create rollback for all in-memory or external side effects. If an earlier callback mutated a mutable object or sent a request to another service, a later callback throwing an error does not automatically undo those actions.

In environments with retries, the same step may be executed again. Normalizations should behave stably when applied multiple times; sequence generation or side effects require explicit policies. Placing a callback first in the list does not turn it into an execute-once operation.

## 13. Meaningful Observation and Verification of Ordering

Good verification observes both invocation order and entity state passing through steps. With the lesson's example, the value `CUS-000123` at the observer and in the final result proves far more than merely printing class names.

You can verify at three levels:

1. Invoke each callback directly with representative data to confirm each step's responsibility.
2. Use `EntityCallbacks` in memory, deliberately registering in reverse order, and verify the chain and resulting entity.
3. Integrate with a store repository or template, save and read back to confirm checkpoints, infrastructure callbacks, and actual data.

Level two does not prove the template found the beans in the application context. Level three must use the application's actual persistence operations; do not substitute a different update command and assume the same callbacks apply.

When adding automated tests, focus on meaningful scenarios: input needing normalization, input still invalid after normalization, downstream callback seeing the new entity, errors blocking subsequent steps, and dependent callbacks assigned distinct order values.

Do not write assertions forcing two callbacks with the same order to maintain an accidental sequence. If they truly require order, fix the order contract first; if they are independent, verify outcomes without coupling logic to incidental ordering.

When a callback does not run, check bean registration, generic domain type, sync/reactive API, checkpoint, and store operation before changing order values. A callback outside the selected set cannot be activated by lowering its order number.

## 14. Practice Exercises

1. Run the in-memory program with reversed registration order; explain why output still follows `20 -> 40 -> 60`.
2. Change the validator to order `10`, observe how whitespace input is handled, and then restore the proper relationship.
3. Give both normalizer and validator the same order, and identify why that configuration no longer expresses the required dependency.
4. Add both `@Order` and `Ordered` with two different values to one class in the demo; determine which value the comparator uses and then keep one explicit declaration source.
5. Add an audit property to the record and preserve it when creating a new instance. With store auditing enabled, verify when that field gets populated relative to application callbacks.
6. Convert the normalization and validation flow to reactive callbacks, keeping processing inside the returned publisher and observing results on subscription.
7. In an existing MongoDB application, register callbacks using a single approach, save an entity, and reload the customer code to confirm changes passed through the expected checkpoint.

When explaining a callback chain, state the domain type, checkpoint, sync or reactive API, order values, and entity state after each step. That is the information needed to use `Ordered` and `@Order` in their proper role within Spring Data infrastructure.