# Accepting, Monitoring, or Paying Down Debt Under Explicit Conditions

## Learning Objectives

After this lesson, you will be able to:

1. Explain what **technical debt** is and why it is not synonymous with all ugly code, every bug, or every unbuilt feature.
2. Distinguish three intentional decisions: **accepting debt**, **monitoring debt**, and **paying down debt**, based on risk, impact, evidence, and timeframe.
3. Define **acceptance conditions**, **observed metrics**, **action triggers**, **accountable owners**, and **fallback plans** for a specific debt item.
4. Prioritize debt paydown by future change cost, reliability, security, performance, and product goals rather than just feeling "the code looks rough."
5. Design tested risk-mitigation steps in Java when a full rework is not yet feasible, and recognize when temporary measures are no longer enough.
6. Document a technical debt decision clearly enough for others to re-evaluate when context changes.

In the **CODE_QUALITY_FUNDAMENTALS** module, the goal is understanding the attributes that determine whether source code is **reliable, understandable, and easy to change**. Technical debt connects directly to all three: a shortcut that ships today can make tomorrow's edits harder; a tangled architecture causing operational incidents can drain team time and user trust.

**Core message:** Not every debt item must be erased immediately. Yet debt **accepted responsibly** needs scope, conditions, and an owner. Debt **monitored responsibly** needs signals and thresholds leading to action. Debt **remediated responsibly** needs clear goals, verification methods, and explicit trade-offs.

## 1. What Is Technical Debt?

**Technical debt** expresses current technical trade-offs that can **increase the cost or risk of future work**. Examples:

- Choosing direct integration with an external service instead of building an adapter because it is unknown whether a second vendor will ever exist.
- Keeping a class with too many responsibilities during a transition period, forcing later edits to touch unrelated logic.
- Temporarily using synchronous reporting while data is small, knowing pagination or background processing will be needed at scale.
- Lacking integration tests for an old adapter, making every library bump require manual checks and hard regression diagnosis.
- Two business flows keeping copies of a policy, raising the chance of missing an update when policy changes.

The "debt" metaphor highlights **ongoing maintenance or change costs** that may keep appearing, like "interest." However, this is **not a financial loan with a fixed interest rate**. The "interest" level depends on change frequency, user count, data volume, load, architecture, and predictability of the future.

A shortcut may have nearly zero impact if the code stays untouched for a long time. Conversely, that same shortcut can become a major barrier when the feature suddenly scales to many customers or faces new legal requirements.

### Three Things Often Confused with Technical Debt

| Phenomenon | Inherently Technical Debt? | Appropriate Perspective |
| --- | --- | --- |
| An **existing bug** miscalculating payment amounts | Should not merely be labeled debt to delay | Primarily a correctness issue; handle by impact |
| A **new feature** customers do not yet have | Not inherently | Product backlog item; may be affected by existing debt |
| Code unappealing to personal taste | Not automatically | Needs evidence of confusion, risk, or change cost |
| Missing tests on a critical processing path | Likely high-risk debt | Assess impact, frequent changes, regression detection |
| Choosing a simple approach to validate demand | Can be intentional debt, or just a fitting choice | Record assumptions and conditions requiring re-evaluation |
| System currently misbehaving or having an active exploit | Never use "technical debt" to downgrade priority | Handle via corresponding incident/security process |

The key condition is **a concrete trade-off between present benefit and future technical cost/risk**, not merely "something is missing."

## 2. Why Not Fix Every Debt Item Immediately?

Every technical decision carries an **opportunity cost**. Spending two weeks removing an ugly abstraction means those two weeks are not spent on customer-impacting bugs, security upgrades, or vital product needs.

Some debt items:
- Reside inside a feature scheduled for removal.
- Are annoying yet rarely edited with few dependents.
- Only become significant as load or variants grow.
- Can be temporarily controlled via limits, tests, and observability.
- Need real data to pick the target architecture; rewriting too early can pick the wrong direction.

On the flip side, some debt **cannot wait**:
- Leads to billing bugs or data loss in critical flows.
- Leaks data or bypasses authorization checks.
- Causes repeated severe timeouts/incidents.
- Prevents mandatory changes from being made safely.
- Has already breached confirmed operational limits.

Therefore, the helpful question is not "Is there debt?" but:

> **Given current evidence and context, should we accept, monitor, or pay down this debt; and what would flip that decision?**

## 3. Three Distinct Decisions

### 3.1. Conditional Acceptance of Debt

**Accepting** means the team recognizes the limitation, assessed the risk, and **deliberately chooses not to remediate now**. This decision does not mean forgetting it.

Acceptance can be sensible when:
- Blast radius is small and bounded.
- Risk is controlled by existing safeguards.
- Unfixed impact is lower than the opportunity cost of fixing immediately.
- The limitation violates no mandatory safety, security, or correctness rules.
- An event or timeframe exists to **re-evaluate** if conditions shift.

Example: an internal tool is restricted to processing at most a few hundred rows, has validated inputs, and sits outside critical transaction paths. Moving immediately to a distributed pipeline could be over-engineering. The team can accept the simple approach within declared bounds.

**Unconditional acceptance** like "leave it until someone has time" gives future maintainers no clue when action is required.

### 3.2. Monitoring Debt by Signals

**Monitoring** fits when risk depends on uncertain factors, such as load growth, policy edit counts, or error frequency.

Monitoring means:
- Defining **observable signals**.
- Setting **thresholds or trigger events**.
- Assigning someone to watch signals and decide.
- Specifying the action when thresholds fire.
- Setting periodic review checkpoints if signals stay inconclusive.

Example: a report export endpoint is currently fast enough up to 500 rows/customer. The team knows returning the full list will fail for larger customers, yet lacks evidence to build background exports immediately. They can track **rows per report, p95/p99, memory, and timeouts**. Once a confirmed condition triggers, move to pagination or async export.

**A dashboard with no owner or action threshold** is passive watching, not effective debt management.

### 3.3. Paying Down Debt

**Paying down** means making changes that reduce or remove the debt's cost/risk. Depending on the case, actions include:
- Refactoring to separate responsibilities and reduce coupling.
- Writing characterization tests, contract tests, or integration tests for unprotected boundaries.
- Migrating to an API with a clearer contract.
- Moving data via safe migrations.
- Adding resource limits, timeouts, or idempotency.
- Making verified architectural shifts to handle increased load.
- Completely removing unused legacy code.

"Paying down debt" **does not necessarily mean a full rewrite**. Often a small tested step solves the biggest risk, whereas rebuilding from scratch opens unnecessary new risks.

### Quick Comparison Table

| Action | When Appropriate | Mandatory Clarifications | Common Mistakes |
| --- | --- | --- | --- |
| **Accept** | Controllable risk, immediate fix benefit insufficient | Rationale, scope, limits, review point | Marking "accepted" with zero accountability |
| **Monitor** | Risk can grow, data needed to decide | Metrics/events, thresholds, watcher, response | Creating dashboards without triggers |
| **Pay down** | Risk already significant, blocks changes, or mandatory duty | Goal, solution, tests, rollback, closure criteria | Broad refactors lacking tests or post-measurement |

## 4. What Do Explicit Conditions Include?

A debt decision should be specific enough that nobody has to ask "so when do we actually fix it?"

A useful set of conditions can cover:

1. **Scope:** affected code, APIs, business flows, data, and user groups.
2. **Current assumptions:** user count, data size, load level, or policy variant count.
3. **Identified risks:** what can fail, consequences, and who is affected.
4. **Current safeguards:** tests, input limits, rollback, alerts, permission checks, or manual ops steps.
5. **Signals:** which metrics, events, edit counts, or errors show assumptions no longer hold.
6. **Triggers:** concrete values or events mandating re-evaluation/implementation.
7. **Owner:** who is accountable for checking signals and deciding; not just an anonymous "team."
8. **Timing:** next review checkpoint or deadline ahead of a known milestone.
9. **Treatment plan:** expected change direction, test scope, and dependencies needing coordination.
10. **Closure criteria:** what evidence shows risk dropped sufficiently, not merely a ticket moved to Done.

Not every minor debt item needs a long document. However, **high-risk debt needs sharper conditions**. A short note anyone can apply accurately beats a long form nobody maintains.

### Example of Inadequate Conditions

> "Export code is unoptimized. Monitor when free. Rewrite later."

Problems:
- Identifies no CPU, memory, I/O, or error bottleneck.
- Lists no current load or data size.
- Lacks metrics, triggers, and an owner.
- "Rewrite" has no verification criteria.

### Example of Actionable Conditions

> "Order history export endpoint currently returns all records in memory; capped at 2,000 rows to protect resources. Monitor requested row counts and p95. When any tenant routinely exceeds 1,500 rows, p95 exceeds 400 ms across three days with sufficient samples, or product commits to exporting over 2,000 rows, schedule migration to async export or pagination before raising limits. Owner: Orders team; review monthly. Never raise the hard limit without load tests and an ops plan."

Numbers are **hypothetical for learning**. Real systems must base thresholds on SLOs, memory, workload, and product needs; never copy 2,000 rows or 400 ms mechanically.

## 5. Distinguishing Risk Acceptance from Ignoring Mandatory Fixes

Technical debt timing is negotiable **only when the organization retains a choice**. Severe payment-path bugs, data loss, authorization breaches, or confirmed security flaws must not be postponed by relabeling them "acceptable debt."

Distinguish:

| Situation | Priority Treatment |
| --- | --- |
| Evidence of orders miscalculating totals | Handle incident/correctness first, analyze root cause and prevention |
| Users can view another account's orders | Handle authorization flaw by severity and security process |
| An O(n²) algorithm with bounded small inputs, violating no SLOs | Can accept or monitor with limits and triggers |
| Missing tests around a rarely changed module | Evaluate by impact, change frequency, and regression likelihood |
| EOL library or one with known vulnerabilities | Prioritize by security risk and update policy, not code aesthetics |
| Legacy API still used by partners | Plan compatibility/migration; do not delete unconditionally |
| Feature scheduled for retirement in one month | Can limit edits while still ensuring safety for remaining lifetime |

**User correctness and safety are not "interest you can temporarily skip" when consequences are real.** Where legal, compliance, or mandatory controls apply, acceptance thresholds and sign-off authority follow organizational policy, never an individual developer's unilateral call.

## 6. Assessing Risk by Likelihood, Impact, and Detectability

You cannot prioritize all debt merely by **lines of bad code**. Consider:

- **Consequence if risk occurs:** data loss, wrong charges, outage, partial or total user impact.
- **Likelihood:** conditions exposing the limit; load, business shifts, rare events.
- **Detectability before impact:** tests, metrics, canaries, alerts, logs, reconciliation.
- **Recoverability:** availability of rollback, replay, backups, or compensation.
- **Change frequency:** edited weekly or nearly untouched.
- **Blast radius:** does changing one place affect many APIs, jobs, or services?
- **Cost of delay:** does waiting another quarter make migration harder as data piles up?
- **Remediation cost:** effort, regression risk, cross-team dependencies, operations.

### Qualitative Evaluation Matrix

| Impact If Failure Occurs | Low Likelihood | High Likelihood |
| --- | --- | --- |
| **Low** | Usually acceptable; review periodically | Monitor or remediate if recurring costs accumulate |
| **High** | Needs strong controls and risk-owner sign-off | Prioritize early; may require immediate fix |

The matrix only helps **ask questions**, not replace expert judgment. Security risks with hard-to-estimate probabilities yet severe consequences may still demand immediate action. If a risk is mandatory to fix, never downgrade it just by labeling it "unlikely."

### Avoid False-Precision Scoring

A table scoring "likelihood 3, impact 4, total 12" aids quick comparison, yet **12 is not an absolute unit of risk**. Two items with identical scores can have vastly different consequences: one causes unrecoverable data loss, while the other slows down a rarely used screen.

When scoring, document **criteria and rationale**, alongside factors scores miss such as security obligations, external deadlines, or other projects' dependencies.

## 7. Cost of "Debt Interest": When Debt Makes Changes Harder Over Time

A strong indicator of debt is **rising turnaround time for similar changes** due to working around old constraints.

For example, a discount rule is copied in:
- Online checkout.
- Partner order batch import.
- Invoicing.
- Reconciliation reports.

Whenever policy changes, the team hunts down four sites, coordinates releases, and checks discrepancies. When mobile checkout arrives, a fifth copy appears. **Edit locations** increase, as does the risk of missing one.

Observable signals include:
- Increasing time from requirement to merge/deploy in that area.
- Same module repeatedly edited across many files for one rule.
- Recurring regression bugs after similar edits.
- PRs requiring manual steps or memory-dependent checklists.
- Test gaps and verification duration making the team hesitant to edit.
- Long onboarding because responsibility boundaries are unclear.

These are **correlated signals**, not proof that all delays come from debt. Turnaround time also depends on reviews, unclear specs, CI infra, or staffing. Investigate root causes before deciding to refactor.

## 8. When Should Debt Be Accepted? A Bounded Example

Suppose an internal reporting tool currently has only 30 users, the largest customer has ~500 orders, and exports happen on demand. The tool takes a simple path: load order rows and build the report in memory.

**Conditional acceptance** can be reasonable if:
- Reporting never bypasses access controls.
- Row count and size caps prevent memory exhaustion.
- Outputs are verified accurate on current cases.
- Data volume and latency are observed.
- Current service levels satisfy confirmed needs.
- Clear behavior exists if limits are exceeded, instead of unbounded allocation.
- A trigger and plan exist to move to pagination/async when demand grows.

The decision is **unreasonable** if the report handles critical payments, times out frequently, or data already exceeds current capacity.

Accepting debt never means hiding limits from users. If exporting at most 2,000 rows, the API must **state the limit clearly**, provide an appropriate message, or point to another export path. Never silently truncate to 2,000 rows and report "export complete."

## 9. Java 17 Example: Reducing Risk Before Paying Off All Debt

This section illustrates **accepting a simple architecture within safe bounds**. We have an endpoint fetching order history for a customer. Currently the system lacks an async export flow; temporarily only small row counts are allowed.

**Assumed business conditions:**
- Customer ID is supplied by the application layer after authorization checks. The example skips authorization.
- Repository contract **returns at most the requested row count**, in a stable order suitable for future pagination.
- Return full history within the **2,000-row** cap; if more exist, **reject explicitly** rather than truncating and claiming success.
- For oversized histories, the temporary contract directs callers to another method or data-export workflow; long-term direction is background export/pagination.

### 9.1. Repository Contract Bounding Returned Data

~~~java
import java.util.List;
import java.util.Objects;

record OrderRow(String orderId, long totalVnd) {
    OrderRow {
        Objects.requireNonNull(orderId, "orderId");
        if (orderId.isBlank() || totalVnd < 0) {
            throw new IllegalArgumentException("invalid order row");
        }
    }
}

@FunctionalInterface
interface OrderHistoryReader {
    /**
     * Returns up to limit rows in the contract's stable order.
     * When limit exceeds available rows, returns all rows.
     */
    List<OrderRow> findFirst(String customerId, int limit);
}

final class SynchronousReportLimitExceeded extends RuntimeException {
    SynchronousReportLimitExceeded(String message) {
        super(message);
    }
}

final class SynchronousOrderReportService {
    static final int MAX_SYNCHRONOUS_ROWS = 2_000;
    private final OrderHistoryReader reader;

    SynchronousOrderReportService(OrderHistoryReader reader) {
        this.reader = Objects.requireNonNull(reader, "reader");
    }

    List<OrderRow> loadAllWithinLimit(String customerId) {
        if (customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException("customerId is required");
        }

        // Fetch 1 extra row to detect exceeding the cap.
        // Repository must enforce LIMIT at the data layer.
        List<OrderRow> rows = Objects.requireNonNull(
                reader.findFirst(customerId, MAX_SYNCHRONOUS_ROWS + 1),
                "reader returned null");

        if (rows.size() > MAX_SYNCHRONOUS_ROWS) {
            throw new SynchronousReportLimitExceeded(
                    "Use a paginated or asynchronous report");
        }
        return List.copyOf(rows);
    }
}
~~~

**Why is this better than unbounded loading?**

1. **Clear cap** instead of allocating an unchecked list.
2. **Fetching limit + 1** detects extra rows without returning partial data claimed to be complete.
3. Returned data is **copied** into an unmodifiable list, reducing caller mutation bugs after loading.
4. Limit errors are **explicitly typed**, letting the API layer map them per product contract.
5. The limit rule is named **MAX_SYNCHRONOUS_ROWS**, aiding observation and evaluation when needs shift.

**This remains a temporary solution**, not advice to dump entire datasets in single requests forever. It does not solve big-data exports; it places **safety guardrails** and explicit limits to buy transition time.

### 9.2. The Limit Must Be Enforced at the Data Read Layer

If the **OrderHistoryReader** implementation does this:

~~~java
// WRONG if the database has millions of rows:
// loads everything before slicing the list.
List<OrderRow> all = databaseLoadAll(customerId);
return all.subList(0, Math.min(limit, all.size()));
~~~

then the service still suffers memory/I/O exhaustion before checking the cap. The real adapter must bound rows **inside the query or retrieval mechanism**. It also needs a **stable sort order** when selecting initial rows to avoid unpredictable results.

A conceptual SQL example:

~~~sql
SELECT order_id, total_vnd
FROM orders
WHERE customer_id = ?
ORDER BY created_at, order_id
LIMIT ?;
~~~

Table names and syntax are illustrative; **LIMIT** support, parameterization, and query plans depend on the DBMS. Before production use, check indexes matching filter/order, permissions, response limits, and concurrent data updates.

**Do not** assume calling **findFirst(...)** is always fast merely because LIMIT is used. If the database must sort a huge set before applying LIMIT or lacks an index, p99 can still spike.

### 9.3. Unit Tests for Bounds and Explicit Rejection

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.Collections;
import java.util.List;
import org.junit.jupiter.api.Test;

class SynchronousOrderReportServiceTest {

    @Test
    void loadsSmallReportWithBoundedQuery() {
        OrderHistoryReader reader = (customerId, limit) -> {
            assertEquals("C-01", customerId);
            assertEquals(2_001, limit);
            return List.of(new OrderRow("O-001", 120_000L));
        };

        var service = new SynchronousOrderReportService(reader);

        List<OrderRow> result = service.loadAllWithinLimit("C-01");

        assertEquals(1, result.size());
        assertEquals("O-001", result.get(0).orderId());
    }

    @Test
    void refusesToClaimOversizedReportIsComplete() {
        OrderHistoryReader reader = (customerId, limit) ->
                Collections.nCopies(
                        limit, new OrderRow("O-001", 120_000L));

        var service = new SynchronousOrderReportService(reader);

        assertThrows(
                SynchronousReportLimitExceeded.class,
                () -> service.loadAllWithinLimit("C-01"));
    }

    @Test
    void rejectsMissingCustomerId() {
        OrderHistoryReader unusedReader =
                (customerId, limit) -> List.of();

        var service = new SynchronousOrderReportService(unusedReader);

        assertThrows(
                IllegalArgumentException.class,
                () -> service.loadAllWithinLimit(" "));
    }
}
~~~

The example uses **JUnit Jupiter (JUnit 5)**. Tests verify the temporary contract: query limit passes through properly, small reports return in full, and oversized reports are never silently truncated.

Still, stubbed tests **do not prove the real SQL adapter enforces LIMIT**, nor test memory, huge row counts, or p99. Those risks need integration tests with a representative database and load tests matching realistic datasets.

**A cap is a risk mitigation; the cap itself needs testing and monitoring.** Once demand surpasses the cap, never silently bump the constant from 2,000 to 20,000 just to make a new requirement "green" without evaluating resources.

## 10. From Java Example to Conditional Debt Decision

The team can record the debt like this:

| Decision Component | Illustrative Content |
| --- | --- |
| **ID** | DEBT-EXPORT-017 |
| **Scope** | Order history report endpoint; currently synchronous |
| **Smell/risk** | Large result sets inflate memory, serialization, latency |
| **Benefit of keeping temporarily** | Avoids investing in background export while demand stays small |
| **Current contract** | Full export up to 2,000 rows; above limit returns guided error |
| **Controls** | Adapter-level cap, boundary tests, timeouts, rows/latency/error metrics |
| **Signals to monitor** | Rows per request, p95/p99, limit-exceeded errors, heap/GC |
| **Review trigger** | Tenant routinely above 1,500 rows; or p95 > 400 ms three straight days with enough samples |
| **Mandatory action trigger** | Product commits to >2,000-row exports; OOM/severe timeouts; SLO breached |
| **Remediation path** | Stable pagination or async export with job ID, permissions, and status |
| **Owner** | Specific assigned Orders/Reporting service owner |
| **Review cadence** | Monthly and before onboarding large customers |
| **Closure criteria** | Meets large-export needs with passing measurements, tests, and recovery plan |

**Thresholds are examples**, not universal defaults. In real environments, define what "routinely" means in counts/timeframes, how many requests are "enough samples," and over what window p95 is computed. Otherwise, triggers remain open to arbitrary interpretation.

### Three Decision States in This Situation

- **Accept** while large-export demand is absent, metrics look healthy, limits are communicated, and risk is controlled.
- **Monitor** as order counts climb and scaling timing is unclear; metrics must be reviewed on schedule with thresholds.
- **Pay down** ahead of launching large-export features, or once limits/SLOs are breached and real impact appears.

Do not confuse "monitor" with "wait until an outage occurs." Triggers need **early warning thresholds** giving the team time to adapt safely.

## 11. Good Triggers Must Link to Actions

A trigger is valuable when it answers both **when** and **what happens next**.

| Weak Trigger | Why Weak? | Actionable Trigger |
| --- | --- | --- |
| "When system gets slow" | Undefined slow, where, or when | "Export endpoint p95 breaches agreed SLO across 3 days with sufficient samples → owner opens remediation task and isolates bottleneck" |
| "When there are many users" | Unclear load level | "Concurrent jobs reach 80% of operational limit during peak window → run load tests and adjust design" |
| "Next time we touch this code" | No scope or change scale | "When adding a second payment provider → extract adapter and contract tests before integrating" |
| "When bugs pile up" | Undefined | "Same category of regression appears a second time in 1 quarter → analyze test gaps and schedule remediation" |
| "Before release" | Unclear which release | "Ahead of approved 100-tenant expansion milestone → complete load tests and workload isolation" |
| "When we have time" | No accountable person | "At next month's planning cycle, owner re-evaluates debt and moves updated decision into backlog" |

A trigger can come from **metrics**, **business events**, **release milestones**, **new regulations**, or **planned architectural changes**. Not every trigger must be a number.

### Use Two-Tier Thresholds When Appropriate

For rising risks, it helps to distinguish:

- **Early warning threshold:** start investigating, measuring, designing solutions, or allocating planning capacity.
- **Mandatory action threshold:** halt further scaling or feature rollout until safety measures are proven.

Example:
- **1,500 rows**: review before many customers cross the limit.
- **2,000 rows**: current synchronous flow must not pretend full support; switch per contract.

If both thresholds sit too close, the team lacks time to act. If too far apart, you risk premature optimization costs. Pick using data and work lead time, not intuition alone.

## 12. Monitoring Debt Differs from Watching Every System Metric

Choose **metrics causally linked to the debt's risk**.

For example, a multi-responsibility class will not be diagnosed solely via CPU usage. Closer metrics might be:
- Number of distinct reasons forcing edits to the class.
- How many modules must change for a small requirement.
- Completion time for similar edits.
- Regressions originating in that class.
- Classes/tests impacted per change.
- Difficulty testing one rule without booting all infrastructure.

Conversely, for performance debt, metrics like **p95/p99, throughput, queue wait, connection pool wait, allocations, and error rates** fit better.

### Record Observations with Context

A figure like **p95 = 600 ms** is insufficient without knowing:
- Which endpoint or task.
- Measurement window and sample count.
- Incoming load and error rate.
- Data/customer size distribution.
- Running instance configuration and dependencies.
- Target SLO for comparison.

Likewise, "one PR edited 18 files" may result from a sensible refactor rather than debt. Examine the **reason for change** and actual outcomes.

**Never build dashboards just to have dashboards.** Metrics add value only when someone uses them to decide and has authority to act.

## 13. Keeping a Debt Register Without Turning It into an Endless TODO Dump

A **debt register** or technical debt backlog needs enough data for re-evaluation without absorbing every stylistic complaint.

Short record template:

~~~text
ID:
Title:
Scope and owner:
Current decision: ACCEPT / MONITOR / REPAY
Evidence: [tests, incidents, load metrics, change history]
Risk if kept as-is:
Current limits / safeguards:
Conditions under which acceptance stays valid:
Metrics or events to monitor:
Triggers and corresponding actions:
Review date / dependency milestone:
Remediation and verification plan:
Links to related tickets, ADRs, or docs:
~~~

Not every field is needed for minor debt. For debt in payment, authorization, or data flows, be more thorough so newcomers do not misinterpret boundaries.

### Statuses Should Reflect Real Decisions

Example simple workflow:

~~~mermaid
flowchart TD
    A[Spot limitation] --> B[Assess risk and evidence]
    B --> C{Needs fixing now?}
    C -- Yes --> D[Prioritize fix and verify]
    C -- No --> E{Can risk grow with conditions?}
    E -- Yes --> F[Monitor metrics, triggers, owner]
    E -- Negligible in scope --> G[Accept with bounds and review date]
    F --> H{Trigger fired?}
    H -- Yes --> D
    H -- No --> I[Periodic review]
    I --> B
    G --> J{Assumptions shifted or review date due?}
    J -- Yes --> B
    D --> K[Close when supporting evidence passes]
~~~

An **accepted** debt item can still be **monitored**. The three labels express the **primary priority/action decision**, not mutually exclusive technical types. As context shifts, update status.

### Prune Stale Backlog Items

Periodically ask:
- Does this limitation still exist in code?
- Is the feature still used?
- Do old assumptions still hold?
- Did another change resolve it incidentally?
- Did risk grow or shrink?
- Does the ticket have an owner?
- Are triggers yielding reliable signals?

Do not keep piling up hundreds of decisionless "clean up" tickets. An overloaded vague backlog buries real risks in noise.

## 14. Classify Debt to Pick the Right Treatment

Not all debt is paid with the same kind of work.

| Debt Category | Manifestation | Potentially Suitable Direction |
| --- | --- | --- |
| **Design / structure** | High coupling, multi-responsibility classes, circular dependencies | Refactor along change boundaries, split responsibilities, contracts |
| **Testing** | Missing tests on critical error paths/contracts | Characterization tests, contract tests, integration tests |
| **Data / schema** | Missing constraints, old schemas, vague historical rules | Verified migrations, versioned data, reconciliation |
| **Performance** | Returning full datasets, N+1, hot keys | Measure bottlenecks, pagination, batching, caching, or model change |
| **Operations** | Missing timeouts, retries, observability, runbooks | Add bounds, telemetry, error controls, game-day drills |
| **Dependencies / libraries** | Old versions, hard to bump, EOL | Tested upgrades, API swaps, compatibility plans |
| **Docs / knowledge** | Key decisions live only in memory | ADRs, contract specs, dependency diagrams, ops examples |
| **Security** | Weak checks or missing authorization | Assess by risk and security process; never defer arbitrarily |

A single debt item can span multiple categories. For instance, an overly complex repository can be both hard to test and generate N+1 queries. When planning, pinpoint the **highest-impact root cause** and required post-fix evidence.

## 15. Which Debt Should Be Prioritized First?

A system may hold dozens of debt items. To choose, place each in the context of **goals and upcoming change plans**.

### Prioritization Factors

1. **Current risk level:** could it cause severe bugs, outages, data loss, or leaks?
2. **Roadmap impact:** is a committed feature blocked by old structures?
3. **Cost of waiting:** will more data, callers, services, or harder migrations accumulate?
4. **Code touch frequency:** does a weekly-edited area pay more "interest" than untouched code?
5. **Ability to tackle piecewise:** is there a low-dependency, small risk-reduction step delivering early gains?
6. **Solution certainty:** are evidence and contracts clear enough, or is a spike/measurement needed?
7. **User impact:** does it noticeably improve reliability, speed, or availability?
8. **Opportunity cost:** which mandatory duties and product needs compete for this capacity?

### Comparing Three Example Debt Items

| Debt Item | Situation | Illustrative Decision |
| --- | --- | --- |
| **A. Missing proper transaction on inventory deduction** | Negative inventory already seen under concurrency | **High-priority fix**, not merely monitoring |
| **B. Synchronous report capped at 2,000 rows** | Currently max 500 rows, zero errors, hard limit + metrics | **Accept + monitor** with triggers |
| **C. Old helper with confusing variable names** | Rarely used and module retiring soon | **Time-boxed acceptance**; avoid pointless wide renaming |

Decisions can flip completely if context shifts. If B is about to serve 100 enterprise clients with tens of thousands of orders, debt B must be handled **before launching the feature**. If C suddenly becomes a critical code path, re-evaluate.

### Do Not Prioritize Solely by "Easy to Fix"

Closing many small tickets creates an illusion of productivity without lowering critical technical risk. Balance **valuable small wins** with changes required ahead of mandatory milestones.

Large debt can break into small steps: add tests first, create an adapter, move one caller, re-measure, then migrate the rest. That lowers risk compared to waiting for one big block of time to rewrite everything.

## 16. "Addressing Debt" Has Multiple Levels, Not Just Re-Architecting

Interventions can be organized by scope and cost:

| Intervention Level | Example | When Suitable |
| --- | --- | --- |
| **Contain immediate harm** | Limits, timeouts, alerts, DB constraints, permission checks | Need immediate risk reduction while long-term design is unready |
| **Wrap in tests** | Characterization tests for legacy code | Preparing safe refactors and catching unintended shifts |
| **Reduce coupling piecewise** | Extract policy, push I/O behind interfaces, separate pure logic | Clear single reason to change and small migration path |
| **Change data structures/flows** | Pagination, async jobs, batching, outbox | Evidence shows current architecture cannot keep up |
| **Full replacement** | Move to new service/module | Current approach cannot be fixed safely or costs far more to maintain |

**Mitigation does not mean the debt is fully paid.** In the report example, a hard limit protects RAM, yet users needing large exports remain unserved. Never close a "scalability solved" ticket merely because you added `if (rows > limit)`.

Conversely, once a small refactor brings risk and change cost to target, there is **no need** to push all the way to a full rewrite.

## 17. Testing Before Refactoring: Which Behavior to Protect?

Hard-to-read debt code often encodes edge cases nobody remembers anymore. Before changing it, uncover the real contract.

### Characterization Tests

**Characterization tests** capture current legacy behavior as a baseline when editing. They detect unexpected changes, yet **do not prove old behavior was always right**. If legacy code miscalculates money, never enshrine that bug as a permanent contract.

Reasonable workflow:
1. Gather real cases and boundary conditions.
2. Confirm with business owners which behaviors to keep and which are bugs to fix.
3. Write tests for the right contract and clearly label currently buggy cases.
4. Refactor incrementally, running regression tests.
5. Add integration tests for real boundaries that unit tests do not simulate.
6. Re-evaluate operational evidence after deployment.

### What to Test Based on Debt Type?

- **Design debt:** test public behavior, dependency boundaries, and edge conditions; avoid verifying every private helper.
- **Database debt:** integration tests with real schema, transactions, indexes, and representative data.
- **Authorization debt:** test allowed users, denied users, cross-user resources, and secondary API paths.
- **Performance debt:** load tests with realistic data distributions, p95/p99, resources, and error rates.
- **Protocol debt:** contract tests for producers/consumers, serialization/deserialization, and versioning.
- **Historical data debt:** migration checks, numerical reconciliation, and rollback or replay ability.

A "behavior-preserving" refactor PR can still break **side effects, timing, ordering, caching, or transactions**. "No behavior change" must tie to the contract, not just return values in a few simple tests.

## 18. Technical Debt Across Multiple Teams and External Dependencies

Debt may lie outside one team's sole control:
- Multiple services share a schema or library.
- An API must preserve compatibility for partners.
- Database migrations depend on operations release windows.
- An old module is still called by already-shipped mobile apps.
- Business policies need sign-off before changing.

In such cases, "owner" needs clarity:
- Who **decides** treatment and risk acceptance level.
- Who **executes** each piece.
- Who **approves** contract or migration changes.
- Who **monitors** signals in the interim.

Writing "coordinating teams" does not count as assigning accountability.

### When Remediation Needs Controlled Migration

Example replacing API v1 with API v2:
1. Define the v2 contract and required compatibility level.
2. Add adapters or transition support mechanisms.
3. Onboard consumers in batches.
4. Monitor legacy API errors/usage.
5. Announce deprecation sunset dates per policy.
6. Remove the legacy path once evidence shows consumers migrated and rollback plans fit.

During transition, **two versions may coexist intentionally**. That is not necessarily bad knowledge duplication, provided there is an **authoritative contract source**, tests, and removal conditions.

## 19. Tracking Debt Interest Numerically Without Losing Meaning

Teams may want to calculate **cost of debt** in person-hours. This is a **management estimate**, helpful within proper bounds.

Illustrative example:

- A code area adds ~**2 extra hours** per change for coordination and checks.
- Last quarter had **8 similar changes**.
- Estimated extra cost: **2 hours × 8 = 16 hours/quarter**.

If refactoring is estimated at 12 hours and eliminates most recurring cost, it may be worth considering.

Do not treat this as a complete calculation:
- Next quarter's change count may differ.
- Two hours is an estimate, not necessarily from one single cause.
- Refactoring itself introduces bugs, review, and migration effort.
- Benefits include **risk reduction**, hard to convert into hours.
- New requirements may arrive making a different solution necessary.

Therefore, person-hour figures should supplement **risk and contract assessments**, not replace them.

### Remediation Cost Also Carries Uncertainty

A "3-day refactor" estimate can grow upon discovering:
- External clients calling the API.
- Legacy data violating the new model.
- Missing regression tests.
- Other modules implicitly relying on execution order.
- Required migration and post-deploy monitoring.

Sometimes a **short spike** to measure, map dependencies, and confirm contracts pays off better than committing to a large fix on thin information.

## 20. When Must Accepted Debt Be Re-Evaluated?

Even with zero alerts firing, re-evaluate when:
- Customer count, data size, or traffic deviates from assumptions.
- The module starts getting edited more frequently.
- New product features require edits in the same area.
- Libraries or platforms reach end of support.
- System incurs new security, privacy, or compliance duties.
- Operational setups or upstream dependencies change.
- A near miss occurs or a subtle bug surfaces.
- New testing tools sharply lower remediation cost.
- A scheduled-for-retirement feature stays alive longer than planned.
- The owner leaves the team without knowledge handover.

These events can **change the economics and risk equation**. Last year's sound decision may no longer hold in today's product version.

### Do Not Wait Until Triggers Become Incidents

If you know a migration takes four weeks while a new feature launches in two weeks, triggering at "fix when errors happen" is too late. Factor in remediation **lead time** and set thresholds early enough to finish before deadlines.

For critical systems, the right call can be **halting added load or delaying feature launch** until risk drops. That is proactive control, not a failure of debt management.

## 21. Common Mistakes in Managing Technical Debt

### 21.1. Calling Everything Disliked "Debt"

Without risk or change-cost evidence, backlogs flood with naming and formatting preferences. Use formatters for mechanical style and prioritize issues with real impact.

### 21.2. Using Debt to Justify Severe Bugs

Wrong money, data loss, or data leaks require serious triage. Never mark "technical debt, fix later" and bypass incident/security workflows.

### 21.3. Accepting Without Bounds

Deciding to "keep loading all data" with no input cap, no memory tracking, and no overflow response is accepting unbounded risk.

### 21.4. Monitoring Without an Owner

A slowly climbing chart with nobody reviewing or acting only records failure after it hits.

### 21.5. Setting Thresholds Without Defining Actions

"p95 over 400 ms" is just a number. Know **who does what** when it hits, within what timeframe, and whether load growth stops.

### 21.6. Prioritizing by Line Count or Code Smell Score

A long class can be stable, whereas a short conditional missing a permission check can be dangerous. Length and duplication scores are only signals to investigate.

### 21.7. Rewriting Everything Instead of Fixing the Cause

A big rewrite can recreate similar bugs, drop edge cases, and break existing contracts. Check if small steps reduce risk first.

### 21.8. Refactoring Without Protective Tests

Without knowing what legacy code does, preserving behavior is hard to claim. Establish contracts and matching tests first.

### 21.9. Closing Tickets After Adding a Workaround

Adding a timeout or hard limit can mitigate risk without solving full scalability or resilience needs. Distinguish **mitigated** from **resolved** where appropriate.

### 21.10. Never Revisiting Outdated Decisions

Debt accepted at 100 customers is not automatically acceptable at 100,000 customers. Set schedules or events to re-evaluate.

## 22. Case Study: Debt Decisions in an Order System

A team managing an ordering service faces three debt items:

**Item A — Shipping fee rule duplicated in three places.** A threshold change last month made preview differ from checkout. Though the team fixed the immediate bug, recurrence risk remains.

**Item B — Synchronous history export.** Report currently returns up to 2,000 rows with metrics and tests. A newly onboarded customer is expected to have 20,000 orders soon.

**Item C — Long, hard-to-read LegacyEmailFormatter class.** Rarely changed, used only in a feature with a scheduled shutdown date, zero logged bugs.

### Analysis of Item A

**Evidence:** Actual business mismatch already occurred, and the same rule sits in multiple places.

**Decision:** Prioritize **paying down**. Create one policy owner, test below/at/above thresholds, and ensure entry points share the contract. Do not retroactively apply the new policy to alter finalized invoices.

**Closure criteria:** No duplicate policy decisions remain across order creation flows; tests and reconciliation confirm consistent results.

### Analysis of Item B

**Evidence:** Current data is small, yet an upcoming expansion milestone far exceeds the hard limit and current capacity.

**Decision:** Do not wait for metrics to "cross 2,000." **Pay down before onboarding** via pagination or async export based on customer needs. Temporarily keep the cap to protect the service during rollout.

**Closure criteria:** Load tests on 20,000 orders/customer pass; permissions, completeness, timeouts, job states, and failure handling verified.

### Analysis of Item C

**Evidence:** Hard-to-read code yet rarely changed; feature retirement has a concrete date.

**Decision:** **Time-boxed acceptance**, fixing only mandatory bugs or security flaws. Record sunset date, owner, and re-evaluation condition if retirement slips.

**Review condition:** If the feature lives past schedule or significant change demand appears, re-evaluate debt instead of keeping it by default.

### Case Study Conclusion

All three items can be called debt, yet **the right decisions differ**. A already broke behavior, B is about to block a product commitment, and C may not merit heavy investment before removal. Decision quality comes from **evidence, conditions, and accountability**, not slapping on a "technical debt" tag.

## 23. Practical Decision Record Template: Short Yet Verifiable

A one-page note can read:

~~~text
DEBT: REPORT-SYNC-017
Decision date: [assessment date]
Owner: [responsible person/team]

Issue:
Order history report currently returns a list in one synchronous request.
At high row counts, latency and memory pressure risk growing.

Current evidence:
[row-count distribution, p95/p99, error rate, load tests, resource limits]

Decision:
TEMPORARILY ACCEPT + MONITOR.

Conditions where acceptance holds:
- Serves only confirmed product scope.
- 2,000-row cap enforced at data-retrieval layer.
- Exceeding cap returns clear message, never silently truncates.
- No unresolved SLO breaches or bugs.

Monitoring:
- Row counts per request and per customer tier.
- Endpoint p95/p99, errors, heap/GC.
- Monthly review.

Triggers:
- Row counts routinely > 1,500 or SLO degrades past set threshold:
  re-evaluate and schedule work.
- Commitment to serve customers > 2,000 rows:
  ship new solution before launch date.
- Resource exhaustion or severe risk:
  handle via incident process without waiting for periodic review.

Treatment direction:
Stable pagination or async export with job ID;
maintain permission checks and data controls.

Closure criteria:
Functional/integration/load tests pass on target workload,
ops metrics monitored, rollback clear.
~~~

The template helps only if numbers, owners, and dates are **filled truthfully and kept current**. Never copy illustrative thresholds into another project without confirming constraints.

## 24. Practice Exercises

### Exercise 1 — Classify Three Decisions

Given three situations:

1. An old processor has confusing variable names but retires in 6 weeks; zero logged bugs.
2. A module suffers frequent regressions from missing tests; major changes arrive next quarter.
3. A data export API is fast at 200 rows, yet large customers grew to 1,800 rows while the sync limit is 2,000.

Choose **accept, monitor, or pay down** for each case and state **conditions that would flip the decision**.

*Hint:* Weigh deadlines, risk level, upcoming changes, and headroom to limits. Avoid judging by code smell names.

### Exercise 2 — Turn a Vague TODO into a Decision

Existing TODO:

~~~java
// TODO: performance is bad; rewrite later.
~~~

Rewrite as a debt note covering:
- Specific technical limitation.
- Affected user contract.
- Evidence to measure.
- Accountable owner.
- Re-evaluation threshold.
- Action if threshold is crossed.
- Post-treatment verification criteria.

*Hint:* Without quantitative evidence yet, state **what to measure and over what period** instead of inventing numbers.

### Exercise 3 — Risk That Should Not Wait

An API lets users access others' documents by guessing IDs, yet the ticket is marked "technical debt, low priority."

Explain why that label is wrong for delaying it, what needs checking, and how to assign remediation.

*Hint:* This is an authorization issue at a resource boundary. Prioritize by impact and security process.

### Exercise 4 — Write a Two-Tier Trigger

A synchronous read service saw p95 climb from 120 ms to 250 ms in three months. Target SLO is p95 at most 400 ms. The team does not yet know if the rise comes from load or queries.

Propose:
- **Start investigation** threshold.
- **Mandatory action / scaling freeze** threshold.
- How to define measurement windows and sample sizes.
- Additional metrics to locate the bottleneck.
- Criteria distinguishing when scaling resources suffices vs. fixing queries.

*Hint:* Specific thresholds are unnecessary without data; what matters is a verifiable decision rule.

### Exercise 5 — Verify Debt Closure Conditions

A team refactors a service, cuts lines of code by 30%, and closes the ticket "technical debt resolved."

Answer:
- Does cutting lines prove debt is gone?
- Which tests protect behavior and side effects?
- Which metrics prove change cost or risk dropped?
- Could lingering dependencies or configs keep debt alive?

*Hint:* Closure conditions must tie to the **original goal**, not an easy-to-measure metric unrelated to risk.

### Exercise 6 — Debt Register with Versions and Owners

A team has 50 debt tickets: 20 lack owners, 15 say "clean up code," and 10 are over 2 years old without review.

Propose a 30-day cleanup process to:
- Verify which tickets still apply.
- Merge or close obsolete tickets.
- Prioritize high risks.
- Assign owners to monitored items.
- Set re-evaluation schedules/triggers.
- Weave verification into development plans without consuming all team capacity.

*Hint:* The goal is not hitting 0 tickets by wiping tags, but maintaining a list of **actively managed decisions**.

## 25. Knowledge Self-Check

**Question 1.** Must hard-to-read code always be refactored right away?

*Answer:* No. Weigh risk level, change frequency, cost of delay, product plans, and verifiability. Time-boxed acceptance is viable if risks are controlled.

**Question 2.** Does accepting debt mean no further tracking is needed?

*Answer:* No. An acceptance decision needs scope, conditions under which it remains valid, and a review date or event.

**Question 3.** Watching p95 with no alert recipient and no action on breach—is that enough?

*Answer:* No. Monitoring must connect to an owner, meaningful thresholds, timing, and concrete responses.

**Question 4.** Can missing permission checks be kept indefinitely just because fixing costs a lot?

*Answer:* Should not be. This can be a severe security issue requiring triage and remediation by process and impact, never deferred indefinitely under a debt label.

**Question 5.** Adding a hard limit to a big-data API—does that mean performance debt is fully paid?

*Answer:* No. It may only be a mitigation. If the product requires exceeding that limit, build a contract-compliant solution with proper tests.

**Question 6.** Why is "fix next time we touch this code" an unclear trigger?

*Answer:* It lacks change type, risk level, mandatory action, and deadline. An unrelated minor edit may not be the right moment; a major launch may demand fixing earlier.

**Question 7.** What proves a refactor truly reduced debt?

*Answer:* Goal-aligned evidence such as fewer edit sites per rule change, clearer tests and contracts, fewer regressions, improved ops metrics, or eliminated documented risks—not merely fewer lines.

**Question 8.** Are technical debt and bugs identical?

*Answer:* Not completely. Debt describes trade-offs raising future cost/risk; bugs are current behavior violating expectations. Debt can cause bugs, yet severe bugs require treatment by actual impact.

**Question 9.** Why can a sound acceptance decision today become wrong six months later?

*Answer:* Because load, data, roadmaps, security/compliance constraints, dependencies, and fix costs shift. Decisions must be revisited when assumptions break.

**Question 10.** Is naming an owner inside the ticket enough?

*Answer:* No. The owner must actively review signals, assess triggers, schedule decisions into plans, and ensure actions execute or hand off clearly.

## Takeaway

**Accepting, monitoring, or paying down technical debt** are three decisions requiring **evidence, risk assessment, scope, and explicit conditions**. Accept when current limits are safe enough and immediate fixes do not justify the cost; monitor when impact hinges on load, changes, or future milestones; pay down when debt causes significant risk, blocks mandatory needs, or breaches committed thresholds. Every decision should state **who is accountable, what is measured, when to re-evaluate, what action triggers, and what evidence permits closing the debt**. Good debt management does not aim to erase every code smell, but to protect the system's **reliability, understandability, and changeability** over time.
