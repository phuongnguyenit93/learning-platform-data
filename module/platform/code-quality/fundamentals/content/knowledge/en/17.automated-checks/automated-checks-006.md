# Automated Testing and Runtime Checks

## 1. A reliable system needs evidence before and during operation

A feature can pass every unit test yet still encounter malformed data, external service timeouts, configuration mistakes, or two concurrent requests updating the same resource in production. Conversely, a system rich in logs, metrics, and alerts can still ship a simple logic bug if no automated tests protect business rules.

In the `CODE_QUALITY_FUNDAMENTALS` module, we examine **the properties that determine whether source code is reliable, understandable, and easy to change**. Belonging to the **Automated Checks** chapter, this lesson clarifies two complementary mechanisms:

- **Automated testing:** running designed scenarios in a controlled environment to verify behavior before release or after code changes.
- **Runtime checks:** checking data, state, resource limits, and operational signals while software is actively executing—thereby preventing invalid states, detecting failures, or triggering deliberate handling.

Example with an inventory reservation feature:

- A **unit test** confirms quantity `0` is rejected without calling the repository.
- An **integration test** confirms two concurrent transactions reserving the same item cannot drive available stock negative in a real database.
- A **runtime validation** rejects negative quantities sent by clients on every execution, not just in tests.
- A **database constraint** prevents negative inventory updates even under concurrent requests.
- A **metric/alert** detects a sudden spike in reservation failures after release.

These mechanisms answer different questions. Do not treat "unit tests pass" as a guarantee for concurrency; nor treat "runtime checks exist" as a reason to skip testing.

After this lesson, you will be able to distinguish testing layers from runtime guards, pick where to enforce contracts and invariants, write Java 17/JUnit 5 examples, classify failures when checks fail, design useful health checks and alerts, and avoid unnecessary overhead or false confidence from automation.

## 2. Distinguishing testing and runtime checks

| Aspect | Automated testing | Runtime checks |
| --- | --- | --- |
| **Timing** | Local, CI, pre-release, scheduled runs, or dedicated test environments | During request handling, background jobs, adapters, databases, or monitoring |
| **Inputs** | Deliberately chosen fixtures and scenarios | Inputs and states arising from real operation |
| **Goal** | Catch deviations before broad release | Prevent, detect, or limit consequences of abnormal states |
| **On failure** | Test fails, pipeline blocks change or emits report | Return error, roll back transaction, reject action, record signal, or trigger recovery |
| **Strength** | Verifies hard-to-reproduce paths with fixed data, repeatable after edits | Protects against data and situations absent from tests |
| **Limitation** | Covers only defined scenarios, environments, and assertions | May detect late, add overhead, or cause side effects if misdesigned |

**Testing does not replace runtime checks.** Tests verify validation works on selected cases; validation must still run when real users send bad data.

**Runtime checks do not replace testing.** A runtime condition may be written wrongly, miss branches, or surface wrong errors; tests help prove it upholds the contract on important cases.

Think of them as two rings of defense:

```mermaid
flowchart TD
    A[Define contracts and invariants] --> B[Pre-release automated testing]
    B --> C{Evidence meets criteria?}
    C -->|No| D[Fix code / fix tests / clarify contract]
    D --> B
    C -->|Yes| E[Controlled deployment]
    E --> F[Runtime validation and invariant checks]
    F --> G[Metrics, logs, traces, and health]
    G --> H{Violation signals or incidents?}
    H -->|Yes| I[Limit impact, alert, investigate, recover]
    I --> J[Create regression test once bug confirmed]
    J --> B
    H -->|No| K[Continue observing and improving]
```

This diagram is a learning model; it does not imply every runtime finding automatically yields a test. A production incident may require investigation to identify the broken rule and safe reproduction conditions.

## 3. How automated testing layers complement each other

### 3.1. Unit tests: protecting small rules and boundary conditions

Unit tests suit logic with clear inputs and outputs: pricing, deadline checks, state selection, quantity checks. They typically use fixed data, run fast, and need no real network or database.

Examples worth protecting: `quantity > 0`, whether a policy remains active right at the deadline, and what is returned when data is not found.

A passing unit test only proves those assertions **under the tested conditions**, not that the database persists transactions properly.

### 3.2. Contract tests: do both sides share the same contract?

If a service calls a payment gateway or repository, contract tests verify key assumptions between caller and provider: request/response formats, error types, nullability, not-found states, and version compatibility.

For example, a repository promises to return `Optional.empty()` when a record does not exist, yet **throw an error** when the database is unavailable. If the adapter instead returns empty on timeout, business code could mistake an outage for a normal missing record. Test the adapter or integration contract directly.

### 3.3. Integration tests: real transactions and component interactions

Integration tests check where multiple units join: transactions, unique constraints, serialization/deserialization, schemas, queues, and adapters. Use test environments with isolated data; avoid side effects on real customers or live systems.

For instance, test that a conditional inventory-decrement statement and database constraint prevent negative stock under contending transactions.

### 3.4. End-to-end tests: complete value paths

End-to-end tests traverse critical user steps, such as create order → reserve inventory → test payment → receive confirmation. They prove connectivity across components in **a specific environment**, though they are often slower and harder to diagnose when failing.

Do not turn every edge case into an E2E test when a unit test exposes the bug cleanly. Conversely, do not rely solely on mocks for bugs tied to real transactions.

### 3.5. Failure, concurrency, and performance tests

Certain risks appear only under timeouts, restarts, large datasets, or concurrency. Such tests need fault injection, synchronized requests, and assertions **on final invariants**, rather than merely counting calls to a mock.

| Layer | Core question | What it does not prove on its own |
| --- | --- | --- |
| Unit | Is the rule right for defined inputs? | Real DB, network, and concurrency |
| Contract | Do both sides agree on schema/error behavior? | All inputs and all business flows |
| Integration | Do components and transactions work together properly? | Full user experience |
| End-to-end | Does the key flow work in the test environment? | Every branch and every edge case |
| Failure/concurrency | Do invariants hold under modeled risk scenarios? | Every distributed execution schedule |
| Performance | Does it meet defined load and resource targets? | Business correctness if assertions are missing |

## 4. Runtime checks must sit at the right boundary

Runtime checks take many forms. Not every check belongs in a Java method; sometimes database constraints, gateway validation, or health monitors fit better.

### 4.1. Input validation

When requests cross the application boundary, validate properties that cannot be trusted by default: required fields, formats, numeric ranges, payload sizes, and permissions. Data types whose constructors enforce invariants help avoid passing invalid objects deeper into the system.

Example:

```java
public record ReservationCommand(String sku, int quantity, String requestId) {
    public ReservationCommand {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("sku must not be blank");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        if (requestId == null || requestId.isBlank()) {
            throw new IllegalArgumentException("requestId must not be blank");
        }
    }
}
```

In Java, a `record`'s compact constructor validates parameters before assigning fields. Constructing `ReservationCommand` with an invalid quantity throws immediately rather than passing a negative quantity to the repository.

**Data validation is not authorization.** A valid `sku` does not prove the user is allowed to reserve that SKU; separate authentication and authorization boundaries are needed per contract.

### 4.2. Domain invariants

Invariants are conditions that must hold across state transitions. Examples:

- Available stock is non-negative.
- One `requestId` must not map to two different business requests when used for deduplication.
- A cancelled order must not transition to shipped via an unauthorized update path.
- Payment totals must not be negative and monetary components must share the same currency per contract.

A Java `if` blocks some cases, yet for **shared state and concurrency**, invariants typically need protection via database transactions/constraints or appropriate synchronization. Checking a value before writing and writing afterward, if non-atomic, suffers from race conditions.

### 4.3. Output and dependency contract checks

A service may receive data from an adapter that it **must not blindly trust**, even when the interface is strongly typed. Checking for `null` or inconsistent states at boundaries catches integration bugs early.

For instance, if a gateway returns "reserved" without a reservation ID, the caller should not report success. Raise a contract error instead of inventing a dummy ID.

### 4.4. Startup configuration checks

An application configured with a negative timeout, empty URL, or zero thread limit should fail before serving traffic. That is a useful form of **fail fast**: halt startup or mark not ready, rather than processing partial requests and failing obscurely.

Avoid packing unused config keys into speculative guards that make startup brittle without addressing real risks.

### 4.5. Resource limit checks

Capping items per request, external service timeouts, file sizes, connection counts, or queue depths prevents uncontrolled resource exhaustion. This protects reliability, not just performance.

Choose thresholds backed by requirements and load evidence; setting them too low makes runtime checks **reject valid requests**. Monitor rejection rates when adjusting limits.

## 5. Java 17 example: contracts, runtime guards, and typed results

Suppose a reservation system enforces these rules confirmed **for this lesson**:

1. SKU and request ID must not be blank; quantity must be positive.
2. When reserved or already processed earlier, a reservation ID must be present.
3. When out of stock, never return a reservation ID as if succeeded.
4. The repository contract `reserveAtomically` owns atomic stock updates and deduplication; this promise must be genuinely implemented, not merely named.
5. Data access failures must not be converted into `OUT_OF_STOCK`; timeouts may create an indeterminate state requiring further integration design.

The example below focuses on **checks enforceable directly at runtime**. Place code in `ReservationService.java`:

```java
import java.util.Objects;

public final class ReservationService {
    public record ReservationCommand(
            String sku,
            int quantity,
            String requestId) {

        public ReservationCommand {
            if (sku == null || sku.isBlank()) {
                throw new IllegalArgumentException("sku must not be blank");
            }
            if (quantity <= 0) {
                throw new IllegalArgumentException("quantity must be positive");
            }
            if (requestId == null || requestId.isBlank()) {
                throw new IllegalArgumentException("requestId must not be blank");
            }
        }
    }

    public enum ReservationStatus {
        RESERVED,
        ALREADY_RESERVED,
        OUT_OF_STOCK
    }

    public record ReservationResult(
            ReservationStatus status,
            String reservationId) {

        public ReservationResult {
            Objects.requireNonNull(status, "status");

            boolean hasId =
                    reservationId != null && !reservationId.isBlank();

            if (status == ReservationStatus.OUT_OF_STOCK && reservationId != null) {
                throw new IllegalArgumentException(
                        "OUT_OF_STOCK must not have reservationId");
            }
            if (status != ReservationStatus.OUT_OF_STOCK && !hasId) {
                throw new IllegalArgumentException(
                        "Successful reservation requires reservationId");
            }
        }
    }

    public interface InventoryStore {
        // Implementations must update stock atomically and handle duplicate requestId.
        // System errors must not be disguised as OUT_OF_STOCK.
        ReservationResult reserveAtomically(ReservationCommand command);
    }

    private final InventoryStore store;

    public ReservationService(InventoryStore store) {
        this.store = Objects.requireNonNull(store, "store");
    }

    public ReservationResult reserve(ReservationCommand command) {
        Objects.requireNonNull(command, "command");

        // Do not claim success when a dependency breaks the return contract.
        return Objects.requireNonNull(
                store.reserveAtomically(command), "reservation result");
    }
}
```

### 5.1. Which checks actually run?

- **Input validation:** `ReservationCommand` cannot be constructed with quantity `0` or blank IDs.
- **Result consistency check:** `ReservationResult` only permits status and reservation ID combinations obeying the defined rules.
- **Dependency boundary check:** `ReservationService` refuses to treat a `null` returned by the store as a valid result.
- **Separating shared-state management:** the `InventoryStore` interface clarifies the contract, though it does not itself implement transactions or unique locks.

When a runtime check fails, the system throws an exception rather than returning an apparent success. In a real application, the HTTP/message consumer layer must **map input errors** to appropriate responses and **implementation/infrastructure errors** to traceable internal errors without exposing sensitive details to clients.

### 5.2. Important guarantees the example does NOT provide by itself

Do not mistake the method name `reserveAtomically` for proof of atomicity. An implementation doing only:

```java
int stock = readStock(sku);
if (stock >= quantity) {
    writeStock(sku, stock - quantity);
}
```

can fail when two threads read the same stale value. Protecting the "non-negative stock" invariant may require **conditional updates**, transactions, and database constraints. Deduplicating by `requestId` also requires durable storage, checking identical payload against the same key, and handling concurrent contention.

The `readStock` and `writeStock` calls above only illustrate an anti-pattern; they are not methods defined in `ReservationService`.

## 6. Java/JUnit tests for the runtime checks themselves

A runtime guard can be coded wrongly. Therefore, test not only happy paths, but also forbidden inputs and results. The JUnit 5 example below assumes `ReservationService` from section 5.

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class ReservationServiceTest {
    @Test
    void rejectsZeroQuantityBeforeInvokingStore() {
        AtomicInteger storeCalls = new AtomicInteger();
        ReservationService.InventoryStore store = command -> {
            storeCalls.incrementAndGet();
            return new ReservationService.ReservationResult(
                    ReservationService.ReservationStatus.RESERVED, "r-1");
        };
        ReservationService service = new ReservationService(store);

        assertThrows(IllegalArgumentException.class, () -> {
            var command = new ReservationService.ReservationCommand(
                    "sku-1", 0, "req-1");
            service.reserve(command);
        });

        assertEquals(0, storeCalls.get());
    }

    @Test
    void acceptsReservedResultWithId() {
        var command = new ReservationService.ReservationCommand(
                "sku-1", 2, "req-2");
        ReservationService.InventoryStore store = ignored ->
                new ReservationService.ReservationResult(
                        ReservationService.ReservationStatus.RESERVED, "r-2");

        var service = new ReservationService(store);
        var result = service.reserve(command);

        assertEquals(ReservationService.ReservationStatus.RESERVED,
                result.status());
        assertEquals("r-2", result.reservationId());
    }

    @Test
    void rejectsSuccessWithoutReservationId() {
        assertThrows(IllegalArgumentException.class, () ->
                new ReservationService.ReservationResult(
                        ReservationService.ReservationStatus.RESERVED, null));
    }

    @Test
    void rejectsOutOfStockWithReservationId() {
        assertThrows(IllegalArgumentException.class, () ->
                new ReservationService.ReservationResult(
                        ReservationService.ReservationStatus.OUT_OF_STOCK, "r-3"));
    }

    @Test
    void acceptsOutOfStockWithoutReservationId() {
        var result = new ReservationService.ReservationResult(
                ReservationService.ReservationStatus.OUT_OF_STOCK, null);

        assertEquals(ReservationService.ReservationStatus.OUT_OF_STOCK,
                result.status());
        assertNull(result.reservationId());
    }

    @Test
    void rejectsNullStoreResultInsteadOfClaimingSuccess() {
        var command = new ReservationService.ReservationCommand(
                "sku-1", 1, "req-4");
        ReservationService.InventoryStore brokenStore = ignored -> null;

        var service = new ReservationService(brokenStore);

        assertThrows(NullPointerException.class,
                () -> service.reserve(command));
    }

    @Test
    void preservesInfrastructureFailureSignal() {
        var command = new ReservationService.ReservationCommand(
                "sku-1", 1, "req-5");
        ReservationService.InventoryStore unavailableStore = ignored -> {
            throw new IllegalStateException("database unavailable");
        };
        var service = new ReservationService(unavailableStore);

        assertThrows(IllegalStateException.class,
                () -> service.reserve(command));
    }
}
```

When reading tests, distinguish:

- `rejectsZeroQuantityBeforeInvokingStore` proves **an invalid object is blocked before calling the store** in that test case.
- `rejectsSuccessWithoutReservationId` and `rejectsOutOfStockWithReservationId` verify invalid result combinations.
- `preservesInfrastructureFailureSignal` confirms the service **does not mask infrastructure failures as out-of-stock**.
- None of these tests verify that a real database prevents negative inventory or handles idempotency across restarts. To prove that within testable scope, write integration/concurrency/failure tests against real adapters and storage.

### 6.1. A failure can still occur after passing a runtime check

A `ReservationCommand` valid at construction time does not mean stock will still be available 200 milliseconds later. Conditions that can change in a concurrent system **must not be protected by reading and checking in Java before writing later**.

Shared-data invariants must be checked/updated atomically at the appropriate storage boundary. Unit tests on input guards and integration tests on invariants are both vital, with distinct scopes.

## 7. Java `assert` does not replace mandatory validation or invariants

Java provides the `assert` keyword:

```java
assert quantity > 0 : "quantity must be positive";
```

However, Java assertions can be **disabled by default** and are only active when running the JVM with the appropriate option (such as `-ea`). Therefore, never use `assert` to check untrusted inputs, access permissions, monetary values, or invariants that production **must enforce**.

Comparison:

```java
// Unsuitable for mandatory validation in a public API:
assert requestId != null;

// Enforced regardless of assertion flags:
Objects.requireNonNull(requestId, "requestId");

// Suitable for confirmed quantity constraint:
if (quantity <= 0) {
    throw new IllegalArgumentException("quantity must be positive");
}
```

**When is `assert` useful?** It can check internal assumptions in development and tests where disabling assertions does not drop mandatory protection. If a condition is critical and violating it has operational impact, use always-on checks or stronger invariant enforcement.

Never rely on side effects inside an `assert` expression, because the expression is not evaluated when assertions are disabled.

## 8. When a runtime check fails: react according to error semantics

A solid system does not just detect errors; it **reacts with the right semantics**.

| Situation | Potentially appropriate reaction | What to avoid |
| --- | --- | --- |
| Request missing SKU or `quantity <= 0` | Reject input, log safe validation error | Calling DB first and failing later |
| Insufficient stock per atomic check | Business result `OUT_OF_STOCK` | Treating every DB error as out of stock |
| Gateway returns contradictory status/ID combination | Report internal contract error, do not claim success | Filling in a fake ID or swallowing the error |
| DB unavailable | Return transient failure per contract, monitor, apply bounded retries | Infinite retries or flagging the customer wrongly |
| Timeout on side-effecting command | Indeterminate state if appropriate, query/reconcile via stable key | Concluding with certainty the transaction never ran |
| Request rate exceeds limit | Deliberately reject or throttle | Accepting unbounded work until OOM |
| Stored data violates invariant | Stop or isolate the dangerous write path, alert/investigate by severity | Silently overwriting data and erasing evidence |
| Optional dependency temporarily down | Degrade gracefully or fallback if contract allows | Serving stale/wrong data where consistency is required |

Choosing HTTP status codes, exceptions, or typed results depends on the specific API. An `IllegalArgumentException` in Java may map to a client error when caused by bad user input; **do not** blindly treat every `IllegalArgumentException` regardless of origin as a client error, since it can also stem from internal bugs.

### 8.1. Fail fast and graceful degradation do not conflict

**Fail fast** fits when continuing risks corrupting data, such as missing required config or inconsistent payment results. **Graceful degradation** fits when reduced functionality still honors the contract, such as hiding product recommendations when the recommender service is down.

Do not apply fallbacks blindly. A payment system can tolerate hiding recommendations, yet must never default to "paid" when the gateway stops responding.

## 9. Application health and readiness checks

Automated health checks tell deployment platforms or operators whether an instance should keep receiving traffic or needs attention. Different check types carry distinct meanings.

| Type | Question | Typical behavior to design |
| --- | --- | --- |
| **Liveness** | Is the process still alive, or wedged beyond recovery? | Avoid unnecessary dependencies on external DB/HTTP to prevent cascading restart loops during shared outages |
| **Readiness** | Can this instance currently accept and process requests per contract? | May refuse traffic while initializing or when essential dependencies are unavailable |
| **Startup** | Has the application finished a long initialization phase? | Avoid mistaking slow startup for a dead process |
| **Synthetic/business check** | Is a critical business flow actually working? | Run within controlled scope, avoiding unintended real transactions or side effects |

If a liveness probe always queries the database, a brief shared DB outage can cause fleets of instances to restart simultaneously and hinder recovery. Meanwhile, readiness may inspect **essential dependencies needed to serve requests**, using sensible timeouts and caching so probes do not overload a struggling dependency.

A probe returning HTTP 200 only says **the conditions checked by that probe** passed. It does not prove every business flow and external call is healthy. For multi-feature systems, monitor SLIs or suitable synthetic checks too.

### 9.1. Do not trigger dangerous side effects from health checks

A health check must never execute real money transfers, real orders, or uncleaned production records. If write-path probing is needed, use isolated test accounts/resources with clear cleanup rules.

### 9.2. Connect health to recovery strategies

Failing readiness can remove an instance from load balancing; that does not mean queued messages finished processing or in-flight transactions can be dropped. Account for graceful shutdown, draining, retries, and idempotency matching the real architecture.

## 10. Checks via metrics, logs, traces, and alerts

Runtime checks also operate **outside the critical request path** via automated observability. A Java guard rejects bad requests; metrics show a spike in bad requests; tracing pinpoints which dependency slowed down; alerts notify someone able to act.

### 10.1. Pick signals tied to impact

For inventory reservation, you might measure:

- Rates of `RESERVED`, `ALREADY_RESERVED`, and `OUT_OF_STOCK` outcomes by endpoint or operation type.
- Repository exception rates, timeouts, and result-contract errors.
- p95/p99 latency of reservation requests at meaningful load.
- Connection pool wait times, queue depth, and related resources.
- Count of requests sitting in indeterminate state needing reconciliation, **if the system models that state**.
- Detected data-invariant violations, if safely observable.

Do not automatically treat `OUT_OF_STOCK` results as operational outages: that can be normal business behavior. Similarly, one client's input errors do not mean the server is down, though a sudden spike can signal a client bug or contract drift.

### 10.2. Every good signal needs a corresponding action

| Signal | Investigation or handling action | Common trap |
| --- | --- | --- |
| p95 latency rises at peak | Inspect DB, queues, CPU, GC, traces | Looking only at averages and ignoring the tail |
| Repository errors increase | Inspect connectivity, DB, config, recent rollouts | Grouping with `NOT_FOUND` and masking the signal |
| Unreconciled operations climb | Inspect reconciliation queue and durable state | Blind retries causing duplicate side effects |
| Many instances fail readiness | Inspect shared dependencies and rollouts | Mass restarts worsening an outage |
| Invariant violation | Halt or restrict affected write path, preserve evidence | Silently patching data before investigating |
| High rate-limited request ratio | Check load, client behavior, and protection thresholds | Immediately raising limits and exhausting RAM |

Set alerts based on **user impact or operational commitments**, such as SLO/burn rate, rather than paging on every single normal request error. Noisy or perpetually false alerts erode team responsiveness.

### 10.3. Sensitive data and cardinality

Logs need enough context for tracing without recording passwords, tokens, or sensitive payment payloads. In metrics, avoid using `requestId`, email, or customer ID as **high-cardinality labels**. Use normalized endpoint names, outcome categories, or stable error codes; keep correlation IDs in logs/traces under applicable security policies.

## 11. Runtime checks have cost and can become failure sources

Adding guards and observability is not free. Some checks run per request, while others belong at startup or on schedules; poor placement hurts latency or widens blast radius.

### 11.1. Do not call external dependencies for local invariants

Checking `quantity > 0` is cheap. Calling three external services on every request just to "be sure the system is healthy" raises latency, adds coupling, and spreads shared failures.

Place checks **where data is owned and enough information exists** to conclude: local validation at request boundaries, transactional invariants in the database, health checks in deployment infrastructure, and alerts in observability systems.

### 11.2. Avoid turning minor operational failures into total outages

If an optional component like product recommendations fails, readiness configuration should not automatically stop the entire application from accepting checkout payments, unless that dependency is truly critical per contract.

Conversely, if transaction persistence is down, the application must not pretend to be ready for critical writes merely to keep a dashboard green.

### 11.3. Balance monitoring granularity

- Logging every loop iteration can flood storage.
- Tracing entire requests with every raw field creates overhead and privacy risk.
- Too many unowned alerts breed alert fatigue.
- Overly frequent probes strain a weakened dependency.
- Checks running inside long transactions extend data locks.

Measure instrumentation cost under realistic workloads; choose sampling, thresholds, or periodic checks with justification, while keeping mandatory data protections intact.

## 12. Common pitfalls when combining tests and runtime checks

| Pitfall | Why it is dangerous | How to improve |
| --- | --- | --- |
| "Unit tests are green so validation isn't needed" | Production data can fall outside test fixtures | Keep mandatory validation at runtime boundaries |
| Using `assert` to protect input data | Assertions can be disabled | `if`/exceptions, type invariants, or constraints |
| Checking stock then updating separately | Race condition between read and write | Atomic operations / transactions / constraints |
| Catching all exceptions and returning business status | Hides DB outages as out-of-stock | Classify errors and preserve true state |
| Green mock tests mean queue durability works | Mocks do not run real protocols | Contract/integration/failure tests for adapters |
| Every probe hits the database | Shared dependency outage causes mass restarts | Separate liveness and readiness, proper timeouts |
| Logging only "operation failed" | Insufficient context for triage | Correlation IDs, error categories, safe step context |
| Alerting on every minor error | Alert fatigue, real signals buried | Alerts tied to SLOs and concrete actions |
| Runtime checks driven by implicit config | Different environments behave differently | Typed configuration, validation, and documentation |
| Tests asserting internal method call counts | Valid refactoring makes tests brittle | Assert meaningful outcomes and side effects |
| Testing only "no error thrown" | Wrong successful responses still pass | Assert data values, invariants, and commit points |
| Increasing retries after every timeout | Can duplicate side effects | Idempotency, reconciliation, bounded retries with backoff |

Any tool or check must answer: **which contract does it protect, what can it detect, and what can it not conclude?**

## 13. Risk-based check design workflow

### Step 1 — Identify contracts and violation consequences

Start with what matters most: accurate amounts, non-negative stock, no data leaks, no duplicate notifications, no lost critical events. Document preconditions, outcomes, and invariants clearly.

### Step 2 — Choose where authority exists to verify

A service can validate request shapes. A database can enforce consistency constraints across concurrent transactions. A gateway can confirm acceptance. Monitoring tracks error rates. **Never place a check where it lacks the information to decide.**

### Step 3 — Write tests for valid and invalid behavior

Add tests for boundary cases, invalid inputs, contract-violating dependency responses, and known failure modes. When testing concurrency or durability risks, pick the right integration tier rather than relying solely on fakes.

### Step 4 — Implement real runtime checks with deterministic reactions

Specify whether a failed check aborts the action, returns an error, rolls back, enters pending reconciliation, or emits an alert. Never "log and continue" if the broken condition can corrupt data.

### Step 5 — Design observability signals

For issues unpreventable entirely at request time, add metrics, traces, alerts, and runbooks. Separate normal business outcomes from infrastructure failures.

### Step 6 — Check cost and failure modes of the checks themselves

Check whether runtime guards add excessive latency, whether alerts misfire, whether health probes cascade outages, and whether resource caps accidentally block valid traffic.

### Step 7 — Release and feed real incidents into regression tests

After rollout, compare key metrics, check invariants, and inspect indeterminate states. When a real bug is confirmed, add a reproducible test to prevent recurrence in future edits.

```mermaid
flowchart TD
    A[Identify contracts and invariants] --> B[Analyze consequences of violations]
    B --> C[Select proper runtime guard boundaries]
    C --> D[Write unit/contract/integration tests]
    D --> E[Define reaction on guard failure]
    E --> F[Set up operational signals and runbooks]
    F --> G[Measure overhead, false alarms, protection scope]
    G --> H[Deploy and monitor]
    H --> I{Confirmed bug surfaced?}
    I -->|Yes| J[Reproduce and add regression test]
    J --> D
    I -->|No| K[Re-evaluate when context changes]
```

## 14. Applying in CI and live runtime environments

Some checks belong early in development; others only make sense while the service is running.

| Stage | Checks to consider | Outcome on failure |
| --- | --- | --- |
| Local pre-commit | Formatter, compile, relevant unit tests | Developer fixes before opening PR |
| Pull request / CI | Unit, static analysis, suitable contract/integration tests | Block merge per policy |
| Pre-rollout | Smoke tests, migration tests, artifact/config validation | Hold release of non-compliant build |
| Instance startup | Minimal config and dependency initialization | Fail fast or stay unready |
| Request runtime | Validation, authorization, boundary invariants, timeouts | Reject, roll back, or return proper state |
| Ongoing runtime | Readiness/liveness, metrics, logs, traces, alerts | Drain traffic, investigate, contain impact |
| Post-release | Canary metrics, business outcomes, new errors, rollback criteria | Halt rollout or controlled rollback |

A pipeline full of tests does not guarantee deployment configuration is right; an instance reporting ready does not prove code is business-correct. Thus, build a **multi-stage evidence chain** with clear scope and accountability.

### 14.1. Reducing drift between test and production

- Pin appropriate JDK, dependency, and test configurations.
- Use `Clock.fixed` or explicit timestamps in unit tests; avoid default timezones when business rules specify exact zones.
- Keep contract tests for schemas and APIs actually used by live client versions.
- For databases, test constraints/transactions against a matching engine and realistic conditions when invariants depend on them.
- Never use real customer accounts/data to test sending emails or payments.
- Verify rollout results on critical business journeys, not solely a `/health` endpoint returning 200.

### 14.2. Do not auto-"fix" dangerous data when checks fail

A job detecting negative stock must not blindly reset `stock = 0` while ignoring the corrupting transactions. Auto-patching can break reconciliation and hide root causes. For high-impact data, preserve evidence, identify owners, and follow approved recovery procedures.

## 15. Review checklist

When reviewing code with runtime checks and automated tests, ask:

1. **Which contract is being protected?** Are inputs, outcomes, and invariants clearly expressed?
2. **Is each check at the right boundary?** Service, transaction, database, adapter, ingress, or monitoring?
3. **Which scenarios have tests?** Happy path, boundaries, bad inputs, dependency errors, timeouts, concurrency?
4. **Do tests fail for the right reason?** Do assertions verify meaningful values rather than merely non-null?
5. **Is runtime validation always active?** Was Java `assert` accidentally used for a mandatory condition?
6. **How is concurrent data protected?** Are real transactions, conditional updates, or constraints present?
7. **Is failure handling semantically right?** Are infrastructure errors disguised as business outcomes?
8. **Are commitment points clear?** Are "accepted," "durably saved," and "completed" ever confused?
9. **Are incidents observable?** Are metrics, logs, traces, alerts, and runbooks actionable?
10. **Are liveness and readiness properly separated?** Do probes worsen shared dependency outages?
11. **Is sensitive data leaking?** Do logs or metric tags carry unnecessary tokens or personal IDs?
12. **Was overhead evaluated?** Is an expensive check running on every request?
13. **Are real adapters tested?** Do fakes/unit tests leave critical gaps?
14. **Is there a rollback/recovery path?** How are production violations reconciled and resolved?
15. **When requirements change, are checks and tests updated together?** Avoid leaving guards/assertions enforcing an outdated contract.

## 16. Practice exercises

### Exercise 1 — Unit tests pass yet inventory goes negative

A service checks `stock >= quantity` before calling `updateStock`. Every unit test using a fake repository passes, yet production occasionally shows negative inventory when two customers purchase simultaneously. Identify the design flaw, where the atomic invariant must be enforced, integration/concurrency tests to write, and appropriate metrics/alerts.

### Exercise 2 — Using `assert` for input validation

A Java API uses `assert quantity > 0;` and then processes the order. In a runtime environment without assertions enabled, `quantity = -1` is accepted. Convert to mandatory validation, write boundary failure unit tests, and describe mapping errors to HTTP without leaking internals.

### Exercise 3 — Contradictory gateway result

The gateway returns `status = RESERVED` without a `reservationId`. Describe the right runtime check, the result returned to callers, tests with a simulated dependency, and how to track rates of this contract violation.

### Exercise 4 — Readiness and liveness confusion

Every instance uses a liveness probe querying the database every second. During a 30-second DB glitch, the platform continuously restarts all instances. Separate liveness, readiness, and dependency outages, specify proper timeouts/caching, and explain how to test behavior when the database is unavailable.

### Exercise 5 — Payment timeout

Someone writes: `catch (TimeoutException e) { return DECLINED; }`. Explain why a timeout does not prove the transaction was declined, describe the indeterminate state, idempotency keys, reconciliation mechanisms, and required testing layers.

### Exercise 6 — Unactionable alerts

The system pages whenever a customer enters an invalid discount code, while prolonged payment-persistence failures trigger no alert. Redesign the classification of business outcomes vs. system errors, select metrics/SLOs, and define an alert with a clear runbook.

### Exercise 7 — Overly expensive runtime guard

Every request calls three external APIs to verify "system health" before calculating price, driving up p95 latency. Identify which checks belong in readiness/monitoring versus per-request handling, and how to measure overhead and risks when moving or removing checks.

### Exercise 8 — Regression test for a real incident

After a deployment, an older client sending `customer_id` is rejected because the new server only accepts `customerId`. Identify the compatibility contract, add contract tests for the old version, validate runtime behavior properly, plan rollout/rollback, and define conditions for retiring the legacy field.

For each scenario, outline: **contract to protect → where checks run → what tests prove → reaction on failure → verification limits and observability**.

## 17. Key takeaways

- **Automated tests and runtime checks cover two different stages.** Tests catch bugs pre-release; runtime guards and observability protect and detect when facing real data and conditions.
- **Layer tests sensibly.** Unit tests protect logic, contract/integration tests protect boundaries, failure/concurrency tests protect hard invariants.
- **Place checks where decisions are owned.** Input validation at boundaries, shared invariants in transactions/constraints, health in deployment platforms, metrics/alerts in observability systems.
- **Never rely on Java `assert` for mandatory protection.** Use explicit validation, invariant-enforcing data types, and controlled persistence mechanisms where appropriate.
- **On check failure, do not fake success.** Distinguish bad inputs, business outcomes, infrastructure failures, and indeterminate states after timeouts.
- **Runtime checks do not prove themselves correct.** Tests must verify the checks; mocks/unit tests cannot fully substitute for real adapters and durable state.
- **Health, metrics, and alerts need operational meaning.** Separate liveness/readiness; avoid sensitive info, high-cardinality tags, and unactionable alerts.
- **Make justified cost trade-offs.** Critical guards must always stay active, while instrumentation and probes must avoid introducing bottlenecks or cascading failures.
- **Confirmed incidents should feed back into regression tests.** Production evidence keeps rules, tests, and recovery plans up to date.

Reliable source code is not code "tested once," nor code "full of `if` statements." It is code where the team knows **which contracts must hold, which behaviors are tested pre-release, which situations are blocked or detected at runtime, and how the system responds when a check fails**. Designing both layers of evidence makes software easier to understand, safer to change, and resilient under real-world conditions.
