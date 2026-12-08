# Race detection test

## Lesson objectives

A race detection test actively constructs concurrent execution schedules to uncover cases where outcomes depend on execution order and violate business rules. In business logic security, the goal is to prove an invalid scenario can occur or verify that protective mechanisms still preserve invariants under that schedule.

A system may handle each request correctly in isolation yet produce two promo uses, two reservations, or a wrong approval decision when requests run concurrently. Merely sending many requests and observing a few HTTP success codes is insufficient to detect or rule out these bugs.

After this lesson, you will be able to:

- Turn business rules into invariants verifiable after contention.
- Construct schedules across read, check, write, and commit using deliberate synchronization points.
- Test across independent transactions and connections with isolated data.
- Distinguish business-layer race testing from in-memory data-race detection.
- Verify responses, durable data, idempotency, and effects outside transactions.
- Spot test patterns that pass even though bugs remain.

## 1. At which layer are we detecting races?

The term race is used for many distinct problems:

| Scope | Example | Evidence to observe |
|---|---|---|
| Memory in one process | Two threads update an unprotected variable | Memory accesses and observed values per memory model |
| Database transactions | Two requests both pass an available-stock check | Read/write schedule, commit outcomes, stored invariants |
| Multiple instances or workers | Two processes both claim authority to process a workflow | Execution authority, durable state, duplicate effects |
| Multi-step workflows | Content changes after check but before approval | Snapshot, version, state, and recorded decisions |
| Asynchronous messaging | Old event arrives after new event | Application order and final state at consumer |

A Java program free of data races on shared variables can still suffer business races between two transactions. Conversely, using `synchronized` in one instance does not protect data when requests are handled by another instance.

Therefore, select tests according to the boundary being protected. In-memory thread analysis tools do not replace integration testing against real databases and business flows.

## 2. Start from invariants, not from thread counts

Suppose one SKU has one available unit. Two users authorized to order simultaneously request reserving one unit.

Policies of the example:

- No restocking, releasing, or canceling reservations during the test.
- Each command requests quantity 1.
- Only reservations in `CONFIRMED` state consume inventory in this model.
- Inventory and reservation writes belong to the same transaction.
- Both commands have distinct idempotency keys, representing two independent intents.

Invariants to verify:

```text
available >= 0
confirmedReservedQuantity <= initialAvailable
available + confirmedReservedQuantity = initialAvailable
```

With `initialAvailable=1`, once both commands finish per contract:

```text
1 command succeeds
1 command is rejected due to out of stock
available = 0
confirmedReservedQuantity = 1
confirmedReservationCount = 1
```

These conditions hold only within the bounded model. If the system also includes per-warehouse stock, pending holds, expirations, or replenishment feeds, expand the equations and data scope accordingly.

Never check only `available >= 0`. A lost update bug can leave `available=0` while creating two reservations—meaning stock is non-negative yet the rule is still broken.

## 3. Construct an execution schedule that exposes the bug

### 3.1. Implementation with a check-then-write gap

An unsafe flow may look like:

```text
begin transaction
    availableSnapshot = SELECT available
    if availableSnapshot >= requestedQuantity:
        INSERT reservation CONFIRMED
        UPDATE inventory
            SET available = availableSnapshot - requestedQuantity
commit
```

Each transaction is atomic with respect to its own changes, yet that does not make checks and updates based on a stale snapshot safe against another transaction.

Concurrent schedule:

| Step | Transaction A | Transaction B | Committed data |
|---|---|---|---|
| 1 | Reads `available=1` | | Stock 1, no reservations |
| 2 | | Reads `available=1` | Stock 1, no reservations |
| 3 | Checks 1 suffices for request 1 | | Unchanged |
| 4 | | Checks 1 suffices for request 1 | Unchanged |
| 5 | Creates reservation A, writes `available=0`, commits | | Stock 0, one reservation |
| 6 | | Creates reservation B, writes `available=0` again, commits | Stock 0, two reservations |

At certain isolation levels or storage designs, one transaction may block or abort instead of both committing. Tests must run against the system's real configuration rather than assuming all engines produce the same outcome.

In configurations permitting the schedule above, a constraint checking only non-negative stock still fails to catch two reservations. The test oracle must verify the relationship between inventory and business effects.

### 3.2. Protective mechanism to verify

One approach is claiming inventory via a conditional update:

```sql
UPDATE inventory
SET available = available - :validatedQuantity,
    version = version + 1
WHERE tenant_id = :authenticatedTenantId
  AND sku_id = :skuId
  AND available >= :validatedQuantity;
```

The server must verify `validatedQuantity > 0`. If the update does not affect exactly one row, do not create a successful reservation. If the update succeeds, creating the reservation, idempotency result, and audit/outbox must stay consistent with that transaction.

Tests do not merely verify the SQL statement appears in code. They must drive two competing intents through the execution path and confirm that only one inventory-consuming effect commits.

## 4. Pick synchronization points matching the gap under test

To reproduce the bug above, ensure both requests read the initial value before allowing them to write. A start gate only helps two threads begin close together; it does not guarantee they reach the dangerous spot together.

Control points can be placed in the test environment:

```text
BEFORE_TRANSACTION
AFTER_SNAPSHOT_READ
BEFORE_ATOMIC_CLAIM
AFTER_CLAIM_BEFORE_DEPENDENT_WRITE
BEFORE_COMMIT
AFTER_COMMIT_BEFORE_RESPONSE
```

Each point serves a different question:

| Control point | Scenario to observe |
|---|---|
| After snapshot read, before write | Two decisions both relying on stale data |
| Before conditional update | Two commands competing for the right to create an effect |
| After root update, before child writes | Does a mid-flight failure roll back completely? |
| Before commit | What do other operations see while the transaction is still open? |
| After commit, before response | Does retry retrieve the old result instead of creating the effect again? |

Control points should be an internal interface or test adapter that is a no-op during normal execution. Never allow users to control hooks, inject delays, or bypass checks via production APIs.

Hooks alter only execution schedule, never business check results. If a hook throws an error or cancels before commit, the transaction must follow normal rollback policy just like any corresponding failure.

### Do not use one schedule for every locking mechanism

If the fix uses `SELECT ... FOR UPDATE`, transaction B may be unable to read because A holds the lock. A barrier requiring both to finish reading before releasing A will deadlock the test itself.

For that mechanism, place the gate before acquiring the lock and let one transaction hold the lock while the other waits. After the winning transaction finishes, verify the other reads the new state or fails per contract.

Never alter production protection mechanisms just to fit a misplaced hook. The test schedule must match the design under verification.

## 5. Prepare the environment so results are meaningful

An integration test must make these factors explicit:

- Each worker uses its own connection, transaction, and persistence context.
- Initial fixtures committed before the two workers start.
- Pool has enough connections for workers and required observation queries.
- Use the database engine and isolation level matching the environment to protect.
- Isolate data by tenant, SKU, or test run so other tests do not interfere.
- Read final outcomes from the authoritative data source using a fresh connection after transactions complete.
- Both actors hold valid permissions in the inventory test case; permission failures must not accidentally substitute for the contention failure under test.
- Idempotency keys of the two competing intents must be distinct.

An in-memory database or mock repository may have different locking behavior from production. They are useful for local logic yet insufficient to draw conclusions about production transaction races.

If a framework wraps the entire test in an uncommitted transaction, workers may not see the fixture. If two calls accidentally share a connection or transaction context, the test also fails to create two independent transactions as intended.

Do not hold unintended locks during setup, such as updating a fixture and waiting for workers before committing setup. In that case, timeouts may stem from test setup rather than the service.

## 6. Java 17 harness controlling a read-then-write schedule

The example below is an orchestration harness for a service with an unlocked snapshot read before claiming inventory. The hook fires after that read and before the effective write. For a version fixed with conditional updates, the snapshot may still serve early checks, yet the inventory-claim decision must live at the atomic write.

If the service has no such read step, use an appropriate seam before the claim operation; do not add a redundant read to production solely to reuse this harness verbatim.

Fixture and service interfaces must wire into the application's real database and transactions. The snippet does not provide schema, datasource, or business implementation.

```java
import java.util.List;
import java.util.UUID;
import java.util.concurrent.ConcurrentLinkedQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public final class ReservationRaceHarness {
    public record Actor(UUID tenantId, UUID userId) {}

    public record Command(
            UUID skuId, int quantity, String idempotencyKey) {}

    public enum Outcome {
        APPLIED, NOT_AVAILABLE
    }

    public record Context(
            Actor actorA, Actor actorB, UUID skuId, int initialAvailable) {}

    public record StoredState(
            int available,
            long confirmedQuantity,
            long confirmedReservations) {}

    public interface RaceProbe {
        void afterSnapshotRead(int observedAvailable) throws Exception;
    }

    public interface ReservationService {
        // Each invocation must run in an independent transaction.
        // Return APPLIED only after commit is confirmed.
        Outcome reserve(Actor actor, Command command, RaceProbe probe)
                throws Exception;
    }

    public interface Fixture {
        Context prepareSingleUnitAndCommit() throws Exception;

        // Read after workers complete, using a fresh connection/context.
        StoredState readFreshCommittedState(Context context) throws Exception;
    }

    private static final class AfterReadGate implements RaceProbe {
        private final CountDownLatch bothRead = new CountDownLatch(2);
        private final CountDownLatch allowWrites = new CountDownLatch(1);
        private final ConcurrentLinkedQueue<Integer> observations =
                new ConcurrentLinkedQueue<>();

        @Override
        public void afterSnapshotRead(int observedAvailable) throws Exception {
            observations.add(observedAvailable);
            bothRead.countDown();
            if (!allowWrites.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Timed out waiting for release");
            }
        }

        boolean awaitBothReads() throws InterruptedException {
            return bothRead.await(5, TimeUnit.SECONDS);
        }

        List<Integer> observedValues() {
            return List.copyOf(observations);
        }

        void releaseWrites() {
            allowWrites.countDown();
        }
    }

    public static void verifyNoOversell(
            Fixture fixture, ReservationService service) throws Exception {
        Context context = fixture.prepareSingleUnitAndCommit();
        require(context.initialAvailable() == 1, "Fixture must contain one unit");

        AfterReadGate gate = new AfterReadGate();
        ExecutorService workers = Executors.newFixedThreadPool(2);

        try {
            Future<Outcome> resultA = workers.submit(() -> service.reserve(
                    context.actorA(),
                    new Command(context.skuId(), 1, "race-intent-A"), gate));
            Future<Outcome> resultB = workers.submit(() -> service.reserve(
                    context.actorB(),
                    new Command(context.skuId(), 1, "race-intent-B"), gate));

            require(gate.awaitBothReads(),
                    "Both requests must reach the intended read checkpoint");
            require(gate.observedValues().equals(List.of(1, 1)),
                    "Both requests must observe the initial unit");

            gate.releaseWrites();

            List<Outcome> outcomes = List.of(
                    resultA.get(10, TimeUnit.SECONDS),
                    resultB.get(10, TimeUnit.SECONDS));

            long applied = outcomes.stream()
                    .filter(value -> value == Outcome.APPLIED).count();
            long rejected = outcomes.stream()
                    .filter(value -> value == Outcome.NOT_AVAILABLE).count();
            require(applied == 1, "Exactly one request must apply");
            require(rejected == 1, "Exactly one request must find no stock");

            StoredState state = fixture.readFreshCommittedState(context);
            require(state.available() == 0, "Available stock must be zero");
            require(state.confirmedQuantity() == 1,
                    "Only one unit may be reserved");
            require(state.confirmedReservations() == 1,
                    "Only one confirmed reservation may exist");
            require(state.available() + state.confirmedQuantity()
                    == context.initialAvailable(), "Conservation must hold");
        } finally {
            // Release workers even if an assertion on the coordinator side fails.
            gate.releaseWrites();
            workers.shutdownNow();
            if (!workers.awaitTermination(5, TimeUnit.SECONDS)) {
                throw new AssertionError("Workers did not terminate safely");
            }
        }
    }

    private static void require(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
```

### Meaning of the conditions in the harness

- The post-read gate ensures both observed the same state, not just started close together.
- Distinct keys prevent idempotency from merging two intents and hiding an inventory bug.
- Exceptions from workers propagate through `Future.get()` and fail the test; never convert arbitrary exceptions into `NOT_AVAILABLE`.
- Success responses may only return after commit. If the service returns early, assertions on final data lose the same meaning.
- Checking reservations alongside stock catches cases with two effects yet a non-negative final balance.
- Timeouts ensure tests terminate; a timeout must never be treated as proof the protection worked.
- Fixtures must allocate a fresh data scope per run because the illustrative keys in code are fixed within that scope.

The harness requires a completion contract of exactly one `APPLIED` and one `NOT_AVAILABLE`. If the system publishes a different outcome—such as a serialization failure retried at an upper layer—use an adapter driving to the final bounded-retry outcome or write assertions matching that contract. Never make tests pass by treating every technical error as a valid business rejection.

Fixtures may be cleaned up only after workers and transactions have finished. If a worker has not stopped, cancel statements or connections per test infrastructure and retain data for diagnostics; never delete data while a worker might still commit.

## 7. What should assertions check?

### 7.1. Responses and durable data must match

A success response where the transaction rolled back is a bug. A failure response where data partially changed is also a bug, unless the contract explicitly reports an uncertain outcome and provides a recovery path.

For each command, correlate:

```text
commandId or idempotency key
returned outcome
reservationId if present
confirmed transaction outcome
business effect records
```

Do not count only `2xx` responses: responses could be in-progress, replays of an old result, or premature successes.

### 7.2. Check audits, idempotency, and outbox per design

If a successful reservation must emit an audit and a durable event, tests must verify those relationships. A rejected transaction must not emit a success event causing consumers to ship goods.

Distinguish outbox records from how many times a consumer is invoked. An event may validly be redelivered, yet the consumer must protect its effects from duplicates. Producer tests and consumer tests have different oracles.

If consumers can delete or move outbox rows while the test reads, control consumer lifecycle or observe an appropriate result store. Never treat zero outbox rows as proof an event never existed.

### 7.3. Checking invariants does not replace full semantics

Valid final state is necessary but insufficient for all schedules. Two responses both claiming a reservation succeeded when only one reservation exists still violate the user contract.

For operations requiring stronger semantics, log start, end, inputs, and outcomes to verify against valid sequential execution orders of the spec. If the contract requires respecting real-time order across non-overlapping operations, the oracle must check that too.

Passing some schedules does not prove all schedules are safe. Combine test evidence with transaction design and storage constraints.

## 8. Schedules to test beyond "two requests start together"

| Controlled schedule | Risk to detect |
|---|---|
| A and B both read before writing | Lost update, check-then-act |
| A claims resource then fails before writing child data | Missing rollback, ghost holds |
| A writes child data then fails before commit | Partial effects or wrong audit |
| A commits but response lost; client retries | Duplicate effect on retry |
| A in progress; B sends same idempotency key | Two executors both run one intent |
| Same key with different payload | Overwriting intent or returning wrong result |
| A reads permission; permission revoked before write | TOCTOU in permissions per system policy |
| A reads draft state; B submits or approves first | State machine bypass |
| A scans file; B replaces content before activation | Applying scan result to wrong version |
| A and B edit different records sharing a limit | Write skew on multi-record invariant |
| Newer event applied before older event | Consumer state regression |

Each schedule must clearly state what is known at synchronization points, which operations may proceed, and which outcomes count as valid. Never use fixed delay sequences as an implicit schedule specification.

## 9. Separate resource contention testing from idempotency testing

These two cases look identical in request count yet test two distinct invariants.

### Case A: two independent intents racing for one resource

```text
Command A: quantity=1, key=K-A
Command B: quantity=1, key=K-B
```

Oracle: do not oversell or over-reserve resources. One operation succeeding does not mean the other is a retry of it.

### Case B: the same intent sent twice

```text
Command A: quantity=1, key=K
Command B: quantity=1, key=K
```

Oracle: only one business effect; responses may be the same final result or an in-progress result per contract. Do not mandate "one succeeds, one out-of-stock", because the second request represents the same intent and may validly receive a replayed success.

Add a case with the same key but different payload. The server must detect the fingerprint mismatch, never pick one payload arbitrarily and treat both requests as the same intent.

Running only Case B lets deduplication pass the inventory test while Case A still oversells. Running only Case A may leave races creating two records with the same idempotency key undetected.

## 10. Testing write skew and aggregate scope

Suppose a project has 100 remaining budget, and two independent vouchers both request reserving 80. Because each voucher has its own version, updating both may not conflict at the individual record level.

The test schedule must ensure:

1. A and B both read the initial committed total before either creates a new commitment.
2. Each writes to its own voucher, without accidentally sharing a lock that unintentionally serializes them.
3. Afterward, the committed total is re-read from durable storage.
4. The total does not exceed the budget and each command outcome matches the contract.

Fixes may use a shared budget root, conditional balance updates, shared resource locks, or appropriate isolation mechanisms. Tests must exercise creation paths as well as updates, imports, and background tasks touching the same invariant.

A test modifying only the same single row cannot prove the system prevents write skew across different rows.

## 11. From one instance to multiple instances and multiple systems

### 11.1. Detecting locks effective only in memory

A service can pass a two-thread test because it uses an in-process mutex. If production runs multiple instances, test two requests across independent instances pointing to the same authoritative data source.

Never let a router send both requests to the same instance and conclude local locks protect the whole system. Record the handling instance in test diagnostics if schedule verification requires it.

### 11.2. Testing execution authority expiration

For workers using leases, construct the schedule:

```text
A receives lease and pauses.
Lease expires.
B receives new authority and executes.
A resumes with old authority.
```

The oracle must stop the old executor from producing invalid effects. Verifying that a distributed lock once existed is insufficient; verify how stale execution authority is rejected or effects deduplicated at the write target.

### 11.3. Testing boundaries lacking a shared transaction

If reserving in a database while calling an external service to create an effect, the database transaction does not automatically roll back that service. Tests must model failures before and after each boundary along with corresponding idempotency, outbox, or compensation protocols.

Never assume "calling twice with the same key" is automatically safe if the external system does not enforce that deduplication semantics.

## 12. Test patterns prone to false passes

| Test pattern | What can be missed | How to improve |
|---|---|---|
| Sending two requests sequentially | No contention window | Use independent workers and gate at the right point |
| Placing only a start gate | One request can read and commit before the other | Control after read or before the contested operation |
| Using `sleep` hoping threads collide | Machine-speed dependent, flaky | Use latches, barriers, or state confirmation signals |
| Sharing one connection | May fail to create two independent transactions | Give each worker its own connection |
| Single-connection pool | Requests serialize before the section under test | Provision sufficient resources and verify workers hit checkpoints |
| Using the same idempotency key for two intents | Deduplication masks resource-contention bugs | Separate independent cases from retry cases |
| Checking only non-negative stock | Two reservations can exist even with non-negative balance | Verify conservation equation and effect ledger |
| Swallowing exceptions as rejections | Implementation errors counted as successful protection | Classify errors; let unexpected exceptions fail the test |
| Reading results via cache or old transaction | Observed data does not reflect final state | Fresh read from authoritative source after workers finish |
| Testing only one API | Imports or background jobs still bypass protections | Cover a matrix of execution paths sharing the invariant |
| Two threads in one instance | Local mutex makes test pass | Add multi-instance cases when architecture requires |
| Cleaning fixtures while workers run | Workers commit against deleted or reused data | Stop and confirm completion before cleanup |

Timeouts, deadlocks, and starvation also need analysis. A test ending in timeout does not prove the invariant broke, yet must not be marked passing simply because no corrupt data appeared. Distinguish test coordination bugs from system liveness issues.

## 13. Checking oracle sensitivity

A trustworthy test suite must be able to fail when the corresponding protection is missing.

In an isolated test environment, use a control implementation intentionally keeping a read-then-write gap, or a variant omitting the resource-claim condition. With a single-unit fixture and post-read gate, the oracle must detect two effects or mismatched outcomes.

Then, the protected implementation must hold invariants under schedules matching its design. Never force every implementation to use the exact same hook location if doing so conflicts with its locking model.

This control check catches tests that only exercise paths never reaching the dangerous section, fixtures unintentionally serializing requests, or overly weak assertions.

Never disable protections in production to test sensitivity. Never expose schedule-breaking, lock-skipping, or check-skipping endpoints to user flows.

## 14. Stress tests supplementing controlled schedules

Gated tests reproduce a specific schedule. Stress tests broaden request counts, actors, resources, and schedules to uncover unanticipated cases.

A supplementary strategy can include:

- Repeating controlled two-transaction schedules to ensure fixes do not regress.
- Running many intents on the same SKU to increase contention.
- Running across many SKUs to detect overly broad locks or unnecessary contention.
- Combining reservation creation, cancellation, and expiration under a fuller invariant model.
- Logging seeds, command IDs, checkpoint timestamps, and outcomes to aid reproduction.

Stress tests need bounded duration, data volume, and environment scope. A few clean runs do not prove all schedules are safe; throwing massive request volume also does not replace controlling the exact check-then-use window.

If stress testing reveals a failing schedule, minimize it into a regression case with minimal operations and clear synchronization points. The goal is preserving deterministic reproduction evidence, not just keeping a flaky failure rate.

## 15. Evidence to preserve when a test fails

A useful report should record:

```text
Invariant: total confirmed reservations must not exceed initial stock
Fixture: one unit, no releases or replenishments
Environment: engine, isolation, instance count, relevant pool config
Schedule: A reads 1; B reads 1; gate released; A/B perform writes
Command results: identifier and outcome of each command
Final data: available, total quantity, reservation count
Traces: transactions, audit/outbox, and relevant technical errors
```

Do not log tokens, passwords, real customer data, or full sensitive payloads merely to pad report detail. Use synthetic fixtures and correlation IDs in controlled environments.

Clearly distinguish "reproduced invariant violation", "unclassified technical failure", and "timeout because checkpoint not reached". These three outcomes require different handling.

Once fixed, reports should specify which invariant is protected, the transaction boundary, and which write paths participate. A change that merely slows tests down so bugs appear less often is not a trustworthy fix.

## 16. Applying to another business rule

To design a new race detection test:

1. Write invariants over durable data and accurately define which states count toward them.
2. Pick at least two intents valid individually yet capable of contending when run concurrently.
3. Identify read, check, write, commit, and response boundaries to control.
4. Build committed fixtures with clear permission context, idempotency, and isolated data.
5. Use independent connections and transactions, with timeouts and clean worker shutdown.
6. Verify each command outcome alongside final state, audit, and related effects per contract.
7. Confirm oracle sensitivity using a control in a test environment and keep a concise regression schedule.

A race detection test has value when it turns a contention hypothesis into an execution schedule and observable outcomes. Combining controlled schedules, properly scoped invariants, and suitable storage constraints uncovers abuse paths that sequential testing routinely misses.
