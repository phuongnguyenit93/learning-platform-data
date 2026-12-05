# Managing ordering of related data according to store requirements

## 1. The problem to solve

In the **Data Initialization** chapter of **SPRING_DATA_COMMONS**, initialization order must be derived from relationships between data and the capabilities of the store in use. A repository call lets the application access data through a common abstraction; it does not give all stores identical rules for foreign keys, references, cascading, or transactions.

Suppose a sales application has initialization data:

- Country `VN`.
- Customer `customer-001`, belonging to country `VN`.
- Order `order-001`, belonging to customer `customer-001`.

If a store requires referenced objects to exist first, an appropriate plan is:

```text
Country → Customer → Order
```

Inserting the order first can trigger constraint violations or create dangling references, depending on the store. Conversely, if customer and order are embedded in the same document or belong to the same aggregate saved in one call, the problem may no longer be three independent writes.

The goal of this lesson is to learn how to:

1. Turn data relationships into an ordered initialization plan.
2. Distinguish relationships across aggregates from data saved within the same aggregate.
3. Coordinate repositories while respecting each store's capabilities.
4. Handle re-runs, dependency cycles, mid-run failures, and asynchronous operations.

## 2. Start with the unit of persistence and reference rules

Before ordering fixtures, answer three questions:

- **What unit is saved independently?** An aggregate comprising multiple objects may be saved through the aggregate root's repository.
- **Must references already exist at write time?** This condition may be imposed by the store, mapping, or business rules.
- **When is a write truly complete?** Repository method return, flush, and transaction commit can be distinct milestones.

None of those three answers can be inferred merely from a repository extending `CrudRepository`.

| Data organization | What to determine | Consequence for initialization |
| --- | --- | --- |
| Relational records with foreign keys | Foreign-key direction, nullability, unique constraints, check timing | Usually create referenced records before dependent records |
| Entities in the same JPA model | Owning side of relationship, configured cascades, persistence context | Synchronize relationships per mapping; SQL order is still decided by the provider |
| Aggregates saved via Spring Data JDBC | Aggregate root, inner aggregate members, references to other aggregates | Save via the appropriate root; separate ordering between independent aggregates |
| Documents embedding child data | Whether child data lives in the same document or a separate document | Embedded data does not need a separate repository solely for ordering |
| Documents referencing other documents | Reference style, resolution mechanism, target-check policy | May need to create targets first or validate yourself since store lacks foreign keys |
| Graph data | Node/relationship mapping rules and module save mechanics | Define endpoint and relationship creation steps per specific module |

This table is a checklist of things to verify, not a guarantee that all stores in a category behave identically. A module's cascade is also not a universal mechanism to discover and initialize all related data automatically.

### Reference existence vs. data readiness for reads

An object may already be written to the primary store yet not yet appear in a search index or asynchronously updated read model. If a later stage queries through those components, stage-transition conditions must include the required readiness level.

Do not use a fixed `sleep` to substitute for this condition. Check state or wait for a signal with a bounded timeout, failing cleanly when the deadline is exceeded.

## 3. Modeling ordering with a dependency graph

Define an edge `A → B` to mean **A must be ready before starting to create B**.

```mermaid
flowchart LR
    A[Country] --> B[Customer]
    B --> C[Order]
    D[Product] --> E[Order Line]
    C --> E
```

Here, an order line requires both an order and a product. A valid plan is:

| Stage | Data | Starting precondition |
| --- | --- | --- |
| 1 | Country, product | Schema, mappings, and connection are ready |
| 2 | Customer | Corresponding country exists |
| 3 | Order | Corresponding customer exists |
| 4 | Order line | Corresponding order and product exist |

Country and product do not depend on each other in this example. They may share a stage, though they should run in parallel only when transactions, connections, and the store permit. A stable sequential order is usually easier to verify for small fixtures.

### How to construct the plan

Topological sorting can be applied to an acyclic graph:

```text
1. Collect data groups and required dependencies.
2. Select unprocessed groups with no remaining unfinished dependencies.
3. Sort selected groups by a stable key if deterministic results are needed.
4. Execute, verify completion, and clear satisfied dependencies.
5. Repeat until no groups remain.
6. If groups remain yet none can be selected: report a dependency cycle.
```

For small fixtures, stages can be declared directly rather than building a dynamic sorting framework. What matters is expressing dependencies clearly and giving every stage a completion condition.

Filenames or filesystem traversal order cannot replace this graph. Prefixes like `01-`, `02-` help human readers, yet the program must still read and execute according to an explicit plan.

## 4. Distinguishing kinds of ordering in a Spring application

Ordering mechanisms at different layers solve different problems.

| Ordering kind | Example | What it does not guarantee on its own |
| --- | --- | --- |
| Bean initialization | Declaring dependencies between beans | Does not automatically plan dependencies between records |
| Startup task execution | Ordering runners that support ordering | Does not guarantee an asynchronous subtask has finished |
| Repository calls | Saving country then saving customer | Does not dictate SQL ordering or commit timing across all stores |
| Store synchronization | Flush or module equivalent | Does not mean the transaction has committed |
| Visibility in read models | Waiting for index or projection updates | Not guaranteed merely because a write succeeded |

`@DependsOn` expresses bean initialization dependencies; it is not a tool for ordering customers and orders. Likewise, `@Order` only works when the mechanism in use actually reads that ordering metadata.

A coordinator invoking stages sequentially usually expresses data dependencies much more clearly than scattered runners. Either way, initialization tasks must run after the step preparing schemas, collections, or required store structures according to the application's startup mechanism.

## 5. Designing fixtures for explicit relationship resolution

Fixtures should use stable keys to express relationships rather than guessing store-generated IDs.

```json
{
  "countries": [
    { "code": "VN", "name": "Vietnam" }
  ],
  "customers": [
    { "key": "customer-001", "name": "Nguyen An", "countryCode": "VN" }
  ],
  "orders": [
    { "key": "order-001", "customerKey": "customer-001" }
  ]
}
```

This is a fixture format for the coordinator illustrated in this lesson, not a format you can feed straight into a repository populator by default.

The coordinator resolves:

```text
countryCode "VN"             → actual country ID
customerKey "customer-001"   → actual customer ID
```

Actual IDs may be generated by the store. When using repositories, capture the entity or result returned by the save operation to obtain the ID, instead of assuming the input object is always mutated in place.

### Pre-write validation

For a self-contained fixture where all referenced data must appear inside the fixture, minimum checks include:

- No duplicate country codes, customer keys, or order keys.
- Every customer's `countryCode` exists in the country list.
- Every order's `customerKey` exists in the customer list.
- Required values are valid and no unhandled dependency cycles exist.

If references to data already present in the store are allowed, replace the self-contained rule with a resolution step combining fixture and store. Do not silently treat a missing target as data that can be skipped.

Pre-validation catches many errors early. It does not remove the need for store constraints, because data can still change between validation and write time.

## 6. Illustrating a coordinator independent of store mapping

The example below uses Java 17 and a `SeedStore` port. This port is application-defined code, **not a Spring Data Commons API**. Adapters implement the port using the active module's repositories.

This separation keeps the dependency plan identical while adapters decide how to represent relationships via IDs, entity references, or another suitable mechanism. The example assumes IDs are normalized to `String`; real applications may use their own ID types.

```java
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;

public final class SeedCoordinator {

    public record CountrySeed(String code, String name) {}
    public record CustomerSeed(String key, String name, String countryCode) {}
    public record OrderSeed(String key, String customerKey) {}

    public record CustomerState(String id, String countryId) {}
    public record OrderState(String id, String customerId) {}

    public interface SeedStore {
        Optional<String> findCountryIdByCode(String code);
        String insertCountry(CountrySeed seed);

        Optional<CustomerState> findCustomerByKey(String key);
        CustomerState insertCustomer(CustomerSeed seed, String countryId);

        Optional<OrderState> findOrderByKey(String key);
        OrderState insertOrder(OrderSeed seed, String customerId);
    }

    private final SeedStore store;

    public SeedCoordinator(SeedStore store) {
        this.store = store;
    }

    // Precondition: fixtures have passed structure and dependency validation.
    public void seed(
            List<CountrySeed> countries,
            List<CustomerSeed> customers,
            List<OrderSeed> orders) {

        Map<String, String> countryIds = new HashMap<>();
        Map<String, String> customerIds = new HashMap<>();

        // Stage 1: create or identify existing countries.
        for (CountrySeed country : countries) {
            String id = store.findCountryIdByCode(country.code())
                    .orElseGet(() -> store.insertCountry(country));
            countryIds.put(country.code(), id);
        }

        // Stage 2: resolve country before creating customers.
        for (CustomerSeed customer : customers) {
            String countryId = requireId(
                    countryIds, customer.countryCode(), "countryCode");

            CustomerState state = store.findCustomerByKey(customer.key())
                    .orElseGet(() -> store.insertCustomer(customer, countryId));

            if (!countryId.equals(state.countryId())) {
                throw new IllegalStateException(
                        "Customer has a different country than fixture: " + customer.key());
            }
            customerIds.put(customer.key(), state.id());
        }

        // Stage 3: resolve customer before creating orders.
        for (OrderSeed order : orders) {
            String customerId = requireId(
                    customerIds, order.customerKey(), "customerKey");

            OrderState state = store.findOrderByKey(order.key())
                    .orElseGet(() -> store.insertOrder(order, customerId));

            if (!customerId.equals(state.customerId())) {
                throw new IllegalStateException(
                        "Order has a different customer than fixture: " + order.key());
            }
        }
    }

    private static String requireId(
            Map<String, String> ids, String key, String field) {
        String id = ids.get(key);
        if (id == null) {
            throw new IllegalArgumentException(
                    "Cannot resolve " + field + ": " + key);
        }
        return id;
    }
}
```

### Contract the adapter must satisfy

- `find...` queries by the fixture's stable key and returns the exact ID existing in the store.
- `insert...` creates missing data, represents relationships according to the store's mapping, and returns the saved result.
- If a relationship is not allowed to change, the adapter or coordinator must detect conflicts rather than reassigning silently.
- Store errors must propagate so the coordinator halts dependent stages.

The example deliberately preserves existing data and verifies only the illustrated relationships. It does not sync all attributes such as country names or customer names. If fixtures must update those attributes, define a separate update policy to avoid overwriting user-edited data.

`find...ByKey` methods on the port do not imply Spring Data provides those queries automatically. Adapters can declare derived queries, explicit queries, or use primary keys appropriately per the module's capabilities. `CrudRepository` provides foundational operations like lookup by ID and save; the relationship model is still governed by your domain and store mapping.

### Avoid assumptions about `saveAll`

Do not rely on `saveAll` as an inter-aggregate dependency sorter. Calling it is not a general guarantee that Spring Data will analyze all relationships and automatically create parents before children.

If a stage uses `saveAll`, prepare required references beforehand and handle save results according to the module's contract. For APIs returning multiple entities, also avoid matching results to fixtures solely by element position unless the contract guarantees order; use explicit identifying keys for matching.

## 7. Repository populators do not replace a dependency plan

Spring Data Commons includes repository population infrastructure to move data from input resources into repositories. This infrastructure is handy for sample data, yet should not be treated by default as a dependency solver for an entire business model.

When choosing a populator, determine separately:

1. Which domain type data converts into and which repository receives that type.
2. Whether the resource list and processing order are explicitly configured and supported.
3. By which mechanism references inside input data are resolved.
4. Whether mapping supports the relationship representation in use.
5. When the process runs, which transaction wraps it, and how errors propagate.

A field containing the string `"customer-001"` does not automatically turn that string into a managed customer entity. Conversion may require known IDs, custom conversions, or a key-resolving coordinator like the example above.

If input comprises multiple data types with complex dependencies, split fixtures into explicit stages and use a dedicated coordination task. Do not rely on resource wildcards, arbitrary declaration order, or bean initialization timing to infer relationship correctness.

## 8. Choosing transaction boundaries by store

### One transaction wrapping the entire plan

If the store and configuration support it, stages can run inside a single transaction so they commit or roll back together. With proxy-based Spring transactions, the transactional method must be invoked through the proper bean/proxy; self-invoking an annotated method does not create a new transaction boundary under standard proxy mechanics.

Within the same transaction, previously written data can be used to create subsequent relationships per store rules. You do not need to commit each country separately just to create customers if the store allows the whole write chain inside one transaction.

With JPA, remember:

- Calling `save` does not guarantee the corresponding SQL executes immediately.
- The provider decides flush details and SQL ordering based on mapping, entity state, and configuration.
- Constraint errors may only surface at flush or commit.
- A successful flush does not mean the transaction has committed successfully.

Only add explicit flushes when a specific reason from the store or subsequent step requires it. Flushing every record is not a general fix for broken dependencies or mappings.

### Multiple transactions or multiple stores

If stages commit independently, creating a country successfully and then failing to create a customer can leave partial data. Multiple stores also do not automatically get atomic transactions merely because adapters use Spring Data.

In those cases, design:

- Stable keys for re-runs and identifying already-created data.
- Progress state accurate enough to know which stage completed.
- Recovery or compensation for partially written parts.
- Conditions determining whether the application may serve traffic when fixtures are incomplete.

If recording checkpoints separately, account for the case where data committed yet the checkpoint failed to record. Checkpoints aid recovery; they do not replace safe re-runnability.

## 9. Safe re-runs and multi-process handling

Fixtures are often re-run in development, testing, or after an interrupted initialization task. The desired outcome is avoiding duplicate data and leaving relationships unchanged outside defined policies.

For the lesson's example, the policy is:

| Condition | Behavior |
| --- | --- |
| Fixture key absent | Create data and capture actual ID |
| Key exists, relationship matches | Reuse existing object |
| Key exists, relationship differs | Raise error with fixture key for handling |
| Referenced data missing | Halt before creating dependent objects |

The `find` then `insert` sequence in the example **is not automatically safe when multiple processes run concurrently**. Two processes can both observe that the data does not yet exist.

The application must add appropriate safeguards, such as:

- Ensuring only one initialization task executes at a time.
- Defining unique constraints on fixture keys when the store supports them.
- Using conditional creation or upsert mechanisms if the store provides them and the update policy allows.
- Handling unique conflicts via a re-read or retry workflow obeying the store's transaction rules.

Do not catch a constraint error and keep using a transaction already marked for rollback. Recovery handling must match the active transaction manager and driver.

## 10. When the graph has dependency cycles

For instance, two departments referencing each other, or two objects requiring mutual references:

```text
A → B → A
```

No topological order exists for this cycle. Renaming files or swapping two repository calls will not solve it.

Consider these options depending on real constraints:

| Option | When applicable |
| --- | --- |
| Combine into one aggregate or persistence unit | Business model and store genuinely support saving as one unit |
| Two-pass initialization | Creating objects without relationships first, then updating links afterward is allowed |
| Pre-assign IDs | Store permits pre-determined IDs; reference-check rules must still be handled |
| Defer constraint checking | Store supports deferred constraints and is configured accordingly |
| Adjust the model | Current dependency does not accurately reflect business needs |

Pre-assigning IDs only makes identifiers known beforehand. It does not make an immediate mandatory foreign key accept a reference to a non-existent record.

Two-pass initialization is also valid only when intermediate states are permitted or wrapped in a boundary preserving required consistency. Do not disable constraint checks by default just to load fixtures, as that can leave corrupt data while the task reports success.

## 11. Preserving order in reactive flows

In reactive tasks, the order in which Java statements appear is not enough to prove write completion order.

The following example creates three independent subscriptions and expresses no dependencies:

```java
seedCountries().subscribe();
seedCustomers().subscribe();
seedOrders().subscribe();
```

If methods return `Mono<Void>`, chain them into a single pipeline:

```java
Mono<Void> seed = Mono.defer(this::seedCountries)
        .then(Mono.defer(this::seedCustomers))
        .then(Mono.defer(this::seedOrders));

// Return this Mono to the caller so it manages execution and errors.
return seed;
```

Later stages begin only after the preceding stage completes successfully. `defer` delays building each stage's work until it is subscribed to. Each helper must truly return the completion signal for all writes in that stage.

If items within a stage must be saved sequentially, use `concatMap`:

```java
return Flux.fromIterable(customers)
        .concatMap(this::saveCustomer)
        .then();
```

`flatMap` can execute multiple tasks concurrently; use it only when items are independent and concurrency is acceptable. `flatMapSequential` preserves emission order yet may still subscribe to inner publishers concurrently, so it does not replace sequential write dependencies.

An ordered pipeline does not create a transaction by itself. If reactive transactions are needed, you need a supporting store, reactive transaction manager, and matching transaction boundaries. The caller must also await the completion signal before declaring initialization done.

## 12. Verifying outcomes and diagnosing errors

Success is more than `save` methods not throwing immediately at call time. After writes and required transactions finish, verify key invariants:

- Every required fixture key exists according to the uniqueness policy.
- Each customer references the right country.
- Each order references the right customer.
- No dependent records are orphaned under business rules.
- Re-running the fixture does not increase object counts per key.

Merely counting records is insufficient: two orders might exist yet point to the wrong customers.

| Symptom | Cause to check | Resolution approach |
| --- | --- | --- |
| Foreign-key error when loading orders | Missing customer, wrong ID, mapping, or check timing | Inspect customer stage and IDs used for linking |
| No error yet references point nowhere | Store does not enforce referential integrity | Add resolution steps and invariant verification |
| Right record count yet wrong relationships | Matching IDs by position or guessing auto-generated IDs | Map by stable keys and saved return values |
| Reload produces duplicate data | Missing identification policy or concurrency constraint | Add stable keys and store-level uniqueness guards |
| Partial data exists after error | Stages commit separately or span multiple stores | Recover via checkpoints and re-run policies |
| Reactive task reports done too early | Independent subscriptions or discarded completion signals | Compose and await one pipeline representing full dependencies |
| Errors only appear on commit | Constraints checked late | Evaluate success after the transaction ends |

Diagnostic logs should include stage name, fixture key being processed, and missing dependency. If the error is `order-001` failing to resolve `customer-001`, the message should show both keys so operators can trace the source.

## 13. Applied exercise

Given fixtures comprising countries, customers, products, orders, and order lines:

1. Draw a graph with edges from prerequisite data to dependent data.
2. Pick a concrete store, specifying aggregate units, reference types, and transaction capabilities.
3. Define initialization stages and when each stage is considered complete.
4. Test missing a product referenced by an order line; verify the task halts and reports the exact key.
5. Run the fixture twice; verify both counts and relationships stay unchanged outside update policies.
6. Simulate a failure after creating customers; identify remaining data and how re-runs behave under your chosen transaction setup.
7. If using reactive flows, demonstrate that orders do not begin before the customer stage completes.

Your answer should explain why the chosen order is valid for the specific store and mapping. Repositories provide a shared data-access abstraction; an initialization plan must combine business dependencies, aggregate boundaries, and the store's actual guarantees.
