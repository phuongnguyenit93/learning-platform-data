# Complexity at the Method, Class, and End-to-End Flow Levels

A ten-line method can still be hard to change if it depends on many hidden states. A class with many methods is not necessarily complex if they all serve a single cohesive responsibility. An order-placement flow made entirely of short methods can still be hard to control when it must coordinate inventory, payment, and notifications across multiple services.

In the **Complexity** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, the goal is to understand why code quality depends on **where complexity appears**. Reliable, understandable, and modifiable code must be examined at three levels: **method**, **class**, and **end-to-end flow**. Improving one level does not automatically make the other two simpler.

## 1. Three Levels to Observe

| Level | Unit of observation | Key question | Signs worth checking |
| --- | --- | --- | --- |
| **Method** | A single function or operation | Are its decision branches, inputs/outputs, and side effects easy to understand? | Deeply nested conditions, many special cases, indistinguishable parameters, repeatedly reassigned variables |
| **Class** | A unit with state, methods, and dependencies | Does the class have one coherent responsibility and preserve its invariants? | Multiple reasons to change, tangled dependencies, unrelated methods, hard-to-trace shared state |
| **End-to-end flow** | Sequence of steps across classes, modules, or services | How many states, systems, and error paths does a single request traverse? | Multiple calls, intersecting error branches, retries, timeouts, distributed transactions, hard-to-trace final outcomes |

These three levels are related yet cannot substitute for one another. Splitting one long method into five short methods may reduce **per-method complexity**, while increasing **the number of steps to trace** at the class or flow level. Splitting one large class into multiple services may clarify each unit's responsibility while increasing cross-service communication and failure scenarios.

In this lesson, **complexity** mainly refers to the difficulty of **understanding, verifying, and changing behavior**. Do not confuse it with **algorithmic complexity** such as `O(n)` or `O(n log n)`: a fast algorithm can still hold many hard-to-maintain business branches, and a simple `O(n)` loop can be very easy to read.

### 1.1. Forms of Complexity That Often Intersect

- **Control complexity:** how many branches, loops, exit paths, and exceptional cases exist?
- **Data complexity:** do values have many valid states, correlated conditions, or changes over time?
- **Dependency complexity:** how many other places must be read to understand one unit, including side effects?
- **Coordination complexity:** how many steps must be synchronized, recovered, retried, or reconciled when results are uncertain?

No single measurement fully captures all four forms. To choose the right improvement, first **identify the specific level and type of difficulty**.

## 2. Method Level: Understanding the Decisions Made

At the method level, a reader needs to answer: which conditions lead to which outcomes; what is the priority order among rules; what state is mutated; and what happens on invalid input?

Hypothetical shipping fee example:

1. Orders in a **remote area** incur a 45,000 VND fee, taking priority over all other cases.
2. Regular-area orders choosing **express delivery** incur a 30,000 VND fee.
3. Regular-area, **standard delivery** orders by members with a post-discount merchandise total of at least 500,000 VND ship free.
4. All other standard-delivery orders incur a 15,000 VND fee.
5. Merchandise subtotal and discount are non-negative; discount must not exceed merchandise subtotal.

This is an **explicitly assumed illustrative policy** for the example, not a mandatory rule of any specific e-commerce system.

### 2.1. Hard-to-Follow Nested Branches Version

```java
package com.example.shipping;

public final class LegacyShippingFee {
    private LegacyShippingFee() {}

    public static long feeVnd(
            long subtotalVnd,
            long discountVnd,
            boolean member,
            boolean express,
            boolean remote) {

        if (subtotalVnd < 0 || discountVnd < 0
                || discountVnd > subtotalVnd) {
            throw new IllegalArgumentException("invalid amounts");
        }

        long payableVnd = subtotalVnd - discountVnd;
        long fee;
        if (remote) {
            fee = 45_000L;
        } else {
            if (express) {
                fee = 30_000L;
            } else {
                if (member) {
                    if (payableVnd >= 500_000L) {
                        fee = 0L;
                    } else {
                        fee = 15_000L;
                    }
                } else {
                    fee = 15_000L;
                }
            }
        }
        return fee;
    }
}
```

This snippet can return the right answer under the stated policy, yet readers must keep multiple nesting levels in mind to see that **remote area takes priority**, **express overrides free shipping**, and **the free-shipping rule applies only to standard delivery**. Consecutive Boolean parameters also make calls like `feeVnd(600_000, 100_000, true, false, true)` hard to read: what does the last `true` mean?

### 2.2. Version Clarifying Inputs and Decision Order

The following code uses **Java 17** (`record` syntax is supported) in the same `com.example.shipping` package.

Create the data record in `ShippingRequest.java`:

```java
package com.example.shipping;

public record ShippingRequest(
        long merchandiseSubtotalVnd,
        long discountAmountVnd,
        boolean member,
        DeliverySpeed speed,
        DeliveryArea area) {

    public enum DeliverySpeed { STANDARD, EXPRESS }
    public enum DeliveryArea { REGULAR, REMOTE }
}
```

And the fee policy in `ShippingFeePolicy.java`:

```java
package com.example.shipping;

import java.util.Objects;

public final class ShippingFeePolicy {
    private static final long REMOTE_FEE_VND = 45_000L;
    private static final long EXPRESS_FEE_VND = 30_000L;
    private static final long STANDARD_FEE_VND = 15_000L;
    private static final long FREE_STANDARD_MIN_VND = 500_000L;

    private ShippingFeePolicy() {}

    public static long feeVnd(ShippingRequest request) {
        Objects.requireNonNull(request, "request");
        Objects.requireNonNull(request.speed(), "speed");
        Objects.requireNonNull(request.area(), "area");
        validateAmounts(request);

        if (request.area() == ShippingRequest.DeliveryArea.REMOTE) {
            return REMOTE_FEE_VND;
        }
        if (request.speed() == ShippingRequest.DeliverySpeed.EXPRESS) {
            return EXPRESS_FEE_VND;
        }
        return qualifiesForFreeStandardShipping(request)
                ? 0L
                : STANDARD_FEE_VND;
    }

    private static void validateAmounts(ShippingRequest request) {
        if (request.merchandiseSubtotalVnd() < 0
                || request.discountAmountVnd() < 0
                || request.discountAmountVnd() > request.merchandiseSubtotalVnd()) {
            throw new IllegalArgumentException("invalid amounts");
        }
    }

    private static boolean qualifiesForFreeStandardShipping(
            ShippingRequest request) {
        long payableVnd =
                request.merchandiseSubtotalVnd() - request.discountAmountVnd();
        return request.member() && payableVnd >= FREE_STANDARD_MIN_VND;
    }
}
```

The condition sequence now reads top-down: **remote area → express → free standard shipping policy**. `DeliverySpeed` and `DeliveryArea` clarify parameter meanings; constants clarify units and thresholds. `qualifiesForFreeStandardShipping` is called only after the two higher-priority cases are excluded, so its name matches its exact scope.

Notably, the new version **does not eliminate the actual complexity of the business rules**. It only reorganizes their expression to reduce how much context must be held in mind when reading a method. The total number of rules, boundary cases, and business choices still must be verified.

### 2.3. Behavioral Tests Protecting the Improvement

The JUnit 5 examples below assume the two new classes live in the same `com.example.shipping` package:

```java
package com.example.shipping;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static com.example.shipping.ShippingRequest.DeliveryArea.REGULAR;
import static com.example.shipping.ShippingRequest.DeliveryArea.REMOTE;
import static com.example.shipping.ShippingRequest.DeliverySpeed.EXPRESS;
import static com.example.shipping.ShippingRequest.DeliverySpeed.STANDARD;

import org.junit.jupiter.api.Test;

class ShippingFeePolicyTest {
    private static ShippingRequest quote(
            long subtotal, long discount, boolean member,
            ShippingRequest.DeliverySpeed speed,
            ShippingRequest.DeliveryArea area) {
        return new ShippingRequest(
                subtotal, discount, member, speed, area);
    }

    @Test
    void standardMemberGetsFreeShippingAtInclusiveThreshold() {
        assertEquals(15_000L, ShippingFeePolicy.feeVnd(
                quote(499_999L, 0L, true, STANDARD, REGULAR)));
        assertEquals(0L, ShippingFeePolicy.feeVnd(
                quote(600_000L, 100_000L, true, STANDARD, REGULAR)));
    }

    @Test
    void standardNonMemberPaysNormalFee() {
        assertEquals(15_000L, ShippingFeePolicy.feeVnd(
                quote(600_000L, 0L, false, STANDARD, REGULAR)));
    }

    @Test
    void expressAndRemoteOverrideMemberDiscount() {
        assertEquals(30_000L, ShippingFeePolicy.feeVnd(
                quote(600_000L, 0L, true, EXPRESS, REGULAR)));
        assertEquals(45_000L, ShippingFeePolicy.feeVnd(
                quote(600_000L, 0L, true, EXPRESS, REMOTE)));
    }

    @Test
    void invalidAmountsAreRejected() {
        assertThrows(IllegalArgumentException.class,
                () -> ShippingFeePolicy.feeVnd(
                        quote(100_000L, 100_001L, true, STANDARD, REGULAR)));
    }
}
```

This suite checks several key branches and priority rules; **it does not yet cover every combination**. For a real policy, add cases for remote standard delivery, exact values below/above the threshold, `null` inputs, and other supported business states. These snippets are instructional examples, not compiled or executed project test outputs.

### 2.4. How Is Method Complexity Measured?

Two groups of metrics are commonly discussed:

- **Cyclomatic complexity:** describes the number of linearly independent paths through a control-flow graph. For a simple single-component connected graph, it can be written `V(G) = E - N + 2`, where `E` is the edge count and `N` is the node count. Actual counting for Boolean operators, `switch`, `catch`, or language constructs can differ across tools.
- **Cognitive complexity:** a set of scoring rules aiming to reflect how hard control flow is to understand; typically increases with branch nesting and breaks in natural reading flow. This is a **score under a tool's rules**, not a direct measure of individual human comprehension.

| Signal | What it helps spot | What it does not prove on its own |
| --- | --- | --- |
| Many `if`, `switch`, and loops | Many decisions need verification | That those decisions can be simplified away |
| Deep branch nesting | Readers must remember many enclosing conditions | That turning every branch into a guard clause is always better |
| Many Boolean parameters | Call-site meaning may be hard to spot | That every Boolean needs a new type class |
| Multiple exits and exceptions | Harder to trace postconditions / side effects | That a method must have only one `return` |
| High cyclomatic or cognitive score | Candidate worth inspecting more closely | That the method is definitely buggy or worth rewriting |

No threshold like “every method above X points must be split” fits every project. When evaluating, weigh the number of real rules, change frequency, available tests, and ease of reproducing bugs.

## 3. Class Level: How Responsibilities and State Are Coupled

A class can consist solely of short methods yet still be hard to maintain if it must be edited for **many unrelated kinds of changes**. For example, a `CheckoutManager` class calculates promotions, reserves stock, charges payment, persists the order, emails confirmation, and handles payment failures. Each method may be short, yet the class knows about too many components:

```text
CheckoutManager
  - validateCheckout(...)
  - calculateShippingFee(...)
  - applyPromotion(...)
  - reserveInventory(...)
  - authorizePayment(...)
  - persistOrder(...)
  - sendConfirmation(...)
  - handlePaymentFailure(...)
```

This is just a **sketch of responsibilities**, not a complete Java class. The problem does not lie in the count of eight methods; it lies in questions such as:

1. When the fee schedule changes, do we have to edit the same class that decides payment ordering?
2. When the payment gateway changes its API, can we edit the integration part separately?
3. When a stock-reservation method changes state, which other methods implicitly rely on that state?
4. To test fee calculation, do we have to spin up a database, payment gateway, and email service?
5. Does one small change break many unrelated tests?

### 3.1. Dividing Along Meaningful Responsibilities

An illustrative design direction:

```mermaid
flowchart LR
    C["CheckoutCoordinator<br/>orchestrates a request"] --> P["PricingPolicy<br/>computes monetary rules"]
    C --> S["ShippingFeePolicy<br/>computes shipping fees"]
    C --> I["InventoryPort<br/>reserves/releases inventory"]
    C --> G["PaymentPort<br/>authorizes/reconciles payment"]
    C --> O["OrderRepository<br/>persists order state"]
    C --> E["NotificationPublisher<br/>emits events"]
```

In this diagram, `PricingPolicy` and `ShippingFeePolicy` can be tested as pure calculations; inventory and payment ports have their own contracts. `CheckoutCoordinator` still owns **orchestrating order and error branches**; you cannot erase that responsibility merely by moving individual calls to other classes.

Ensure boundaries align with **reasons to change** and **business invariants**. Splitting one small rule into five meaningless classes forces readers to open five files just to understand one behavior. Increasing class count or adding interfaces does not automatically make a system less complex.

### 3.2. Reading Class-Level Complexity from Multiple Perspectives

| Perspective | Question to ask | Signs to inspect |
| --- | --- | --- |
| **Cohesion** | Do the methods serve one clear responsibility together? | Multiple method groups sharing no rules or data |
| **Coupling** | How many internals of other classes must this class know? | Deep calls into internal structure, wide ripple edits |
| **Reasons to change** | How many independent causes force edits to this class? | Promotions, shipping, and payments all touch the same class |
| **Internal state** | Do fields have clear relationships, invariants, and lifecycle? | Partial updates leaving state inconsistent |
| **Public surface** | How many operations and call orders must callers know? | API requires calling `prepare` then `reserve` then `commit` without enforcing order |
| **Testability** | Can one behavior be tested independently? | Testing pure calculation requires initializing multiple services |

Some tools report **WMC** (Weighted Methods per Class), **CBO** (Coupling Between Objects), **LCOM** (variants of Lack of Cohesion of Methods), or fan-in/fan-out. **Definitions and calculations depend on the tool**, so results are only meaningful when you know the version, scope, and scoring rules. A coordinator class with high fan-out can be **intentional**; a model class with many methods all protecting one invariant can be sound.

### 3.3. Do Not Scatter Invariants Everywhere

Suppose class `Stock` must maintain the invariant `available + reserved = total`. Splitting the subtraction of `available` into `AvailableStockUpdater` and the addition of `reserved` into `ReservedStockUpdater` without an atomic operation makes preserving the invariant harder. A good design boundary is one that **protects rules**, not one that merely minimizes lines per class.

In many cases, keeping state-preserving operations inside **one clearly responsible object** is easier to understand and more reliable than splitting into arbitrary tiny classes.

## 4. End-to-End Flow: The Path Across Systems

Consider a hypothetical order-placement workflow:

1. Validate the request and apply pricing policies.
2. Create the order in `PENDING` state.
3. Send an inventory reservation request.
4. Ask the payment gateway to authorize payment.
5. Transition the order to `CONFIRMED` and emit a confirmation event.
6. Send a customer notification via a separate event handler.

Reading each method individually, every method can look short. Yet the correctness of the entire workflow depends on **ordering**, **shared state**, and **how failures are handled at any step**.

```mermaid
flowchart TD
    A["Receive order request"] --> B["Validate & calculate price"]
    B --> C["Create PENDING order"]
    C --> D["Reserve inventory"]
    D --> E{"Reservation succeeded?"}
    E -- "No" --> F["Mark insufficient stock"]
    E -- "Yes" --> G["Request payment authorization"]
    G --> H{"Payment outcome"}
    H -- "Declined" --> I["Release inventory hold, record declined state"]
    H -- "Unknown / timeout" --> J["Await reconciliation via request ID"]
    H -- "Authorized" --> K["Save CONFIRMED, emit event"]
    K --> L["Send notification via event handler"]
```

The diagram shows the **intended business flow**, not an implementation guaranteeing multi-system transactions. Between steps, network outages, partial writes, or lost responses can occur. To verify correctness, define which states are valid at **each boundary** and who is responsible for recovery.

### 4.1. Failure Paths That Increase Complexity

| Failure point | Question to resolve | Illustrative policy |
| --- | --- | --- |
| Failed to create `PENDING` order | Have any external effects occurred yet? | Reject the request before calling external systems |
| Failed to reserve inventory | What state does the order enter? | Record `REJECTED` or equivalent status |
| Payment gateway declined | How is reserved inventory released? | Release reservation and persist declined outcome |
| Payment timed out | Was money charged or not? | Use idempotency key and query/reconcile status before deciding to retry |
| Authorized but failed to save `CONFIRMED` | Who detects and recovers state? | Durable retry/reconciliation mechanism; avoid creating a second charge |
| Confirmation email failed | Should a paid order be cancelled? | Retry notification via event mechanism; never re-charge automatically |

These choices must be concrete in a real design. For example, “release inventory hold” or “void payment authorization” are **new operations that can themselves fail**, so they must be tracked and reconciled; you cannot assume a `catch` block restores everything to its starting state.

Local database transactions **do not automatically guarantee atomicity** across calls to an inventory service, payment gateway, and notification system. Strategies such as **idempotency**, **outbox**, **saga**, or queues can support specific needs, though each adds components, states, and operational rules. Introduce them only when flow risks and contracts genuinely demand them.

### 4.2. Combinations Grow Rapidly with Independent Decisions

A flow has:

- 2 delivery modes;
- 3 meaningful payment states (`SUCCESS`, `DECLINED`, `UNKNOWN`);
- 2 inventory-reservation outcomes (succeeded or not);
- 2 customer types (member or regular).

Treating them as independent dimensions for a **rough test space**, there can be up to `2 × 3 × 2 × 2 = 24` combinations. Not all combinations are reachable in the real flow: for example, when stock reservation fails, the system may never call payment. This is an **estimate to spot case-explosion risk**, not an exact count of real paths.

To plan tests, apply **inter-step constraints**, prioritizing boundary cases, invariants, and high-impact error paths. Decision tables, state-based testing, or *pairwise* techniques can fit appropriate cases; yet pairwise testing does not replace state-sequence tests or known hazardous interactions.

### 4.3. End-to-End Flow Measurements

| Aspect to observe | Data to collect | Limits to remember |
| --- | --- | --- |
| Number of steps and participating systems | Sequence/flow diagrams and dependency graphs | Many steps do not mean bad design if responsibilities are clear |
| Number of states and transitions | State machine, events, failure cases | Counting states does not reflect transition-rule difficulty |
| Error and recovery paths | Timeout, retry, compensation, reconciliation matrix | Omitting error paths from diagrams makes metrics artificially low |
| Temporal dependencies | Steps that block, data needing consistency, required ordering | Asynchrony removes blocking waits but adds state-tracking demands |
| Observability and diagnosis | Correlation IDs, request IDs, step-by-step logs/traces | Fewer logs do not simplify the flow; they only make incidents harder to diagnose |
| Ripple effect of business changes | Number of modules and contracts updated per rule change | Distinguish mandatory updates from unnecessary coupling edits |

A tool reporting per-method complexity **does not fully see** network calls, retry policies, timeouts, or event ordering. Consequently, a system with low cyclomatic scores can still have high end-to-end flow complexity.

## 5. Example: Where Does a Small Fix Belong?

Suppose the team finds a bug: **members do not receive free shipping when post-discount merchandise subtotal equals exactly 500,000 VND**.

| Level | What to check | Possibly appropriate action |
| --- | --- | --- |
| **Method** | Did code use `> 500_000` instead of `>= 500_000`? Which branch applies the rule? | Fix the condition in scope and add boundary tests |
| **Class** | Do multiple methods/classes calculate free-shipping eligibility on their own? | Establish a single policy owner; avoid diverging copies |
| **Flow** | Where is post-discount subtotal computed? Do quoting and order creation use the same value? | Trace data flow across APIs, pricing service, orders, and persisted states |

If the bug comes solely from a comparison operator in a pure function, fix it at the method level. If the quoting service and checkout service use **two different copies of the policy**, fixing one function is insufficient. If merchandise totals arrive stale or change between quoting and order placement, the issue involves end-to-end flow contracts.

**Principle:** fix the root cause at the level where it arises, then verify related levels. Avoid redesigning the entire system for a minor conditional bug, and avoid declaring victory after fixing only the first place you spot.

## 6. An Improvement at One Level Can Complicate Another

| Technique | Potential benefit | Cost to check |
| --- | --- | --- |
| Early returns (*guard clauses*) | Reduces branch nesting in a method | Multiple exit points must uphold postconditions |
| Extract method | Names logical steps, eases local testing | Readers must jump across functions; data passed through chains |
| Split classes by responsibility | Limits reasons to change, isolates dependencies | Increases object count and coordination contracts |
| Strategy / polymorphism | Separates policies by business variant | Hard to see all choices if strategy count explodes |
| Switch sync calls to events | Reduces waiting and direct coupling at some points | Adds latency, event ordering, retries, and reconciliation |
| Split module into microservices | Enables independent deployment and scaling when needed | Adds network hops, distributed consistency, and ops overhead |
| Centralize policy in one component | Reduces rule duplication | Can create a shared dependency bottleneck if poorly designed |

In particular, avoid both extremes: **one giant method to “avoid file jumping”** and **dozens of micro-methods/classes just to satisfy tool metrics**. The right size lets readers understand **one meaningful responsibility**, test boundaries cleanly, and limit change propagation.

## 7. Evidence-Based Complexity Assessment Workflow

A practical six-step approach:

1. **Pick a concrete scenario.** Example: adding a shipping promotion often takes long reviews and causes regressions.
2. **Map execution paths.** In methods, list conditions; in classes, list responsibilities and dependencies; in flows, list steps, states, and error paths.
3. **Record a baseline.** Capture input/output examples, existing tests, dependency diagrams, and relevant metrics. Note exact scope and measuring tools.
4. **State a hypothesis.** For example: “moving the fee policy into a pure component will let us change thresholds without editing the payment coordinator.”
5. **Make a small change and verify.** Re-run business tests, integration tests for data flow, and checks on potentially affected failure paths.
6. **Re-evaluate across all three levels.** Is code easier to read? Are responsibilities and dependencies clearer? Did the flow gain risky new states or calls?

### 7.1. Example Assessment Record

```text
Observed issue:
- Free-shipping rule is calculated differently at quote time vs. checkout.

Scope:
- Method: fee decision branches.
- Class: ownership of policy and post-discount amount data.
- Flow: data from quoting through order creation.

Baseline:
- Exact 500,000 VND threshold case.
- Results from both paths on identical inputs.
- Locations holding duplicated policy copies.

Hypothesis:
- One shared policy with a clear contract reduces semantic drift.

Required post-change evidence:
- Both paths produce identical decisions for identical valid data.
- Related boundary and integration tests pass.
- Error paths introduce no out-of-scope behavior changes.
```

This is a template for recording **evidence to collect**, not a report claiming an actual system was measured or improved. Never claim “reduced complexity by 30%” from line-count drops alone, or compare tool scores across differing analysis configurations.

## 8. Common Misconceptions

| Misconception | Why it is inaccurate | Better way to evaluate |
| --- | --- | --- |
| “Short methods are always simple.” | Logic may hide across helpers, callbacks, or external state | Trace contracts and data flow |
| “Many methods mean a complex class.” | Methods may jointly uphold one coherent responsibility | Evaluate cohesion, coupling, and reasons to change |
| “Splitting into microservices reduces complexity.” | Network boundaries add failures and distributed state | Measure operational and end-to-end flow complexity too |
| “Low cyclomatic complexity means a safe flow.” | Local metrics miss timeouts, retries, cross-system consistency | Draw state machines and test failure paths |
| “Fewer lines equals better quality.” | Compressed code can obscure rules | Compare comprehension and behavioral verification |
| “Higher test coverage solves all risks.” | Tests with weak assertions or missed states can still pass | Ground in requirements, boundaries, and invariants |
| “Every branch is independent, just test each branch.” | Interacting conditions create new scenarios | Combine decision tables, state tests, and integration flows |

## 9. Applied Exercise

**Scenario:** a refund system supports three payment methods, two promotion types, and two delivery states. Existing code has:

- `RefundService.refund()` at 160 lines with many nested `if` statements.
- `OrderManager` calculating refund amounts, updating orders, and sending emails.
- Refund requests calling the payment gateway then updating order status; when the gateway times out, operators do not know whether retrying is safe.

Work through these steps:

1. **At the method level:** list decisions, edge conditions (full refund, partial refund, zero amount), and propose a clear rule-table representation. Why is splitting into three helpers not necessarily enough?
2. **At the class level:** divide responsibilities among refund-calculation policy, refund orchestration, state persistence, and payment gateway. Which invariants should stay inside one component?
3. **At the flow level:** sketch minimal states such as `PENDING`, `SUCCEEDED`, `DECLINED`, `UNKNOWN` and timeout handling rules. When retrying, what information prevents double refunds?
4. **On measurement:** propose one suitable signal/metric for each level and explain why that metric cannot prove quality on its own.
5. **On verification:** write at least six test cases, including a success path, a boundary case, a failure path, and an unknown payment outcome path.

**Self-check hint:** At the method level, you need a decision table and rule-based tests; at the class level, refund calculation should have a clear contract testable without network I/O; at the flow level, a timeout does not tell whether the refund succeeded or failed. **Reconciling via transaction ID / idempotency key** and controlled state transitions matter far more than merely reducing `refund()`'s line count. Implementation results must be verified at every affected boundary.

## 10. Key Takeaways

- **Method:** inspect decision branches, data, and side effects; clear structure lowers cognitive load.
- **Class:** inspect responsibilities, invariants, state, and coupling; divide classes along meaningful boundaries.
- **Flow:** inspect ordering, states, dependent services, and error paths; pay attention to uncertain outcomes and recoverability.
- **Metrics are signals:** cyclomatic, cognitive, WMC, CBO, or step counts all require context rather than serving as automatic verdicts.
- **Evidence-based refactoring:** protect existing behavior, fix at the level where difficulty originates, and evaluate impact across all three levels.

A maintainable system does not necessarily have the fewest methods, classes, or services. What decides maintainability is whether developers can **point to where rules are decided, where state is protected, and how the whole flow reaches the right outcome** without relying on hidden assumptions.
