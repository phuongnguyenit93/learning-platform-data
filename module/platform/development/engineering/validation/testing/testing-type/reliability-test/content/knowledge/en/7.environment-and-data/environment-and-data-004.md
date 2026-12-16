# Preparing Data with Explicit States and Business Invariants

Reliability testing does not merely require enough data to generate load. Data must also have valid business states, consistent relationships across components, and verifiable state-transition conditions. If a dataset contains only independent records without in-flight transactions, pending messages to consume, or cross-service constraints, tests may miss data loss, duplication, out-of-order bugs, and half-completed states after timeouts, retries, or failovers.

This lesson belongs to the `VALIDATION_TESTING_TYPE_RELIABILITY_TEST` module, focusing on SLI/SLO targets, long-running soak tests, fault injection, failover, and post-incident recoverability. The goal is to prepare data reflecting the business lifecycle, define invariants that must hold in every scenario, build independent reconciliation oracles, and verify data after failures or recovery.

## 1. Why Does Data Need Explicit Business States?

A record in a system typically progresses through multiple states. An order can be created, awaiting payment, paid, being prepared, shipped, or canceled. A message can be queued, processing, acknowledged, or placed into a dead-letter queue. An account can be active, locked, or pending verification.

These states govern which operations are allowed next. If test data contains only records in terminal states, it is hard for the team to test high-risk moments such as:

- A transaction written to the database before its message is emitted.
- A message received by a consumer before processing results are committed.
- Payment confirmed at the provider before the order service updates status.
- A client timing out after the server completes an operation and resending the same request.
- Failover occurring before a replica receives all recent data.
- Backup restoration bringing related services back to different data points.

Stateful data helps create exact conditions for those scenarios. Teams can deliberately place a transaction mid-workflow, trigger a fault at a specific boundary, and verify whether the system continues correctly.

## 2. What Is a Business Invariant?

A **business invariant** is a condition that must always hold true for data or workflow behavior, even under concurrency, retries, failures, replica failovers, or recovery. An invariant describes what the business must never violate; it does not depend on a specific implementation detail.

Examples for an ordering service:

- An order-creation request with the same idempotency key creates at most one business order.
- Order total must equal the sum of line items plus fees and taxes according to defined calculation rules.
- A canceled order must not transition to shipped without a valid reopening workflow.
- Reserved or deducted inventory must not exceed sellable quantity per inventory policy.
- A confirmed payment transaction must not vanish from reconciliation history.
- Each business message is processed according to the designed delivery semantics; redelivery must not cause duplicate side effects.

An invariant differs from a specific data example. "Order ORD-100 has total 500,000 VND" is one case's data. "The total of every order must match its line items, taxes, and fees per pricing rules" is an invariant applicable across many cases.

### 2.1. Distinguishing Invariants from States and State Transitions

- **State** describes an object's current condition, e.g., `PENDING_PAYMENT`.
- **State transition** describes an allowed change, e.g., `PENDING_PAYMENT` to `PAID` upon valid payment confirmation.
- **Invariant** is a condition that must hold before, during, or after state transitions—for example, order total does not change after payment is confirmed, and every payment transaction has a unique reference code.

A valid state alone does not guarantee all data is valid. An order can have status `PAID` without a corresponding payment transaction; this violates the relational invariant between orders and payments.

## 3. Building State Models and Transition Rules

Before generating fixtures, describe the business object's lifecycle. For each state, define entry conditions, permitted operations, emitted events, and valid next states.

Simple order model example:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_PAYMENT: Confirm order
    PENDING_PAYMENT --> PAID: Payment succeeds
    PENDING_PAYMENT --> PAYMENT_FAILED: Payment fails
    PAYMENT_FAILED --> PENDING_PAYMENT: Valid retry
    PAID --> PROCESSING: Start processing
    PROCESSING --> SHIPPED: Hand off for shipping
    SHIPPED --> DELIVERED: Confirm delivery
    DRAFT --> CANCELLED: Cancel order
    PENDING_PAYMENT --> CANCELLED: Cancel per policy
    PAYMENT_FAILED --> CANCELLED: Cancel order
```

This is an illustrative model. Real states should be based on product rules—for example, allowing refunds after `PAID`, handling failed delivery, or reopening canceled orders under special permissions.

For each state transition, specify:

1. Source state and target state.
2. Preconditions, permissions, and required data.
3. Data writes and transaction boundaries.
4. Emitted events or messages.
5. Behavior on timeout, retry, or duplicate messages.
6. Invariants that must hold after completion.
7. How to recover if an error occurs between steps.

Do not create states by editing a single field directly while skipping related data relationships. For example, setting `order.status = PAID` without creating a payment record or ledger entry produces an invalid fixture. Use factories, APIs, or seed procedures that construct all necessary relationships.

## 4. Categories of Invariants to Verify

Invariants should be categorized so the team does not check only a few fields while missing end-to-end correctness.

| Invariant Category | Example | Verification Method |
|---|---|---|
| Uniqueness | One idempotency key never creates multiple business orders | Count records by key, reconcile requests and outcomes |
| Referential integrity | Orders reference existing customers and line items | Check foreign keys or reconciliation queries |
| Calculation | Total matches quantities, unit prices, taxes, and fees | Recalculate from independent source data |
| Valid state | No transition from a terminal state to an unpermitted state | Inspect transition history and state machine |
| Inventory/limits | Never sell beyond allowed quantity | Reconcile reserved, sold, and remaining quantities |
| Cross-service consistency | Paid orders have payment records and matching reconciliation state | Compare order, payment, and ledger via correlation ID |
| Messaging | Messages are not lost; redelivery causes no duplicate side effects | Compare outbox, broker, consumer results, and deduplication keys |
| History/audit | Critical actions have trails and proper actors | Reconcile audit logs with business history |
| Recovery | Post-restore data preserves invariants and recovery point lies within RPO | Run invariant check suite on recovered data |

Each invariant needs a defined scope, calculation method, and expected consistency level. For instance, a system may allow aggregate metrics to lag by a few seconds, but must never allow a confirmed payment transaction to disappear. Distinguish acceptable eventual consistency from genuine data bugs.

## 5. Preparing Data by State and Scenario

Do not create a dataset containing only "happy-path" records. Create groups reflecting normal, boundary, and in-transition states.

### 5.1. Steady-State Data

These are records that have completed a workflow and are no longer pending processing. Examples: delivered orders, issued invoices, reconciled payments, or verified accounts. This group helps test queries, reporting, re-reads, and integrity over operational time.

### 5.2. In-Transition Data

This group is vital for reliability testing because faults frequently occur between steps:

- Order created but not yet paid.
- Payment awaiting external confirmation.
- Inventory reserved but order not finalized.
- Outbox written but message not yet published.
- Consumer received message but result not yet committed.
- Transaction awaiting retry or sitting in a dead-letter queue.

Create fixtures at defined transaction or message boundaries. Then simulate process crashes, timeouts, or failovers and check whether the system can resume, compensate, or bring transactions to a consistent state.

### 5.3. Error Data and Valid Edge Cases

Create data capable of exercising rejection rules or special handling:

- Min/max boundary values, zero quantities, or very large values within valid ranges.
- Records with missing optional fields, nulls, or empty strings permitted by schema.
- Multiple requests updating the same entity.
- Two transactions competing for the last unit of inventory.
- Timestamps near day boundaries, time zones, or date rollovers.
- Duplicate, delayed, or out-of-order messages within supported system bounds.
- Ambiguous dependency responses, such as a timeout after the operation may have already executed.

Do not confuse valid boundary data with arbitrary schema-violating garbage. If testing invalid-data handling, classify it separately and define expected responses such as controlled rejection, quarantine, or routing to an error queue.

### 5.4. Concurrent Data

To test race conditions, prepare multiple actors acting on the same entity or resource. For example, two customers ordering the last item, two workers receiving the same message, or a cancellation running concurrently with payment confirmation.

Record the expected event ordering, correlation IDs, and valid outcomes. Never assume completion order matches request submission order. Invariants must hold across every execution schedule permitted by the system—for instance, only one order reserves the last unit of inventory or only one payment side effect is recorded.

## 6. Using Independent Oracles to Verify Invariants

A test cannot verify correctness by reading data solely from the pipeline under test. If both write and read paths share corrupted data, self-reconciliation can still appear correct.

Prepare an independent **oracle** or reference source, such as:

- A list of transaction IDs and expected outcomes stored outside the database under test.
- Immutable fixture files with checksums or manifests.
- Event logs from the load generator with timestamps and correlation IDs.
- Total quantities, total amounts, or checksums computed from input data before the run.
- Expected state-machine outcomes for each event sequence.

For example, before running 10,000 order-creation transactions, the load generator stores request IDs, idempotency keys, quantities, unit prices, expected totals, and submission times. Afterward, query the database, payment records, outbox, and consumer results; reconcile against the manifest to spot lost, duplicated, or mis-transitioned requests.

The oracle must be sufficiently independent of the component under test. Do not store the sole expected list inside the database being tested for failover or restore. If the reference source could also be affected, state the limitation and keep a separate copy whose integrity can be verified.

## 7. Preparing Data for Retries and Idempotency

In distributed systems, clients can time out even when the server completed the operation. Client retries can create duplicate side effects if APIs do not handle idempotency properly.

For operations with side effects, prepare test data with:

- Unique idempotency keys per business action or logical request.
- Request bodies and hashes to detect key reuse with different payloads.
- External transaction codes or payment references.
- Pre- and post-operation states.
- Counts of submissions, retries, and observed results.

Cases to test:

1. Send the same key and same payload multiple times; the system returns the same logical result and creates only one side effect.
2. Send the same key with a different payload; the system rejects or handles it per API contract without silently creating a new transaction.
3. Timeout after the server has committed; client retries without creating duplicate orders or payments.
4. Consumer redelivers a message after processing; business outcome is not applied a second time.
5. Failover occurs before idempotency state is replicated; examine potential duplication behavior and system protections.

Do not claim "exactly once" based solely on the broker or client sending once. In many distributed systems, messages can be redelivered; designs typically must handle at-least-once delivery combined with idempotency, deduplication, or appropriate transactions to achieve the desired business effect.

## 8. Preparing Data for Cross-Service Transactions

A workflow may update multiple services without a spanning ACID transaction. In such cases, intermediate states are normal and must be managed via sagas, outbox/inbox, retries, or compensating actions.

Example order-placement flow:

```mermaid
flowchart TD
    A[Receive create-order request] --> B[Reserve inventory]
    B --> C[Create order PENDING_PAYMENT]
    C --> D[Emit OrderCreated event]
    D --> E[Request payment]
    E --> F{Payment succeeded?}
    F -->|Yes| G[Order PAID]
    F -->|No| H[Release inventory or await handling]
    G --> I[Continue fulfillment processing]
```

For each step, define where data is written, which messages are created, which correlation keys link records, and what compensating actions run if later steps fail. Fixtures should include states at each transition point:

| Fault Point | Data That May Exist | What to Verify |
|---|---|---|
| After reserving inventory, before creating order | Reservation exists, order does not | Does reservation time out or get released on schedule? |
| After writing order, before publishing event | Order exists, consumers unaware | Does outbox retain the event for republishing? |
| After payment provider processes, before receiving response | Payment may have succeeded while order remains pending | Does retry use the same reference/idempotency key? |
| After consumer processes, before acking message | Side effect may be complete while message is unacked | Does redelivery create duplicate side effects? |
| After failover, before replica catches up | Some records/events may be absent on the new node | Do RPO, transaction markers, and reconciliation detect missing items? |

The goal is not to force every service into instantaneous synchronous state. The goal is to define the required eventual consistent state, the acceptable convergence window, and compensation rules when workflows cannot complete.

## 9. Defining Time-Bound Invariants and Consistency Levels

Some invariants must hold immediately when an API returns success; others may hold only after consumers finish processing. Distinguish clearly:

- **Immediate invariants:** must hold at transaction commit or API acknowledgement—e.g., one idempotency key never creates two orders.
- **Eventual invariants:** must hold after asynchronous tasks finish—e.g., a paid order will have a ledger entry and notification message processed.
- **Acceptable transient conditions:** bounded intermediate states—e.g., an order remaining `PENDING_PAYMENT` while awaiting provider response.
- **Convergence time limits:** maximum duration for related replicas or services to reach required consistent state.

If assertions run solely right after the request, an eventually consistent system may be flagged falsely. Conversely, waiting indefinitely for convergence can mask lost messages or stuck consumers. Set clear deadlines, observe intermediate states, and verify final outcomes within the time limit.

For example: after an API returns `202 Accepted`, the system is allowed up to 30 seconds to update reports, but the payment ledger must be durably written before returning `PAID`. The test suite needs two assertions at different check times with corresponding deadlines.

## 10. Creating Reproducible Datasets and Safe Cleanup

To compare runs, data must be recreatable or restorable to an initial state. A good fixture set should have a manifest recording:

- Schema version and data version.
- Random seed and ID generation rules.
- Record counts by type and state.
- Key, tenant, payload, time, and hot/cold data distributions.
- Expected relationships and invariants.
- Checksums or hashes of key input files.
- How to load, snapshot, reset, and clean up data.

Use dedicated namespaces, tenants, or ID prefixes per run to avoid colliding with other data. In parallel runs, each worker needs isolated data regions or safe partitioning. Never truncate entire shared tables just to clean up one run.

For failover or restore tests, retain the manifest and oracle outside the system under recovery. If resetting data after each run, verify the reset does not alter configs, indexes, sequences, permissions, or cache state in ways that skew results.

## 11. Sensitive Data and Fixture Quality

Test data should avoid containing personal data, payment details, tokens, passwords, encryption keys, or operational secrets. Prefer synthetic data or anonymized/pseudonymized data complying with organizational policy.

When generating synthetic data, preserve characteristics critical to system behavior:

- Field size and length distributions.
- Foreign-key relationships and counts of related records.
- Ratios of states, new/old records, and edge cases.
- Skew by tenant, customer, or hot keys.
- Timestamps, event order, and intervals between operations.
- Rates of duplicates, nulls, or missing fields if valid in the business domain.

Do not use random fake data without checking invariants. For example, generating orders whose totals do not match line items causes assertions to fail even when the system behaves correctly. Building fixtures via validated factories or verified seed pipelines prevents broken data from the start.

## 12. Data Preparation Workflow for a Test

1. **Select business flow and test question:** define features, dependencies, fault types, and SLIs/SLOs to evaluate.
2. **Describe state machine:** list states, transitions, preconditions, events, and compensating actions.
3. **Define invariants:** specify uniqueness, referential integrity, calculation, state, messaging, and cross-service consistency rules.
4. **Select states to generate:** steady-state, in-transition, valid error, concurrent, and boundary data.
5. **Create independent oracle:** store IDs, markers, expected outcomes, checksums, and event histories outside components under test.
6. **Load and validate fixtures:** verify schema, relationships, counts, states, and invariants before running.
7. **Run workload and inject faults:** execute retries, timeouts, process crashes, dependency faults, or failovers per scenario.
8. **Post-test reconciliation:** check data, messages, transactions, states, and convergence deadlines.
9. **Save evidence and clean up:** preserve manifest, results, logs/metrics/traces, and clean the exact namespace.

Overall flow:

```mermaid
flowchart TD
    A[Select flow and test question] --> B[Describe state machine]
    B --> C[Define business invariants]
    C --> D[Create fixtures by state]
    D --> E[Save independent oracle and manifest]
    E --> F[Validate data before test]
    F --> G[Run workload and fault injection]
    G --> H[Reconcile invariants and data after fault]
    H --> I[Save evidence and safely clean data]
```

## 13. Practical Example: Testing Orders and Payments

Suppose an order placement flow includes an order service, inventory service, payment service, and message broker. The team must check what happens when timeouts or failovers occur between steps.

### 13.1. Preparing Fixtures

Create these data groups:

- Unconfirmed `DRAFT` orders.
- `PENDING_PAYMENT` orders with reserved inventory.
- Orders with payment requests awaiting response.
- `PAID` orders with payment references and ledger entries.
- Orders with outbox events not yet published.
- Messages received by consumers but not yet acked.
- Canceled orders with released reservations.
- Two concurrent requests competing for the last inventory unit.

Each order has an order ID, customer ID, idempotency key, payment reference, correlation ID, and expected state. The oracle stores quantities, unit prices, totals, pre/post inventory counts, and expected states.

### 13.2. Defining Invariants

1. One idempotency key creates at most one order.
2. Order total equals sum of line items and adjustments per pricing rules.
3. One payment reference links to at most one valid payment side effect.
4. `PAID` orders have confirmed payment records.
5. Inventory is non-negative and reservations are released if orders are canceled per policy.
6. Redelivered messages do not create extra ledger entries or deduct inventory again.
7. After the convergence deadline, order, payment, inventory, and ledger states match cross-service rules.

### 13.3. Injecting Faults at Boundaries

| Fault Point | How to Test | Post-Test Assertion |
|---|---|---|
| After reserving inventory | Stop order service before writing order | Reservation is released or recovery creates the exact order; no indefinite stock hold |
| After writing order, before publishing event | Stop publisher process | Outbox retains event and republishes; no lost notifications |
| After payment provider processes | Drop response before order service receives result | Retry does not create duplicate payment; reconciliation determines provider outcome |
| After consumer writes result, before ack | Stop consumer | Redelivery does not create a second side effect |
| During database failover | Maintain write requests with markers | Committed transactions survive per guarantees; no split-brain or duplicate writes |

### 13.4. Reconciliation and Conclusion

After each run, use the independent manifest to reconcile orders, payments, inventory, outbox, broker results, and ledger. Check counts, totals, states, referential relationships, duplicate keys, and unprocessed messages. Wait until the defined convergence deadline, but do not ignore backlogged messages or transactions past deadline.

If an API returned success yet an order marker is lost after failover, the test fails the durability invariant. If a message was redelivered yet the ledger recorded it only once, idempotency protected side effects in that scenario. If orders and payments eventually match yet took 4 minutes to converge against a 30-second requirement, the test still fails the consistency deadline even though no data was ultimately lost.

## 14. Common Mistakes

- **Creating only completed-state data:** misses transaction and message boundaries where many reliability bugs occur.
- **Setting statuses directly without creating related records:** fixtures look valid while violating invariants from the outset.
- **Checking only HTTP status codes:** a success response does not prove data is accurate, durable, or non-duplicated.
- **Reconciling against the system under test itself:** corrupted data can validate itself if the oracle is not independent.
- **Assuming retries are always safe:** operations with side effects require proper idempotency or deduplication.
- **Demanding immediate consistency everywhere:** can misclassify eventually consistent systems; convergence deadlines must be defined.
- **Waiting indefinitely for convergence:** can hide stuck consumers or lost messages; check timeouts must exist.
- **Skipping in-flight data:** fails to test timeouts, failovers, and mid-step recovery.
- **Using production data uncontrolled:** can leak sensitive data into test environments or violate access scopes.
- **Not saving manifests and seeds:** makes reproducing bugs or identifying tested data difficult.
- **Overly broad data cleanup:** can delete data from other runs or corrupt shared environments.

## 15. Completion Criteria and Reporting

A reusable reliability test dataset requires:

1. State machine and list of valid states for business entities.
2. Transition rules, preconditions, events, and compensating actions.
3. List of invariants with clear scopes, formulas, or verification rules.
4. Fixtures covering required steady-state, in-transition, edge-case, and concurrent data.
5. Manifest, seed, ID/correlation markers, and independent oracle.
6. Pre-test validation results: schema, relationships, counts, states, and invariants.
7. Workload, retry, timeout, fault injection, or failover scenarios executed.
8. Post-test reconciliation results, convergence deadlines, lost/duplicate data, and remaining limitations.
9. How evidence is stored, sensitive data protected, and the environment safely cleaned.

In reports, state which invariants were tested, where evidence was gathered, when checks ran, and the outcomes. If an invariant was checked only after system convergence, state the deadline. If the oracle is not independent or fixtures did not cover a key state, document the limitation rather than concluding the entire workflow is reliable.

Preparing data with explicit states and clear invariants turns business requirements into repeatable checks. Combining state machines, fault-boundary fixtures, idempotency, independent oracles, and post-recovery reconciliation helps teams uncover issues invisible to simple availability or status-code checks: lost transactions, duplicate side effects, invalid states, and cross-service data inconsistencies.
