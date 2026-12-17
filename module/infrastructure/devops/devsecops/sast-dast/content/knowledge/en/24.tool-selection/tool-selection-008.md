# Comparing Accuracy and Scan Duration on Representative Data

## 1. The tool-selection problem: “fast” and “lots of findings” are not enough

When choosing security testing tools for CI/CD, two familiar questions arise: **which tool finds vulnerabilities more accurately** and **which tool scans faster**? Without a sound measurement design, answers easily mislead. A scanner emitting 300 alerts is not automatically better than one emitting 50: 300 may include many false positives, while 50 might miss critical bugs. Likewise, a tool scanning three files in 40 seconds cannot be compared directly against one scanning an entire application in 12 minutes. Moreover, **Semgrep, CodeQL, and OWASP ZAP do not observe the same class of artifacts**.

Within the **DEVSECOPS_SAST_DAST** module, distinguish:

- **SAST — source/static database analysis:** finds risky patterns or dataflows **before running the application**. Semgrep excels at rules/patterns and certain taint analyses depending on version, rules, and tier; CodeQL uses semantic/dataflow models and language/framework query packs.
- **DAST — testing the running application:** observes HTTP/browser responses and detects runtime behaviors/configurations inside a **specific deployed environment**. OWASP ZAP provides spidering, passive scanning, and active testing modes when authorized.
- **Authorization/business logic testing:** often requires custom API/browser tests using two accounts/tenants and before–after oracles; BOLA or payment-price tampering cannot be inferred reliably from default scans alone.

The objective is **fair comparison on representative data**, establishing evidence-backed true/false labels, measuring duration under reproducible conditions, and reaching a decision aligned with **risk, tech stack, CI budget, and triage cost**—never picking a scanner off marketing benchmarks.

**After this lesson, readers can:**

1. Curate an evaluation dataset representative of real codebases and runtimes, rather than trivial vulnerable snippets.
2. Define **ground truth**, finding units, TP/FP/FN/TN, precision, recall, F1, and measurement limits.
3. Distinguish **detection capability**, **coverage**, **evidence reproducibility**, and **human review time**.
4. Design timing benchmarks covering **full scans, incremental/PR scans, cold/warm starts, database creation, and DAST crawl/scans**.
5. Interpret illustrative Semgrep–CodeQL–ZAP metrics without mis-ranking across mismatched test sets.
6. Build a tool-selection matrix and calibration/monitoring workflow with proper CI/CD security gates.

## 2. “Accuracy” spans multiple facets, not one percentage

| Facet | Question | Example check |
|---|---|---|
| **Correctness of finding** | Does the alert describe a real policy violation? | Does the SQL query concatenate raw input or bind parameters? |
| **Precision** | Among evaluated alerts, how many are genuinely right? | 68 TP out of 82 mapped alerts |
| **Recall/sensitivity** | Among known real flaws in the dataset, how many did the scanner find? | Found 68 of 100 labeled flaws |
| **Localization** | Does the alert pinpoint the right file, function, source–sink, or endpoint? | CodeQL traces directly to the SQL sink needing a fix |
| **Severity/risk calibration** | Does the scanner's High label match the asset/context? | Missing CSP on a public page differs from cross-tenant data access |
| **Reproducibility** | Do identical inputs/rulesets/tools yield consistent outputs? | Fingerprints do not shift from cache or checkout quirks |
| **Coverage** | Which code/APIs/roles/routes were actually inspected? | Did ZAP hit only `/login` or authenticated APIs too? |
| **Actionability** | Does the fixer know what to change? | SQLi source, sink, call chain, binding rule |
| **Time to triage** | How long do reviewers take to verify alerts? | Broad pattern rules may scan cheaply yet cost heavily at review |

**Precision in classification differs from naive “accuracy.”** If an article claims “95% accuracy” without defining **evaluation units and negative sets**, it cannot guide SAST selection. In security scanning, clean code vastly outnumbers flawed code; `(TP + TN) / total` looks artificially high because TNs dominate. Therefore prioritize **precision, recall, F1, and per-class coverage**, while weighing the **risk of false negatives**.

### 2.1. “Verified alert” does not mean “exploited”

A SAST alert can be **correct by unsafe-pattern/source–sink definition** while runtime conditions block exploitation. A DAST finding can prove a missing header without proving account takeover. Always label **the exact layer**: configuration policy violation, reachable source–sink, confirmed runtime behavior, or business impact.

## 3. Before benchmarking: define the question and decision to make

Do not measure just to build a leaderboard. Every experiment must serve a specific decision.

| Team question | Relevant measurement | Implementation hint |
|---|---|---|
| “Which tool blocks new Java/Spring SQLi better?” | Java SQLi recall/precision and PR duration | Semgrep vs. CodeQL on the same labeled Java suite |
| “Should both SAST tools run on every PR?” | Incremental unique TP, FP burden, p95 CI time | Run in parallel on same source SHA; measure complementarity |
| “Is ZAP ready as a pre-release gate?” | Runtime coverage, reproducibility, duration, side effects | Isolated staging, auth fixtures, passive + approved tests |
| “Which tool should run nightly?” | Full-scan recall, total wall time, and cost | Scheduled main scan with resource caps |
| “Can we block High alerts from scanner confidence alone?” | Precision by severity, verifiability, triage SLA | Trial policy on labeled sample |
| “Does faster scanning sacrifice coverage?” | Findings/coverage vs. time budgets and timeouts | Fixed time budgets; compare actual reached routes/files |

**Sample hypothesis:** “On Java/Spring modules with input–SQL flows, CodeQL yields higher recall than Semgrep yet longer full-scan p95 latency; running Semgrep on PRs and CodeQL pre-merge/nightly can meet risk goals within acceptable CI delay.” This is a **hypothesis to verify**, not a universal truth.

## 4. Fairness: SAST and DAST do not share one denominator

SAST inspects **code or build models**; DAST tests **application behavior and runtime configs**. Never do:

```text
Semgrep: 85 alerts / 5 minutes
CodeQL: 60 alerts / 18 minutes
ZAP: 20 alerts / 3 minutes

=> “Semgrep is most accurate because it emitted the most alerts.”
```

Alert counts depend on rules, frameworks, scope, false positives, versions, scan depth, and authentication state. Evaluate properly via:

1. **SAST panel:** identical repository/commit, languages, and a **labeled source-code bug set**, running Semgrep and CodeQL under approved configurations.
2. **DAST panel:** identical application build, fixtures/roles, target scope, and **runtime-observable violations**, running ZAP in a defined mode, paired with API/browser tests when needed.
3. **Joint operational panel:** measure **combined** SAST, DAST, and reviewer output in the pipeline—never adding raw alert counts as if they measured the same “detected bugs.”

### 4.1. Report “not applicable” instead of 0 when a tool lacks that capability

For example, ZAP Baseline passive scanning **does not automatically test cross-tenant BOLA**. If BOLA tests are absent from authenticated API scripts, never score ZAP `0 TP` and call it weak at a task it **was not configured to perform**. Mark `NOT_APPLICABLE` in capability comparisons, or evaluate an **end-to-end pipeline** including dedicated API scenarios—provided units and costs are interpreted accurately.

## 5. Representative data: repository structure and application surface

A strong benchmark mirrors your team's real **languages, frameworks, configurations, deployment paths, input types, and complexity**, **without using real customer data**.

| Sample component | Purpose | Flaw/config classes to include |
|---|---|---|
| `orders-api` Java/Spring | REST CRUD and DB queries | JDBC/JPQL injection, BOLA, mass assignment |
| `billing-api` Java/Spring | Pricing, synthetic payments | Authorization, state transitions, secrets/config |
| `customer-ui` TypeScript/SPA | Browser routes, DOM, sessions | Unsafe DOM sinks, XSS/CORS/CSP, cookies |
| `gateway` | Reverse proxy and response policies | `Cache-Control`, redirects, headers, rate limits |
| `file-service` | Synthetic file upload/download | Path traversal, unsafe content handling |
| `report-worker` | Background jobs and reporting | Resource quotas, queue source–sinks |
| `test-fixtures` | Accounts `alice-blue`, `bob-blue`, `carol-red` | Cross-owner/cross-tenant negative controls |

**A benchmark of only “vulnerable code snippets” is unrepresentative.** Include:

- Code that is **safe yet looks dangerous**: `PreparedStatement`, context-appropriate output encoding, server-side ownership checks, allowlists.
- **Interprocedural** paths, wrappers, dependencies, reflection, and service boundaries.
- “Dead” or test-only code; differing feature-flag states.
- Generated/vendor code with explicit exclusion policies.
- Realistic usage patterns: login, pagination, downloads, AJAX/SPA, redirects, authenticated APIs.
- Pre-existing backlog flaws to test **triage, baselines, and diffs**.

### 5.1. Use synthetic data and authorized environments

Accounts, tokens, and order IDs must be **synthetic fixtures** with clear lifecycles/cleanup. Run DAST against **authorized isolated staging**, never production. When creating intentionally insecure training cases, restrict egress, DB privileges, CPU/memory, and request budgets, keeping endpoints isolated from the public Internet.

## 6. Bug-class matrix by detection capability

| Bug class | How Semgrep / CodeQL help | How ZAP / API/browser tests help | Decisive evidence |
|---|---|---|---|
| **SQL/JPQL injection** | Source–sink, query construction, parameter binding | Safe HTTP behavior on fixtures, responses/DB state | Query text and parameterization, runtime oracle |
| **XSS/DOM injection** | Taint into HTML/DOM sinks per model | Browser behavior, policies/headers, inert markers | Sink context, DOM, and browser guards |
| **BOLA/IDOR** | Spot lookups/guards needing review; custom rules help | Two accounts/tenants + positive/negative controls | Owner/tenant policy and zero marker leaks |
| **Mass assignment** | DTO/map-to-entity patterns, field mapping | Body overposting, before–after persisted state | Disallowed fields remain unchanged |
| **Hardcoded secrets** | Static patterns/secret analysis if rules support | Unsuited to “hunting” secrets from runtime | Credential lifecycle and source policy |
| **CORS/CSP/cookie headers** | Config and middleware review | Passive headers, controlled browser requests | Actual headers and threat model |
| **SSRF** | URL input → HTTP client, validation/egress guards | Test owned endpoints only in isolated network | Destination policy and network controls |
| **Availability** | Spot missing resource limits/complexity risks | Bounded runtime tests; never overload | Guards, quotas, timeouts, resource recovery |
| **Business workflows** | Rule/guard/state-machine review | Workflow negative integration/API controls | DB/events, approval rules, side effects |

No single tool understands all business rules natively. **Per-class coverage** is a primary selection criterion; never force tools to compete on tasks they were neither designed nor configured to test.

## 7. Defining labeled datasets (ground truth)

**Ground truth** is a curated list of test units classified **vulnerable/clean per concrete criterion**, backed by evidence and reviewers. A unit can be a **logical vulnerability at a source–sink/route/policy boundary**, not just a single line of code.

| Field | Example | Meaning |
|---|---|---|
| `case_id` | `SQL-013` | Stable benchmark ID |
| `module/language` | `orders-api/java` | Controls representativeness |
| `class` | SQL Injection | Stratifies results |
| `security_invariant` | Input must never alter SQL structure | Oracle for true/false |
| `label` | `POSITIVE`/`NEGATIVE` | True in-scope violation present |
| `preconditions` | User authenticated, route enabled | Reachability requirements |
| `evidence_refs` | Code review, integration test | Reviewer justification |
| `reviewers` | Two independent readers when needed | Reduces labeling bias |
| `source_sha` | Fixture commit | Ensures code freezes across trials |
| `expected_tool_eligibility` | Java SAST support, active/passive profile | Prevents unfair tool penalties |

Some cases may initially be **`UNKNOWN`/`CONTESTED`**. **Never flip `UNKNOWN` to `NEGATIVE`** to pad denominators, nor push unknowns into TP to raise recall. Adjudicate or report them separately.

### 7.1. Solid sources for labels

A **`POSITIVE`** case can be confirmed via:

1. Code review demonstrating an unguarded source–sink violating a clear invariant.
2. Unit/integration test on an intentionally flawed fixture with a precise oracle.
3. Staging DAST/API negative test when preconditions hold.
4. Domain-owner review of authorization or business logic flaws.

A **`NEGATIVE`** case must prove the relevant guards or output semantics **hold within sample scope**—**not merely that a scanner stayed silent**. Reviewers must never use alerts from the evaluated tool itself as sole proof of ground truth, which creates **circular validation**.

## 8. Avoiding dataset bias: positives, negatives, and hard negatives

A benchmark full of easy bugs inflates recall; one packed with safe code makes accuracy meaningless. Design tiers:

| Tier | Content | Purpose |
|---|---|---|
| **Straightforward positives** | Clear SQL string concat, raw DOM sinks | Verify tools catch basic patterns |
| **Complex positives** | Interprocedural source–sinks, dynamic queries, wrappers | Measure true analytical depth |
| **Straightforward negatives** | Bound parameters, `textContent`, owner guards | Verify rules avoid trivial FPs |
| **Hard negatives** | Function named `execute` not running commands, constant `innerHTML`, validated allowlists | Measure false-positive burden |
| **Framework-specific** | Spring Security, JPA, template engines, SPA routing | Measure stack compatibility |
| **Changed-exposure** | Legacy risky function newly exposed by a PR route | Evaluate diff/PR coverage |
| **Un-deployed / blocked paths** | Disabled feature flags or unauthenticated tests | Separate code risk from runtime behavior |

**Sample composition must mirror real systems.** If production is 80% Java/Spring and 20% TypeScript, an all-JavaScript benchmark distorts selection. Still, maintain a minimum floor for rare high-severity bug classes; natural occurrence rates alone may provide too few samples to measure SQLi or authz recall.

## 9. Stratified sampling instead of picking the top 100 alerts

Recommended sequence:

1. Build an **inventory** of languages, modules, routes, data sensitivity, roles, and bug classes.
2. Identify mandatory classes: SQLi, XSS, path traversal, SSRF, authorization, HTTP config, and secrets per scope.
3. **Stratify samples** by class, complexity, module, positive/negative, and hot paths.
4. Reserve a **holdout set** untouched during rule tuning to curb overfitting.
5. Document sampling criteria, random seeds (if used), inclusions/exclusions, and per-stratum counts.
6. Freeze the ground-truth revision per benchmark round; log versions and reasons for any label updates.

### 9.1. Illustrative stratified SAST distribution

| SAST test group | Positive cases | Negative cases | Notes |
|---|---:|---:|---|
| SQL/JPQL injection | 30 | 30 | JDBC, native queries, dynamic JPQL |
| XSS/server & client sinks | 25 | 30 | HTML contexts, DOM, sanitization |
| Path/file handling | 20 | 20 | Filenames, path boundaries, hard negatives |
| SSRF/URL handling | 15 | 20 | Allowlists, redirects, egress policies |
| Secrets/config anti-patterns | 10 | 20 | Synthetic fake secrets, config states |
| **Total** | **100** | **120** | **220 case IDs**, not 220 alerts |

These are **illustrative numbers**. Real tool evaluations must state which portions are **eligible/covered** by the active query packs; lacking rules for a class is a **capability gap** to report, never hidden by dropping that class from denominators to claim 100% accuracy.

## 10. “Representative” means neither real customer data nor random noise

A representative dataset preserves **diversity of security mechanisms** without copying customers/PII. Use:

- Synthetic orders holding `SYNTHETIC_ORDER_A`, `SYNTHETIC_ORDER_B`, and `SYNTHETIC_ORDER_C`.
- Accounts `alice-blue`, `bob-blue`, `carol-red` with explicit roles/tenants.
- Short-lived test tokens never saved raw in reports.
- Fake credentials with explicit markers, never real secrets.
- Harmless HTML display markers and query values treated strictly as data.
- Small seeded databases reset cleanly between DAST runs.

**Never attack production or harvest real records for benchmarking.** The goal is demonstrating policy compliance/violations inside a safe, bounded, reproducible sandbox.

## 11. Independent labeling workflow to prevent “scanner teaching the answer”

```mermaid
flowchart TD
    A["Stratified source/runtime sampling"] --> B["Assign case ID + invariant + fixture"]
    B --> C["Reviewer 1 labels independently"]
    B --> D["Reviewer 2 labels independently"]
    C --> E{"Both labels agree?"}
    D --> E
    E -- "No" --> F["Adjudication via code/runtime evidence"]
    E -- "Yes" --> G["Freeze ground-truth revision"]
    F --> G
    G --> H["Run Semgrep / CodeQL / ZAP across panels"]
    H --> I["Normalize, match alerts to case IDs"]
    I --> J["Compute TP/FP/FN and per-stratum coverage"]
    J --> K["Measure scan latency + triage cost"]
    K --> L["Selection decision + CI/CD rollout"]
```

Reviewers receive **cases and invariants** prior to viewing scanner outputs so tool labels do not bias them. Record disagreements as **`CONTESTED`** alongside guard/actor/route notes and final adjudication. Unresolved cases stay outside primary denominators **while reporting the unknown count**—never defaulting unknown to safe.

## 12. Measurement units: finding occurrence differs from logical vulnerability

A single bug can trigger repeated alerts:

```text
Actual logic:
  OrderRepository.searchByReference(...)
  → SQL text concatenating unparameterized input  (1 root cause)

Semgrep:
  alert A at line 42
  alert B at line 48

CodeQL:
  alert C, call path HTTP controller → repository → Statement
```

Counting raw alerts gives Semgrep “2 findings” and CodeQL “1 finding,” even though both caught **one logical problem**. Decide upfront:

- **Case-level detection:** did the tool recognize the logical vulnerability? Used for per-issue recall.
- **Occurrence-level precision:** is each individual alert right or wrong? Used for reviewer burden.
- **Localization quality:** did the tool pinpoint source, sink, and remedy?

Never mix denominators across these metrics. You may report **all three**, stating deduplication rules clearly.

### 12.1. Transparent alert-matching rules

Do not match solely by `ruleId + file:line`; refactoring shifts line numbers, and different rules can flag the same sink. Match using **case ID, rule/class, path/symbol, source–sink, method/route, and reviewer verification**. Unmapped alerts must still be reviewed: they may reveal **new false positives** or **real bugs outside the labeled suite**, never quietly discarded.

## 13. Confusion matrix in security benchmarking

| Ground-truth label / tool prediction | Tool reports finding | Tool stays silent |
|---|---|---|
| **Positive: violates invariant** | **TP** — true positive | **FN** — false negative |
| **Negative: safe per invariant** | **FP** — false positive | **TN** — true negative |

Example: does a raw SQL query actually feed untrusted input into SQL structure along the tested path? Reviewers decide from code flow and oracles; scanner outputs map to cases. An accurate matching alert → TP; a missed bug → FN.

### 13.1. Cases never forced into the four cells

- **`NOT_ASSESSED`:** scanner was not run for that language/query/scope, or DAST lacked roles/routes.
- **`BLOCKED`:** job crashed, timed out, CodeQL DB missed a module, ZAP login failed.
- **`INCONCLUSIVE`/`CONTESTED`:** ground truth unresolved or matching ambiguous.
- **`NOT_APPLICABLE`:** outside the detector's declared capability/scope.

Never convert these into **TN**. If folded into FN for an end-to-end pipeline measure, explicitly distinguish **coverage failures** from detection misses on executed rules.

## 14. Precision, recall, and F1 metrics

Across validly evaluated labeled cases:

\[
\mathrm{Precision}=\frac{TP}{TP+FP},\qquad
\mathrm{Recall}=\frac{TP}{TP+FN}
\]

\[
\mathrm{F1}=\frac{2\,\mathrm{Precision}\,\mathrm{Recall}}
{\mathrm{Precision}+\mathrm{Recall}}
=\frac{2TP}{2TP+FP+FN}.
\]

When a verified negative set exists:

\[
\mathrm{Specificity}=\frac{TN}{TN+FP},\qquad
\mathrm{False\ Positive\ Rate}=\frac{FP}{FP+TN}.
\]

**Denominator cautions:**

- If `TP + FP = 0` (no alerts emitted), **precision is undefined**—never set to 100%.
- If `TP + FN = 0` (no positive cases), **recall is undefined**.
- `F1` is meaningful only when comparing identical units and denominators.
- `TN` depends on a declared **negative opportunity universe**; in arbitrary source scans, “quiet lines” are not automatically TNs.
- Never report accuracy or FPR without a verified negative suite.

### 14.1. Weighted metrics require transparent weights

Micro-averaging pools TP/FP/FN across strata and is dominated by large strata. Macro-averaging averages per class, weighting rare classes equally. Weighted-averaging reflects chosen priorities. Never hide secret weights to crown a winner; report **per-class** scores first, then justify weights by risk and stack mix.

## 15. Illustrative SAST calculation across the same 100 positive cases

Suppose Semgrep and CodeQL run with matching security rules/query packs on the **exact same 220 adjudicated case IDs**. Results are **hypothetical**, not real benchmarks:

| SAST tool | TP | FP | FN | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|
| **Semgrep** | 68 | 14 | 32 | 82.9% | 68.0% | 74.7% |
| **CodeQL** | 78 | 10 | 22 | 88.6% | 78.0% | 83.0% |

Semgrep calculation:

\[
P_{\mathrm{Semgrep}}=\frac{68}{68+14}\approx82.9\%,\quad
R_{\mathrm{Semgrep}}=\frac{68}{68+32}=68\%,\quad
F1_{\mathrm{Semgrep}}=\frac{136}{136+14+32}\approx74.7\%.
\]

CodeQL calculation:

\[
P_{\mathrm{CodeQL}}=\frac{78}{78+10}\approx88.6\%,\quad
R_{\mathrm{CodeQL}}=\frac{78}{78+22}=78\%,\quad
F1_{\mathrm{CodeQL}}=\frac{156}{156+10+22}\approx83.0\%.
\]

**Never conclude “CodeQL is always better.”** The table applies strictly to this **hypothetical dataset, versions, rulesets, matching rules, and test conditions**. Semgrep can beat CodeQL on custom rules; CodeQL might miss a proprietary framework flow; time-to-fix can vary. Stratify results across SQLi/XSS/SSRF/etc. and check uncertainty before deciding.

### 15.1. A flawed conclusion

“CodeQL recall is 78% vs. 68%, so drop Semgrep.” **Fallacious** without knowing which bug classes the 10 extra TPs hit, whether Semgrep caught unique TPs, and whether CodeQL fits PR latency limits. **Combining** tools can add value if complementary, measured via union/overlap on logical findings alongside incremental FPs.

## 16. Do not share a denominator between DAST and SAST

A **separate runtime panel** holds 40 positive cases and 60 negative cases of **HTTP configuration violations observable by passive checks** on staging. Suppose ZAP runs with proper context and yields:

| Runtime panel | TP | FP | FN | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|
| **ZAP passive policy findings (illustrative)** | 28 | 7 | 12 | 80.0% | 70.0% | 74.7% |

\[
P=\frac{28}{28+7}=80\%,\quad
R=\frac{28}{28+12}=70\%,\quad
F1=\frac{56}{56+7+12}\approx74.7\%.
\]

**Never equate** ZAP's `F1=74.7%` with Semgrep's `74.7%` and declare them equal. They were scored on **two different problem sets**. Baseline passive checks catch missing header/cookie policies yet **do not prove SQLi, BOLA, XSS exploits, or business impacts**. To compare active DAST, design a **separate panel** with approved targets, traffic, and safe oracles.

## 17. Stratifying results by bug class, framework, and difficulty

Overall precision/recall can mask critical gaps:

| Stratum | Semgrep illustrative recall | CodeQL illustrative recall | Interpretation |
|---|---:|---:|---|
| Simple JDBC SQL concatenation | 90% | 90% | Both excel on clear local patterns |
| Interprocedural SQL/JPQL dataflow | 60% | 85% | Queries/models differ; verify build and sinks |
| SPA DOM XSS | 80% | 70% | Depends on JS/TS models, versions, and rules |
| SSRF URL wrappers | 55% | 75% | Depends on source–sink, redirects/guards |
| Hard negatives with sanitizers | More FPs on broad rules | Fewer FPs if modeled properly | Measure triage burden separately |

**These percentages are also hypothetical** and are not an arithmetic decomposition of Section 15. Real reports must supply **TP/FP/FN and `n` per stratum** so figures reconcile cleanly—never percentages alone.

### 17.1. Miss-analysis technique

For every FN, log:

- Tool lacked a rule/query for that bug class?
- Bug sat outside analyzed files/DB/build?
- Source or sink unmodeled?
- Guard misclassified as a sanitizer?
- Dataflow crossed unsupported service/queue boundaries?
- Alert fired yet matcher failed to link it?
- Scan timed out or emitted an invalid report?

**Never merge “unscanned” with “scanned and missed”** when planning improvements.

## 18. Measuring false positives and real triage cost

A tool with **90% precision** yet cryptic alert messages can burn more time than one with lower precision and crystal-clear source–sink traces. Measure:

| Metric | Unit | Notes |
|---|---|---|
| **FP per 1,000 LOC or per PR** | Reviewed alerts | Can skew with rulesets/complexity |
| **Median triage time** | Minutes/alert | From reviewer pickup to evidenced disposition |
| **p95 triage time** | Minutes/alert | Captures tough backlog tails |
| **Time to first actionable finding** | Minutes | Not just scan completion |
| **Reviewer agreement rate** | % or inter-rater metric | Separates clear vs. ambiguous alerts |
| **Duplicate occurrence rate** | % duplicate logical-issue alerts | Requires clear dedup rules |
| **Reopen rate** | % resolved issues returning | May stem from fingerprints/coverage/bad fixes |

### 18.1. Workload cost example

Suppose 60 PRs arrive weekly, each producing 3 alerts on average, taking 6 minutes each to review:

\[
60 \times 3 \times 6 = 1080\text{ minutes} = 18\text{ triage hours/week}.
\]

This is an **illustrative estimate** ignoring batching, duplicates, parallel reviews, or FN costs. Cutting useless alerts improves productivity even if full scans take a few minutes longer. Never assume reviewer time is free just because scans run automatically.

## 19. Measuring recall: actively hunt for missed bugs

Inspecting only emitted alerts and counting “right/wrong” measures **precision** on reviewed alerts, yet reveals **nothing about recall** because **missed bugs** remain invisible.

To measure recall:

1. Construct **independent** ground-truth positive cases pre-scan.
2. Include cases tools should cover, or record explicit capability gaps.
3. Run pinned scanners on the exact fixtures.
4. Check whether each positive case received a matched alert.
5. Classify **`FN`** when validly scanned yet missed; **`BLOCKED`/`NOT_ASSESSED`** when coverage failed.
6. Verify hard positive cases via human review and runtime tests where safe.

**Never claim “100% recall” when deriving gold labels from the tool's own alerts.** That omits every unseen bug and artificially inflates scores.

## 20. Decouple scanner confidence from true/false labels

Scanners may output `confidence` metadata. Yet in benchmarks:

- **True positive** means matching the defined oracle—not seeing `High confidence`.
- **False positive** means proven **not to meet the bug definition** inside test scope; inability to reproduce due to missing sessions is not automatically FP.
- **Risk impact** reflects data/account/business context, never inferred from rule names or confidence alone.
- A **policy violation** like missing `HttpOnly` on a session cookie can be confirmed reliably, yet **ATO** cannot be inferred solely from the missing flag.

Break out precision by **scanner severity/confidence** to check whether top-priority alerts truly stay clean. If `Critical` produces heavy FPs, tune rules and triage gates—never blindly downgrade all Criticals to Low.

## 21. Measuring duration: at least four latency types

Never record just `duration=120s` when two scanners have different pipeline shapes.

| Latency type | Definition | Decision supported |
|---|---|---|
| **Cold full-scan wall time** | Clean environment prep to finished report | Scheduled/nightly capacity |
| **Warm full-scan wall time** | Valid cache, identical source/ruleset | Efficiency on recurring runs |
| **Incremental/PR wall time** | Job duration on commit/merge-base | Developer feedback latency |
| **End-to-end security gate latency** | Checkout → scanner → normalization → triage/approval → decision | PR/release time budgets |
| **Time to first actionable alert** | Job start until first usable finding | Early feedback value |
| **CPU time/memory peak** | Resource draw rather than wall clock | Runner sizing and cost |
| **DAST target runtime** | Crawl/passive/active, session/preflight/cooldown | Impact on staging and release windows |

**Wall time** is what pipelines wait on; **CPU time** can exceed wall time under parallelism. Measure both when budgeting runners.

### 21.1. Never ignore CodeQL's heavy setup cost

A CodeQL run includes:

```text
checkout/restore dependencies
→ CodeQL database creation (build/extraction if needed)
→ database analyze (query packs)
→ SARIF export/import
→ triage/gate
```

Comparing `Semgrep end-to-end = 6 minutes` against `CodeQL analyze-only = 5 minutes` while database creation took 14 minutes uses **mismatched time boundaries**. Report **analyze-only** for internal tuning, yet use **total elapsed job time** (with cache state noted) for CI decisions.

## 22. Warm vs. cold cache: controlling confounding variables

| Factor | Impact | Control |
|---|---|---|
| Dependencies/cache | Faster builds/extraction when warm | Measure cold and warm separately |
| Filesystem cache | Faster reads on repeat runs | Define warm-ups and interleave runs |
| Network downloads | Slow query pack/rule fetches | Pin/cache versions; measure downloads separately |
| CPU contention | Shared runners skew p95 | Dedicated runners or log runner load |
| RAM/IO limits | Swapping or timeouts | Record runner specs and throttling |
| Tool parallelism | Cuts wall time, raises total CPU | Record thread counts/configs |
| Compiler mode | CodeQL DB requires exact build path | Keep build profiles/lockfiles identical |
| Repository changes | Changed trees alter timings/alerts | Freeze source SHA |
| Scanner config | Different rule packs change depth/time | Pin exact config digest |
| Staging performance | DAST latency tracks server load | Isolated environment, fixed dataset |

Cold scans must specify **what was purged/reset**. Never clear unauthorized caches or disrupt shared hosts just for benchmarks. Keep conditions fully reproducible.

## 23. Designing repeated, counterbalanced timing experiments

Sound protocol:

1. Record runner specs, tool versions, source SHA, rulesets, and datasets.
2. Run one **uncounted warm-up** when measuring warm mode.
3. Run multiple independent trials per tool (e.g., **20 runs** in a pilot), never just one run.
4. **Randomize/counterbalance order** of Semgrep and CodeQL to reduce cache/thermal/system-time bias.
5. Separate cold vs. warm and full vs. PR/diff; keep errors/timeouts/partials in reports rather than dropping them.
6. For DAST, **reset fixtures, auth sessions, rate limits, and target state** properly within run budgets.
7. Report `p50`, `p95`, min/max, variance, `n`, and incomplete run counts.
8. When differences are narrow, increase sample sizes or check confidence intervals before deciding.

### 23.1. Controlled timing experiment diagram

```mermaid
flowchart TD
    A["Freeze source SHA, ruleset, runner, and fixtures"] --> B["Select profile: cold full / warm full / PR / DAST"]
    B --> C["Counterbalance run order and initialize env"]
    C --> D["Repeat n times, capture wall/CPU/RAM"]
    D --> E{"Completed with valid coverage?"}
    E -- "No" --> F["Log FAILED/TIMEOUT/INCOMPLETE separately"]
    E -- "Yes" --> G["Store duration + report hash + findings"]
    G --> H["Aggregate p50/p95 and variance by profile"]
    F --> H
    H --> I["Pair with TP/FP/FN, triage cost, and CI critical path"]
    I --> J["Review margins, decision thresholds, and re-benchmark"]
```

This shows **latency cannot be accepted independently of scan health and coverage**. A timed-out run's duration must be reported as a failure or observation limit, never as proof of fast scanning.

### 23.2. Why not use the mean alone?

One full scan hit by a network cold start or noisy-neighbor CPU spikes drags the mean upward. **Median (p50)** reflects typical runs; **p95** reflects slower CI tail runs. At `n=20`, p95 is sensitive to a couple of outliers; publish **`n` and percentile method**, avoiding overconfident claims from tiny samples.

**Never drop slow or failed runs arbitrarily.** Report timeout/partial rates explicitly; a tool that “finishes fast” by crashing early is worse than one taking longer to complete validly.

## 24. Full scans, diff scans, and rule coverage require separate measurement

**Semgrep** supports full scans and, in certain CLI configs/versions, **diff-aware scans against a baseline commit**. **CodeQL** relies on database creation/extraction and pipeline cache reuse; never assume CodeQL PR scans share identical semantics with Semgrep diff-aware runs. Split measurements by mode:

| Mode | Meaningful comparison | Pitfall |
|---|---|---|
| **Cold full SAST** | Recall/precision over identical full source | DB creation vs. analyze-only |
| **Warm full SAST** | Throughput with valid cache | Cache hides cold-build costs |
| **PR/incremental SAST** | **New-finding detection** and turnaround | Misses old sink newly reachable via PR |
| **Rule migration** | Two rulesets on the same commit | Newly detected ≠ newly introduced |
| **DAST passive** | Runtime policy findings/route coverage/time | Does not test active/business flaws |
| **DAST active** | Only in authorized labs with safety setup | Mutates state/burns resources; never benchmark on prod |

A diff scan examining only modified lines runs fast yet misses an existing sink exposed by a new route. Tool selection must weigh how **PR gates** and **full scans** complement each other.

## 25. Semgrep run example capturing reports and provenance

```bash
# Illustrative on a verified clean checkout of a test repository.
# rules/security.yml is reviewed and version-pinned.
git rev-parse HEAD
semgrep scan --config rules/security.yml \
  --json --output semgrep-full.json .
```

If the chosen CLI version supports `--baseline-commit`:

```bash
# Requires Git history containing the actual merge base.
semgrep scan --config rules/security.yml \
  --baseline-commit <MERGE_BASE_SHA> \
  --json --output semgrep-pr.json .
```

Record **Semgrep version, config digest, include/exclude scope, source SHA, exit status, report hash, timestamp, and wall time**. Flags/formats/exit semantics vary by version and run mode; benchmark with the exact pinned CLI/ruleset rather than assuming syntax from another release.

### 25.1. Never use `|| true` to “collect metrics”

```bash
# Anti-pattern: destroys distinction between scanner error and findings.
semgrep scan --config rules/security.yml . || true
```

If a tool crashes yet scripts report success, timings look artificially fast because **the scan aborted early**. Capture the actual exit status **and validate report/scope**; evaluate security-finding rules separately.

## 26. CodeQL example: measure database creation and analysis separately

A Java codebase typically needs a CodeQL database built from the exact source/build. Example analyzing an **already validly created** database:

```bash
# Requires a CodeQL database matching source/build and a real query suite.
codeql database analyze ./codeql-db \
  ./queries/security.qls \
  --format=sarif-latest \
  --output=codeql-security.sarif
```

Record **at minimum**:

```text
source_sha
codeql_version, query_pack_revision, database_language
database_create_duration
analysis_duration
sarif_export_or_import_duration
total_wall_duration
database_build_status, module_coverage, report_sha256
peak_ram, cpu_time, cache_mode
```

Never mark a CodeQL full scan `PASS` if the database missed a module. For multi-language/monorepo builds, track databases and queries per language instead of declaring an entire repo covered from one SARIF file.

## 27. ZAP example: measuring scan duration and coverage together

A ZAP Baseline run can measure **link discovery and passive HTTP findings** in authorized staging:

```bash
# Use only on staging within scope permitting safe GET spidering.
docker run --rm \
  -v "$PWD:/zap/wrk/:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py \
  -t https://staging.example.test \
  -m 2 \
  -r zap-baseline.html \
  -J zap-baseline.json
```

**Do not misread `-m 2`:** it is a **spider duration cap in minutes in the baseline workflow**, not a guarantee the entire scan finishes in two minutes. Startup, crawl/passive queues, report export, and other steps add time. Tight caps reduce **coverage**; never compare precision/recall against longer runs without noting the gap.

### 27.1. Always log coverage alongside latency

| Data | Why needed |
|---|---|
| Target origin, ZAP version/add-ons | Exact tool and runtime |
| Required API/HTML routes | Coverage denominator |
| Methods, auth roles, tenants | Avoid mistaking `401` for authorization tests |
| Crawler/passive scan budget | Fair timing comparisons |
| Request counts, rate limits, timeouts | Protect staging and spot throttled runs |
| Running app digest/config | Avoid benchmarking stale builds |
| Scan result + `unvisited_routes` | Never treat 0 alerts on unreached routes as safe |
| DB/fixture resets and side-effect logs | Keep runs independent and reproducible |

ZAP Baseline does not replace **active DAST** or **API tests for BOLA/business logic**. Stateful dynamic tests require approval, synthetic data, request caps, and cleanup.

## 28. Illustrative benchmark timing table

After 20 repetitions on a fixed runner environment, a **hypothetical** table might look like:

| Tool/profile | p50 wall time | p95 wall time | Notes |
|---|---:|---:|---|
| Semgrep cold full scan | 7.4 min | 9.1 min | Includes setup and JSON export |
| CodeQL cold full scan | 22.8 min | 27.6 min | Includes DB creation and analysis |
| Semgrep PR diff scan | 2.0 min | 3.1 min | Against merge-base; not a full-scan replacement |
| CodeQL PR analysis workflow | 14.6 min | 18.2 min | Includes build/extraction in hypothetical pipeline |
| ZAP Baseline passive | 3.4 min | 4.8 min | Scoped staging; not directly comparable to SAST |

**All times here are synthetic figures for interpretation practice**, not real benchmarks of Semgrep, CodeQL, or ZAP. Real timings depend on repos, runners, queries/rulesets, networks, caches, frameworks, auth, and target setups.

### 28.1. Interpreting results accurately

- In this SAST example, CodeQL achieves higher `F1` yet longer cold full-scan p95.
- Semgrep PR scans turn around quickly, yet must be judged on **new-finding recall** over PRs—never applying full-scan recall to diff scans.
- Passive ZAP has a distinct goal and denominator: small p95 does not let it replace SAST.
- Factoring in triage time, CodeQL DB overhead, SARIF ingestion, and manual reviews can shift total operational costs.
- Never promote decisions to production from illustrative numbers; measure on **your own authorized source and targets**.

## 29. Pipeline duration: parallel time differs from summed tool time

Suppose two independent jobs:

```text
Checkout + dependencies:  3 min
Semgrep:                  7 min
CodeQL:                  20 min
Normalize/gate:           2 min

Sequential run: 3 + 7 + 20 + 2 = 32 min
Parallel SAST:  3 + max(7,20) + 2 = 25 min
```

**This is an idealized model** omitting queue wait times, runner concurrency limits, shared cache locks, and cross-job dependencies. If CodeQL requires a separate build, checkout/setup, or environment, measure the **actual CI critical path** instead of adding numbers naively.

### 29.1. Parallelism is not free

Parallel jobs raise **runner-minutes**, CPU/RAM draw, and peak concurrency. Optimize both **feedback latency** and **total cost** within budgets. Also verify reviewer capacity to triage alerts on time; a lightning-fast pipeline brings little value if the triage queue clogs.

## 30. Trading precision, recall, and latency along the Pareto frontier

A configuration lies on the **Pareto frontier** if no alternative is **strictly better on at least one objective without being worse on any other** (e.g., higher recall, lower FP burden, lower p95 latency). Practically, multiple sensible points exist:

- **Semgrep lean ruleset:** fast, low PR friction, may miss complex flows.
- **Semgrep extended ruleset + taint:** broader coverage, potentially higher cost; measure directly.
- **CodeQL security pack:** strong interprocedural traces for modeled frameworks; requires suitable DB/build and runners.
- **Semgrep + CodeQL:** raises unique TPs, yet may increase FPs and runtime; measure the union.
- **ZAP passive + custom API authorization tests:** complementary runtime evidence; does not replace SAST.

**No single configuration dominates every dimension.** Set risk-based minimums—such as recall on priority bug classes, PR p95 latency, manageable FP rates, and mandatory coverage.

### 30.1. Avoid unexplained composite scores

A formula like `score = 0.4 × F1 + 0.4 × speed + 0.2 × cost` requires unit normalization, justified weights, and safety thresholds. Otherwise it can favor a fast scanner that misses Critical flaws. **Hard gates on coverage or risk must never be traded away by total score.**

## 31. Measuring complementarity between two SAST tools

When running two tools, report:

| Logical set | Definition | Why useful |
|---|---|---|
| `TP_Semgrep_only` | Ground-truth positives caught solely by Semgrep | Unique value of Semgrep |
| `TP_CodeQL_only` | Positives caught solely by CodeQL | Unique value of CodeQL |
| `TP_both` | Positives found by both | Useful overlap for confidence |
| `FP_Semgrep_only` | False alarms from Semgrep only | Extra noise from adding Semgrep |
| `FP_CodeQL_only` | False alarms from CodeQL only | Extra noise from adding CodeQL |
| `FP_both` | Same safe case flagged by both | Deduplicatable during triage |

If `TP_Semgrep_only=12`, `TP_CodeQL_only=22`, and `TP_both=56`, union TP = `12 + 22 + 56 = 90` out of 100 positives. Both scanners complement each other even though standalone CodeQL TP is 78 and Semgrep TP is 68, **matching the arithmetic in Section 15**.

\[
\mathrm{Recall_{union}}=\frac{90}{100}=90\%.
\]

However, **union precision** depends on deduplicated total FPs plus unmapped out-of-suite alerts—never take max(two precisions) or average them. To decide whether running both pays off, measure **incremental recall**, **incremental FPs**, **p95 wall time**, and **time-to-triage**.

## 32. Python pseudocode computing precision/recall from case IDs

The snippet illustrates **case-level scoring** after alerts are mapped to **case IDs** by reviewers or trusted matchers. Never infer vulnerabilities automatically before verifying labels.

```python
def score_cases(cases, alerted_case_ids):
    """
    cases: {case_id: "POSITIVE" | "NEGATIVE"}
           Contains only labeled and validly scanned cases.
    alerted_case_ids: set of case IDs with >=1 in-scope matched alert.
    Unmatched alerts must be reviewed and reported separately.
    """
    valid_labels = {"POSITIVE", "NEGATIVE"}
    assert all(label in valid_labels for label in cases.values())
    assert alerted_case_ids <= set(cases)

    positives = {cid for cid, label in cases.items()
                 if label == "POSITIVE"}
    negatives = set(cases) - positives
    tp = len(positives & alerted_case_ids)
    fp = len(negatives & alerted_case_ids)
    fn = len(positives - alerted_case_ids)
    tn = len(negatives - alerted_case_ids)

    precision = tp / (tp + fp) if (tp + fp) else None
    recall = tp / (tp + fn) if (tp + fn) else None
    f1 = (2 * tp / (2 * tp + fp + fn)
          if (2 * tp + fp + fn) else None)
    return {
        "TP": tp, "FP": fp, "FN": fn, "TN": tn,
        "precision": precision, "recall": recall, "f1": f1,
    }
```

**Limits:** this function ignores alerts **outside or unmatched to** the case set and assumes multiple occurrences per case are collapsed. Real benchmarks must log **`unmapped_alerts`** for review, which can enlarge the denominator; otherwise precision is **artificially inflated**. Track `BLOCKED`/`NOT_ASSESSED`/`CONTESTED` separately rather than omitting them silently.

### 32.1. Sample input and arithmetic check

```python
# Small fixture verifying formulas, not real tool numbers.
cases = {
    "SQL-1": "POSITIVE",
    "SQL-2": "POSITIVE",
    "XSS-1": "POSITIVE",
    "SAFE-1": "NEGATIVE",
    "SAFE-2": "NEGATIVE",
}
reported = {"SQL-1", "SQL-2", "SAFE-1"}
result = score_cases(cases, reported)

# TP=2, FP=1, FN=1, TN=1
# precision=2/3, recall=2/3, F1=2/3.
```

Every production measurement pipeline should have **automated tests for matchers, denominators, and `UNASSESSED` reporting** before serving as selection evidence.

## 33. Checking result stability and statistical uncertainty

Metrics on small sets fluctuate widely. Catching 8/10 bugs does not guarantee true recall stays 80%. Ensure you:

- Report **positive `n` and negative `n`** per class, not percentages alone.
- For precision/recall, compute **confidence intervals** where valid; consider clustering by module/repository instead of treating occurrences as independent.
- When comparing two tools on the same cases, use **paired comparisons** (examining discordant cases) rather than treating samples as independent.
- For timings, inspect multiple runs for **median/p95, spread, and timeout rate**; bootstrapping can help given sufficient `n` and sampling assumptions.
- Run sensitivity checks across module weights, rulesets, cache modes, and bug classes.
- Hold out a test set and re-score post-tuning to avoid overfitting the dataset.

A 1–2 percentage-point gap across a few dozen cases is **rarely decisive** on its own; weigh integration fit, stack support, cost, and developer feedback too.

## 34. Sustainability over time: one-off benchmarks expire

When tools or applications evolve:

| Change | Impact on comparisons | Required action |
|---|---|---|
| Semgrep ruleset upgrade | New findings on old code, shifted FP profile | Re-benchmark, classify newly detected |
| CodeQL pack/model upgrade | Dataflow shifts, DB/analyze timing shifts | Re-run labeled fixtures, log pack revisions |
| Java/Spring refactor | Call paths/annotations change | Update case mappings, keep history |
| UI migrates to SPA | Passive spider misses routes | Add browser/API coverage |
| Auth/tenant model changes | BOLA and preflight assumptions shift | Update synthetic actors/oracles |
| Runner upgrade | CPU/RAM/cache timings shift | Establish new hardware/version baseline |
| Repo doubles in size | Full scan duration grows | Measure scaling and partition jobs |
| Security policy shifts | Blocking thresholds/risk tiers change | Shadow evaluation, audit decision deltas |

Last year's “best” tool on old fixtures may lag once the stack moves. Monitoring **drift** is an ongoing operational cost of tool selection.

## 35. Tool decision matrix for DevSecOps goals

A decision table needs more than a “score” column. Suggested structure:

| Criterion | Semgrep | CodeQL | OWASP ZAP |
|---|---|---|---|
| **Primary target** | Source patterns/taint per rules/config | Semantic/dataflow queries on DB | Runtime HTTP/browser behavior |
| **Best fit** | Fast rule reviews, custom patterns, PR SAST | Deep source–sink investigation, scheduled/pre-merge SAST | Staging passive scans, approved DAST |
| **Setup dependency** | Matching languages/rules/config | DB build/extraction and query packs | Deployed target, scope/auth, test accounts |
| **Quality evidence** | Rule ID, locations, taint trace if available | Code flows, locations, SARIF | HTTP findings, requests/responses, runtime context |
| **Latency concern** | Scan/ruleset size, filesystem | DB build/extraction/query compute | Spider coverage, server latency, auth flows |
| **False-positive concern** | Broad patterns, missing sanitizer context | Incomplete models, guard semantics | Header/context interpretation, business impact |
| **Key coverage gap** | Unmodeled paths/rules/unsupported languages | Missing DB modules, framework query limits | Unvisited/auth routes, passive-only limits |
| **CI/CD placement** | PR/full scan per measurements | PR/pre-merge/nightly per budget | Staging/release/periodic authorized |
| **Does not replace** | Runtime behavior | Runtime behavior | Static source coverage |

**This table is a selection framework**, not an absolute ranking. If your pipeline must verify BOLA, add **two-account/tenant API authorization tests** instead of expecting a scanner to infer ownership rules. For secret management, use dedicated rules/processes rather than DAST.

### 35.1. Enforcing transparent selection thresholds

An engineering board might require:

1. **Mandatory:** coverage of critical modules and languages; fail-open scanners disallowed.
2. **Mandatory:** minimum recall on priority bug classes on the approved dataset, noting statistical bounds.
3. **Operational:** p95 PR security feedback within budget, triageable by reviewers.
4. **Risk:** blocking new findings have a verification path, never blind scanner trust.
5. **Cost:** runner time, platform fees, licenses/maintenance, rule authoring, training, remediation.
6. **Evidence:** report formats, versioning, fingerprints, source/build binding, audit integration.

When multiple tools meet mandatory thresholds, weigh Pareto/cost trade-offs; **never let speed compensate for an unmitigated Critical coverage gap**.

## 36. Phased rollout selection scenario

Suppose a team runs a Java/Spring + TypeScript monorepo needing fast PR feedback:

**Phase 1 — fast and controlled:** run Semgrep with approved rulesets on PRs, store JSON/SARIF, verify source SHA/coverage, and triage new Highs. Auth, SQL/JPQL, and config edits require review and negative tests.

**Phase 2 — add static depth:** run CodeQL with accurate Java/TypeScript extraction pre-merge or nightly depending on measured CI p95, checking unique TP/FN value. Never let a failed CodeQL module build auto-PASS.

**Phase 3 — runtime verification:** deploy immutable artifacts to isolated staging, run ZAP Baseline on suitable passive surfaces plus role/tenant API/browser tests; enable active DAST only when approved and bounded.

**Phase 4 — calibrate:** use the class-stratified labeled benchmark to measure FPs and review latency and tune rulesets—never suppress just to hit time targets. Govern policy edits, exceptions, and release reports.

**Phase 5 — periodic re-evaluation:** when adding frameworks, upgrading scanners, altering auth models, changing runner hardware, or exposing new endpoints, re-benchmark; note where historical metrics cease to compare directly due to scope/version changes.

### 36.1. Explainable pipeline architecture

```mermaid
flowchart TD
    A["PR: exact source SHA + policy revision"] --> B["Semgrep PR scan + unit tests"]
    B --> C{"Coverage and report valid?"}
    C -- "No" --> X["BLOCKED, never auto-PASS"]
    C -- "Yes" --> D["PR risk/triage gate"]
    D --> E["CodeQL deeper scan per budget"]
    E --> F["Build immutable artifact digest"]
    F --> G["Deploy isolated staging + auth fixtures"]
    G --> H["ZAP passive / approved checks + API/browser tests"]
    H --> I{"Runtime identity, route, and role coverage met?"}
    I -- "No" --> Y["BLOCKED / NEEDS_REVIEW"]
    I -- "Yes" --> J["Release gate by risk + evidence"]
    K["Periodic full SAST benchmark + metrics"] --> L["Reviewed ruleset/selection tuning"]
    L --> A
```

Do not treat this diagram as runnable config: every stage requires proper runners, permissions, scripts, and output validations. Adjust profiles when tools or languages differ while preserving **detection goals and measurements**.

## 37. Minimum benchmark report for independent verification

An **educational** manifest/summary, not an official Semgrep/CodeQL/ZAP schema:

```yaml
benchmark_id: sast-dast-tools-2026-12
dataset:
  revision: labeled-cases-v3
  source_commit: "<FULL_SOURCE_SHA>"
  positive_cases_sast: 100
  negative_cases_sast: 120
  positive_cases_dast: 40
  negative_cases_dast: 60
  labeling_protocol_ref: "review-protocol-v2"
  unresolved_cases: 0
environment:
  runner_profile: "dedicated-linux-medium"
  cpu_and_memory_ref: "<RUNNER_SPEC_VERSION>"
  cache_profiles: [cold, warm]
  runs_per_profile: 20
  staging_target_digest: "sha256:<SYNTHETIC_STAGING_DIGEST>"
  staging_fixture_revision: "synthetic-actors-v4"
tools:
  semgrep:
    version: "<PINNED_SEMGREP_VERSION>"
    ruleset_digest: "<SEMGREP_RULESET_DIGEST>"
    report_ref: "reports/semgrep.json"
    report_sha256: "<SEMGREP_REPORT_HASH>"
  codeql:
    version: "<PINNED_CODEQL_VERSION>"
    query_pack_ref: "<CODEQL_PACK_REVISION>"
    report_ref: "reports/codeql.sarif"
    report_sha256: "<CODEQL_REPORT_HASH>"
  zap:
    version: "<PINNED_ZAP_VERSION>"
    scan_context: "<APPROVED_CONTEXT_REVISION>"
    mode: passive_baseline
    report_ref: "reports/zap.json"
    report_sha256: "<ZAP_REPORT_HASH>"
methodology:
  matching_revision: "logical-issue-matcher-v2"
  negative_case_policy: "explicit_adjudicated_cases"
  not_assessed_reported_separately: true
  time_profiles: [cold_full, warm_full, pr_incremental]
  measure: [TP, FP, FN, precision, recall, F1, p50_wall, p95_wall]
review:
  owner: appsec-evaluation-team
  approved_policy_ref: "tool-selection-policy-v4"
```

**Versions, counts, and paths here are design examples only.** In real organizations, link to **redacted** reports and raw observations with independent sources/labels, hashes, and proper access controls. Never keep only slide percentages with no way to recompute.

## 38. Case study: why “5 minutes vs. 20 minutes” is a flawed comparison

A team runs:

```text
Semgrep:
  runs on Java and TypeScript, 90% module scope
  observed runtime: 5 minutes
  75 alerts

CodeQL:
  runs Java, database contains only orders-api
  analysis-only: 20 minutes (DB create excluded)
  40 alerts

ZAP:
  runs baseline without login session
  crawls /login and public homepage
  observed runtime: 3 minutes
  0 alerts
```

### 38.1. Flaws in this trial

1. **Mismatched SAST scope:** CodeQL covered only `orders-api`, Semgrep covered more modules.
2. **Mismatched time boundaries:** CodeQL counted analysis only, omitting database creation.
3. **No ground truth:** 75 and 40 alerts reveal nothing about TP/FP/FN.
4. **No negative cases:** cannot measure false-positive burden adequately.
5. **DAST lacks auth:** ZAP missed protected routes; `0 alerts` proves nothing about safety.
6. **No repeated runs:** a single trial cannot estimate p95.
7. **Missing tool/ruleset/source identities:** unreproducible results.
8. **No impact breakdown:** unclear whether Critical bug classes were detected.

### 38.2. Redesigning the trial

- Lock source SHA and full module inventory; fix CodeQL DB coverage.
- Run a unified SAST panel with pinned tools/rulesets and independent labels.
- Separate cold/warm/full/PR timings and measure total wall time.
- Seed synthetic staging; verify ZAP/API sessions and route coverage.
- Compute per-class precision/recall/F1; log `NOT_ASSESSED`/`BLOCKED` separately.
- Add reviewer triage time and runner costs.
- Run enough repetitions and publish `n`, median/p95, unmatched alerts, and FN analysis.
- Select tools/pipelines by risk thresholds and latency, never raw alert counts.

## 39. Exercise: deciding between two benchmark profiles

Suppose a team needs a fast Java/Spring PR policy plus pre-release runtime checks. Two SAST profiles yield illustrative metrics:

| Profile | TP | FP | FN | p95 PR wall time | Reviewer cost (est.) |
|---|---:|---:|---:|---:|---|
| **A — Tuned Semgrep** | 68 | 14 | 32 | 3.1 min | 7 min/FP |
| **B — Configured CodeQL** | 78 | 10 | 22 | 18.2 min | 9 min/FP |
| **A+B same dataset** | 90 TP (union) | Unmeasured post-dedup | 10 | Depends on critical path | Unmeasured |

**Questions:**

1. Compute precision, recall, and F1 for A and B; verify against Section 15.
2. Why can union precision for A+B not be computed yet?
3. If the PR p95 budget is 10 minutes, should B be discarded? Consider pre-merge/nightly and risk thresholds.
4. If the 10 union FNs cluster in a high-danger bug class, does the decision change?
5. If A is fast because it skipped `billing-api`, does A pass the benchmark?
6. If reviewers spend excessive hours on FPs, how do you adjust?
7. ZAP reports 0 alerts yet failed to log in: right status and action?
8. Propose a three-tier pipeline with transparent evidence, owners, and release gates.

### 39.1. Solution guide

- **A:** precision `68/82≈82.9%`, recall `68%`, F1 `136/182≈74.7%`.
- **B:** precision `78/88≈88.6%`, recall `78%`, F1 `156/188≈83.0%`.
- **Union:** TP 90, FN 10; FP must come from **deduplicated logical false alarms**, never blindly summing two FP counts or averaging precisions.
- **Budget:** A fits fast PR feedback in this scenario, while B can run **pre-merge/nightly** or in parallel per critical path and policy. If B catches unique Criticals, enforce a pre-release checkpoint.
- **Coverage:** A fails if it skips mandatory `billing-api`; mark `BLOCKED`/`NOT_ASSESSED` and enforce equivalent checks per policy.
- **DAST:** ZAP missing protected APIs is **`INCOMPLETE`/`BLOCKED`**, never 0 alerts = PASS.

This is not real-world buying advice, solely **how to reason with metrics toward a decision**.

## 40. Gherkin: benchmark and CI/CD acceptance conditions

```gherkin
Feature: Select SAST/DAST using evidenced accuracy and scan duration

  Scenario: Do not substitute alert count for precision
    Given a benchmark with 100 reviewed positive cases and 120 negative cases
    And Semgrep emits 68 matched TPs and 14 matched FPs
    And 32 positive cases are missed by Semgrep
    When the evaluator computes quality metrics
    Then precision is approximately 82.9 percent
    And recall equals 68 percent
    And F1 is approximately 74.7 percent

  Scenario: Do not compute recall from scanner output without ground truth
    Given a scanner only exports a list of alerts
    And there are no labels for missed vulnerabilities
    When the system generates the benchmark table
    Then recall is marked UNKNOWN
    And recall is not reported as 100 percent

  Scenario: Scanner missing coverage must not be treated as safe
    Given the CodeQL database misses the mandatory billing-api module
    When the job exports SARIF with zero findings in that module
    Then the module status is NOT_ASSESSED or BLOCKED
    And the gate does not auto-PASS due to zero alerts

  Scenario: Cold and warm scans reported separately
    Given source SHA and ruleset remain unchanged
    And the benchmark includes cold and warm runs
    When the system aggregates timings
    Then p50 and p95 are computed separately per profile
    And run counts and timeouts are disclosed

  Scenario: ZAP failing login does not prove routes are safe
    Given DAST requires role CUSTOMER and synthetic markers
    And login preflight fails to verify the session
    When ZAP Baseline returns 0 alerts on authenticated APIs
    Then API coverage is INCOMPLETE
    And the release gate reports BLOCKED if that coverage is mandatory

  Scenario: Complementary SAST tools must measure union by logical issues
    Given Semgrep and CodeQL have overlapping TPs on the same labeled dataset
    When the evaluator computes union recall
    Then one logical vulnerability counts as at most one TP
    And false alerts are deduplicated under approved rules
    And unmatched alerts are not dropped from the report

  Scenario: Changing rulesets requires re-benchmarking
    Given tool version or security ruleset changes
    And the current run has additional findings on unchanged source
    When the system compares benchmark outputs
    Then findings are reviewed under NEWLY_DETECTED
    And the report records source, tool, ruleset, and scope versions
```

These Gherkin scenarios are **verification criteria**; running them requires step definitions, benchmark datasets/manifests, matchers, metric calculators, scanner wrappers, and CI assertions. Never assume writing Gherkin gives you a working benchmark.

## 41. Checklist before publishing a comparison table

- [ ] Defined the decision question: PR feedback, full scan, runtime gate, or cost optimization.
- [ ] Separated SAST and DAST; never compare F1 across incompatible datasets.
- [ ] Dataset mirrors target repo/stack/roles/tenants.
- [ ] All benchmark credentials/data are synthetic or explicitly authorized.
- [ ] Ground truth is **independent of scanner output**, with labeling protocol and reviewers.
- [ ] Separated `POSITIVE`, `NEGATIVE`, `CONTESTED`, `NOT_ASSESSED`, and `BLOCKED`.
- [ ] Included hard negatives and interprocedural/framework-specific cases, not just trivial demos.
- [ ] Reported case counts per class/module/complexity, not overall percentages alone.
- [ ] Kept a holdout set when tuning rules instead of evaluating solely on tuning fixtures.
- [ ] Matched alerts to logical cases cleanly rather than relying solely on `file:line`.
- [ ] Reported duplicates and unmatched alerts instead of silently dropping them to boost precision.
- [ ] Defined TP/FP/FN/TN on matching units; explicit precision/recall/F1 denominators.
- [ ] Never reported precision/recall when denominators equal 0 or ground truth is unknown.
- [ ] Reported per-class precision/recall and uncertainty for limited sample sizes.
- [ ] Reported capability gaps and coverage separately; never marked unsupported targets safe.
- [ ] Pinned/recorded tool versions, Semgrep configs, CodeQL query packs, ZAP add-ons/contexts.
- [ ] Verified source SHA, CodeQL DB build context, image digest, and staging config.
- [ ] Measured **cold full**, **warm full**, and **PR/incremental** as separate profiles.
- [ ] Included CodeQL DB creation/build in end-to-end comparisons rather than analysis time alone.
- [ ] Measured DAST auth preflight, route/method coverage, scan time, and fixture resets.
- [ ] Recorded `n`, warm-ups, randomized run order, median/p95, and timeout/partial counts.
- [ ] Controlled or documented shared-runner CPU/network/cache noise.
- [ ] Included review time, FP burden, runner cost, and time-to-first-actionable alert.
- [ ] When combining two tools, measured overlap, unique TPs, union FPs, and critical-path latency.
- [ ] Never used raw alert counts or arbitrary composite scores to hide Critical coverage gaps.
- [ ] Never masked scanner failures with `|| true` or treated empty outputs as 0 vulnerabilities.
- [ ] Ran ZAP only on approved targets with scope, rate/time budgets, and synthetic data.
- [ ] Never achieved “speed” by silently dropping required rules or scope.
- [ ] Checked for data drift and scheduled re-benchmarks on ruleset/framework/hardware changes.
- [ ] Selection decision records owner, versions, blocking criteria, monitoring, and audit trail.
- [ ] Never cited illustrative numbers in this lesson as real-world tool performance claims.

## 42. Summary

**Comparing accuracy and scan duration on representative data** requires fair experimental design before running tools. Establish **ground truth and negative cases**, define clear logical-finding units, compute **TP/FP/FN, precision, recall, and F1** alongside **coverage**, and analyze false negatives and triage costs. For duration, compare identical boundaries across **cold/warm/full/PR**, including CodeQL database creation and DAST runtime preflight, run repeated trials on reproducible runners/configs, and report **p50/p95 and incomplete rates**.

In **DEVSECOPS_SAST_DAST**, **Semgrep and CodeQL** complement each other across static patterns and dataflows, while **OWASP ZAP** adds dynamic runtime evidence on running apps. Never force them onto a shared denominator, never treat `0 alerts` without coverage as “safe,” and never pick a tool on speed alone. **The right toolset addresses target risks with solid evidence, transparent scope, acceptable runtime/operational cost, and CI/CD integration free of false greens.**
