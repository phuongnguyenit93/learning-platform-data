# Postconditions and Guarantees After an Operation Fails

A money-transfer API returns an error. The caller retries because it believes the first transaction did not run, yet the balance gets deducted twice. In another scenario, a Java method throws an "insufficient funds" exception after already subtracting from the source balance. Both cases show that **knowing an operation failed is not enough**; the caller also needs to know **what changed, what was preserved, and whether retrying is safe**.

In the **API Contracts** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, expressing postconditions and failure guarantees helps build source code that is **reliable, understandable, and easy to change**. A good contract does not describe only the happy-path result. It also clarifies the **observable state and side effects after each kind of failure**.

## 1. An API Contract Must Describe Both Paths

A **precondition** is an input and state condition that must hold before executing a valid operation. A **postcondition** is what is guaranteed once the operation terminates in a specified way. An **invariant** is a state relationship that must hold at defined boundaries.

For example, consider `transfer(amount)` moving an amount between two balances managed by the same object. Illustrative contract:

- **Preconditions for success:** `amount > 0`, source balance has sufficient funds, and adding to target balance does not overflow the numeric type.
- **Postconditions on success:** source balance decreases by exact `amount`; target balance increases by exact `amount`.
- **Invariants:** both balances are non-negative; no money is created or lost by an internal transfer.
- **Guarantee on rejection:** if the amount is invalid, funds are insufficient, or numeric bounds are exceeded, **both balances remain unchanged**.

In notation, with `S` as source balance, `T` as target balance, `a` as amount, and `old(x)` representing the value immediately before the call:

```text
Success:
    S_after = old(S) - a
    T_after = old(T) + a

Failure in defined cases:
    S_after = old(S)
    T_after = old(T)
```

The `old` notation is only used to explain the contract, **not Java syntax**. In a real system, the contract must also define what "observable state" includes: in-memory balances, database records, emitted events, funds captured at a partner, or solely the API result.

### 1.1. Why "Throws an Exception" Does Not Say Enough

Two methods that both throw `IllegalStateException` can leave behind two different states:

| Outcome on Error | What the Caller Knows | What Remains Unspecified |
| --- | --- | --- |
| Checks input then throws | Request is invalid | Are we sure no updates occurred before the check? |
| Mutated one field then threw | Part of the operation may have happened | Which invariants still hold; can it be retried? |
| Sent command to external service then timed out | Did not receive a final result | Did the external service execute the command? |
| Updated DB successfully, sending notification failed | Primary data changed, secondary side effect failed | Which status to return; how to resend without duplicates? |

**Exceptions, HTTP status codes, or error messages** are part of the contract, yet **do not by themselves prove state was rolled back**. The more generic the error name, the harder it is for API consumers to decide the next step.

### 1.2. Separating Success and Failure Postconditions

A contract can be written in a structured form:

```text
Operation: reserveStock(orderId, quantity)

Input:
    valid orderId, quantity > 0

Success:
    orderId has exactly one new reservation with requested quantity;
    available stock decreases accordingly; returns reservationId.

Rejected (insufficient stock):
    no reservation created; available stock unchanged;
    returns code INSUFFICIENT_STOCK.

Unknown (timeout after sending command):
    cannot yet confirm whether reservation was created;
    use requestId to look up status, do not automatically issue a new command.
```

These three outcomes carry **different meanings**. Without distinguishing them, clients may interpret "received no response" as "no side effect occurred," leading to duplicate stock reservations.

## 2. Guarantee Levels When an Operation Fails

In programming with exceptions, **exception safety guarantees** are often used to describe the consequences of errors. This is a useful mental framework for APIs, though these names **are not standard HTTP status codes** and must be concretized per system.

| Guarantee Level | After Failure, What Can the Caller Trust? | Example |
| --- | --- | --- |
| **No clear state guarantee** | State may be altered or corrupted; next steps hard to predict | Deducted source funds then failed before crediting target |
| **Basic** (*basic guarantee*) | Invariants hold, resources remain validly managed; **part of the state may have changed** | A batch import succeeds on 4/10 records and rejects 6; data remains consistent |
| **Strong** (*strong guarantee*) | Within the committed scope, failure leaves **observable state as before the call** | Transfer rejected: both balances remain unchanged |
| **No-throw** (*no-throw guarantee*) | Operation completes without raising exceptions within the specified error model and scope | In-place status-returning method designed never to fail under expected conditions |

**The basic guarantee does not mean the operation "definitely did nothing."** It only guarantees the stated invariants still hold. A batch API may permit **partial success** if the result indicates exactly which items completed and which did not.

**The strong guarantee needs a defined scope.** For instance, transaction balance changes can roll back on failure, while an audit log still records a rejected attempt. If logs lie outside the "unchanged" committed state, the contract must state so. An API that sends an email before failing can hardly guarantee "no side effects" because a sent email cannot be recalled.

**Not throwing exceptions also does not mean always succeeding.** An API returning `Result.failure(...)` may throw no exceptions yet still represent a business failure; it still needs to specify remaining state. Severe incidents like power loss or process crashes lie outside the assumptions of many method-level guarantees.

### 2.1. Which Guarantee Fits Which Operation?

| Operation Type | Typically Useful Contract | Boundary to Note |
| --- | --- | --- |
| Pure computation | Invalid input rejected, no external state modified | Do not hide mutable global state or I/O |
| Updating one in-memory object | Strong guarantee for expected errors | Locking and visibility across threads |
| Bulk import | Basic guarantee with per-record results, **or** strong for entire batch | Must choose and publish partial-success policy |
| Operation in one DB transaction | All-or-nothing for changes **within that transaction** | Side effects outside the DB do not auto-rollback |
| Calling external service | Contract on success/failure/unknown states and reconciliation | Timeout determines neither success nor failure |

When designing, choose the guarantee level that **callers genuinely need**. A read-only API is far easier to guarantee unchanged state for than a multi-service workflow; forcing a blanket slogan like "every error rolls everything back" creates false expectations.

## 3. Java Example: A Balance Transfer That Must Preserve Invariants

Consider a learning model consisting of **two non-negative balances inside one Java object**. We are not yet dealing with real banks, databases, or payment gateways. This model lets us directly inspect postconditions and the strong guarantee for defined errors.

### 3.1. A Broken Implementation: Partial Update

```java
// Broken example: DO NOT use in real implementations.
void transferBroken(long amount) {
    sourceBalance -= amount;
    if (amount > sourceBalance) {
        throw new IllegalStateException("insufficient funds");
    }
    targetBalance += amount;
}
```

Problem: the condition is checked **after subtracting**. With an initial source balance of 100 and `amount = 70`, after subtraction `sourceBalance = 30`, and then `70 > 30` causes the method to throw an exception. The result is **70 lost from source while target received nothing**. Moreover, the code checks neither negative amounts nor overflow on target.

Fixing only the error message does not solve the aftermath. You must **check all rejection conditions before mutating**, then perform the mutation as a clearly bounded operation.

### 3.2. Implementation With Strong Guarantee for Expected Errors

Example for Java 17 or newer, file `TransferLedger.java`:

```java
package com.example.contracts;

public final class TransferLedger {
    private long sourceBalance;
    private long targetBalance;

    public record Balances(long source, long target) {}

    public TransferLedger(long sourceBalance, long targetBalance) {
        if (sourceBalance < 0 || targetBalance < 0) {
            throw new IllegalArgumentException("balances must be non-negative");
        }
        this.sourceBalance = sourceBalance;
        this.targetBalance = targetBalance;
    }

    public synchronized Balances snapshot() {
        return new Balances(sourceBalance, targetBalance);
    }

    public synchronized void transfer(long amount) {
        if (amount <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }
        if (amount > sourceBalance) {
            throw new IllegalStateException("insufficient funds");
        }

        // Compute all new values before mutating fields.
        long nextSource = sourceBalance - amount;
        long nextTarget = Math.addExact(targetBalance, amount);

        sourceBalance = nextSource;
        targetBalance = nextTarget;
    }
}
```

Correctness reasoning:

1. The constructor rejects negative balances, so both initial balances are non-negative.
2. `transfer` checks `amount > 0` and `amount <= sourceBalance`. Hence `sourceBalance - amount` is non-negative.
3. `Math.addExact` checks overflow when adding to target. If it exceeds `Long.MAX_VALUE`, Java throws `ArithmeticException` **before any state assignment**.
4. Once both valid new values exist, the two primitive `long` assignments do not throw the business errors mentioned above.
5. `synchronized` prevents `transfer` and `snapshot` calls on **that same object** from interleaving; readers never observe a mid-assignment snapshot when accessing solely through the provided methods.

With `S`, `T` as balances before the call, and `a` as a valid amount:

```text
On success:
    source_after = S - a
    target_after = T + a
    source_after >= 0, target_after >= 0
    (source_after + target_after) in exact arithmetic
        = S + T

On IllegalArgumentException, IllegalStateException,
or ArithmeticException in Math.addExact:
    source_after = S
    target_after = T
```

The "constant sum" line is interpreted in **exact arithmetic**, because `S + T` can exceed `Long.MAX_VALUE` even when each individual balance fits in `long`. Do not use ordinary `long` addition to test the sum without ensuring it does not overflow.

**Limitation:** this model protects only two balances residing in **one object of a single JVM process** and the listed expected errors. It does not guarantee durable transactions across power loss, does not protect the same account stored across multiple processes, and does not cover out-of-model failures such as process termination mid-operation. Stated guarantees do not extend unconditionally to the entire system.

### 3.3. Testing Both Success and Failure Paths

File `TransferLedgerTest.java` in the same package, using JUnit 5:

```java
package com.example.contracts;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class TransferLedgerTest {
    @Test
    void transfersExactlyTheRequestedAmount() {
        TransferLedger ledger = new TransferLedger(100, 40);

        ledger.transfer(70);

        assertEquals(new TransferLedger.Balances(30, 110),
                ledger.snapshot());
    }

    @Test
    void insufficientFundsLeavesBothBalancesUnchanged() {
        TransferLedger ledger = new TransferLedger(100, 40);
        var before = ledger.snapshot();

        assertThrows(IllegalStateException.class,
                () -> ledger.transfer(101));

        assertEquals(before, ledger.snapshot());
    }

    @Test
    void invalidAmountLeavesBothBalancesUnchanged() {
        TransferLedger ledger = new TransferLedger(100, 40);
        var before = ledger.snapshot();

        assertThrows(IllegalArgumentException.class,
                () -> ledger.transfer(0));
        assertThrows(IllegalArgumentException.class,
                () -> ledger.transfer(-1));

        assertEquals(before, ledger.snapshot());
    }

    @Test
    void overflowLeavesBothBalancesUnchanged() {
        TransferLedger ledger = new TransferLedger(100, Long.MAX_VALUE);
        var before = ledger.snapshot();

        assertThrows(ArithmeticException.class,
                () -> ledger.transfer(1));

        assertEquals(before, ledger.snapshot());
    }

    @Test
    void transferOfEntireSourceBalanceIsAllowed() {
        TransferLedger ledger = new TransferLedger(100, 40);

        ledger.transfer(100);

        assertEquals(new TransferLedger.Balances(0, 140),
                ledger.snapshot());
    }
}
```

Checking `assertEquals(before, ledger.snapshot())` is a direct way to test the **unchanged-state-on-error guarantee**. Tests that only check whether `assertThrows(...)` succeeded will miss partial-update bugs. The examples above are learning code; there are no JUnit execution results from a real project here, and they do not cover thread-contention or infrastructure-failure tests.

## 4. Database-Level Guarantees: Scoped Rollback

With relational databases, transferring funds between two records typically needs to run inside **an appropriate transaction**, along with condition checks and concurrency control.

Conceptual flow diagram:

```mermaid
flowchart TD
    A["Begin transaction"] --> B["Read/lock or conditionally update source balance"]
    B --> C{"Source balance sufficient and data valid?"}
    C -- "No" --> R["ROLLBACK, return rejected result"]
    C -- "Yes" --> D["Check target numeric range and update both records"]
    D --> E{"All operations in transaction succeeded?"}
    E -- "No" --> R
    E -- "Yes" --> F["COMMIT"]
    F --> G["Return success after commit is confirmed complete"]
```

A transaction establishes a boundary for the updates **belonging to that transaction**. To keep two balances consistent under concurrent requests, you must also choose appropriate mechanisms: row locks, conditional updates checking affected row counts, isolation levels, or version checks. A separate `SELECT` and `UPDATE` pair does not protect against two transactions both reading the old balance.

A **conceptual SQL example**, not tied to a specific DBMS:

```sql
-- Inside one transaction; both updates must succeed
-- and satisfy validity conditions before COMMIT.
UPDATE wallet
SET balance = balance - :amount
WHERE wallet_id = :source_id
  AND balance >= :amount;

-- Verify updated row count equals exactly 1.
-- Verify target addition fits data type/schema limits.
UPDATE wallet
SET balance = balance + :amount
WHERE wallet_id = :target_id;

-- If any condition fails: ROLLBACK.
-- If all conditions pass: COMMIT.
```

The snippet above **is not standalone runnable SQL**: it still needs checks for `amount > 0`, distinct source/target, target existence, overflow protection, updated row count checks on both sides, error handling, transaction boundaries, and the right isolation level for the DBMS. Without those, the claim "all errors roll back" is unproven.

### 4.1. When Exceptions Occur Before or After Commit

| Point Error Is Detected | Possible Remaining State | Guarantee to Document |
| --- | --- | --- |
| Input validation before transaction | No updates yet | Reject; data unchanged |
| Inside transaction before commit | Uncommitted changes exist | Roll back changes belonging to the transaction, if rollback completes |
| After DB committed but before responding to client | DB changed, client may not know | Need status lookup by operation identifier |
| DB write succeeded but external email notification failed | DB changed; email unsent or unknown | State how email is retried; DB rollback does not recall email |
| Process crashed while commit was in progress | Response may not indicate whether DB committed | Recover via durable result lookup, do not guess |

Even when a `COMMIT` command returns an error or a connection drops, the client **must not assume** the transaction definitely did not happen. Some systems require querying status or reconciling using a stable request identifier. A strong guarantee inside a single transaction does not automatically become a strong guarantee for the entire HTTP request.

## 5. Network APIs: Distinguishing Rejected, Succeeded, and Unknown

In multi-component systems, network responses do not always reflect the final outcome. Sequence example:

```mermaid
sequenceDiagram
    participant Client
    participant API
    participant Store as Data Store
    Client->>API: POST /transfers (requestId=R42)
    API->>Store: Record transfer R42
    Store-->>API: COMMIT succeeded
    Note over API,Client: Connection drops before client receives response
    API--xClient: Failed to deliver success response
    Client->>API: GET /transfers/R42
    API->>Store: Look up status of R42
    Store-->>API: SUCCEEDED
    API-->>Client: R42 completed
```

From the client's perspective, **a timeout means not receiving a response in time**. It does not prove the command failed; the server may not have received it, may still be processing it, may have committed, or may have sent a response that was lost.

Therefore, an API operation with side effects often needs three logical outcome categories:

| Category | Meaning | Safe Action for Caller |
| --- | --- | --- |
| **SUCCEEDED** | System confirmed success postconditions | Accept result and do not recreate an equivalent operation |
| **REJECTED / FAILED with clear state** | System confirmed committed changes were not applied, or explicitly reports what was executed | Fix input, handle error, or retry per policy |
| **PENDING / UNKNOWN** | No reliable final outcome yet | Query status / reconcile by request ID; avoid spawning a new operation |

These are **business-meaning categories**, not mandatory HTTP status sets. You can use `201 Created` when a resource is created, `202 Accepted` when a request is accepted for processing, `4xx` for appropriate input/business-state errors, or `5xx` for infrastructure failures. Yet **status codes are not enough**; the API specification must define the returned payload and side-effect semantics.

### 5.1. Example HTTP Contract Clear About Failure Consequences

Suppose the create-transfer API returns information in the following form:

```json
{
  "requestId": "R42",
  "status": "REJECTED",
  "error": {
    "code": "INSUFFICIENT_FUNDS",
    "message": "Insufficient source balance"
  },
  "balanceChangeApplied": false
}
```

`balanceChangeApplied: false` may only be returned when the **server has positively verified** the corresponding change did not happen. If the outcome is unknown, the response must express the unknown state and provide a way to reconcile, for example:

```json
{
  "requestId": "R42",
  "status": "PENDING",
  "statusUrl": "/transfers/R42"
}
```

Do not return `balanceChangeApplied: false` merely because the API layer caught a `TimeoutException`. Without reliable data, that field promises something the implementation cannot guarantee.

### 5.2. Idempotency Reduces the Risk of Duplicate Processing

**Idempotency** is the property that applying an operation multiple times has the **same committed effect as applying it once**. For example, a transfer request attaches a stable `requestId` or idempotency key so the server recognizes resends of the same logical operation.

A sufficiently clear contract must specify:

1. **Key scope:** is the key unique per user, per account, or system-wide?
2. **Payload binding:** is resending the same key with different data rejected or handled by a defined policy?
3. **Result persistence:** how are `PENDING`/`SUCCEEDED`/`REJECTED` statuses durably recorded and linked to the primary effect?
4. **Retention period:** how long are results and keys valid; after expiration, what must the caller do?
5. **Concurrent contention:** can two simultaneous requests with the same key execute together?

Merely adding an `Idempotency-Key` header without implementing persistence, contention locking, and result retrieval **creates no duplicate-prevention guarantee**.

Distinguish further: HTTP `GET` is designed not to mutate resources under the HTTP contract, whereas `POST` typically has side effects. Yet whether a retry is safe in any specific situation still depends on **concrete semantics and handling mechanisms**; do not infer it solely from the HTTP verb.

## 6. External Side Effects: Not Everything Can Be Undone

An order-creation workflow may need to save the order, reserve stock, capture payment, and send a notification. When an error occurs after step three, a "rollback" may only undo local data, while **the payment charge at the provider has already completed**.

```text
Step 1: Create order            -> succeeded
Step 2: Reserve stock           -> succeeded
Step 3: Capture/authorize pay   -> succeeded
Step 4: Write CONFIRMED         -> failed
```

If the API replies "the transaction completely failed, nothing happened," the client might retry payment and cause extra side effects. A realistic contract must have ways to represent intermediate states, reconcile captured funds, issue compensating commands when needed, and prevent duplicate execution.

**Compensation** may be releasing stock holds or requesting a payment refund. It **is not the same as an atomic rollback**: compensating actions run later, can fail themselves, and already-observed side effects (such as a sent email) cannot vanish. Therefore, tracking and reconciliation are required until a terminal state is reached.

### 6.1. Responsibilities at Each Boundary

| Component | Contract to Clarify |
| --- | --- |
| Pure fee calculation function | Accurate result, valid inputs; no side effects |
| Order entity | Valid states and allowed state transitions |
| Data store | Commit/rollback conditions, locking, and durability |
| External payment service | Request ID, known/unknown outcomes, reconciliation, and retries |
| Business orchestrator | Step ordering, intermediate states, compensation and recovery plans |
| Client-facing API | Meaningful outcomes, lookup mechanism, allowed actions on error |

If a component only guarantees "saving one row to the DB," the caller cannot infer that "the order is completed across all services." Each layer must **publish guarantees matching its scope**, and the orchestration layer must define how they compose.

## 7. Design a Postcondition Table Before Implementing

For an API with side effects, you can build a table with **situation, side effects, response, next action**. Illustrative example for stock reservation:

| Situation | Postcondition / State After Operation | Possible Response | How to Handle |
| --- | --- | --- | --- |
| Negative or zero quantity | No reservation created | Input error, e.g., `400` | Send a valid request |
| Insufficient stock before reserving | Reserved stock unchanged | Business rejection, e.g., `409` | Adjust quantity or wait for stock |
| Reservation succeeded | Reservation exists for `requestId`; stock deducted once | `201` or success outcome | Continue workflow |
| Accepted, processing asynchronously | Completion not yet committed | `202` with status URL | Poll status instead of creating a new request |
| Timeout on the call path | State **indeterminate** from caller's view | No response or unknown status response | Look up using idempotency key |
| Retried with already-succeeded key | No second reservation created | Return recorded status/result | Use previous result |
| Retried with same key but different payload | Must not silently reuse result for another business action | Conflict error per contract | Generate a new key when genuinely a new operation |

The HTTP codes above are **common design examples**, not mandatory formulas. More important than the status numbers are which guarantees are published and whether the server has the data to uphold them.

## 8. How to Test Postconditions on Failure

Do not test only that **the operation reported an error**. Verify **the state after failure** and **recoverability**:

| Test Level | Checks to Include | Bugs Detected |
| --- | --- | --- |
| **Unit test** | Invalid inputs; insufficient balance; overflow; before/after snapshots | Partial updates and invariant violations inside one object |
| **Integration test** | Mid-transaction errors; one update failing; rollback; concurrent conflicts | Partially committed data or unsuitable transaction isolation |
| **Contract/API test** | Error codes, body, `requestId`, confirmed status values | Responses promising false facts about side effects |
| **Retry/idempotency test** | Resending same key, identical/different payloads, two competing requests | Applying side effects twice |
| **Failure injection** | Dropping connection before/after commit, timeouts calling external services | Confusing unknown state with definite failure |
| **End-to-end test** | Payment completed yet order write failed; reconciliation and compensation | Missing failure-recovery paths across multiple services |

### 8.1. Using State Snapshots to Test the Strong Guarantee

Test pattern:

```java
var before = ledger.snapshot();

assertThrows(IllegalStateException.class,
        () -> ledger.transfer(tooLargeAmount));

assertEquals(before, ledger.snapshot());
```

When data spans multiple tables or records, the snapshot must cover **all state within the committed scope**. Comparing only one field can miss unwanted mutations in another field.

### 8.2. Testing Basic Guarantee vs. Strong Guarantee

For a batch import API permitting **partial success**, the requirement might be "the first four records are saved and the remaining six are unprocessed, no duplicates exist, and the report specifies each result." Tests must verify **invariants and accurate reporting**, rather than forcing the entire batch to stay unchanged after one error.

For an API promising **all-or-nothing**, that same test must verify **zero records** are committed if any part fails. Choosing the wrong expectation can turn a contract-compliant implementation into a "false failure."

### 8.3. Watch Timing Boundaries

Points to actively test: before mutating state; after the first update but before the second; right before commit; after commit but before response; right after sending an external service command; and when recovery itself fails. Errors at these points often expose **places where the contract left intermediate states undefined**.

If the workflow allows concurrent operations, add tests with two requests targeting the same balance or same idempotency key. Single-threaded success tests **are not enough** to claim atomicity under contention.

## 9. Common Misconceptions

| Misconception | Why It Is Dangerous | Corrected Thinking |
| --- | --- | --- |
| "An exception means nothing changed." | May have written to DB, called another service, or partially updated | Read and verify postconditions for every failure path |
| "DB rollback undoes everything." | Emails, HTTP calls, and external system updates are outside local transactions | Identify transaction boundaries and reconciliation plans |
| "Timeout definitely means failure." | Request may have been processed and response lost | Use request ID to look up outcome |
| "Adding an idempotency key is enough." | Server may not persist results or guard against concurrent processing | Design durable state persistence and deduplication locks |
| "All APIs must have the strong guarantee." | Batches or multi-step flows may publish valid partial outcomes | Choose guarantee level based on responsibility and caller needs |
| "Not throwing errors means it cannot fail." | Can return a `Failure` value or unknown state | Separate the error-reporting channel from state consequences |
| "Testing that an error occurred is enough." | Does not check remaining data after the error | Snapshot state before/after and check invariants |
| "Retrying is safe for all 5xx errors." | Server may have committed before dropping the connection | Define retry policies and result lookup mechanisms |

## 10. Practice Exercise

**Scenario:** An API `POST /enrollments` enrolls a student into a class with remaining seats. Business rules require a student to have **at most one valid enrollment** per class; the class must not exceed its capacity. In sequence, the API checks seat availability, creates an enrollment record, decrements remaining seats, and sends an email.

Several situations occur:

1. A student submits an invalid seat count.
2. Two students simultaneously enroll for the **last spot**.
3. Creating the enrollment succeeds, yet decrementing seats fails.
4. The database commits successfully, yet the HTTP response is lost.
5. Confirmation email fails after enrollment succeeds.
6. The client resends the same request with the same idempotency key, and later tries the same key with a different student.

Perform the following:

1. Write the **success postconditions** for enrollment and invariants on capacity and uniqueness.
2. For each situation, state the **observable state**, suitable response, and whether the operation can be retried directly or must be queried.
3. Identify which updates must reside **in the same transaction or conditional update** to keep seat counts and enrollments consistent.
4. Choose where the idempotency key is owned, how results are stored, and how to prevent two requests with the same key from running concurrently.
5. Propose at least **six tests** covering invalid input, duplicate enrollment, last-spot contention, rollback, post-commit timeout, and email resend.

**Self-check hint:** If enrollment and seat decrement are inside an appropriate transaction, errors before commit can roll back DB changes. After commit but before HTTP response, the client needs to **look up by request ID**, not submit a new operation with a new key. Emails can be dispatched via an outbox or durable retry mechanism; an email failure should not automatically erase a completed enrollment unless the contract specifies so. For the last spot, enforce the **availability condition at update time** and a unique constraint in data storage, rather than reading the count and checking with `if` in Java alone.

## 11. Key Takeaways

- **Success postconditions** specify the exact result and allowed side effects upon completion.
- **Failure guarantees** specify which state must remain unchanged, which state may have changed, and how callers should react.
- **Strong guarantee** means state within the committed scope is unchanged after defined errors; **basic guarantee** permits partial changes while preserving invariants.
- **Rollback is bounded** to specific transactions and systems; APIs with side effects outside that boundary need recovery, reconciliation, and idempotency policies.
- **Receiving no response does not prove an operation did not occur.** Unknown state is an outcome that must be designed explicitly.
- **Tests must verify post-failure state**, not merely error codes or exceptions.

A reliable API contract helps callers answer three questions after every call: **what completed, what remains uncertain, and what next step is safe?** When answers are specified and verified, implementation changes are far less likely to introduce hard-to-detect bugs on failure paths.
