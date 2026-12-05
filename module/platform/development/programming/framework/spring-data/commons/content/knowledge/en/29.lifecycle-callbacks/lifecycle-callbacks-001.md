# EntityCallback and Entity Lifecycle Intervention Points

## 1. Why Do We Need to Intervene in the Entity Lifecycle?

In the **Lifecycle and Callbacks** chapter of **SPRING_DATA_COMMONS**, `EntityCallback` helps organize operations tied to entity mapping and saving/loading at the points supported by a Spring Data module.

For example, a product has a user-entered SKU code. The application requires stored codes to have leading/trailing whitespace trimmed and be uppercased. If normalization logic is repeated across individual services before each save, a new write path might forget to apply that rule.

A callback before converting the entity into its storage representation can perform the normalization at the appropriate point. However, a callback only guarantees behavior on the paths that actually invoke it. It does not automatically cover every update operation, bulk operation, or direct driver access.

This lesson helps you determine:

- The role of the `EntityCallback` SPI in Commons and store-specific callbacks.
- Whether to modify the entity before or after the mapping step.
- Why the entity returned by a callback must be used.
- Execution order, errors, transactions, and differences between synchronous and reactive pipelines.
- How to coordinate callbacks with auditing, lifecycle events, and business rules.

## 2. `EntityCallback` Is a Foundational SPI, Not a Complete Save Hook

The interface resides in the package:

```java
import org.springframework.data.mapping.callback.EntityCallback;
```

`EntityCallback<T>` is a marker interface for the entity-related callback family. By itself, it does not declare a common method such as `beforeSave(T)` for every store to invoke.

Store modules define sub-interfaces with appropriate signatures. These interfaces explicitly describe the stage, entity type, result type, and additional metadata, such as the collection, table, or mapped data representation.

```text
Commons
  EntityCallback<T>
       |
       +-- Store-specific callbacks defined by the module
              |
              +-- Application implementation
```

Merely writing a class that `implements EntityCallback<Product>` does not create a hook that is automatically invoked when a repository saves a product. You must implement the module's exact callback interface and register it with the infrastructure that the module uses.

### 2.1. Separating Three Responsibilities

| Component | Responsibility |
| --- | --- |
| `EntityCallback<T>` in Commons | Identifies the callback abstraction and associated entity type |
| Store callback interface | Defines invocation timing and method contract |
| Mapping/template/repository infrastructure | Invokes callbacks at points supported by the module |
| Application callback | Executes narrow logic and returns a result per the contract |

Commons provides dispatching infrastructure such as `EntityCallbacks` and `ReactiveEntityCallbacks`. How they are integrated into save/load depends on the specific module, configuration, and execution path.

A custom callback interface also needs an active caller. A marker interface does not cause the framework to automatically discover the appropriate lifecycle point for a new hook.

### 2.2. Do Not Equate with JPA Provider Callbacks

Spring Data JPA typically relies on the entity lifecycle managed by the JPA provider, using mechanisms such as `@PrePersist`, `@PreUpdate`, `@PostLoad`, or JPA entity listeners.

Do not take a MongoDB or relational mapping callback and assume the JPA provider will invoke it. Sharing the repository abstraction does not mean modules share the same persistence pipeline.

## 3. Viewing the Lifecycle Across the Mapping Boundary

A write path that supports the corresponding stages can be visualized as follows:

```mermaid
flowchart TD
    A[Entity from application] --> B[Before-conversion callback]
    B --> C[Map entity to storage representation]
    C --> D[Before-save callback]
    D --> E[Store or driver write operation]
    E --> F[After-save callback]
    F --> G[Resulting entity returned to application]
```

This diagram is not a universal contract for every store or every CRUD method. It helps distinguish two easily confused moments: before the storage representation is created and after that representation already exists.

A read path may include:

```text
Data from store
    -> map/materialize into entity
    -> after-conversion callback if supported by the read path
    -> entity returned to application
```

If a module has lifecycle events at the raw data level, their placement must be examined separately. Do not assume that every arrow has a corresponding `EntityCallback`.

### 3.1. Representative Stages in MongoDB

The following table illustrates using **Spring Data MongoDB** callbacks, not a mandatory list for every module:

| Synchronous Callback | Intervention Point | Usage Guidance |
| --- | --- | --- |
| `BeforeConvertCallback<T>` | Before the entity is converted to the write representation | Normalize or populate domain values that need mapping |
| `BeforeSaveCallback<T>` | After conversion, before the write operation | Adjust the `Document` representation or storage metadata per the contract |
| `AfterSaveCallback<T>` | After the write step where the module invokes the callback | Process the resulting entity; do not assume the transaction has committed |
| `AfterConvertCallback<T>` | After loaded data is converted into an entity | Adjust the returned entity as appropriate |

These callbacks can receive metadata such as the collection name and `Document`. Other modules may pass different metadata types or provide a different set of stages.

### 3.2. The Intervention Point Must Match What You Want to Change

If you need to persist a normalized `sku`, modifying the entity before conversion is the natural choice. The mapper then sees the new value and produces the corresponding storage data.

If you are already at the before-save stage where the `Document` has been created, simply returning a different entity with a new `sku` does not guarantee the document will be re-mapped automatically. You must understand the callback contract and modify the representation that the write step is about to use.

Similarly, modifying the entity in an after-save callback does not trigger an additional write. The returned entity may differ from the persisted data if logic is placed in the wrong stage.

## 4. Example: Normalizing SKU Before Conversion in MongoDB

The following example uses the **synchronous Spring Data MongoDB** API. It requires the corresponding module and template/repository configuration that detects callback beans.

### 4.1. Immutable Model

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;

@Document("products")
public record Product(
        @Id String id,
        String sku,
        String displayName) {

    public Product withSku(String newSku) {
        return new Product(id, newSku, displayName);
    }
}
```

The example uses a record, so a compatible Java version is required. The `withSku` method creates a new object while keeping the remaining components intact.

For a model with additional version, state, or other metadata, the copy method must also preserve those exact values. A common bug is recreating the entity while accidentally dropping the ID or optimistic locking value.

### 4.2. Entity-Typed Callback

```java
import java.util.Locale;

import org.springframework.core.Ordered;
import org.springframework.data.mongodb.core.mapping.event.BeforeConvertCallback;
import org.springframework.stereotype.Component;

@Component
public final class NormalizeProductSkuCallback
        implements BeforeConvertCallback<Product>, Ordered {

    @Override
    public Product onBeforeConvert(Product entity, String collection) {
        String sku = entity.sku();

        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("Product SKU is required");
        }

        String normalized = sku.strip().toUpperCase(Locale.ROOT);

        return normalized.equals(sku)
                ? entity
                : entity.withSku(normalized);
    }

    @Override
    public int getOrder() {
        return 200;
    }
}
```

The rule to uppercase the entire SKU is a business convention chosen for this example. `Locale.ROOT` ensures uppercasing does not depend on the runtime machine's default locale.

`BeforeConvertCallback<Product>` clearly expresses that the callback targets `Product`. A concrete generic declaration also helps the infrastructure determine the entity scope of the callback; an implementation without an explicit type can make filtering/routing less clear.

`@Component` registers the callback in the example's component-scanning model. Explicit bean configuration can be used instead, but take care to avoid accidentally registering two instances executing the same logic.

### 4.3. Expected Outcome

Sample invocation:

```java
Product input = new Product("p-001", " ab-42 ", "Keyboard");
Product saved = mongoTemplate.save(input);
```

With the save path passing through the configured callback, the expected outcome is:

```text
input.sku() = " ab-42 "
saved.sku() = "AB-42"
Mapped sku value to be stored = "AB-42"
```

`input` is an immutable record, so it is not mutated. The callback returns a different instance for subsequent steps to use.

This is the expected outcome of the example, not a report from an actual database run. When implementing, you should verify both the returned object and the data actually persisted.

## 5. Why Must Callback Results Be Chained in the Pipeline?

A callback that modifies values can return the same instance or a replacement instance. The infrastructure must continue with that result to support immutable models.

With multiple callbacks in the same stage:

```text
initial entity
    -> callback A
    -> entity returned by A
    -> callback B
    -> entity returned by B
    -> next mapping or write step
```

This differs from broadcasting a notification to multiple listeners and ignoring return values.

### 5.1. Do Not Return Null to Express "Skip"

For callbacks whose contract returns an entity, always return a valid entity. Do not use null as an implicit way to cancel a save; the infrastructure may reject the result or fail in a subsequent step.

If data is invalid, reject it with an error mechanism appropriate for the synchronous or reactive API. If a business workflow decides not to save, that decision should be expressed explicitly in the orchestration layer rather than relying on an out-of-contract null.

### 5.2. Update References on the Caller Side

For save calls that return an entity, the application side should use the returned result when needing the ID, version, or changes applied by mapping/callbacks.

Do not assume the input object already holds all new values, especially when entities are immutable. This is also why a test that only inspects the input object can miss actual behavior.

## 6. Before-Save Callbacks and Mapped Data Representations

Suppose you need to add a technical field to the BSON document without putting it into the domain record. A MongoDB-specific example:

```java
import org.bson.Document;

import org.springframework.data.mongodb.core.mapping.event.BeforeSaveCallback;
import org.springframework.stereotype.Component;

@Component
public final class ProductStorageMetadataCallback
        implements BeforeSaveCallback<Product> {

    @Override
    public Product onBeforeSave(
            Product entity,
            Document document,
            String collection) {

        document.put("storageFormat", "product-v1");
        return entity;
    }
}
```

At this stage, `document` is the representation about to be persisted according to the callback contract. Adding `storageFormat` directly affects that representation.

The `storageFormat` field in the example is not a property of the `Product` record. Therefore, do not assume the returned entity automatically gains a new accessor or that derived queries gain a persistent property with that name. If the application needs to work with that field through domain metadata, model it appropriately.

### 6.1. Avoiding Entity and Document Inconsistency

Consider a design mistake:

```text
BeforeSave receives:
  entity.sku = AB-42
  document.sku = AB-42

Callback only returns a new entity with sku = XY-99
Callback leaves document.sku = AB-42 unchanged
```

If the write path uses the already-created document, the stored data may still be `AB-42`, while the Java-side result carries `XY-99`.

For domain properties that need to be persisted, prefer modifying them before conversion. If you must modify them at a post-mapping stage, maintain consistency across related values according to the module's contract; do not assume the framework re-maps automatically.

### 6.2. Distinguishing from Property Converters

A converter describes how to transform a value from one type or representation to another. A callback describes behavior at a lifecycle stage.

| Need | Extension Point to Consider |
| --- | --- |
| Convert a value object to a storage type | Module custom conversion |
| A property with a custom representation | Property conversion if supported by the module |
| Normalize multiple properties before mapping | Before-conversion callback or appropriate domain rule |
| Add metadata to mapped data | Appropriate store callback |
| Multi-aggregate business decisions | Orchestrating service/use case |

Do not use a callback merely to duplicate a converter mechanism that already solves the problem cleanly. Conversely, a single-property converter cannot replace an operation that needs awareness of the entire entity.

## 7. Callback Ordering and Relationship with Auditing

When multiple callbacks apply, order can determine the outcome. Callback infrastructure supports ordering mechanisms; the explicit approach in the example is implementing `Ordered`.

Lower order values take precedence over higher values in the corresponding sort order. However, order is only meaningful within the scope of callbacks dispatched at the same appropriate point.

```text
BeforeConvert A, order 100
BeforeConvert B, order 200
    -> A runs before B
```

A `BeforeSave` with a lower order will not therefore run before `BeforeConvert`. The two callbacks belong to two different stages; the pipeline structure still dictates the position of each stage.

### 7.1. Do Not Rely on Accidental Registration Order

If one callback defaults the SKU and another normalizes the SKU, explicitly define the order and expected result. Do not rely on class names, file order, or accidental bean registration order.

If two callbacks share the same priority, avoid letting business correctness depend on an unspecified order. You can re-split responsibilities or consolidate a tightly coupled transformation chain into a single, easily verifiable implementation.

### 7.2. Auditing Is a Component Requiring Coordination

Modules can integrate auditing through callbacks or corresponding lifecycle mechanisms. Values such as created-by, created-date, last-modified-by, and last-modified-date are populated according to the module's auditing configuration.

When custom callbacks affect the same metadata, check:

- Which stage the auditing callback actually runs in.
- The order of auditing relative to application callbacks.
- Whether a recreated entity preserves auditing values.
- Whether the auditor and time providers match the synchronous/reactive scope.

Do not infer that the number `200` in the example automatically guarantees running before or after every auditing callback across all modules. It is merely an order declared for the example; actual precedence must be checked against the configuration and module in use.

### 7.3. Avoid Modifying ID or Version as Routine Normalization

ID, new-entity state, and version can affect how the infrastructure chooses write operations or checks concurrency. Some decisions are already made before the callback point the application is handling.

Do not change an ID in a callback to implicitly turn an insert into an update or vice versa. Do not manually increment or reset an optimistic locking field if the module manages it. These fields must be handled according to the specific persistence contract.

## 8. How Do Callbacks Differ from Lifecycle Events?

Spring Data may provide both callbacks and lifecycle events. Both mechanisms can appear in the same module, but they serve different contracts.

| Aspect | Entity Callback | Lifecycle Event/Listener |
| --- | --- | --- |
| Result chaining | Returned entity can become input to the next step | Typically observes/handles events; lacks an equivalent replacement-entity return contract |
| Fit for immutable entities | Can return a new instance | Replacing the entity via return value is not a standard listener contract |
| Execution | Synchronous or reactive per callback API | Depends on publisher/multicaster and listener |
| Ordering | Per callback dispatch mechanism | Per event mechanism and related configuration |
| Lifecycle position | Invoked by the module at specific points | Published by the module at specific points |

In a MongoDB pipeline that supports both, the corresponding mapping events are emitted before entity callbacks are invoked at the relevant stage. If a listener is configured to run asynchronously, when the listener finishes also depends on that execution mechanism.

Do not split two halves of the same normalization between an event listener and a callback while relying on the listener always finishing first. For an entity transformation chain requiring explicit result chaining, callbacks are a better fit.

Events also do not automatically mean "after commit". Distinguish store mapping events from transaction-bound application event mechanisms.

## 9. An After-Save Callback Does Not Mean the Transaction Has Committed

`AfterSaveCallback` refers to the position after the write step in the module's pipeline. It is not a general guarantee that the outer transaction has committed and data has crossed every durability boundary required by the application.

For example:

```text
Begin transaction
    -> save entity
    -> after-save callback
    -> perform next business step
    -> error
    -> roll back transaction
```

The callback may have already run before the operation is rolled back. If the callback sends a notification to another system, that system may observe a change that is ultimately never committed.

For side effects that must only happen after commit, use an appropriate transaction-coordination mechanism. If you need to record that a message must be emitted alongside business data, consider an outbox per system design; implement and verify it separately rather than just renaming a callback.

### 9.1. Errors Before and After Write Have Different Consequences

| Error Timing | What to Understand |
| --- | --- |
| Callback before write step | The operation path may abort before writing that record |
| Driver/store rejects write | The success-branch after-save callback is not invoked by default |
| Callback after write throws error | The application may receive an error while the write step already occurred |
| Error in enclosing transaction | Final outcome depends on rollback and transaction configuration |

Without an appropriate transaction, an exception in an after-save callback does not automatically revert a write that already succeeded. When handling errors or retries, check actual state and idempotency.

### 9.2. Callbacks Have No Exactly-Once Execution Guarantee

Retries, repeated saves, or batch splitting can cause the same logic to be invoked multiple times. A normalization such as trimming whitespace and uppercasing is idempotent:

```text
normalize(normalize(sku)) = normalize(sku)
```

Conversely, incrementing a counter or emitting a notification on every callback run can produce duplicate effects. Those side effects require separate control mechanisms if the problem domain truly demands them.

## 10. Reactive Callbacks Are a Separate Contract

Synchronous and reactive infrastructures have different callback interfaces. Do not assume a synchronous callback will be used in a reactive path, or a reactive callback will be used in a synchronous template.

A reactive MongoDB-specific example:

```java
import java.util.Locale;

import reactor.core.publisher.Mono;

import org.springframework.data.mongodb.core.mapping.event.ReactiveBeforeConvertCallback;
import org.springframework.stereotype.Component;

@Component
public final class ReactiveNormalizeProductSkuCallback
        implements ReactiveBeforeConvertCallback<Product> {

    @Override
    public Mono<Product> onBeforeConvert(Product entity, String collection) {
        return Mono.fromSupplier(() -> {
            String sku = entity.sku();

            if (sku == null || sku.isBlank()) {
                throw new IllegalArgumentException("Product SKU is required");
            }

            String normalized = sku.strip().toUpperCase(Locale.ROOT);

            return normalized.equals(sku)
                    ? entity
                    : entity.withSku(normalized);
        });
    }
}
```

This is an illustrative approach for a reactive pipeline. Choose the callback matching the API in use; do not register both expecting all paths to coordinate identically on their own.

### 10.1. Return a Publisher for the Infrastructure to Chain

A reactive callback returns a publisher containing the resulting entity. The infrastructure can chain that result into subsequent mapping and write steps.

Do not call `subscribe()` directly inside a callback to perform a mutation and immediately return the entity. That detaches the work from the orchestrating chain: the write step may run before the work completes, errors no longer propagate properly, and transaction context may be detached.

If an additional reactive operation is needed, compose it into the returned publisher according to the module's contract.

### 10.2. Empty Entity and Error Do Not Mean the Same Thing

Do not use an empty publisher as an implicit convention to cancel a write if the callback requires a resulting entity. Behavior when no value is emitted must follow the contract supported by the module.

For invalid data, emit an error in the reactive chain or let deferred computation emit the error as shown in the example. Do not swallow the error and proceed to persist an unnormalized entity.

### 10.3. Context and Blocking

A reactive callback may run on a different thread from where the request originated. If an auditor or tenant is needed, use a context source compatible with the reactive pipeline rather than assuming `ThreadLocal` always holds the right data.

Do not perform a long-running blocking operation inside a reactive callback. Fetching additional data must be designed with appropriate execution and transaction mechanisms; normalizing the SKU in the example is purely local computation.

## 11. Operations Not to Infer from One Successful Save

Lifecycle intervention points belong to a specific execution path. Repositories, templates, and drivers offer many different operation types.

| Operation Path | Question to Check |
| --- | --- |
| Save a single entity | Which stages are invoked and how is the resulting entity used? |
| Save multiple entities | How does the module handle each entity, batching, and errors? |
| Conditional update | Does it materialize the entity and run corresponding callbacks? |
| Bulk operation | Does it bypass the regular entity pipeline? |
| Direct driver access | Does it go through Spring Data mapping infrastructure? |
| Delete | Which events/callbacks does the module provide for that delete path? |
| Projection or partial read | Does it instantiate an entity of the type targeted by the callback? |

Do not invent a generic `BeforeDeleteCallback` name and assume every module supports it. The set of callbacks must be determined from the actual module.

In MongoDB, a query-based update that does not load the full entity typically does not go through the single-entity save chain shown in the example. If the SKU rule must hold across all paths, design update APIs, validation, and data constraints accordingly.

### Callbacks Do Not Completely Replace Invariants and Constraints

An important rule may need to be expressed across multiple layers with clear responsibilities:

- Domain model or use case rejects invalid state.
- Callback prepares data along supported mapping paths.
- Store constraint or index enforces constraints that the store can enforce, such as uniqueness.

Checking for a non-empty SKU in a callback does not by itself guarantee SKU uniqueness across two concurrent writes. Uniqueness constraints must be designed specifically for the store and tenant scope if applicable.

## 12. At What Level Should Callbacks Be Verified?

The scenarios below are implementation guidelines. They are not test results run inside this lesson.

### 12.1. Checking Local Logic

For `NormalizeProductSkuCallback`, verify:

| Input | Expected Outcome |
| --- | --- |
| SKU `" ab-42 "` | New SKU `"AB-42"` |
| SKU already `"AB-42"` | Value preserved |
| Null or blank SKU | Error per contract |
| Immutable entity | Input object unchanged; result has normalized data |
| Normalized twice | Same value as normalized once |
| Entity with ID and name | Those values are preserved |

This logic check does not verify component scanning, dispatchers, or the store's mapping pipeline.

### 12.2. Integration Checking on the Actual Module

A useful integration scenario:

1. Register the callback properly and save a product with an unnormalized SKU.
2. Inspect the entity returned by save.
3. Read the storage representation to confirm `sku` was truly normalized.
4. If a before-save callback adds `storageFormat`, verify that field on the document.
5. Reload the product and verify the domain values that must be preserved.

Checking only `saved.sku()` can miss entity/document inconsistency bugs in post-conversion stages.

### 12.3. Checking Order and Scope

If multiple callbacks apply together, verify that the later callback receives the entity returned by the earlier callback. Test an entity outside the `Product` scope to confirm the logic is not applied unintentionally.

Test the exact write paths the application uses. If there are query-based updates or bulk operations, verify whether they enforce the rule or need a separate mechanism.

### 12.4. Checking Transactions and Reactive When Actually Used

With transactions, test an error occurring after save and observe both the final persisted data and external side effects. With reactive, ensure the callback is chained into the publisher, errors propagate, and required context is preserved across thread switches.

Do not expand tests merely to mirror the implementation structure. Prioritize behaviors that could fail even when an individual callback method returns the right value.

## 13. Common Pitfalls

| Symptom | Cause to Check | How to Isolate |
| --- | --- | --- |
| Callback is not invoked | Wrong module/interface, unregistered bean, or operation path bypasses callbacks | Identify the actual template and method |
| Returned entity changed but stored data did not | Modified entity after the write representation was already built | Inspect callback stage and written data |
| Input record did not change | Callback returned a new instance | Use the save return value and verify pipeline result chaining |
| ID/version or auditing lost | Copy method recreating the entity failed to preserve metadata | Inspect every copied component |
| Result depends on accidental bean order | Related callbacks lack defined ordering | Set explicit order or reorganize transformations |
| Query-based update lacks normalization | Update path does not run save callbacks as assumed | Design rule enforcement for that update path |
| Write succeeded but method threw error | Error occurred after write step or transaction has a different contract | Check error timing and commit state |
| Notification emitted multiple times | Callback invoked again or retried | Separate and control side effects requiring deduplication |
| Reactive save runs before callback work | Callback subscribed directly instead of composing | Return a publisher chain containing the awaited work |
| Auditing overwrites custom value | Both affect the same field without clear stage/order | Cross-check auditing callbacks and module configuration |

Do not fix an uninvoked callback by manually calling it in multiple places without understanding the pipeline. That can cause another path to process twice and mask a misregistration root cause.

## 14. Self-Check

**Is implementing only `EntityCallback<Product>` enough to receive save events?**

No. It is a marker SPI; you need a concrete callback interface and an invocation point from the module or application-configured infrastructure.

**If you want to modify a domain property so it gets mapped into the write data, which stage should you prefer?**

The before-conversion stage when the module provides that hook. The mapper then uses the modified entity.

**Why does a callback need to return an entity?**

So the infrastructure can chain the resulting entity into subsequent steps and support immutable objects, rather than relying only on in-place mutation.

**Does an after-save callback guarantee the transaction has committed?**

No. It describes a position in the pipeline; the outer transaction commit may happen afterward.

**Does a smaller order make `BeforeSave` run before `BeforeConvert`?**

No. Stage order is dictated by the pipeline; ordering sorts callbacks within the corresponding dispatch scope.

**Why is normalizing SKU in a callback insufficient to protect all updates?**

Because update/bulk/driver paths may not pass through that callback. You must identify and protect the write paths the application actually uses.

**In a reactive callback, why shouldn't you call `subscribe()` yourself?**

Because it detaches the work from the orchestrating chain, breaking awaiting, error propagation, and context. Work must be composed into the returned publisher.

## 15. Application Principles

Use entity callbacks for narrow processing in the right stage and the right module. Place domain modifications before conversion when the mapper needs to see the new values; place operations on the storage representation at the point where the module provides that representation.

Always preserve required metadata when creating replacement entities, define ordering if callbacks are interdependent, and verify the actually persisted data. With auditing, reactive, or transactions, evaluate the corresponding context and execution-timing contracts as well.

A correct integration aligns **the module's invocation point, the resulting entity, the data representation, and the operation/transaction boundary**. Callbacks help organize the lifecycle, while the completeness of application rules depends on all designed data-access paths.