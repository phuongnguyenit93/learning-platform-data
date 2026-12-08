# The Risk of Optimizing Metrics at the Expense of Real Goals

## 1. When Numbers Improve While True Quality Declines

A development team celebrates raising **test coverage** from 75% to 95%, yet critical payment bugs still reach production. A service boasts a "99.9% success rate" because database errors were converted into HTTP 200 responses saying "no data found." Another team cuts static analyzer warnings by disabling rules rather than fixing root causes.

In all three scenarios, **the metric improved while the original goal stayed unimproved—or suffered actual harm**.

In the `CODE_QUALITY_FUNDAMENTALS` module, we study **the properties that determine whether source code is reliable, understandable, and easy to change**. Within the **Quality Metrics** chapter, this lesson examines the risk of **optimizing metrics at the expense of real goals**: recognizing when a metric turns into a superficial target, preventing distorted incentives, and designing measurement systems that support sound engineering decisions.

This topic does not dismiss metrics. Coverage, production defects, latency, review duration, complexity, and security alerts are all helpful **when clearly defined and placed in context**. Trouble starts when a number standing in for a broader goal gets treated as the goal itself.

After this lesson, learners can:

- Distinguish a **real quality outcome**, a **proxy metric**, and an **optimization action**.
- Explain how turning a metric into a rigid target alters behavior and distorts measurements.
- Spot common failure modes: cherry-picking samples, shifting denominators, gaming reports, optimizing easy-to-measure spots, and pushing risk out of sight.
- Read code quality, testing, reliability, performance, and delivery metrics without extrapolating beyond evidence.
- Design a **balanced metric set**, **guardrails**, and subgroup breakdowns.
- Inspect a Java/JUnit example where "reducing errors" by hiding failures makes an API less trustworthy.
- Build a review process basing optimization decisions on real impact, data quality, and detection of unintended side effects.

## 2. Goals, Metrics, and Interventions Are Not the Same Thing

Suppose the goal is **letting users place orders successfully, at the exact right price, within acceptable latency**. A team might track several metrics:

- Rate of orders completed accurately per business rules.
- Order-placement endpoint p95 latency.
- HTTP 5xx rate.
- Payment gateway timeout rate.
- Production bugs affecting billing.
- Test coverage and test count on the ordering module.

These metrics observe different facets. They **do not replace one another**, and no single number proves the broad goal is achieved.

| Concept | Example | Question to answer |
| --- | --- | --- |
| **Real outcome** | Accurate, safe, low-defect, recoverable ordering | Are users and the system getting the required value? |
| **Proxy metric** | HTTP success rate or test coverage | Which slice of the goal does this metric reflect? |
| **Intervention** | Add boundary tests, fix transactions, optimize queries | Does this change address the real root cause? |
| **Guardrail** | No rise in data corruption, no drop in completed orders | Are unwanted side effects appearing outside the primary metric? |
| **Evidence sources** | Logs, metrics, traces, tests, business records, user feedback | How can the number be independently verified? |

For example, fewer HTTP 5xx responses are **good evidence** if real failures dropped, yet **false evidence** if exceptions were swallowed behind HTTP 200 responses while requests still failed.

### 2.1. Every Metric Is a Reduced Model of Reality

Every metric leaves something out. Coverage tracks code run during tests, not whether assertions verify right answers. Bug counts track **detected and logged** defects, not all bugs present. Latency measures elapsed time, not whether returned payloads are accurate.

Whenever reading a metric, ask: **What does it represent, what does it omit, and what breaks if we optimize only this number?**

### 2.2. Leading and Lagging Indicators

- **Activity / leading indicators** (depending on context), such as PR test pass rates or reviewed risks, hint at preventive discipline.
- **Outcome / lagging indicators**, such as misbilled transactions or user impact, reflect what actually happened.

Metrics do not stay locked in one bucket forever. "Pre-merge test failure rate" could mean tests are catching flaws early or that incoming code quality fell—only root-cause checks tell which. Never mistake activity volume for quality outcomes.

## 3. Why Can Optimizing a Metric Distort the Real Goal?

A principle often stated as **Goodhart's law** warns: when a measure becomes a target to optimize, its link to the underlying goal weakens. That is a caution, not a claim that targets or metrics are useless.

At least four distortion mechanisms deserve attention.

### 3.1. Optimizing What Is Easy to Measure Over What Is Valuable

Teams boost coverage by testing simple getters, setters, and constructors while leaving branching, high-stakes business logic lightly tested. **Executed lines** climb while the chance of catching a critical billing flaw barely budges.

### 3.2. Resampling or Redefining to Make Numbers Look Better

A team excludes timed-out requests and measures latency only on successful responses. Reported p95 drops even though more users wait forever without a response. Shifting the definition of "success" between runs invalidates comparisons even further.

### 3.3. Shifting Risk Into Unmeasured Areas

An edit speeds up an HTTP endpoint by offloading work to a background queue. HTTP latency drops, yet slow queue workers delay final user outcomes even further. Measuring only HTTP request duration hides end-to-end business completion time.

### 3.4. Behavioral Shifts From Evaluation Pressure

If engineers are rewarded by **closed ticket counts**, they may split work into tiny tickets or dodge complex bugs. If teams are judged on **production bug counts**, pressure builds to reclassify or under-report bugs. Nobody needs malicious intent: flawed incentives make locally rational choices that harm the whole system.

### 3.5. Model of the Goal-Distortion Loop

```mermaid
flowchart TD
    A[Goal: reliable and modifiable software] --> B[Pick a proxy metric]
    B --> C[Turn metric into sole target]
    C --> D[Team optimizes what the metric sees]
    D --> E[Easily measured paths improve]
    E --> F[Unmeasured parts of goal suffer]
    F --> G[Dashboard improves while real quality lags]
    G --> H[Revisit goals, definitions, and guardrails]
    H --> B
```

The lesson is not "stop measuring." It is **measure in service of the goal, then continually check whether metric-driven behavior still serves that goal**.

## 4. Code Quality Metrics Frequently Misread

| Metric | What it can tell you | How it gets gamed/distorted | Supporting evidence to check |
| --- | --- | --- | --- |
| **Line/branch coverage** | Which lines/branches tests execute | Writing tests with empty assertions; excluding hard-to-test code | Mutation testing, boundary tests, regressions, invariant checks |
| **Test count** | Suite scale and testing activity | Duplicating trivial tests or testing only getters | Real bug detection, speed, stability |
| **Test pass rate** | Outcome of one suite run | Deleting flaky/hard tests; changing expected outputs to match bugs | Suite completeness, deleted-test history, escaped bugs |
| **Cognitive/cyclomatic complexity** | Signal of tangled control flow | Fragmenting one method into meaningless helpers without easing reasoning | Path review, decision tables, real change difficulty |
| **Static analysis warnings** | Violations of enabled rules | Disabling rules, broad suppressions, downgrading severities | Active rulesets, triage quality, real bugs |
| **Production bug count** | Detected and logged incidents | Under-logging, relabeling, or delaying releases | User impact, unlogged failures, incidents, feedback |
| **Bug resolution time** | Turnaround on logged tickets | Closing tickets prematurely without fixing root causes | Reopen rates, corrupted data, regression tests |
| **Lines of code** | Coarse change size | Inflating verbose code for output or deleting checks aggressively | Correctness, clarity, blast radius |
| **PR/commit count** | Frequency of dev activity | Splitting commits artificially or skipping hard tasks | Time to real value, reviews, release quality |
| **Lead time** | Elapsed time across a defined workflow segment | Skipping reviews or pushing checks post-merge to cut clock time | Clear start/end rules, change failures, impact |
| **Latency p95** | Tail percentile of observed operations | Dropping timeouts from samples or returning partial data | Error rates, end-to-end completion, segment breakdown |
| **New dependency count** | Integration surface growth | Avoiding good libraries by writing buggy custom code | Security risk, reliability, maintenance cost |

Tools vary widely in how they compute coverage, complexity, and warnings. Identically named metrics from different configs **are not always directly comparable**.

### 4.1. High Coverage Does Not Mean Strong Tests

A three-branch discount method can be executed by a test whose expected output comes from calling the exact same method. Coverage goes up while the test catches zero faulty edits.

```java
// Meaningless test: expected and actual both call the code under test.
double expected = discountCalculator.calculate(order);
double actual = discountCalculator.calculate(order);
assertEquals(expected, actual);
```

A useful test verifies **independent business values** from approved specs—below, at, and above thresholds plus invalid inputs. Mutation testing can check whether tests catch flipped operators like `>=` to `>`, though even high mutation scores never prove requirements were modeled right.

### 4.2. Low Complexity Scores Do Not Mean Easy Maintenance

Splitting a long method into 10 methods named `step1`, `step2`, ... drops **per-method** complexity. Yet readers still jump across files holding the full context in mind. Maintainability does not improve without clarifying responsibilities and contracts.

Complexity scores are **review-targeting signals**, never an end-goal for restructuring code.

### 4.3. Zero Warnings May Mean Nothing Is Being Measured

Disabling Checkstyle, SpotBugs, or rules to turn CI green eliminates warnings while stripping away protection. Warning dashboards require **tool versions, active rulesets, severities, scan scopes, and suppressions**. Meaningful improvement explains which warnings were resolved and which risks fell.

## 5. Hypothetical Case: Error Rate Drops While Users Get Wrong Answers

Suppose an API checks whether stock suffices for an order. When reading inventory fails, the old service catches every exception and returns `false`:

```java
// Anti-pattern example; do not deploy this pattern.
boolean isAvailable(String sku, int requestedUnits) {
    try {
        return stockGateway.availableUnits(sku) >= requestedUnits;
    } catch (Exception exception) {
        return false;
    }
}
```

An HTTP controller maps `false` to an "out of stock" response with HTTP 200. When the database fails, the backend stops emitting 5xx errors, making **HTTP 5xx rate look great**. Meanwhile, customers see fake "out of stock" messages, operators miss the database outage, and demand analytics corrupt.

That is optimizing a metric by **disguising the failure mode**, not fixing it.

### 5.1. The Problem Needs Three States, Not Two

Here, three distinct realities exist:

1. **AVAILABLE:** reliable data confirms enough stock for the request.
2. **INSUFFICIENT_STOCK:** reliable data confirms insufficient stock.
3. **CANNOT_VERIFY:** availability cannot be confirmed because the stock source is temporarily unavailable.

The third state is a **technical/unverified failure**, not a valid "out of stock" business result. The HTTP boundary can map it to an appropriate transient error with safe retry guidance instead of returning false success.

Important note: **checking available units is only a point-in-time read**. It never replaces an *atomic inventory reservation* when placing an actual order. Under concurrent shoppers, `AVAILABLE` does not guarantee stock remains available at the next step.

## 6. Java 17: Designing Explicit Outcomes So Metrics Cannot Hide Failures

Put the class below in `StockAvailabilityService.java`. It is self-contained Java 17 code testable independently of a real database.

```java
import java.util.Objects;

public final class StockAvailabilityService {
    public record CheckRequest(String sku, int requestedUnits) {
        public CheckRequest {
            if (sku == null || sku.isBlank()) {
                throw new IllegalArgumentException("sku must not be blank");
            }
            if (requestedUnits <= 0) {
                throw new IllegalArgumentException(
                        "requestedUnits must be positive");
            }
        }
    }

    public enum Decision {
        AVAILABLE,
        INSUFFICIENT_STOCK,
        CANNOT_VERIFY
    }

    public static final class StockSourceUnavailableException
            extends Exception {
        public StockSourceUnavailableException(String message) {
            super(message);
        }
    }

    public interface StockGateway {
        int availableUnits(String sku)
                throws StockSourceUnavailableException;
    }

    private final StockGateway gateway;

    public StockAvailabilityService(StockGateway gateway) {
        this.gateway = Objects.requireNonNull(gateway, "gateway");
    }

    public Decision check(CheckRequest request) {
        Objects.requireNonNull(request, "request");

        final int availableUnits;
        try {
            availableUnits = gateway.availableUnits(request.sku());
        } catch (StockSourceUnavailableException exception) {
            // Do not convert infra failures into business "out of stock".
            return Decision.CANNOT_VERIFY;
        }

        // Negative inventory violates the adapter contract and warrants investigation.
        if (availableUnits < 0) {
            throw new IllegalStateException(
                    "Stock gateway returned negative units");
        }

        return availableUnits >= request.requestedUnits()
                ? Decision.AVAILABLE
                : Decision.INSUFFICIENT_STOCK;
    }
}
```

The class catches **only the checked infrastructure failure defined as an unverifiable stock source**, rather than swallowing every `RuntimeException` as a normal outcome. Negative stock reported by the adapter triggers a contract violation error so it gets surfaced.

| Design decision | Risk reduced |
| --- | --- |
| `CheckRequest` validates SKU and quantity | Prevents nonsensical inputs from reaching queries |
| Three-state `Decision` enum | Avoids confusing infra outages with insufficient stock |
| Dedicated exception for unavailable source | Keeps programming bugs separate from business states |
| No HTTP handling in service | Allows HTTP layer to map status codes per contract |
| Rejects negative stock from gateway | Refuses to silently accept corrupt adapter data |
| No reservation inside read check | Avoids pretending a check guarantees stock under concurrency |

**Limitations:** this example omits retries, circuit breakers, transactions, metrics emission, and real HTTP mapping. Those belong in adapters, controllers, and operational layers. Creating an enum does not magically make an application resilient.

### 6.1. JUnit 5: Protecting Distinctions Single Metrics Miss

In `StockAvailabilityServiceTest.java`:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class StockAvailabilityServiceTest {
    @Test
    void reportsAvailableWhenQuantityIsExactlyEnough() {
        StockAvailabilityService.StockGateway gateway = sku -> 3;
        var service = new StockAvailabilityService(gateway);
        var request = new StockAvailabilityService.CheckRequest("sku-1", 3);

        assertEquals(StockAvailabilityService.Decision.AVAILABLE,
                service.check(request));
    }

    @Test
    void reportsInsufficientStockForConfirmedShortage() {
        StockAvailabilityService.StockGateway gateway = sku -> 1;
        var service = new StockAvailabilityService(gateway);
        var request = new StockAvailabilityService.CheckRequest("sku-1", 3);

        assertEquals(StockAvailabilityService.Decision.INSUFFICIENT_STOCK,
                service.check(request));
    }

    @Test
    void doesNotReportOutOfStockWhenSourceIsUnavailable() {
        StockAvailabilityService.StockGateway gateway = sku -> {
            throw new StockAvailabilityService
                    .StockSourceUnavailableException("database timeout");
        };
        var service = new StockAvailabilityService(gateway);
        var request = new StockAvailabilityService.CheckRequest("sku-1", 3);

        assertEquals(StockAvailabilityService.Decision.CANNOT_VERIFY,
                service.check(request));
    }

    @Test
    void rejectsNegativeQuantityReportedByGateway() {
        StockAvailabilityService.StockGateway gateway = sku -> -1;
        var service = new StockAvailabilityService(gateway);
        var request = new StockAvailabilityService.CheckRequest("sku-1", 1);

        assertThrows(IllegalStateException.class,
                () -> service.check(request));
    }

    @Test
    void rejectsInvalidRequestBeforeAccessingGateway() {
        assertThrows(IllegalArgumentException.class,
                () -> new StockAvailabilityService.CheckRequest("sku-1", 0));
    }

    @Test
    void doesNotSwallowUnexpectedProgrammingFailure() {
        StockAvailabilityService.StockGateway brokenGateway = sku -> {
            throw new IllegalStateException("unexpected adapter bug");
        };
        var service = new StockAvailabilityService(brokenGateway);
        var request = new StockAvailabilityService.CheckRequest("sku-1", 1);

        assertThrows(IllegalStateException.class,
                () -> service.check(request));
    }
}
```

These tests protect **state semantics**, not merely executed lines. If someone "simplifies" by collapsing `CANNOT_VERIFY` and `INSUFFICIENT_STOCK` to cut branch count, `doesNotReportOutOfStockWhenSourceIsUnavailable` immediately flags the broken contract.

These unit tests **neither measure performance nor prove a real database adapter honors the contract**. Add contract/integration tests for adapters and concurrency tests for actual inventory reservation where required.

## 7. Measuring This Example Without Hiding Failures

A flawed metric design counts only:

```text
http_success_rate = number_of_2xx_responses / number_of_http_responses
```

If the controller emits HTTP 200 even for `CANNOT_VERIFY`, the metric looks successful while inventory went unverified. Trustworthy metrics separate **HTTP transport responses** from **business outcomes** and **technical errors**.

Conceptual example:

```text
stock_checks_total{outcome="available"}
stock_checks_total{outcome="insufficient"}
stock_checks_total{outcome="cannot_verify"}
stock_checks_total{outcome="invalid_input"}
stock_gateway_failures_total{kind="timeout"}
stock_gateway_failures_total{kind="contract_violation"}
```

In production, counts and labels must be defined consistently at clean boundaries. Never count a gateway failure in the adapter and again in the controller and sum them as two independent requests.

### 7.1. Denominators and Classification Matter as Much as Numerators

Suppose **1,000 valid checks** run:

- 760 confirm sufficient stock.
- 200 confirm insufficient stock.
- 40 cannot verify due to data-source errors.

We can compute:

- **Verified-outcome rate:** \((760 + 200)/1000 = 96\%\).
- **Unverifiable rate:** \(40/1000 = 4\%\).
- **In-stock rate among verified checks:** \(760/960 \approx 79.17\%\).

Each ratio uses a **different denominator** and answers a distinct question. Claiming "100% reliability because every call returned an enum" confuses returning a value with returning **reliable information**.

Meanwhile, an **order-completion rate** needs actual data from reservation/payment flows, not inferred straight from a stock-lookup API.

### 7.2. Metrics Must Separate Technical Failures From Business Rejections

Different situations demand distinct signals:

| Outcome | Potential technical fault? | How to interpret |
| --- | --- | --- |
| `AVAILABLE` | No, if verified and contract holds | Current data permits proceeding |
| `INSUFFICIENT_STOCK` | Not necessarily | Normal business outcome; useful for inventory trends |
| `CANNOT_VERIFY` | Yes | Data source unavailable; track errors and recovery time |
| Invalid input | Usually client error | Track clients or contract shifts; do not blame the DB |
| Adapter returns negative count | Yes | Internal contract violation or corrupt data; investigate |

Avoid forcing every situation into a single boolean `success`. Metric names and labels should help operators **pick the right response**.

## 8. Optimizing Latency While Silently Altering Sampled Requests

Suppose an API handles 1,000 requests: 950 respond normally and 50 time out. If a dashboard records latency only for the 950 successful responses, a surge in timeouts can actually lower the "successful" p95 if the slowest requests drop out of the sample.

Claiming "p95 fell so user experience improved" has zero grounding then.

Evaluate these together:

- p50/p95/p99 latency with an **explicit sample definition**.
- Error, timeout, and cancellation rates.
- **End-to-end** business completion time, including async work users wait on.
- Contract fulfillment rate: right payloads, pagination, permission checks, persisted state.
- CPU, memory, GC, and queue depth where edits affect resources.

### 8.1. Moving Work to a Queue Does Not Make Work Disappear

Before architectural change:

```text
HTTP request: authenticate -> process -> save data -> return "completed"
```

After architectural change:

```text
HTTP request: authenticate -> enqueue job -> return "accepted"
Worker: dequeue job -> process -> save data -> complete
```

HTTP latency drops dramatically, yet the contract shifted from **"completed"** to **"accepted"**. If the UI still claims "transaction completed" the instant the job hits the queue, the system **breaks its contract** despite prettier response-time charts.

Evaluating this change properly requires tracking time from submission to completion, worker failures, retries, backlog depth, idempotency, and how users learn final outcomes.

## 9. Read Reports by Segment to Avoid Misleading Aggregate Rates

Even when definitions stay constant, **traffic-mix shifts** can lift an aggregate rate while every individual segment worsens.

Hypothetical data on timely request completion:

| Period | Lightweight group | Heavyweight group | Aggregate rate |
| --- | --- | --- | --- |
| **Before** | 90/100 = 90% | 20/100 = 20% | 110/200 = **55%** |
| **After** | 780/1,000 = 78% | 15/100 = 15% | 795/1,100 ≈ **72.27%** |

Aggregate completion jumped from 55% to ~72.27%. Yet **both segments got worse**: lightweight fell from 90% to 78%, and heavyweight fell from 20% to 15%. The aggregate rose solely because the "after" mix held far more lightweight requests.

This illustrates **mix effects** reversing subgroup reality in pooled data (related to Simpson's paradox). Numbers here are illustrative, not live measurements.

### 9.1. Useful Segmentation Dimensions

- Request type: order read, order creation, payment, search.
- Payload size or item count.
- Client, API, or schema version.
- External provider or deployment region.
- Behavioral user cohorts tied to the goal, within privacy bounds.
- Peak vs. off-peak traffic and rollout cohorts.

Never place user identifiers or sensitive personal data into metric labels. Pick segments large enough to be meaningful, properly access-controlled, and comparable.

### 9.2. Check Both Magnitude and Confidence

A p99 shift across 30 requests swings wildly. A small error-rate drop across a million requests means something very different from the same drop across a few dozen. Report **sample counts, measurement windows, sample distributions, and variability**—not just percentage improvements.

When seasonality, user-mix shifts, or uneven rollouts exist, never declare code changes the sole cause from correlation alone.

## 10. Designing Balanced Metric Suites Instead of One Dominant Number

Strong evaluation ties together **real outcomes**, **primary metrics**, and **guardrails**, each with explicit meaning, formulas, and limits.

Example for "fast, accurate, recoverable ordering":

| Role | Metric | Meaning and caveats |
| --- | --- | --- |
| **Primary outcome** | Contract-compliant order completion rate | Define exact completion point, transaction types, and denominator |
| **User experience** | End-to-end p95/p99 latency | Include timeouts and async steps users wait for |
| **Reliability** | Infra failure rate, unreconciled ops | Do not mix with normal business rejections |
| **Correctness** | Billing errors, duplicate orders, negative stock | Rare yet high-impact; guard with tests and invariants |
| **Change quality** | Key regression tests, contract checks | Look beyond raw test count or coverage |
| **Resources** | CPU/RAM/GC, queue saturation | Prevent hidden cost spikes or new bottlenecks |
| **Operability** | Incident detection, mitigation, recovery times | Keep incident start/end rules consistent |
| **Maintainability** | Edit spread, contract clarity, risk reviews | Pair with qualitative reviews and real edit tracking |

Small apps do not need every row above. Start with **a few goal-aligned metrics and vital guardrails**, expanding as evidence warrants.

### 10.1. Guardrails Are Non-Negotiable Boundaries

If targeting lower p95 latency, guardrails could be:

- No increase in mis-stated or duplicate orders.
- No bypassed authentication or authorization.
- No spike in timeouts.
- No contract-violating changes to fees or response payloads.
- Stay within approved resource budgets.

Guardrails need **concrete checks** (tests, metrics, alerts) and **clear breach actions**. A doc line saying "don't hurt quality" without verification or review is not an effective guardrail.

### 10.2. Weighted Composite Scores Hide Severe Flaws

If a scorecard computes "Quality Score = 92/100," formatting fixes can raise the score while a critical security hole stays open. Non-negotiable invariants—data loss, double billing—must act as **independent gates**, never offset by high scores elsewhere.

Summary scores can sketch high-level trends only when components, formulas, and non-compensable conditions stay transparent.

## 11. Preventing Metrics From Corrupting Team Behavior

Metrics shape more than code; they shape task selection, incident reporting, and honesty about mistakes.

### 11.1. Never Reward Hiding Defects

When "fewer logged bugs" is the sole target, logging bugs becomes penalized. A team surfacing more issues via proactive testing **may be improving detection**, not writing worse code.

Separate:

- Bugs **detected internally**.
- Bugs **escaping to users**.
- **Impact severity** and incident duration.
- Effectiveness at adding regression tests, fixing root causes, and preventing recurrence.

Those signals work far better than "fewer tickets wins."

### 11.2. Never Use One Metric as an Individual Leaderboard

Commits, LOC, PRs, and closed tickets reflect **task shape and logging habits**, not complete contribution. Resolving a rare distributed race takes far longer than fixing ten minor UI typos.

Tying metrics directly to personal performance reviews discourages tough work, fractures tickets, and stifles risk reporting. Use metrics primarily to **diagnose systems and improve workflows**, paired with qualitative context, difficulty, and impact.

### 11.3. Foster Safe Metric Critique

When a metric goes green while engineers or users feel quality slipping, teams need a safe path to challenge definitions, denominators, segments, and collection pipelines. Treating evidence-based pushback as resistance turns dashboards into self-deception.

## 12. Auditing the Quality of Metrics Themselves

A dashboard can get its arithmetic right while lying about its conclusions. Audit these layers before trusting numbers:

### 12.1. Definition

- What is the metric's name and **exact measured quantity**?
- Which cases enter the numerator and denominator?
- How are timeouts, retries, cancellations, cache hits, and background jobs handled?
- How are missing or uncollected records treated?
- Did calculation rules change between periods?

### 12.2. Collection

- Where does instrumentation sit: client, gateway, service, queue, or database?
- Can one request get double-counted?
- Do failed calls emit metrics as reliably as successful ones?
- Under heavy load, does telemetry drop or downsample?
- Is any traffic unmonitored or systematically skipped?

### 12.3. Context

- Are sample counts, windows, and code versions clear?
- Did traffic, payloads, clients, providers, or regions shift?
- Is segmentation required?
- Could routing shifts or user selection explain the numbers without code edits?

### 12.4. Independent Verification

- Can success rates reconcile against completed business transactions?
- Does coverage align with tests catching real regressions?
- Does latency match synthetic probes or real user monitoring?
- Do warning counts reflect real severities and active rules?
- When numbers jump sharply, can you rule out instrumentation changes?

Strong metrics have a **definition owner**, revision history, and lineage back to source events. For release-gating metrics, definitions belong to operational contracts.

## 13. A Verifiable Optimization Decision Workflow

### Step 1 — State Goals in Real Behavioral Terms

Skip "reach 90% coverage." Write "reduce payment-flow regressions; verify timeout, retry, and reconciliation states." Coverage is a signal, not the finish line.

### Step 2 — Choose Relevant Metrics and Document Limits

When using coverage, state it tracks executed code. When using latency, specify paths and denominators. When using bug counts, specify severity definitions, detection channels, and windows.

### Step 3 — Set Guardrails Before Intervening

Performance tuning must not strip auth; boosting pass rates must not delete high-risk tests; cutting bug counts must not block incident reporting. Review guardrails upfront.

### Step 4 — Establish Baselines and Segments

Log starting values, sample counts, load, versions, and collection rules. Identify which users or requests are affected. Never compare incompatible windows to declare code improvements.

### Step 5 — State Falsifiable Hypotheses

Example: "Slowness stems mainly from N+1 queries; cutting round-trips will drop end-to-end latency on multi-line orders without changing line counts or ordering."

If metrics do not move as predicted, accept the hypothesis may be wrong.

### Step 6 — Make Small Changes and Verify Contracts

Use unit, profiling, or integration tests to lock contracts. Separate logic edits from instrumentation edits when possible so you know what moved the needle.

### Step 7 — Compare Before/After Under Matching Conditions

Inspect primary metrics, guardrails, segments, and resource side effects. Use canaries or control groups where safe, still checking for load and user differences.

### Step 8 — Keep or Revert Based on Real Outcomes

If complexity scores drop while edit spread and bugs rise, do not keep the refactor for its score. If latency drops while transactions corrupt, roll back or fix immediately per risk. If gains are tiny and code becomes much harder to read, favor clarity.

### Step 9 — Document Decisions and Learn From Failures

Save hypotheses, baselines, edits, results, residual risks, and revisit triggers. Turn confirmed bugs into regression tests and refine metrics to prevent future misreads.

```mermaid
flowchart TD
    A[Real business / quality goal] --> B[Select proxy metric]
    B --> C[Define denominators, data, and limits]
    C --> D[Set guardrails and baseline]
    D --> E[Propose change with hypothesis]
    E --> F[Test contracts and measure before/after]
    F --> G{Outcome improved and guardrails hold?}
    G -->|Yes| H[Keep change, monitor production]
    G -->|No| I[Investigate gap, adjust, or roll back]
    H --> J[Re-evaluate metrics when context shifts]
    I --> J
    J --> B
```

## 14. Template for Evaluating a Metric-Backed Improvement

This template keeps PRs and engineering decisions from stopping at "score rose 20 points."

```text
REAL GOAL
  Users need to complete orders accurately and reliably.

PRIMARY METRIC
  Contract-compliant order completion rate.
  Numerator: orders with confirmed completed state.
  Denominator: valid accepted requests within the measurement window.

SECONDARY METRICS / GUARDRAILS
  End-to-end latency, DB errors, timeouts, pending reconciliations,
  duplicate orders, negative stock, CPU/memory.

BASELINE
  [Fill in real measured numbers only]
  Version, timeframe, sample size, segments, data sources.

HYPOTHESIS
  [Concrete root cause that can be verified or falsified].

CHANGE
  [Diff/code/configuration, not just "optimized"].

CORRECTNESS VERIFICATION
  [Unit/contract/integration/failure tests actually executed].
  [Scenarios lacking evidence].

BEFORE / AFTER COMPARISON
  [Numerator, denominator, variance, segments, load conditions].
  [Do not alter metric definitions between measurements].

TRADEOFFS
  [Code complexity, resources, compatibility, risks].

DECISION
  [Keep, iterate, or roll back; evidence-backed rationale].

MONITORING
  [Production metrics, alert thresholds, owner].
```

Bracketed lines are **placeholders for real evidence**, not pre-filled results. Never mark "PASS" for a test or system merely because a lesson example looks right.

## 15. Warning Signs When Evaluating Quality Goals

Look closer in reviews whenever you spot:

- Dashboards jump right after **metric definitions, filters, or sampling changed** without explanation.
- Error rates fall because failures now return vague "success" codes.
- Coverage rises while **boundary tests disappear** or assertions only check non-null.
- Complexity drops while readers must open more files to trace one behavior.
- Warning counts hit 0 because severe rules were disabled.
- Bug counts drop while user complaints and reopen rates climb.
- Lead time falls by skipping key test steps while rollbacks rise.
- p95 drops while timeouts or background-job durations climb.
- Aggregate metrics improve while every high-impact subgroup worsens.
- Teams rename status labels without checking downstream logs, dashboards, and alerts.
- Metrics evaluate individuals without factoring difficulty, risk, or job role.
- Composite "quality scores" mask non-negotiable data, security, or transaction failures.

These signs **do not automatically prove bad faith**. They are cues to verify measurements and outcomes rather than jumping to conclusions about people's motives.

## 16. Case Study Exercises

### Exercise 1 — Coverage Rises, Bugs Still Escape

A payment module boosts line coverage from 70% to 95% via hundreds of tests on getters and trivial mappers. Post-release, a timeout causes double charging. Explain what coverage measured, identify missing tests/constraints, and propose payment quality guardrails.

### Exercise 2 — Cutting Errors by Returning Fake Success

A team updates a stock endpoint to catch all `Exception`s and return `OUT_OF_STOCK` with HTTP 200. Dashboards show 5xx rates plummet, yet shoppers complain items look out of stock abnormally. Identify the real goal, the gamed metric, a state design separating infra outages, and required tests.

### Exercise 3 — Lower Complexity, Harder-to-Read Code

A branching method gets split into 15 helpers named `processStepA`, `processStepB`, ... Per-method cognitive complexity falls, yet bug-fix times increase. Propose how to evaluate post-refactor quality and when to restructure around domain concepts.

### Exercise 4 — Reversal From Data Mix

Using Section 9's lightweight/heavyweight table, compute before/after totals and explain why "quality improved for both request types" is false. List extra data needed before claiming the release truly improved.

### Exercise 5 — Optimizing Latency With a Queue

An endpoint shifts from synchronous execution to enqueueing jobs and returning HTTP 202. HTTP p95 drops from 600 ms to 40 ms, yet many jobs take over 30 seconds to finish. Identify the contract change, end-to-end metrics needed, and guardrails to verify.

### Exercise 6 — Disabling Rules to Pass a Quality Gate

CI reports 120 static warnings. Someone suggests disabling the plugin to drop warnings to 0 and unblock merging. Outline severity triage, separating false positives from real bugs, narrow suppressions, and proving quality gains rather than hiding numbers.

### Exercise 7 — Closing Tickets Fast Without Finishing Fixes

A team cuts median ticket closure from three days to one by closing tickets upon PR merge without checking production. Reopen rates climb. Redefine "resolved," choose proper outcomes and guardrails, and avoid personal ticket quotas.

### Exercise 8 — Scorecards That Cannot Mask Critical Risks

A service scores high coverage, low p95, and low warnings, yet customer data is exposed to unauthorized users on a rare path. Explain why composite scores fail, define non-compensable guardrails, and propose tests/monitoring matched to the risk.

### Exercise 9 — Mismatched Metrics From Two Sources

The API gateway dashboard shows 99.9% HTTP 2xx while the order system logs only 97% valid requests completed. List hypotheses: commit-point gaps, async work, retries, timeouts, denominators, dropped logs, or misclassification; design a reconciliation check without putting personal data into metric labels.

For each exercise, structure answers as: **real goal → proxy metric → how it can distort → evidence to measure → guardrails → verifiable decision**.

## 17. Key Takeaways

- **Metrics support decisions; they are not the final goal.** Any measured number captures only one slice of software quality.
- **When metrics become sole targets, behaviors distort.** Weak-assertion coverage, swallowed exceptions, and altered latency contracts are classic traps.
- **Understand definitions before comparing:** numerators, denominators, request types, segments, timing, sources, and tool versions shift metric meanings.
- **Never trade away vital invariants.** Money math, authorization, data integrity, and transaction states require dedicated guardrails never offset by formatting or throughput points.
- **Tests must protect behavior, not pad counts.** Boundary, contract, integration, and failure tests complement coverage and static analysis.
- **Evaluate system-wide and user-facing outcomes.** Faster methods, earlier merges, or greener dashboards do not guarantee better results for users.
- **Segment data and keep measurement conditions comparable.** Aggregate ratios create illusions when traffic mix shifts.
- **Maintain balanced, challengeable metric sets.** Primary metrics, guardrails, qualitative reviews, and cross-checks catch goal drift early.
- **Let evidence decide whether to keep or revert optimizations.** State hypotheses, take baselines, test contracts, check side effects, then decide.

Mature engineering teams do not force every chart green at any cost. They use measurements to spot needed improvements, **check whether changes serve real goals**, and keep clear evidence for future maintainers. That is how metrics elevate **reliability, readability, and modifiability** instead of steering teams off course.
