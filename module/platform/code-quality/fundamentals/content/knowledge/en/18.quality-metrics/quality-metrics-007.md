# Change Frequency, Defect History, and Areas to Prioritize

In a system that has run for years, not all code carries the same risk. Some classes rarely change, some modules are edited in almost every release, and certain areas suffer recurring regressions. When review, testing, and refactoring capacity are limited, a team needs to know **what to inspect first**.

However, **high change frequency does not automatically prove poor code**, just as **many logged bugs do not automatically point to fault in one person or one file**. These numbers are only helpful alongside business criticality, change type, test quality, and failure impact.

This lesson belongs to the **Quality Metrics** chapter of **CODE_QUALITY_FUNDAMENTALS**. Aligned with the module's goal, metrics should help build source code that is **reliable, understandable, and easy to change**. Here we focus on combining **change history**, **defect history**, and **risk context** to identify *hotspots*—areas worth investing verification and improvement effort—without turning numbers into an unfounded leaderboard.

## 1. Why Identify Priority Areas?

Suppose a repository holds thousands of Java files. A team can allocate effort in several ways:

- Read and refactor the longest classes.
- Add tests to every class with low coverage.
- Fix whichever module caused the latest production incident.
- Focus on code modified often with repeated regressions.
- Prioritize flows handling money, permissions, or sensitive data even when edited rarely.

No single heuristic always wins. A long, stable, low-impact class may be far less urgent than a small class edited every week that directly computes billing and repeatedly breaks.

A more helpful question is:

> **Which code area is most likely to cost the team significant effort or cause severe consequences if it keeps changing without stronger controls?**

Combine at least three dimensions:

1. **Exposure to change:** is the area edited or touched frequently?
2. **Evidence of past issues:** have bugs, regressions, incidents, or recurring friction occurred there?
3. **Consequences and control:** which business capability does it serve, and does it have adequate tests and clear responsibility boundaries?

These three dimensions are not a formula predicting future defects with certainty; they help **order the questions to investigate**.

## 2. What Is Change Frequency?

**Change frequency** describes how often a unit of code is modified within a defined period. The unit may be a file, class, package, module, or deployable component.

Example: "Over **90 days**, package `com.example.checkout` appeared in **12 merged changes**." That is a concrete observation compared to saying "checkout changes all the time."

Related measurements exist, though they are not synonymous:

| Metric | What does it express? | Common limitation |
| --- | --- | --- |
| **Commits touching a file** | How many commits edited the file in the period | One feature may span many tiny commits; merges and reverts add noise |
| **Independent PRs / change sets** | How many reviewed and merged units of change | Requires conventions for squashing and linking PRs |
| **Days/weeks with edits** | Whether edits are continuous or clustered in one burst | Reveals neither edit size nor risk |
| **Code churn** | Lines added, deleted, or modified under a counting rule | Formatting, file moves, and code generation inflate numbers |
| **Public contract changes** | How often consumer-facing interfaces change | Hard to infer from file diffs alone without contract tracking |
| **Co-change** | Files frequently edited together | Changing together isn't necessarily bad coupling; may reflect one feature |
| **Change recency** | How recently an area was modified | Does not prove a defect exists |

### 2.1. Fix the Time Window Before Counting

Example measurement windows:

- **30 days:** useful for very recent activity, though noisy across sprints.
- **90 days:** captures several development cycles, still watch seasonality.
- **180 or 365 days:** reveals longer trends, though mixes multiple releases and structural shifts.

No single window fits all projects. Weekly maintenance teams, quarterly release cycles, and seasonal products need different choices.

When comparing two modules, use the **same window, unit, and counting rules**. If one module was created last month while another has existed for two years, comparing annual totals distorts change levels.

### 2.2. Frequent Change Is Not Always a Bad Sign

An area changes often because:

- The product is actively expanding as planned.
- The team is paying down debt, adding tests, or clarifying names.
- External APIs change, forcing frequent adapter updates.
- The project renames packages or standardizes formatting across files.
- Frequent bug fixes or post-release patches are needed.
- Business rules evolve rapidly even while the design accommodates them cleanly.

Different causes call for different responses. **Counting changes is the start of asking "why?", not proof that code is broken.**

## 3. Code Churn vs. Commit Count

**Code churn** typically refers to the amount of code added/deleted/modified over a period. One pragmatic count sums lines added and deleted across selected diffs; a modified line may be counted by tools as one deletion plus one addition.

Illustrative example:

| Code area | PRs changing / 90 days | Lines added + deleted | Context |
| --- | ---: | ---: | --- |
| `checkout/PricingPolicy.java` | 10 | 180 | Frequent pricing rule edits |
| `reports/Template.java` | 2 | 2,000 | One-time bulk reformatting |
| `security/Authorization.java` | 3 | 45 | Three critical permission rule edits |
| `generated/ApiModels.java` | 12 | 7,000 | Regenerated from schema each release |

You cannot rank risk by the "lines added + deleted" column alone:

- 2,000 lines in the report template may be mostly formatting.
- 45 lines in authorization code may carry very high risk.
- Generated files should generally not be judged like hand-written code; inspect the schema and generator instead.

**Counting rules must be explicit.** Do merge commits count? Reverts? File renames? Comment lines? Generated code? Does one PR touching a file three times count as one change or three?

Without recording those rules, numbers shift between runs because of collection changes rather than code quality.

## 4. What Signals Does Defect History Provide?

**Defect history** may include confirmed bugs, regressions, production incidents, rollbacks, or root-cause fixes.

Example: "Over the past 180 days, checkout had **three confirmed business bugs**, including one misapplied discount condition and two fee-calculation regressions." This is far more actionable than "checkout had three issues."

### 4.1. Classify Defects by Impact

Useful dimensions to record:

- **Defect type:** wrong calculation, data loss, data exposure, authorization, integration failure, performance, UX.
- **Impact scope:** affected users, affected data, outage duration, recoverability.
- **Detection source:** unit tests, CI, staging, production, customer reports, monitoring.
- **Recurrence:** recurring root cause, new bug, or untested scenario.
- **Recency:** recent issue vs. replaced architecture/version.
- **Root cause:** wrong rule, missing test, external dependency contract change, configuration, data, or operations.

**Never treat every issue labeled "bug" as equal weight.** A minor UI glitch is not equivalent to an authorization bypass or data corruption.

### 4.2. Which Code Area Owns a Defect?

A payment incident might involve:

1. Total-calculation policy.
2. Payment gateway adapter.
3. Retry rules.
4. Event payload formatting.
5. Infrastructure timeout settings.

If one PR touches all five spots, counting that single incident as "five independent bugs" inflates counts. Conversely, blaming the entire bug solely on the last file in the fix commit obscures other contributors.

You can store a **unique incident ID** linked to involved code areas, distinguishing:

- **Verified root-cause area.**
- **Contributing or propagation area.**
- **Area modified solely for mitigation.**
- **Area lacking clear causal evidence.**

For hotspot analysis, line-level attribution perfection is unnecessary. Still, avoid turning **files touched in fixes** into **defects caused by each file** without supporting evidence.

### 4.3. Commits Saying "Fix" Do Not Prove a Bug Fix

Do not treat every commit containing `fix`, `hotfix`, or `repair` as a distinct defect. "Fix typo," "fix build script," and "fix security incident" are completely different.

Data pipelines should link **tickets, PRs, review notes, incident reports, and regression tests** where possible. Manual labeling also carries noise: one bug may span multiple commits, and one commit may fix multiple bugs.

### 4.4. A Clean History Does Not Guarantee High Quality

A module with zero logged bugs might simply mean:

- Few users or rarely executed paths.
- Missing logging, monitoring, or tests to detect failures.
- Users report issues through untracked channels.
- Teams patch directly without linking issues.
- The module is brand new and has not faced real load over time.

That is **absence of defect evidence**, not proof the module is defect-free. When comparing areas, account for usage volume and observability.

## 5. Hotspots: Where Change Pressure and Difficulty Intersect

In code analysis, a **hotspot** is generally an area experiencing frequent changes alongside signs of maintenance difficulty or recurring issues. Some approaches pair **change frequency** with **complexity**; others add **defect history**, **test quality**, or **business criticality**.

There is no single universal formula. In this lesson, we use an operational definition:

> **A hotspot is an area needing priority investigation because evidence of repeated change and/or significant consequences intersects with signs that code is error-prone or hard to modify.**

~~~mermaid
flowchart TD
    A[Change frequency / churn] --> H[Hotspot candidate]
    B[Confirmed defect history] --> H
    C[Complexity and dependencies] --> H
    D[Test quality and observability] --> H
    E[Business criticality] --> H
    H --> F[Review context and root causes]
    F --> G{Risk or cost worth addressing?}
    G -- Yes --> I[Invest in tests, design, controls]
    G -- Unclear --> J[Gather additional evidence]
    G -- No --> K[Document reason, keep monitoring]
~~~

This diagram illustrates a **decision workflow**, not an arithmetic sum of five numbers.

### 5.1. Complex Code That Rarely Changes

A class with high Cyclomatic Complexity, sparse tests, and zero edits in three years can be hard to read, yet its daily maintenance cost is low. If not on a critical path, it may not be an urgent refactor target.

However, if that class governs **authorization, transactions, or dangerous data operations** and lacks verification evidence, risk remains high **even with low change frequency**. Never make change frequency the sole mandatory filter.

### 5.2. Frequently Changed Code That Is Easy to Edit

A cleanly structured adapter with strong contract tests updating regularly for product format additions may have high churn yet minimal defects. The right action is not a rewrite—simply keep monitoring contract versions and maintaining tests.

### 5.3. Frequently Changed, Defect-Prone, Weakly Tested Code

This is a prime candidate for investigation. Ask:

- Are business rules scattered across too many layers?
- Do edits repeatedly touch the same conditional branch?
- Are boundary tests or tests for past bugs missing?
- Do external dependencies or shared mutable state widen change ripples?
- When editing one spot, which other places must update alongside it?

A hotspot does not automatically mean **a major rewrite right away**. Start with **regression tests** for past failures, contract tests, clearer state boundaries, or isolating an unwieldy dependency.

## 6. Example Prioritization Table With Illustrative Data

Suppose a team has capacity to improve two areas next sprint. The table below contains **hypothetical numbers for practicing reasoning**, not measurements from a real repository.

| Code area | PRs / 90 days | Confirmed defects / 180 days | Tests and boundaries | Impact if wrong |
| --- | ---: | ---: | --- | --- |
| **Checkout/Pricing** | 14 | 4, including 1 severe regression | Missing exact discount-threshold tests | Mischarges users |
| **Catalog/Import** | 11 | 1 | Good parsing tests; retry path gaps | Slow or duplicate imports |
| **Report/Template** | 2 | 0 | Simple, stable | Minor layout glitches in routine reports |
| **Authorization/AccessPolicy** | 3 | 1 | Missing multi-tenant tests | Potential cross-tenant data leak |
| **Generated/ClientModel** | 18 | 0 | Schema-generated, has contract tests | Compatibility breakage on schema edits |

Sorting by PR count alone puts `Generated/ClientModel` first. Sorting by bug count puts `Checkout/Pricing` first while undervaluing `Authorization/AccessPolicy` despite severe risk.

A reasoned decision would be:

1. **Inspect `Checkout/Pricing` immediately:** combines high churn, confirmed bugs, and missing boundary tests in a money flow.
2. **Inspect `Authorization/AccessPolicy` early:** high data-leak impact and missing tenant-isolation tests despite low edit count.
3. **Schedule `Catalog/Import` next** if retries cause duplicate records; gather more impact and frequency evidence.
4. **Do not refactor generated code directly;** inspect schemas, generators, and contract tests instead.
5. **Continue monitoring report templates** unless requirements raise their criticality.

This is a **recommended investigation order**, not an "individual quality ranking" or blanket judgment on entire modules.

## 7. Avoid Turning Composite Scores Into Absolute Truth

A team might experiment with a formula:

`priorityScore = w1 × changeFrequency + w2 × defectHistory + w3 × criticality`

The catch is that terms have different **units and scales**. PRs over 90 days do not sit on the same scale as incidents over 180 days, and criticality is usually qualitative. Adding them directly lets arbitrary normalization or weights dictate rankings.

Key checks:

- **Normalization:** align timeframes or state differences explicitly; define each metric's scale.
- **Weights:** explain why consequence level outweighs raw edit count.
- **Thresholds:** base them on data, SLOs, security requirements, and team capacity—not neat round numbers.
- **Data reliability:** incomplete incident logs skew scores.
- **Sensitivity:** does nudging a weight flip the entire ranking?
- **Human verification:** scores prompt reviews; they never replace reading code and business context.

For small teams or early stages, **classification with explicit criteria** is often easier to audit and explain than a two-decimal composite score.

## 8. Java 17 Example: Making Priority Criteria Explicit and Readable

Suppose a team wants an **initial triage** report classifying areas into `HIGH`, `MEDIUM`, and `LOW`. Rules rely only on collected signals and **never automatically declare code buggy**.

**Illustrative policy:**

- `HIGH` if in a critical business flow with at least one recent confirmed defect.
- `HIGH` if changed often (**at least 8 PRs / 90 days**) with at least **2 defects / 180 days**.
- `MEDIUM` if changed fairly often (**at least 5 PRs / 90 days**) with insufficient tests.
- `MEDIUM` if it has confirmed defects without meeting `HIGH` criteria.
- Otherwise tentatively `LOW`, though reviews can still escalate priority.

The thresholds **8, 2, 5** are purely hypothetical constants for this programming example. They are **not universal quality standards** and should not be copied elsewhere without calibration.

### 8.1. Inputs With a Clear Contract

~~~java
import java.util.Objects;

record CodeAreaSignals(
        String area,
        int mergedChanges90d,
        int confirmedDefects180d,
        boolean criticalBusinessFlow,
        boolean insufficientTests) {

    CodeAreaSignals {
        Objects.requireNonNull(area, "area");
        if (area.isBlank()) {
            throw new IllegalArgumentException(
                    "area must not be blank");
        }
        if (mergedChanges90d < 0 || confirmedDefects180d < 0) {
            throw new IllegalArgumentException(
                    "counts must not be negative");
        }
    }
}
~~~

Field names preserve **units and time windows**: readers immediately know these are merged changes over 90 days and confirmed defects over 180 days.

`criticalBusinessFlow` reflects an impact assessment confirmed by the team, not inferred from package names. `insufficientTests` is likewise an **evidence-based assessment** of tests against contracts, not a simplistic `coverage < 80%`.

### 8.2. Explicit Triage Rules

~~~java
enum Priority {
    HIGH,
    MEDIUM,
    LOW
}

final class HotspotTriage {
    static Priority classify(CodeAreaSignals signals) {
        if (signals == null) {
            throw new IllegalArgumentException(
                    "signals are required");
        }

        if (signals.criticalBusinessFlow()
                && signals.confirmedDefects180d() > 0) {
            return Priority.HIGH;
        }

        if (signals.mergedChanges90d() >= 8
                && signals.confirmedDefects180d() >= 2) {
            return Priority.HIGH;
        }

        if (signals.mergedChanges90d() >= 5
                && signals.insufficientTests()) {
            return Priority.MEDIUM;
        }

        if (signals.confirmedDefects180d() > 0) {
            return Priority.MEDIUM;
        }

        return Priority.LOW;
    }
}
~~~

This brings an important benefit: everyone can read **why** an area was flagged for review. Key caveats to remember:

- Output means **prioritize gathering evidence**, not a guaranteed verdict of defects.
- `LOW` does not prove safety, especially when defect tracking is incomplete.
- If a major incident occurs that input counts miss, follow incident response directly without waiting on the classifier.
- Security reviews or upcoming business shifts can raise priority even when historical counts are low.
- Revisit rules when codebase size, release cadence, or defect-logging habits change.

### 8.3. Testing the Triage Policy

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class HotspotTriageTest {
    @Test
    void prioritizesCriticalAreaWithConfirmedDefect() {
        CodeAreaSignals signals =
                new CodeAreaSignals(
                        "authorization", 3, 1, true, true);

        assertEquals(
                Priority.HIGH,
                HotspotTriage.classify(signals));
    }

    @Test
    void prioritizesRepeatedChangeAndDefects() {
        CodeAreaSignals signals =
                new CodeAreaSignals(
                        "pricing", 8, 2, false, false);

        assertEquals(
                Priority.HIGH,
                HotspotTriage.classify(signals));
    }

    @Test
    void marksFrequentlyChangedWeaklyTestedAreaMedium() {
        CodeAreaSignals signals =
                new CodeAreaSignals(
                        "catalog", 5, 0, false, true);

        assertEquals(
                Priority.MEDIUM,
                HotspotTriage.classify(signals));
    }

    @Test
    void doesNotTreatNoRecordedBugsAsProofOfQuality() {
        CodeAreaSignals signals =
                new CodeAreaSignals(
                        "reports", 2, 0, false, false);

        // LOW is a policy priority level, not "guaranteed safe".
        assertEquals(
                Priority.LOW,
                HotspotTriage.classify(signals));
    }

    @Test
    void rejectsInvalidCounts() {
        assertThrows(IllegalArgumentException.class,
                () -> new CodeAreaSignals(
                        "checkout", -1, 0, false, true));
    }
}
~~~

Tests confirm **classification rules execute as written**, not that this policy is the optimal defect predictor. Selecting real thresholds and measuring effectiveness requires validating against your project's historical data and review outcomes.

### 8.4. Avoid Hiding Assumptions Inside Analysis Code

If the team later switches from a 90-day window to 180 days while keeping the name `mergedChanges90d`, outputs become misleading. If defect counting shifts without keeping the "confirmed defects" criterion, the same number changes meaning.

In metric collection code, separate:

- **Data definitions and sampling windows.**
- **Noise filtering steps.**
- **Prioritization rules.**
- **Review findings and action decisions.**

Separating these lets you swap data sources or policies without rewriting the entire tool.

## 9. Collecting Change Data Without Creating Self-Inflicted Noise

Teams pull signals from version control and issue trackers. Git offers commits, diffs, file paths, dates, and merge metadata; PRs and tickets carry intent and change scope.

A typical pipeline follows these steps:

~~~mermaid
flowchart LR
    A[Git and PR history] --> B[Normalize change sets]
    B --> C[Filter generated/format-only]
    C --> D[Group by file, package, or module]
    E[Confirmed issues and incidents] --> F[Link root causes and scope]
    D --> G[Windowed signal table]
    F --> G
    G --> H[Risk assessment and review]
~~~

### 9.1. Normalize the Unit of Change

One pull request may hold 20 commits yet represent **one business requirement**. When counting "number of changes" to measure code touch frequency, choose PRs or commits consistently.

A single PR can also bundle unrelated changes; no simple count captures every nuance. Always **keep links back to raw records** so reviewers can inspect details when an area stands out.

### 9.2. Handle Renames, Moves, and Generated Code

Moving files from package A to B looks like deleting old files and adding new ones if tools ignore renames. Large package reorganizations generate huge churn without logic changes.

Analyze generated code at **its source**: schemas, templates, and generator versions. Report generated files separately instead of mixing them with hand-written code.

When applying a repo-wide formatter, tag that event as a **bulk formatting change** so every package does not suddenly register as a business hotspot.

### 9.3. Distinguish Co-Changes From Bad Coupling

Two files appearing together in PRs might happen because they:

- Belong to the same use case and naturally update together.
- Are production code and its matching test—a healthy sign.
- Are an adapter and contract updating versions together.
- Were swept into a broad refactor or formatting pass.
- Truly suffer inappropriate coupling across supposedly independent modules.

**Co-change** analysis points out places to inspect, without proving flawed design on its own. Check dependency direction, domain boundaries, and the nature of each edit.

## 10. What to Fix First Inside a Hotspot?

Spotting a priority area is the **start of the work**, not the end. Find out why changes there are risky or expensive.

| Observed signal | First place to look | Potentially useful action |
| --- | --- | --- |
| Repeated boundary bugs in calculations | Specs, boundary values, test oracles | Add regression tests and clarify conditions |
| Many PRs editing the same business flow | Are responsibilities scattered? | Extract policy, clarify contracts, cut unneeded dependencies |
| Small edits break multiple modules | Dependency structure and compatibility | Strengthen contract tests, reduce coupling |
| Bugs appear under higher concurrency | Mutable state, object lifecycle, transactions | Isolate state, verify synchronization and retries |
| Old code rarely edited yet critical | Safety invariants and test evidence | Risk review, targeted tests, check config |
| Churn driven by schemas and generated code | Schema source, migrations, contracts | Check generator, versioning, compatibility tests |
| Frequent edits yet very few defects | Code clarity, review, and test process | Keep good practices; improve only if real friction exists |

### 10.1. Write Regression Tests Before Major Refactors

If an area just caused a production bug, prioritize writing a test that **reproduces the failure on the buggy code** and **verifies the fix**. Use inputs, conditions, and expected values from the specification.

Do not rewrite an entire module immediately after an incident. Large refactors done with incomplete knowledge introduce new risks. Break improvements into verifiable, safely deployable steps.

### 10.2. Pick Refactor Boundaries Around Reasons to Change

If discount rules change monthly while the database adapter rarely changes, isolating rules behind clear inputs/outputs narrows edit scope.

If an external API changes often, an adapter with a stable contract shields the domain from churn. Still, **adding interfaces is not automatically good**: split only when it clarifies dependency flow and responsibilities.

### 10.3. Never Make "Lower Churn" a Standalone Target

Sometimes change is a **healthy** sign: fixing known bugs, patching security issues, improving observability, or paying down technical debt. If teams are judged on fewer file edits, they may avoid fixing what needs fixing.

The goal is **lowering the cost and risk of necessary changes**, not flattening change charts regardless of business needs.

## 11. Factoring Test Quality Into Prioritization

Frequently edited code with strong tests can be safer than equally active code covered only by "does not throw" tests.

Distinguish:

- **Coverage:** which lines/branches executed.
- **Test oracle:** whether expected outputs derive from right rules.
- **Regression tests:** whether real past bugs are guarded.
- **Integration/contract tests:** whether external boundaries match contracts.
- **Test stability:** whether tests flake or depend on environment data.
- **Failure paths:** whether timeouts, missing data, denied access, retries, and uncertain states are tested.

### 11.1. Is Low Coverage Always Urgent?

It depends on goals and risk. A simple mapper with low coverage and low impact can wait behind an authorization API whose tests only run as admin.

Conversely, low coverage on a newly added, heavily edited, regression-prone branch is a very strong cue to add tests.

### 11.2. Defect History Should Yield Concrete Tests

Suppose the system once miscalculated fees **right at the threshold**. When inspecting the hotspot, verify whether tests assert **exact threshold, below threshold, and above threshold**, rather than merely adding another method call.

Test evidence must connect to **how bugs manifest**; growing raw test count is not an independent goal.

## 12. Business Criticality Can Override Edit Frequency

Components edited infrequently can still outrank high-PR hotspots if they control:

- Access decisions on user or tenant data.
- Billing, refund, or credit-limit calculations.
- Writes or deletes of hard-to-recover data.
- Keys, tokens, authentication, or service permissions.
- Multi-system transaction coordination with side effects.
- Operations in strict-availability systems.

Use a qualitative evaluation matrix:

| Touch frequency | Low impact if wrong | High impact if wrong |
| --- | --- | --- |
| **Low** | Monitor; improve when changes arise | Review invariants and controls based on risk |
| **High** | Clarify structure and lower edit cost | Prioritize tests, reviews, and incremental improvements |

This matrix **does not estimate failure probability**. It reminds us that "rarely edited" does not erase severe consequences when code guards critical assets.

In security reviews, evaluate **real contextual risk** beyond class names or static analyzer scores. In reliability reviews, examine load, incidents, recovery capability, and external system changes.

## 13. Adjusting for Biases in Historical Data

### 13.1. Seasonal or Batch Changes

A tax module heavily edited at year-end or a reporting module active only at month-end behaves cyclically. Short off-season windows skew priorities.

**Solution:** track both short-term and long-term trends, marking meaningful seasonal change waves.

### 13.2. Large Files Naturally Accumulate More Edits

Larger files or modules have more surface area to appear in diffs. Multiple authors working simultaneously also increase edit counts without proving bad design.

You can view **edits per functional area** alongside size, though dividing by LOC is tricky too: 100 lines of orchestration can carry broader impact than 1,000 lines of boilerplate. Review ranked candidates manually instead of relying blindly on ratios.

### 13.3. Defect History Depends on Logging Culture

A team logging every bug cleanly in an issue tracker can show higher bug counts than a team fixing bugs quietly. Turning bug counts into team KPIs creates pressure **not to log bugs**, poisoning data honesty.

Metrics must serve **learning and support allocation**, never inferring individual competence from files a person edits. Many authors touching a bug-fixed area does not mean those authors caused the bugs.

### 13.4. Distortions From Structural Changes

Splitting one package into three modules breaks direct continuity between before and after history. Some tools track renames better than others, yet architectural milestones still require explicit annotation.

A chart showing "Module A churn dropped" might just mean work moved into Module B.

### 13.5. Insufficiently Observed Data

A service with few users, sparse logging, or missing monitoring can log fewer incidents than a closely monitored service. Recorded defects must be read alongside **usage levels and detection capability**.

When representative data is lacking, mark **low confidence** instead of putting `0` as proof nothing is wrong.

## 14. Lagging Indicators, Leading Signals, and Action

**Lagging indicators** reflect outcomes after they happen: production incidents, regressions, fix times, rollbacks. They matter, yet arrive **after** users are affected.

**Leading signals** include areas changing rapidly, edits to critical contracts, weak tests, or cross-dependencies. They help teams act early, though they are **not prophecies of future bugs**.

An effective workflow:

1. Use **defect history** to see where real damage occurred.
2. Use **change frequency and type** to spot where edits and churn concentrate.
3. Use **test and structural evidence** to pinpoint controllable risks.
4. Use **impact severity** to decide where to invest first.
5. After improvements, check whether **bugs recur less and edits feel safer**—not merely whether LOC dropped.

For example, lowering Cyclomatic Complexity by splitting one method into ten cryptically named helpers improves static scores without lowering fix times. **The goal is safe, understandable change**, not a standalone metric.

## 15. Practical Process for Selecting Improvement Areas

### Step 1 — Lock Down the Decision to Support

Is the team prioritizing **writing tests**, **security reviews**, **reducing coupling**, or **refactoring**? Without knowing the decision, gathering heaps of numbers adds little value.

Example: "Next sprint we have capacity to add regression tests to two code areas—which two should we pick?"

### Step 2 — Define Scope and Windows

Pick repositories/modules, commits, a **90-day change window** and **180-day defect window**, PR counting rules, and rename handling. These timeframes are illustrative; align with your actual cadence.

### Step 3 — Clean and Audit Data Sources

Tag generated code, format-only commits, migrations, and special refactors. Link issues/incidents to areas and record confidence in the mapping.

Where data is missing, **never assume zero**; mark "insufficient reliable data" so poorly observed areas are not misclassified as low risk.

### Step 4 — Build a Candidate Shortlist

Combine change counts, confirmed defects, business impact, weak tests, and complexity/coupling. An explicit classification table or rule set like Section 8's Java example works well.

Treat this strictly as a **list to inspect**, never an automated mandate to rewrite top-scoring areas.

### Step 5 — Review Code With Domain Experts

Ask why edits happen often, where bugs originate, whether boundaries mix responsibilities, and what tests currently guard. If a hotspot simply reflects rapid feature delivery backed by strong tests, no refactor may be needed.

### Step 6 — Pick a Small, Targeted Improvement

Examples:

- Add regression tests for a previously broken boundary.
- Strengthen contract tests where an adapter updates versions frequently.
- Separate a pricing rule from I/O for independent testing.
- Add object-level authorization checks on a risky endpoint.
- Clarify retry/idempotency in a workflow that once double-wrote.
- Document architectural decisions and dependency boundaries to halt edit sprawl.

### Step 7 — Set Meaningful Completion Criteria

Avoid "reduce finding count." Prefer criteria like:

- Past bug is reproduced by a test and resolved after the fix.
- Updating pricing policy touches only one tested location.
- Agreed circular dependency between two packages is gone.
- Contract tests catch breaking schema edits prior to deployment.
- Incidents from the same root cause do not recur over the observation period, accounting for load and edit volume.

### Step 8 — Re-Measure and Watch for Risk Migration

After refactoring, code may move paths or shift responsibilities into new classes. Track **the entire flow**, not just old file paths. If defect history vanishes from a report solely because a file was renamed, claiming "improvement" is unfounded.

## 16. Template for Recording a Prioritization Decision

A brief note lets future maintainers see **why an area was selected** and **which inputs were assumptions**.

~~~markdown
### QUALITY-HOTSPOT-007 — <code area and goal>

Decision to support:
- Example: prioritize regression tests/refactoring in the next sprint.

Scope and sources:
- Repository, commit, module:
- Change window and PR/commit counting rules:
- Defect window and incident verification criteria:
- How generated code, renames, and format-only edits were handled:

Signals:
- Change frequency:
- Code churn / co-change if relevant:
- Confirmed defects (ticket/incident links):
- Business risk and usage level:
- Test evidence, dependencies, and observability:
- Confidence level and missing data:

Hypothesis:
- Root cause making edits error-prone or costly:
- If hypothesis holds, what improvement helps?

Decision:
- Which investigation or improvement is prioritized and why?
- Deferred areas and reasons:
- Owner and smallest change scope:

Completion evidence:
- Tests/contracts/reviews/measurements:
- Business behaviors to preserve:
- New risks or tradeoffs introduced:

Revisit triggers:
- Changes in defect rate, usage, module structure, or measurement data:
- Review milestone and owner:
~~~

This template does not require turning every small edit into a lengthy memo. It pays off for **debated or multi-sprint decisions** where history and assumptions need clean handoff.

## 17. Practice Exercises

### Scenario A — High Churn Without Observed Bugs

`CatalogAdapter` had 20 PRs in 90 days due to partner API updates. Zero production bugs were logged, contracts are tested, and most PRs add optional fields.

**Question:** Should we immediately rewrite the entire adapter because churn is high?

**Hint:** Not enough grounds. High churn may mirror external API cadence; inspect contract tests, compatibility, and effort per version bump. If those hold up well, priority may sit below areas with active bugs or severe impact.

### Scenario B — One Bug With Severe Impact

`AccessPolicy` had only two edits in six months. Yet one confirmed bug let Tenant A accounts read Tenant B data. Current tests use only one tenant.

**Question:** Does low edit frequency justify lowering priority?

**Hint:** No. Security impact and test gaps place this area at high priority. Audit all similar read paths and add multi-tenant authorized/denied tests.

### Scenario C — Churn Spikes From a Formatter

After enabling a new formatter, nearly every Java file has thousands of changed lines. That week's hotspot report marks the whole repository high risk.

**Question:** How should data interpretation be corrected?

**Hint:** Identify the formatting pass, document filtering rules, or report separately. Do not treat formatting churn as proof business rules suddenly became unmaintainable.

### Scenario D — One Incident Touching Multiple Files

One pricing incident caused edits across `PricingPolicy`, `CheckoutService`, `OrderController`, and tests. A tool counts four commits/files and reports "four bugs."

**Question:** Where is the counting error?

**Hint:** Edited file count and incident count are different units. Track by unique incident ID, distinguish root cause from fix locations, and avoid multiplying bug counts by files/commits.

### Scenario E — High Coverage, Recurring Regressions

A fee package has high branch coverage yet failed twice at the free-shipping threshold because tests only checked amounts well below and above it.

**Question:** Where should effort go before a big refactor?

**Hint:** Add specification-driven tests right at, below, and above the threshold; review test oracles. High coverage does not prove boundaries were tested.

### Scenario F — Few Bugs Due to Missing Monitoring

A new queue worker lacks an error dashboard, dead-letter monitoring, or ticket links for failed retries. The report shows `confirmedDefects = 0`.

**Question:** Should it receive `LOW` priority?

**Hint:** Never infer safety from missing data. Mark low confidence, assess observability and critical failure modes first. Adding monitoring and integration tests may be the first step.

### Scenario G — Frequent Contributors Graded Individually

A module undergoing architectural changes has many PRs and regressions. A manager wants to use the hotspot table to flag developers touching the most files as low performers.

**Question:** What is wrong with this metric usage?

**Hint:** File touches and logged bugs reflect task scope, workflow, and history—not individual ability. Use data to locate system improvements and allocate support, avoiding incentives to hide bugs or shun hard tasks.

## 18. Common Misconceptions

**"Frequently edited files must be bad code."** No. It may be an actively growing feature with strong tests and clear boundaries. Inspect change drivers and real impact.

**"Zero reported bugs means zero bugs."** No. Low usage, poor monitoring, or weak reporting culture can hide many issues.

**"Adding commit count and bug count gives a risk score."** Insufficient. Scales, timeframes, reliability, and impact differ vastly. Composite scores require clear justification and validation.

**"Appearing together in PRs proves bad architectural coupling."** Not necessarily. Code and tests belong together; one coherent use case also spans related layers.

**"Files with many bug fixes mean the file's author writes buggy code."** No. Fixes may address external data, partner changes, or legacy design choices. Never infer personal skill from these counts.

**"High coverage means a prioritized area is already safe."** No. Tests may execute lines without sound oracles, boundary data, or integration checks.

**"Hotspot rank is a mandatory refactoring order."** No. It is an investigation order; some areas only need tests, and some need no code changes at all.

**"Lower LOC, churn, or Cyclomatic Complexity proves improvement."** Not on their own. Behavior must hold, and real edits must actually become easier and less error-prone.

**"Old, rarely touched code can always be ignored."** Not if it guards vital assets or high risks; impact can outweigh edit frequency.

**"Metrics from different tools are always directly comparable."** No. Understand each source's definitions, versions, scopes, and bug attribution rules.

**"A metric table can replace business review."** No. People who know the system must define critical assets, contracts, and failure impact—things automated tools cannot infer.

**"Once a module splits and the old hotspot vanishes, the problem is solved."** Not necessarily. Code may merely have relocated; track the full responsibility across the transition.

## 19. Checklist for Prioritizing With Change and Defect History

- **Decision:** is the table guiding reviews, testing, refactoring, or security work?
- **Scope:** measuring files, classes, packages, modules, or business flows?
- **Timeframe:** consistent windows and counting definitions for every metric?
- **Git sources:** handling merges, renames, reverts, generated code, and format-only passes?
- **Defect sources:** confirmed bugs, incidents, and PRs linked accurately without double-counting?
- **Confidence:** does `0` mean zero verified incidents or missing observability?
- **Context:** considering usage volume, change types, domain rules, and failure consequences?
- **Testing:** does coverage pair with strong oracles, boundary cases, and appropriate integration tests?
- **Structure:** does churn or co-change reflect true coupling and mixed responsibilities?
- **Prioritization:** explainable criteria free of arbitrary weights and absolute verdicts?
- **Action:** targeted improvement chosen and protected by behavioral tests?
- **Re-evaluation:** tracking recurring defects, edit cost, and risks shifted elsewhere?
- **Ethics:** using metrics to improve systems without distorting bug reporting or unfairly judging individuals?

**Change frequency and defect history are signals for finding worthwhile investments, not complete measures of code quality.** Placed alongside business criticality, responsibility boundaries, and testing evidence, they help teams pick the right spots to improve with small, verifiable changes. That is how **quality metrics** help code in **CODE_QUALITY_FUNDAMENTALS** become **reliable, understandable, and easy to change**, rather than just making charts look prettier.
