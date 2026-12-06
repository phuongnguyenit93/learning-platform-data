# Ensuring Repeat Processing Causes No Unintended Side Effects (Idempotency)

In distributed systems, a request can arrive multiple times even though the user only performed one action. A client may time out after the server already wrote data; a gateway may retry when no response arrives; a message broker may redeliver a message after a consumer processed it before acknowledging; a worker may restart partway through a workflow. If each receipt triggers a fresh side effect, users can be charged multiple times, duplicate orders can be created, or identical notifications sent repeatedly.

**Idempotency** is the property allowing an operation to be executed repeatedly without altering business outcomes beyond the effect of the first valid execution. It is a cornerstone of fault tolerance: the system can retry, replay, or reprocess work across network and process failures while still protecting data integrity.

Within **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, teams evaluate operational readiness across ownership, SLIs/SLOs, capacity, alerting, runbooks, and incident response. This lesson explains how to design idempotency for APIs, transactions, and message consumers; how to store keys and processing state; how to coordinate with transactions, outboxes/inboxes, and external services; and how to validate repeat behavior with tests and evidence for Operational Readiness Review (ORR).

## 1. What Problem Does Idempotency Solve?

Consider placing an order. A user clicks "Place Order," and the client sends a request to the API. The database commits the order, yet the response drops in transit. Unsure whether the operation succeeded, the client resends the request. If the server creates a new order for each request, one purchase intent produces two orders.

A similar situation occurs with payments: the payment provider receives the request and charges the card, but the connection times out before the result comes back. If a worker resends the request as a new transaction, the customer could be billed twice.

Idempotency handles uncertainties such as:

- Client retries after timeouts or dropped connections.
- Automatic retries by API gateways, service meshes, or SDKs.
- Users double-clicking buttons or opening multiple tabs.
- Message brokers redelivering messages after unacknowledged consumer processing.
- Workers restarting after executing side effects but before recording completion.
- Scheduled jobs re-running because the scheduler cannot tell whether the previous run finished.
- Recovery processes or event replays executing again.

The goal is ensuring repeated attempts representing a single business intent do not generate multiple outcomes or unintended side effects.

### Business-Level Definition

An idempotent operation can be called multiple times with the same operation identifier while producing an observable business result equivalent to a single valid execution.

Examples:

- Resubmitting "create order with idempotency key K" creates only one order.
- A consumer receiving the same event ID updates business state only once.
- Resending a payment request with the same idempotency key to a provider does not create a second charge.
- Issuing a command to set a resource state to `SUSPENDED` multiple times does not trigger extra state-transition side effects.

Idempotency does not mean every line of code executes strictly once. Requests, messages, or code paths may run multiple times; the system ensures business side effects apply only once per intent.

## 2. Distinguishing Idempotency, Retries, and Exactly-Once

These three concepts appear together but solve distinct problems:

- **Retry:** re-sending an operation when the outcome is unknown or errors may be transient.
- **Idempotency:** ensuring re-executing the same operation creates no extra business side effects.
- **Exactly-once effect:** the target that a business side effect is recorded once within a defined boundary. In distributed systems, this is typically achieved via deduplication, transactions, and coordination protocols; never assume networks or message brokers automatically guarantee end-to-end once-only execution.

Many messaging systems provide **at-least-once** delivery: messages can be redelivered if the broker does not receive an acknowledgement. This minimizes message loss while requiring consumers to handle duplicates safely.

Some systems choose **at-most-once delivery**, where messages may be dropped rather than redelivered past a point. This does not automatically ensure business correctness; it merely trades duplicates for potential loss.

Never claim "exactly once" for an entire business process solely because a broker advertises exactly-once within a narrow scope. Explicitly define guarantee boundaries: within a database transaction, within one topic/partition, between producer and broker, or across an external payment provider.

### Inherently Idempotent Operations vs. Operations Needing Extra Protection

| Operation | Typical Behavior | Points to Examine |
|---|---|---|
| Setting a resource to a target state | Potentially idempotent if writing only final state | Audit events, notifications, or timestamps might still repeat |
| Reading data | Usually creates no business side effects | May still trigger billing, audit logs, or rate limits |
| Creating an order | Usually non-idempotent if each request generates a new ID | Requires a key tied to the order intent |
| Charging payment | Unsafe if retries create fresh transactions | Requires provider idempotency key or reconciliation |
| Sending email/SMS | May send duplicates on retry | Requires deduplication or accepting at-least-once semantics |
| Adding points/incrementing balance | Non-idempotent if addition runs repeatedly | Requires a ledger transaction or unique operation ID |
| Event consumer processing | Can rerun on redelivery | Requires inbox/deduplication atomic with business updates |

An HTTP method defined as idempotent in protocol semantics does not guarantee every implementation avoids extra side effects. Calling `PUT` multiple times might leave the resource state identical yet still emit multiple emails if the handler sends notifications unconditionally.

## 3. Identifying Business Intent and Creating Idempotency Keys

An idempotency key uniquely identifies one business intent. The client generates the key when starting the operation and reuses that exact key across every retry of the same operation.

### Key Generation Rules

- Keys must have enough randomness or uniqueness to avoid collisions across independent intents.
- A new intent must use a new key, even if the payload matches a prior intent.
- Retries of the same intent must reuse the exact original key.
- Keys should be scoped by tenant, user, or appropriate business context.
- Avoid predictable values like sequential order numbers if keys could be guessed or collide.
- Never embed sensitive data directly inside the key.

Clients typically generate a UUID or strong random token. Servers must never assume identical payloads mean identical intents: a user may legitimately place two identical orders back-to-back.

### Key Scope

Keys need explicit scoping. A proper identifier typically combines:

- Tenant or authenticated principal.
- Operation name or business endpoint.
- Client-supplied idempotency key.

For example, the string `K1` used by two different tenants must never make them share stored outcomes or lock states. Likewise, a key used for order creation must not collide with one used for refunds.

### Binding Keys to Request Fingerprints

The server should store a fingerprint of the normalized request content alongside the idempotency key. When the same key arrives again:

- If the payload matches the original payload, return the stored result or in-progress status.
- If the payload differs, reject the request because the client is reusing a key for a different intent.

Fingerprints can be computed from normalized meaningful business fields. Hashing raw JSON verbatim is not always ideal because field ordering, formatting, or irrelevant metadata may vary. Explicitly define which fields alter transaction semantics.

Do not store raw payloads containing sensitive data unnecessarily. If hashing, choose proper normalization and algorithms; hashing does not replace access control or protection of source data.

## 4. Storing Idempotency State Atomically

A key works only if the server records its claim atomically and stops two concurrent requests from executing side effects simultaneously. Checking "does it exist?" and then inserting without a unique constraint is unsafe: two requests can both read "not found" and both execute.

### Idempotency Record

A record may include:

| Field | Purpose |
|---|---|
| `scope/tenant` | Ownership scope for the key |
| `operation` | Business operation type |
| `key` | Idempotency key |
| `request fingerprint` | Verifies identical intent, detects misuse |
| `status` | `IN_PROGRESS`, `SUCCEEDED`, `FAILED_FINAL`, or defined status |
| `resource/result reference` | Created resource or outcome reference |
| `response metadata` | Data needed to reconstruct an equivalent response |
| `created_at/updated_at` | Timing and recovery tracking |
| `expires_at` | Timestamp when record may be purged per retention policy |
| `owner/version` | Supports investigation and schema evolution |

The tuple `(scope, operation, key)` must be protected by a unique constraint or equivalent atomic mechanism in a datastore with suitable consistency.

### Basic Processing Flow

1. Authenticate caller and verify permissions.
2. Validate idempotency key format and bounds.
3. Compute fingerprint from normalized business fields.
4. Attempt to insert an `IN_PROGRESS` record via a unique-constrained write.
5. If insertion succeeds, the current request owns execution.
6. If the key already exists, read its status and fingerprint.
7. If the fingerprint differs, return a key-reuse mismatch error.
8. If already succeeded, return the saved result.
9. If still in progress, return an appropriate status or wait per policy.
10. Persist the outcome and side effects within an appropriate transaction boundary.

### Illustrative Key Storage Table

Illustrative SQL schema; adjust data types, indexes, and transactions to your database:

~~~sql
CREATE TABLE idempotency_records (
    scope_id          VARCHAR(128) NOT NULL,
    operation_name    VARCHAR(128) NOT NULL,
    idempotency_key   VARCHAR(200) NOT NULL,
    request_hash      VARCHAR(128) NOT NULL,
    status            VARCHAR(32) NOT NULL,
    resource_id       VARCHAR(128),
    response_code     INTEGER,
    response_body     TEXT,
    created_at        TIMESTAMP NOT NULL,
    updated_at        TIMESTAMP NOT NULL,
    expires_at        TIMESTAMP,
    PRIMARY KEY (scope_id, operation_name, idempotency_key)
);
~~~

Storing the entire response body is not mandatory. You can store only the resource ID and reconstruct an equivalent response from business state. If storing responses, evaluate sensitive data, storage size, retention, and access controls.

### Handling the IN_PROGRESS State

While the first request is still executing, duplicate requests may arrive. Define clear behavior:

- Return `202 Accepted` with an operation reference for later polling.
- Return `409 Conflict` or a domain "operation in progress" error with retry guidance.
- Wait for a bounded time and return the result if processing finishes.

Never let a duplicate request execute side effects in parallel. Also avoid waiting indefinitely or returning a generic error that drives rapid client retries.

## 5. Handling Concurrent Requests and Mid-Flight Crashes

Idempotency must hold when identical-key requests arrive simultaneously and when a process crashes at any point.

### Avoiding Race Conditions

A reliable method uses a unique constraint so only one request can claim the key record. Competing requests hit the conflict and read the existing record.

Never rely solely on in-memory locks inside a single instance, because retries can land on a different instance or another region's replica. Distributed locks also require leases, timeouts, and fencing; a unique constraint in durable storage is usually a simpler, more verifiable foundation for key ownership.

### Recovering Abandoned IN_PROGRESS Records

A process can crash after inserting `IN_PROGRESS` but before finishing. Without recovery logic, later retries can remain blocked permanently.

Specify:

- Maximum time an operation may stay in progress.
- How stale records are detected.
- Whether heartbeats or leases are used.
- Who is allowed to take over the operation.
- How to determine whether side effects already occurred.
- How to reconcile before re-running.

Never simply delete expired `IN_PROGRESS` records and let requests rerun from scratch. Side effects may already have succeeded right before the process died updating the status; re-running would duplicate them.

Safe recovery queries business state or the target system before deciding how to proceed. If outcomes cannot be determined, transition to a reconciliation-required state or handle manually per runbook.

## 6. Combining Idempotency with Transactions

When side effects reside inside the same database, the idempotency record, business data updates, and result state can all share one transaction. If the transaction rolls back, both business state and completion record roll back together; if it commits, both commit atomically.

~~~mermaid
flowchart TD
    A[Receive request and key] --> B[Begin transaction]
    B --> C[Insert idempotency record with unique key]
    C --> D{Claimed key?}
    D -- No --> E[Read existing status]
    E --> F[Return result or in-progress status]
    D -- Yes --> G[Perform business updates]
    G --> H[Save resource/result and status SUCCEEDED]
    H --> I[Commit transaction]
    I --> J[Return result]
~~~

When side effects and the idempotency record share one transaction, the database guarantees atomicity inside that boundary. However, you cannot open a database transaction and assume an external HTTP call automatically participates in that transaction.

### When Side Effects Span External Systems

Examples include payments, emails, or partner APIs. A failure sequence might look like:

1. Server calls the provider.
2. Provider executes the transaction successfully.
3. Connection times out before the server receives the response.
4. Server does not know whether the transaction happened.

An external transaction cannot be undone by rolling back a local database transaction. Approaches include:

- Passing a stable idempotency key to the provider if supported.
- Saving a provider operation ID and querying status before retrying.
- Running reconciliation jobs to resolve uncertain transactions.
- Using sagas or compensating actions when workflows span multiple non-atomic systems.
- Persisting side effects in an outbox for durable post-commit execution.

Never claim end-to-end exactly-once semantics based solely on local transactions. State exact idempotency boundaries and reconciliation points.

## 7. Transactional Outbox and Consumer Inbox/Deduplication

### Transactional Outbox

When a business change must emit an event, write both the business update and an outbox row inside the same transaction. A separate publisher reads the outbox and sends messages to the broker. If the publisher sends successfully but crashes before marking the row published, the message may be sent again; consumers still require idempotency.

~~~mermaid
flowchart TD
    A[API receives command] --> B[Database transaction]
    B --> C[Business update]
    B --> D[Insert outbox event]
    C --> E[Commit same transaction]
    D --> E
    E --> F[Outbox publisher]
    F --> G[Message broker]
    G --> H[Consumer]
~~~

### Consumer Inbox or Deduplication Table

Consumers can use a stable event ID or message ID to detect already-processed messages. Recording the ID and updating business state in the same transaction prevents updating data without recording deduplication, or vice versa.

Reference sequence:

1. Receive message with a stable event ID.
2. Begin transaction.
3. Insert event ID into the inbox table with a unique constraint.
4. If the ID already exists, skip applying side effects; commit/no-op and ack.
5. If the ID is new, update business data.
6. Persist processing outcome within the same transaction.
7. Commit first, then ack the message.

If a consumer acks before committing, the message can be lost from the queue before data is persisted. If it commits first and crashes before acking, the broker redelivers; the inbox catches the duplicate and skips side effects.

### Example Inbox Table

~~~sql
CREATE TABLE processed_events (
    consumer_name  VARCHAR(128) NOT NULL,
    event_id       VARCHAR(200) NOT NULL,
    processed_at   TIMESTAMP NOT NULL,
    result_ref     VARCHAR(128),
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Scoping should include the consumer or handler type because one valid event may need to be processed once by several independent consumers. Never use a single global deduplication table that lets one consumer block another.

## 8. Designing API Idempotency

For APIs that create or mutate resources, clients pass an idempotency key in a contract-defined header or field. The API must specify key lifetime, scope, behavior on payload mismatch, and responses while in progress.

### What the API Contract Must Define

- Header/field name and key format.
- Who generates the key and when a new key is required.
- Scope across tenant, principal, endpoint, or operation.
- How the server handles an existing key.
- Behavior when payload differs from the original fingerprint.
- Responses for `IN_PROGRESS`, `SUCCEEDED`, and failure states.
- Key retention window and retry limits.
- How clients poll operation status for async processing.
- Error codes and retry/backoff guidance.

### Example Request

~~~http
POST /v1/orders
Authorization: Bearer <access-token>
Idempotency-Key: 8c6f...random-value
Content-Type: application/json

{
  "cart_id": "cart-4821",
  "shipping_address_id": "addr-91"
}
~~~

Clients must preserve the `Idempotency-Key` when retrying the same order intent. If the user edits the cart or starts a new order, the client must generate a fresh key.

### Repeated Responses

Once the initial request finishes, the server can return the same resource ID and business outcome. Depending on the contract, it may replay the original status code or return a response representing the stored outcome; what matters is consistency without creating extra resources.

While in progress, the API should return an operation reference or clear status. When the same key arrives with a different payload, return an explicit error rather than silently returning the earlier payload's result.

### Protecting Keys and Stored Results

An idempotency key is not a credential and never replaces authentication or authorization. Every retry must still authenticate the caller and check resource access permissions. Never let another user guess a key and read someone else's cached response.

Cached responses must respect current permissions. If access has been revoked, the server must not return sensitive data merely because the caller holds an old key.

## 9. Designing Idempotency for Payments and Financial Side Effects

Payments require extra care because timeouts leave outcomes undetermined. A provider may have already captured funds while the internal system never saw the response.

### Safe Reference Workflow

1. Generate a stable payment operation ID tied to the payment intent.
2. Persist the operation in the database in `PENDING` state.
3. Call the provider with the corresponding idempotency key if supported.
4. On confirmed success, update state and store the provider transaction ID.
5. On timeout or unclear outcome, keep state as `UNKNOWN`/`RECONCILIATION_REQUIRED`.
6. Query the provider by operation/reference ID before deciding to retry.
7. Issue a new request only after confirming the prior attempt created no transaction and policy permits.
8. Periodically reconcile transactions stuck in unknown states.

Never flip `UNKNOWN` to `FAILED` purely on timeout. A timeout means no response arrived in time—not that the provider skipped the charge.

### Compensation Is Not Rollback

In sagas, a completed step may be offset by another business action—such as issuing a refund if an order cannot be fulfilled. Compensating actions also require their own idempotency. Never treat compensation as erasing transaction history; preserve ledgers and audit trails.

## 10. Retention, TTL, and Record Cleanup

Idempotency records must persist long enough to cover retry and redelivery windows. Deleting keys too early causes a late retry to look like a fresh intent and trigger a second side effect.

When setting TTLs, account for:

- Client and SDK retry windows.
- Gateway, proxy, and service mesh timeouts/retries.
- Broker message retention and redelivery windows.
- Incident replay or recovery windows.
- Scheduled job cadences and detection lags.
- External transaction reconciliation cycles.
- Audit, financial, and data-retention requirements.

TTLs must not be shorter than the window during which the same intent can legitimately be resent. For financial or irreversible operations, retain operation IDs longer or rely on durable business ledgers instead of short-lived caches alone.

### Safe Cleanup

- Delete records only after retention expires and final state is certain.
- Never delete `IN_PROGRESS` records solely on TTL expiration without reconciliation.
- Optionally retain minimal tombstones/key fingerprints longer than full response bodies to block late key reuse.
- Plan indexes, partitioning, and storage costs at high volume.
- Monitor expiration rates, duplicate hits, and conflicts.
- Handle clocks and timezones consistently.

## 11. Observing and Alerting on Idempotency

Idempotency can fail silently if keys are dropped mid-chain, records expire early, or consumers miswrite inbox entries. Monitor both duplicate behavior and business outcomes.

### Useful Metrics

- Requests carrying idempotency keys and rate of missing keys on mandatory operations.
- Duplicate request count and duplicate suppression rate.
- Key reuse with mismatched payload fingerprints.
- Count and maximum age of `IN_PROGRESS` records.
- Rates of completed, terminally failed, and reconciliation-needed operations.
- Consumer duplicate event count.
- Outbox backlog, publish retries, and event age.
- Inbox insert conflicts and processing failures.
- Payment operations stuck in `UNKNOWN`/`RECONCILIATION_REQUIRED`.
- Duplicate business side effects caught during reconciliation.

### Logs and Traces

Logs should capture operation ID, a protected idempotency key reference, event ID, consumer name, status, and correlation ID. Avoid logging raw secrets, payment details, or sensitive payloads.

Traces should link the initial request, retries, outbox events, consumers, and provider calls under the same operation/correlation reference so responders can tell legitimate duplicate retries apart from new intents.

### Actionable Alerts

- `IN_PROGRESS` records exceeding normal processing duration.
- Unusual spikes in duplicate requests.
- Rising key/payload mismatch rates.
- Sustained inbox conflicts or outbox backlogs.
- Unknown payment operations breaching reconciliation SLAs.
- Detected duplicate side effects or balance/order inconsistencies.
- Records purged before the designed retry window.

Every alert needs an owner, severity, threshold, runbook, and closing criteria.

## 12. Testing Idempotency and Failure Windows

Do not test only by sending the same request twice sequentially. Test failures across every window between executing side effects and recording completion.

### Scenarios to Test

- Sending the same key and payload sequentially multiple times.
- Sending the same key concurrently across multiple clients/instances.
- Sending the same key with a different payload.
- Client timeout after server commit before response delivery.
- Server crash right after creating `IN_PROGRESS`.
- Server crash after side effect before updating final status.
- Database transaction rollback.
- Consumer crash after business update before ack.
- Consumer crash before commit.
- Outbox publisher sends message successfully but dies before marking published.
- Provider timeout after executing side effect.
- Replaying events after long delays or near record TTL expiration.
- Rotations or migrations altering idempotency schemas/tables.

### Acceptance Criteria

- One business intent creates exactly one resource or ledger entry as defined.
- Duplicate requests return an equivalent outcome or clear in-progress status.
- Key reuse with a different payload is rejected.
- Concurrent requests never create duplicate side effects.
- Failures/restarts never leave operations wedged indefinitely.
- Recovery never re-runs side effects when prior outcomes are uncertain.
- Consumer redeliveries do not reapply business mutations.
- TTLs and cleanup prevent duplicates throughout the valid retry window.
- Logs/traces support investigation without leaking sensitive data.

### Example Test Matrix

| Scenario | Expected Outcome |
|---|---|
| Same key, same payload, first attempt succeeds | Creates one order |
| Same key, same payload, resent | Returns same order reference, creates no new order |
| Same key, different payload | Returns key-reuse error |
| Concurrent requests with same key | Only one request claims execution |
| Timeout after commit | Retry returns the committed result |
| Consumer receives same event ID again | Does not reapply side effects |
| Provider timeout, unknown outcome | Moves to reconciliation; does not blindly send a new transaction |
| Stale in-progress record | Recovery verifies side effect state before proceeding |

Tests against payment providers or external services must use sandboxes/test tenants or be coordinated and approved. Never create real financial transactions or unexpected live load for testing.

## 13. Runbook for Detected Duplicate Processing

Runbooks must help on-call protect data and avoid making incidents worse.

1. Identify affected feature, tenant, operation ID, idempotency key reference, and timeframe.
2. Check how many resources/ledger entries/events were created for the same intent.
3. Inspect idempotency record status, fingerprint, event inbox, and outbox.
4. Determine whether side effects occurred in the local database or an external provider.
5. For payments, query the provider by reference before retrying or refunding.
6. Pause consumers or retry paths if duplicates are actively occurring, per approved authority and procedures.
7. Reconcile business state and determine which record is authoritative.
8. Execute idempotent compensating actions if needed and approved.
9. Restore consumers/APIs incrementally while watching SLIs/SLOs.
10. Document root cause, failure window, affected records, and preventive actions.

Never delete deduplication records or replay entire queues blindly. Before replaying, check event IDs, business state, and consumer repeat safety.

## 14. Example: Retry-Safe Ordering and Payment

Suppose a customer submits an order with key `K-ORDER-01`. The API creates the order in `PENDING` state, writes an outbox event, and commits. The response is lost, so the client retries with the same key.

The API finds the completed order-creation idempotency record and returns the same order ID. The outbox publisher might publish the event more than once if it crashes after publishing; the payment worker receives the event, inserts the event ID into its inbox, and creates a payment operation with a stable key. If the worker restarts after the provider captures payment but before recording the result, the next execution queries the provider using the same operation key or transaction reference before issuing a new charge.

End-to-end flow:

~~~mermaid
sequenceDiagram
    actor User as User
    participant API as Order API
    participant DB as Database
    participant Outbox as Outbox Publisher
    participant Broker as Message Broker
    participant Worker as Payment Worker
    participant Provider as Payment Provider

    User->>API: POST order + key K
    API->>DB: Insert idempotency + order + outbox
    DB-->>API: Commit
    API-->>User: Order PENDING
    Note over User,API: Response lost; client retries with same key
    User->>API: POST order + key K
    API->>DB: Lookup idempotency K
    DB-->>API: Order already created
    API-->>User: Return same Order ID
    Outbox->>Broker: Publish event
    Broker->>Worker: Deliver event E
    Worker->>DB: Insert inbox E
    Worker->>Provider: Charge with payment key P
    Provider-->>Worker: Outcome or timeout
    Note over Worker,Provider: On timeout, reconcile by key P before retry
    Worker->>DB: Save outcome and status
    Worker-->>Broker: Ack after commit
~~~

This example spans multiple idempotency boundaries: the API protects order creation, the outbox guarantees post-commit event publishing, the inbox shields consumers from redelivery, and the provider key protects payment side effects. Each boundary maintains its own state, retention, and recovery flow.

## 15. Evidence Required in Operational Readiness Review

ORR must confirm retries and redeliveries are deliberately engineered rather than left as ad-hoc hazards for operations to clean up during outages.

| Evidence | What to Verify |
|---|---|
| API contract | Key generation rules, scope, payload mismatch, responses, and retries |
| Idempotency storage | Unique constraints, states, transactions, and retention |
| Consumer design | Event IDs, inbox/deduplication, and commit/ack ordering |
| Outbox design | Atomic business/event writes; retry-safe publisher |
| Provider integration | Provider idempotency support, operation references, and reconciliation |
| Failure tests | Concurrent duplicates, timeouts, crashes, redeliveries, and replays |
| Monitoring/alerts | Duplicate rates, stale `IN_PROGRESS`, backlogs, and unknown outcomes |
| Runbooks | Investigation, stopping retries, reconciliation, compensation, and recovery |
| Ownership | Owners for API, data, consumers, providers, and compensation approvers |
| Retention policy | TTL covers retry/replay windows and safe cleanup |

### ORR Questions

- Have operations with side effects defined business intents and idempotency keys?
- Are keys scoped by tenant/operation and bound to a request fingerprint?
- Do unique constraints or atomic claims prevent concurrency races?
- Does `IN_PROGRESS` have timeouts, leases, or verified recovery?
- Are internal side effects committed in the same transaction as idempotency records?
- Do external side effects use provider keys, operation references, or reconciliation?
- Do outbox/inbox patterns protect event publishing and redeliveries?
- Are messages acked only after processing outcomes commit per design?
- Do TTLs cover retry, redelivery, replay, and recovery windows?
- Have critical failure windows been tested on a production-like build?
- Do metrics, alerts, and runbooks help on-call spot unknown operations or duplicate side effects?

If no test evidence covers the failure window between side effect execution and acknowledgement, the flow should not be considered fully protected against duplicate processing.

## 16. Pre-Handover Checklist

Before confirming idempotency operational readiness:

- [ ] Operations with side effects and duplicate-processing risks are inventoried.
- [ ] Clients preserve keys on retries of the same intent and generate new keys for new intents.
- [ ] Keys are scoped by tenant/operation and contain no sensitive data.
- [ ] Fingerprints detect key reuse with differing payloads.
- [ ] Unique constraints/atomic claims prevent concurrent duplicate execution.
- [ ] `IN_PROGRESS` timeouts and recovery workflows are verified.
- [ ] Internal side effects and idempotency state commit atomically where appropriate.
- [ ] External providers support keys/references or have reconciliation procedures.
- [ ] Outbox/inbox safely handle repeated publishes and redeliveries.
- [ ] Consumers commit before acking per design with durable deduplication.
- [ ] TTLs cover retry, redelivery, replay, and recovery windows.
- [ ] Tests cover timeouts, crashes, concurrency, replays, and unknown outcomes.
- [ ] Metrics/alerts detect duplicates, stale operations, and backlogs.
- [ ] Runbooks require reconciliation before retrying, replaying, or compensating.
- [ ] Owners and ORR evidence are up to date.

## Conclusion

Idempotency lets systems tolerate retries and redeliveries without causing unintended business side effects. Achieving it requires defining business intent, creating scoped keys, binding keys to fingerprints, storing state atomically, and handling concurrent requests plus mid-flight failure windows.

Within one database, transactions protect both idempotency records and business mutations. Across brokers or external providers, combine outboxes, inboxes, provider keys, reconciliation, and appropriate compensating actions. When guarantee boundaries, retention, metrics, runbooks, and test results are explicitly documented, teams can prove repeat-safe execution in Operational Readiness Review and run services reliably in production.
