# Unknown State After Timeout or Response Loss

In distributed systems, a timeout only indicates that the caller waited past its allowed deadline without receiving a result. It does not prove that the server never received the request, that the operation never ran, or that data was not written. The server may have completed the transaction while the response was lost on the network; the operation might also still be running or only partially completed. Therefore, after a timeout, the actual state of the operation may be unknown to the caller.

This is a distributed consistency problem: multiple components observe the same operation at different times, while response information may arrive late, repeat, or vanish. Within the **VALIDATION_TESTING_TYPE_RELIABILITY_TEST** module, this ties to reliability testing objectives via SLIs/SLOs, soak runs, fault injection, failover, and incident recovery. The module specification calls for building scenarios that measure dependency failures, overload, data consistency, and recovery evidence verification against RTO/RPO. Proper handling of unknown states ensures those measurements reflect actual business outcomes rather than merely whether a connection received a response.

After this lesson, learners will be able to:

- Explain why a timeout or lost response does not mean the operation failed.
- Distinguish the actual state of an operation from what the client currently knows.
- Design outcome lookup mechanisms, idempotency keys, and duplicate request handling.
- Construct fault injection scenarios for response loss, latency, network partitions, and failover.
- Evaluate consistency evidence, recoverability, and relevant SLIs/SLOs.

## 1. Timeouts Create an Unknown State

A request traverses multiple hops: client sends payload, gateway accepts, service processes, database records changes, dependent services emit events, and a response returns to the client. A client timeout only marks that waiting for a response expired. It does not reveal which hop the request stopped at.

For example, a client sends a payment creation request. The payment service records the transaction successfully, but the connection drops before the response reaches the client. The client sees a timeout while the payment has already been recorded. If the client sends a new request with a different operation identity, the system may charge a second time.

Common scenarios include:

| Failure Point | Possible Server-Side State | What the Client Observes |
| --- | --- | --- |
| Request never reached server | No operation | Timeout or connection error |
| Server received but not yet processed | Pending or queued | Timeout |
| Operation currently executing | In progress; partial changes may exist | Timeout |
| Transaction committed, response lost | Succeeded | Timeout |
| One dependent service finished, another did not | Multi-step workflow in intermediate state | Timeout or generic error |
| Response arrives after client deadline | Determined success or failure | Client may have stopped waiting |

Thus, two perspectives must be separated:

- **Business state** is what actually happened inside the system, such as whether the transaction committed.
- **Client-perceived state** is what the client currently has sufficient evidence to conclude.

When the wait time expires without conclusive evidence, the client's perceived state is **unknown**. Do not convert this state into a final failure on your own. The server may be processing or may already have succeeded.

## 2. Modeling Operation States

A reliable API should expose the lifecycle of an operation instead of returning only immediate success or failure. A simple model may include:

| Service-Side State | Meaning | Appropriate Action |
| --- | --- | --- |
| `ACCEPTED` | Service accepted and recorded the request | Return operation ID for client lookup |
| `IN_PROGRESS` | Operation is being executed | Continue waiting or poll status |
| `SUCCEEDED` | Result confirmed and durably persisted | Return stored result |
| `FAILED_RETRYABLE` | Transient failure, safe to retry per policy | Retry with the same operation identity |
| `FAILED_FINAL` | Terminal failure, operation cannot proceed | Return cause and remediation guidance |

`UNKNOWN` is typically a client-side perceived state, not necessarily a business state persisted in the database. For example, the client times out and marks the result as unknown; then it queries the service and receives `SUCCEEDED`. The client updates its understanding based on the new evidence.

State transitions require clear conditions. For example, write `SUCCEEDED` only after business changes commit along the designed transaction boundary. Write `FAILED_FINAL` only when the service confirms the operation cannot complete and no unresolved effects remain. When a workflow spans multiple services, represent per-step or orchestration states; do not declare final failure simply because one step timed out.

## 3. Looking Up Outcomes Using a Stable Operation Identity

The client needs a stable identity for each business intent. The client generates an idempotency key before the first send, stores it with the request, and reuses that exact key across all retries. Once the service accepts it, the service can return a distinct operation ID for status lookup. Both identifiers have different roles: the idempotency key identifies repeated requests; the operation ID identifies the server-side execution record. Clients should store both when available.

An API contract can work as follows:

    POST /payments
    Idempotency-Key: payment-order-8421
    Content-Type: application/json

    {
      "orderId": "order-8421",
      "amount": 125000
    }

If the service accepts for asynchronous processing, the response can indicate the request has been recorded:

    HTTP/1.1 202 Accepted
    Location: /operations/op-7f31
    Retry-After: 2

    {
      "operationId": "op-7f31",
      "status": "ACCEPTED"
    }

The client uses the operation ID to check status:

    GET /operations/op-7f31

The key point is that the service must be able to look up the outcome by that stable identity. When the client resends the same request with the same idempotency key, the service returns the recorded result or in-progress status instead of executing the business effect a second time.

A safe idempotency implementation needs these properties:

1. **Clear key scope:** keys are scoped to user or tenant, operation type, and an appropriate retention period. Never allow two different customers to accidentally share a key.
2. **Payload binding:** store a fingerprint of the request. If the same key arrives with a different payload, return a conflict error instead of reusing an unrelated outcome.
3. **Atomic recording:** recognizing the key, creating the operation record, and saving the initial outcome must be protected by a transaction or equivalent synchronization mechanism. Two concurrent requests must not both pass the duplicate check.
4. **Replayable result storage:** persist the operation ID, status, and necessary response so repeated requests receive the same meaningful outcome.
5. **Appropriate retention:** do not delete keys while clients can still retry or while results are needed for reconciliation. Retention must consider retry windows, processing durations, and business obligations.

For example, if the first payment creation succeeded but the response was lost, resending with the same key must return the created transaction. If the client generates a new key for the retry, the service may treat it as a new payment order and create a duplicate effect.

Idempotency makes retries safe within the scope controlled by the service. It does not automatically make all downstream dependencies idempotent. If the service calls an external payment gateway, pass a stable reference to that gateway when supported, or build a reconciliation mechanism before retrying.

## 4. Reading State and Consistency Guarantees

A status lookup endpoint is only useful if the data it reads has adequate reliability. In systems using read replicas, a replica may not yet have received recent writes. A client might send a request, time out, then query a lagging replica and receive `NOT_FOUND`. That result does not prove the request was never processed.

When looking up state after a timeout, clearly determine:

- **Authoritative data source:** status is read from the datastore or service owning the operation, rather than a potentially lagging replica without any lag indicator.
- **Read semantics:** whether the API guarantees read-your-writes; if reads are eventually consistent, publish expected lag bounds and how to handle provisional results.
- **Meaning of `NOT_FOUND`:** this result could mean not yet accepted, not yet replicated, or record retention expired. Treat it as "not accepted" only when the API contract and read source guarantee it.
- **Atomicity between state and effect:** success status must be tied to committing the business effect along an explicit transaction boundary.

For critical operations, the service can provide a durably stored and consistently queried operation registry. For long-running flows, the API returns an operation ID immediately upon recording the request and updates state step by step. Clients can wait within bounds, yet timing out does not erase the operation identity.

In multi-service workflows, there is not always a single distributed transaction spanning all steps. A saga can track progress and compensating actions. For example, if reservation succeeds but payment capture fails terminally, the system issues a reservation release. Compensating actions must also be idempotent, have their own state, and be retryable. Conclude the workflow is recovered only once step states and compensations are reconciled.

## 5. Safe Retries and Load Control

Retries help overcome transient errors, but uncontrolled retries can amplify incidents. When a service is overloaded, swarms of clients timing out and retrying immediately add load, inflating response times and causing more timeouts.

A retry policy should include:

- **Retry conditions:** retry only errors classified as transient or unknown outcomes that can be safely resolved with the same operation ID/idempotency key.
- **Exponential backoff:** increase wait intervals between attempts, typically with jitter so clients do not retry in lockstep.
- **Attempt limits and retry budgets:** cap retries per request or over time; once budgets exhaust, switch to status lookup or return an unknown outcome with next-step guidance.
- **Overall deadline:** total retry and lookup time must stay within acceptable business deadlines.
- **Error classification:** authentication or invalid-input errors generally should not be retried; overload errors may need backoff; timeouts on side-effecting operations require lookup before creating a new operation.

Not every operation can be safely resent. A balance increment, email send, or order creation can produce extra effects if executed twice. For non-idempotent operations, clients need lookup or reconciliation before retrying. If there is no way to determine the outcome, retain the unknown state and escalate to the appropriate handling workflow rather than guessing failure.

For asynchronous messages, producers may redeliver after missing an acknowledgement. Consumers should record processed event IDs alongside business updates inside the same transaction boundary so duplicate messages do not create duplicate effects. The transactional outbox pattern stores events alongside business transactions; publishers may send duplicates while consumers deduplicate by event ID. This achieves once-only business effects within designed constraints, even though message delivery remains at-least-once.

## 6. Testing Unknown States

Testing must inject faults at boundaries where state may have changed yet the response never reached the client. Testing only cases where the server rejects requests or returns HTTP 500 is insufficient, because the dangerous case is usually an operation that committed without the client knowing.

A testing procedure can follow these steps:

1. Select a side-effecting operation, identify the source data, dependencies, and commit boundary.
2. Record initial state, operation ID, trace ID, and relevant metrics.
3. Run a normal request to establish a baseline for outcome and latency.
4. Use fault injection to place a failure at a specific point, such as dropping the response post-commit, delaying responses past timeouts, or interrupting connections to dependencies.
5. Observe what the client receives, then query the same operation ID and inspect authoritative data.
6. Resend the request with the same idempotency key, then verify business effect counts and returned results.
7. Restore the failed dependency or node and verify pending steps resume or reconcile properly.
8. Collect evidence, compare against SLIs/SLOs, and run long enough to uncover cumulative errors or retry storms.

The table below suggests key scenarios:

| Fault Injection Scenario | What to Verify | Expected Evidence |
| --- | --- | --- |
| Request lost before reaching service | Client can determine request was not accepted per API contract | No operation record or side effect; subsequent valid send creates exactly one operation |
| Response lost after commit | Timeout does not create a second transaction | One business record; retry with same key returns prior result |
| Processing delayed past client timeout | Operation remains queryable while running | Stable Operation ID; state transitions from `IN_PROGRESS` to final outcome |
| Two requests with same key arrive concurrently | Only one business operation is created | One operation record and one effect; requests receive the same result identity |
| Same key with different payload | Result is not reused for a different request | Observable conflict error; original data unchanged |
| Lagging read replica | Stale read is not mistaken for unprocessed proof | Read source/lag indicator; authoritative lookup confirms state |
| Dependency disconnected mid-workflow | Intermediate state persisted and resumable or compensatable | Step logs, saga state, events, and compensations match |
| Failover while operation is in-flight | No committed records lost and no duplicate effects post-recovery | Operation records, transaction logs, and post-failover data reconciled |
| Overload causing widespread timeouts | Retries do not drive uncontrolled load amplification | Retry rate, queue depth, latency, error rate, and duplicate counts within thresholds |

### Invariants to Verify

A reliable test must verify business invariants, not just HTTP status codes:

- A valid idempotency key creates at most one business effect within the key scope.
- Every operation confirmed successful has corresponding durable data.
- Retrying with the same identity does not alter the original payload or create a new operation ID outside the contract.
- `FAILED_FINAL` state never hides unreconciled side effects.
- Once the system recovers, operation records, events, and business data converge per published rules.
- An operation that is `UNKNOWN` at the client remains queryable or routed to reconciliation.

## 7. Measuring SLIs/SLOs and Recovery Evidence

Measuring only server-side HTTP 2xx rates can make a system appear healthy while users frequently hit timeouts. Conversely, counting every client timeout as a final failure can misrepresent operations that succeeded afterward. Both client-side experience and verified business outcomes must be tracked.

Useful SLIs include:

| SLI | How to Observe | Meaning |
| --- | --- | --- |
| Resolved operation rate | Operations reaching a final outcome within deadline / total valid operations | Measures business completion capability |
| Unknown outcome rate | Operations still inconclusive past time threshold / total operations | Measures volume needing reconciliation |
| Duplicate operation rate | Duplicate side effects detected / total operations | Measures idempotency and deduplication effectiveness |
| Completion latency | Duration from intake to final outcome | Measures end-to-end processing speed |
| Convergence time after failure | Time for state across components to match per rules | Measures consistency recovery capability |
| Data loss or mismatch rate | Confirmed operations missing or wrong after reconciliation / total confirmed | Measures data integrity |

SLOs must state measurement windows, denominators, completion deadlines, and how valid cancellations are treated. For example, an SLO might require at least 99.9% of valid operations to reach a final state within 30 seconds while keeping duplicate operations at 0 in the test suite. Numbers are illustrative targets; operations teams must set thresholds from product requirements and baseline data.

When testing failover or incident recovery, preserve enough evidence to answer: was the operation accepted, what data committed, which steps remain incomplete, which events were replayed, and do final states match? Useful artifacts include:

- Trace ID, operation ID, and idempotency key correlating logs across client, gateway, and services.
- Timestamps for intake, processing start, commit, event emission, and completion.
- Transaction records, operation registry, outbox/inbox, and audit logs.
- Data versions, sequence numbers, offsets, or replica sync watermarks.
- Pre- and post-failover reconciliation results, including record counts and business invariants.
- Detection time, service recovery time, and time to resolve all pending operations.

RTO measures the time needed to restore the service to an acceptable operational level. RPO describes the maximum data loss permitted under recovery objectives. For this test, verify both dimensions: whether the service can resume accepting and resolving operations within the RTO target; and whether acknowledged committed operations remain intact within the RPO limit. A client timeout does not prove data was lost, nor does it prove data was saved. Only reconciling durable records and post-recovery state provides evidence.

## 8. Common Design Mistakes

- **Treating timeout as failure:** client creates a new request and causes duplicate side effects. Keep the operation ID and look up the outcome.
- **Generating a new idempotency key per retry:** service fails to recognize submissions belong to the same business intent. Generate one key per logical operation.
- **Reading state from lagging replicas without considering semantics:** temporary `NOT_FOUND` is mistaken for unprocessed. Use authoritative sources or document endpoint consistency explicitly.
- **Returning success before durable persistence:** client receives confirmation, yet failover loses state. Define commit boundaries and confirm only per that commitment.
- **Marking failed when a dependent step times out:** the workflow may have partially completed. Persist per-step states and design retries or compensating actions.
- **Unbounded, lockstep retries:** load spikes right when the system is weakest. Use backoff, jitter, deadlines, and retry budgets.
- **Deleting dedup records too early:** an old request resent after key expiry triggers a new effect. Set retention based on retry lifecycles and reconciliation obligations.

## 9. Applied Exercise

A ticketing service receives a request to reserve seats and charge payment. The service recorded the payment, yet the client timed out before receiving the response. Afterward, the client retries the request while the system has a lagging read replica.

Design a test scenario and answer:

1. Which identifiers must the client persist before the initial send to query and retry safely?
2. When a lookup returns `NOT_FOUND` from a lagging replica, which data sources or evidence must be checked before concluding the operation was never accepted?
3. When retrying with the same idempotency key, what result must the service return? What if the same key is reused with a different payload?
4. Where should faults be injected to prove the response can be lost after commit without causing a second charge?
5. After failover, which records and metrics must be reconciled to confirm operations recovered within RTO/RPO targets?

A strong solution identifies commit boundaries, authoritative state sources, duplicate side-effect prevention, and post-recovery verification evidence. When an immediate conclusion is impossible, the system must preserve the unknown state, continue lookups, or route to controlled reconciliation.

## Conclusion

Timeouts and lost responses create an information gap between the client and the system's actual state. Bridging that gap requires stable operation identities, idempotency mechanisms, status lookup endpoints with well-defined consistency semantics, bounded retries, and multi-step workflow reconciliation. Testing must actively drop responses post-commit, issue duplicate requests, introduce replica lag, and perform failover—then verify data invariants, SLIs/SLOs, and recovery evidence. That way, unknown states are managed as observable, resolvable situations rather than causes of duplicate transactions or data discrepancies.
