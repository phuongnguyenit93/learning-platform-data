# Evaluating False Positives, False Negatives, and Blast Radius Before Rollout

## 1. Why Shouldn't a New SAST Rule Be Turned On Immediately?

A development team wants to block all SQL injection cases using Semgrep or CodeQL. They add a new rule to the pipeline and immediately configure every alert as a merge-blocking error. Result: hundreds of findings trigger in test code, parameterized SQL calls, and internal wrapper functions. Unrelated pull requests get blocked, reviewers face a flood of unverified alerts, while several genuinely risky data paths through custom helpers still slip past undetected.

The issue is not that "SAST isn't useful." The issue is that **a security rule is also an engineering product requiring testing, quality measurement, scope control, and responsible rollout**.

Within the **SAST Rules** chapter of the **DEVSECOPS_SAST_DAST** module, this lesson guides you through evaluating rules before broad adoption. The module focuses on distinguishing SAST (source code analysis) from DAST (running application testing), reading and verifying findings, handling false alerts, and integrating **Semgrep, CodeQL, and OWASP ZAP** into CI/CD. This lesson dives into answering three questions:

1. **Does the rule produce false positives?** Does a tool-emitted finding genuinely reflect the risky code pattern the rule claims to find?
2. **Does the rule miss real cases (false negatives)?** Are known unsafe patterns detected within the supported scope?
3. **If enabled, who and what code are affected?** How many repositories, files, modules, owners, historical alerts, CI minutes, and release decisions will shift?

The goal is not necessarily "zero false positives and zero false negatives"—rarely provable for arbitrary programs. The goal is **measuring known risks and limits**, establishing verification processes, and choosing a rollout mode proportional to the rule's value.

### After This Lesson, Learners Will Be Able To

- Distinguish **true positives (TP)**, **false positives (FP)**, **false negatives (FN)**, and **true negatives (TN)** under a defined detection policy.
- Design test sets containing vulnerable code, safe code, and tricky edge variants.
- Compute and interpret **precision**, **recall**, false-positive rates, and metric limits when test sets are unrepresentative.
- Read source–sink traces, verify sanitizers, and separate false alarms from insufficient-evidence cases.
- Measure blast radius across source code, multiple repositories, CI/CD, ownership, and triage workflows.
- Propose observation-mode pilots, baseline comparisons, phased rollouts, and post-adoption quality monitoring.

## 2. Defining "Correct" Starts with the Rule's Goal

Before measuring FP/FN, state accurately **the behavioral pattern the rule intends to detect**. For example:

> "Detect data paths from HTTP input into **dynamically constructed SQL statement** portions, lacking appropriate mechanisms separating data from query syntax."

This description is clearer than "find SQL injection" because it defines:

- **Source:** HTTP input controllable by clients, such as query/body/headers.
- **Sink:** dynamic SQL string portion passed to driver/ORM APIs.
- **Risky situation:** input interpolated into query syntax.
- **Safe conditions to check:** bound parameters for values, or finite allowlists for dynamic SQL identifiers.
- **Scope:** languages, frameworks, database libraries, and cross-function/cross-file analysis boundaries.

A rule finding **risk patterns** does not necessarily prove an application is exploitable in deployment. Conversely, an endpoint emitting zero findings can still be vulnerable if the rule lacks matching sources, sinks, or models.

### 2.1. Evaluation Units Must Stay Consistent

Evaluation can count by:

| Unit | Example | Key Caveat |
|---|---|---|
| **Code location** | One `execute()` call line | One location may have multiple incoming data paths. |
| **Source → sink path** | Request → helper → SQL string | Multiple traces to the same sink may share one root cause. |
| **Tool-emitted finding** | One alert with rule ID + location | Tools may merge, split, or shift locations across upgrades. |
| **Fixable issue** | One unsafe query builder used in three places | Useful for work tracking and sizing remediation impact. |
| **File/repository** | Module containing at least one finding | Easy for coverage tracking, does not measure per-finding precision directly. |

When calculating precision and recall, never silently switch from "alert count" to "vulnerability count" or "file count." Lock in one unit and **deduplication** rules before counting.

## 3. Confusion Matrix: False Positives, Missed Cases, and True Detections

Given a set of scenarios labeled right/wrong under policy:

| Reality \ Rule Output | Tool Alerts | Tool Does Not Alert |
|---|---|---|
| In-scope risky pattern exists | **TP — True Positive** | **FN — False Negative** |
| No in-scope risky pattern exists | **FP — False Positive** | **TN — True Negative** |

**TP:** The rule identifies an input path genuinely concatenated into a dynamic SQL query lacking context-appropriate protection.

**FP:** The rule alerts on safe code passing constant SQL with bound parameters, or a case proven not to match the detection policy.

**FN:** A known unsafe snippet flows through an internal wrapper, yet the rule fails to recognize the source/sink and stays silent.

**TN:** A tested safe case where the rule stays silent.

> **Key point:** Only with *ground truth* (independently reviewed reference labels) can you classify TP/FP/FN/TN. Never treat every unflagged line in a repository as a TN, or every unreviewed alert as a TP.

### 3.1. Unknown Results Must Not Be Forced into FP or TN

In real evaluations, include operational states:

- **Needs review:** insufficient evidence about query structure, input origin, or reachability.
- **Out of scope:** code outside the published evaluation policy; may still represent risk needing a separate rule.
- **Not scanned:** file unsupported by parser, ignored, hit limits, extractor failed, or outside scan scope.
- **Duplicate:** multiple alerts sharing one root cause; apply defined deduplication rules.

Do not fold these states into precision/recall denominators as if true/false conclusions existed. Report them separately under coverage and triage metrics.

## 4. Running Example: Detecting Dynamic SQL from HTTP

In the Python/Flask snippets below, assume SQLite is used; authentication and connection setup are omitted.

### 4.1. Case That Should Alert (Positive)

```python
from flask import request

def lookup_unsafe(db):
    name = request.args.get("name", "")
    sql = f"SELECT id FROM users WHERE name = '{name}'"
    return db.execute(sql).fetchall()
```

`name` arrives from the HTTP request and is interpolated into **SQL statement syntax**; this path poses SQL injection risk. An appropriate rule should detect the dependence between input and query string.

### 4.2. Case That Should Not Alert (Negative)

```python
def lookup_safe(db):
    name = request.args.get("name", "")
    return db.execute(
        "SELECT id FROM users WHERE name = ?",
        (name,),
    ).fetchall()
```

In SQLite's API, `?` is a value placeholder. Data is bound rather than becoming SQL syntax. A rule targeting only the **query statement argument** of `execute` will not confuse the bound `name` parameter with an unsafe SQL string.

### 4.3. Tricky Case: Transformed Yet Still Unsafe

```python
def normalize_name(raw):
    return raw.strip().lower()

def build_query(name):
    return "SELECT id FROM users WHERE name = '" + name + "'"

def lookup_via_helpers(db):
    raw = request.args.get("name", "")
    normalized = normalize_name(raw)
    return db.execute(build_query(normalized)).fetchall()
```

A rule looking only for `request.args.get(...)` and `execute(...)` on the same line can suffer an **FN**; interprocedural taint analysis helps, subject to engine, mode, version, and library support. `strip()`/`lower()` are not sanitizers for SQL injection.

### 4.4. Tricky Case: Valid Allowlist

```python
ALLOWED_COLUMNS = {"name": "display_name", "created": "created_at"}

def list_users(db):
    requested = request.args.get("sort", "created")
    column = ALLOWED_COLUMNS.get(requested, "created_at")
    return db.execute(
        f"SELECT id FROM users ORDER BY {column}"
    ).fetchall()
```

This snippet **selects only server-owned SQL identifier constants** from an allowlist, never passing raw input into column names. A naive rule flagging every SQL f-string emits an FP under the defined policy. Still, verify the allowlist truly contains only fixed constants with no alternate branches or unintended mutability.

**Lesson:** two syntactically similar snippets can differ fundamentally; tools and reviewers must evaluate **data paths and API context**, not just `f` prefixes or function names.

## 5. Building a Rule Test Corpus Before Deployment

A rule should be tested on both an **intentional golden corpus** and **representative code samples from real repositories**. Testing only a single simple positive can make a rule look perfect while missing most production variants.

### 5.1. Dimensions of Variation to Include in the Corpus

| Test Dimension | Positive Cases | Negative or Special-Class Cases |
|---|---|---|
| Data entry | `request.args`, JSON body, path parameters, internal wrappers | Server-generated values, constants |
| Expressions | String concat, f-strings, format, query-building helpers | Static SQL and bound parameters |
| Paths | Same-function source/sink, cross-function/file, fields/containers | Functions returning constants or true taint barriers |
| Driver/ORM | `execute()` with dynamic SQL, raw queries lacking params | ORM builders using proper parameterization |
| Program branches | Feasible branches with dynamic SQL paths | Branches proven infeasible under conditions |
| Sanitizers/validators | `strip()`, `lower()`, insufficient manual char stripping | Strict identifier allowlists or data-binding APIs |
| Generated, test, vendor code | Runtime-executed paths even outside `src` | Intentionally unsafe test fixtures never deployed; handle via separate policy |
| Parser capabilities | Aliases, renamed imports, decorators, framework versions | Unsupported/unparsed files flagged as coverage gaps |

You do not need an exponential explosion of combinations. Pick **boundary, common, and high-risk cases** matching your deployed codebases.

### 5.2. Independent Labeling and Evidence Recording

For each test case, record:

- ID, language/framework/library version, repository/path or snippet.
- Expected risk pattern under **the rule's stated goal**.
- Label `vulnerable`/`safe` or `needs_review` with rationale.
- Preconditions and assumptions: data provenance, sink properties, sanitizers, reachable branches.
- Reviewer and decision date; uncertainties or technical disagreements.
- Scan outcomes across rule/engine versions for regression comparison.

For hard cases, two independent reviewers—or one reviewer plus the system owner—should agree on the label. If debate centers on **rule definition**, update the spec before "tuning the rule to pass." Avoid labeling from the output of the very scanner under evaluation, which breaks independent validation.

### 5.3. Separating Development and Evaluation Sets

Tuning a rule until it scores 100% on the same 10 examples used while writing it risks **overfitting**. Maintain:

1. **Development set:** examples used while authoring rules, tuning sources/sinks, and barriers.
2. **Validation set:** independent variants used to pick the release candidate.
3. **Regression set:** historical bugs caught or missed, ensuring upgrades do not regress.
4. **Pilot sample:** real code in representative repositories to measure noise and operational impact.

With small corpora, treat numbers as directional signals, not universal proof that the rule hits identical rates on every project.

## 6. Measuring Precision, Recall, and Key Rates

### 6.1. Formulas

Assuming verified labels on a corpus with a consistent counting unit:

\[
\mathrm{Precision}=\frac{TP}{TP+FP}
\]

\[
\mathrm{Recall}=\frac{TP}{TP+FN}
\]

\[
\mathrm{False\ Positive\ Rate}=\frac{FP}{FP+TN}
\]

\[
\mathrm{False\ Negative\ Rate}=\frac{FN}{TP+FN}=1-\mathrm{Recall}
\]

**Precision** answers: *Among classifiable alerts, how many are right under policy?* It directly affects triage workload and developer trust.

**Recall** answers: *Among labeled in-scope risky cases, how many did the rule detect?* It reflects missed-bug risk, yet **reveals nothing about unknown flaws elsewhere in the product**.

**False positive rate (FPR)** uses **all tested true negatives** as its denominator, differing from `1 - precision`. Never confuse FPR with the share of alerts closed as false positives by reviewers.

### 6.2. Illustrative Calculation Example

Suppose an **independently labeled** test corpus of 100 cases distributes as:

| Evaluation Label | Count |
|---|---:|
| TP — True alert | 24 |
| FP — False alert | 8 |
| FN — Missed risky case | 6 |
| TN — Correctly silent on safe case | 62 |
| **Total** | **100** |

Then:

- **Precision:** `24 / (24 + 8) = 75%`.
- **Recall:** `24 / (24 + 6) = 80%`.
- **FPR:** `8 / (8 + 62) ≈ 11.4%`.
- **FNR:** `6 / (24 + 6) = 20%`.

These numbers are illustrative only. If a corpus **deliberately packs more vulnerable cases than occur in reality**, production precision can be far lower. Corpus recall can also look artificially high if the test set only contains syntax shapes the rule was tuned for.

### 6.3. When Are Ratios Undefined?

If no verified positive samples exist, recall cannot be evaluated because `TP + FN = 0`. If the rule emits zero alerts, precision `TP / (TP + FP)` has a zero denominator. Never report 100% or 0% in those two cases: record **undefined on the current sample set**.

In a large repository, most code is not labeled for every possible vulnerability. Hence you usually **cannot know total codebase FN/TN from SAST outputs alone**. Estimation requires sampling, audits, or ground-truth subsets, with generalization limits clearly stated.

### 6.4. Adding Operationally Meaningful Metrics

| Metric | How to Measure | Why It Helps |
|---|---|---|
| New alerts per PR | New deduplicated findings vs. baseline | Forecasts review load before enabling a merge gate. |
| Triage minutes per alert | Reviewer time checking finding and evidence | Measures real operational cost beyond alert counts. |
| Rate of findings with explainable paths | Findings with readable source/sink/path over total findings | Helps developers grasp root causes and verify quickly. |
| Suppressed/waived rate | Exceptions with owner and reason over total findings | Detects silently muted rules or growing exception debt. |
| File/language coverage | Files/modules analyzed against inventory | Spots blind spots when parsers/extractors fail. |
| Added CI duration | Runtime, CPU/RAM delta, and job failures vs. baseline | Ensures rules do not disrupt delivery workflows. |
| Post-fix recurrences | Regressions reappearing after remediation | Measures long-term quality retention. |

Up/down shifts in metrics must be interpreted alongside rule edits, scanned file sets, engine versions, and PR volume. More alerts do not automatically mean less secure code.

## 7. Why Can a Rule Emit False Positives?

### 7.1. Overbroad Source–Sink Model

A rule marking all arguments of `db.execute(...)` as dangerous treats **separately bound parameters** as SQL query text. A tighter rule distinguishes the query argument from parameter arguments.

### 7.2. Missing Recognition of Appropriate Sanitizers

A validator restricting column names to two server-defined constants can make `ORDER BY` safe. A rule unaware of the allowlist flags the f-string as carrying HTTP data. Still, **not every validator is safe**: `strip()`, stripping a few characters, or HTML escaping cannot replace parameterized SQL.

### 7.3. Static Paths Unreachable in Deployed Config

SAST explores paths **possible under its code model**. A legacy branch no longer wired into routers or disabled via feature flags can lower live exploitability in a given environment. Check whether that code can be enabled in other environments/releases before labeling FP.

### 7.4. Intentional Fixtures and Test Code

Test fixtures containing intentionally unsafe SQL for scanner validation may match **syntactically** without being production execution paths. Those belong **outside release-gate scope**, rather than being FPs of the rule's stated pattern. Separate test fixtures from production source instead of mislabeling them.

### 7.5. Inaccurate Metadata and Resource Classification

A rule assigning `ERROR` to every sensitive API call regardless of input or preconditions floods teams with high-priority alerts lacking viable exploit paths. The flaw may lie in **severity, applicability scope, or finding presentation**, rather than strictly pattern matching.

## 8. Why Do Rules Miss Vulnerabilities?

| Cause | Illustration | How to Assess / Improve |
|---|---|---|
| Missing source | Rule tracks `request.args` but misses wrapper `get_request_param()`. | Add positive cases and matching source models. |
| Missing sink | Checks only `sqlite3.execute`, omitting ORM/raw query APIs. | Inventory project APIs and selectively add sinks. |
| Broken propagation | Input passes through helpers, object fields, callbacks, or multiple files. | Check engine/query interprocedural support and add models. |
| Overbroad sanitizer | Rule treats `clean_input()` as safe when it only calls `strip()`. | Evaluate barriers per context; avoid unverified sanitizers. |
| Incomplete scan scope | Skips `packages/common`, generated code, workers, or scripts. | Cross-check source inventory and ignored/skipped logs. |
| Language/framework gap | Parser errors or query pack lacks library models. | Inspect coverage and update queries/models or complementary tests. |
| Overly simple syntax rule | SQL built across statements does not match single-line pattern. | Consider taint mode or dataflow queries. |
| Dynamic transforms/execution | Reflection, dynamic dispatch, DB write then read in another service. | Pair with code review, integration tests, and authorized DAST. |
| Overbroad suppression/ignore | Entire directories or rules disabled in CI. | Audit exceptions, log filters, and enforce expiration dates. |

**A missed flaw can stem from several causes at once.** Do not merely pile on syntax patterns while ignoring data sources and scan scope.

### 8.1. The Most Dangerous FN Is the Unmeasured FN

A corpus containing only `db.execute(f"...")` makes a tiny regex rule look stellar. Yet if real code uses `repository.run_sql(query)` fed by queue messages, the rule barely sees the real application.

To avoid this, inspect **real codebases** and ensure your corpus reflects:

- Frameworks/APIs used in critical services.
- Internal wrappers and where sources/sinks are defined.
- Cross-file/cross-function flows, generated code, and imported modules.
- Production modules, workers, migrations, and high-privilege scripts.
- Multi-line input transformations not obvious from a single statement.

## 9. Practicing with an Illustrative Semgrep Rule

To practice evaluation, write a simple taint rule for Python/Flask. The snippet below is an **experimental starting point**, not a fully proven production rule:

```yaml
rules:
  - id: demo.http-input-in-sql-query
    languages: [python]
    severity: WARNING
    mode: taint
    message: "HTTP input may flow into a dynamic SQL expression."
    pattern-sources:
      - pattern: request.args.get(...)
      - pattern: request.args[...]
    pattern-sinks:
      - patterns:
          - pattern: $DB.execute($QUERY, ...)
          - focus-metavariable: $QUERY
```

**Intentionally narrow scope:**

- Two sources only: `request.args.get(...)` and `request.args[...]`. Does not yet model JSON bodies, request forms, internal wrappers, or queue messages.
- Sink covers only calls named `execute` on `$QUERY`. Does not cover every ORM or database driver.
- `focus-metavariable: $QUERY` narrows onto the query expression, avoiding confusing bound parameters in other arguments with SQL text.
- No custom sanitizers or propagators defined; tracing depth depends on the Semgrep version executed.

If you create **a rule file in your practice project** named `rules/sql-taint.yml`, you can run:

```bash
# Example commands; this lesson does not create rules/sql-taint.yml.
semgrep scan --config rules/sql-taint.yml .

# Export JSON to preserve evidence and diff runs.
semgrep scan --config rules/sql-taint.yml \
  --json --output semgrep-rule-eval.json .
```

Depending on Semgrep CLI/rule syntax version, verify rule validity, patterns, and interprocedural tracing; never assume an illustrative snippet covers every driver. File names in the commands are **hypothetical names** for practice, not pre-created files in this lesson.

### 9.1. Pre-Run Expectation Matrix

| Case ID | Code / Condition | Ground Truth Label | Rule Expectation |
|---|---|---|---|
| S01 | HTTP input interpolated into SQL f-string. | Risky | Finding emitted. |
| S02 | HTTP input concatenated via helper then into SQL. | Risky | Finding emitted if flow model supports it. |
| S03 | Same input, constant SQL with parameter binding. | Safe for SQLi at this sink | No finding under stated policy. |
| S04 | Column name picked from constant allowlist. | Safe at evaluated sink | No finding, or add model to eliminate FP. |
| S05 | JSON body via wrapper into another raw SQL API. | Risky | Expected FN test since source/sink are undeclared. |
| S06 | Intentional SQLi fixture in `tests/fixtures`. | Unsafe pattern, possibly outside release scope | Run rule and classify separately; never mislabel FP. |

If S05 produces no finding, that is **evidence of the evaluated rule version's boundary**, not a reason to relabel ground truth as safe.

### 9.2. Controlled Rule Improvement Process

1. Run against **development corpus**; adjust sources, sinks, or barriers with justification.
2. Run against **validation corpus unseen during rule authoring**.
3. Record TP/FP/FN/TN along with `needs_review` and `not_scanned` cases.
4. Re-check **regression cases** after every edit, especially sanitizers and helpers.
5. Pilot on one or a few representative repositories, **non-blocking on PRs** at first.
6. Diff findings, runtime, and coverage against the prior rule version.

Never turn on mass suppressions to inflate precision. When models misclassify, fix the **rule root cause** or apply narrow, justified exclusions.

## 10. Evaluating with CodeQL

**CodeQL** runs queries over a source code database to detect patterns and data flows. For path queries, SARIF outputs include trace steps helping reviewers check source → sink. Before adopting new queries or customizations, evaluate them against **the exact same TP/FP/FN and execution-scope criteria** as Semgrep.

Example CodeQL CLI workflow on a prepared Python project:

```bash
# Build CodeQL database from the practice project's source root.
codeql database create codeql-db \
  --language=python --source-root=.

# Run the corresponding query pack and export SARIF.
codeql database analyze codeql-db codeql/python-queries \
  --format=sarif-latest --output=codeql-results.sarif
```

Pack names, query suites, build/extractor configs, and analysis APIs vary across versions. In polyglot repositories, evaluate each language and verify its database was actually built. New queries or custom extensions need dedicated tests rather than relying solely on previously observed alerts reappearing.

### 10.1. What to Inspect in CodeQL Results

| Checkpoint | Reason |
|---|---|
| Query ID, version, and rule metadata | Know exactly which query emitted each finding. |
| Source/sink/path if provided by query | Verify data can move under the model. |
| Propagation/barrier steps | Spot spurious flow steps or unrecognized sanitizers. |
| Database and extractor logs | Missing code in the database causes artificially low recall. |
| SARIF paths and locations | Deduplicate and route findings to the right owners. |
| Parse, build, or unsupported API errors | Record `not_scanned`/coverage gap; never count as TN. |
| Duration, memory, before/after finding counts | Assess CI cost and triage volume. |

An alert with a plausible trace **still requires verification** against runtime environment and sink usage. Conversely, lacking a detailed trace does not make a finding wrong; inspect query type and available evidence.

## 11. "Blast Radius" Has Two Meanings to Assess

### 11.1. Code Blast Radius if a Finding Is True

For a verified finding, ask:

- Is the sink reachable via a **public endpoint**, internal job, CLI, or cron?
- Who can control the source? Unauthenticated users, regular accounts, admins, or partner services?
- What data is exposed: public data, PII, credentials, financial transactions, or cloud resources?
- Does a shared helper affect **multiple services or tenants**?
- What existing layers (parameterization, authorization, WAF, gateway) apply, and on which paths?
- Is the flaw repeatable, impacting integrity/availability, or merely a code smell lacking exploit context?

This is **the blast radius of the potential vulnerability**. Rule severity is only one input, never a substitute for reachability and impact analysis.

### 11.2. Change Blast Radius When Enabling a Rule

A new rule affects even repositories containing zero vulnerabilities:

- **Code scope:** files, modules, languages/frameworks, and paths analyzed.
- **Finding volume:** new alerts, duplicates, pre-existing legacy alerts vs. PR-introduced alerts.
- **Developer impact:** teams notified, PRs potentially blocked, triage hours.
- **CI impact:** added build time, CPU/RAM demand, parser/extractor errors, runner capacity.
- **Policy impact:** severity shifts, gates, baselining mechanics, suppression workflows.
- **Change-management impact:** remediation docs, exception approvers, training, and AppSec support load.

This is **the blast radius of the rule itself**. Even a highly accurate rule turned on globally at `ERROR` and merge-blocking can cause major disruption if legacy code carries unstaffed backlog.

### 11.3. Prioritized Rollout Examples

| Situation | Finding Risk | Rule Rollout Impact | Suggested Rollout |
|---|---|---|---|
| One new dynamic SQL path on a public endpoint | High if verified true | One team, one PR | Triage fast; can block PR per approved policy. |
| Hundreds of findings in legacy code | Mixed, not yet bulk-verified | Many teams, large backlog | Run in observe mode, baseline legacy debt, remediate by risk and owner. |
| Rule flags parameterized SQL too | High FP | Falsely blocks most DB PRs | Fix model/rule before enabling gate. |
| Rule works well on Python, lacks Java support | Coverage gap | False sense of security on part of stack | State scope bounds; add dedicated Java rules/queries. |
| New taint rule noticeably slows scans | Quality inconclusive | Consumes runners and delays CI | Profile, tune scope, schedule cadence, or adjust engine. |

## 12. Assessing Pre-Deployment Impact via Pilot

### 12.1. Rule Card

Before enabling a rule, create a reviewable record:

| Field | What to Document |
|---|---|
| `rule_id` and description | Concrete security scenario, sources/sinks, and explicit exclusions. |
| `owner` | Maintainer of models, FP/FN resolution, and exception reviews. |
| `languages/frameworks` | Exact languages, versions, and APIs tested. |
| `tool_version`, `rule_version` | Tool version, rule/query pack, and evaluation timestamp. |
| `scope` | Repositories, directories, branches, and code types scanned. |
| `golden_corpus` | Positive/negative/hard cases, limits, and independent labels. |
| `quality_metrics` | Corpus precision/recall, inconclusive counts, skip rates. |
| `pilot_results` | New findings per repo/owner, triage time, CI latency. |
| `rollout_policy` | Observe → warn → gate; promotion criteria and rollback plan. |
| `suppressions` | Allowed conditions, owner, and review expiration date. |

### 12.2. Running in Observation Mode

Execute the rule in **non-blocking/monitoring mode** across a representative sample without disrupting existing pipelines. During the pilot:

1. Record **new finding counts** and locations, separating legacy findings from new changes.
2. Stratified-sample findings across services/teams/frameworks for review—don't cherry-pick easy alerts.
3. Verify FPs and missing models; gather FNs from real bugs, security reviews, and regression corpora.
4. Track CI duration, RAM/CPU, scanner errors, and skipped files.
5. Ask developers whether remediation hints are clear and drive **root-cause fixes** instead of quick suppressions.

A pilot on one Python service does not prove equivalent behavior on Java microservices or codebases using different ORMs. When expanding, re-evaluate per **system group sharing similar stack traits**.

### 12.3. Comparing Baseline vs. New Version

For fair comparisons:

- Hold the commit/source snapshot fixed when comparing two rule versions.
- Record tool version, flags, source roots, ignore patterns, permissions, and query packs.
- Use stable matching/dedup keys; line numbers can shift across code edits.
- Diff **newly added findings, resolved/disappeared findings, and changed traces**.
- Re-run the fixed corpus to catch recall drops caused by new sanitizers or scope filters.

Never declare "the new rule is better" just because alert counts dropped; fewer alerts can mean FPs were fixed **or** TPs were accidentally dropped by an overbroad filter.

## 13. Deciding When Merge-Blocking Alerts Are Ready

A sound progression:

```mermaid
flowchart TD
    A["Define rule goal + owner"] --> B["Build independently labeled corpus"]
    B --> C["Run rule and measure FP/FN/coverage"]
    C --> D{"Quality ready for pilot?"}
    D -- "No" --> E["Fix source/sink/barrier or scope"]
    E --> B
    D -- "Yes" --> F["Non-blocking pilot on representative repos"]
    F --> G{"CI/triage impact acceptable?"}
    G -- "No" --> H["Tune gate level, baseline, scope"]
    H --> F
    G -- "Yes" --> I["Enable controlled warning / gate"]
    I --> J["Monitor FP/FN and roll back if needed"]
```

### 13.1. Phase 1 — Informational

Outputs measure quality only, without affecting PR status. Track findings by team, evaluate hard cases, and verify critical directories are actually scanned.

### 13.2. Phase 2 — Warning with Assigned Owner

Surface alerts in code review with paths, rule details, source/sink explanations, and fix guidance. Encourage triaging new findings while adding tests to cut noise.

### 13.3. Phase 3 — Risk-Based Blocking

Block merges only for findings matching explicit policy—for example, **rules proven high-precision for specific flaw types**, material impact, and newly introduced in the PR. Manage pre-existing issues via **baselines and dedicated remediation plans**, never blanket suppressions.

No single precision/recall threshold fits every organization. A rule targeting rare, catastrophic bugs warrants different trade-offs from a coding-hygiene rule. Base decisions on **risk, triage capacity, and early-detection value**, not percentages alone.

### 13.4. Rule Rollback Differs from Application Patch Rollback

If a rule floods teams with noise or breaks CI, you must be able to revert to an approved rule/policy version. Rollback **reduces workflow disruption**, yet does not fix real bugs already flagged. Confirmed vulnerabilities still need tickets, owners, and remediation plans even if the gate is temporarily paused.

## 14. Managing Suppressions, Exceptions, and Triage Outcomes

A valid suppression should capture at minimum:

- **Specific finding or rule/path**; avoid repo-wide disables when only one site justifies an exception.
- **Technical rationale:** parameterized SQL, allowlist, unreachable sink, non-production fixture, or explicit risk acceptance.
- **Evidence:** code snippet, trace, runtime conditions, tests, or review link.
- **Responsible owner**, approval date, review date, or expiration trigger.
- **Regression check:** regression test if the rule previously FN'd or a flaw existed.

**False positives are not risk exceptions.** If code is proven safe under detection policy, fix the rule and log FP to improve quality. If code is genuinely risky yet temporarily accepted, log **risk acceptance** with separate controls—never tag it FP to tidy dashboards.

Similarly, "WAF blocked the DAST payload" is not proof a SAST rule false-positived: WAFs sit at runtime, whereas SAST evaluates whether code contains an unsafe path. Verify the code or data flow before closing a finding.

### 14.1. Sample Triage Decision Log

```yaml
# Illustrative internal governance schema only, not Semgrep/CodeQL config.
rule_evaluation:
  rule_id: demo.http-input-in-sql-query
  rule_version: "candidate-2"
  target: services/orders
  review_result: needs_model_update
  evidence:
    - "S03: parameterized query is safe, emits no alert"
    - "S05: risky JSON wrapper not yet caught"
  classification:
    false_positive_cases: 1
    false_negative_cases: 1
    unreviewed_cases: 2
  owner: appsec-team
  rollout_stage: observe
  action: "Expand source model and re-run regression corpus"
```

Numbers here illustrate logging structure and **do not correspond to the 100-case corpus in section 6**. They do not prove rule accuracy on their own and are not executable scanner syntax.

## 15. Integrating Rule Evaluation into CI/CD

Rule quality cannot be checked once at launch and forgotten. Upgrading Semgrep, CodeQL, query packs, frameworks, or codebases can shift FP/FN and runtimes.

```mermaid
flowchart LR
    A["Rule/query/model change"] --> B["Rule validation + corpus tests"]
    B --> C["Snapshot regression"]
    C --> D["Pilot on sample repositories"]
    D --> E["Review quality + blast radius"]
    E --> F["Approve version + rollout"]
    F --> G["Monitor feedback/FP/FN"]
    G -. "Update rule" .-> A
```

### 15.1. Two Complementary Pipelines

| Pipeline | Trigger | Goal |
|---|---|---|
| **Rule CI** | Changes to rule YAML, CodeQL queries/models, or tooling | Validate syntax, labeled test suites, regressions, and quality deltas. |
| **Application CI** | Application code changes | Run pinned rules against relevant code, record findings, and enforce policy. |

An unvalidated rule must never auto-promote to blocking gates across repositories upon commit. Use pinned version releases, pilot first, and roll forward group by group.

### 15.2. Clear Classification of Failure Conditions

- **RULE_INVALID:** invalid config, parse error, or query failed to execute.
- **COVERAGE_GAP:** source root, language, model, or database extraction omitted critical code.
- **QUALITY_REGRESSION:** rule loses previously caught TP test cases or emits FPs beyond policy.
- **POLICY_FINDING:** application code contains findings blocked by the approved gate.
- **TESTED_NO_FINDING:** scan completed within measured scope and found zero matching instances.

Never equate `RULE_INVALID` or `COVERAGE_GAP` with "clean code." A broken job leaving an empty artifact **is not a PASS scan**.

### 15.3. When to Pair with DAST?

If a SAST rule flags HTTP input → dynamic SQL, DAST via **OWASP ZAP** on an authorized staging environment can observe endpoints and verify runtime behavior. However:

- DAST may lack auth/sessions, hit rate limits, or be blocked by WAFs and fail to reproduce flaws.
- A `403` response does not prove code is fixed.
- DAST can also uncover risky behavior missed by SAST due to unmodeled sources/sinks or unscanned paths.

Thus, DAST provides **complementary evidence**, not the sole oracle for SAST FP/FN labeling. A sound FN record relies on a verified vulnerable code case matching the rule's goal.

## 16. Practice Exercise: Deciding Whether to Deploy a Rule

A team authors a rule detecting dynamic SQL queries in Python. An initial pilot yields hypothetical results:

| Metric | Result |
|---|---:|
| Representative repositories | 4 |
| New findings | 80 |
| Findings verified by reviewers | 40 |
| Among 40 reviewed findings: TP | 18 |
| Among 40 reviewed findings: FP | 14 |
| Among 40 reviewed findings: insufficient info | 8 |
| Risky cases in golden corpus | 25 |
| Golden corpus risky cases detected | 20 |
| Median CI time increase | 35 seconds |

### 16.1. Practice Questions

1. Can the team claim rule precision is `18/40 = 45%`? Why must the 8 insufficient-info cases be separated?
2. What is precision across the **32 concluded findings**? Can this rate be generalized to all 80 findings if the 40-finding sample was not representative?
3. What is recall on the golden corpus? What does it tell—and **not tell**—about unknown vulnerabilities in the repositories?
4. If the 18 TPs sit inside a shared module called by multiple services, what else should be assessed regarding **flaw blast radius**?
5. If enabled as an immediate merge blocker, which teams and workflows could be impacted?
6. Propose an observation, rule-fix, and rollout plan; when should you pause, roll back, or stay in warning mode?

### 16.2. Suggested Solution

- Across the **32 TP/FP-labeled findings**, measured precision is `18/(18+14) = 56.25%`. The eight `needs_review` findings must neither default to FP nor sit inside the classified denominator.
- Across the **25 labeled risky cases in the golden corpus**, recall is `20/25 = 80%`. The five FN cases should be categorized by cause: missing source, sink, propagation, or skipped scope.
- Precision on **all 80 findings** cannot be inferred reliably from a biased 40-finding sample. Review more findings or use stratified random sampling.
- A 35-second median CI delta is insufficient to declare acceptable performance: also check p95 latency, runner errors, repo/PR volume, and pipeline SLOs.
- Given unresolved noise, keep **non-blocking**, add the FP/FN cases to the regression set, fix models/coverage, and re-evaluate on an independent sample before gating.

### 16.3. Pre-Deployment Evaluation Sheet

| Criterion | Status to Record |
|---|---|
| Rule spec and safety/exclusion criteria documented? | Yes / No |
| Independent ground truth with positive/negative/variant cases? | Yes / No |
| Precision/recall calculated on properly labeled sets? | Yes / Undefined / No |
| Notable FNs listed with remediation plan? | Yes / No |
| File/language/repository coverage measured? | Yes / No |
| New findings, PR impact, and CI latency assessed? | Yes / No |
| Owner, suppression workflow, baseline, and rollback ready? | Yes / No |
| Piloted non-blocking on representative repositories? | Yes / No |
| Risk-based gate agreed upon by affected teams? | Yes / No |

## 17. Common Misconceptions

**"A rule with few alerts has few false positives."** False. The rule might simply be too narrow and miss many real risks; measure on labeled cases and check coverage.

**"No alert means true negative."** False. Conclude TN only for verified safe cases within rule scope actually analyzed by the scanner.

**"Every unfixed alert is a false positive."** False. Statuses include unreviewed, insufficient data, duplicate, or accepted risk.

**"100% precision on 5 examples justifies blocking merges company-wide."** False. Tiny unrepresentative samples fail to measure real codebase and workflow impact.

**"Suppressing lots of findings improves the rule."** False. Suppressions can hide both FPs and TPs; fix rule causes and keep exceptions narrow.

**"Changing `WARNING` to `ERROR` improves detection."** False. Severity only affects display and gate policy—it neither raises recall nor lowers false negatives.

**"DAST couldn't reproduce it, so SAST is wrong."** False. DAST faces auth, coverage, WAF, and runtime-state limits; evaluate the code path independently.

## 18. Summary

Before deploying a SAST rule, teams must **define precisely what the rule detects, test against independently labeled examples, and measure both false positives and missed cases**. Precision reflects trustworthiness of classified alerts; recall reflects ability to catch known risky cases in the sample set. Zero findings or missing ground truth **never proves rule quality**.

Next, assess both **finding blast radius on the application** and **rule blast radius across repositories, developers, CI/CD, and release workflows**. Run non-blocking pilots, document coverage, noise sources, owners, and rollback plans; enable risk-based gates only after quality and operational impact are verified.

With **Semgrep** and **CodeQL**, this discipline helps teams fix source–sink models accurately, resolve false positives with evidence, reduce model/scope false negatives, and sustain rule quality over time. **OWASP ZAP** adds runtime evidence in authorized environments without replacing source-based rule validation. Together, they form the foundation for trustworthy SAST/DAST integration in CI/CD.
