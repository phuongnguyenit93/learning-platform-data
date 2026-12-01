# Testing Final State, Per-Request Outcomes, and Confirmed Transaction Counts

Concurrency testing cannot simply look at a single final value and conclude the system is correct. A test can produce the right final balance or stock count while still returning wrong responses to some requests; conversely, each request might receive a successful response while final data suffers duplicate writes or lost updates.

To evaluate a concurrent workload, you must cross-check at least three layers of results:

1. **Final state:** do data invariants still hold after all transactions finish?
2. **Per-request outcome:** was each logical request accepted, rejected, retried, or left unresolved? Was any request processed twice or left without a durable result?
3. **Confirmed transactions:** how many business operations actually committed with durable evidence? Does that count match per-request outcomes and the final state?

These three layers must be linked via `test_run_id`, `request_id`, and a business transaction identifier. Never equate HTTP send count, retry count, started SQL transaction count, SQL commit count, and confirmed business transaction count.

## 1. Distinguish the Outcomes You Need to Count

A client request can be sent multiple times. Each submission is an **attempt**; attempts sharing the same idempotency key still belong to one **logical request**. One logical request may open one or more database transactions due to retries. Only when the transaction recording the business result commits successfully is a business transaction confirmed.

| Concept | Meaning | Example |
|---|---|---|
| Test run | A single test execution with isolated configuration and data | `run-2026-11-14-01` |
| Logical request | A single business intent from a client | Request to buy 3 items with `request_id=R17` |
| Attempt | One submission or processing try; retries create new attempts | First send times out; second send retries same key |
| Database transaction | One `BEGIN`/`COMMIT` or `ROLLBACK` unit | Transaction checking stock and creating order |
| Business transaction | A durably persisted business operation | Confirmed order or committed money transfer |
| Confirmed outcome | A persisted logical outcome that can be queried later | `ACCEPTED` or `REJECTED` for request R17 |

These numbers can differ significantly. For example, 100 logical requests might produce 115 attempts due to retries, 120 database transactions because some requests needed auxiliary transactions, 100 recorded request outcomes, yet only 63 confirmed business transactions because 37 requests were rejected due to out-of-stock inventory.

If a client times out after the database commits, the client has not received confirmation, yet the business transaction may already exist. That case is an **unknown outcome from the client's perspective**—it must not be automatically counted as failed or resubmitted with a different idempotency key.

## 2. Define Invariants Before Running the Test

Every scenario must have pre-calculated expected bounds. Never run load first and guess afterward which values look right.

Inventory test example:

- Initial stock for SKU `BOOK-1` is 100.
- There are 80 independent logical requests, each buying 1 item.
- There are 30 additional independent logical requests, each buying 2 items.
- Each request follows all-or-nothing semantics: either accept the full quantity or reject entirely.
- No restocking, order cancellations, or stock refunds occur during the test.

Total demand is:

```text
80 x 1 + 30 x 2 = 140 items
```

With 100 items in stock, the system cannot accept all 110 requests. A valid result must satisfy:

```text
0 <= final_stock <= 100
accepted_quantity = 100 - final_stock
accepted_quantity <= 100
accepted_quantity + final_stock = 100
```

With mixed quantities of 1 and 2, if each request is tried once and rejections are final, remaining stock could end up as 0 or 1 depending on processing order: some 2-item requests might be rejected when only 1 item remains, even if a 1-item request runs later (or vice versa). Therefore, do not assert `final_stock = 0` for this mixed workload. If you want an exact expectation of zero remaining stock, use a separate scenario with 100 requests buying 1 item each (or define explicit retry/allocation policies). The accepted request count in a mixed workload also depends on contention order.

For a transfer test between two same-currency accounts, invariants might include:

- Total balance of both accounts is preserved if there are no fees.
- Balances remain non-negative if overdrafts are disallowed.
- Each `request_id` creates at most one transfer.
- Each confirmed transfer has matching debit/credit journal entries.
- Each completed request has exactly one persisted logical outcome.

Write invariants down as concrete checks before running tests. Invariants must be independent of implementation details so assertions do not inadvertently mirror bugs in the code under test.

## 3. Use test_run_id and request_id to Link Data

Each test run needs a unique `test_run_id`. Each business intent needs a unique `request_id` within that run. On retry, keep the same `request_id` and idempotency key; increment only `attempt_no`.

An illustrative data model:

```sql
CREATE TABLE test_request_result (
    test_run_id  VARCHAR(80) NOT NULL,
    request_id   VARCHAR(100) NOT NULL,
    payload_hash VARCHAR(128) NOT NULL,
    outcome      VARCHAR(24) NOT NULL,
    reason       VARCHAR(120),
    business_txn_id VARCHAR(100),
    resolved_at TIMESTAMP,
    PRIMARY KEY (test_run_id, request_id)
);

CREATE TABLE test_run_submitted_request (
    test_run_id VARCHAR(80) NOT NULL,
    request_id  VARCHAR(100) NOT NULL,
    payload_hash VARCHAR(128) NOT NULL,
    submitted_at TIMESTAMP NOT NULL,
    PRIMARY KEY (test_run_id, request_id)
);

CREATE TABLE test_request_attempt (
    test_run_id VARCHAR(80) NOT NULL,
    request_id  VARCHAR(100) NOT NULL,
    attempt_no  INTEGER NOT NULL,
    started_at  TIMESTAMP NOT NULL,
    finished_at TIMESTAMP,
    transport_result VARCHAR(24),
    error_code  VARCHAR(120),
    PRIMARY KEY (test_run_id, request_id, attempt_no)
);

CREATE TABLE confirmed_business_txn (
    test_run_id  VARCHAR(80) NOT NULL,
    business_txn_id VARCHAR(100) NOT NULL,
    request_id   VARCHAR(100) NOT NULL,
    amount       INTEGER NOT NULL,
    status       VARCHAR(24) NOT NULL,
    committed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (test_run_id, business_txn_id),
    UNIQUE (test_run_id, request_id)
);
```

This schema serves test illustration. In real systems, the request-result and business-transaction tables can be existing domain tables. You do not necessarily create separate test tables in production; correlation IDs, audit logs, or ledger records work equivalently.

`UNIQUE (test_run_id, request_id)` in `confirmed_business_txn` assumes each logical request creates at most one business transaction. If one valid request can produce multiple child transactions, drop that unique constraint and reconcile via a parent-child relationship table or suitable business key.

These uniqueness keys matter:

- `PRIMARY KEY (test_run_id, request_id)` guarantees one logical outcome per request in a test run.
- `PRIMARY KEY (test_run_id, business_txn_id)` identifies each confirmed business transaction.
- `UNIQUE (test_run_id, request_id)` prevents one request from creating two business transactions in the same run.
- The attempt key includes `attempt_no` so retries are logged without being mistaken for new requests.

If the same `request_id` is resent with a different payload, tests must treat that as an idempotency key misuse error. Never silently return an old result for a request with a different account, quantity, or amount.

## 4. Classify Each Request's Outcome

Do not use just `SUCCESS` and `FAILED` across every layer. A request can be rejected by business rules, fail transiently due to deadlock, time out waiting for a response, or have an ambiguous commit status.

Separate the **final outcome of the logical request** from the **outcome of each attempt**. The logical result table typically stores a final status such as `ACCEPTED`, `REJECTED`, or `CANCELLED`. `UNKNOWN` is usually a temporary client-side observation before querying durable state. `DUPLICATE_REPLAY` and `RETRYABLE_FAILURE` describe an attempt or single-submission response; they should not overwrite an already-settled logical request outcome.

A reference status set:

| Outcome | Meaning | Confirmed Business Transaction Exists? |
|---|---|---:|
| `ACCEPTED` | Business operation accepted and the transaction recording the outcome committed | Yes |
| `REJECTED` | Intentionally rejected by business rules, e.g., out of stock or insufficient funds; rejection persisted | No |
| `CANCELLED` | Request cancelled under a defined business rule | Depends on flow; typically no new transaction |

`UNKNOWN` is normally an observed state on the client/test harness side, not necessarily a final status in domain tables. The test runner must look up by request ID afterward to determine whether the request committed, was rejected, or was never processed. If a retry attempt receives the prior result, that attempt can be logged as `DUPLICATE_REPLAY` in `test_request_attempt`, while `test_request_result.outcome` preserves the previously confirmed `ACCEPTED` or `REJECTED`. If an attempt hits a deadlock and rolls back, that attempt can be `RETRYABLE_FAILURE`; the logical request is still awaiting retry and has no final outcome yet.

Deadlock victims and serialization failures are execution errors of an attempt. If the application retries and succeeds, the logical request still finishes as `ACCEPTED`. When reporting, preserve both attempt history and final request outcome.

## 5. Confirmed Transaction Counts Must Come from Durable Evidence

An "HTTP 200" log or an in-memory counter is insufficient to prove a transaction committed. A response might be emitted prior to commit due to a bug; or commit might succeed while the response gets lost. You need a durable marker written in the same transaction as the business change.

Example when a request is accepted:

```text
BEGIN
  check idempotency key
  update inventory or balance
  write order/transfer/ledger
  write test_request_result = ACCEPTED
  write confirmed_business_txn
COMMIT
```

If the transaction rolls back, both the business change and the confirmation marker roll back together. If commit succeeds but the client loses the response, the test runner can open a new connection and query `test_request_result` or `confirmed_business_txn` to determine the outcome.

For rejected requests, the system can commit a `REJECTED` result in its own transaction or the request-handling transaction without creating `confirmed_business_txn`. Consequently, confirmed request result count and successful business transaction count are two distinct numbers.

Do not use `pg_stat_database.xact_commit`, `Com_commit`, or similar engine counters as the business transaction count for a test run. Those counters are usually database/server-scoped and include background activity, auxiliary transactions, health checks, and system tasks. They are helpful for observing overall load, not for replacing a `test_run_id`-scoped table.

## 6. Sample Scenario: Concurrent Purchasing with Limited Inventory

Suppose we have inventory and purchase tables:

```sql
CREATE TABLE inventory_test (
    sku VARCHAR(40) PRIMARY KEY,
    available_qty INTEGER NOT NULL CHECK (available_qty >= 0)
);

CREATE TABLE purchase_test (
    test_run_id VARCHAR(80) NOT NULL,
    request_id VARCHAR(100) NOT NULL,
    sku VARCHAR(40) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    status VARCHAR(24) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    PRIMARY KEY (test_run_id, request_id)
);

INSERT INTO inventory_test (sku, available_qty)
VALUES ('BOOK-1', 100);
```

The next example uses PostgreSQL syntax (`UPDATE ... RETURNING`). Placeholders like `:quantity` and `:sku` are illustrative parameter markers; when running via JDBC or an SQL client, replace them with bind parameters supported by your driver.

For each request, the transaction can execute a conditional update:

```sql
BEGIN;

UPDATE inventory_test
SET available_qty = available_qty - :quantity
WHERE sku = :sku
  AND available_qty >= :quantity
RETURNING available_qty;

-- If UPDATE returns a row:
--   INSERT purchase_test with status = 'ACCEPTED'.
-- If UPDATE returns no rows:
--   INSERT purchase_test with status = 'REJECTED'.

COMMIT;
```

This SQL shows the core pattern; recording the request outcome, checking idempotency, and creating the business transaction must execute within the same transaction according to the application schema. If the request was already processed previously, the system must return the existing outcome and not deduct stock again.

When multiple requests contend for one SKU, the conditional `UPDATE` and row lock let the database serialize stock deductions. Two transactions cannot both deduct from the same old stock value and push `available_qty` negative as long as all write paths obey the condition and constraint.

## 7. Reconcile the Final State

After all workers finish, no test transactions remain active, and pending requests are resolved, query the final state:

```sql
SELECT sku, available_qty
FROM inventory_test
WHERE sku = 'BOOK-1';
```

Compute total accepted quantity:

```sql
SELECT COALESCE(SUM(quantity), 0) AS accepted_quantity,
       COUNT(*) AS accepted_request_count
FROM purchase_test
WHERE test_run_id = :test_run_id
  AND status = 'ACCEPTED';
```

Verify inventory conservation:

```sql
SELECT i.available_qty,
       COALESCE(SUM(p.quantity), 0) AS accepted_quantity,
       i.available_qty + COALESCE(SUM(p.quantity), 0) AS reconciled_total
FROM inventory_test AS i
LEFT JOIN purchase_test AS p
  ON p.sku = i.sku
 AND p.test_run_id = :test_run_id
 AND p.status = 'ACCEPTED'
WHERE i.sku = 'BOOK-1'
GROUP BY i.sku, i.available_qty;
```

In a test with no restocking, no refunds, and only this SKU processed, `reconciled_total` must equal the initial stock of 100. `available_qty` must be non-negative. If the test reuses shared baseline data, filter strictly by `test_run_id` or reset fixtures before reconciling.

Looking only at `available_qty = 0` is insufficient. If 100 units were deducted while only 90 units of orders were recorded, 10 units disappeared from business records. Conversely, if accepted orders total 110 while inventory dropped by only 100, the system oversold or recorded inconsistent state.

## 8. Reconcile Per-Request Outcomes

After the test finishes, compare all logical requests submitted in the run against durable outcomes in the database. Do not rely solely on each worker's final response because a worker can crash or time out.

Example outcome query:

```sql
SELECT request_id,
       outcome,
       reason,
       business_txn_id,
       resolved_at
FROM test_request_result
WHERE test_run_id = :test_run_id
ORDER BY request_id;
```

Check for any requests lacking an outcome:

```sql
SELECT submitted.request_id
FROM test_run_submitted_request AS submitted
LEFT JOIN test_request_result AS result
  ON result.test_run_id = submitted.test_run_id
 AND result.request_id = submitted.request_id
WHERE submitted.test_run_id = :test_run_id
  AND result.request_id IS NULL;
```

This query must return empty once all requests are settled. If any request lacks an outcome, determine whether it was never picked up by a worker, is still pending, was dropped after a crash, or committed without recording the marker in the same transaction.

Check that each request has exactly one logical outcome:

```sql
SELECT request_id, COUNT(*) AS result_count
FROM test_request_result
WHERE test_run_id = :test_run_id
GROUP BY request_id
HAVING COUNT(*) <> 1;
```

If the table already has primary key `(test_run_id, request_id)`, this query mainly verifies schema/fixture integrity. In attempt logs, multiple rows for the same request are normal; never use attempt row counts to count logical requests.

Check for accepted requests missing a business transaction:

```sql
SELECT r.request_id
FROM test_request_result AS r
LEFT JOIN confirmed_business_txn AS t
  ON t.test_run_id = r.test_run_id
 AND t.request_id = r.request_id
WHERE r.test_run_id = :test_run_id
  AND r.outcome = 'ACCEPTED'
  AND t.request_id IS NULL;
```

Check for rejected requests that erroneously have a business transaction:

```sql
SELECT r.request_id
FROM test_request_result AS r
JOIN confirmed_business_txn AS t
  ON t.test_run_id = r.test_run_id
 AND t.request_id = r.request_id
WHERE r.test_run_id = :test_run_id
  AND r.outcome = 'REJECTED';
```

Both queries must return empty if the rule is that `ACCEPTED` produces exactly one business transaction and `REJECTED` produces none.

## 9. Reconcile Confirmed Transaction Counts

Count logical requests by final outcome:

```sql
SELECT outcome, COUNT(*) AS request_count
FROM test_request_result
WHERE test_run_id = :test_run_id
GROUP BY outcome
ORDER BY outcome;
```

Count confirmed business transactions:

```sql
SELECT COUNT(*) AS confirmed_transaction_count,
       COALESCE(SUM(amount), 0) AS confirmed_amount
FROM confirmed_business_txn
WHERE test_run_id = :test_run_id
  AND status = 'CONFIRMED';
```

Count by distinct request ID:

```sql
SELECT COUNT(DISTINCT request_id) AS confirmed_request_count
FROM confirmed_business_txn
WHERE test_run_id = :test_run_id
  AND status = 'CONFIRMED';
```

If each accepted request creates exactly one business transaction, these numbers must equal:

```text
COUNT(request_result WHERE outcome = 'ACCEPTED')
= COUNT(confirmed_business_txn WHERE status = 'CONFIRMED')
= COUNT(DISTINCT request_id in confirmed_business_txn)
```

If a request can create multiple business transactions—such as one order creating multiple shipments or one transfer creating multiple ledger entries—do not use this equality. Explicitly define the unit of count: one request, one order, one transfer, one shipment, or one ledger posting. Then reconcile using parent-child relationships and corresponding invariants.

## 10. Count Attempts Separately from Logical Requests

To see how many times the test runner retried:

```sql
SELECT COUNT(*) AS total_attempts,
       COUNT(DISTINCT request_id) AS logical_requests
FROM test_request_attempt
WHERE test_run_id = :test_run_id;
```

Distribution of attempts per request:

```sql
SELECT request_id,
       COUNT(*) AS attempt_count,
       MAX(attempt_no) AS last_attempt_no
FROM test_request_attempt
WHERE test_run_id = :test_run_id
GROUP BY request_id
ORDER BY attempt_count DESC, request_id;
```

If there are 100 logical requests but 135 attempts, that likely reflects 35 retries. You cannot conclude the system processed 135 business operations. Check final outcomes per request ID and committed business transaction counts.

A safe retry preserves the idempotency key. If the test runner generates a new key per attempt, duplicate requests get counted as separate logical requests and may create multiple business transactions; the test then ceases to verify idempotency properly.

## 11. Handling Timeouts and Unknown COMMIT Outcomes

One of the most important assertions is never counting a timeout as a final business outcome.

Example:

```text
Client sends request R17
Server BEGIN
Server writes business transaction T900
Server COMMIT succeeds
Response is lost on the network
Client times out and records UNKNOWN
Client retries R17 with the same idempotency key
Server finds the committed outcome and returns ACCEPTED/T900
```

Here there are two attempts, one logical request, one confirmed business transaction, and one final outcome `ACCEPTED`. If the test runner counts the initial timeout as a failure and then counts the retry response as a success, it reports one success and one failure for the same request, skewing outcome rates.

When a client observes `UNKNOWN`:

1. Do not generate a new request ID.
2. Query the result using the request ID / idempotency key on a fresh connection.
3. If an `ACCEPTED` outcome already exists, confirm the corresponding business transaction.
4. If `REJECTED` already exists, return the saved rejection.
5. If no durable outcome exists yet, retry with the same key per application policy.
6. If the database or coordinator remains unreachable, keep the unknown/pending status in the report; do not assume rollback.

Tests should inject faults at key points: before commit, right after commit but before sending the response, and after the response is sent. Each point has its own expected outcome.

## 12. Testing Concurrent Duplicate Requests

A logical request can be sent concurrently by two workers due to client retries, queue redelivery, or timeouts. This scenario tests idempotency under real concurrency, not just sequential retries.

Scenario:

1. Reset data and create request `R-DUP-1` with a fixed payload.
2. Open two independent connections.
3. Have both send the same idempotency key nearly simultaneously.
4. Wait for both attempts to finish.
5. Query the result by key and the business transaction by request ID.

Assertions:

- Exactly one logical request result exists.
- At most one business transaction is confirmed.
- Side effects apply only once.
- Both attempts may receive the same final outcome, or one receives a duplicate/replay status.
- A different payload with the same key must be explicitly rejected.

A unique constraint is an essential guard for coordinating two inserts of the same key. Conflict handling must re-read the committed outcome and verify the payload. Never rely solely on an in-memory check like `if (map.containsKey(key))`, since two processes or instances can pass that check simultaneously.

## 13. Testing Contention with Divergent Per-Request Outcomes

When stock or balance is limited, requests will not all succeed. A proper test must verify both accepted and rejected requests.

Example with stock = 10 and 20 requests buying 1 item each. Expectations:

| Metric | Expected |
|---|---:|
| Logical requests submitted | 20 |
| `ACCEPTED` requests | 10 |
| `REJECTED` requests (out of stock) | 10 |
| Confirmed business transactions | 10 |
| Total quantity sold | 10 |
| Final stock | 0 |
| Unresolved requests after system stabilizes | 0 |
| Duplicate business transactions per request ID | 0 |

When all requests have the same quantity and no retries cause permanent failures, the exact accepted count is deterministic. If requests have varying quantities or priorities, only aggregate invariants remain fixed; which subset of requests gets accepted depends on execution schedule and business rules.

Never assert that the first request by thread start order must win unless an explicit ordering mechanism is designed. Thread start order does not equate to lock acquisition or commit order.

## 14. Structuring Concurrency Tests in Java

To launch many requests near the same instant, you can use `ExecutorService` and `CountDownLatch`. Each task should use its own connection from the pool to create an independent transaction.

```java
int workers = requests.size();
ExecutorService pool = Executors.newFixedThreadPool(workers);
CountDownLatch ready = new CountDownLatch(workers);
CountDownLatch start = new CountDownLatch(1);

List<Future<RequestResult>> futures = new ArrayList<>();

for (TransferRequest request : requests) {
    futures.add(pool.submit(() -> {
        ready.countDown();
        start.await();
        return transferService.execute(request);
    }));
}

ready.await();       // all workers are ready
start.countDown();   // release them concurrently

List<RequestResult> results = new ArrayList<>();
for (Future<RequestResult> future : futures) {
    results.add(future.get());
}

pool.shutdown();
```

This snippet only synchronizes start timing closely. It **does not guarantee a specific interleaving** inside the database. The OS scheduler, connection pool, network, and lock manager still determine actual execution order.

To reproduce a deterministic schedule such as a lost update, insert a test hook or barrier after reading and before writing:

```java
// Test harness only; never place this barrier in production.
int observed = repository.readBalance(accountId);
afterReadBarrier.await();
int newBalance = observed - amount;
repository.writeAbsoluteBalance(accountId, newBalance);
```

Let both workers pass `afterReadBarrier` after reading the same value. The test can then reproduce the bug repeatably. When testing the fix, place the barrier appropriately for the new mechanism; for instance, testing `SELECT FOR UPDATE` should demonstrate the second worker blocks until it reads the new value.

Never use `Thread.sleep()` as the primary synchronization tool. Sleep only creates probabilistic ordering, depends on machine load, and makes tests flaky. Use latches, barriers, hooks, or explicit synchronization signals.

## 15. Collecting Per-Request Outcomes in the Test Harness

Each observation should capture at minimum:

```java
record RequestObservation(
    String testRunId,
    String requestId,
    int attemptNo,
    Instant startedAt,
    Instant finishedAt,
    String transportStatus,
    String businessOutcome,
    String businessTransactionId,
    String errorCode
) {}
```

Separate `transportStatus` from `businessOutcome`. For example, an HTTP timeout pairs with business outcome `UNKNOWN`; HTTP 200 may pair with `REJECTED` if the request was protocol-valid but lacked funds. A duplicate/replay response may return a prior `ACCEPTED` business outcome without creating a new transaction.

The test runner should maintain the list of expected submitted requests independently from received results. After the workload finishes, diff the ID sets:

```text
submitted_request_ids
    - resolved_request_ids = missing requests

resolved_request_ids
    - submitted_request_ids = unexpected results
```

Check for duplicates by grouping on `(test_run_id, request_id)`. Check retries by grouping on request ID and `attempt_no`. Never use `Future` element order or log order to infer commit order.

## 16. Reconciling All Three Layers in One Report

An end-of-test report should have a clear structure:

| Group | Metric | Meaning |
|---|---|---|
| Input | Logical requests submitted | Number of logical requests generated for the run |
| Input | Total attempts | Number of submissions/executions, including retries |
| Per-request | Accepted | Number of requests with accepted business outcome |
| Per-request | Rejected | Number of requests intentionally rejected |
| Per-request | Retryable failures | Requests lacking a final outcome due to transient errors |
| Per-request | Unknown/pending | Durable outcome not yet determined |
| Persistence | Confirmed business transactions | Count of committed business operations with markers |
| Persistence | Duplicate transaction IDs | Count of duplicate transactions per request key |
| Final state | Balance/stock/counter | Final values of domain data |
| Invariant | Reconciled total | Total reconciled against initial values and valid deltas |
| Reliability | Deadlocks/serialization retries | Count of concurrency errors and retries |
| Performance | Throughput/latency | Requests or transactions per second and latency |

Sample report for an inventory test:

```text
test_run_id: inventory-race-01
submitted logical requests:       20
total attempts:                   24
accepted requests:                10
rejected requests:                10
unresolved requests:               0
confirmed business transactions: 10
duplicate business transactions:  0
initial stock:                    10
accepted quantity:                10
final stock:                       0
reconciled total:                 10
```

Reconciliation equations that must hold:

```text
accepted requests = confirmed business transactions
accepted quantity + final stock = initial stock
submitted requests = accepted + rejected + unresolved
unresolved = 0 before declaring the test complete
duplicate business transactions = 0
```

If there are `CANCELLED`, `UNKNOWN`, or other outcomes, include them in the corresponding classification equation. Never omit them to make totals look cleaner.

## 17. Testing Failures at Commit Boundaries

Running only happy-path workloads is insufficient for reliability testing. Inject faults at points where client and database can observe different outcomes.

| Fault Injection Point | Expected Database State | What the Test Must Verify |
|---|---|---|
| Before starting transaction | No business transaction | Request can be retried |
| After reading, before writing | No committed changes | Retry must read fresh state |
| After updating data, before COMMIT | Full rollback if transaction aborts | No half-written business marker/ledger |
| Deadlock before commit | Victim transaction rolls back | Retry does not create duplicate operation |
| Right after COMMIT, before response | Business transaction may already exist | Lookup with same request ID returns existing result |
| After successful response | Committed outcome | Retry with same key creates no second transaction |
| Consumer commit before ACK | Consumer effect committed | Redelivered message does not repeat side effects |

For connection drops around COMMIT, tests must never assume the database rolled back. Determine the true state via a fresh query once connectivity stabilizes and look up the result by request ID.

## 18. Repeatability Testing and Load Testing

Deterministic schedules reproduce specific bugs; stress tests uncover bugs that only emerge under load. Both complement each other.

### Deterministic Concurrency Tests

- Use small fixtures whose numbers are easy to calculate by hand.
- Coordinate read/write points with latches or barriers.
- Reproduce an exact known interleaving.
- Assert per-request outcomes, transaction counts, and final state.
- Repeat multiple times to confirm stability.

### Stress / Load Tests

- Scale worker counts and logical request counts step by step.
- Use datasets with varying contention: one hot key, many independent keys, skewed distributions.
- Preserve request IDs across retries.
- Collect latency, throughput, deadlocks, timeouts, serialization failures, and retry counts.
- After each run, wait for pending/unknown items to settle and reconcile the database.
- Repeat across multiple seeds or independent runs to catch rare bugs.

Stress tests must not merely assert response codes. A system can return 99% HTTP 200s while still creating duplicate business transactions or corrupting balances. Durable data reconciliation is mandatory.

## 19. Common Mistakes When Evaluating Outcomes

**Checking only the final state.** A plausible-looking final value does not prove every request was handled properly. Reconcile request IDs and transaction history.

**Counting only HTTP 200s.** A successful response does not necessarily equal a new business transaction; it could be a replay of a previous outcome or a response sent prematurely before commit.

**Counting attempts instead of requests.** Retries increase attempt counts without creating new logical requests.

**Counting SQL transactions instead of business operations.** One request can open multiple transactions via retries; one transaction can create multiple business records; health checks and background jobs also open transactions.

**Treating timeouts as definite failures.** Commit may have succeeded while the response was lost. Look up by idempotency key.

**Ignoring missing requests.** Total accepted plus rejected may be less than submitted because workers crashed or requests stayed pending.

**Confusing rejected with failed.** Rejected is a valid business outcome; failed is an execution or infrastructure error. The two follow different retry rules.

**Reusing one test run across multiple executions.** Stale data skews counts, balances, and stock. Each run needs a unique ID or cleanly reset fixtures.

**Relying on thread order to predict winners.** Submit/start order does not guarantee lock or commit order. Only assert a specific winner when the test explicitly enforces ordering.

## 20. Process for Concluding a Concurrency Test

1. Wait for all launched workers/attempts to finish or transition into managed timeout handling.
2. Collect responses and attempt history from the test harness.
3. Open a fresh connection to query requests with `UNKNOWN` outcome.
4. Wait for or drain any pending states per scenario timeout.
5. Query final outcomes per request filtered by `test_run_id`.
6. Count logical requests, attempts, accepted, rejected, and unresolved separately.
7. Count confirmed business transactions from durable domain tables/markers.
8. Verify zero duplicates by request ID or idempotency key.
9. Reconcile final state against the sum of confirmed transactions.
10. Check invariants: balances, stock, debit/credit sums, versions, and valid statuses.
11. Record deadlocks, retries, timeouts, serialization failures, and latencies.
12. Mark the test as passed only when unresolved requests equal 0 and all three outcome layers match expectations.

Each test run should record its seed, worker configuration, isolation level, initial data, DBMS version, test code revision, and `test_run_id`. That way, whenever a bug appears, the team can reproduce the exact workload and compare before/after changes.

## 21. Conclusion

Concurrency testing must prove three things simultaneously: final state preserves invariants, every logical request has exactly one queryable outcome, and confirmed business transaction counts match accepted requests. Attempt counts, SQL transaction counts, and response counts are no substitute for committed business records.

Tie all test data to `test_run_id` and `request_id`, persist business outcomes within the same transaction, preserve idempotency keys across retries, and handle `UNKNOWN` states separately after timeouts. When a test concludes, reconcile submitted requests against per-request outcomes, count confirmed transactions from durable storage, and verify the final state. Only when all three layers align do you have sufficient evidence that the system behaves correctly under concurrent load.
