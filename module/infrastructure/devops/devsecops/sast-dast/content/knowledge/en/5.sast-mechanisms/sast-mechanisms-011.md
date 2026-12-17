# SAST Accuracy, Coverage, and Computational Cost

## Lesson Objectives

**SAST (Static Application Security Testing)** finds indicators of vulnerabilities by analyzing source code, bytecode, or intermediate representations without running the application through live business flows. Tools like **Semgrep** and **CodeQL** can detect dangerous code patterns, trace data flows, and pinpoint locations needing review during development. However, a successful scan does not mean every vulnerability was found, nor does every alert represent a real flaw.

When adopting SAST in **DevSecOps**, teams always balance three factors:

1. **Accuracy:** how likely are alerts to be true? Are dangerous flaws being missed?
2. **Coverage:** which code, languages, data flows, and vulnerability classes were actually analyzed?
3. **Computational and operational cost:** how long do scans take, how many resources do they consume, and how much human effort is spent verifying results?

In the **DEVSECOPS_SAST_DAST** module, SAST sits alongside **DAST (Dynamic Application Security Testing)**, such as **ZAP**, to choose suitable techniques. This lesson focuses on SAST mechanisms and limits; SAST findings must be read, verified, triaged for false alerts, and integrated into **CI/CD** according to risk.

After this lesson, you can compute and interpret **precision** and **recall** on a labeled dataset; identify SAST coverage dimensions; explain why deeper flow analysis usually consumes more resources; and design tiered scanning while explicitly recording unchecked areas.

## 1. SAST “Accuracy” Has Multiple Meanings

Some teams lump all metrics under “accuracy”, yet in vulnerability detection we must separate **alert correctness** from **ability to find real bugs**.

### 1.1. Confusion Matrix

Suppose we have an **independently verified** codebase where each case has a defined label indicating whether a vulnerability exists per evaluation criteria. Comparing SAST predictions against ground truth:

| | Truly vulnerable | Truly not vulnerable |
| --- | --- | --- |
| **SAST alerts** | **True Positive (TP):** correct detection | **False Positive (FP):** false alert |
| **SAST does not alert** | **False Negative (FN):** missed flaw | **True Negative (TN):** correct silence |

In practice, labeling a “true vulnerability” requires examining code, conditions, data paths, and impact. A severity label or “potential” notice from a scanner **does not automatically become a TP**. An unverified alert also **does not automatically become an FP**.

For a specific detection rule, you can use:

- **Precision (correctness of alerts):** `TP / (TP + FP)`. Among evaluated alerts, what fraction are actually right?
- **Recall (detection capability):** `TP / (TP + FN)`. Among real vulnerabilities within evaluation scope, how many did the scanner find?
- **False-positive rate (FPR):** `FP / (FP + TN)`, requiring a clearly defined set of negative cases.
- **F1-score:** `2 × precision × recall / (precision + recall)`, summarizing the balance of both metrics when both are defined.

**Do not confuse precision with accuracy** (proportion of correct predictions across all samples, `(TP + TN) / (TP + FP + FN + TN)`). Non-vulnerable cases typically dominate, making accuracy look high even when a scanner misses many critical flaws. TN counts are also hard to define unless “non-vulnerable” is modeled into explicit test units.

### 1.2. Metric Calculation Example

A fully labeled benchmark within SQL injection testing scope has:

| Metric | Illustrative value |
| --- | ---: |
| True alerts (TP) | 24 |
| False alerts (FP) | 8 |
| Missed real flaws (FN) | 6 |
| Total alerts | 32 |
| Total real flaws | 30 |

Then:

~~~text
Precision = 24 / (24 + 8) = 75%
Recall    = 24 / (24 + 6) = 80%
F1        = 2 × 0.75 × 0.80 / (0.75 + 0.80)
          ≈ 77.4%
~~~

The accurate interpretation is: **on this benchmark, under the stated labeling and counting rules**, 75% of alerts are true and the scanner found 80% of real flaws. Never generalize those two numbers to “SAST always finds 80% of vulnerabilities” across other languages, repositories, versions, rules, or bug classes.

**Prerequisite for meaningful recall:** you must also know the **un-alerted vulnerabilities**. In a real codebase, the list of missed bugs is generally unknown; a 0-finding report **lacks data to compute recall**, and cannot prove “zero FN”.

### 1.3. Count by “Finding” or by “Root Cause”?

One dangerous data flow can trigger multiple alerts across different files or sinks; conversely, one alert might point to a location to investigate before bug boundaries are clear. Before computing metrics, lock down:

- Evaluation unit: a **finding at a code location**, a **`source–sink` path**, a **root cause**, or an **exploitable vulnerability**?
- Deduplication rules: multiple rules pointing to one root cause, multiple scans of the same bug, and multiple traces reaching one sink.
- Context: commit, language, bug class, severity, rule version, dataset, and human labeler.
- Status: **confirmed**, **false positive**, **needs investigation**, **accepted risk**, **fixed** — do not merge these statuses.

For instance, if 20 alert traces all stem from one concatenated SQL construction, counting them as 20 “vulnerabilities” inflates risk counts. Counting rules must stay consistent across measurement runs.

## 2. How Analysis Mechanisms Affect Accuracy

SAST is not a single check. Different analyses observe different relationships in code; thus detection quality and cost also differ.

| Analysis method | Observable | Common limitations | Relative cost |
| --- | --- | --- | --- |
| **Text/regex matching** | Strings or simple syntax patterns | Easily confuses context; hard to track values and program structure | Usually low |
| **AST/syntax pattern** | Expression structure, function calls, code locations | Does not fully understand data origins and value transforms alone | Usually low to medium |
| **Control-flow analysis** | Branches, loops, possible control flows | Path counts grow; runtime conditions can be hard to decide | Depends on depth and model |
| **Data-flow / taint analysis** | Data from **source** to **sink**, propagation steps, and sanitizers | Depends on library models, aliases, dynamism, interprocedural paths | Usually higher than simple patterns |
| **Interprocedural / context-sensitive analysis** | Data relations across functions and calling contexts | Requires call graph construction and managing many contexts | Can be very high |

Do not assume “CodeQL is always slower than Semgrep” or “Semgrep only checks AST patterns”: **both configuration and rule/query type determine actual work**. Semgrep offers pattern rules and taint analysis capabilities; CodeQL builds a program database and executes queries, including diverse data/control-flow analyses. Results and timing depend on language, tool version, ruleset/query pack, and config.

### 2.1. Example: From Syntax Pattern to Data Flow

Look at illustrative Python code:

~~~python
def lookup_order(conn, user_id):
    query = "SELECT * FROM orders WHERE owner = '" + user_id + "'"
    return conn.execute(query)

def lookup_order_safe(conn, user_id):
    query = "SELECT * FROM orders WHERE owner = ?"
    return conn.execute(query, (user_id,))
~~~

In the first function, **external values are concatenated into SQL syntax**. A simple rule might look for string concatenation inside `execute(...)` or in the assignment to `query`. If a rule only looks for concatenation directly inside the `execute` call, it may **miss** the example because concatenation happens on an earlier line.

A properly modeled data-flow analysis can connect:

~~~text
user_id (assumed untrusted data source)
  -> string concatenation
  -> variable query
  -> conn.execute(query) (sensitive usage point)
~~~

In the second function, the parameter is passed separately to the driver; if the API truly supports **parameterized queries** in that syntax, data does not alter SQL structure. A rule ignoring this binding mechanism can produce false alerts.

**Two points to verify:** does `user_id` actually come from an untrusted source on the relevant call path, and is `conn.execute` here truly a SQL API with the assumed semantics? The scanner needs accurate models of sources, sinks, wrappers, and sanitizers; when missing, both FP and FN can occur. The snippet only explains principles and does not represent every database driver.

### 2.2. Trade-Offs of Deep Static Analysis

As analysis depth increases, tools can track more relationships yet must handle more states:

- **Intraprocedural vs. interprocedural:** rules limited to the current function are simpler; traversing wrappers, helpers, and callbacks requires complex call modeling.
- **Path-sensitive:** inspects `if/else` conditions to prune infeasible flows; simultaneously must track many branches.
- **Context-sensitive:** separates calls to the same function with different arguments or contexts; context counts can grow large.
- **Field-sensitive:** distinguishes `obj.safe_value` from `obj.user_input`; requires alias and object modeling.
- **Framework/library models:** understands routes, ORMs, templating, sanitizers, async jobs, and data-writing methods. Missing models can lead to FP or FN.
- **Dynamic languages and reflection:** calls, imports, or property names can be decided at runtime; static call graphs must approximate or omit some edges.

Expanding too many paths can produce **alerts for impossible scenarios** (FP). Pruning branches or failing to understand wrappers can **miss dangerous paths** (FN). No depth configuration guarantees simultaneous improvements in precision, recall, and speed.

### 2.3. Soundness, Completeness, and Verifiability

In static analysis theory, an analysis is **sound with respect to a stated property and model** if it misses no true violations falling under the model's assumptions. To guarantee that, analysis typically must **over-approximate** possible runs, increasing the number of cases to review.

Conversely, a check trying to alert only with strong evidence may yield fewer FPs yet miss hard-to-analyze cases. For general programs, no finite tool exists that always reaches completely accurate conclusions while deciding every non-trivial behavioral property for all inputs. In real products, tools also have language, library, depth, and resource bounds.

**Note:** never claim Semgrep or CodeQL is “universally sound” or “universally complete”. Read docs for the **specific rule/query and analysis mode**, noting models and limits. A “data path can reach sink” alert is **evidence to inspect**, not automatic proof of runtime exploitability.

## 3. SAST Coverage Is Not Just Percentage of Files

Suppose CI prints “scanned 100% files”. That figure may only mean every intended file was read by the scanner. It does not assert every function was understood properly, every interprocedural flow was traced, or every vulnerability class had a matching rule.

### 3.1. Coverage Dimensions to Distinguish

| Coverage dimension | Question to ask | Examples of uncovered portions |
| --- | --- | --- |
| **Repository/commit** | Were the exact source code and deployed revision analyzed? | PR scans one branch while staging builds from another commit |
| **Files/modules** | Which directories, generated code, internal libs are included/excluded? | `src/legacy` ignored, yet still hosts reachable APIs |
| **Languages/frameworks** | Do scanner and rules support the languages, frameworks, and versions? | Service uses two languages yet only one was selected |
| **Build/extraction** | Were AST/database/call graphs built successfully for target parts? | CodeQL extraction omitted a key build module |
| **Rules/queries & CWE** | Which bug classes have available and enabled rules? | SQL injection rules exist, yet no tenant authorization checks |
| **Data paths** | Can wrappers, callbacks, sanitizers, and sinks in the app be followed? | Source passes through an unmodeled helper |
| **Branches/conditions** | Are complex branches skipped, contexts pruned, or timed out? | Deep branches not analyzed completely |
| **Configs & secrets** | Are IaC, policies, configs, and secrets checked by suitable mechanisms? | Only app-language rules run; Kubernetes manifests unchecked |
| **Dependencies** | Is dependency code in scope? Is a component-version checker used? | Closed library source unreadable; version risks need separate **SCA** |
| **Business logic** | Are resource ownership, quotas, and authorization rules modeled? | BOLA or approval-flow bypass lacks matching rules |

**SAST does not replace SCA:** identifying libraries with known CVEs by version normally belongs to **Software Composition Analysis**. Parsing your own source code does not mean dependency vulnerabilities were thoroughly assessed.

### 3.2. Planned Scope and Observed Coverage

Retain two layers of information:

1. **Planned scope:** repositories, commits, modules, languages, rulesets, bug classes, and data paths scheduled for inspection.
2. **Observed coverage:** files actually read, modules successfully built/extracted, rules actually executed, errors or timeouts, and exclusions.

Example:

~~~text
Target commit:          abc1234
Planned code:           api/, worker/, shared/
Observed SAST code:     api/, shared/
Unscanned:              worker/ (language extraction failed)
Enabled checks:         rule pack A, query suite B
Unsupported behavior:   dynamic plugin loading path
Scan exit status:       task completed with coverage gap
~~~

An accurate summary is “scanned `api/` and `shared/` components on commit `abc1234`; no valid results for `worker/`”. Never write “entire backend is safe” even if the scan job exited cleanly.

### 3.3. Coverage Ratios to Use and Avoid

When denominators are well-defined, you can compute:

- **File coverage:** `eligible files analyzed / eligible files in planned scope`.
- **Module coverage:** `target modules processed successfully / total planned modules`.
- **Requirement rule coverage:** `security requirements with suitable checks / total identified requirements`, noting that having a check **does not prove** all violations are caught.
- **Rule-test coverage:** labeled test cases detected vs. missed by a rule, used when evaluating rule quality.

Never translate `90% file coverage` into `90% vulnerability coverage`. One small unscanned module might house most authorization logic or sensitive data; risk weight across files is uneven.

SAST usually does not observe **actual execution paths** directly. When assessing bugs manifesting on running apps, **DAST with ZAP**, integration tests, or manual verification can add evidence. Conversely, DAST finding no flaws in a test run does not prove source code lacks dangerous paths.

## 4. What Comprises SAST Computational Cost?

Execution time and resource usage are affected by source size, analysis depth, build availability, rules/queries, caching, hardware, and concurrent jobs. Beyond CPU/RAM, there is **human cost** to triage findings.

### 4.1. Time and Resource Breakdown

A simple planning model:

~~~text
T_total ≈ T_prepare + T_parse_or_extract
        + T_analyze + T_generate_results
        + T_queue_or_wait

T_operational ≈ T_total + T_human_triage + T_retest
~~~

Where:

- **Prepare:** checking out code, installing tools/dependencies, initializing environment and caches.
- **Parse/extract:** reading code, parsing syntax, creating IR or **CodeQL database**, and performing required build/extraction steps.
- **Analyze:** executing patterns, data-flow, taint, or other queries.
- **Generate results:** formatting JSON/SARIF, merging and uploading artifacts, redacting secrets.
- **Queue/wait:** waiting on runners, CPU, RAM, I/O, or resource locks.
- **Human triage/retest:** verifying alerts, diagnosing root causes, fixing code, adding regression tests, and re-checking.

The formula is a **mental model**, not an exact measurement equation for every tool; steps may overlap or run in parallel.

### 4.2. Why Can Deep Analysis Be Resource-Intensive?

Suppose a program has many indirect calls, conditional branches, aliased objects, and loops. To determine whether input reaches a dangerous sink, the scanner must construct a model accurate enough yet still executable.

Factors driving cost up:

- **Growing file counts, LOC, and dependencies** generally mean more data to parse/index and more relationships to analyze.
- **Interprocedural call graphs** require linking many functions; increasing call depth or context sensitivity multiplies states.
- **Path-sensitive analysis** separates many branches; potential path counts can explode rapidly with condition counts, forcing state merging, approximations, or bounds.
- **Taint tracking** across frameworks, closures, async handlers, and object fields must track complex data relationships.
- **Broad rules/queries or heavy relational joins** can consume far more CPU, RAM, and time than a small pattern.
- **Generated code**, large monorepos, duplicated libraries, and unstable builds can make extract/index phases costly.
- **Missing caches, memory-constrained runners, or concurrent jobs** increase wait times and timeout risk.

There is no universal Big-O formula applying to all SAST. A simple AST rule on linear code behaves very differently from interprocedural data-flow analysis; even two queries on the same CodeQL database have distinct costs. Reliable configuration choices rest on **measuring against your real repository and workload**, not assigning a single complexity class to “SAST”.

### 4.3. Cost of False Alerts and Duplicate Alerts

Beyond machine runtime, alerts needing human review can cost more than detection compute:

~~~text
Illustrative example:
  Alerts emitted by one scan:             120
  Deduplicated alerts:                     20
  Alerts requiring human verification:    100
  Assumed average triage time:      8 min/alert
  Estimated total triage effort:    800 min (~13.3 hours)
~~~

If adding context to a rule eliminates 40 false alerts without losing priority detections, the team saves substantial review effort. **However**, if tuning excludes things too broadly, falling alert counts might just mean more missed FNs. Measuring **detection quality and coverage together** reveals whether improvement is real.

## 5. Trade-Off Relationships: Accuracy, Coverage, and Cost

There is no single “scan deeper” knob that improves every metric at once. Distinguish configs that **reduce FP**, configs that **expand scope/recall**, and configs that **cut runtime**.

| Configuration choice | Expected benefit | Price / risk | Evidence to measure |
| --- | --- | --- | --- |
| Enable rules for new bug classes | Can expand taxonomy coverage and recall | More alerts/FP, longer runtime and triage | Rule coverage, positive/negative tests, TP/FP per rule |
| Expand scan from one module to whole repo | Catches flaws in previously unscanned code | CPU/RAM, scan time, legacy noise | File/module coverage, new flaws found |
| Enable interprocedural data-flow analysis | Can trace flows through helpers and wrappers | Higher model needs, resources, FP from approximation | TP/FN on long-path test sets |
| Add sanitizer and library modeling | Can lower FP, improve data propagation | Maintenance cost as libraries/frameworks evolve | Regression cases for sanitizers and sources/sinks |
| Scan only changed code in PRs | Fast feedback, lower CI load | Misses effects from unchanged code, cross-file paths, and existing debt | Delta coverage, full-scan cadence |
| Exclude generated/vendor code | Smaller footprint and runtime | Misses executed code if no alternative check exists | Exclusion lists, corresponding risk checks |
| Report only high-confidence findings | Less noise, higher alert precision | Can lower recall for statically hard-to-prove bugs | TP/FP/FN by benchmark and severity |
| Increase timeout or RAM for analysis | Reduces dropped deep queries | Higher runner costs and queueing | Timeouts, peak memory, scan time |

**Principle:** cutting time by skipping scans must be stated as a **coverage change**, never framed as “optimization with zero impact on detection”. Filtering alerts solely by severity also requires explicit decisions on which bug classes are prioritized and who owns the rest.

### 5.1. When Should Precision Be Prioritized?

Suppose a team handles hundreds of pull requests daily, each demanding quick feedback. If every unverified alert blocks merge, triage becomes a bottleneck. You can choose:

- High-confidence rules directly tied to edits and critical assets for **gating**.
- Other alerts still saved as artifacts and routed to an owned triage backlog; never vanishing from sight.
- Tuning rules, adding positive/negative tests, and **evidence-backed** narrow suppressions instead of disabling entire check groups.

This improves **actionability of PR alerts**, without claiming the whole system achieved high recall.

### 5.2. When Should Coverage/Recall Be Prioritized?

Periodic assessments, major pre-release gates, or post-incident reviews can tolerate longer scans:

- Expand modules and rule/query suites per threat model.
- Run deep data-flow checks or full-repository scans on suitable runners.
- Allocate time for triage and manual testing of high-risk areas.
- Cross-check with **ZAP/DAST** on staging and role-based tests, since business logic flaws rarely have exact SAST patterns.

Even then, monitor FP, timeouts, and skipped code, because more alerts do not automatically mean better detection.

## 6. Multi-Tier Scanning Strategy in CI/CD

CI/CD design must deliver early feedback while leaving sufficient time and resources for deep scans. One layout:

~~~mermaid
flowchart TD
    PR["Pull request"] --> FAST["Fast SAST: priority rules, defined delta/targets"]
    FAST --> GATE{"Reliable blocking rule needing action?"}
    GATE -->|Yes| FIX["Triage and fix, add regression test"]
    FIX --> PR
    GATE -->|No| BUILD["Build/test and archive SAST artifacts"]
    BUILD --> MERGE["Merge or prepare release"]
    MERGE --> DEEP["Full SAST: code + deep data-flow/queries"]
    DEEP --> DAST["Staging ZAP DAST and risk-based manual tests"]
    DAST --> AGG["Consolidate findings, verify, and log coverage gaps"]
    AGG --> POL{"Meets release policy?"}
    POL -->|Not yet| FIX
    POL -->|Meets| REL["Approve release with evidence"]
~~~

### 6.1. Pull Request Scan Tier

Prioritize checks giving fast signals relevant to recently changed code. Record clearly:

- Commit/PR, languages, and modules included in the scan.
- Rule/query sets, scanner version, failed or skipped steps.
- New findings vs. baseline, plus pre-existing findings if display scope requires.
- Blocking thresholds and triage/exception workflows; avoid blocking solely because unverified alert counts rose.

**Note:** delta scans of modified files can miss how editing a helper exposes a bug in an unchanged caller. That is why a separate full/deep tier and security-debt policy are required.

### 6.2. Periodic or Pre-Release Scan Tier

Run on the exact commit/build artifact, inspect all delivered code in scope, enable extra risk-based rules/queries, and allocate sufficient resources. Record runtime, timeouts, extraction errors, exclusions, alert counts by rule/severity, and issue links.

Combining **Semgrep** and **CodeQL** can yield complementary evidence across different analysis depths, though duplicate findings will occur. Deduplicate by root cause and source code; never sum alert counts from both tools and claim that many distinct vulnerabilities.

### 6.3. Running DAST to Supplement

DAST (such as **ZAP**) checks real application responses at authorized endpoints. When verifying a SAST finding:

1. Identify source code, commit, source/sink, and the finding's impact hypothesis.
2. Ensure staging runs the exact build, endpoints sit inside authorized scope, and safe test data is used.
3. Design a test verifying expectations; log requests/responses and app state without exposing real sensitive data.
4. If DAST fails to reproduce, examine missing permissions, data, execution paths, or environment conditions; **do not automatically classify SAST as false positive**.
5. With evidence in hand, fix the root cause in code, add regression tests, and rerun appropriate checks.

DAST is **supplemental evidence**, not an oracle for every SAST TP/FP decision.

### 6.4. Distinguishing Pipeline Statuses

| Status | Meaning | How to handle |
| --- | --- | --- |
| **SCAN_PASSED_NO_FINDINGS** | Tool ran validly over observed scope, emitting zero findings under config | Store report and coverage; do not call absolute safety |
| **FINDINGS_REQUIRE_TRIAGE** | Alerts exist needing human evaluation | Verify FP/TP, prioritize fixes, and record status |
| **SCAN_FAILED** | Tool crashed, extraction failed, or queries incomplete | Fix pipeline or environment, rerun; never equate with “no finding” |
| **COVERAGE_INCOMPLETE** | Part of planned scope skipped, unsupported, or timed out | Record gap, owner, compensating tests, or follow-up schedule |
| **SCAN_NOT_EXECUTED** | Step skipped or preconditions unmet | Log reason and approving authority |

A technically green job can still harbor a **coverage gap**. Quality gates should evaluate **check status, context, and findings**, not exit codes alone.

## 7. Evidence-Based Evaluation of SAST on a Project

You do not need full labels for an entire repository before improving rules. Start with a small **independently expert-verified** sample set reflecting target languages, frameworks, and priority bug classes.

### 7.1. Building a Labeled Test Set

A practical process:

1. Pick high-value bug classes per threat model, such as SQL injection, command injection, unsafe deserialization, or sensitive data handling.
2. Create/collect closely matched **positive (vulnerable)** and **negative (safe)** cases, where negatives use valid parameterization, validation, or sanitizers.
3. Include direct flows, helper/wrapper flows, conditional branches, and real framework patterns—not just trivial pattern-matching snippets.
4. Verify labels via code review, API/library models, and controlled tests when needed. Mark uncertain cases instead of forcing them into TP or FP.
5. Run specific rules/queries, deduplicate per convention, compute TP/FP/FN, precision/recall **only over fully labeled sets**.
6. Record resources and runtimes on identical runners, commits, versions, configs, and cache states. Repeat measurements when rules change.

**Never treat scanner-emitted findings as the entire ground truth**, because doing so hides missed flaws. Triaging a sample of alerts can estimate precision on that sampled subset, yet **cannot measure project-wide recall** without a way to discover FNs.

### 7.2. Illustrative Evaluation Table for Two Configurations

A synthetic benchmark contains **30 real vulnerabilities** and verified safe cases; two configs are evaluated on the **same set and counting rules**:

| Metric | Config A: fast rules | Config B: + data-flow |
| --- | ---: | ---: |
| TP | 18 | 24 |
| FP | 3 | 8 |
| FN | 12 | 6 |
| Precision | 85.7% | 75.0% |
| Recall | 60.0% | 80.0% |
| Scan duration on hypothetical runner | 35 seconds | 150 seconds |
| Peak memory on hypothetical runner | 0.6 GiB | 2.5 GiB |

Numbers are **illustrative only**, not official benchmarks of Semgrep, CodeQL, or any product. Config B catches 6 more TPs yet introduces 5 more FPs and uses more resources. The sound takeaway is neither “A is better than B” nor the reverse, rather **configurations must match CI budgets, risk profiles, and triage capacity**.

For pull requests, a team might run A for early feedback and schedule B for deep scans. For APIs handling sensitive data, B might be required pre-release. Either plan must explicitly track which classes/cases B catches that A misses.

### 7.3. Checking Rule Quality Before Expanding

A good rule goes through an iterative loop:

~~~mermaid
flowchart LR
    A["Vulnerability hypothesis and source/sink"] --> B["SAST rule/query"]
    B --> C["Positive + negative + framework tests"]
    C --> D["Measure TP, FP, FN, and runtime"]
    D --> E["Review results, refine rule/model"]
    E --> C
    D --> F["Controlled rollout into CI"]
    F --> G["Monitor FP, regressions, and coverage"]
    G --> E
~~~

When reviewing a specific alert, ask:

- Does this code path belong to the exact scanned build and scope?
- Is data genuinely untrusted, can it reach the sink, and are sanitizers/models applied accurately?
- Is verification grounded in real conditions or just the scanner's severity label?
- If false alert, which model/rule fix or **narrow suppression** applies, with rationale and review date?
- If true alert, does the fix eliminate the root cause and include tests preventing recurrence?

## 8. Common Misconceptions

| Wrong claim | Accurate understanding |
| --- | --- |
| “SAST scanned all files so it covers 100% of vulnerabilities.” | File coverage differs from vulnerability coverage; languages, rules, data flows, and business logic still matter. |
| “No findings means 100% recall.” | Recall requires knowing FNs; cannot be inferred from scanner output alone. |
| “Fewer alerts means better precision.” | Falling alerts may reflect narrower rules or more misses. Verify TP/FP and FN. |
| “Adding more rules always increases accuracy.” | May increase recall or scope yet add FPs and cost. |
| “Data-flow scans always catch real bugs.” | Results still depend on source/sink/sanitizer models and execution conditions. |
| “CodeQL/Semgrep always has one fixed complexity.” | Time/resources depend on workload, configuration, queries/rules, and build/extraction steps. |
| “DAST could not exploit it so SAST is wrong.” | Runtime tests may not have reached the code path; reconcile build, roles, and preconditions. |
| “A false positive is an accepted risk.” | FP is an incorrect alert per evidence; risk acceptance is a decision about a real risk. |
| “A successful scan run means CI provides enough protection.” | Must check coverage, extraction errors, exclusions, rulesets, and finding handling. |

## 9. Self-Check Exercises

### Exercise A — Compute Precision and Recall

A labeled test suite records 50 scanner alerts; after verification, 35 are true alerts and 15 are false alerts. Independent reviewers also found 15 real vulnerabilities that were not flagged.

**Prompt:** compute TP, FP, FN, precision, and recall.

**Solution hint:** TP = 35, FP = 15, FN = 15; precision = `35 / 50 = 70%`; recall = `35 / (35 + 15) = 70%`. Results apply only to the labeled test suite and stated evaluation units.

### Exercise B — File Percentage and Security Coverage

A repository has 200 files in planned scope; the tool analyzed 180 files. The 20 unscanned files belong to the payment module because build/extraction failed.

**Prompt:** what is file coverage? Can you write “SAST covers 90% of vulnerabilities”?

**Solution hint:** file coverage = `180 / 200 = 90%`. You cannot infer percentage of covered vulnerabilities; the payment module may carry high risk despite few files. Mark coverage incomplete, fix extraction, and assess compensating tests if needed.

### Exercise C — Runtime vs. Alert Count

Config X runs in 30 seconds and reports 10 findings. Config Y runs in 3 minutes and reports 25 findings. Findings are unverified and missed cases are unknown.

**Prompt:** is there enough evidence to say Y is “more accurate”?

**Hint:** not yet. Label and deduplicate, compute precision/recall on a ground-truth set, inspect rule kinds, coverage, TP/FP/FN, and triage cost. 25 findings is merely an output count.

### Exercise D — Choosing Scan Tiers for CI/CD

A team has continuous pull requests, each allowing at most 2 minutes for SAST; off-hours have powerful runners and long scan windows. The system has sensitive APIs and data paths spanning multiple helpers.

**Prompt:** propose a scan configuration and how to record limits.

**Hint:** run priority/high-confidence rules on PRs for fast feedback; run full/deep scans on schedules or pre-release on exact commits, adding interprocedural data-flow where suitable. Record runtime, module/rule coverage, timeouts, and exclusions; use DAST/manual checks to verify runtime risks and manage backlog findings.

### Exercise E — Triage SQL Injection Alerts

SAST flags a SQL call receiving user-supplied values. The developer says “it was checked by regex” and wants to suppress it. Another API uses a semantically proper prepared statement yet is also flagged.

**Prompt:** how does verification differ between the two cases?

**Hint:** for regex, check full contextual constraints, how the value enters SQL syntax, and call paths; never assume regex is a safe sanitizer by default. For prepared statements, verify the driver truly binds values separately from SQL syntax, then consider an evidence-backed FP and rule tuning/narrow suppression. Add positive and negative tests to prevent recurring FPs/FNs.

## 10. Checklist Before Trusting a SAST Result

- [ ] Report is tied to the exact repository, commit/build, and timestamp.
- [ ] Lists of languages, modules, files, and exclusions are recorded completely.
- [ ] Parse/build/extraction succeeded for all planned scope or coverage gaps are logged.
- [ ] Rule/query sets, versions, analysis level, and checked vulnerability classes are identified.
- [ ] Evidence exists for unmodeled data paths or frameworks if they have significant impact.
- [ ] Findings are deduplicated and verified as TP/FP/needs investigation; never treat severity as self-evident truth.
- [ ] Precision/recall are published only when ground truth and counting units are defined.
- [ ] Scan time, peak memory, timeouts, errors, triage cost, and quality shifts are tracked across rule changes.
- [ ] “No findings”, “scan failed”, “not run”, and “incomplete coverage” are reported distinctly.
- [ ] Full/deep scan schedule or compensating checks exist when PRs scan only changed code.
- [ ] Business/runtime flaws are supplemented with DAST or manual testing within authorized scope.
- [ ] Evidence, suppressions, and risk decisions have owners, rationales, and review dates.

## Key Takeaways

**Alert accuracy, analysis coverage, and computational cost are three distinct yet interacting dimensions.** Precision answers “among alerts, how many are right”; recall answers “among real vulnerabilities in the test set, how many were caught”. Coverage must consider code scope, languages, rules, data flows, and what the tool genuinely analyzed; it cannot be inferred from file counts alone. Cost includes parse/extract time, analysis, runner resources, and human verification effort. When using Semgrep, CodeQL, and ZAP in CI/CD, measure and publish **results, limits, and unchecked gaps**, and choose scan tiers by risk rather than optimizing a single metric in isolation.
