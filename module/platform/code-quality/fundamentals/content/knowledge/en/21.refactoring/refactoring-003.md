# Defining the Scope of Behavior to Be Protected

A development team wants to break down a shipping fee calculation method because the code is hard to read. After refactoring, all old unit tests remain green, yet customers right at the free-shipping threshold get overcharged. In another case, the return value stays identical, yet the system sends two notifications instead of one. Both cases show: **safe refactoring requires knowing precisely which behaviors must be preserved before editing code**.

In the **CODE_QUALITY_FUNDAMENTALS** module, we study the properties that make source code **reliable, understandable, and easy to change**. In the **Refactoring** chapter, the goal is not merely making code shorter or prettier. The goal is to **improve internal structure while preserving observable behavior per the defined contract**, unless there is an approved and separated behavior change.

This lesson focuses on choosing the **scope of behavior to protect**: inputs, outputs, errors, state, side effects, dependency interactions, security, and operational characteristics that are genuinely part of the requirements.

## 1. What Does Refactoring Protect?

**Refactoring** is changing the internal structure of code to improve readability, modifiability, or organization without **intentionally changing external behavior under the contract**.

Examples:

- Splitting a long method into clearly named methods.
- Eliminating duplicated rules when the copies truly share the same contract.
- Moving SDK invocation details out of a business class.
- Simplifying conditional structures while preserving all meaningful branches.
- Separating a class's responsibilities when parts change for different reasons.

Refactoring **differs from bug fixing**. If a function previously calculated wrongly at a threshold and afterward calculates rightly, that is an **intentional behavior change**, even if the fix alters only one character. Refactoring also differs from adding features, changing error codes, changing data contracts, or raising business limits.

A helpful phrasing:

> **Refactoring changes how the system performs its task, not the task the system commits to perform.**

However, the phrase "behavior unchanged" needs clarification. It is not only about getting the same return value for one clean input; sometimes it also includes **exceptions, persisted data, notification counts, side-effect ordering, and access permissions**.

## 2. Behavioral Scope Does Not Equal Line-of-Code Scope

When refactoring a method, the code edit scope may be just one file, yet the **affected behavioral scope** can be much larger.

Example flow:

~~~mermaid
flowchart LR
    A["Checkout HTTP API"] --> B["OrderApplicationService"]
    B --> C["ShippingQuoteService"]
    B --> D["OrderRepository"]
    B --> E["NotificationSender"]
    C --> F["Shipping fee policy"]
~~~

If splitting ShippingQuoteService, you need to determine:

- What fee does Checkout receive for different order types?
- Does the change alter exceptions or HTTP responses?
- Does the code still treat express delivery and remote area as two independent surcharges?
- Do any other flows call ShippingQuoteService?
- Is the fee calculation accidentally calling or depending on external state?

**The scope to protect follows the contracts of consumers**, not just diff size.

A private method can be replaced entirely without directly testing every internal step, provided the **critical outcomes and invariants at the appropriate boundaries** remain verified.

## 3. Distinguishing Contractual Behavior, Implementation Details, and Existing Bugs

Not every characteristic of the old version needs to be frozen.

| Category | Example | What to Do When Refactoring? |
| --- | --- | --- |
| **Required behavior** | Orders from 500,000 VND get free standard shipping. | Preserve and assert clearly. |
| **Preconditions** | Total amount must not be negative. | Preserve rejection behavior per contract. |
| **Error outcomes** | Canceled orders must not be paid again. | Preserve rejection state and prevent unauthorized side effects. |
| **Security invariants** | Unauthorized users must not view private documents. | Protect at the right boundary and test denial paths. |
| **Implementation details** | Using if/else vs. ternary operator; local variable names. | Can change as long as external behavior holds. |
| **Internal optimizations** | Whether a helper is called twice or caches a pure result. | Can change if it does not break meaningful performance/interaction constraints. |
| **Known bugs** | Overcharged at the 500,000 VND threshold even though policy requires free. | Do not treat the bug as contract; decide to fix separately with tests. |
| **Unclear behavior** | An API returns null vs. an empty list depending on data source. | Investigate consumers and specs before deciding to keep or fix. |

The goal is to **preserve what must be preserved**, not copy every accidental quirk of the legacy system.

Sometimes clients already depend on an undocumented behavior. In that case, you cannot assume it is safe to change immediately. You must verify **compatibility**, usage volume, and migration options. "Undocumented" does not automatically mean "nobody depends on it".

## 4. Mapping Observable Behavior

Before refactoring, write a **behavior map** across relevant dimensions. Not every method involves all dimensions, yet you should proactively check them rather than overlook them.

| Behavioral Dimension | Protective Question | Example |
| --- | --- | --- |
| **Return value** | Which inputs produce which outputs? | Shipping fee 0, 20,000, or 50,000 VND. |
| **Preconditions** | Which data is permitted or rejected? | Negative subtotal rejected before computing. |
| **Exceptions/error codes** | Do error types, triggers, and public codes change? | IllegalArgumentException for negative inputs. |
| **State** | After the call, what data is created, modified, or deleted? | Order transitions to CONFIRMED. |
| **Side effects** | Are events, emails, payments, or logs/audits emitted? | Publish only one notification upon successful confirmation. |
| **Operation ordering** | Must one step occur before another? | Check permissions before reading private data. |
| **Concurrency** | When two calls run concurrently, do invariants hold? | Do not reserve negative inventory or issue duplicate refunds. |
| **Idempotency** | Does resending the same request create duplicate side effects? | Same request key never creates two transactions. |
| **External contract** | Are committed APIs, schemas, error codes, messages, or formats intact? | JSON fields and HTTP statuses clients rely on. |
| **Constrained resources/latency** | Are there timeouts, queue limits, memory caps, or SLOs to keep? | Do not buffer entire large files in RAM. |

**Not every technical detail needs an assertion.** Protect the parts users, callers, dependent systems, or operations **are entitled to rely on**.

## 5. First Step: Describe the Intended Structural Change

Suppose the refactoring request is:

> "The shipping quote calculation method contains three fee branches and is hard to update. Extract clearly named steps while keeping the formula and public contract intact."

Before writing code, lock down the scope:

**In scope for refactoring:**

- Names and organization of private helpers.
- Separating responsibilities for base fee vs. surcharges.
- Eliminating hard-to-read expressions without changing rules.

**Out of scope for refactoring:**

- Changing the free threshold from 500,000 VND to another value.
- Adding new promotions or regional rules.
- Changing units from integer VND to floating-point.
- Changing public return types or error types relied upon by clients.
- Adding new data persistence or notifications.
- Changing unrelated tax or payment rules.

Explicitly listing **what must not change** helps reviewers separate bug fixes and features from refactoring, while guiding suitable protective tests.

## 6. Running Example: Shipping Fee Spec Before Refactoring

In this lesson, the hypothetical policy is:

1. **subtotalVnd** must be a non-negative integer.
2. If subtotalVnd is **less than 500,000**, standard shipping fee is **30,000 VND**.
3. **500,000 and above**, standard fee equals **0 VND**.
4. If **express = true**, add **20,000 VND**.
5. If **remoteArea = true**, add another **15,000 VND**.
6. Both surcharges **add independently** and still apply when standard fee is 0.
7. The returned result breaks down each component and the total fee; the function has **no side effects**.
8. Negative subtotalVnd raises **IllegalArgumentException**.

Thresholds and fee amounts are **hypothetical for this lesson**, not a general product policy.

### Contract Matrix to Protect

| Case | subtotalVnd | express | remoteArea | Standard Fee | Express | Remote Area | Total |
| --- | ---: | :---: | :---: | ---: | ---: | ---: | ---: |
| Q01 | 0 | false | false | 30,000 | 0 | 0 | **30,000** |
| Q02 | 499,999 | false | false | 30,000 | 0 | 0 | **30,000** |
| Q03 | 500,000 | false | false | 0 | 0 | 0 | **0** |
| Q04 | 500,001 | false | false | 0 | 0 | 0 | **0** |
| Q05 | 500,000 | true | false | 0 | 20,000 | 0 | **20,000** |
| Q06 | 500,000 | false | true | 0 | 0 | 15,000 | **15,000** |
| Q07 | 499,999 | true | true | 30,000 | 20,000 | 15,000 | **65,000** |
| Q08 | 500,000 | true | true | 0 | 20,000 | 15,000 | **35,000** |
| Q09 | -1 | false | false | — | — | — | **IllegalArgumentException** |

The table is not built by calling the method under refactoring and copying its output. **Expected results must be derived independently from the agreed specification**.

This table intentionally covers **just below, equal to, and just above the threshold**; if you only test orders of 100,000 and 1,000,000 VND, a bug using **>** instead of **>=** can go unnoticed.

## 7. Before Version: Code Combining Multiple Conditions

A Java 17 implementation could be written as:

~~~java
public final class ShippingQuoteService {
    public record Quote(
            long standardFeeVnd,
            long expressSurchargeVnd,
            long remoteSurchargeVnd,
            long totalFeeVnd) {
    }

    public Quote quote(
            long subtotalVnd, boolean express, boolean remoteArea) {
        if (subtotalVnd < 0L) {
            throw new IllegalArgumentException("negative subtotal");
        }

        long standard = subtotalVnd >= 500_000L ? 0L : 30_000L;
        long expressFee = express ? 20_000L : 0L;
        long remoteFee = remoteArea ? 15_000L : 0L;

        return new Quote(
                standard, expressFee, remoteFee,
                standard + expressFee + remoteFee);
    }
}
~~~

This snippet is quite short and perfectly acceptable if there is no need to reorganize it. Suppose in a real system the method holds additional surcharge branches and independent rules, so the team decides to **name the steps** to lower change risk.

Remember: the current method serves as the **behavioral baseline for comparison**, yet the **official contract** remains the specification in section 6. If you discover the prior method already had a bug, classify it instead of importing that bug into the spec.

## 8. After Version: Changed Structure, Preserved Contract

Below is a **replacement version** of the same class. Do not place two ShippingQuoteService definitions side by side in the same package when compiling; treat these as before/after snapshots of one file.

~~~java
public final class ShippingQuoteService {
    private static final long FREE_STANDARD_THRESHOLD = 500_000L;
    private static final long STANDARD_FEE = 30_000L;
    private static final long EXPRESS_SURCHARGE = 20_000L;
    private static final long REMOTE_SURCHARGE = 15_000L;

    public record Quote(
            long standardFeeVnd,
            long expressSurchargeVnd,
            long remoteSurchargeVnd,
            long totalFeeVnd) {
    }

    public Quote quote(
            long subtotalVnd, boolean express, boolean remoteArea) {
        validateSubtotal(subtotalVnd);

        long standardFee = calculateStandardFee(subtotalVnd);
        long expressFee = express ? EXPRESS_SURCHARGE : 0L;
        long remoteFee = remoteArea ? REMOTE_SURCHARGE : 0L;

        long totalFee = standardFee + expressFee + remoteFee;
        return new Quote(standardFee, expressFee, remoteFee, totalFee);
    }

    private static void validateSubtotal(long subtotalVnd) {
        if (subtotalVnd < 0L) {
            throw new IllegalArgumentException("negative subtotal");
        }
    }

    private static long calculateStandardFee(long subtotalVnd) {
        return subtotalVnd >= FREE_STANDARD_THRESHOLD
                ? 0L
                : STANDARD_FEE;
    }
}
~~~

What **changed**:

- Named constants instead of literals scattered in expressions.
- Extracted subtotal validation condition into a helper.
- Extracted standard fee calculation into a meaningful helper.
- Named **totalFee** to make the result clearer.

What **must remain unchanged**:

- Public method signature **quote(long, boolean, boolean)**.
- Return type and semantics of fields in **Quote**.
- Rejection of negative subtotals via **IllegalArgumentException**.
- Free threshold, fee levels, and addition of surcharges.
- No new data writes, network calls, or events.

You do not need to create an interface and three classes just to break up additions. **Extracting helpers is a means to improve understandability, not a class-count goal.**

## 9. Contract-Based JUnit 5 Tests

Use the dataset from section 6 to protect **concrete output values**, rather than only checking "before and after yield the same output" on a few arbitrary cases.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class ShippingQuoteServiceTest {
    private final ShippingQuoteService service = new ShippingQuoteService();

    @ParameterizedTest
    @CsvSource({
            "0, false, false, 30000, 0, 0, 30000",
            "499999, false, false, 30000, 0, 0, 30000",
            "500000, false, false, 0, 0, 0, 0",
            "500001, false, false, 0, 0, 0, 0",
            "500000, true, false, 0, 20000, 0, 20000",
            "500000, false, true, 0, 0, 15000, 15000",
            "499999, true, true, 30000, 20000, 15000, 65000",
            "500000, true, true, 0, 20000, 15000, 35000"
    })
    void quotesMatchApprovedPolicy(
            long subtotal, boolean express, boolean remoteArea,
            long standard, long expressFee, long remoteFee, long total) {
        var expected = new ShippingQuoteService.Quote(
                standard, expressFee, remoteFee, total);

        assertEquals(expected, service.quote(subtotal, express, remoteArea));
    }

    @Test
    void invalidSubtotalIsRejected() {
        assertThrows(IllegalArgumentException.class,
                () -> service.quote(-1L, false, false));
    }
}
~~~

This snippet uses **JUnit Jupiter Params** for parameterized testing. If a project does not yet have the corresponding dependency, it must be added to the test configuration via its own process; this lesson does not run a build.

These assertions protect:

- The **499,999 / 500,000 / 500,001** boundary.
- All three fee components **and** the total fee.
- Independent addition of the two surcharges.
- Negative subtotal rejection behavior.

An assertion checking only **totalFeeVnd** might fail to catch a bug where one fee component is wrong yet offset by another component. When clients display individual line items, **the Quote structure also belongs to the contract**.

## 10. Do Not Test Only the Happy Path

A refactoring can preserve outputs for normal inputs while changing error paths:

- Previously, negative input was rejected before querying dependencies; after refactoring, it queries first and then rejects.
- Previously, an API returned error **NOT_FOUND**; after refactoring, it returns null, causing a different failure in the caller.
- Previously, missing permissions prevented reading documents; after refactoring, it reads first and then throws an exception.
- Previously, canceled orders did not emit new events; after refactoring, repeated calls emit extra events.

Therefore, the behavioral matrix to protect must include both **permitted paths** and **paths that must stop**.

| Situation | Behavior to Protect | Appropriate Assertion |
| --- | --- | --- |
| Valid input | Output matches requirements. | Compare exact values and meaningful fields. |
| Invalid input type/domain | Reject prior to side effects. | Error type, no data written. |
| Insufficient permissions | Do not access out-of-scope data. | Appropriate response and protected read/write points not called. |
| Dependency timeout | Do not turn technical errors into fake business outcomes. | Error type, state not altered against contract. |
| Duplicate request submission | Do not create duplicate side effects beyond policy. | Data/state and meaningful execution count. |
| Concurrent updates | Preserve state invariants. | Suitable integration/transactional tests. |

The key is not **testing as many exception types as possible**, but **testing failures likely to break the contract or create risk**.

## 11. Observable Behavior Includes Side Effects

Consider a use case sending a notification after order confirmation:

- If the user opted into notifications, send **one notification**.
- If the user did not opt in, **do not send**.
- If orderId is invalid, **do not send** and report an input error.

Java 17 snippet illustrating a boundary with side effects:

~~~java
import java.util.Objects;

public final class ShipmentNotification {
    @FunctionalInterface
    public interface Sender {
        void send(String orderId);
    }

    private final Sender sender;

    public ShipmentNotification(Sender sender) {
        this.sender = Objects.requireNonNull(sender);
    }

    public void notifyIfEnabled(String orderId, boolean optedIn) {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("invalid orderId");
        }

        if (optedIn) {
            sender.send(orderId);
        }
    }
}
~~~

A refactoring may move the condition from the service to an adapter or extract a helper. Yet if refactoring causes **sender.send** to run even when optedIn = false, behavior has changed even though the method still returns **void**.

### Testing Meaningful Side Effects

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class ShipmentNotificationTest {
    @Test
    void optedInCustomerReceivesExactlyOneNotification() {
        List<String> sent = new ArrayList<>();
        var service = new ShipmentNotification(sent::add);

        service.notifyIfEnabled("order-42", true);

        assertEquals(List.of("order-42"), sent);
    }

    @Test
    void optedOutCustomerReceivesNothing() {
        List<String> sent = new ArrayList<>();
        var service = new ShipmentNotification(sent::add);

        service.notifyIfEnabled("order-42", false);

        assertEquals(List.of(), sent);
    }

    @Test
    void invalidInputNeverCallsSender() {
        List<String> sent = new ArrayList<>();
        var service = new ShipmentNotification(sent::add);

        assertThrows(IllegalArgumentException.class,
                () -> service.notifyIfEnabled("", true));
        assertEquals(List.of(), sent);
    }
}
~~~

Here, checking the number of sends **is not arbitrary coupling to internal implementation**: the number of notifications emitted is part of the outcome observable by external systems.

However, in a real system, **calling Sender once does not prove the provider delivered the message exactly once**. You must distinguish application calls from actual delivery outcomes, retry mechanisms, and contractual idempotency.

## 12. Operation Ordering: When Must It Be Protected?

Some orderings are implementation details, while others are safety requirements.

**Meaningful ordering:**

~~~text
1. Authenticate identity
2. Check permissions on resource
3. Read sensitive data
4. Return permitted content
~~~

If a refactoring moves the read step ahead of permission checking, **the security path has changed**. A unit test asserting only HTTP 403 might miss unauthorized reading if data already entered memory, logs, or other components.

In data-writing cases, ordering or atomicity can involve:

- Transaction commit/rollback.
- Writing outbox and publishing events.
- Charging, refunding, and reconciliation.
- Writing audit logs per policy.
- Resource locking and concurrency control.

**Ordering that is non-contractual** can change: for example, two pure independent calculations without side effects can swap order without changing results or resource limits.

Do not write tests requiring one private helper to be called before another if that is merely how it is currently implemented. Such tests make refactoring harder without protecting users.

## 13. Defining Boundaries: What Is Contract, What Is Internal?

Test scope should attach to a **sufficiently stable boundary layer**.

| Boundary | What Typically Needs Verification | What Typically Should Not Be Hard-Locked |
| --- | --- | --- |
| **Pure business function** | Values, input domains, meaningful exceptions. | Helper count, local variable names, individual private branches. |
| **Application service** | State and business side effects. | Ordering of unimportant mock invocations. |
| **HTTP API** | Status, schema, error codes, data fields, and compatibility. | Which internal class/controller performs mapping. |
| **Persistence** | Data committed accurately, concurrency invariants, rollback. | Exact SQL syntax unless it is a performance or schema contract. |
| **Message consumer** | Ack rules, idempotency, error handling, and retries. | Counter naming or helper structure. |
| **Public library** | Signatures, data types, committed exceptions/properties. | Internal organization invisible to callers. |

A refactoring can preserve Java return values yet alter **JSON fields, HTTP statuses, or source/binary compatibility** of a library. Therefore, software with multiple consumers needs both **unit tests** and **boundary-specific contract/integration tests**.

There is no rule that every public detail must stay immutable forever. When a contract must change, you must **label it as a separate behavior/contract change**, evaluate compatibility, and provide a migration plan.

## 14. Specifications, Current System, and Actual Used Behavior

For legacy code, good contract documentation is not always available. In that case, three sources of truth must be reconciled:

1. **Desired specification:** business rules, API docs, approved decisions.
2. **Current behavior:** what the code actually does with existing inputs and state.
3. **Behavior consumers depend on:** real client usage patterns, operations, and related integrations.

The three sources may conflict. For instance, an API originally promised ascending sort order, yet the current implementation returns random order; one client is sorting on its own. Refactoring must not carelessly break contracts in active use, yet it also **must not legitimize a bug** merely because it currently exists.

Classify each discrepancy:

- **Clear contract, wrong implementation:** file a bug, test against the contract, and fix intentionally.
- **Missing contract, stable behavior with dependent clients:** investigate, clarify contract, consider compatibility.
- **Accidental behavior, no requirement to preserve:** can change after impact assessment; avoid recklessly promising "preserve every byte".
- **Unverifiable:** document risks and evidence gaps instead of guessing it is safe.

**Protecting behavior does not mean locking down every bug of the old version.**

## 15. Characterization Tests When Legacy Code Lacks Complete Specs

**Characterization tests** (tests recording current behavior) help discover how a legacy component actually responds to key cases before restructuring.

Workflow:

1. Select inputs and states **representative of real usage**.
2. Record outputs, exceptions, and side effects of the current version.
3. Compare observations against known requirements and rules.
4. Classify each observation as **contract to keep**, **bug to fix separately**, or **unclear behavior**.
5. Convert only behaviors worth protecting into long-term assertions.
6. After refactoring, re-run to detect unexpected deviations.

For example, if the legacy system returns 30,000 for subtotal = 500,000 despite requirements stating free, a characterization test may record that fact **to understand the starting state**, yet it should not become a standard test mandating a 30,000 fee forever.

### Golden Master and Snapshots: Use Selectively

Another technique is saving the old version's output as a **golden file** or snapshot and comparing after refactoring. It helps when outputs are large and hard to enumerate manually, but it carries risks:

- Snapshots may capture **existing bugs**.
- Timestamps, random IDs, uncommitted ordering, or environmental data make tests noisy.
- Reviewers might approve a new snapshot without understanding the differences.
- Snapshots may leak sensitive data if copied from production.

Hence, snapshot only **meaningful parts of the output**, normalize volatile data per contract, check privacy, and review every diff. Snapshots are supplementary evidence, not an absolute source of truth.

## 16. When Test Cases Are Finite: Scope Selection by Risk

You cannot test every input and every execution schedule. Prioritize areas that are **error-prone, high-consequence, or directly impacted by the refactoring**.

A selection matrix:

| Priority Tier | Data/Scenarios to Include | Why |
| --- | --- | --- |
| **Very high** | Access control, money, data, transactions, idempotency, and business thresholds. | Mistakes cause major or hard-to-reverse consequences. |
| **High** | Boolean conditions, nulls, empty lists, numeric boundaries, exceptions, and dependency errors. | Easily broken when moving branches, extracting methods, or reordering. |
| **Medium** | Common use cases, configuration variants, and representative data. | Protects frequently executed behavior. |
| **Context-dependent** | Unicode, timezones, load distribution, timeouts, ordering, and version compatibility. | Important when they form part of the component's contract. |
| **Lower** | Local variable names, helper counts, or code formatting. | Not behaviors that need protection via assertions. |

This is a **planning guide**, not a scoring formula. Refactoring a cryptographic algorithm has completely different priority areas than a simple fee calculation function.

A small test suite with exact cases **499,999/500,000/500,001** can be stronger than hundreds of cases far away from the threshold.

## 17. Choosing the Appropriate Test Level

Real systems often need **multiple layers of evidence**, though not every requirement needs every layer.

| Test Level | Scope of Protection | Example |
| --- | --- | --- |
| **Unit test** | Pure rules, decisions, preconditions, and return values. | ShippingQuoteService in section 9. |
| **Component/service test** | Orchestration, data, dependency boundaries, and service-level side effects. | ShipmentNotification with fake Sender. |
| **Integration test** | DB, framework, transactions, serializers, and real technical interactions. | Rollback on write failure; entity mapping. |
| **Contract test** | Contract relied upon by consumer/provider or client. | JSON schema, error codes, and API routes. |
| **End-to-end test** | A critical user flow spanning multiple components. | Placing order, paying, and receiving confirmation. |
| **Performance/load test** | Latency, throughput, and committed resource limits. | p95 and queue wait under representative load. |

**Do not merely count tests.** Choose test levels sufficient to observe behaviors worth protecting at reasonable execution and maintenance costs.

A live execution path can differ from unit tests due to annotations, proxies, DI configuration, serializers, or transactions. Especially when refactoring moves methods across classes or modules, integration testing is often needed to verify framework behavior.

## 18. Avoid Tests That Hard-Lock Implementation Details

A brittle test might look conceptually like this:

~~~text
When calling quote(...):
  - must call private helper validateSubtotal exactly once
  - must call private helper calculateStandardFee exactly once
  - must compute express surcharge before remote surcharge
~~~

If these pure steps are not part of the contract, the test is **locking internal structure**. After refactoring, helper names and the calculation order of independent additions can change while keeping results right.

Compare with better assertions:

~~~text
Input:
  subtotalVnd = 500000
  express = true
  remoteArea = true

Expected:
  standardFeeVnd = 0
  expressSurchargeVnd = 20000
  remoteSurchargeVnd = 15000
  totalFeeVnd = 35000
~~~

The second test preserves **what callers actually need**, allowing the implementation to keep improving.

Reasonable exception: if the number of calls to a payment API is part of an anti-double-charge guarantee, then **invocation count is observable behavior**, not an arbitrary mock detail.

## 19. Observing Changes With State and Concurrency

A method that reads and writes data behaves very differently from a pure function. When refactoring, you can accidentally alter:

- **Transaction boundary:** data that used to commit together is now split.
- **Atomicity:** two steps once updated atomically now have a race window.
- **Isolation:** decisions using read data may go stale while others update it.
- **Locking:** changing lock acquisition order can create deadlocks.
- **Retry:** moving a call into a retry block can execute side effects repeatedly.
- **Idempotency:** reprocessing the same message may create extra records.
- **Event ordering:** events emitted before data is committed.
- **Failure recovery:** failing after one successful step leaves partial state.

Example invariant: **inventory quantity must never go negative**. Sequential tests with one request can stay green while two concurrent requests still oversell available stock.

When refactoring touches these areas, protective scope must **expand to transactions, storage operations, and contention scenarios**, not just add a few unit tests for calculation functions.

### Not All Concurrency Needs Random Tests

Testing with Thread.sleep and hoping two threads collide can be very unstable. Prefer controllable synchronization mechanisms (barriers/latches), database-appropriate integration tests, and asserting **final invariants**.

Do not claim a refactoring "preserves behavior" if you moved transaction boundaries without verifying framework effects.

## 20. Do Performance and Resource Constraints Belong to Behavior to Preserve?

A purely structural refactoring can raise DB queries from 1 to 100, or switch streaming file reads to loading everything into memory. Return values stay right, yet operational costs change dramatically.

If the system has **SLOs, memory limits, dependency call limits, or time budgets**, those constraints must be treated as **acceptance criteria** for the refactoring.

Signals often worth monitoring:

- Mean latency and p95/p99 under representative load.
- Query count and bytes transferred over the network.
- Concurrent tasks, queue depth, and rejection rate.
- Peak memory, allocations, GC time.
- Timeouts, retries, and volume of emitted side effects.
- Scaling behavior across input sizes.

**You do not necessarily have to preserve every nanosecond or machine instruction count.** The goal is not to violate **committed operational characteristics** or cause significant regressions on critical paths. To claim performance improvement or degradation, measure under comparable environments and workloads.

## 21. Practical Workflow Before and During Refactoring

A safe workflow can follow these steps:

~~~mermaid
flowchart TD
    A["Identify structure to improve"] --> B["Find callers and related contracts"]
    B --> C["List behaviors and invariants to keep"]
    C --> D["Choose tests by risk and define independent expecteds"]
    D --> E["Record baseline: tests and suitable operational observations"]
    E --> F["Perform one small refactoring step"]
    F --> G["Re-run verification and inspect diff"]
    G --> H{"Behavior changed out of scope?"}
    H -- "Yes" --> I["Revert/fix or split into separate change"]
    I --> F
    H -- "No" --> J["Review structure, contract, and continue small steps"]
~~~

### Step 1 — Find Boundaries and Consumers

Identify which classes, methods, endpoints, or consumers use the code being edited. Do not search for method names in a single file if framework configuration, reflection, serializers, or public APIs are involved.

### Step 2 — Write Down the Current Contract

Describe inputs, outputs, error branches, state, and side effects. Note both invariants and disallowed paths.

### Step 3 — Classify Unclear Points

What is specified, what is inferred from old code, and what do real clients depend on? For known bugs, decide to fix them separately rather than mixing them into structural changes.

### Step 4 — Choose Tests and Data With Defect-Detection Power

Select boundaries, error cases, meaningful interactions, and suitable test levels. Ensure expected outputs are determined independently.

### Step 5 — Record a Reliable Baseline

Before editing, note which tests are green/red, which behaviors lack evidence, and environmental limits. If the baseline already has failures, do not blame every post-refactoring failure on the new change.

### Step 6 — Change in Small Steps

Extract a helper, rename internally, or move responsibilities incrementally. Keep diff scope reviewable, avoiding opportunistic policy changes or module-wide reformatting.

### Step 7 — Verify After Every Step

Run appropriate tests; read the raw diff; if refactoring affects frameworks, transactions, or external contracts, add integration/contract tests.

### Step 8 — Evaluate Real Benefit

Is the code easier to read? Are responsibilities and dependencies clearer? Did it introduce pointless indirection? Do tests keep protecting the contract without locking internal details?

If the only answer is "LOC decreased", that is insufficient to confirm the refactoring helped.

## 22. How to Document Protective Scope in a Pull Request

A good PR description helps reviewers know **what to watch out for**:

~~~markdown
## Refactoring Goal
Extract standard fee calculation from ShippingQuoteService.quote
to clarify responsibilities and reduce conditional complexity.

## Behaviors That Must Be Preserved
- Signature quote(long, boolean, boolean) and Quote type.
- Standard free-shipping threshold at 500,000 VND.
- Standard fee 30,000 VND below threshold.
- Express surcharge 20,000 VND and remote area surcharge 15,000 VND.
- Total fee equals sum of components.
- Negative subtotal throws IllegalArgumentException.
- No new side effects.

## Out of Scope
- No changes to pricing policy, API contract, or persisted data.
- No changes to environment config or module-wide formatting.

## Evidence to Attach
- Boundary cases 499,999 / 500,000 / 500,001.
- Combinations of express and remoteArea.
- Negative input case.
- Test results and relevant diff sections.
~~~

This is a **description template**. In real application, record **actual executed test results**, never using an unexecuted checklist as proof of completion.

## 23. Common Pitfalls When Defining Protective Scope

| Mistake | Consequence | How to Improve |
| --- | --- | --- |
| **Testing only the happy path** | Misses boundary bugs, permissions, exceptions, or invalid data. | Build a risk-based branch matrix. |
| **Taking expected values from old code** | Existing bugs may be frozen as standards. | Cross-check specs and business owners. |
| **Guarding every internal call** | Tests break on structural changes alone, hindering refactoring. | Assert observable contracts and side effects. |
| **Checking only return values** | Misses DB writes, duplicate notifications, or lost transactions. | Test critical state and side effects too. |
| **Ignoring external consumers** | Changing APIs or schemas breaks integrations. | Find active callers, contracts, and versions. |
| **Bundling bug fixes into refactoring** | Unclear which edit altered behavior. | Separate goals and tests or clearly mark boundaries. |
| **Ignoring shared data** | Order-dependent, hard-to-reproduce tests. | Isolated fixtures, controlled clocks, and seeds. |
| **Preserving unnecessary technical limits** | Freezes bad structure even when non-contractual. | Distinguish SLOs/invariants from implementation details. |
| **Not verifying concurrency** | Can lead to overselling stock or duplicate processing. | Integration/atomicity tests suited to risk areas. |
| **Relying solely on coverage** | Branches run yet expected values miss mistakes. | Clear test oracles and defect-discriminating cases. |

Any automated tool only helps partially. **Reviewers must identify which parts are meaningful contracts and which parts can safely change.**

## 24. Practice Exercises

### Exercise 1 — Right Result, Duplicate Send

A refactoring of OrderConfirmationService keeps order status and HTTP response unchanged. However, NotificationSender is called twice when an order is confirmed.

**Question:** Did the refactoring preserve behavior? Which tests are missing?

**Hint:** No, if the contract emits only one notification. You must verify side effects beyond return values and check whether retry/orchestration paths cause duplicate invocations.

### Exercise 2 — Fixing a Bug While Restructuring

Old code uses condition **subtotalVnd > 500_000**, while the spec requires **>= 500_000**. The developer fixes the operator in the same PR that splits the method.

**Question:** Why should these two goals be distinguished?

**Hint:** Changing the operator is a behavior fix, whereas splitting the method is refactoring. You need expected values at the threshold and clarity on which edit preserves the contract vs. fixes faulty output.

### Exercise 3 — Helper-Dependent Test

After refactoring, a test fails because private method **computeFee** was renamed to **calculateStandardFee**. All returned fees remain right and no new side effects exist.

**Question:** What is this test protecting?

**Hint:** It may be locking implementation details rather than the contract. Verify public outputs and important invariants instead.

### Exercise 4 — Changed Transaction When Splitting Services

One method previously updated the order and saved the outbox record in the same transaction. After refactoring, the two operations are moved to two separate services committing independently. State-calculation unit tests remain green.

**Question:** What protective scope is missing?

**Hint:** Write atomicity, recovery if a failure occurs between the two steps, retries, and consistency with events. Integration tests for transaction boundaries are required.

### Exercise 5 — API Returns a Different Error

Before refactoring, input missing productCode returned **400** with code **INVALID_REQUEST**. After refactoring, a NullPointerException is caught globally and returns **500**. There are no errors on valid input.

**Question:** Is this a contract-preserving refactoring?

**Hint:** No. Error paths and the HTTP contract changed. Tests for invalid inputs and exception mapping are needed.

### Exercise 6 — Meaningful vs. Non-Meaningful Ordering

A function sums two fees without side effects; after refactoring, the two independent calculations swap order. Another service swaps **permission check → read data** into **read data → permission check**.

**Question:** Why must the two ordering changes be evaluated differently?

**Hint:** The order of pure independent calculations may be unobservable, whereas access-control order affects permissions and data exposure risk.

### Exercise 7 — Less Code, More Queries

After refactoring, line count drops by 30%, yet each order line triggers an extra DB query; for large orders, p95 rises noticeably.

**Question:** How should protective scope be expanded?

**Hint:** Add evidence on query counts, performance under representative load, and latency budgets. Correct values alone do not guarantee the design meets operational requirements.

### Exercise 8 — Snapshot From Legacy System

A golden file contains timestamps, random ordering, and an error code known to be a bug. The team plans to accept the entire snapshot as mandatory expected output.

**Question:** What risks arise?

**Hint:** It can freeze bugs and volatile non-contractual data. Classify what should be protected, normalize nondeterministic sources, and move bug fixing into a deliberate change.

## 25. Checklist Before Starting a Refactoring

Quick check:

1. **What is the structural goal?** Is there a concrete readability, modifiability, or dependency issue to improve?
2. **Who uses the part being changed?** Have callers and public boundaries been accurately identified?
3. **Which inputs and outputs belong to the contract?** Are boundary values and invalid data covered?
4. **Which failure paths matter?** Exceptions, error codes, insufficient permissions, dependency errors?
5. **Are there state and side effects?** Do tests verify both what must happen and what must not happen?
6. **Are there transaction, concurrency, or idempotency invariants?**
7. **Which operational contracts must hold?** Resources, deadlines, latency, or dependency call counts?
8. **Are there known bugs in legacy code?** Classified and planned for separate fixes?
9. **Where do expected values come from?** Independent specification or copied from current output?
10. **Which test levels fit?** Unit, component, integration, contract, or end-to-end?
11. **Do tests lock internal details?** Could helpers change while staying green if the contract holds?
12. **Are baseline and completion criteria clear?** Can you prove the refactoring did not alter out-of-scope behavior?

Not every small refactoring requires hundreds of tests. You need **evidence commensurate with the risk and the boundaries actually touched**.

---

**Key takeaway:** Before refactoring, define the **contractual observable behavior** to preserve, rather than looking solely at the lines of code being edited. Protect **outputs, preconditions, error paths, state, side effects, permissions, concurrency, and meaningful operational limits**, without hard-locking helper names or internal decomposition. When known bugs exist, clearly distinguish **fixing behavior** from **behavior-preserving refactoring**. A good refactoring not only makes code easier to understand, but also provides **concrete evidence that what matters to users and integrators remains correct**.
