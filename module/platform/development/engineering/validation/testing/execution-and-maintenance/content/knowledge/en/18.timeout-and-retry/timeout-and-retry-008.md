# Preventing Retries from Creating Duplicate Data or Masking Regressions

Retries help systems recover from transient faults, yet every re-execution can generate extra side effects. An order creation request may have been processed by the server despite a client timeout; a message may be fully processed by a consumer while its ACK drops; a test may write data before failing on a final assertion. Resending actions without controlling identifiers and state risks creating duplicate orders, payments, emails, or database records.

Test-runner retries pose another hazard: the first run uncovers a regression, while a later run passes by chance because state changed. If the pipeline displays only the final passing result, the original bug gets hidden. Therefore, manage **application retries**, **message redeliveries**, and **test-tool reruns** separately; each layer needs explicit limits, identifiers, evidence, and decision rules.

## 1. Why Can Retries Create Duplicate Data?

A timeout only tells the caller it did not receive a result within the allotted time. It does not prove the server never received or processed the request.

A common scenario:

1. Client sends a request to create an order.
2. Server writes the order and commits the transaction.
3. Response drops on the network or arrives past the deadline.
4. Client hits a timeout and does not know whether the operation succeeded.
5. Client resends the request.
6. Server creates a second order because it treats the request as brand new.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Order API
    participant DB as Database
    C->>S: POST /orders
    S->>DB: INSERT order
    DB-->>S: COMMIT
    S--xC: Response lost
    Note over C: Client timeout, outcome unknown
    C->>S: Retry POST /orders
    S->>DB: INSERT order again
    DB-->>S: COMMIT
    S-->>C: Returns second order
```

The bug is not merely that the client retried. The flaw is that the server cannot recognize two requests as belonging to the same business intent. Retries must be paired with idempotency or deduplication so one intent produces the intended business effect only once.

### 1.1. Side Effects Prone to Duplication

| Operation | Potential duplicate side effect |
|---|---|
| Order creation | Multiple orders for one checkout |
| Payment | Charging or creating payment intents multiple times |
| Funds transfer | Recording multiple debit/credit entries |
| Account registration | Creating duplicate users or sending multiple verification emails |
| Notification sending | Sending duplicate emails, SMS, or push notifications |
| Export/job creation | Spawning multiple jobs and output files |
| Resource provisioning | Creating duplicate subscriptions, reservations, or licenses |
| Message processing | Deducting/adding inventory or recording state multiple times |

Not all duplicate records are bugs. A user can deliberately place two identical orders. Systems must distinguish **two separate business intents** from **multiple deliveries of the same intent due to retry**.

## 2. Distinguishing Timeout, Retry, Polling, and Rerun

These terms often appear together but carry distinct meanings:

| Concept | Behavior | Example |
|---|---|---|
| Timeout | Stop waiting after a time limit; server outcome may remain unknown | Client waits 3 seconds for API then times out |
| Application retry | Application resends an operation after a transient error | HTTP client resends request |
| Polling | Querying the status of the same job | `GET /jobs/{jobId}` every 500 ms |
| Message redelivery | Broker re-delivers an unacknowledged or failed message | Consumer receives message again with same message ID |
| Test rerun | Runner re-executes a failed test | CI re-runs a test method |
| Job retry | CI restarts an entire job | Pipeline re-runs integration test stage |

With async APIs, if `POST /exports` returns `202 Accepted` with a `jobId`, the client should poll `GET /exports/{jobId}`. Polling reuses the received job ID without creating a new job. If the creation response itself timed out, the client must query by idempotency key or operation ID before re-sending the creation request.

## 3. Idempotency: One Intent, One Business Outcome

An idempotent operation can be executed multiple times while producing a final business state equivalent to executing it once. For instance, setting an order status to `CANCELLED` can be idempotent if repeated calls add no extra side effects. Conversely, `create order` is typically non-idempotent if each call generates a fresh ID.

To protect side-effecting operations, APIs can support an **idempotency key**. The client creates a key for one business intent and sends that exact key on every retry of that intent. The server stores the key alongside its processed outcome so repeated requests receive the prior result instead of repeating side effects.

Example:

```http
POST /orders
Idempotency-Key: checkout-7f2b9e
Content-Type: application/json

{
  "cartId": "CART-1042",
  "customerId": "CUS-0081"
}
```

If the client times out and resends the request, it must keep the same `Idempotency-Key`. The server can return the order ID created on the initial run. If the client generates a fresh key per retry, the server treats each call as a new intent and idempotency breaks down.

### 3.1. Rules for Creating and Using Keys

- Create the key once per business intent before the first request.
- Every retry of that intent uses the same key.
- Two independent intents must use distinct keys even with identical payloads.
- Scope keys properly, usually by tenant, account, or operation type.
- Keys must be sufficiently unique within retention windows and contain no secrets.
- The server must define behavior when the same key arrives with a different payload.
- Retention duration must exceed the window during which clients or brokers can validly retry.

Do not mechanically use a payload hash as the sole key. Two valid checkouts may share identical payloads yet represent separate intents. Conversely, the same operation might serialize fields in different orders while keeping identical meaning. Keys should identify intent; request fingerprints detect reusing a key with an altered payload.

### 3.2. Same Key, Different Payload

If the first request sends key `checkout-7f2b9e` with cart A, and a subsequent request reuses that key with cart B, the server must not silently return A's result as if B had been processed. The server should compare request fingerprints and return an explicit conflict error per API contract.

This catches client bugs such as global key reuse or attaching keys to the wrong operation. Never overwrite old outcomes with new payloads, as doing so corrupts audits and causes unexpected side effects.

## 4. Implementing Server-Side Idempotency

Sending an idempotency header from the client is insufficient alone. The server must store key states and outcomes in a race-safe way, even when two requests with the same key arrive almost simultaneously.

### 4.1. Storing Keys with Unique Constraints

Minimal PostgreSQL schema example:

```sql
CREATE TABLE idempotency_record (
    tenant_id UUID NOT NULL,
    idempotency_key VARCHAR(128) NOT NULL,
    request_hash CHAR(64) NOT NULL,
    status VARCHAR(20) NOT NULL,
    resource_id UUID,
    response_code INTEGER,
    response_body JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    expires_at TIMESTAMPTZ,
    PRIMARY KEY (tenant_id, idempotency_key)
);
```

The primary key guarantees one tenant cannot create two records for the same key. In practice, add states and handling rules for `IN_PROGRESS`, `COMPLETED`, retryable errors, retention expiry, and cleanup. Never let cleanup purge keys while clients can still validly retry.

### 4.2. Binding Idempotency Records to Business Transactions

For side effects inside the same database, claiming the key, creating the resource, and saving the outcome should be protected by a transaction. The goal is avoiding states where the key shows completed yet no order exists, or an order exists without a record to recognize retries.

General flow:

1. Receive key and compute request fingerprint.
2. Attempt to insert a record for the key within tenant scope.
3. If the key already exists, read the existing record.
4. If the fingerprint differs, return conflict.
5. If already completed, return the stored status/body/resource ID.
6. If the current request claimed the key, apply business mutations inside the transaction.
7. Save the outcome and commit alongside the business changes.

Under concurrent requests, the unique constraint serves as the final barrier. The winning request claims and processes; the other reads the committed state or waits per policy. Handle unique violations and isolation levels appropriate to the database engine.

### 4.3. Side Effects Outside the Database

You cannot wrap a local database and an external payment or email service inside a single ACID transaction unless both systems support a shared coordination protocol. Writing an idempotency record then calling a provider can still fail between the two steps.

A common pattern uses a transactional outbox:

- Within one transaction, write the business mutation and an outbox event.
- A worker reads the event and sends it to the provider using a stable operation ID.
- The provider or consumer supports idempotency/deduplication by that ID.
- The worker marks the event sent once the outcome is confirmed.
- If the worker crashes and resends, the receiver recognizes the same operation and avoids repeating side effects.

An outbox prevents losing events between database commit and message publish. It does not guarantee end-to-end exactly-once across every system by itself; receivers must still handle duplicates safely.

## 5. Retry Policies Without Amplifying Side Effects

Retries must be bounded and applied only to likely transient errors. Policies usually define:

- `maxAttempts`: total calls including the initial attempt.
- Retryable errors: eligible exceptions or status codes.
- Backoff: progressively increasing waits.
- Jitter: randomness preventing synchronized client retries.
- Deadline: overall time cap for the operation.
- Retry budget: limit on total retry volume over a window or per request.

For example, with exponential backoff:

```text
d_n = min(d_max, d_0 * 2^(n-1))
```

Full jitter can be added:

```text
d_n = U(0, min(d_max, d_0 * 2^(n-1)))
```

Never retry infinitely. If client, service mesh, SDK, and message consumer each maintain independent retry policies, actual call counts multiply. Clarify which layer owns retries and enforce overall deadlines/budgets to prevent retry storms.

### 5.1. Classifying Errors Before Retrying

| Error | Common handling |
|---|---|
| Connection reset or transient network error | Retryable if operation is safe or idempotent |
| HTTP 408 | Verify server outcome; retry per contract |
| HTTP 429 | Honor `Retry-After`, quotas, and deadlines |
| HTTP 502/503/504 | Retryable if dependency is expected to recover |
| HTTP 400/401/403/422 | Usually do not retry; fix request, auth, or permissions |
| Unique constraint / business conflict | Investigate data or business rules |
| Failing assertion in test | Never automatically retry to force a pass |
| Database deadlock / serialization conflict | Can retry whole transaction if designed for replay |

A timeout after sending a request leaves an undetermined outcome. If the action is non-idempotent, look up operation status by key or ID before resending. Never assume a timeout implies rollback.

## 6. Designing Tests That Prove No Duplicate Data Is Created

Tests must simulate the case where the server succeeds yet the response drops. Simulating only `503` before side effects occur fails to test safety after an ambiguous timeout.

### 6.1. Core Test Scenario

1. Prepare a clean database and fixtures.
2. Generate a stable operation ID and idempotency key.
3. Send the first request.
4. Let the server commit side effects, then drop the response or induce a client timeout.
5. Resend the request with the same key and payload.
6. Verify the second response references the same resource/outcome.
7. Query the database to confirm only one resource and one set of business side effects exist.
8. Inspect audit/event logs confirming multiple request receipts yet only one business execution.

### 6.2. Required Assertions

Do not assert only the HTTP status code. Depending on the domain, verify:

- The exact same order/payment/job ID is returned on repeat calls.
- Primary record count equals one.
- No duplicate ledger entries or inventory decrements exist.
- Only one outbox event exists for the operation, or replays share the same event ID.
- Request fingerprint remains unchanged.
- Same key with different payload is rejected.
- Distinct keys create new operations when representing independent intents.

Example order verification query:

```sql
SELECT COUNT(*) AS order_count
FROM orders
WHERE tenant_id = :tenant_id
  AND idempotency_key = :idempotency_key;
```

Expect `order_count = 1`. If idempotency keys live in a separate table, join on `resource_id` or query the corresponding record table. Never count solely by payload, because two legitimate orders may look identical.

### 6.3. Testing Concurrent Requests with the Same Key

Send two or more concurrent requests sharing the same key and payload. Verify only one executes the business mutation; others receive the same outcome or an in-progress status per API contract.

Use barriers/latches in tests to synchronize dispatch timing. Never use `Thread.sleep()` hoping two requests collide. After all requests finish, verify unique constraints, resource counts, and side-effect counts.

Also test identical keys with differing payloads. One request must be rejected cleanly; original data must never be overwritten.

## 7. Retries in Asynchronous Messaging Systems

Message brokers typically provide at-least-once delivery. A consumer can receive the same message again if processing succeeds yet its ACK gets lost. This is normal in distributed systems; consumers must handle redelivery safely.

### 7.1. Consumer-Side Deduplication

Consumers can store message IDs or business operation IDs in an inbox/deduplication table with a unique constraint. Marking processed and updating business data should share the same database transaction whenever possible.

General flow:

1. Consumer receives message with a stable `messageId`.
2. Inside a transaction, try inserting `messageId` into the inbox table.
3. If the key already exists, the message was processed; skip side effects.
4. If insertion succeeds, apply business updates.
5. Commit transaction, then ACK the message.

If the ACK drops after commit, the broker redelivers the same message ID. The consumer spots the inbox record and ACKs again without repeating side effects.

### 7.2. Retry Queues and Dead-Letter Queues

Transient errors can be retried with delays and capped attempts. Unrecoverable messages should move to a dead-letter queue (DLQ) for investigation. Never let poison messages loop infinitely.

| Processing outcome | Action |
|---|---|
| Success | Commit and ACK |
| Transient error, budget left | Retry with backoff or move to retry queue |
| Invalid payload | Reject/DLQ per contract |
| Attempts exhausted | DLQ, alert, and store reason |
| Dependency overloaded | Reduce concurrency, back off, and guard retry budget |

When replaying messages from a DLQ, preserve the original message ID or attach a replay ID linked to it per procedure. Never erase original traces or let the same business operation process as a brand-new intent.

## 8. How Test-Runner Retries Can Mask Regressions

Re-running failed tests in the test runner helps expose flakiness, yet it can hide real regressions if final status counts as passing without inspecting attempt 1.

Example:

1. Test creates a record and calls an update API.
2. A regression causes the API to return a wrong response on attempt 1.
3. Test fails after mutating data.
4. Runner re-executes the same test method.
5. Fixtures are not reset, or the test reuses leftover state.
6. The second run takes a different branch and passes.
7. Pipeline shows only a final passing state.

Passing on retry does not prove the regression disappeared. It reveals test instability or state coupling between attempts. The first failure remains evidence requiring investigation.

### 8.1. Distinguishing Application Retries from Test Reruns

| Layer | What repeats | Goal | Evidence to retain |
|---|---|---|---|
| Application retry | Request/transaction/job | Recover from transient faults | Operation ID, idempotency key, retry count |
| Broker redelivery | Message | Ensure delivery when ACK is uncertain | Message ID, delivery count, consumer logs |
| Test-code polling/retry | Operation or check inside test | Wait for async state or test bounded flows | Test execution, poll count, deadline |
| Test-runner rerun | Test method/class/suite | Re-observe unstable failures | Attempt number, per-run status, reports |
| CI job retry | Entire job | Recover from runner/infra glitches per policy | Job attempt, artifacts per job |

Do not use a single `retry_count` metric across all layers. When a test fails, distinguish whether the application resent a request or the test runner re-ran the whole test.

### 8.2. Fail-Then-Pass Must Be Preserved

A test failing on attempt 1 and passing later is commonly called `flaky` or `pass-after-retry` per team convention. Retain:

- Status and exception of attempt 1.
- Results of all subsequent attempts.
- Reason the runner triggered a rerun.
- Test Run ID, Execution ID, and Attempt ID.
- Build, browser/runtime, worker, fixture revision, and environment.
- Logs, traces, screenshots, and before/after data for each attempt.

Never overwrite the first report with the last report. Never delete failed assertions from artifacts. If tooling supports `flaky`, `unstable`, or `passed after retry` statuses, keep those statuses intact in aggregate reports.

### 8.3. Quality Gate Rules

For release-gate tests, agree upfront how fail-then-pass is treated. Options include:

- Treat initial failures as build failures until triaged and approved.
- Flag flaky separately, open an owned ticket, and disallow treating it as a clean pass.
- Permit temporary retries with an expiry date while keeping flaky metrics and alerts visible.
- Keep strict gates on tests protecting payments, authorization, migrations, or data integrity, because an initial failure may indicate a real regression.

Rules depend on risk appetite and CI tooling. What matters is not letting retries silently alter the meaning of a quality gate.

## 9. Safe Data and Fixtures Across Multiple Test Attempts

Runners may re-execute an entire test method including setup and teardown. Each attempt therefore needs clear resource and data boundaries.

### 9.1. Distinguishing Identifiers

| Identifier | Scope | On rerun |
|---|---|---|
| Test Run ID | One suite/pipeline run | Kept if rerunning inside the same run, or created fresh per CI |
| Test Execution ID | One logical test case invocation | Usually kept to link attempts |
| Test Attempt ID | One concrete execution | Created fresh per rerun |
| Operation ID | One business intent | Kept when testing retry of the same operation |
| Idempotency key | Prevents duplicate side effects of an operation | Kept identical across application retries |
| Fixture namespace | Data/resources owned by the test | Separated per attempt if reruns need a clean environment |

Never use `Test Attempt ID` as an idempotency key if the goal is testing application retries. Application retries must reuse the exact same key for the same operation. Conversely, when a runner reruns a test from scratch for independence, the new attempt usually requires a fresh fixture namespace or complete reset.

### 9.2. Choosing a Strategy for New Attempts

| Rerun goal | Recommended data/identifiers |
|---|---|
| Verify server safely handles repeating the same operation | Keep Operation ID and idempotency key; resend identical payload |
| Re-run an independent test from a clean slate | Create a new namespace/fixture or restore snapshot |
| Investigate failures tied to prior attempt data | Preserve old attempt data and logs; clone for replay |
| Read-only test over immutable data | May reuse fixtures once confirmed unchanged |
| Cleanup incomplete | Check ownership and state before deleting or rerunning |

Each attempt should know which resources it created. Tag fixture metadata with `test_run_id`, `test_execution_id`, and `attempt_id`. Cleanup deletes only verified owned resources; avoid deleting by broad shared prefixes that could touch another worker's data.

## 10. Designing Tests to Catch Regressions Instead of Hiding Bugs

Test assertions must remain independent of side effects from previous attempts. If a test mutates system state and then fails an assertion, setup for the next run must restore state or allocate isolated data.

Key practices:

- Every test starts from a known state.
- Fixtures are generated by factories with unique IDs per run/execution/attempt.
- Cleanup executes in `finally` or teardown and is safely retryable.
- Tests never depend on execution order or results of other tests.
- Assertions check final business state, not just HTTP status codes.
- On timeout, query operation status before re-issuing creation commands.
- Save attempt 1 data and responses for analysis.

### 10.1. Never Arbitrarily Retry Business Assertions

If a test expects total amount 100 and gets 120, immediately repeating the assertion will not make the system right. When data updates asynchronously, poll a state governed by an explicit eventual-consistency contract with a deadline and terminal conditions.

Valid polling example: waiting for a job to move from `RUNNING` to `SUCCEEDED` or `FAILED`. Upon seeing `FAILED`, the test must stop and report a business error rather than polling until timeout hoping the result flips.

### 10.2. Do Not Use Test Reruns to Test Application Retries

To test application retries, invoke the operation once at the test level and instruct the dependency to return transient errors before succeeding. Then verify call counts, preserved keys, and that only one side effect was recorded.

Runner reruns operate at another layer. If a test fails due to a retry-policy bug, re-running the whole test may alter mock states, databases, or sandbox providers and make the bug vanish. Keep runner retries at 0 for sensitive tests when strict diagnostics are needed; if reruns are enabled, save all attempts.

## 11. Example Idempotency Test for Order Creation

Suppose an order-creation API supports idempotency keys. The test simulates the server committing an order while the client misses the first response.

### 11.1. Scenario

1. Generate key `checkout-test-1042` and a fixed payload.
2. Send the first request to the test server.
3. Server creates an order and saves the outcome under the key.
4. Test proxy drops the response after server commit.
5. Client receives a timeout.
6. Client resends the exact same request and key.
7. Server returns the stored outcome.
8. Test verifies the same order ID and only one order record.

### 11.2. Illustrative Assertions

```java
@Test
void retryAfterLostResponseDoesNotCreateSecondOrder() {
    String key = "checkout-test-1042";
    CreateOrderRequest request = validOrderRequest();

    OrderResponse retryResponse = client.createOrderAfterSimulatedLostResponse(
        request, key
    );

    assertNotNull(retryResponse.orderId());
    assertEquals(1, repository.countByIdempotencyKey(key));
    assertEquals(1, ledger.countEntriesForOrder(retryResponse.orderId()));
}
```

`createOrderAfterSimulatedLostResponse` is an illustrative test helper: the server processes and commits, yet the proxy drops the first response back to the client; the helper then retries with the same request and key. The repository and ledger are queried directly within an isolated test environment. In real tests, the helper may catch the first timeout and resend; tests must retain operation IDs/keys for lookup.

Additional test cases to include:

- Sending the same key with a different payload, verifying conflict.
- Sending a different key for a new intent, verifying a new order is created.
- Sending two concurrent requests with the same key, verifying only one order.
- Stopping the server between claiming the key and committing to verify transaction/recovery.
- Testing idempotency records and cleanup after retention expiry.

## 12. Example Testing That Consumers Do Not Double-Process Messages

A consumer receiving `InventoryReserved` may update inventory or order status. The test simulates the consumer committing business changes while its ACK is lost, followed by broker redelivery.

Scenario to verify:

1. A message with a stable ID is published to the broker.
2. Consumer writes an inbox record and updates business state inside one transaction.
3. Test blocks the ACK after commit.
4. Broker redelivers the same message ID.
5. Consumer recognizes the processed message and skips side effects.
6. Inventory or ledger changes only once.

If the consumer writes an inbox record and ACKs before committing business changes, a crash can lose processing. If it commits business changes without writing the inbox record in the same transaction, redelivery can duplicate side effects. Transaction order and boundaries must be tested via failure injection.

## 13. Managing Retries in Maven, Gradle, and CI

Some build tools/plugins can automatically re-run failed tests. For instance, Maven Surefire offers `rerunFailingTestsCount` on supported versions/providers. Gradle typically relies on a retry plugin or CI mechanisms for reruns. Exact semantics, reporting, and build status depend on the tool and version.

Maven example:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <version>PINNED_SUREFIRE_VERSION</version>
    <configuration>
        <rerunFailingTestsCount>1</rerunFailingTestsCount>
    </configuration>
</plugin>
```

This is an illustrative snippet. Before enabling in a pipeline, inspect the XML/text reports of your exact Surefire provider to confirm initial failures and reruns are reported separately. Never assume one retry setting behaves identically across all JUnit providers or versions.

In Gradle, if using a retry plugin, document plugin ID/version, attempt counts, retry conditions, and how results aggregate. Do not confuse `maxRetries` with `maxAttempts`: some tools count extra runs, while others count total attempts.

### 13.1. CI Policy for Flaky Tests

- Keep retry counts at 0 for tests needing strict results or active regression investigation.
- If enabling temporary reruns, surface `flaky`/`pass-after-retry` status in reports.
- File a ticket with an owner, suspected cause, failure count, and review date.
- Track fail-then-pass rates by test and environment.
- Never remove tests from release gates without an explicit scope decision and evidence.
- Never allow a flaky test to linger indefinitely just because reruns turn the pipeline green.

Quarantine can keep the main suite providing signal while investigating, but quarantined tests must still run in a dedicated pipeline or schedule with a remediation deadline.

## 14. Observing Retries and Detecting Duplicates

Logs and metrics must separate request counts, application attempts, and test attempts.

Relevant fields where appropriate:

- `test_run_id`, `test_execution_id`, `test_attempt_id`.
- `operation_id`, `idempotency_key`, or message ID.
- `application_attempt`, `delivery_count`, `runner_attempt`.
- `retry_reason`, `backoff_ms`, `deadline_remaining_ms`.
- `request_fingerprint`, resource ID, and operation status.
- Browser/runtime/build/worker and fixture revision.

Useful metrics:

| Metric | Meaning |
|---|---|
| Application retry rate | Share of operations retried at the application layer |
| Retry success rate | Share of operations succeeding after retry |
| Duplicate suppression count | Repeated requests/messages recognized without creating side effects |
| Idempotency conflict count | Occurrences of same key with different payloads |
| Duplicate resource count | Duplicate resources sharing an operation key |
| Message redelivery count | Broker redelivery counts |
| Test rerun rate | Share of test executions with runner reruns |
| Fail-then-pass rate | Share of tests failing first and passing after retry |
| First-attempt failure rate | Share of tests failing on attempt 1 |

Never put raw idempotency keys or sensitive payloads into metric labels due to high cardinality and data leakage risks. Use sanitized IDs or hashes per policy for traces/logs, and keep detailed records inside access-controlled artifacts.

## 15. Classifying and Handling Post-Retry Outcomes

| Outcome | Interpretation | Action |
|---|---|---|
| First request timed out, retry returns same resource ID | Idempotency likely working properly | Verify side-effect counts and audit records |
| Retry creates a new resource ID | Duplicate risk | Inspect key, server records, and transactions |
| Same key with different payload accepted | Unsafe key reuse | Check request fingerprint and conflict policy |
| Two concurrent requests create two resources | Server race condition | Check unique constraints and atomic claims |
| Consumer redelivery doubles side effects | Non-atomic deduplication | Check inbox and transaction boundaries |
| Test fails then passes after runner rerun | Flaky or contaminated test state | Retain attempt 1 and analyze fixtures/timing |
| Test passes yet duplicate data exists | Assertions miss side effects | Add database/ledger/event assertions |
| CI job retry loses attempt 1 artifacts | Incomplete evidence | Isolate artifacts per job/test attempt |

## 16. Investigation Workflow When Suspecting Duplicates or Masked Regressions

1. **Identify retry layer.** Application, broker, test code, test runner, or CI job?
2. **Gather identifiers.** Test Run ID, Test Execution ID, Attempt ID, Operation ID, idempotency key, and message ID.
3. **Reconstruct timeline.** Record requests, commits, timeouts, retries, responses, ACKs, and reruns.
4. **Inspect server state.** Query resources, idempotency records, inbox/outbox tables, and ledgers.
5. **Compare payloads.** Verify identical keys share identical request fingerprints.
6. **Check transactions.** Confirm key claim and side effects commit atomically.
7. **Compare test attempts.** Inspect fixtures, workers, data, logs, and before/after states.
8. **Check quality gate.** Verify whether the pipeline preserves initial failures or shows only final outcomes.
9. **Classify root cause.** Application duplicate, redelivery, test data leakage, flaky test, or CI retry.
10. **Fix and verify.** Run failure injection, concurrent duplicates, replay tests, and regression suites.

Never delete duplicate records before capturing necessary evidence. In test environments, save snapshots or query outputs for analysis. In production, handle duplicates via business and audit procedures rather than deleting records that may represent legitimate transactions.

## 17. Common Mistakes and How to Avoid Them

| Mistake | Consequence | Prevention |
|---|---|---|
| Treating timeout as server not processing | Resending creates duplicate side effects | Query operation or use idempotency keys |
| Creating a fresh key per application retry | Server treats each retry as a new intent | Keep key stable across the same operation |
| Storing keys only on the client | Server still executes duplicate side effects | Persist keys/outcomes server-side with unique constraints |
| Skipping payload checks when key exists | Same key serves a different request | Store request fingerprint and return conflict |
| Non-atomic key claim and side effect | Record and resource states diverge | Transactions or clear state machines/recovery |
| Relying solely on idempotency headers for exactly-once | Misses broker/provider duplicates | Design deduplication at every boundary |
| Consumer ACKs before committing | Message lost on crash | Commit business/inbox state before ACK |
| Unbounded multi-layer retries | Surging traffic and hard-to-track side effects | Retry budgets, deadlines, and backoff |
| Test runner reruns reusing old fixtures | Later attempts pass due to leftover state | Dedicated namespaces or fixture resets |
| Displaying only the final attempt result | Masks regressions and flaky tests | Store full attempt history |
| Retrying failing assertions | Delays defect discovery | Poll only eventual states with deadlines |
| Cleaning up by shared prefix | Deletes another worker's/run's data | Explicit ownership and namespaces |

## 18. Safe Implementation Workflow

1. **Define business intent.** Determine what forms one operation and when two requests represent the same operation.
2. **Choose stable identifiers.** Generate operation IDs/idempotency keys before the first send.
3. **Design server deduplication.** Persist key, request fingerprint, status, and outcome with unique constraints.
4. **Protect side effects.** Use transactions, outbox/inbox, or provider idempotency as appropriate.
5. **Configure retry policy.** Retry only transient errors; cap attempts, deadlines, backoff, jitter, and retry budgets.
6. **Test ambiguous timeouts.** Drop responses after commit and resend with the same key.
7. **Test concurrency/redelivery.** Dispatch concurrent requests or redeliver the same message ID.
8. **Isolate test attempts.** Separate fixture namespaces, store attempt IDs, and clean up by ownership.
9. **Preserve evidence.** Keep reports, request/operation IDs, data, and states per attempt.
10. **Enforce quality gates.** Define rules for fail-then-pass, quarantine, owners, and remediation deadlines.

## 19. Checklist for Preventing Duplicates and Masked Regressions

**Application retries and idempotency**

- [ ] Identified side-effecting operations and resend risks.
- [ ] Timeouts treated as undetermined until operation lookup.
- [ ] Idempotency key generated once per intent and kept identical across retries.
- [ ] Keys persisted server-side with proper scope and unique constraints.
- [ ] Server compares request fingerprints when keys repeat.
- [ ] Key claim and side effects use clear transactions/recovery.
- [ ] External side effects use outbox/inbox or provider idempotency.
- [ ] Retry policy enforces max attempts, deadlines, backoff, jitter, and budgets.

**Messaging and async processing**

- [ ] Consumers deduplicate by message/operation ID.
- [ ] Inbox records and business updates commit atomically when possible.
- [ ] ACKs fire only after processing state commits.
- [ ] Retry queues and DLQs have bounds, owners, and replay procedures.
- [ ] Polling reuses job IDs without resending job-creation commands.

**Test runner and regressions**

- [ ] Application retries are tested independently from runner reruns.
- [ ] Tests simulate lost responses after server commit.
- [ ] Assertions check resource counts, ledgers/events, and side effects.
- [ ] Tests cover same-key/different-payload and concurrent same-key requests.
- [ ] Every test attempt has a distinct ID and fixture namespace.
- [ ] Initial attempt and all reruns are retained.
- [ ] Fail-then-pass is classified, tracked, and never reported as a clean pass.
- [ ] Sensitive tests enforce strict gates; retry workarounds have owners and expiry dates.

**Evidence and operations**

- [ ] Logs link Test Run, Execution, Attempt, and Operation.
- [ ] Metrics separate application retries, redeliveries, and test reruns.
- [ ] Artifacts retain needed responses, traces, database states, and reports.
- [ ] Cleanup deletes only resources owned by the attempt.
- [ ] Duplicate triage procedures exist before deleting data.

Retries are safe only when the system knows which action is repeating and can recognize already-executed outcomes. Idempotency protects application-layer side effects; deduplication shields consumers from redelivery; test attempt isolation and complete reporting protect testing quality. Preserving initial failures, verifying final data, and separating retry layers let teams recover from transient faults without duplicating data or masking regressions.
