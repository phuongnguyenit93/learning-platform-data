# Idempotency Before Operations with Side Effects

An operation with side effects mutates state beyond the current call: creating an order, deducting money, reserving inventory, incrementing a balance, sending a notification, or publishing an event. If the client times out after the server executed the operation but before receiving the response, the client cannot know for certain whether the operation succeeded. Resending the request can trigger the side effect a second time. Idempotency solves this by identifying submissions belonging to the same business intent and ensuring they produce no extra effects beyond the defined contract.

This lesson belongs to the **Timeouts and Retries** chapter within the **VALIDATION_TESTING_TYPE_RELIABILITY_TEST** module. The module focuses on reliability testing via SLIs/SLOs, soak runs, fault injection, failover, and incident recovery; learners build scenarios testing dependency failures, overload, data consistency, and recovery evidence against RTO/RPO. This topic teaches placing idempotency ahead of side-effect boundaries, managing duplicate requests and unknown post-timeout states, and testing to prove data is not duplicated during retries or failovers.

After this lesson, learners will be able to:

- Explain why a timeout does not prove an operation with side effects failed.
- Design idempotency keys with clear scope, retention duration, and payload binding.
- Persist operation state atomically alongside business mutations within a transaction.
- Handle concurrent duplicate requests, retries, crashes, and undetermined outcomes.
- Extend idempotency across message brokers and external services using outboxes, inboxes, or reconciliation.
- Design fault injection and measure SLIs/SLOs and RTO/RPO for operations with side effects.

## 1. Why Idempotency Is Needed Before Side Effects

An operation is called idempotent when repeating the same intent changes the final state no further than executing it once logically. For instance, setting an order's status to CONFIRMED can be idempotent if repeated calls leave the order in that exact state. Conversely, a command to increment a balance by 100,000 VND is not idempotent: calling it twice adds 200,000 VND.

Common operations risking duplicate side effects:

- Deducting money or creating a payment transaction.
- Creating orders, tickets, reservations, or refund requests.
- Decrementing inventory, allocating resources, or acquiring leases.
- Sending emails, SMS, push notifications, or webhooks.
- Creating accounts, issuing certificates, or granting access tokens.
- Emitting messages that trigger workflows in other services.

### Timeouts Create Unknown Outcomes

Suppose a client submits a payment request:

1. Client sends request to the payment service.
2. Service records the transaction and commits.
3. Service constructs a success response.
4. Connection resets before the response reaches the client.
5. Client observes only a timeout.

At that moment, the transaction may have succeeded even though the client holds no proof. If the client creates a new request with a new identity, the service may charge a second time. If the client does not retry, the transaction may be complete while the user interface shows failure.

Therefore, distinguish between:

- **Business outcome:** what actually happened, such as a committed transaction.
- **Observed outcome:** what the client received before its deadline expired.
- **Undetermined outcome:** the client lacks sufficient evidence to conclude success or failure.

Idempotency lets the client resubmit the same business intent using a stable key. The service looks up that key and returns the recorded state or result instead of repeating the side effect.

## 2. Distinguishing Idempotency, Retries, and Exactly-Once

These three concepts are related but serve distinct roles:

| Concept | Role | Does Not Automatically Guarantee |
| --- | --- | --- |
| Retry | Resends upon transient error or missing response | Does not prevent duplicate side effects |
| Idempotency | Identifies submissions sharing one intent and bounds repeat effects | Does not automatically make every external service idempotent |
| Exactly-once effect | A business effect is applied once within a defined boundary | Not a general guarantee of networks or all distributed systems |

Networks can drop requests, responses, or ACKs. Producers can resend messages; consumers can finish processing before ACKs are lost; clients can time out post-commit. Consequently, systems usually must accept at-least-once delivery and build idempotency/deduplication at processing boundaries.

Describe the guarantee scope precisely—for example: "each idempotency key within a tenant and endpoint creates at most one payment transaction during the key retention window." This statement is more testable than claiming "the API runs exactly once."

## 3. Designing Idempotency Keys

An idempotency key is the stable identifier of a business intent. The client generates the key before the first transmission, persists it with the payload, and reuses it across every retry of the same operation.

Example:

    POST /payments
    Idempotency-Key: pay-order-8421
    Content-Type: application/json

    {
      "orderId": "order-8421",
      "amount": 125000,
      "currency": "VND"
    }

Upon first receipt, the service creates an operation record tied to the key. If the client times out and resends the same request with the same key, the service returns the stored result or in-progress status. If the client uses a new key, the service treats it as a new intent.

### Key Properties

1. **Stable across retries:** the same logical operation must use the same key even if the client restarts or connections change.
2. **Unique within scope:** avoid collisions across independent operations. Use UUIDs or identifiers derived from business IDs and logical attempts.
3. **Scoped ownership:** typically combines tenant/user, operation type, and endpoint so two different callers do not accidentally share a key.
4. **Contains no secrets:** never put access tokens, card numbers, or sensitive personal data into keys.
5. **Retained long enough:** retention must cover retry windows, async processing durations, and reconciliation needs.

Do not derive idempotency keys solely from timestamps, because resolution may be insufficient and two operations can coincide. Never reuse one key for two distinct business intents.

### Binding Payloads via Request Fingerprints

The service should store a fingerprint of the canonicalized payload alongside the idempotency key. When the key is resent:

- Same key, same fingerprint: return the prior operation or result.
- Same key, different fingerprint: return a conflict error; execute no side effects.
- Key does not exist: atomically create a new operation.

Fingerprints should be computed over business-significant fields after canonicalization, independent of JSON property order or irrelevant metadata. Explicitly define which fields are allowed to vary between submissions.

## 4. Storing Operation Records and Processing States

A reliable API needs queryable operation state. A simple model:

| State | Meaning | Action Upon Receiving Same Key |
| --- | --- | --- |
| ACCEPTED | Request recorded | Return operation ID and accepted status |
| IN_PROGRESS | Side effect or workflow executing | Return in-progress status; do not run concurrently again |
| SUCCEEDED | Final result durably persisted | Replay saved response |
| FAILED_RETRYABLE | Transient failure, continuable per policy | Continue same operation with same key |
| FAILED_FINAL | Terminal failure confirmed | Replay saved error result |
| UNKNOWN | Insufficient evidence to conclude | Look up or reconcile; do not create a new operation |

UNKNOWN can be a client-perceived state or a service-side coordination state. Never convert it to FAILED_FINAL solely due to a timeout. If side effects may have occurred, query via transaction ID, provider reference, or authoritative source.

Illustrative schema example:

    CREATE TABLE idempotency_record (
        scope_id          VARCHAR(120) NOT NULL,
        idempotency_key   VARCHAR(160) NOT NULL,
        request_hash      VARCHAR(128) NOT NULL,
        operation_id      VARCHAR(80) NOT NULL,
        status            VARCHAR(32) NOT NULL,
        response_code     INTEGER,
        response_body     TEXT,
        created_at        TIMESTAMP NOT NULL,
        updated_at        TIMESTAMP NOT NULL,
        PRIMARY KEY (scope_id, idempotency_key),
        UNIQUE (operation_id)
    );

This is a conceptual schema; data types, indexes, and storage policies must be adapted to the database engine. The unique key on (scope_id, idempotency_key) is a crucial guardrail preventing two concurrent requests from creating two operation records.

## 5. Recording Idempotency and Side Effects Atomically

Within a single database, the safe pattern uses a transaction to record the idempotency key, business mutation, and final result under one commit boundary.

General flow:

1. Client sends request with idempotency key.
2. Service canonicalizes payload and computes request fingerprint.
3. Service attempts to insert idempotency record with unique key.
4. If key already exists, read the record and compare fingerprints.
5. If record holds a final result, return the saved result.
6. If record is in progress, return operation ID/status or wait per contract.
7. If new request, perform business mutation and update the record inside the same transaction.
8. Commit transaction before returning success response.

Pseudocode example:

    begin transaction

    record = insert idempotency_record(
        scope_id, key, request_hash, operation_id, 'IN_PROGRESS'
    ) on conflict do nothing

    if record was not inserted:
        existing = select idempotency_record
                   where scope_id = :scope
                     and idempotency_key = :key
        if existing.request_hash != request_hash:
            rollback
            return conflict
        if existing.status is final:
            commit
            return existing.saved_response
        commit
        return existing.operation_status

    apply_business_change()
    save_final_response_and_set_status('SUCCEEDED')
    commit

    return saved_response

Pseudocode must be implemented using the database engine's transaction capabilities and syntax. When two requests with the same key arrive concurrently, unique constraints or locking must determine one owner; the other reads the outcome once the relevant transaction finishes.

### Why Transactions Are Needed

If the service writes the idempotency record and crashes before applying the business mutation, a retry sees the key already exists without knowing whether to continue or return a result. If the service applies the side effect first and crashes before saving the idempotency result, a retry can create a second side effect.

Transactions ensure both mutations in the same database commit or roll back together. However, a database transaction does not span external APIs, SMS providers, or payment gateways. Networked side effects need additional mechanisms.

## 6. Handling Concurrent Duplicate Requests

Two requests sharing an idempotency key can arrive nearly simultaneously due to client retries, proxy retries, or double-clicks. Simply checking "key does not exist" and then inserting without synchronization creates a race condition:

1. Request A checks key and sees nothing.
2. Request B also checks key and sees nothing.
3. Both execute the side effect.
4. Both save results or insert two records.

Use unique constraints, atomic inserts, proper transaction isolation, or distributed locks. Database constraints are usually a more reliable last line of defense than application-layer checks.

### Decisions When Key Already Exists

- If request fingerprint differs, return conflict.
- If status is SUCCEEDED or FAILED_FINAL, return the saved final result.
- If status is IN_PROGRESS, return operation ID and running status; can provide Retry-After or a polling endpoint.
- If status is FAILED_RETRYABLE, resume per policy under the same operation with a lease or mechanism ensuring single-worker execution at a time.
- If status is UNKNOWN, route to lookup/reconciliation before deciding to re-run the side effect.

Do not let duplicate requests wait indefinitely on locks. Deadlines, lock wait bounds, and in-progress responses must be published clearly in the API contract.

## 7. Side Effects in External Systems

A database transaction cannot atomically commit alongside an independent payment gateway or email provider without a coordination protocol supported by both sides. For example, a service might call a payment gateway successfully and crash before writing the result to its database. On retry, the local database alone cannot tell whether the gateway charged the card.

Mitigation approaches:

### Propagating Idempotency Keys to Providers

If supported by the provider, pass a stable reference for the same business intent. The provider deduplicates requests within its committed scope and retention window. Persist the provider transaction ID and response for reconciliation.

### Operation Registry and Provider Lookup

Persist the operation before calling the provider. If the response is lost, use the stable reference to query transaction status at the provider. Only retry the side-effect command if the provider confirms no transaction exists or its contract guarantees same-key retry safety.

### Sagas and Compensating Actions

For multi-service flows, persist each step and orchestration state. If one step completes while the next fails permanently, run designed compensations—such as cancelling reservations or issuing refunds. Compensations also require their own idempotency keys and retryability.

Never trigger automatic compensation while the original step's outcome is still UNKNOWN. If funds might not have been captured, issuing a refund without lookup can create an unbacked refund transaction.

## 8. Outbox and Inbox for Message Brokers

In asynchronous systems, the database and message broker usually do not share a single transaction. If a service commits data, then tries to publish an event and crashes beforehand, consumers never receive the event. If publish succeeds but the ACK is lost, the publisher may resend.

### Transactional Outbox

The service persists the business change and an outbox record within the same transaction:

    begin transaction
      update orders set status = 'CONFIRMED'
       where order_id = :order_id;

      insert into outbox(event_id, aggregate_id, event_type, payload)
      values (:event_id, :order_id, 'OrderConfirmed', :payload);
    commit

A publisher reads the outbox and emits the event. On resends, the event ID remains identical. The publisher marks it sent after receiving confirmation per policy. Duplicate deliveries can occur, so consumers still need deduplication.

### Inbox or Processed-Event Registry

The consumer records the processed event ID alongside the business mutation in the same transaction. If the event is redelivered, the consumer sees the ID already exists and skips reapplying the side effect.

| Scenario | Handling |
| --- | --- |
| Producer crashes before publish | Outbox record remains for publisher to emit later |
| Broker receives event, producer ACK lost | Producer can resend with same event ID |
| Consumer crashes before commit | Transaction rolls back; event can be reprocessed |
| Consumer commits, broker ACK lost | Event redelivered; inbox recognizes event ID already processed |
| Event replay after restore | Deduplication by event ID and business state |

Outbox/inbox does not turn the network into an exactly-once transport. They achieve idempotent business effects within designed transaction and identifier boundaries.

## 9. Key Retention and Data Lifecycle

Deleting idempotency records too early causes old resent requests to be treated as new operations. Keeping them forever grows tables unboundedly and slows queries.

Retention windows must consider:

- Client-side deadlines and retry windows.
- Asynchronous processing times and provider wait durations.
- Retry possibility after outages or failovers.
- Message retention and redelivery horizons.
- Reconciliation, dispute, and audit needs.
- Legal or business data requirements.

Old records can be archived or reduced to minimal tombstones after the response-replay window closes. Yet if old requests can still arrive, clear rules are needed to avoid unintended new side effects.

Do not purge records purely by created_at. Operations still IN_PROGRESS or UNKNOWN should not be cleaned up just for aging out. Apply processing timeouts, investigation, or reconciliation before closing their state.

## 10. Testing Idempotency and Fault Injection

Testing must inject faults right around side-effect boundaries and count actual business effects. Checking only that the API returns HTTP 200 or 500 is insufficient.

### Testing Workflow

1. Pick an operation with side effects and identify the authoritative data source.
2. Create a stable idempotency key per business intent.
3. Record initial state, operation ID, transaction ID, event ID, and side-effect counts.
4. Run normal requests to establish a baseline.
5. Resend the same request multiple times, including concurrent requests.
6. Inject errors before server receipt, during processing, post-commit, and pre-response.
7. Query operation records and target data using stable identifiers.
8. Retry with the same key; verify the response replays and side effects do not increment.
9. Retry with the same key but a different payload; verify conflict and zero new side effects.
10. Restart or fail over services at various points; verify safe resumption or lookup.
11. Replay messages or outbox events; verify consumer deduplication.
12. Reconcile data, archive evidence, and evaluate SLIs/SLOs alongside RTO/RPO.

### Fault Injection Matrix

| Scenario | Inducible Effect | What to Verify |
| --- | --- | --- |
| Request lost before service receipt | Client unsure whether request arrived | Zero side effects; retry with same key creates at most one operation |
| Response lost before commit | Client times out; operation may remain incomplete | Operation continues safely or retries under same key |
| Response lost after commit | Client receives no result despite side effect | Retry returns prior result; zero second side effects |
| Two concurrent requests, same key | Race at check-and-insert step | Unique constraint lets only one operation claim the key |
| Same key, different payload | Single key represents two different intents | Conflict returned; original data unchanged |
| Crash between operation write and side effect | State left mid-way | Transaction ensures rollback or record allows controlled resumption |
| Provider processes, response lost | External side effect may have succeeded | Query provider by reference; retry safely per contract |
| Producer crashes post-commit, pre-publish | Event not yet emitted | Outbox retains record for publisher continuation |
| Consumer commits, ACK lost | Event may be redelivered | Inbox/dedup prevents applying side effect twice |
| Failover while operation IN_PROGRESS | Old and new workers might both proceed | Lease/fencing blocks parallel execution; final state reconciled |
| Restore to older recovery point | Idempotency or business record missing | Reconcile operations, transactions, and events before replay |
| Key expires retention then old request arrives | Request risks appearing new | Retention contract and stale-request rules enforced |

A test is valid only if faults were injected and observed at the exact target points. Without proving the response was dropped after commit, that run cannot claim to have tested the highest-risk scenario.

## 11. SLIs/SLOs for Operations with Side Effects

HTTP success rate does not fully measure idempotency. Track business outcomes, duplicate effects, unknown states, and resolution times as well.

| SLI | How to Measure | Meaning |
| --- | --- | --- |
| Duplicate side-effect rate | Duplicate effects over total business intents | Measures idempotency correctness |
| Idempotency replay rate | Requests receiving saved results over total requests | Reflects retry and redelivery levels |
| Key/payload conflict rate | Count of same key with differing fingerprints | Detects client key misuse |
| Unknown operation backlog | Undetermined operations grouped by age | Measures lookup/reconciliation workload |
| Operation completion rate | Operations reaching terminal state on time / accepted operations | Measures business completion capability |
| Reconciliation time | Time from unknown until final conclusion | Measures ambiguity resolution speed |
| Provider mismatch rate | Discrepancy between local state and provider | Measures cross-system consistency |
| Retry amplification | Backend calls per logical operation | Detects retry storms |

SLOs must state key scope, measurement window, side-effect type, and denominator calculation. For instance, targets might require zero duplicate payment transactions in the test suite, most operations resolved within deadline, and all unknown states exceeding an age threshold routed to reconciliation. Specific thresholds must derive from business risk and baselines.

### Business Invariants to Verify

- One idempotency key within a defined scope creates at most one business effect.
- Same key and same payload always return the same meaningful operation/result.
- Same key with different payload never alters already-written data.
- Every confirmed successful operation has a corresponding durable record.
- Every applied event has a traceable event ID and consumer state.
- No UNKNOWN operation is silently converted into success or failure.
- Post-failover replays do not alter final outcomes outside rules.

## 12. Failover, Recovery, and RTO/RPO Evidence

After restarts or failovers, services lose in-memory idempotency caches, active workers may halt, and old requests may be resent. The source of truth must be durable storage, not local cache.

Verification procedure:

1. Record incident detection time, failover start, and when service resumes accepting requests.
2. Verify operation registry, unique keys, and business records recovered.
3. Inspect outbox/inbox, provider references, and transaction logs.
4. Classify which operations committed, are running, were not accepted, or remain unknown.
5. Restore workers and leases with fencing so two workers cannot execute one operation concurrently.
6. Retry/replay using the same idempotency keys or event IDs.
7. Reconcile side-effect counts and business invariants.
8. Monitor until unknown backlog clears or has clear owners and deadlines.

### Measuring RTO

RTO should be measured until critical business flows can accept and resolve operations within SLO limits—not merely until API health checks succeed. For async operations, include worker recovery and backlog processing times.

### Measuring RPO

RPO must verify whether operation records, transactions, and events durably acknowledged before the incident survive restore/failover. Reconcile using operation IDs, transaction IDs, event IDs, sequence numbers, or log positions; do not rely solely on timestamps or record counts.

### Evidence Dossier

| Evidence | Contents to Retain |
| --- | --- |
| Request identity | Scope, idempotency key, request fingerprint |
| Operation state | Operation ID, state, state-transition timestamps |
| Business effect | Transaction ID, record ID, side-effect counts |
| External provider | Provider reference, lookup status, and responses |
| Messaging | Event ID, outbox/inbox, offsets, and consumer state |
| Fault timeline | Injection time, commit, response loss, retry, and recovery |
| Failover | Recovery point, lease/epoch, worker owner, and cutover time |
| SLIs/SLOs | Duplicate rate, unknown backlog, completion latency, retry amplification |
| RTO/RPO | Recovery timeline and durable data reconciliation |

Never declare RPO met just because the database booted or the API returned success. Verify acknowledged committed operations and their side effects remain consistent after recovery.

## 13. Common Mistakes

- **Generating a new key on every retry:** the service treats each send as a new intent and creates duplicate side effects. Persist and reuse the logical operation's key.
- **Not validating payloads:** the same key can be reused for a different request. Store fingerprints and return conflict on content mismatch.
- **Checking keys only in application code:** two concurrent requests can both pass the check. Use unique constraints or atomic primitives.
- **Writing side effects before idempotency records:** a crash causes retries to re-execute the side effect. Define transaction boundaries or provider references.
- **Marking FAILED on timeout:** the operation may have committed. Keep UNKNOWN and query authoritative sources.
- **Deleting keys while operations are running:** old requests can re-execute. Never purge IN_PROGRESS or UNKNOWN records unresolved.
- **Assuming database transactions cover external providers:** local transactions cannot roll back external systems. Use provider idempotency, queries, or sagas.
- **Not deduplicating at consumers:** broker redelivery can apply events twice. Persist event IDs alongside business mutations in transactions.
- **Using local caches for idempotency:** restarts or failovers lose state. Persist durably with consistent lookup.
- **Ignoring multi-layer retries:** backend calls can multiply exponentially. Align retry owners, deadlines, and budgets.
- **Closing reconciliation while UNKNOWNs remain:** pushes risk onto operations. Keep owned backlogs with resolution deadlines.

## 14. Applied Exercise

A ticketing service receives a payment request. The client sends the request with an idempotency key, the service calls the payment provider, the provider captures funds, and the response is lost on connection reset. The service has not yet persisted the provider transaction ID to its database. Then the client retries while the system simultaneously fails over to another instance.

Design the handling and test plan, answering:

1. Which identifiers must be created and persisted before calling the provider?
2. How can the same idempotency key or provider reference query the captured transaction?
3. Why must the new instance not issue a charge command with a new key?
4. Which operation states are needed to represent unknown outcomes and continue after failover?
5. If the provider lacks idempotency or reference lookup, what reconciliation process is required before retrying?
6. How do you test that two concurrent requests do not create two operations and that same-key different-payload requests are rejected?
7. Which evidence proves zero duplicate charges and that RTO/RPO met targets?

A strong solution identifies the provider side-effect boundary, uses stable identifiers, preserves UNKNOWN when evidence is lacking, queries before retrying, and reconciles data post-failover. If it cannot determine whether the provider executed the transaction, the system must transition to controlled handling rather than issuing a new charge.

## Conclusion

Idempotency must be designed ahead of side-effect boundaries so repeated requests create no unintended extra effects. Clients must keep keys stable; services must bind keys to payloads, persist durable operation records, and handle concurrent requests atomically. Within databases, transactions can tie idempotency records to business mutations; with providers and message brokers, stable references, outboxes/inboxes, lookups, or compensations are needed. Tests must drop responses before and after commits, send concurrent duplicate requests, restart, and fail over—then verify data invariants, SLIs/SLOs, and RTO/RPO recovery evidence.
