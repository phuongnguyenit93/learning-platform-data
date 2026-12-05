# Limits of Commons APIs When Operating Across Multiple Data Systems

## Objectives and Scope

Spring Data Commons provides a common language for many data tasks: repositories, CRUD, derived queries, pagination, sorting, projections, and auditing. As a result, application code can use familiar API forms when working with multiple stores.

API uniformity does not create a unified storage system. Two repositories sharing the same `save` method can still write to two backends with different transactions, consistency models, identifier types, and error handling.

This lesson belongs to the **Transaction Boundaries** chapter and helps you:

- Identify which guarantees Commons provides and which belong to each store.
- Analyze failures when a use case writes to multiple systems.
- Distinguish local transactions, distributed transactions, and eventual consistency workflows.
- Apply outbox, safe duplicate handling, and properly scoped compensation.
- Understand the limits of queries, pagination, projections, and metadata when data resides in multiple places.

The examples use a relational database as the primary source of truth, a document store for a read model, and a search engine. This is an illustrative model; Commons does not require applications to use that architecture.

## 1. A Shared API Does Not Mean Shared Execution Guarantees

At the abstraction level, you may see:

```java
<S extends T> S save(S entity);
Optional<T> findById(ID id);
void deleteById(ID id);
```

These familiar signatures help organize code around repositories. They do not guarantee that:

- The repositories share a connection or session.
- Two backends commit together or roll back together.
- A read in system B immediately sees a write just completed in system A.
- Two ID types share the same encoding.
- Every store supports the same isolation, locking, or multi-record transactions.
- A query can automatically join data across backends.

You can picture three layers of guarantees:

| Layer | Example guarantees |
|---|---|
| API contract | Existence of a lookup-by-ID method, return type representing not-found |
| Specific store and resource | Single-document atomicity, single-database transactions, locking capabilities |
| Application workflow | Read-model synchronization, retries, duplicate detection/handling, and compensation when multi-step flows fail |

Commons helps at the abstraction layer. Correctness of a cross-system process must also be designed at the other two layers.

## 2. Start with Invariants and the Authoritative Source of Truth

Suppose order creation involves three systems:

```text
OrderService
    |
    +-- SQL: order and order line items
    |
    +-- Document store: order summary screen
    |
    +-- Search engine: keyword search
```

Do not start by calling three `save` methods. First, identify which data determines business correctness.

For example:

| Data or invariant | Responsible system |
|---|---|
| Order and line items must be valid together | SQL database of the order service |
| Order number is unique | Constraint in the primary source of truth |
| Read model displays the latest synchronized state | Document store |
| Search-supporting index | Search engine |
| Payment status confirmed | Corresponding payment system |

The read model and index can be derived data. When they lag in updating, the order still exists in the primary source.

Conversely, if "an order must not be created unless inventory is reserved" is a business requirement, inventory is no longer just a replica for search. It requires a stateful coordination workflow rather than being treated merely as an index update task.

The authoritative data source must be specified explicitly for each decision. Avoid letting both database A and database B treat themselves as the primary source for the same field without a conflict resolution rule.

## 3. Why One Annotation Does Not Cover Every Repository

Consider the illustrative snippet:

```java
@Transactional(transactionManager = "ordersTx")
public Order create(CreateOrder command) {
    Order saved = sqlOrders.save(Order.from(command));

    orderViews.save(OrderView.from(saved));

    searchOrders.save(SearchOrder.from(saved));

    return saved;
}
```

Assumptions:

- `sqlOrders` uses JPA and an SQL database managed by `ordersTx`.
- `orderViews` uses a separate MongoDB instance.
- `searchOrders` uses a separate search engine.

If `ordersTx` is only the local SQL transaction manager, the annotation above does not automatically enlist MongoDB and the search engine into one shared transaction.

A possible scenario:

```text
1. SQL starts a transaction.
2. SQL repository applies changes in that transaction.
3. Document store saves the read model successfully.
4. Search engine returns an error.
5. SQL transaction rolls back per error rules.

Final state:
- SQL has no committed order.
- Document store may still contain the read model for that order.
- Search engine has no corresponding entry.
```

Changing the call order only changes which kind of partial state can appear. It does not create atomicity across all three backends.

Even when all three calls return successfully, consider when the SQL transaction commits. Commit can fail after the service finishes its method body.

## 4. Two Transaction Managers Are Still Two Boundaries

An application might configure:

- `ordersTx` for the orders database.
- `catalogTx` for the catalog database.
- Another manager for the document store if the backend and configuration support transactions.

That allows each resource to be managed properly. It does not automatically create a global commit mechanism.

Example of service A calling service B:

```text
Service A: ordersTx transaction
    |
    +-- Service B: catalogTx transaction
            |
            +-- commit catalogTx
    |
    +-- A throws an error
            |
            +-- roll back ordersTx
```

If B has already committed an independent local transaction, A rolling back does not automatically undo B's data.

Distinguish the following:

| Mechanism | Scope of guarantee |
|---|---|
| Single local transaction manager | The resources that manager actually manages |
| Multiple local managers | Multiple independent boundaries unless an appropriate coordination mechanism exists |
| Sequential per-resource commits | Can fail mid-way and leave partial results |
| Distributed transaction with coordinator | Applies only to supported resources and protocols, configured properly |
| Saga or workflow | Coordinates local steps, tracks state, and executes forward progress or compensation |

Propagations like `REQUIRED` or `REQUIRES_NEW` do not turn arbitrary local managers into a distributed transaction manager.

### Role of JTA and Coordination Protocols

A system can use infrastructure such as JTA with compatible resources to perform distributed transactions. That capability comes from the transaction infrastructure, drivers, backends, and resource configuration.

You cannot conclude that a repository can participate in a distributed transaction merely because it extends a Commons interface.

Conversely, you should not claim all multi-database transactions are impossible. The right question is: do these specific resources support the chosen coordination mechanism, and have they been enlisted properly?

## 5. Assigning Repositories to the Right Store Is Only the First Configuration Step

When multiple Spring Data modules are on the classpath, make clear which repository belongs to which store.

For example:

```java
import java.util.UUID;

import org.springframework.data.jpa.repository.JpaRepository;

public interface OrderRepository
        extends JpaRepository<Order, UUID> {
}
```

```java
import org.springframework.data.mongodb.repository.MongoRepository;

public interface OrderViewRepository
        extends MongoRepository<OrderView, String> {
}
```

The application must also configure scan scopes, mappings, and resources for each repository group appropriately. An interface extending only a shared abstraction may need extra information for modules to identify the right store when multiple modules participate.

Avoid annotating the same domain type for multiple stores as a way to "auto-sync." Mapping for two backends does not create replication, shared transactions, or conflict resolution.

A clear way to organize types is to distinguish:

- Domain or aggregate used for business decisions.
- Entity stored in the primary source.
- Document used for the read model.
- Document used for the search index.
- Event data used to transmit changes between systems.

Types can share information, but transformations should be explicit. Repository metadata only helps the framework understand each repository's structure; it does not prove replicas stay consistent.

## 6. Cross-System Failures Are Not Just Success or Failure

A network call can end in an uncertain state:

```text
Application sends write request
    |
Backend writes successfully
    |
Response lost due to dropped connection
    |
Application receives timeout
```

The application cannot conclude from a timeout alone that the backend did not write.

Minimal failure analysis table for two steps A and B:

| Scenario | What may have happened | Risk if retrying without design |
|---|---|---|
| A not complete, B not called | Unknown whether A committed if response was lost | Creating duplicate data in A |
| A committed, B failed explicitly | Data exists in A, missing in B | Missing replica |
| A committed, B timed out | B may or may not have written | Duplicate writes or side effects |
| A and B succeeded, process crashed before recording outcome | Data may be complete, workflow state not updated | Re-running the entire workflow |
| B receives updates out of order | B may overwrite newer state with older state | Read model regresses to an older version |

Therefore, a handling strategy needs operation identifiers, progress state, and outcome checks. A `try/catch` block wrapping multiple repositories is not enough to handle these scenarios.

## 7. Outbox: Recording Sync Intent in the Same Transaction as the Primary Source

If the document store and search engine hold derived data, writing to the primary source can be decoupled from synchronization.

```text
Within one SQL transaction:
    write Order
    write OutboxEvent
    commit together

After commit:
    relay reads committed events
    publishes events
    consumer updates read model and index
```

The core requirement is that the business record and the outbox record sit in the same genuine transaction scope. Writing the order to SQL and writing the "outbox" to an independent database does not close the gap between the two writes.

### 7.1. Data of an Outbox Event

A record can contain:

| Field | Purpose |
|---|---|
| `eventId` | Uniquely identifies the event and detects duplicate processing |
| `aggregateId` | Identifies the source aggregate |
| `aggregateRevision` | Order of business changes on the aggregate when needed |
| `eventType` | Event type |
| `schemaVersion` | Payload structure version |
| `payload` | Data needed by consumers |
| `occurredAt` | Timestamp recorded, for observability |
| Delivery status | Tracks relay progress per specific design |

`aggregateRevision` in the example is an explicitly managed business revision. Do not assume it is a JPA `@Version` value incremented on every `save` call.

`occurredAt` is also not a reliable global ordering mechanism across machines.

### 7.2. Service Writes Only Data Within the Local Boundary

```java
import java.util.UUID;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PlaceOrderService {

    private final OrderRepository orders;
    private final OutboxRepository outbox;

    public PlaceOrderService(
            OrderRepository orders,
            OutboxRepository outbox) {
        this.orders = orders;
        this.outbox = outbox;
    }

    @Transactional(transactionManager = "ordersTx")
    public UUID place(CreateOrder command) {
        Order saved = orders.save(Order.create(command));

        OutboxEvent event = OutboxEvent.orderPlaced(
                UUID.randomUUID(),
                saved.getId(),
                saved.getBusinessRevision(),
                saved.toEventPayload());

        outbox.save(event);

        return saved.getId();
    }
}
```

Example assumptions:

- `OrderRepository` and `OutboxRepository` are both SQL repositories using the same resource managed by `ordersTx`.
- The domain validates data and initializes the business revision properly.
- Entities, command types, and payload conversion methods are defined appropriately.
- Mapping, schema, and transaction participation are configured.

The service does not update the read model directly in this transaction. It writes a durable intent to synchronize after the source data commits.

If an enclosing outer transaction exists, final commit still follows that outer boundary. Do not announce that the order has committed merely because the method body returned.

## 8. Outbox Still Requires Handling Duplicate Delivery

Outbox solves writing source data together with event publication intent. It does not by itself make publishing the event and marking it "sent" atomic with the broker or consumer.

Relay example:

```text
1. Read undelivered event.
2. Publish event successfully.
3. Process stops before marking as delivered.
4. Restarts and publishes the same event again.
```

Re-sending the same `eventId` must be anticipated in the design.

If you flip the order to "mark as sent and then send," the process can crash between the two steps, leaving the event unsent yet skipped. Thus you cannot obtain an exactly-once guarantee merely by reordering steps.

The relay needs appropriate policies for:

- How multiple instances claim work to avoid uncontrolled contention.
- Recovering work when an instance stops.
- Rate-limited retries with backoff.
- Detecting persistently failing events.
- Monitoring lag and backlog size.
- Retention or cleanup after meeting operational requirements.

Locking, leasing, or change-log tailing strategies depend on the backend and deployment tools. Commons does not provide a universal relay algorithm for every store.

## 9. Consumers Must Intentionally Handle Duplicates and Ordering

### 9.1. Idempotency Is Not Just Catching Duplicate-ID Errors

A consumer must define the scope of repeated operations. For example, applying the same event twice must have the same effect as applying it once.

The following approach has a race condition:

```text
if eventId has not been processed yet:
    increment total order count
    mark eventId as processed
```

Two consumers can both pass the check before either marks it. A process can also crash after incrementing the total but before recording the marker.

If using an inbox to track processed events, recording the marker and updating business state must occur in the same consumer transaction, paired with an appropriate constraint or atomic operation.

```text
Consumer's local transaction:
    claim eventId processing via deduplication mechanism
    update target data
    commit both
```

If the target store does not support transactions across the records to update, change the storage design, use another idempotent operation, or accept a separate recovery workflow. Never assume an inbox in one database atomically protects updates in another database.

### 9.2. Snapshots and Deltas Have Different Rules

Consider two events:

```text
revision 10: full state of the order
revision 11: full state of the order
```

If the read model is already at revision 11, it can ignore the revision-10 snapshot via an atomic conditional update.

With deltas, such as "increment quantity by 2," skipping a missing revision can corrupt the result. Consumers must detect gaps, process in order, or rebuild from the primary source.

Do not use a "higher revision wins" overwrite rule for all event types without distinguishing snapshots from deltas.

### 9.3. Version Updates Must Be Atomic

A "read current revision, compare in Java, then write" sequence can still be interleaved by two consumers.

Use an appropriate mechanism at the target store, such as:

- Conditional update or compare-and-set.
- Backend optimistic concurrency.
- Local transaction.
- Serializing work per aggregate alongside a proper recovery mechanism.

Optimistic locking on a SQL entity does not automatically protect a document in MongoDB or a record in a search engine.

### 9.4. Deletes Also Need Protection Against Stale Data Reappearing

If a read model is deleted completely, a late-arriving older event can recreate it. Depending on requirements, retain a tombstone or revision metadata so the consumer knows a newer deletion already occurred.

Aggregate identifiers, recreation lifecycles, and ID reuse rules must be clear. `deleteById` on a repository does not automatically handle these synchronization issues.

## 10. Retries Also Require an Input Idempotency Contract

Handling duplicate events does not completely solve users resending an order-creation request.

For example:

```text
Client sends create-order request.
Server commits successfully.
Response is lost.
Client resends the same request.
```

If the server generates a new order ID and event ID each time, the outbox still works correctly, yet there may be two technically valid orders.

When a use case must prevent duplicate creation, use a request idempotency key with these conditions:

- Clear key scope, such as per customer or tenant.
- Atomic constraint preventing two requests from claiming the same key.
- Binding the key to request data or an appropriate payload fingerprint.
- Storing the outcome or processing state to return when the request is resent.
- Coordinating the idempotency record with business data within the same boundary when needed.

The same key with a different payload must have an explicit handling rule; never silently treat it as the same operation.

Idempotency is a property of an operation within a defined scope. It is not created simply by choosing `CrudRepository` or using UUIDs.

## 11. Sagas: Used for Multi-Step Business Flows with Their Own State

Outbox fits broadcasting committed changes to other systems. When multiple systems collaborate to make business decisions, a more explicit workflow is usually required.

For example:

```text
Create order in PENDING status
    |
Reserve inventory
    |
Request payment
    |
Confirm order
```

If payment fails after inventory was reserved, the workflow may need to release the reserved stock and transition the order to an appropriate status.

A saga orchestrates local transactions and forward or compensating steps. It does not create a single physical rollback across all backends.

| Action that already occurred | Forward progress or compensation that may be needed |
|---|---|
| Inventory reserved | Release the reservation per inventory rules |
| Payment collected | Execute a refund workflow supported by the payment system |
| Notification sent | May send a corrective notification; cannot "un-send" |
| Shipment confirmed | Handle according to actual state; may require business intervention |

Compensation can also fail or need retries. Therefore, the workflow must persist durable state, track executed steps, and handle incomplete cases.

Do not use `catch` followed by calling `delete` backward across every repository to simulate a saga. Such a delete may not correspond to a valid compensating action and can also fail.

## 12. Cross-Store Reads Have No Automatic Shared Snapshot

Suppose the application reads:

1. The order from SQL.
2. Shipping status from another service.
3. Customer read model from MongoDB.

Even when each read succeeds, the values may reflect different points in time.

For example:

```text
t1: read Order in PAID status
t2: another system transitions Order to CANCELLED
t3: read Shipment in newly updated status
```

The combined result does not automatically represent a single consistent point in time.

A SQL-only transaction does not create a snapshot for MongoDB or HTTP calls. Spring Data projections also only describe the data to return using the capabilities of the respective store's query and mapping engine; they do not create a distributed snapshot.

Handling depends on the read contract:

- Use a pre-aggregated read model for screens that tolerate lag.
- Read directly from the authoritative source for decisions needing the latest state.
- Include revision or update timestamps in results when useful.
- Design a validation check when needed to avoid decisions based on stale data.

Do not use display status from a search index as the sole proof that a change-sensitive business operation is still valid.

## 13. Pageable, Sort, and Count Do Not Automatically Compose Into Cross-Store Queries

Suppose you need to find:

> Orders belonging to VIP customers in MongoDB, sorted by total amount in SQL, taking the top 20 results.

An easy-to-make mistake:

```text
Fetch the top 20 orders from SQL by total amount.
Read customers from MongoDB.
Filter for VIP customers in Java.
Return the result as a 20-element page.
```

This only filters an already-truncated subset. It can miss valid orders outside the first 20 records and cannot provide an accurate total count of matching results.

Other issues:

- Combining two local pages does not automatically form one global page.
- Summing counts from multiple stores can double-count the same entity.
- A `Sort` requesting a property that does not exist in the queried store does not automatically turn into a remote join.
- `findAllById` result order should not be assumed to match input ID order unless the specific contract guarantees it.
- Data changing during aggregation can cause page content and total count to disagree.

Possible design directions include:

| Need | Suitable organization to consider |
|---|---|
| Multi-criteria search across sources | Read model or index already containing the fields needed for filtering and sorting |
| Detail page for a known set of IDs | Batch lookup and explicit result assembly by ID |
| Reports with a well-defined data cutoff | Snapshot or data pipeline with explicit point-in-time rules |
| Business decisions needing immediate accuracy | Read and validate at the source responsible for the invariant |

An algorithm merging results from multiple sources is only valid under explicit assumptions about ordering, completeness, and data freshness. `Page` or `Slice` types do not supply those assumptions on the application's behalf.

## 14. Identifiers, Auditing, and Metadata Also Have Limits

### 14.1. IDs Need a Conversion Contract

An ID in SQL may be represented as a UUID, whereas a document store saves it as a string or a separate field.

Clarify:

- Is it a shared business ID or a store-specific technical ID?
- Is tenant part of the key?
- Does normalization of uppercase, lowercase, or formatting matter?
- Are IDs ever reused or do they always represent one unique entity over the system's lifetime?
- By which field do consumers look up the replica?

Generics `Repository<T, ID>` describe the ID type for one repository. They do not verify ID equivalence between two backends.

### 14.2. Auditing Is Not a Global Commit Clock

Metadata such as creator, creation date, and modification date help trace changes according to each store's integration.

They do not prove:

- That two writes committed together.
- That business order across machines matches timestamp order.
- That an event has been applied in every consumer.
- That an operation completed in an external system.

If a synchronization process writes a read model, decide whether the auditor represents the original user, the service account, or both in separate fields. Do not silently lose change provenance when crossing systems.

### 14.3. Version and Schema Version Serve Different Purposes

| Metadata | Question it helps answer |
|---|---|
| Optimistic locking version | Was the record concurrently modified under this store's mechanism? |
| Aggregate revision | Where does this business change sit in the aggregate's sequence? |
| Event schema version | Which payload structure should the consumer decode? |
| Correlation ID | Which activities belong to the same processing flow? |
| Event ID | Has this exact event already been received? |

Do not use a single version field and assume it solves concurrency locking, event ordering, and schema compatibility all at once.

## 15. API Contracts Should Reflect Actual Progress

If the primary source write committed while the read model has not yet updated, the API should express that state accurately.

For example, a business result might provide:

```json
{
  "orderId": "4c72d5e2-448d-4fe4-ae59-31713e17022e",
  "orderState": "PENDING",
  "operationId": "op-2026-001"
}
```

These statuses and identifiers must be persisted or derived from the real processing model. Do not report global success merely because the first call succeeded.

Choosing an HTTP status depends on the specific contract: completing primary-source resource creation versus accepting an in-progress workflow are two situations that should be described clearly.

When reading immediately by a newly created ID, direct callers to the primary source or an appropriate status endpoint. Avoid telling clients to immediately search an eventually synced index and treat not-yet-present results as creation failure.

If the application accepts eventual consistency, state clearly which parts can lag, how progress is observed, and when retries are safe.

## 16. Recovery and Reconciliation Are Part of the Design

A synchronization system must be able to detect missing or inaccurate replicas, even when the normal path already includes retries.

Examples of reconciliation tasks:

- Comparing read-model revision with the primary source per aggregate.
- Detecting events sitting in backlog too long.
- Finding workflows that have not reached a terminal state.
- Rebuilding indexes from primary source data.
- Checking replicas that no longer have a corresponding source aggregate.
- Tracking rates of duplicate, out-of-order, and undecodable events.

Rebuilding a read model must account for updates happening during the rebuild. An old scan overwriting newer data can introduce new drift without revision rules or generation switching.

Useful metrics include sync lag, workflow stall duration, and tasks needing intervention. Merely counting "repository did not throw an exception" does not measure cross-system consistency.

## 17. Choosing Coordination Mechanisms by Required Guarantees

| Primary requirement | Design direction to evaluate |
|---|---|
| Multiple changes in the same resource must be atomic | A local transaction with an appropriate scope |
| Multiple resources require atomicity and support coordination protocols | Compatible distributed transaction infrastructure, properly configured and operated |
| Updating derived data after primary source commit | Outbox or durable change-transfer mechanism, idempotent consumers |
| Multiple systems execute independent business steps | Stateful saga or workflow with compensating actions |
| Frequent queries combining data from multiple sources | Pre-aggregated read model or index with a lag contract |
| Network requests retried without repeating effects | Idempotency contract with persisted state and atomic constraints |

Mechanisms can be combined. A saga can use an outbox to emit events for each step. A consumer can use a local transaction to update an inbox together with target data.

What must remain clear is each guarantee's scope. No single Commons interface automatically replaces every mechanism in the table.

## 18. Practice Exercise

Design an order-creation feature with SQL as the primary source and a document store as the read model:

1. List which invariants must be protected inside the SQL transaction.
2. Write the flow storing the order and outbox via two repositories sharing the same resource.
3. Define event ID, aggregate ID, business revision, and schema version.
4. Describe how the relay recovers after publishing successfully without recording delivery.
5. Design a consumer that tolerates receiving the same event twice.
6. Describe how to handle revision 12 arriving before revision 11 for snapshot events and for delta events.
7. Design duplicate-creation prevention when the client resends a request after a timeout.
8. Identify which endpoint should be used to read status right after order creation.
9. Explain why taking an SQL page and filtering by MongoDB data does not automatically produce a valid global page.
10. Propose a way to detect and repair missing read models.

Scenarios to analyze include the process crashing after primary-source commit, lost network responses, a consumer finishing processing without acknowledging the message, and compensation failures. For each scenario, indicate which durable data enables the workflow to resume.

## 19. Key Takeaways

Spring Data Commons unifies how many data operations are expressed, but it does not unify transactions, observation timing, or query capabilities across backends.

When multiple systems participate, identify the authoritative source, the true scope of atomicity, and the intermediate states that can arise if a step fails. Then choose transactions, outbox, idempotency, workflows, and read models according to the guarantees the business requires.

A sound design must explain how to recover from failures and how to tell when data is synchronized. Simply having multiple repository calls return successfully is not enough to prove it.
