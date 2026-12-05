# Cross-module reconciliation

## Why is cross-module reconciliation needed?

In a Spring Modulith application, each module owns its own data and business rules. Modules coordinate via application events, module APIs, or published contracts. When a change propagates asynchronously, data models in different modules can update at different times.

For example, Orders confirms an order and emits OrderConfirmed. Billing updates receivables, Fulfillment prepares shipment, and an aggregated read model updates the admin dashboard. If a listener fails, an event is processed late, or a projection is updated incorrectly, states across modules can drift out of sync.

**Cross-module reconciliation** is a scheduled or on-demand verification process to determine whether related data, states, or business invariants across modules remain consistent. When a discrepancy is detected, the system records the cause and chooses a controlled remediation.

Reconciliation complements event delivery. Events propagate changes during normal flow; reconciliation catches remaining drift caused by bugs, configuration issues, deployments, legacy data, or edge cases that the event flow cannot self-heal.

~~~mermaid
flowchart TD
    O[Orders module: order data source] -->|OrderConfirmed| B[Billing module]
    O -->|OrderConfirmed| F[Fulfillment module]
    O -->|OrderConfirmed| P[Read model]
    B --> C[Reconciliation process]
    F --> C
    P --> C
    C --> D{Discrepancy detected?}
    D -->|No| E[Record successful reconciliation run]
    D -->|Yes| G[Classify and store discrepancy]
    G --> H[Remediate via module API or event]
    H --> I[Reconcile again and verify]
~~~

Reconciliation must never become an arbitrary backdoor write path across module boundaries. Each module remains responsible for modifying the data it owns.

## How does reconciliation differ from application event processing?

| Mechanism | Role | Timing |
|---|---|---|
| Application event | Announces that a business event occurred | During the business processing flow |
| Retry/resubmission | Retries a failed publication or processing attempt | When incomplete processing is detected |
| Projection rebuild | Recreates a read model from source data or event history | When recovery or projection schema changes are needed |
| Reconciliation | Compares related states to detect discrepancies | Scheduled, on-demand, or post-incident |

Retries handle work already recorded as incomplete. Reconciliation finds discrepancies retries may be unaware of, such as a missing record from an old logic bug, manually edited data, or a consumer that previously skipped an event.

Reconciliation is also not synonymous with replaying all events. A system can reconcile using current snapshots and versions without retaining complete event history.

Spring Modulith's Event Publication Registry tracks publications for managed listeners and their completion status. The registry helps detect incomplete publications under its persistence configuration, but is not by default an unbounded event store intended as the reconciliation source for all data.

## Identifying the authoritative data source

Before comparing, you must know which data is the authoritative source (*source of truth*) for each attribute. Never compare two copies and arbitrarily pick one to overwrite the other.

For example:

| Data | Owning module | Other modules that may hold copies |
|---|---|---|
| Order status | Orders | Fulfillment, Billing, read model |
| Payment status | Payments | Orders, Billing, read model |
| Available inventory | Inventory | Catalog, Orders |
| Shipment status | Shipping | Orders, Notification |
| Customer display name | Customers | Orders, read model |

If Billing keeps a copy of order status for invoicing, Orders remains the authority on whether the order is confirmed or canceled. Billing can request a snapshot from Orders via a module API or listen to published events; Billing should not directly edit Orders tables.

Some data may be owned independently by different modules. For example, Orders owns the finalized order total, while Payments owns the actual collected amount. These two values need not be equal at every moment. Reconciliation rules must be grounded in business invariants, not an assumption that identically named fields must always match.

## Defining invariants to check

An invariant is a business condition that must always hold or must hold once a defined state is reached. Reconciliation translates invariants into checkable conditions.

For example:

- A confirmed order must have a shipment request record, except for non-shippable order types.
- Total payment allocations must not exceed the invoice's amount due.
- An order projection must not hold a lower aggregate version than the version published in the latest snapshot.
- A completed refund request must have a corresponding status in Payments.
- Inventory reserved for an order must be released when the order is canceled under business rules.

Each invariant should specify:

1. Participating modules or datasets.
2. Which module is authoritative for each attribute.
3. Applicability conditions and exceptions.
4. Allowed convergence window for the data.
5. How discrepancies are identified and their severity.
6. Who or which workflow is authorized to remediate.

Do not flag a discrepancy the instant an event is published before listeners have had time to process it. If the system allows 30 seconds for convergence, reconciliation must distinguish a valid in-flight state from an overdue discrepancy.

## Common discrepancy types

| Discrepancy type | Example | How to check |
|---|---|---|
| Missing record | Orders confirmed but Fulfillment lacks a shipment request | Find source IDs missing in the receiving module |
| Orphan record | Fulfillment has a shipment for a nonexistent or invalid order ID | Find target records lacking a matching source |
| Status mismatch | Orders canceled while Billing still holds a collectible status | Compare statuses via business mapping |
| Wrong aggregate value | Read model has a different total amount from source | Compare normalized values |
| Stale projection | Read model is at version 7 while source is at version 9 | Compare versions/checkpoints |
| Missing relationship | Invoice lacks a reference to a valid order | Verify foreign references via API or snapshot |

A discrepancy record should contain enough context for investigation without forcing operators to guess what data was compared.

## Designing snapshot contracts for reconciliation

When comparing data belonging to another module, use a module API or published snapshot contract. Never directly access repositories or internal tables of another module.

A snapshot can contain:

~~~java
public record OrderConsistencySnapshot(
    UUID orderId,
    long aggregateVersion,
    OrderStatus status,
    BigDecimal totalAmount,
    Instant updatedAt
) {}
~~~

The Orders module exposes snapshots via a controlled API:

~~~java
public interface OrdersConsistencyApi {

    Optional<OrderConsistencySnapshot> findSnapshot(UUID orderId);

    Page<OrderConsistencySnapshot> findSnapshotsAfter(
        UUID afterId,
        int pageSize
    );
}
~~~

This is an example of an internal contract exposed for integration purposes; pagination and return types should be adapted to your application architecture. The API should return only fields required for invariants without leaking entities or persistence structures.

If reconciling across two independent systems, snapshots can be exchanged via API, versioned file exports, or snapshot events. Include snapshot creation time, data version, and source identifier so both sides know which points in time are being compared.

## Comparing by version rather than timestamp alone

Timestamps are useful for observation, but not always sufficient to determine change order. Clocks across machines can drift and multiple updates can occur within the same time unit.

A monotonically increasing aggregate version or sequence is usually better suited for checking whether a projection has caught up with the source.

For example:

- Orders returns a snapshot for order A with version 12.
- Fulfillment's projection records version 11.
- Reconciliation identifies the projection as stale and creates a `STALE_PROJECTION` discrepancy.
- If the projection later receives event version 12, the next reconciliation run can confirm the discrepancy is resolved.

Distinguish per-aggregate versions from Kafka partition offsets. An offset represents position within a partition, not the business version of an order. A projection consuming events from multiple partitions may need separate checkpoints per aggregate or per source.

Timestamps remain necessary for measuring lag and setting SLOs. Do not use timestamps as the sole key for skipping events or deciding newer data unless the system guarantees clock synchronization and strict ordering.

## Snapshot- and watermark-based reconciliation

A reconciliation run can take time while data continues changing. If modules are read at different moments, comparison results may reflect two non-simultaneous states.

Several strategies exist:

- **Consistent snapshot:** read data from a snapshot transaction or an API supporting a snapshot token.
- **Watermark:** establish a version, timestamp, or offset boundary up to which data is considered stable for reconciliation.
- **Version recheck:** upon detecting a mismatch, re-read source and target versions before issuing a repair action.
- **Eventual reconciliation:** accept reading both sides close in time, then recheck before concluding a discrepancy requires intervention.

Not every database or module API supports a distributed snapshot across multiple modules. Do not claim a scan represents a global system snapshot without a mechanism guaranteeing it.

A practical approach is reconciling by time window and version. Record the start time, each source's watermark, and pagination checkpoints. When a record changes during the scan, version recheck prevents repairing based on stale data.

## Running reconciliation in batches with safe pagination

Do not load entire module datasets into memory. Split work into small batches and use keyset pagination on a stable key.

General flow:

~~~text
Start reconciliation run
    |
    v
Fetch source snapshot page after checkpoint
    |
    v
Fetch corresponding state from target module
    |
    v
Normalize and compare against invariants
    |
    +--> Match: record page result
    |
    +--> Discrepancy: store discrepancy
    |
    v
Commit checkpoint and advance to next page
    |
    v
Complete run and summarize results
~~~

A checkpoint can store:

- reconciliation run ID.
- source module and target module.
- last processed key.
- watermark or snapshot version.
- start time and last updated time.
- run status and count of inspected records.

Keyset pagination is generally more stable than offset pagination when rows are inserted during a scan. The pagination key must have a stable, unique order; if using a timestamp, add ID as a tie-breaker to avoid skipping rows sharing the same timestamp.

Each batch should run in a short transaction. Never hold one long transaction across millions of rows, as that holds locks, pressures transaction logs, and degrades online business operations.

## Storing traceable discrepancies

A discrepancy record should store comparison metadata and its resolution lifecycle. Conceptual schema example:

~~~sql
CREATE TABLE reconciliation_discrepancy (
    discrepancy_id UUID PRIMARY KEY,
    run_id UUID NOT NULL,
    invariant_code VARCHAR(100) NOT NULL,
    aggregate_id UUID NOT NULL,
    source_version BIGINT,
    target_version BIGINT,
    discrepancy_type VARCHAR(40) NOT NULL,
    status VARCHAR(30) NOT NULL,
    detected_at TIMESTAMP NOT NULL,
    resolved_at TIMESTAMP NULL,
    resolution_reference VARCHAR(200) NULL
);
~~~

You can also store normalized values or hashes of both sides for investigation. Consider privacy and storage size before storing full payloads.

Common statuses:

| Status | Meaning |
|---|---|
| DETECTED | Discrepancy was just detected |
| INVESTIGATING | Root cause is being investigated |
| REPAIR_PENDING | Remediation chosen but not yet executed |
| REPAIRING | Remediation action is in progress |
| RESOLVED | Data verified as matching |
| IGNORED_WITH_REASON | Discrepancy accepted under a documented exception |

Use an appropriate idempotency key or unique constraint so repeated scans do not create endless duplicate discrepancies. You can use the combination of invariant, aggregate ID, source version, and target version as the discrepancy identity; when versions change, it may represent a separate incident to track distinctly.

Do not delete discrepancies immediately upon issuing a repair request. Retain detection, action, and outcome history for auditing.

## Classifying and choosing remediation

Not every discrepancy should be auto-repaired. Classify by cause, impact, and data ownership.

| Cause | Possible remediation |
|---|---|
| Listener has not processed publication | Resubmit publication via the configured Spring Modulith mechanism |
| Projection is stale while events remain available | Replay events or update projection by version |
| Projection wrong due to mapping bug | Fix handler, rebuild/backfill projection |
| Missing business record in receiving module | Send command via module API or emit compensating business event |
| Invalid source data | Escalate to business owner for investigation |
| Drift from manual intervention | Record audit and follow an approved repair workflow |

Repair actions must go through the API of the data-owning module. For example, to recreate a shipment request, invoke Fulfillment's public use case or emit an appropriate command/event; never insert directly into Fulfillment's table from a reconciliation job located in Orders.

If business state must change, issue an explicit business action such as ReopenShipmentRequest or PaymentAllocationCorrected. Never rewrite historical data by faking an old event as if it had just occurred.

## Avoiding race conditions during repair

A discrepancy detected at version 10 may already have resolved itself when event version 11 arrives before the repair job executes. If the job overwrites state based on stale findings, it can introduce a new discrepancy.

A safe repair workflow should:

1. Re-read source and target snapshots immediately before repairing.
2. Compare current versions against the versions recorded in the discrepancy.
3. If versions changed, mark the old discrepancy as stale/recheck and re-run the comparison.
4. Send the repair command with an idempotency key and expected version if the module supports it.
5. Let the data-owning module validate invariants in its own transaction.
6. Re-read the snapshot after repair and confirm the invariant now holds.
7. Record the resolution reference and completion timestamp.

Optimistic locking or conditional updates prevent repairs based on stale state. Never hold locks across multiple modules or across network calls to simulate a fake distributed transaction.

## Idempotency for repair actions

Reconciliation jobs can rerun after timeouts or restarts. A repair command may be sent multiple times if a worker cannot tell whether the previous attempt succeeded.

Each repair action should have a stable idempotency key, for example:

~~~text
reconcile:<invariant-code>:<aggregate-id>:<source-version>:<target-version>
~~~

The receiving module stores the key or operation ID along with the result in the same transaction as the business change. When receiving the same request again, the module returns the existing outcome instead of applying the change a second time.

If a repair command emits an application event, the event should carry a reference to the reconciliation run or discrepancy for traceability. Never generate a new key on every retry, as that defeats recognizing the same action.

## Separating discrepancy detection from repair actions

In many systems, it is best to separate two steps:

- **Detection:** read snapshots, compare invariants, and persist discrepancies.
- **Repair:** take classified discrepancies, re-verify current data, and invoke module APIs to remediate.

Separating these steps allows running in detection-only (*dry run*) mode, reviewing findings before repairing, throttling concurrent repairs, and applying distinct policies per discrepancy category.

For severe errors or financially impactful actions, require authorized human review before execution. For low-risk rebuildable projections, auto-repair can proceed after version and idempotency checks.

A reconciliation run should have an explicit mode such as DETECT_ONLY or DETECT_AND_REPAIR. Record who or which system triggered it, invariant configuration, watermarks, and the number of repairs executed.

## Reconciling projections and read models

Projections are a common use case for cross-module reconciliation. The authoritative source provides an aggregate version or snapshot; the read model stores the last applied version.

Example:

| Order ID | Source version | Projection version | Outcome |
|---|---:|---:|---|
| A-100 | 12 | 12 | Match |
| A-101 | 9 | 7 | Stale projection |
| A-102 | 5 | None | Missing projection |
| A-103 | 8 | 10 | Projection ahead of source version, requires investigation |

A projection with a higher version than the source must not be blindly overwritten. The source snapshot might have been read earlier, the projection might have received a newer event, or the two versions may not share the same scope. Verify version semantics before concluding data is wrong.

If the projection is a rebuildable snapshot, repair can fetch the latest snapshot from the owning module and upsert by version. If the projection is an incremental model dependent on every delta, check for event gaps and backfill in order rather than overwriting a few fields.

## Reconciling aggregated data and monetary amounts

Comparing monetary amounts requires clear normalization rules:

- Same currency and scale.
- Same rounding rules.
- Distinguish pre-tax, post-tax, and actual collected amounts.
- Define the data cutoff point.
- Specify tolerance if business rules allow rounding variance.

Never compare `BigDecimal` by converting to `double`, as floating-point precision errors can arise. Use decimal comparison and published scale/currency rules.

An aggregate may change during reconciliation. Use consistent snapshots or watermarks, and never automatically adjust balances with an addition/subtraction based solely on an unverified difference. For financial data, every correction should include a reference, reason, actor, and audit trail.

## Scheduling and throttling reconciliation load

Reconciliation can run on a schedule, upon operational events, or on support request. Frequency depends on criticality and query cost.

Design for:

- Incremental runs via changed-since or checkpoints to avoid scanning everything every time.
- Less frequent periodic full scans to catch missed discrepancies.
- Limits on page size, concurrency, and module API call rates.
- Leases or distributed locks if multiple instances might start the same run.
- Resuming from checkpoints after restarts.
- Timeouts and cancellation to prevent runaway runs.
- Off-peak scheduling if reconciliation queries impact online systems.

Never rely on a distributed lock as the sole correctness guarantee. Even with locks, idempotency and conditional updates remain essential because leases can expire or an old worker can continue after losing ownership.

## Testing cross-module reconciliation

Tests should cover detection, race conditions, repair actions, and rerunnability:

| Case | What to verify |
|---|---|
| Both sides match | No discrepancy created |
| Missing target record | Correct aggregate and invariant identified |
| Target version lower than source | Classified as stale projection |
| Version changes during repair | Newer data is not overwritten; recheck requested |
| Reconciliation rerun | No duplicate discrepancies or duplicate repairs |
| Module API rejects command | Error state stored and retryable |
| Source returns empty page | Run completes cleanly with checkpoint |
| Data mutates during pagination | No missed records or false positives from pagination |
| Discrepancy repaired | Re-read and invariant verified before marking RESOLVED |
| One module temporarily unavailable | Run records partial failure, does not mark overall run successful |

You can use module integration tests to verify API boundaries and event contracts. Reconciliation tests should not shortcut into another module's internal repositories; use public APIs or published test fixtures.

For asynchronous jobs, use bounded waiting conditions and inspect checkpoints. Avoid fixed sleeps.

## Observability and auditing

Each reconciliation run needs a run ID linking logs, metrics, and discrepancies. Useful metrics include:

- Records inspected by module and invariant.
- New, in-progress, resolved, and reason-ignored discrepancies.
- Run duration and batch count.
- Module API call count, error rate, and latency.
- Succeeded/failed repair command counts.
- Age of the oldest open discrepancy.
- Interrupted or resumed run counts.
- Counts of detected version gaps or projection lag.

Logs should contain run ID, discrepancy ID, suitably formatted aggregate ID, invariant code, and resolution reference. Avoid logging sensitive payloads or unnecessary personal data.

Metric labels should have bounded cardinality, such as module, invariant code, and discrepancy type. Never use aggregate ID or event ID as metric labels.

Audits should record who or which component started the run, configuration used, snapshots/versions compared, actions taken, and verification results. If a discrepancy is accepted as an exception, store the reason and authorizing approver.

## Process for designing cross-module reconciliation

When adding a reconciliation workflow, follow this sequence:

1. Identify business invariants and the owning module for each field.
2. Choose snapshot APIs or published data contracts for each source.
3. Define watermarks, versions, and stable pagination.
4. Normalize data and define exact matching criteria.
5. Persist traceable runs, checkpoints, and discrepancies.
6. Classify discrepancies and define permitted repairs.
7. Execute repairs via module APIs or events with idempotency keys.
8. Re-read data and verify invariants after repair.
9. Monitor backlog, discrepancy age, API errors, and run outcomes.
10. Test repeated runs, concurrent data changes, and restart recovery.

Cross-module reconciliation catches discrepancies that normal event flows may miss. When authoritative sources are clear, comparisons rely on invariants and versions, discrepancies are audited, and repairs go through the owning module's API, the system can recover consistency while preserving business boundaries.

## References

- Spring Modulith Reference — Application Events and Event Publication Registry: https://docs.spring.io/spring-modulith/reference/events.html
- Spring Modulith Reference — Application Module Structure and Boundaries: https://docs.spring.io/spring-modulith/reference/fundamentals.html
- Spring Framework Reference — Transaction-bound Events: https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html
