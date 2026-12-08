# Do Not Infer Quality From Raw Warning Counts Alone

> **Chapter:** Quality Metrics  
> **Module:** CODE_QUALITY_FUNDAMENTALS — Understanding the properties that determine whether source code is reliable, understandable, and easy to change.

A code inspection dashboard displays "120 warnings." A team tweaks some rules, reruns the check, and sees only "45 warnings." Did code quality improve proportionally? **You cannot conclude that from those two numbers alone.** Scan scope may have narrowed, rulesets may have changed, warnings may have been suppressed, or minor style items were cleaned up while a critical authorization flaw remained untouched.

The reverse also happens: after adding an analyzer, warnings jump from 15 to 80 because the new tool surfaces problems previously invisible. **Better observability does not automatically mean code just got worse.**

In software quality management, a *warning count* is **one signal from an inspection process**, not a complete measure of quality. It gains value only when placed in the context of **scope, finding type, detection confidence, impact, triage status, and supporting evidence**.

This lesson builds a responsible way to read warning counts: knowing **what counts say, what they miss, what to investigate, and how to combine them with evidence of correctness, reliability, security, and modifiability**.

After this lesson, you will be able to:

- Explain why high or low warning counts alone cannot evaluate code quality.
- Distinguish warnings about style, maintainability, potential defects, security, and dependencies.
- Compare scan results across builds once **scope and configuration** are pinned down.
- Prioritize fixes by **risk and evidence** rather than raw count alone.
- Design practical quality gates and tracking tables with clear handling of false positives and exemptions.

## 1. What Is a "Warning" and Why Is It Not Equal to an "Occurred Defect"?

A **warning** is information emitted by a tool or check when detecting a pattern, condition, or signal worth attention. It might point to a clear bug, a risk needing verification, a style deviation, or an issue inside an external component.

| Warning source | Example | What the warning shows | What cannot be concluded yet |
| --- | --- | --- | --- |
| Formatter/linter | Variable naming or braces diverge from team convention | Code violates chosen style rules | That the program returns wrong answers |
| Static analyzer | A branch could dereference `null` | An execution path worth reviewing exists | That the path definitely occurs in all contexts |
| SCA/dependency scanner | A library version matches an advisory | A known advisory needs impact assessment | That the application is definitely exploitable |
| API/schema check | DTO lacks a field or mismatches contract type | Potential communication incompatibility | That all clients are currently broken |
| Config check | Endpoint uses suspicious settings | A risk surface worth investigating | That a security incident has already occurred |
| Test suite | An assertion failed | Observed behavior mismatched test expectations | That the root cause sits on one exact line |

Never equate **warning**, **finding**, **defect**, **incident**, and **risk**:

- *Warning/finding:* a recorded signal that may warrant review.
- *Defect:* a verified flaw relative to requirements or contracts.
- *Incident:* an actual production problem causing user impact or disruption.
- *Risk:* likelihood and consequence of an unwanted event, which can exist before any defect or incident is confirmed.

A warning may lead to confirming a defect, yet verification is **a separate step**. Conversely, a real defect may trigger zero automated warnings.

## 2. Code Quality Has Many Dimensions; Warning Counts See Only One Lens

Code quality spans multiple capabilities: **contract correctness, reliable failure handling, readability, testability, modifiability, resource bounds, and security controls**. Any single tool observes only a slice of these.

```mermaid
flowchart TD
    Q["Software quality evaluation"] --> A["Correctness and contracts"]
    Q --> B["Reliability under failure"]
    Q --> C["Security and dependencies"]
    Q --> D["Readability and modifiability"]
    Q --> E["Testability"]
    A --> T["Testing and business verification"]
    B --> F["Fault testing and operational telemetry"]
    C --> S["Threat review, SCA, configuration"]
    D --> L["Reviews, linters, structural analysis"]
    E --> M["Coverage, mutation, test isolation"]
```

These branches complement one another; none serves as a blanket quality certificate. For instance:

1. A pricing method can pass every formatter check yet fail right at a threshold value.
2. A class with several naming warnings may still satisfy every business contract cleanly.
3. A test suite at 100% line coverage may lack assertions capable of catching math bugs.
4. A dependency scanner showing zero advisories does not prove all libraries and integration boundaries are safe.
5. Clean-looking code can still crash or corrupt state when the database goes down if error handling is wrong.

Thus, asking "how many warnings are left?" is just a starting point. Next ask: **which quality attributes do those warnings cover, and what blind spots lie outside the tools?**

## 3. Seven Reasons Raw Warning Counts Mislead

### 3.1. Severities Are Unequal

A whitespace warning and a potential authorization bypass do not carry equal weight. Counting both as "1" and summing them discards vital context.

Do not rely blindly on a tool's `HIGH`, `MEDIUM`, or `LOW` tags either: those labels follow **the tool's generic rule model**, not your product's specific impact. Evaluate real data, users, and reachability.

### 3.2. One Flaw Can Trigger Multiple Warnings

One faulty `null` check can trip multiple rules or multiple tools. One vulnerable library used across several modules can multiply scan findings. Summing everything counts **detections**, not necessarily **independent bugs**.

Conversely, a single warning in a widely shared utility can affect dozens of business flows.

### 3.3. Tools Produce False Positives and False Negatives

A *false positive* flags something that is not an actual issue within the evaluated contract. A *false negative* misses a real issue. Both arise from static analysis limits, missing context, configuration, or runtime conditions.

**Zero warnings does not mean zero bugs.** It only means the tool emitted no warnings under **the scope, config, and inputs** of that specific run.

### 3.4. Scan Scope Can Shift

If the first run scanned the whole module and the next scanned only `src/main/java` or excluded complex files, warning counts fall while **code may not have improved at all**.

Scale matters too: 20 findings in 2,000 lines vs. 20 findings in 100,000 lines represent very different contexts. Still, dividing warnings by LOC gives only a **reference density**, not a complete measure of risk or overall quality.

### 3.5. Rulesets and Tool Versions Change

Adding rules, enabling dataflow analysis, upgrading scanners, or refreshing advisory databases can raise warning counts **even when code is untouched**. Disabling rules or raising severity filters lowers counts.

When comparing scans, record **tool version, ruleset, enabled/disabled checks, scope, and inputs**.

### 3.6. Legacy Backlog and New Warnings Differ Operationally

An older codebase may hold a triaged backlog with a remediation plan, while a new PR introduces a dangerous bug. Looking only at totals buries the fresh bug inside legacy noise.

Tracking **new findings**, **resolved findings**, **open findings**, triage status, and age clarifies progress far better than one grand total.

### 3.7. Hiding Warnings Improves Scores Without Improving Software

Disabling rules, adding broad suppressions, skipping folders, or downgrading errors makes dashboards look cleaner. Without evidence the underlying risk was addressed, **lower counts reflect only reduced visibility**.

Design metrics to reward **solving problems**, never **hiding signals**.

## 4. Example: Fewer Warnings Yet Higher Risk

Suppose two versions of an ordering service are scanned under identical scope and rules, producing **purely illustrative** results:

| Finding category | Version A | Version B |
| --- | ---: | ---: |
| Formatting/naming violations | 60 | 8 |
| Maintainability smells | 15 | 6 |
| Potential correctness bugs needing review | 2 | 3 |
| Security warnings needing priority assessment | 0 | 1 |
| **Total** | **77** | **18** |

Version B has **59 fewer warnings**. Yet one confirmed security finding on a customer-data path can far outweigh dozens of formatting warnings in Version A. Meanwhile, potential correctness signs even ticked up from 2 to 3.

We can state safely that **reported findings dropped in this scan**. We cannot safely declare **overall quality or risk in Version B is better**.

### 4.1. Conversely, More Warnings Can Mean Better Visibility

Suppose moving from Version C to D, a team enables transitive dependency scanning in SCA. Findings jump from 12 to 35 despite adding no new libraries. The updated measurement is simply **surfacing pre-existing hidden exposure**.

A fair assessment separates:

```text
Change in warning count
   = effect of code / dependency edits
   + effect of scan scope and configuration
   + effect of tool version and advisory updates
   + effect of team triage / suppression habits
```

This expression is a **mental model**, not an exact arithmetic decomposition. It reminds you that count changes can originate in the **measurement instrument**, not only the **system under test**.

## 5. Comparing Over Time Requires Preserving Measurement Context

Before claiming "warning trends improved," capture scan conditions per run:

| Required metadata | Why does it matter? |
| --- | --- |
| Commit, branch, build, and artifact | Identifies exactly what was scanned |
| Modules, paths, and code types in scope | Prevents comparing totals from mismatched code sets |
| Tool and version | Spots shifts in analyzer capability |
| Ruleset and toggle configuration | Spots rule additions or removals |
| Advisory DB / update timestamp | Critical for dependency scanners |
| Findings by type, severity, and status | Prevents losing meaning inside raw totals |
| Suppression rules and baselines | Distinguishes real fixes from hidden warnings |
| Test outcomes and related risk context | Adds evidence beyond static findings |

### 5.1. Example: Ratio Metrics Can Invert Conclusions

Suppose one ruleset runs across two scopes:

| Run | Total warnings | Lines of code in scope (LOC) | Warnings per 1,000 LOC |
| --- | ---: | ---: | ---: |
| A | 40 | 20,000 | 2.0 |
| B | 25 | 10,000 | 2.5 |

Counts dropped from 40 to 25, while density rose from 2.0 to 2.5 warnings per 1,000 LOC:

```text
A: 40 / 20,000 * 1,000 = 2.0
B: 25 / 10,000 * 1,000 = 2.5
```

Even so, **never declare B worse** solely because density climbed. If B excluded a structurally different module, dividing by LOC does not make the remaining code equivalent. LOC also ignores complexity and impact per warning.

**Lesson:** size normalization prompts deeper questions; it never removes the need for matching scope and semantics.

### 5.2. Comparing "New Findings" Against a Baseline Helps More

In codebases with large legacy backlogs, teams can:

1. **Establish a reviewed baseline** at adoption time.
2. Focus on blocking **unacceptable new findings**.
3. Schedule backlog cleanup by risk area and capacity.
4. Prevent the baseline from turning into a **permanent ignore list**.

Slow backlog burn-down does not prove new work is sloppy; an unchanged backlog does not guarantee zero new bugs. Monitor **inflow, outflow, and triage status** together.

## 6. Java Example: Zero Style Warnings Can Still Break Business Rules

Suppose the rule is: an order may ship only if **paid**, **not cancelled**, and **requested by the order owner**. To see why warning counts have limits, examine a cleanly formatted Java class:

```java
// ShippingPermission.java
import java.util.Objects;

public final class ShippingPermission {
    private ShippingPermission() {
    }

    public static final class OrderSnapshot {
        private final boolean paid;
        private final boolean cancelled;
        private final String ownerId;

        public OrderSnapshot(boolean paid, boolean cancelled, String ownerId) {
            this.paid = paid;
            this.cancelled = cancelled;
            this.ownerId = Objects.requireNonNull(ownerId, "ownerId");
        }

        public boolean isPaid() {
            return paid;
        }

        public boolean isCancelled() {
            return cancelled;
        }

        public String ownerId() {
            return ownerId;
        }
    }

    public static boolean canShip(OrderSnapshot order, String requesterId) {
        if (order == null || requesterId == null) {
            return false;
        }

        return (order.isPaid() || !order.isCancelled())
                && requesterId.equals(order.ownerId());
    }
}
```

The code uses clear naming, shallow logic, and likely passes style checks cleanly. Yet the condition:

```java
order.isPaid() || !order.isCancelled()
```

lets an **unpaid yet uncancelled** order—or a **paid yet cancelled** order—proceed whenever the owner matches. The contract requires **both conditions**, so the operator must be `&&`.

This is a **correctness bug with business consequences**, potentially violating workflow controls. You cannot detect whether such a bug exists from style warning counts; static analyzers catch certain suspicious patterns, yet no tool knows every business specification automatically.

### 6.1. Contract Tests Catch What Counts Miss

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class ShippingPermissionTest {
    @Test
    void paidActiveOrderOwnedByRequesterCanShip() {
        ShippingPermission.OrderSnapshot order =
                new ShippingPermission.OrderSnapshot(true, false, "customer-1");

        assertTrue(ShippingPermission.canShip(order, "customer-1"));
    }

    @Test
    void unpaidOrderCannotShipEvenWhenNotCancelled() {
        ShippingPermission.OrderSnapshot order =
                new ShippingPermission.OrderSnapshot(false, false, "customer-1");

        assertFalse(ShippingPermission.canShip(order, "customer-1"));
    }

    @Test
    void cancelledOrderCannotShipEvenWhenPaid() {
        ShippingPermission.OrderSnapshot order =
                new ShippingPermission.OrderSnapshot(true, true, "customer-1");

        assertFalse(ShippingPermission.canShip(order, "customer-1"));
    }

    @Test
    void differentRequesterCannotShip() {
        ShippingPermission.OrderSnapshot order =
                new ShippingPermission.OrderSnapshot(true, false, "customer-1");

        assertFalse(ShippingPermission.canShip(order, "customer-2"));
    }

    @Test
    void nullInputDoesNotGrantPermission() {
        assertFalse(ShippingPermission.canShip(null, "customer-1"));
    }
}
```

Against the buggy version, the **unpaid order** and **cancelled order** tests fail—concrete proof far stronger than a zero-warning style dashboard.

Fixing the expression to honor the contract:

```java
return order.isPaid()
        && !order.isCancelled()
        && requesterId.equals(order.ownerId());
```

This edit alters behavior and counts as a **bug fix**, not a style cleanup. These unit tests guard the specified cases, though in a full system you still need integration checks covering persistence, authentication, concurrency, and side effects.

### 6.2. Conversely, Style Warnings Do Not Mean Broken Business Logic

```java
// Likely to trigger several convention warnings:
long f(long n) {
    if (n >= 500000L) return 0L;
    return 30000L;
}
```

Tools may flag method name `f`, parameter `n`, magic numbers, braces, or formatting. Yet if the contract says "free from 500,000 VND, 30,000 VND below," the condition itself **works right for valid inputs** despite poor readability and missing negative-input validation.

Check the **actual contract** to know whether missing negative checks are a bug. Cleaning up style helps maintainability, without making every style warning a critical defect.

## 7. Classifying Findings to Prioritize Sensibly

A better question than "which warning appears most?" is "**which warning carries the greatest potential impact and strongest supporting evidence?**"

### 7.1. Separate Impact From Detection Confidence

| Factor | Question |
| --- | --- |
| **Impact** | If real, what is the consequence on data, money, access control, availability, or users? |
| **Trigger likelihood/exposure** | Does the path run often, face untrusted input, or hit special conditions? |
| **Finding confidence** | Does the tool have concrete path evidence or just a heuristic pattern match? |
| **Blast radius** | Is it inside a local helper or a shared library/core flow? |
| **Detection and recovery** | Do tests, logs, operational alerts, rollbacks, or reconciliation exist? |
| **Fix cost and risk** | Is a compatible patch available? Could immediate edits cause regressions? |

A finding tagged low by a tool can still deserve top priority on a payment or access-control path. Likewise, a "high" warning still requires verifying component identity, version, and reachability.

### 7.2. Example Prioritization Within One Pull Request

| Hypothetical finding | Investigation priority | Rationale |
| --- | --- | --- |
| Flawed authorization check lets other users view orders | **Very high** | Risk of unauthorized data access |
| Upload decoder matches known advisory | **High, needs verification** | Untrusted input on an active execution path |
| Database exception caught and returns empty list | **High or medium depending on impact** | Masks failures as valid empty results |
| Duplicate fee logic between checkout and reporting | **Check contract** | Possible policy drift, though historical reports may differ intentionally |
| 30 formatting warnings from skipped formatter | **Low standalone business risk** | Auto-fixable, worthwhile for consistency |

These priority tiers are illustrative guides, not a universal scoring formula; final calls depend on concrete context and evidence.

## 8. Triage: From Warning Counts to an Actionable Worklist

A triage process avoids both extremes: "every warning is a bug" and "scanners are noisy so ignore everything."

```mermaid
flowchart TD
    A["Tool emits finding"] --> B["Verify code, config, and scan scope"]
    B --> C{"Right component and reachable path?"}
    C -->|No| D["Fix detection / record justified false positive"]
    C -->|Yes| E["Check against contract and risk"]
    E --> F{"Actionable problem?"}
    F -->|Yes| G["Prioritize, assign owner, fix, and verify"]
    F -->|Uncertain| H["Gather evidence or apply temporary safeguard"]
    F -->|No| I["Record reason, scope, and review date"]
    G --> J["Re-run check and track outcome"]
    H --> E
```

A finding record might track:

```yaml
# ILLUSTRATIVE TEMPLATE, not a required format for any specific tool.
id: CHECK-042
source: static-analysis
rule: potential-null-dereference
scope: checkout-service/src/main
component: OrderTotalsService
detectedIn: build-184
status: confirmed
impact: payment-total-can-fail
owner: checkout-team
action: validate-input-before-access
verification: boundary-test-and-re-scan
```

Names and IDs here are illustrative. Real records should fit team workflows and avoid exposing sensitive details on public dashboards.

### Statuses Worth Distinguishing

| Status | Meaning |
| --- | --- |
| **Newly detected** | Signal needing review; insufficient evidence yet |
| **Confirmed** | Verified issue against contract or assessed risk |
| **Justifiably unaffected** | Evidence shows trigger conditions cannot apply in this scope |
| **False positive** | Verified mismatch on target or path per evidence |
| **In progress** | Assigned owner with concrete remediation plan |
| **Fixed and verified** | Code/dependency/config updated and re-checked in scope |
| **Accepted exception** | Approved by owner with rationale, expiration, and review trigger |

Never lump all these statuses together as "open bugs." Proper classification lets dashboards reflect **risk-management status**, not raw tool line counts.

## 9. Combining Warnings With Other Evidence

No single metric replaces the rest. Pick measurements that **answer the decision question**.

| Evidence source | What it reveals | Limitation |
| --- | --- | --- |
| Static analysis warnings | Code patterns or potential fault paths found | Can emit false positives or miss business logic |
| Dependency/SCA warnings | Known advisories in scoped library versions | Does not prove exploitability in your app |
| Line/branch coverage | Executed lines and branches in tests | Does not measure assertion strength |
| Mutation testing | Whether tests catch chosen fault mutations | Limited by mutant operators and equivalents |
| Test pass/fail | Whether behavior matches expectations on tested cases | Leaves untested scenarios unverified |
| Design/API review | Whether responsibilities, contracts, and edits fit | Requires domain context and code evidence |
| Production defect data | Issues occurring during live operations | Depends on observability, traffic, and time |
| Maintenance metrics | Fix times, complexity, change scope | Influenced by org structure and domain difficulty |

### 9.1. Avoid Unexplained "Composite Quality Scores"

A formula like:

```text
qualityScore = 100 - warningCount
```

has no basis for comparing modules of different scale or risk, and motivates stripping checks out of configs rather than fixing issues.

Even weighted formulas like "high = 10 pts, low = 1 pt" mislead: **fixing ten formatting warnings never compensates for leaving one authorization flaw open**. If using summary scores at all, publish weights, limits, and **non-compensable conditions**, keeping component breakdowns visible for inspection.

### 9.2. Match Evidence to Risk Type

For billing: boundary tests, arithmetic checks, overflow guards, reconciliation.  
For authorization: negative tests, identity verification, boundary checks.  
For file-processing libraries: SCA, malformed input tests, resource limits, integration checks.  
For maintainability: control flow, dependencies, testability, change history, and owner reviews.

**Warning counts inform the picture**; they do not define what the picture needs to show.

## 10. Designing Responsible CI Quality Gates

A *quality gate* stops changes carrying unacceptable risk, yet setting "warning count must be 0" creates two problems:

- Blocking low-impact formatting nits while subtle business bugs with zero warnings pass right through.
- Encouraging teams to disable rules or sprinkle suppressions just to pass numbers.

A sound quality gate uses **multiple independent criteria**:

1. Builds and required tests must pass.
2. Critical API/contract edits receive proper compatibility checks.
3. New security or sensitive-data findings undergo risk-policy triage.
4. Agreed formatter/linter checks run stably and offer easy automated fixes.
5. Unjustified suppressions or shrinking scan scopes trigger mandatory review.
6. Failed scanners or stale data must never silently report "0 findings"; pipelines must clearly flag **unchecked**.

### Illustrative Gate Policy

| CI signal | Sample action | Rationale |
| --- | --- | --- |
| Critical unit test fails | Block merge | Behavior breaks checked expectations |
| New security finding on sensitive path | Block or require formal risk sign-off | Impact must be verified pre-release |
| Auto-fixable formatter warnings | Require running formatter | Maintains consistency at low cost |
| Existing legacy maintainability backlog | Track burn-down plan | Keeps visibility without paralyzing every PR |
| SCA tool fails to fetch advisories | Flag incomplete scan; follow policy | Never assume zero risk |
| Unexplained new suppression | Require review | Prevents artificial clean counts |

These are example engineering decisions, **not mandatory universal defaults**. Gate strictness should match product type, blast radius, and actual control needs.

### 10.1. Protecting "New Code" Without Ignoring Legacy Debt

A practical strategy:

- Block **unacceptable new findings** in modified code.
- Maintain existing backlog with explicit owners prioritized by risk.
- Target high-risk legacy zones intentionally rather than forcing every small PR to scrub the entire repo.
- Periodically review backlog items and expiring suppressions.

This lowers day-to-day friction without becoming an excuse to **indefinitely defer known severe bugs**.

## 11. False Positives, Suppressions, and "Pretty Numbers"

Not every warning calls for code edits. Rules can misfire due to missing context or analyzer limits. Still, handling should stay transparent.

A responsible suppression states:

| Field | Example question |
| --- | --- |
| Specific finding | Which rule, in which snippet or component? |
| Rationale | Why is this a false positive, unaffected, or accepted risk? |
| Evidence | Are there tests, logs, call graphs, contracts, or path proofs? |
| Scope | Suppressing only the exact spot, or disabling an entire rule? |
| Owner | Who approved and who tracks it? |
| Expiry or review trigger | When must it be re-evaluated if code, dependencies, or environments shift? |

Hypothetical explanatory comment:

```java
// Scanner rule XYZ is a false positive here because input is validated
// in the immutable constructor; see test constructorRejectsNull().
// Scoped strictly to this site; review if the contract changes.
```

That snippet is an **explanatory template**, not tool-specific suppression syntax. In real projects, use the narrowest suppression mechanism supported by your tool.

When similar false positives repeat because a tool misreads a code pattern, revisit rule config or API clarity. **Disabling entire rule categories to reach 0 warnings** is never proof the risk disappeared.

## 12. Pitfalls of Using Warning Counts as Performance Targets

When a count becomes the sole target, people inevitably optimize **reported numbers** over the quality attribute itself.

Examples:

- Moving complex code into unscanned directories.
- Swapping strict rules for lenient ones.
- Adding blanket suppressions.
- Cherry-picking easy trivial warnings to drop totals quickly while ignoring high-impact issues.
- Stuffing code into giant helpers that dodge certain checks while hurting readability and testability.
- Avoiding enabling new scanners for fear of "warnings going up."

These distortions happen even among well-intentioned engineers, because "fewest warnings" fails to capture the real aim: **fewer defects and lower risk**.

### 12.1. Good Metrics Support Concrete Decisions

Instead of asking "how many warnings did we eliminate?", ask:

1. Which new findings were confirmed and resolved?
2. Where do open high-impact risks sit, and who owns them?
3. Do reports share scope and rulesets for valid comparison?
4. Which critical bug classes can our test suite catch?
5. Do we have evidence the system handles failures and bad inputs properly?
6. Are suppressions being reviewed or silently piling up?

Warning counts remain valuable for **spotting trends and allocating effort**, provided they always carry context preventing overreach.

## 13. Reading a Meaningful Quality Dashboard

A good dashboard needs no flashy widgets. It helps readers see **scope, status, and what to do next**.

**Hypothetical** report for a module:

| Signal group | Illustrative result | Responsible reading |
| --- | --- | --- |
| Scope | 18,000 LOC, runtime dependencies, main Java sources | Excludes build plugins and integration setup |
| Open static findings | 23 | Inspect category and confidence, not total alone |
| New findings in PR | 2 | Assess impact before merging |
| Confirmed high-impact findings | 1 | Assigned owner, plan, and due cycle |
| Assessed false positives | 3 | Documented evidence and narrow suppressions |
| Unit tests | 418/418 passed | Does not prove untested scenarios pass |
| Branch coverage | 78% | Unexecuted branches remain; assertion strength unmeasured |
| Priority-code mutation score | 72% per tool convention | Review surviving mutants and scope |
| Dependency findings | 4 needing review | Verify usage paths, versions, and patches |
| CI plugin scan | Not configured | This is an **observability gap**, not "0 issues" |

From this table, the next actions are **addressing the confirmed high-impact finding**, reviewing the two new PR findings, and adding CI plugin scanning. Spending all effort trimming 23 open warnings down to 20 first would miss the priorities.

### 13.1. Annotate Methodology Changes on Dashboards

If a sprint enables a new race-condition rule, mark the warning spike as "expanded ruleset." If swapping scanners, verify finding mapping before plotting continuous lines. If refactoring narrows scanned scope, reset baselines or label periods non-comparable.

A polished chart lacking methodology notes drives bad decisions—especially if teams are evaluated on raw warning totals.

## 14. Review Checklist When Someone Infers Quality From Warning Counts

When hearing "this module is clean because it only has 3 warnings" or "the new build is bad because it has 40 warnings," ask:

1. **Which attribute is measured?** Style, maintainability, correctness, security, or dependencies?
2. **Which tool and ruleset?** Were any rules disabled or altered?
3. **Is scope complete and comparable?** Modules, paths, runtime/test/build, generated code?
4. **Which build does it cover?** Commit, build, artifact, environment?
5. **Are counts inflated by duplicates?** Can one root bug emit multiple findings?
6. **What are impact and confidence?** Were critical findings individually reviewed?
7. **Which findings are new, open, resolved, or suppressed?**
8. **Are there known false positives and false negatives?** On what evidence?
9. **What do tests and business evidence show?**
10. **Did warnings drop from real code fixes or shifted scan settings?**
11. **What risks sit in unscanned areas?**
12. **Which actions create observable improvements for users or maintainers?**

Until key questions are answered, keep conclusions faithful to the data: **"Reported warnings in this scan decreased,"** rather than **"overall system quality definitely improved."**

## 15. Practice Exercise

Two teams report outcomes after a change cycle. All numbers are **purely hypothetical**:

| Data point | Team A — Checkout module | Team B — Reporting module |
| --- | --- | --- |
| Static analysis warnings | 12 | 65 |
| Formatting warnings among those | 3 | 54 |
| Untriaged correctness findings | 2 | 1 |
| Security-related findings | 1 | 0 |
| Branch coverage | 88% | 92% |
| Passing tests | 210/210 | 380/380 |
| Scan scope | `src/main/java` only | `src/main/java` and generated sources |
| Transitive dependency scan | Not yet enabled | Enabled |
| New warnings from recent edits | 3 | 2 |

Team A claims "checkout has fewer warnings so it's better code." Team B claims "reporting has higher coverage so our tests are definitely stronger."

Complete these tasks:

1. Identify **at least four reasons** why both conclusions lack solid support.
2. List missing context needed before comparing: scale, tools, rulesets, triage status, severity, data context, and scan timing.
3. Explain why checkout's single security finding warrants dedicated attention despite Team A's lower warning total.
4. Build a hypothetical **new / open / confirmed / false positive / suppressed / resolved** triage table for both teams without assuming untriaged findings are real bugs.
5. Propose at least three additional verification steps for checkout: billing boundary tests, negative authorization tests, dependency/payment failure tests.
6. Suggest how to verify test fault-detection strength in reporting instead of relying only on 92% branch coverage.
7. Design a PR quality gate distinguishing **formatting warnings** from **high-risk new findings**. What metadata must exemptions record?
8. If Team B's warnings drop from 65 to 20 after excluding generated code from scans, how should that result be reported without misleading readers?
9. Suppose Team A enables transitive dependency scanning and uncovers 8 new advisories without changing code. Does the higher warning count prove Team A's quality just dropped? What should the team do?
10. Write a concise summary sentence for leadership stating both what is known and the key **evidence gaps** for each team.

**Hint:** A strong conclusion does not need to declare Team A or Team B "winner." It separates **observed metrics**, **how data was produced**, **potential user risks**, and **missing verifications**.

## Key Takeaways

**Warning counts are signals, not standalone measures of code quality.** Reading them right requires knowing what the tool checked, under which rules, on which build, and the real impact of each finding. Separate raw counts from confirmed defects; prioritize risks by contracts and context; track new findings, backlogs, and suppressions; and pair warnings with tests, reviews, operational data, and external dependency evidence. Quality improves when **behavior gets more reliable and risks are better controlled**, not merely when a dashboard displays a smaller number.
