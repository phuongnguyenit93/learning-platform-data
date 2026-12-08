# Documenting Assumptions and Conditions for Re-Evaluation

In software development, many technical decisions are valid only while certain conditions remain true: user count is still small, data changes infrequently, security requirements are defined, the team has enough time, or a library remains maintained. The problem often lies not in the decision itself, but in the fact that **the conditions making the decision sound have changed without anyone noticing**.

This lesson belongs to the **Context and Trade-Offs** chapter of **CODE_QUALITY_FUNDAMENTALS**, aiming to understand the properties that determine whether source code is **reliable, understandable, and changeable**. The core skill is articulating assumptions clearly, recording the basis of decisions, and defining **when to re-evaluate**, so code quality stays aligned with real context.

## 1. Why Do Technical Decisions Need Assumptions Attached?

Suppose a team chooses to load all order data into memory to generate a report. Early on, each file has only a few thousand records, runs once a day, and finishes quickly. This simple decision can be completely reasonable.

Six months later, the report runs hourly and data has grown tenfold. If a new maintainer only sees code reading the entire file, they may assume it was vetted for current scale. The system may start slowing down, running out of memory, or failing intermittently.

At that point, what is needed is not just the explanation “we chose to read into memory”, but also:

- **Initial assumptions:** what were the expected data size and run frequency?
- **Evidence:** were numbers based on measurements, business requirements, or estimates?
- **Trade-off:** what did the solution save, and what risk did it accept?
- **Re-evaluation conditions:** what quantitative signal or event shows the assumption no longer holds adequately?
- **Action and owner:** who checks and what is done when the signal appears?

Recording this turns a decision from a choice remembered only by the author into an **argument that can be inspected and adjusted**. It supports reviews, handovers, and incident response, and prevents a temporary compromise from becoming an indefinite constraint.

## 2. Distinguishing Facts, Assumptions, Constraints, and Decisions

These concepts are related yet not interchangeable.

| Concept | Meaning | Example in reporting system |
| --- | --- | --- |
| **Fact** | Something observed or verified at a point in time within a specific scope | “Across the last 30 runs, the largest file was 4.2 MiB”, noting measurement date |
| **Assumption** | Something provisionally treated as true when deciding; may lack full evidence or may change | “Next quarter, file size will usually not exceed 5 MiB” |
| **Constraint** | A limit that must be obeyed within the current scope | “The job must run on a machine with a 256 MiB heap limit” |
| **Decision** | The option chosen to meet goals under the conditions above | “Use whole-file loading before aggregating” |
| **Trade-off** | Benefit gained alongside cost/risk accepted | “Fast to implement, in exchange for memory usage scaling with data size” |
| **Revisit trigger** | A signal or event requiring the decision to be re-examined | “p95 file size exceeds 8 MiB for 7 consecutive days” |
| **Risk** | An adverse outcome along with its likelihood and impact severity | “Job runs out of memory during a sudden data spike” |

A **fact at time T** does not prove an assumption about the future. If measurements come from test data, explicitly state scope and confidence; do not call them representative production facts.

**Assumptions differ from requirements.** The requirement “do not lose records” must be guaranteed through design and testing. The assumption “data volume will grow slowly” is something that can be wrong and needs monitoring. Never use an assumption to weaken a mandatory requirement, especially regarding security, data, or user contracts.

## 3. Writing Testable Assumptions

A statement like “the system isn't big yet” is too vague: how small is not big, over what period, and based on what evidence? Useful assumptions must be concrete enough for others to understand **when they might stop holding**.

A recording template:

> **Within [scope / timeframe], we assume [testable condition] because [evidence or reasoning]. If [signal/limit], revisit [decision] due to [risk].**

Example:

> During the first three months, each report import is expected to have at most 10,000 rows because the last three test runs were all under 6,000 rows. If actual row count exceeds 8,000 across multiple consecutive runs, re-evaluate loading all data into memory because memory usage and processing time may rise significantly.

The numbers in the example **illustrate how to write it**, not universal thresholds for every system.

### 3.1. Fields Worth Recording

| Field | Question to answer |
| --- | --- |
| Assumption ID or name | How can others reference this assumption? |
| Scope and timeframe | Which environment, version, user group, and period does it cover? |
| Assumption content | What is being believed true? |
| Source and confidence | Measured, confirmed, or still a guess? Is the data still fresh? |
| Dependent decision | If the assumption is false, which choice must be revisited? |
| Consequences if wrong | How are correctness, security, performance, or maintainability affected? |
| Signal and revisit threshold | Who or what tool detects the trigger? |
| Owner | Who verifies and coordinates the next decision? |
| Review milestone | Scheduled review date or triggering event? |
| Status | Active, needs verification, changed, or superseded? |

Not every small assumption needs a long form. One line in a pull request description or issue can suffice. For decisions shaping architecture, data, or operational risk, keep a findable record with an owner and update history.

### 3.2. Confidence Levels Must Be Stated Honestly

These three statements carry very different meanings:

- **Verified:** “Maximum orders over the past 30 days was 70,000, taken from production metrics on 15/11.”
- **Reasoned estimate:** “Business expects traffic growth under 30% next quarter; no peak-season measurements exist yet.”
- **Unconfirmed:** “Likely only one team will use this feature; needs confirmation with the product owner before wide release.”

When confidence is low yet consequences if wrong are high, prioritize **measuring, experimenting, or controlling risk** before relying on that assumption.

## 4. Re-Evaluation Conditions Must Be Actionable

A revisit trigger is not a commitment to redesign immediately. It is a **signal to evaluate whether the current approach still fits**.

Conditions fall into three groups:

1. **Metric-based:** traffic, error rate, latency, memory usage, deployment time, change cost, or incident counts.
2. **Event-based:** adding an integration partner, launching a new region, regulatory changes, introducing real data, upgrading dependencies, or changing infrastructure limits.
3. **Time-based:** after a release, before peak season, after 30 days in operation, or at a quarterly review.

Examples of how to phrase them:

| Vague statement | Actionable condition |
| --- | --- |
| “Optimize when data gets large” | “If p95 input size exceeds 8 MiB over 7 days, measure peak heap and compare streaming reads” |
| “Add permissions when there are many users” | “Before granting access outside the ops team, review authorization model and audit logging” |
| “Fix if cache causes bugs” | “If stale-data reports exceed the contracted 5 minutes, re-evaluate TTL and invalidation mechanism” |
| “We'll split layers later” | “When adding a second data source with different processing rules, review the boundary between data reading and business logic” |
| “Remember to check later” | “Owner reviews assumption at the end-of-quarter operational review” |

Thresholds should be **tied to technical or business reasons**: committed response times, memory budgets, tolerable error rates, or actual maintenance effort. If a threshold is only a temporary alert value, mark it clearly so it can be tuned once real measurements arrive.

Not everything reduces to a precise number. For example, the event “data starts containing personal information” can trigger a security review immediately without waiting for a traffic count.

## 5. Complete Example: Deciding to Process a Report in Memory

A development team needs to deliver an order summary report in Java. Currently a periodic job runs on an internal machine. The team weighs two approaches:

- **Option A:** read all rows, then compute aggregations in memory. Easy to implement and debug on small sets.
- **Option B:** process row by row or paginate. More complex around state management, input errors, and testing, yet less dependent on loading all data at once.

Choosing A can fit **if data is small enough, job failure impact is controllable, and the team has signals to re-evaluate**.

### 5.1. Concise Decision Record

~~~markdown
# ADR-012 — Process report by reading full input
Status: Conditionally accepted (hypothetical example)
Date: 2026-11-16
Owner: Reporting dev team

Context:
- Read-only report generation job running once per day.
- Host machine has a 256 MiB heap limit.
- Need to complete initial version for small usage scope.

Decision:
- Read the entire file into memory for aggregation.
- Bound input size and return a clear error if the limit is exceeded.

Assumptions:
- A1: In the first 3 months, files are typically <= 5 MiB.
- A2: Run frequency does not exceed once/day.
- A3: Job is read-only and outputs can be regenerated from source data.

Evidence:
- Test numbers on currently available representative data; peak season not yet measured.
- Limits and figures must be re-checked before using new data.

Trade-offs:
- Pro: simple, fast to implement, easy to test on small data.
- Con: memory usage grows with data; risk when input spikes.

Revisit triggers:
- R1: p95 file size > 8 MiB for 7 consecutive days.
- R2: Measured peak memory > 60% of heap limit across 3 runs.
- R3: Requirement emerges to run more often or write/modify data.
- R4: Scheduled review after 30 days of operation.

When triggered:
- Re-measure runtime, memory, and actual usage.
- Compare streaming reads, pagination, or aggregating at source.
- Record decision to keep or replace, with rationale.
~~~

**Note:** team names, thresholds, and dates above are illustrative. In a real project, replace them with actual owners, measurements, and limits.

The record helps successors see *why* the simple solution was chosen. If data does not grow and the job keeps running steadily, the decision can be **kept after review**. Conversely, if writing data is required, the risk changes nature and both correctness and recoverability must be re-assessed, not just performance.

### 5.2. Expressing a Constraint in Java

To prevent large inputs from exceeding the original design scope silently, file size can be checked before reading:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

final class ReportInputPolicy {
    // Illustrative limit: must be chosen based on real measurements.
    private static final long MAX_FILE_BYTES = 10L * 1024 * 1024;

    static void validateInput(Path file) throws IOException {
        long size = Files.size(file);
        if (size > MAX_FILE_BYTES) {
            throw new IllegalArgumentException(
                    "Input file exceeds supported size: " + size);
        }
    }
}
~~~

This check helps **fail fast on some out-of-bounds cases**. It does not alone guarantee the job will not run out of memory: representing rows and Java objects can take more memory than raw file size, and the file might change after checking. Decisions still require measuring peak memory, handling errors clearly, and choosing an appropriate reading strategy.

Additionally, the **execution rejection threshold** and the **re-evaluation trigger threshold** serve different roles: 10 MiB is an illustrative limit to reject execution; 8 MiB is a signal to evaluate before hitting the limit. Do not confuse an early warning with proof that the system is broken.

### 5.3. Developments Several Months Later

Suppose new measurements show p95 input reaching 9 MiB for over a week. Trigger R1 has fired. The team can:

1. Confirm metrics, ruling out measurement bugs or input format changes.
2. Measure runtime and peak heap with a currently representative dataset.
3. Prototype a streaming version on the same test cases, comparing correctness and implementation cost.
4. Choose to keep A for another phase with a justified new limit, or switch to B if benefits are clear.
5. Record the new decision, link the old record, and update monitoring conditions and owners.

Trigger R1 creates an **obligation to inspect**, rather than automatically proving B is better. That is the essence of responsible trade-off management.

## 6. How to Organize Re-Evaluation

A record is valuable only when there is a way to detect and act on signals.

### 6.1. Tie Signals to Verifiable Sources

Examples:

- Traffic and latency: metrics or dashboards with clear units, time windows, and aggregation methods.
- Memory usage: stats from real runs, capturing peak values too.
- User counts and new needs: product requests, operational feedback.
- Modification cost: number of edit locations, regression bugs, cycle time for similar changes.
- Dependency changes: API deprecation notices, platform upgrade schedules, security advisories.

An average metric can hide worst cases. For response time or data size, **p95/p99, peak values, and trends** add vital visibility. Still, record the time window and sample size to avoid concluding from a few noisy points.

### 6.2. Build a Process When Signals Appear

~~~mermaid
flowchart TD
    A[Decision recorded with assumptions] --> B[Monitor metrics, events, and review dates]
    B --> C{Revisit trigger fired?}
    C -- Not yet --> B
    C -- Yes --> D[Verify facts and new context]
    D --> E[Evaluate options and risks]
    E --> F{Does current option still fit?}
    F -- Yes --> G[Record reason to keep and new thresholds if needed]
    F -- No --> H[Plan change and verification]
    G --> B
    H --> I[Update decision, test, and monitor]
    I --> B
~~~

Once a trigger fires, do not close it with just “looked at it”. Minimum outcomes should state: **what was checked, what was concluded, who agreed, and what next step or revisit milestone follows**. If the decision leads to code edits, carry out appropriate testing and impact assessment.

### 6.3. Choose the Right Storage Place

| Decision scale | Possible place to record | What to ensure |
| --- | --- | --- |
| Local compromise in a small change | Pull request or issue | Assumptions, impact, revisit triggers easy to find |
| Component/system-level decision | ADR or design doc in repository | Rationale, alternatives, links to subsequent changes |
| Deferred improvement creating maintenance cost | Technical-debt backlog | Cost, risk, owner, conditions to prioritize |
| Limit needing continuous monitoring | Metrics, alerts, and ops docs | Signal has a measurement source and a recipient, not just prose |

Code comments help when an assumption explains a non-obvious piece of logic; however, they do not replace a broader decision record. If repeating the same information in multiple places, keep **one canonical source** and link to it to avoid conflicting copies.

## 7. Calibrate Documentation to Lifespan and Impact

Do not apply a heavy documentation template to every snippet. Detail can scale with usage duration, blast radius, and recovery difficulty.

### Experimental Code

For a PoC using mock data, a few lines may suffice: hypothesis to test, test conditions, measured results, conclusion limits, and end date. The **revisit trigger** can be “before using real data or going to production, re-verify scale and safety”.

Writing too much documentation can slow learning; lacking assumptions causes experiment results to be over-interpreted. “Ran on 100 mock records” does not prove “safe for one million real records”.

### Internal Tools

If a script runs once and is reversible, an issue note sometimes suffices. If the tool processes real data or runs periodically, record permissions, inputs, re-run safety assumptions, result verification steps, and risk-detection conditions. A change “from read-only to write permission” is a mandatory revisit trigger even if few lines changed.

### Long-Lived Code

For services with many users and years of maintenance, keep decision history, owners, correctness and performance evidence, compatibility notes, API boundaries, and monitoring mechanisms. When business requirements or infrastructure change, re-evaluate related assumptions alongside code and tests.

The overarching principle: invest proportionally in **reliability, understandability, and changeability** within the specific context. These attributes relate yet are not identical: data safety may need priority before optimizing scalability.

## 8. Trade-Off Between Certainty and Measurement Cost

You cannot verify every assumption before deciding. Measuring and experimenting also consume time, infrastructure cost, and deployment effort. Prioritize with two questions:

1. **If the assumption is wrong, how large is the damage?**
2. **What is the cost and speed of verifying the assumption?**

Examples:

- “Is a variable name clear enough to the team?” can usually be settled in regular review without setting up metric pipelines.
- “Can data be recovered if an update job fails?” has high consequences; verify backup/restore and immediate stop controls before running live.
- “Will traffic grow modestly or spike sharply?” may not be precisely measurable yet; record estimated bounds, monitoring plans, safety limits, and update checkpoints.

Systems also carry **implicit assumptions**: “clocks across machines stay synchronized”, “third-party API always returns well-formed data”, “only one process handles a given task at a time”. These often become bug sources when environments shift. Architecture reviews should hunt for high-consequence premises nobody wrote down.

An **accepted** assumption does not mean zero controls. If residual risk is high, add limits, alerts, recovery plans, or immediate design adjustments rather than just adding a line saying “will review later”.

## 9. Common Mistakes

**Recording the decision without its accompanying conditions.** “Use local cache” leaves out assumptions on instance count, data freshness, or synchronization. Successors struggle to tell when the decision stops fitting.

**Writing assumptions as immutable facts.** “The system only has 100 users” may be true today yet false after launch. Record source, verification date, scope, and review milestone.

**Setting vague triggers or triggers nobody monitors.** “Review if performance degrades” yields no operational signal. Set concrete thresholds and someone responsible for receiving them.

**Inventing overly precise thresholds without data.** A round number does not automatically become an engineering standard. Mark it as a trial threshold, explain why it was picked, and note when to tune it.

**Treating a trigger as an immediate rewrite order.** Architectural changes can introduce greater risk than the current issue. Inspect evidence first, compare options, and explicitly record the decision.

**Failing to update history.** When scope, dependencies, or requirements shift, an old record still marked “active” misleads readers. Mark it superseded, link the new record, and keep historical context.

**Using documentation to delay fixing severe bugs.** A bug capable of data loss or security exposure must be handled according to real impact. Writing assumptions and review dates does not substitute for needed safeguards.

**Turning every minor decision into a long meeting.** Overly heavy recording processes cause teams to stop updating them. Save just enough for others to understand and verify decisions, raising detail as risk grows.

## 10. Ready-to-Use Short Template

~~~markdown
### Decision: <name>
- Date / owner:
- Goal and scope:
- Chosen option and rationale:
- Alternatives considered:
- Assumption A1: <condition + applicability period>
- Evidence / confidence level:
- Trade-off and risk if A1 fails:
- Revisit trigger: <metric + threshold + window> or <event>
- Detection method / recipient:
- Action when triggered:
- Scheduled review milestone:
- Status and link to follow-up decision:
~~~

Three quick checks before finalizing:

- **Verifiability check:** could someone uninvolved in the decision tell what would invalidate the assumption?
- **Accountability check:** if the trigger fires tomorrow, does someone know and is there a place to record the conclusion?
- **Quality check:** if the assumption stops holding, which aspect of correctness, understandability, or modifiability is affected?

### Self-Practice Exercise

A team runs only one service instance writing data and chooses not to implement distributed locking. The team expects to run multiple instances later. Propose one assumption and one revisit trigger.

**Suggested solution:**

- **Assumption:** at the time of the decision, only one process is permitted to execute update jobs that could conflict on the same group of records.
- **Risk if wrong:** two processes may overwrite each other or double-process, corrupting data.
- **Revisit trigger:** before deploying a second instance capable of running the same job, or before adding parallel workers, re-evaluate access coordination and operation idempotency.
- **Action:** simulate concurrent execution, clarify consistency requirements, then pick transactions, conditional updates, locks, or coordination suitable for the data store. Do not assume distributed locking is the only option.

In this example, the revisit trigger is a **concrete architectural event**, rather than waiting until data corruption occurs.

## 11. Conclusion

Documenting assumptions and revisit triggers is how you preserve the **rationale behind technical decisions** over time. By stating context, evidence sources, risks, and trigger signals, teams can choose a rightly sized simple solution while knowing when adjustments are due.

A good record keeps **CODE_QUALITY_FUNDAMENTALS** code **reliable when circumstances shift, understandable to successors, and changeable when initial assumptions no longer fit**. Revisit triggers turn trade-offs into manageable choices, instead of open-ended “we'll deal with it later” promises.
