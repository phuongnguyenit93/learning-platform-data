# Making Tool-Selection Decisions Based on Testing Rather Than Alert Counts

A DevSecOps team runs **Semgrep** and receives 120 alerts, **CodeQL** receives 48 alerts, while **OWASP ZAP** receives just 11 alerts. Should they pick Semgrep because it found more issues? Or pick ZAP because it has less noise? **No.** The three tools do not observe the same target layer; 120 alerts can hold many false positives and duplicates, whereas a ZAP scan reporting 0 may have touched only the login page due to a lost session.

This lesson **“Making Tool-Selection Decisions Based on Testing Rather Than Alert Counts”** belongs to the **Tool Selection** chapter in the **DEVSECOPS_SAST_DAST** module. Per module goals, learners must distinguish **SAST** and **DAST**, choose fitting techniques for source code and running apps, read/verify findings, handle false positives, and integrate **Semgrep, CodeQL, and ZAP** into **CI/CD**.

This lesson centers on **designing reproducible, evidence-backed experiments using pre-agreed criteria**, rather than ranking tools by raw alert counts. Commands, URLs, datasets, and scores here are **training illustrations**, not product benchmarks. Test solely on **authorized** code and environments with synthetic accounts/fixtures and non-destructive requests.

> **Principle:** Choose tools by **target risk coverage, actual scope coverage, true/false rates on verified data, triage cost, operational burden, and workflow fit**. Alert counts are merely a signal requiring interpretation, never an independent quality metric.

## Learning objectives

After this lesson, you can:

1. Frame tool-selection questions around **risk coverage and use cases**.
2. Separate the roles of **Semgrep, CodeQL, and ZAP** from SCA, secret scanning, and manual testing.
3. Construct a **golden dataset** containing vulnerable/safe counterparts and ground truth.
4. Measure **TP, FP, FN, TN, precision, recall, and F1** on consistent units without ignoring scan failures.
5. Measure **unique confirmed root causes, duplicates, scope, triage time, and CI/CD cost**.
6. Run fair experiments capturing tool/config versions, commits, images, permissions, and scan policies.
7. Define **mandatory gates, decision matrices, and sensitivity analyses**.
8. Assess DAST safety, source privacy, licensing, retention, and maintenance.
9. Combine tools logically without blindly summing mismatched alert types.
10. Document decisions with evidence, owners, limits, and re-evaluation plans.

## 1. First, state the exact decision to be made

Instead of “which tool finds the most?”, frame a testable question:

> “For our Java/Spring backend and orders API, the team wants to catch critical flaws pre-merge and post-deploy. Which tool bundle delivers reliable evidence, runs within CI, avoids overloading triagers, and causes zero side effects on staging?”

Spell out:
- **Targets:** Java/Spring code, builds, API operations, gateways, runtime config.
- **Risk classes:** SQL injection, XSS, SSRF, BOLA/BFLA, sessions/cookies, configs.
- **Checkpoints:** pull request, nightly, release/staging.
- **Scope:** repositories, modules, endpoints, roles, tenants, feature flags.
- **Constraints:** source privacy, credentials, scan duration, CI resources, and budget.
- **Action:** choose one tool, supplement another, or layer multiple techniques.

### 1.1. Different questions require different experiments

| Decision | Appropriate evidence |
| --- | --- |
| Can Semgrep act as a PR gate? | Rule coverage, true findings, false positives, latency |
| Does CodeQL add incremental value? | Unique confirmed dataflow paths and build/extraction cost |
| Does ZAP catch useful runtime misconfigs? | Route/auth coverage, verified response findings, scan safety |
| Should both SAST tools run together? | Incremental TPs/root causes, extra noise, extra time |
| Are dedicated API authorization tests needed? | Role × operation × object × state tests |
| Can scanner severity alone block merges? | Severity reliability, analyst triage, and policy |

A strong answer may be **Semgrep on PRs**, **CodeQL full analysis**, **ZAP on staging**, plus **manual/automated API regressions**—there does not have to be one sole “winner.”

## 2. Distinguish SAST and DAST observation targets before comparing

**SAST** inspects source/bytecode/intermediate representations per engine capability to spot patterns and dataflows. It cannot independently know all runtime behavior, business rules, or proxy-injected HTTP headers.

**DAST** observes a running application via requests/responses, conditioned on discovered routes, auth, data state, and scan policy; it cannot see unread source or unreached endpoints.

| Dimension | Semgrep | CodeQL | ZAP |
| --- | --- | --- | --- |
| Type | SAST rules/dataflow per version/config | SAST database, queries, dataflow | DAST HTTP/web/API |
| Inputs | Source and rules | Source/build/extraction/query packs | Running target, routes, sessions |
| Evidence | File/line/rule/match or trace | Query/locations/codeflows | URLs, requests/responses, rules |
| Preconditions | Rules loaded, files/languages scanned | Database/modules and queries complete | Target reachable, auth and stages complete |
| Strengths | Patterns and custom policies | Deep source/dataflow where queries support | Headers, cookies, runtime behavior |
| Blind spots | Dynamic config, unsupported paths | Framework models, business logic | Unvisited routes, cross-user authz oracles |

This is an **explanatory framework**, not a guarantee that any version detects every flaw class. Verify versions, licenses, query packs, rule features, and limitations in live trials.

### 2.1. Avoid benchmarking tools on the wrong class of problem

- Do not penalize ZAP for failing to find hardcoded secrets inside unread source code.
- Semgrep cannot prove which `Set-Cookie` flags a production proxy emits.
- CodeQL cannot know order B2 belongs to tenant B if business policy is unmodeled.
- SCA/SBOM inventories dependency CVEs—not the primary role of baseline ZAP.
- BOLA or workflow double-spend bugs typically require **multi-user/state oracles** via API/manual tests.

When a test falls outside a technique's domain, mark **outside technique evaluation scope** rather than counting a false negative.

## 3. Why total alert count never measures detection capability

A raw alert may be:
- A true positive.
- A false positive.
- A duplicate of the same root cause.
- Accurate as a code pattern yet **not applicable** to the deployed artifact.
- Low-confidence, lacking sufficient evidence.
- Emitted during a partial scan.
- High-severity by rule default without reflecting real business impact.

### 3.1. Hypothetical data example

| Candidate | Raw alerts | Unique confirmed root causes | Raw FP alerts | Duplicates |
| --- | ---: | ---: | ---: | ---: |
| Config A | 94 | 8 | 24 | 62 |
| Config B | 23 | 10 | 5 | 8 |
| Config C | 14 | 6 | 2 | 6 |

Never compute `8/94` as “root-cause precision,” because **numerator and denominator use mismatched units**. Before calculating metrics, lock down **prediction units** and duplicate mapping.

### 3.2. When are alert counts still useful?

They help track:
- Triage volume.
- Noise shifts after rule updates.
- Raw/visible/suppressed totals.
- Sudden drops to 0 findings caused by broken rules/scopes.
- Rules/queries firing repeatedly on instances of the same bug.

Yet they must sit alongside **unique confirmed issues, dataset FP/FN, scan integrity, and coverage**.

## 4. Evaluation charter: lock criteria before inspecting outputs

An experiment charter should specify:

| Field | Content |
| --- | --- |
| Decision owner | AppSec + service/CI owners |
| Goal | SAST/DAST stack for Java/Spring and APIs |
| Candidates | Semgrep, CodeQL, ZAP, and combined workflows |
| Version/config | Scanners, rules/query packs, licenses, modes |
| Code and runtime | Source commit, target image digest, config revision |
| Scope | Source modules, APIs, roles, tenants, exclusions |
| Ground truth | Positive/negative cases, reviewers, oracles |
| Metrics | Coverage, TP/FP/FN, duration, triage, reliability, cost |
| Mandatory gates | No unauthorized scans, valid runs, security/privacy |
| Data protection | Synthetic records, secret redaction, retention |
| Acceptance | Pre-approved thresholds/weights |
| Reproducibility | Run IDs, seeds, logs, raw reports, versions |
| Stop conditions | Auth failure, side effects, timeouts, scope drift |

### 4.1. Falsifiable hypotheses

- **H1:** CodeQL catches additional unique confirmed source→sink issues over Semgrep on identical Java cases.
- **H2:** Semgrep with reviewed rules meets PR speed and evidence quality targets.
- **H3:** ZAP verifies runtime cookies/headers unproven by source scans.
- **H4:** Combining tools raises critical-scenario coverage at acceptable triage cost.
- **H5:** Rule tuning reduces FPs **without** dropping critical positive controls.

Never alter metrics or weights after viewing outcomes just to favor a familiar tool.

## 5. Golden dataset: ground truth outweighs raw sample volume

To measure true detection rates, you must first know which cases **genuinely contain flaws** and which are **genuinely safe under a defined oracle**. Never let the scanner define both the “answer key” and the “exam”; that biases results toward the evaluated tool.

A test dataset should include:

1. **Vulnerable positive controls:** e.g., flaws seeded in an isolated lab or previously verified real findings.
2. **Fixed counterparts:** root-cause fixes preserving valid functionality.
3. **Hard negatives:** risky-looking code protected by real sanitizers, authorization, or query parameterization.
4. **Hard positives:** paths crossing helpers, multiple modules, framework callbacks, or tricky runtime states.
5. **Diverse business states:** users, tenants, object ownership, transaction states.
6. **Not-applicable cases:** code present in repo yet omitted from target artifacts/runtimes.
7. **Out-of-scope cases:** real flaws outside the evaluated tool class or mode.
8. **Held-out cases:** untouched while tuning rules/queries during benchmarking.

### 5.1. Sample case manifest

```yaml
# Internal test spec, not directly executable config.
dataset:
  dataset_revision: "reviewed-fixtures-v1"
  system: "synthetic-orders-service"
  source_revision: "record-lab-commit"
  cases:
    - id: "SAST-SQL-001"
      weakness: "CWE-89"
      expected: "VULNERABLE"
      oracle: "Untrusted request data reaches string-built SQL"
      source_scope: "orders-service"
      reviewer: "independent-appsec-reviewer"
      allowed_verification: "source-review-and-unit-test"

    - id: "SAST-SQL-001-FIX"
      weakness: "CWE-89"
      expected: "SAFE_FOR_TESTED_PATH"
      oracle: "Bound parameter is used for SQL data value"
      source_scope: "orders-service"
      reviewer: "independent-appsec-reviewer"

    - id: "DAST-COOKIE-001"
      weakness: "CWE-1004"
      expected: "MISSING_HTTPONLY"
      target: "isolated-staging"
      operation: "POST /api/auth/login"
      oracle: "Session cookie lacks HttpOnly in actual Set-Cookie"
      allowed_verification: "passive-HTTP-header-check"

    - id: "AUTHZ-ORDER-001"
      weakness: "CWE-639"
      expected: "VULNERABLE"
      target: "isolated-staging"
      accounts: ["buyer-a-test", "buyer-b-test"]
      objects: ["order-a-test", "order-b-test"]
      oracle: "Buyer A must not read buyer B's order"
      allowed_verification: "non-destructive-two-account-test"
```

Never store real tokens, session cookies, or user data inside manifests. Account/object names are fixture identifiers only.

### 5.2. Ground truth must never come from scanner alerts

A SAST rule emitting `CWE-89` does not prove SQL injection. Reviewers inspect source→sink, parameterization, and reachability. A ZAP alert echoing input does not prove XSS if browsers render JSON safely; inspect how data is consumed.

When reviewers disagree:

- Mark **`INCONCLUSIVE`**, never forcing TP or FP.
- Bring in a second tool-independent reviewer.
- Document reasoning, source commit, route, and environment version.
- Version ground-truth label updates when new evidence surfaces.
- Re-run **all candidates** on the updated labels, never just one tool.

### 5.3. Breadth and representativeness beat 100% on 5 toy samples

A rule tailored to five lines in a fixture can hit 100% recall there while missing helpers, ORMs, dynamic dispatch, and other paths. Sample across:

| Dimension | Variants |
| --- | --- |
| Bug class | SQLi, XSS, SSRF, authorization, sessions, misconfigurations |
| Distribution | Single function, interprocedural, cross-module, gateway→service |
| Context | Source, config, runtime browser/API |
| Privilege | Anonymous, buyer, support, admin, tenant A/B |
| State | Draft, finalized, queued, canceled |
| Data format | Query, path, body, header, WebSocket/GraphQL where in scope |
| Control pairs | Unsafe, fixed, looks-unsafe-but-safe |
| Applicability | Deployed, feature-disabled, test-only, generated code |

Explicitly report **categories lacking cases**. Never extrapolate ratios from tiny samples across entire codebases.

## 6. Four TP, FP, FN, TN labels and non-evaluated states

For each **ground-truth-labeled test opportunity**, check whether the tool detected that weakness:

| Ground truth | Scanner predicts weakness | Scanner silent |
| --- | --- | --- |
| Vulnerable | **TP — True Positive** | **FN — False Negative** |
| Safe | **FP — False Positive** | **TN — True Negative** |

- **TP:** tool accurately reports a real weakness matching the case, with evidence.
- **FP:** tool flags a weakness where the oracle proves the case safe for that goal.
- **FN:** scanner analyzed the in-scope vulnerable case yet missed it.
- **TN:** a negative-control case validly evaluated with zero false findings.
- **`UNCOVERED`/`INVALID`/`INCONCLUSIVE`:** insufficient scope or evidence; never convert silently into TN.

Never call every unflagged line in production **TN**; TN requires **verified negative ground truth** for that unit.

### 6.1. Coverage gap example

If the CodeQL database entirely misses `orders-service`, never treat 20 cases inside it as “scanned, zero findings.” That is a **scan integrity/coverage failure**. Likewise, ZAP hitting only `302 /login` proves nothing about API authorization.

When measuring **detector capability inside valid coverage**, separate out uncovered cases. When measuring **end-to-end workflow effectiveness**, those skipped cases remain coverage misses—never silently erased from the denominator.

### 6.2. Alert counts do not equal prediction counts

If a scanner flags the same root cause on 12 lines, choose a clear convention:
- Map to one `case_id` and count one TP.
- Track 12 raw alerts to measure duplicate/triage load.
- Record 12 locations when distinct entrypoints matter for remediation.

Never count 12 TPs merely because a rule matched 12 lines.

## 7. Precision, recall, F1, and transparent denominators

Under consistent evaluation units:

\[
\text{Precision} = \frac{TP}{TP + FP}
\]

\[
\text{Recall} = \frac{TP}{TP + FN}
\]

\[
F_1 = \frac{2TP}{2TP + FP + FN}
\]

- **Precision:** among predictions raising findings, what fraction are verified true?
- **Recall:** among evaluated vulnerable cases, what fraction did the tool detect?
- **F1:** summary harmonic balance of precision and recall; does not reflect business impact.
- **Support:** counts of vulnerable, safe, and unresolved cases; must be disclosed.

If `TP + FP = 0`, precision is **undefined**; if `TP + FN = 0`, recall is **undefined**. Record **`N/A`** rather than defaulting to 0 or 100%.

### 7.1. Calculation example

Given 20 cases: 12 vulnerable, 8 safe. Tool A achieves:
- TP = 9.
- FN = 3.
- FP = 2.
- TN = 6.

Thus:
- Precision = `9/11` ≈ **81.8%**.
- Recall = `9/12` = **75.0%**.
- F1 = `18/(18+2+3)` ≈ **78.3%**.

These numbers reflect **this exact suite and configuration**, offering no guarantee of 75% recall on unknown bugs.

### 7.2. Why accuracy misleads decisions

Across 1,000 negative controls and 5 vulnerable cases, a silent tool emitting 0 alerts gets ~99.5% accuracy by guessing “safe” everywhere—while real recall is `0/5`. In security testing, **critical-class misses** must be highlighted separately.

### 7.3. Intervals and uncertainty

With only 6 vulnerable cases, `TP=6` yields 100% sample recall with huge uncertainty. In small pilots:
- Always report exact numerators/denominators.
- Add confidence intervals where statistically appropriate.
- Avoid false precision with excessive decimals.
- Run sensitivity checks when adding/removing hard cases.
- Never pick test cases after viewing results.

## 8. Coverage metrics: what was checked vs. missed?

A scanner detects flaws only where it **actually analyzes or reaches**. Measure coverage in **the right units**.

| Technique | Required coverage evidence | Example coverage gap |
| --- | --- | --- |
| Semgrep | Files/languages scanned, rules loaded, skips/errors | `.semgrepignore` drops entire auth module |
| CodeQL | Built/extracted modules, query packs, execution logs | DB omits `orders` due to wrong build command |
| ZAP | URLs/operations/methods, authenticated principals, scan stages | Every `/api/**` request redirects to login |
| Manual/API tests | Role × operation × object × state | Tested buyer A only, skipped buyer B |
| SCA | SBOM/dependency locks/runtime images | Scanned manifest only, missed embedded lib |

### 8.1. Two ratios never to mix

- **Coverage rate:** 80/100 planned operations validly checked.
- **Detection recall on in-scope cases:** 9/12 vulnerable cases caught.

Never apply recall across 80 operations to declare all 100 operations secure. Report end-to-end scenario coverage to surface the 20 missing operations.

### 8.2. Detecting fake “zero alerts”

Mark **`ANALYSIS_INCOMPLETE`**, never `CLEAN`, when:
- 0 source files or 0 rules loaded unexpectedly.
- CodeQL failed to extract a required module.
- ZAP auth session failed or target image mismatched.
- Tool timed out, cancelled, or wrote an incomplete report.
- JSON/SARIF parsing failed.
- New scan flags accidentally disabled required checks.
- Filters/baselines suppressed all raw findings.
- CI command errored while a wrapper emitted `[]`.

**Integrity quality gates** must precede **finding-threshold gates**.

## 9. Duplicates and grouping by root cause

A single flaw where `OrderQueryService` lacks a tenant filter may surface across:
- REST `GET /orders/{id}`.
- GraphQL `order(id:)`.
- An export job.
- One custom rule across two files.
- One CodeQL path across two callers.

When all stem from one root cause, benchmarks can measure:
- **Raw findings:** reflects reading load.
- **Unique confirmed root causes:** reflects independent weaknesses.
- **Affected entrypoints:** reflects exploitation/verification surface.
- **Missed entrypoints:** reflects blind spots.
- **Fix effort:** reflects remediation cost.

### 9.1. Fingerprinting must not rely solely on line numbers

Adding 20 comment lines above a sink shifts `file:line` without changing the bug. Use case IDs, rule families, sources/sinks/functions, assets/entrypoints, and reviewer mappings.

**Never lump all CWE-89s into one finding**, as two independent unsafe SQL paths require two separate fixes.

### 9.2. Alerts sharing root cause yet differing in impact

Suppose one root cause is invoked by both a user API and an admin export. One fix may resolve both, yet the admin route holds broader privileges and distinct impact. Keep the entrypoint/role matrix in reports instead of collapsing everything to “root cause = 1.”

## 10. Preventing bias during trials

Benchmarks skew when:
- One tool gets 3 weeks of custom tuning while another runs out-of-box.
- Rule authors peek at held-out cases beforehand.
- Only one scanner's alerts populate the suite without independent truth.
- Reviewers see tool brands and severities prior to verification.
- One SAST scans the full repo while another scans diffs only.
- ZAP runs authenticated once and unauthenticated next time.
- One tool gets longer timeouts or larger quotas.
- Only fastest runs are reported while crashes are dropped.
- Weights are tuned after seeing the winner.
- Runtimes omit setup/build/cleanup overhead.

### 10.1. Fair protocol

1. Freeze evaluation charter, risk priorities, and matching rules.
2. Publish candidate versions, configs, and tuning budgets.
3. Scan identical source commits; DAST hits images built from the exact commit.
4. Use matching runner/hardware conditions and document any differences.
5. Separate development fixtures from held-out cases.
6. Blind tool names during finding reviews where feasible.
7. Have a second reviewer adjudicate disagreements.
8. Disclose all incomplete/failed runs and unknowns.
9. Compare **within equivalent techniques**; for SAST+DAST, measure complementarity.
10. Never alter hypotheses or weights when outcomes surprise you.

### 10.2. Compare out-of-box vs. tuned in separate columns

| Mode | Purpose |
| --- | --- |
| **Out-of-box** | Measures onboarding speed and default detection under valid configs |
| **Tuned** | Measures quality after equal customization budgets |
| **Operational pilot** | Measures CI reliability, triage, and upkeep in live operations |

A tool requiring weeks of custom rules to shine must include that engineering cost; a noisy default tool might clean up well after tuning. Report both clearly.

## 11. Reading and verifying findings instead of trusting severity labels

A **true positive** needs evidence tied to an **actual weak path**, not just a rule ID. An alert can match syntax accurately yet fail applicability conditions.

### 11.1. Per-finding triage workflow

1. Verify run, commit/image, rule version, and scope.
2. Read the rule/query message and underlying detector assumptions.
3. Inspect source→sink or redacted HTTP request→response.
4. Check authentication, authorization, and configuration context.
5. Attempt non-destructive reproduction via a **small fixture** if safe.
6. Classify `CONFIRMED`, `FALSE_POSITIVE`, `NOT_APPLICABLE`, `DUPLICATE`, or `INCONCLUSIVE`.
7. Link finding to root-cause ID, affected operations, and reviewer.
8. Document appropriate remediation and retest oracle.
9. Escalate disagreements to a second reviewer.
10. Keep raw data intact when generating normalized reports.

### 11.2. What makes a finding actionable?

An optional **0–3** rubric:

| Score | Actionability |
| ---: | --- |
| 0 | Insufficient information to verify |
| 1 | Has location yet lacks context |
| 2 | Has code/request evidence, needs reviewer backfill |
| 3 | Clear root cause, safe repro path, remediation, and retest criteria |

Agree on the rubric upfront and review edge cases. **Actionability differs from severity and exploitability.** A Critical bug flagged with weak evidence still demands top-priority triage rather than arbitrary severity downgrades.

### 11.3. Why false alarms occur

- **Semgrep:** regex/AST matches a risky-looking string that never hits a sink, or sanitizers live in another wrapper.
- **CodeQL:** dataflow model misses a sanitizer or valid source context.
- **ZAP:** reflection in JSON flagged as XSS; non-sensitive cookies flagged like session cookies.
- **Applicability:** source file is unbuilt/undeployed; dependency sits in test scope only.
- **Duplicate:** multiple call sites for the same root cause.
- **State mismatch:** test ran unauthenticated or against missing fixture records.

**Never call a finding a false positive merely because “could not reproduce.”** Missing auth, feature flags, or data state may be why. Mark `INCONCLUSIVE` and clarify conditions.

## 12. Triage effort and useful detection yield

A free tool demanding 20 reviewer hours weekly can cost more than a licensed tool delivering crisp actionable findings. Conversely, a quiet tool missing a Critical path fails objectives.

### 12.1. Metrics to capture

| Metric | Formula or measurement | Notes |
| --- | --- | --- |
| Time-to-first-actionable | Scan start until verified finding is assignable | Includes setup/review |
| Reviewer minutes per raw alert | Total review min / raw alerts triaged | Measures backlog and duplicate drag |
| Reviewer hours per unique TP | Total review hrs / unique confirmed issues | Avoid comparing across different severity mixes |
| FP investigation time | Minutes spent on FP/NA | Log recurring causes |
| Duplicate triage ratio | Duplicates / mapped raw alerts | Needs consistent rule matching |
| Inconclusive share | Unresolved cases / reviewed cases | Never force into FP |
| Retest effort | Time to verify fixes and rerun | Depends on test harness |
| Developer feedback delay | PR commit to useful feedback | Not just scanner wall time |

Run across a representative pilot window without pressuring reviewers to close tickets fast without evidence.

### 12.2. Example: two configurations with equal coverage

| Hypothetical figures | Config A | Config B |
| --- | ---: | ---: |
| Unique confirmed vulnerabilities | 9 | 9 |
| Raw findings | 90 | 22 |
| FP alerts | 20 | 4 |
| Duplicate alerts | 61 | 9 |
| Reviewer hours | 18 | 7 |
| Critical misses | 1 | 1 |

With identical root-cause coverage and no loss of affected entrypoints, B saves triage time. Yet verify **B did not silently exclude modules or disable rules**.

## 13. Semgrep: targeted tests for a PR gate

For Semgrep, benchmarks should answer:
- Does it support project languages/frameworks and syntax in the target version/config?
- Which rules actually loaded?
- Does it catch seeded patterns/vulnerable fixture cases?
- Does it generate heavy FPs on generated code, tests, wrappers, or sanitizers?
- Can custom rules be written and unit-tested at reasonable effort?
- Does it return file/line/metadata/CWE enabling developer fixes?
- What are PR and full-repository scan durations?
- Does `.semgrepignore` or globbing accidentally drop critical source?

### 13.1. Reference command example

```bash
# Assumes approved rules and existing artifacts directory.
semgrep scan \
  --config security/semgrep-rules.yml \
  --json --output artifacts/semgrep-results.json .
```

**Not executed while authoring this lesson.** Rule files do not exist here; configure and verify flags per your Semgrep version. Never read `results.length` without first checking parser/config errors, rule inventories, and source scope.

### 13.2. Semgrep SQL-input fixture set

| Case | Description | Ground truth to prove |
| --- | --- | --- |
| S1 | Untrusted request param concatenated into SQL string | Unsafe source→sink |
| S2 | Query using bound parameters | Safe for this SQL value path |
| S3 | String concatenation for logs, never hits DB | Not SQLi as described |
| S4 | User picks sort field via allowlist | Verify exhaustive allowlist per policy |
| S5 | Query assembled across two helper methods | Unsafe if input reaches sink |
| S6 | ORM query using raw fragment from request | Needs specific taint/sink review |
| S7 | Code exists only in undeployed test fixtures | Separate source flaw from runtime applicability |
| S8 | Sanitized at controller only while service has other callers | Verify full call graph |

You can write heuristic rules to probe semantics, yet **never claim they catch all SQLi**. When editing rules, check positive/negative fixtures and any findings dropped by the edit.

### 13.3. Never equate Semgrep `ERROR` with CVSS Critical

Semgrep severity reflects rule/workflow metadata; **it uses a different scale** from ZAP risk and CodeQL security severity. Store **raw severity**, then apply an independent **risk policy** for prioritization.

## 14. CodeQL: testing from build/extraction through dataflow

CodeQL is more than “run one command and count SARIF results.” For Java/Spring Boot:
1. Identify source commit and modules requiring extraction.
2. Run the appropriate build command.
3. Produce a valid CodeQL database.
4. Check extraction coverage and missing modules.
5. Run the actual needed security query pack/suite.
6. Inspect query errors and scanner status.
7. Archive SARIF with tool/query revisions.
8. Map findings to case/root-cause IDs.
9. Review source→sink flows, sanitizers, and business context.
10. Measure CI build/analysis overhead.

### 14.1. Illustrative commands

```bash
# Reference for a Java/Kotlin project with a valid Maven Wrapper.
codeql database create ./codeql-eval-db \
  --language=java-kotlin \
  --source-root=. \
  --command="./mvnw -B -DskipTests compile"

codeql database analyze ./codeql-eval-db codeql/java-queries \
  --format=sarif-latest \
  --output=artifacts/codeql-eval.sarif
```

**Not executed during authoring.** Verify exact pack names, versions, flags, builds, and licenses/access in your environment. A generic query pack does not guarantee every target bug class runs; maintain a **required queries inventory**.

### 14.2. Interprocedural test case

For example:
- Controller reads `sortBy` from request.
- Mapper passes data via DTO.
- Helper builds SQL fragment.
- Repository injects fragment into query.

If a CodeQL query tracks that four-layer flow while a Semgrep pattern misses it, that is **incremental detection value**. Still verify:
- Is it a true positive?
- Are there intervening callers/sanitizers?
- Does the query affect live runtime paths?
- Is evidence clear enough for developers to fix?
- Are query cost and upkeep acceptable?

Solid conclusions demand **code, flows, and oracles**, not highlighted lines alone.

### 14.3. Build overhead is a meaningful metric

Compare:
- Warm/cold build duration.
- Database creation time.
- Extraction failures.
- Query evaluation time.
- SARIF upload/ingestion.
- Memory/disk usage.
- Re-analysis speed after PR edits.
- Cache correctness and missing-module detection.

If a tool adds depth yet runs too slowly for PRs, place it in nightly/release rather than discarding it outright.

## 15. ZAP: test runtime while guarding scope and safety

DAST requires a live environment. Before scoring ZAP:
- Confirm an **approved staging target** and host allowlist.
- Prepare valid role/tenant test accounts.
- Seed synthetic data, never customer records.
- Verify auth flows, CSRF/sessions, and logouts.
- Update OpenAPI/route inventories.
- Mock/stub email, payment, webhook, and queue integrations.
- Set request caps, concurrency, timeouts, scan policies, and stop conditions.
- Plan worker/browser/proxy/credential cleanup post-test.
- Capture proof of exact image digest and config revision.

### 15.1. Illustrative Baseline

```bash
# Use strictly on authorized staging with clear budgets and scope.
zap-baseline.py \
  -t https://staging.example.test \
  -J artifacts/zap-baseline.json
```

This illustrates **baseline/passive-oriented checks** in a valid environment; it **does not** prove APIs, SQLi, BOLA, or business logic were fully tested. Check policies, scan completion, and executed rules for your exact version.

### 15.2. Distinguish discovered, reached, and tested

- **Listed:** operation appears in OpenAPI.
- **Discovered:** spider/import knows the URL/operation.
- **Reached:** scanner sent a request to the right handler with a valid session.
- **Tested:** the intended check actually ran and was verified.
- **Verified issue:** finding has evidence and passed oracle triage.

Listed endpoints are not tested endpoints. An HTTP `302 /login` proves authenticated reachability **failed**.

### 15.3. BOLA requires its own oracle

For orders:
1. Buyer A reads A1 cleanly.
2. Buyer B reads B2 cleanly.
3. Buyer A requests B2 using A's valid session.
4. Response leaks no B2 data, returning 403/404 per contract.
5. For writes, confirm zero unauthorized side effects.
6. Log route, principal, object, image revision, and redacted evidence.

If automated ZAP lacks object-ownership oracles, **never fold manual/API test outcomes into ZAP's automated recall**. Report that as **combined workflow coverage**.

### 15.4. Never run destructive checks to boost scores

Never active-scan production out of scope, brute-force logins, send data-destroying payloads, or trigger real payments/bulk-deletes/emails. For high-risk cases:
- Use mocked integration tests.
- Run inside isolated environments.
- Cap requests/concurrency.
- Record **`NOT_TESTED_SAFETY_CONSTRAINT`** when unsafe to run.
- Propose approved manual checks instead.

## 16. Measuring CI/CD operability

A scanner working on a laptop that flakes in CI is unfit as a required gate.

| Metric | How to measure |
| --- | --- |
| Cold-start latency | Tool install, dep/rule downloads, builds, startup |
| Warm-run latency | Cached runs verifying exact revisions |
| p50/p95 duration | Multiple representative trials; state sample count |
| Resource peaks | Runner RAM/CPU/disk |
| Completion rate | Share of scans finishing within plan/scope |
| Scanner error rate | Build/query/auth/timeout/parser failures |
| Setup/maintenance hours | Team hours spent configuring and upgrading |
| Triage hours | Reviewer hours per unique confirmed issue |
| Report quality | SARIF/JSON, fingerprints, source/request evidence |
| Release compatibility | Fits branch, PR, nightly, and staging workflows |
| Operational safety | Rate limits, cleanup, credentials, zero side effects |
| Data governance | Source privacy, logs, retention, RBAC |

### 16.1. Measure end-to-end, not analyzer CPU alone

CodeQL adds build/extraction. ZAP adds staging deploys, fixture seeding, logins, discovery, scanning, and teardown. Semgrep adds rule setup and reporting. Publish:
- **Analyzer-only time** to understand engine speed.
- **Total workflow time** to plan CI budgets.
- **Manual prep/triage time** to gauge team cost.

### 16.2. Avoid over-precise stats on tiny samples

Three runs cannot yield a meaningful “p95 = 4.38 minutes.” Report raw durations/min/max and runner specs first; once samples suffice, report median, p95, and confidence intervals where valid. Always include **failed runs**, not just fastest successes.

## 17. Compute incremental benefit across tools, never sum raw alerts

Suppose 15 **SAST ground-truth vulnerable root causes**:
- Semgrep detects 9.
- CodeQL detects 10.
- Both detect 7.

Then:
- Semgrep-only: `9 − 7 = 2`.
- CodeQL-only: `10 − 7 = 3`.
- **Union:** `9 + 10 − 7 = 12/15`.
- **3** root causes remain missed by both.

The real question is not “9 + 10 = 19 findings,” but **which 3 extra root causes does CodeQL add, what is their impact, and what does operating it cost?**

### 17.1. Overlap matrix

| Case ID | Semgrep | CodeQL | Conclusion |
| --- | --- | --- | --- |
| SQL-001 | TP | TP | Overlap; compare evidence and triage |
| SQL-002 | FN | TP | Incremental CodeQL value |
| XSS-001 | TP | FN | Incremental Semgrep value |
| AUTH-001 | Heuristic alert, inconclusive | No alert | Needs authorization oracle |
| SQL-003-FIX | FP | TN | Semgrep noise on negative case |
| CONFIG-001 | Outside static scope | Outside static scope | Defer to runtime/config test |

Count `AUTH-001` as TP only when backed by real proof; never promote a “heuristic alert” to a confirmed vulnerability.

### 17.2. ZAP complements across layers without sharing SAST denominators

ZAP spots runtime cookie/header flaws absent from source scans. You can measure **unique verified workflow weaknesses** after cross-tool deduplication. Never combine SAST recall and DAST recall into one rate when **ground-truth populations differ**.

A sound dashboard separates:
- SAST cases: Semgrep, CodeQL, and union.
- Runtime cases: ZAP and targeted API tests.
- Business authorization cases: integration/manual oracles.
- Shared confirmed root causes: linked without double counting.
- Uncovered risk classes: surfaced explicitly.

## 18. Mandatory conditions (must-haves) precede scoring

A high-scoring tool **barred from touching source** or **unable to cover CI scope** is ineligible.

### 18.1. Example mandatory gates

| Gate | Requirement | If failed |
| --- | --- | --- |
| **Legal/scope** | Authorized to scan repos/hosts and data | Reject option or redesign |
| **Sensitive data** | Logs/artifacts never leak source/secrets/PII out of policy | Block until resolved |
| **Required languages** | Supports target Java/Kotlin/JS versions | Gap or complementary tool |
| **Scan integrity** | Reports errors, skipped files, and auth gaps honestly | Disqualified as required gate |
| **Critical scenarios** | Covers priority risk classes of the service | Add tests/tools or reject |
| **CI compatibility** | Outputs/exit semantics/reliability fit pipeline needs | Advisory/pilot only |
| **DAST safety** | Enforces request limits, synthetic data, stop/cleanup | No active scanning |
| **Governance** | Configs/rules/baselines protected and auditable | Disqualified as mandatory security gate |
| **Maintenance** | Assigned owners and rule/query update processes | Time-bound pilot only, no org-wide rollout |

An option can **satisfy a must-have via complementary tools**: e.g., SAST + API authorization regressions, rather than forcing one scanner to do everything.

### 18.2. “Failed mandatory” does not mean “bad tool”

CodeQL excels at deep full analysis yet may miss a 90-second PR budget. ZAP cannot safely probe payment/delete endpoints without sandboxes. Conclude **unsuited for this specific use case right now**, not “useless overall.”

## 19. Building an explainable decision matrix

Only after passing mandatory gates, score trade-offs on **0–5**. Weights must be **pre-approved** before measuring.

### 19.1. Illustrative weight set

| Criterion | Weight | How to measure |
| --- | ---: | --- |
| Verified risk coverage | 35% | TP/FN on priority classes, scope |
| Finding actionability & precision | 20% | Independent triage, FP/unknowns, remediation evidence |
| CI/operational fit | 15% | End-to-end latency, reliability, resources |
| Safety & data governance | 15% | Permissions, request budgets, artifact handling |
| Total cost of ownership | 15% | Licenses, runners, reviewers, maintenance |

Weights sum to **100%**. `0` means very poor, `5` means strong fit. Define an **objective rubric** per tier pre-benchmark (e.g., critical-scenario coverage `4/5`, never “feels good”).

### 19.2. Scoring formula

\[
S = \sum_{i=1}^{n} w_i s_i,\quad
\sum_i w_i = 1,\quad s_i \in [0,5].
\]

Compare two hypothetical **workflows** passing mandatory gates:

| Criterion | Weight | Workflow A | Workflow B |
| --- | ---: | ---: | ---: |
| Verified coverage | 0.35 | 3 | 5 |
| Precision/actionability | 0.20 | 4 | 4 |
| Operational fit | 0.15 | 5 | 3 |
| Safety/governance | 0.15 | 5 | 5 |
| TCO | 0.15 | 5 | 3 |
| **Total score** | **1.00** | **4.10** | **4.20** |

Check:
- A = `0.35×3 + 0.20×4 + 0.15×5 + 0.15×5 + 0.15×5` = **4.10**.
- B = `0.35×5 + 0.20×4 + 0.15×3 + 0.15×5 + 0.15×3` = **4.20**.

**This illustrates methodology**, not actual Semgrep/CodeQL/ZAP scores. B leads A by **just 0.10**, insufficient to claim universal superiority across priorities.

### 19.3. Still check missed high-impact cases

A workflow scoring 4.20 that misses unauthenticated admin access required by mandatory risk coverage **cannot use total score to pass**. Must-have controls gate before adding points.

## 20. Sensitivity analysis: do weight changes flip the winner?

Close scores demand **sensitivity** testing:

Holding scores constant, shift weights:
- Lower Verified coverage from 35% to **25%**.
- Raise Total cost from 15% to **25%**.
- Keep all other criteria fixed.

Then:
- A gains `0.10×(5−3) = +0.20`, reaching **4.30**.
- B drops `0.10×(5−3) = −0.20`, falling to **4.00**.

**The winner flips.** Conclusions depend on chosen weights; no tool is “strongest” independently of objectives.

### 20.1. Additional sensitivity checks

- Does dropping one High-impact case erase a tool's lead?
- Does changing deduplication/root-cause rules alter rankings?
- If unresolved FPs are treated conservatively as wrong, do ranks shift?
- If licenses or runner minutes rise 20%, how does TCO move?
- If rule/query packs add a new language, do scores shift?
- If staging auth flakes, how far does ZAP run reliability drop?
- If the team prioritizes PR speed over nightly depth, how does the workflow shift?

### 20.2. “No clear winner” is a valid outcome

When scores tie closely with low confidence, recommend:
- A longer pilot.
- More representative cases.
- Parallel advisory mode before blocking gates.
- Targeting High-impact bugs missed across tools.
- Tuning rule/query configs before buying extra tools.

Never force an artificial “A wins” just to fill a decision form.

## 21. Total cost of ownership (TCO) goes beyond license price

Scanner/workflow TCO spans:
1. Licenses/subscriptions and user/project caps.
2. CPU, RAM, disk, CI minutes.
3. Builds/extraction and dependency downloads.
4. Staging deploys/DBs/queues/test identities.
5. Network/hosting and egress costs.
6. Engineering time authoring/reviewing rules and query packs.
7. False-positive triage hours.
8. Retest/remediation support hours.
9. Reporting/SARIF integrations, dashboards, issue tracking.
10. Developer and reviewer training.
11. Upgrades/breaking changes/incident response.
12. Secret retention, compliance, auditing, and cleanup.

### 21.1. General formula

\[
TCO_{\text{period}} =
C_{\text{license}} + C_{\text{compute}} +
C_{\text{triage}} + C_{\text{maintenance}} +
C_{\text{integration}} + C_{\text{governance}}.
\]

Never present unsourced guesses in experimental reports as measured values. Mark unknown items **`unknown`/`range`/`assumption`**.

### 21.2. Cost comparisons must align scope

| Component | A | B |
| --- | --- | --- |
| License | Verified for exact usage tier | Verified for exact usage tier |
| CI run | Measured per representative PR | Measured per representative PR |
| Full scan | Measured per release | Measured per release |
| Triage | Reviewer hours per unique TP | Same rubric |
| Operations | Upgrades/build failures/cleanup | Same reporting window |
| Data risk | Data processing/location/retention | Evaluated under same policy |

A feature-rich tool the team lacks entitlement to run in real CI creates different costs/risks than a sales demo implies.

## 22. Access rights, privacy, and licensing are testable requirements

Scanners may:
- Analyze source strictly internally.
- Upload metadata/reports to external services.
- Require license tokens, network egress, or cloud integrations.
- Store code excerpts inside findings.
- Generate HARs holding bearer tokens/cookies during DAST.
- Collect logs/telemetry needing organizational policy review.

These behaviors **depend on version, deployment model, and actual config**; never generalize across an entire brand.

### 22.1. Mandatory questions

- Does source code leave approved environments?
- What exits the system: code snippets, paths, identifiers, HTTP bodies?
- Who can access dashboards/reports?
- Do data residency and retention comply with policy?
- Is an authorized self-hosted or local-only mode available?
- Does the scanner demand overly broad repo/cloud tokens?
- Are cookies, `Authorization` headers, PII, and credentials redacted?
- Do failure logs emit artifacts containing secrets?
- Do plugins/add-ons/query packs have trusted provenance and update workflows?
- Do license terms allow the intended use case and scale?

### 22.2. Never trade safety for higher detection scores

A DAST setup corrupting shared staging data or sending real emails **fails mandatory safety gates**, even if it catches more bugs. Build staging sandboxes, fake dependencies, and request budgets before expanding checks.

## 23. Reliability and operational safety

Strong detection still fails in practice when:
- Semgrep parser/config errors drop source files.
- CodeQL builds/extractions break on a monorepo module.
- ZAP sessions expire, hitting only login.
- CI runners hit OOM or out-of-disk errors.
- SARIF uploads attach to wrong runs/commits.
- Baselines/suppressions silently hide real findings.
- Tool upgrades shift severity schemas, causing adapters to parse empty results.

**Never count incomplete scanner runs as zero findings.** Track two states:
- `scan_integrity = COMPLETE/INCOMPLETE/ERROR`.
- `findings_state = VERIFIED/UNVERIFIED/PARTIAL`.

### 23.1. Cleanup is part of DAST operations

DAST tests can leave behind:
- Test users/tokens.
- App containers and proxies.
- DB fixtures.
- Queue jobs and cache entries.
- HAR/HTTP histories.
- Per-run cloud namespaces.

When scans fail, cancel, or time out, `finally`/`trap`/`always` hooks may not execute after hard runner crashes. For resources outliving the runner, enforce **leases/TTLs and an independent reconciler**, owner tags, least privilege, and cleanup checks. **Never run wildcard deletes** on shared infrastructure to “clean fast.”

### 23.2. Expanding scan scope must not break the app

When expanding ZAP scope:
- Review operation side effects first.
- Enforce request budgets and concurrency caps.
- Never brute-force endpoints or execute unauthorized active policies.
- Keep synthetic data and fake integrations.
- Monitor health metrics and enforce stop conditions.
- If a test cannot run safely, record a coverage gap or substitute integration tests.

## 24. Staged evaluation rollout

A sound sequence:

```mermaid
flowchart TD
    A["Evaluation charter + mandatory gates"] --> B["Ground truth and oracle review"]
    B --> C["Out-of-box pilot in lab"]
    C --> D["Tuned benchmark with equal budgets"]
    D --> E["Independent triage + coverage metrics"]
    E --> F["CI operational pilot / safe staging DAST"]
    F --> G["Weighted scoring + sensitivity"]
    G --> H{"Evidence sufficient to decide?"}
    H -- "No" --> I["Add cases / pilot / resolve unknowns"]
    I --> E
    H -- "Yes" --> J["Approve selection / combined workflow"]
    J --> K["Monitor and re-evaluate"]
```

### 24.1. Initial pilot phase

Use only:
- An approved repository snapshot.
- Representative positive/negative cases.
- A staging target running synthetic data.
- Pinned/recorded config versions.
- Named reviewers and bounded budgets.
- No broad production privileges.
- No pilot dashboards acting as real release gates.

### 24.2. Production-ready benchmark phase

Hold candidates to:
- Identical detection goals.
- Transparent tuning budgets.
- Stable case/root-cause mapping rules.
- Held-out cases.
- Repeated runs on representative PRs.
- Measured failures/latency/cost.
- Usability and remediation support reviews.
- Tests for invalid reports, wrong builds, and expired auth.
- Validation that severity mappings preserve raw evidence.

### 24.3. Decision phase

Report:
1. Passed/failed mandatory gates.
2. Verified risk coverage by category.
3. Raw alerts vs. unique root causes.
4. FP/FN, unknowns, and scope gaps.
5. Triage hours and end-to-end latency.
6. TCO/privacy/licensing.
7. Weighted scores and sensitivity.
8. **Conditional** recommended workflow.
9. Owners, rollout plan, and re-evaluation triggers.

## 25. Offline Python lab: measuring TP/FP/FN/TN on exact units

This lab invokes no scanners, networks, or filesystems; it models predictions already mapped to **ground-truth case IDs**, preventing precision errors from raw alert counts and preventing “0 findings” from broken scans from looking good.

### 25.1. Modeling a case and a scan run

```python
# training_tool_evaluation.py
from dataclasses import dataclass
from typing import Optional
import unittest


@dataclass(frozen=True)
class Case:
    case_id: str
    vulnerable: bool
    covered: bool
    predicted_vulnerable: Optional[bool]


@dataclass(frozen=True)
class Confusion:
    tp: int
    fp: int
    fn: int
    tn: int
    uncovered: int


def evaluate_cases(cases: list[Case]) -> Confusion:
    seen_ids: set[str] = set()
    tp = fp = fn = tn = uncovered = 0

    for case in cases:
        if case.case_id in seen_ids:
            raise ValueError("duplicate case ID")
        seen_ids.add(case.case_id)

        if not case.covered:
            uncovered += 1
            continue

        if case.predicted_vulnerable is None:
            raise ValueError("covered case has no prediction")

        if case.vulnerable and case.predicted_vulnerable:
            tp += 1
        elif not case.vulnerable and case.predicted_vulnerable:
            fp += 1
        elif case.vulnerable and not case.predicted_vulnerable:
            fn += 1
        else:
            tn += 1

    return Confusion(tp, fp, fn, tn, uncovered)


def precision(c: Confusion) -> Optional[float]:
    n = c.tp + c.fp
    return c.tp / n if n else None


def recall(c: Confusion) -> Optional[float]:
    n = c.tp + c.fn
    return c.tp / n if n else None


def f1(c: Confusion) -> Optional[float]:
    n = 2 * c.tp + c.fp + c.fn
    return 2 * c.tp / n if n else None


class ToolEvaluationTests(unittest.TestCase):
    def test_confusion_matrix(self):
        cases = [
            Case("p1", True, True, True),
            Case("p2", True, True, True),
            Case("p3", True, True, False),
            Case("n1", False, True, True),
            Case("n2", False, True, False),
        ]
        c = evaluate_cases(cases)
        self.assertEqual(c, Confusion(2, 1, 1, 1, 0))
        self.assertAlmostEqual(precision(c), 2 / 3)
        self.assertAlmostEqual(recall(c), 2 / 3)
        self.assertAlmostEqual(f1(c), 2 / 3)

    def test_uncovered_is_not_true_negative(self):
        cases = [
            Case("p1", True, False, None),
            Case("n1", False, True, False),
        ]
        c = evaluate_cases(cases)
        self.assertEqual(c, Confusion(0, 0, 0, 1, 1))

    def test_unknown_prediction_is_not_valid_coverage(self):
        with self.assertRaises(ValueError):
            evaluate_cases([Case("p1", True, True, None)])

    def test_duplicate_case_id_is_rejected(self):
        with self.assertRaises(ValueError):
            evaluate_cases([
                Case("p1", True, True, True),
                Case("p1", True, True, True),
            ])

    def test_zero_predictions_not_perfect_precision(self):
        c = evaluate_cases([
            Case("n1", False, True, False),
            Case("n2", False, True, False),
        ])
        self.assertIsNone(precision(c))
        self.assertIsNone(recall(c))
        self.assertIsNone(f1(c))

    def test_all_positive_misses_have_zero_recall(self):
        c = evaluate_cases([
            Case("p1", True, True, False),
            Case("p2", True, True, False),
        ])
        self.assertEqual(recall(c), 0.0)

    def test_all_positive_found_has_recall_one(self):
        c = evaluate_cases([
            Case("p1", True, True, True),
            Case("p2", True, True, True),
        ])
        self.assertEqual(recall(c), 1.0)

    def test_fp_is_not_duplicated_tp(self):
        c = evaluate_cases([
            Case("p1", True, True, True),
            Case("n1", False, True, True),
        ])
        self.assertEqual((c.tp, c.fp), (1, 1))

    def test_empty_dataset_has_no_rates(self):
        c = evaluate_cases([])
        self.assertEqual(c.uncovered, 0)
        self.assertIsNone(precision(c))
        self.assertIsNone(recall(c))

    def test_uncovered_safe_case_does_not_add_tn(self):
        c = evaluate_cases([
            Case("n1", False, False, None)
        ])
        self.assertEqual((c.tn, c.uncovered), (0, 1))


if __name__ == "__main__":
    unittest.main()
```

Learners saving this in a **dedicated lab** with Python 3.10+ can run:

```bash
python -m unittest -v training_tool_evaluation
```

**Python was not executed during authoring.** The model strictly computes metrics over supplied inputs; it **does not validate ground truth**, verify scanner versions, or deduplicate raw alerts. Production pipelines must verify scan integrity and case-ID mapping **before** calling `evaluate_cases`.

### 25.2. Extension problem

Build a 20-case suite with:
- 12 vulnerable and 8 safe.
- 9 TP, 3 FN, 2 FP, 6 TN.
- Plus 2 uncovered cases.

Result:
- Confusion counts across the **20 covered cases** stay unchanged.
- `uncovered = 2`.
- Coverage rate = `20/22` ≈ **90.9%**.
- Precision/recall on covered cases remain as computed.
- Never claim all 22 cases were evaluated.

When comparing two tools, **each tool must report its own coverage gap**. Tool B reporting 100% recall on 3 covered positive cases while skipping 9 others cannot outrank Tool A catching 9/12 across full coverage.

## 26. Offline Python lab: scoring after passing mandatory gates

This second lab proves **total scores cannot offset a failed mandatory gate**.

```python
# training_tool_decision.py
from dataclasses import dataclass
import unittest


WEIGHTS = {
    "coverage": 0.35,
    "actionability": 0.20,
    "operations": 0.15,
    "safety": 0.15,
    "cost": 0.15,
}


@dataclass(frozen=True)
class Candidate:
    name: str
    mandatory_pass: bool
    scan_complete: bool
    scores: dict[str, float]


def weighted_score(
    candidate: Candidate,
    weights: dict[str, float] = WEIGHTS,
) -> float:
    if not candidate.mandatory_pass:
        raise ValueError("mandatory gate failed")
    if not candidate.scan_complete:
        raise ValueError("incomplete analysis")

    if set(candidate.scores) != set(weights):
        raise ValueError("missing or extra criterion")
    if not all(0 <= score <= 5 for score in candidate.scores.values()):
        raise ValueError("score outside 0..5")
    if not all(weight >= 0 for weight in weights.values()):
        raise ValueError("negative weight")
    if abs(sum(weights.values()) - 1.0) > 1e-9:
        raise ValueError("weights do not sum to 1")

    return sum(
        weights[key] * candidate.scores[key]
        for key in weights
    )


def candidate_a() -> Candidate:
    return Candidate(
        name="Workflow A",
        mandatory_pass=True,
        scan_complete=True,
        scores={
            "coverage": 3,
            "actionability": 4,
            "operations": 5,
            "safety": 5,
            "cost": 5,
        },
    )


def candidate_b() -> Candidate:
    return Candidate(
        name="Workflow B",
        mandatory_pass=True,
        scan_complete=True,
        scores={
            "coverage": 5,
            "actionability": 4,
            "operations": 3,
            "safety": 5,
            "cost": 3,
        },
    )


class ToolDecisionTests(unittest.TestCase):
    def test_original_weights_prefer_b(self):
        self.assertAlmostEqual(weighted_score(candidate_a()), 4.10)
        self.assertAlmostEqual(weighted_score(candidate_b()), 4.20)

    def test_sensitivity_reverses_winner(self):
        changed = dict(WEIGHTS)
        changed["coverage"] = 0.25
        changed["cost"] = 0.25
        self.assertAlmostEqual(
            weighted_score(candidate_a(), changed), 4.30
        )
        self.assertAlmostEqual(
            weighted_score(candidate_b(), changed), 4.00
        )

    def test_mandatory_fail_cannot_be_offset(self):
        bad = Candidate(
            "Unsafe", False, True,
            {key: 5 for key in WEIGHTS},
        )
        with self.assertRaises(ValueError):
            weighted_score(bad)

    def test_incomplete_scan_cannot_pass(self):
        bad = Candidate(
            "Partial", True, False,
            {key: 5 for key in WEIGHTS},
        )
        with self.assertRaises(ValueError):
            weighted_score(bad)

    def test_invalid_weight_sum_rejected(self):
        bad_weights = dict(WEIGHTS)
        bad_weights["coverage"] = 0.45
        with self.assertRaises(ValueError):
            weighted_score(candidate_a(), bad_weights)

    def test_missing_criterion_rejected(self):
        bad = Candidate(
            "Missing", True, True,
            {"coverage": 5},
        )
        with self.assertRaises(ValueError):
            weighted_score(bad)

    def test_out_of_range_score_rejected(self):
        scores = dict(candidate_a().scores)
        scores["coverage"] = 6
        bad = Candidate("Invalid", True, True, scores)
        with self.assertRaises(ValueError):
            weighted_score(bad)

    def test_negative_weight_rejected(self):
        altered = dict(WEIGHTS)
        altered["coverage"] = -0.1
        altered["cost"] = 0.6
        with self.assertRaises(ValueError):
            weighted_score(candidate_a(), altered)


if __name__ == "__main__":
    unittest.main()
```

In a dedicated lab, learners can run:

```bash
python -m unittest -v training_tool_decision
```

**Code/tests were not executed during authoring.** This is an illustrative policy, not a live scanner evaluator. Inputs like `coverage=5` and `mandatory_pass=True` must originate from **reviewed data and trusted sources**, never self-reported by the evaluated tool. Choosing weights post-hoc solely to make B win defeats objective decision-making.

## 27. Per-scan integrity audit matrix

Benchmarks skew if scanners **do not run as assumed**. Check per run:

| Attribute | Semgrep | CodeQL | ZAP |
| --- | --- | --- | --- |
| Source/target identity | Commit SHA | Commit + DB creation | Image digest + config |
| Rule policy | Rule IDs/digest | Query suite/packs | Passive/active scan plan |
| Input scope | Files/languages | Extracted modules | URLs, methods, roles |
| Completion | Parser/config errors | Build/query errors | Spider/passive/active stages |
| Authorization | N/A | N/A | Test principal/session state |
| Output | JSON/SARIF | SARIF | JSON/XML/HTML as configured |
| Coverage controls | Known-positive fixture | Query-positive fixture | Auth healthcheck/route canary |
| Exceptions | Ignores/suppressions | Query filters/suppressions | URL/rule exclusions |
| Reviewer mapping | Case/root cause | Case/root cause | Case/HTTP operation |

### 27.1. Decisions when integrity fails

- `NO_COVERAGE`: never count a zero-alert run as clean.
- `AUTH_COVERAGE_GAP`: never claim authenticated APIs were scanned.
- `BUILD_EXTRACTION_FAILED`: flag missing CodeQL data.
- `INVALID_REPORT`: fix the adapter; never parse broken output as `[]`.
- `TIMED_OUT`: keep observed findings; mark the rest `INCOMPLETE`.
- `ARTIFACT_MISMATCH`: discard results from a stale staging image.
- `RULE_POLICY_DRIFT`: re-run under the intended ruleset or evaluate the policy shift.

These failures form part of **operational reliability** and must weigh into tool selection.

## 28. Sample run manifest for reproducibility and audit

```yaml
# Internal description, NOT an actual Semgrep/CodeQL/ZAP schema.
tool_evaluation_run:
  run_id: "eval-2026-example-001"
  project: "synthetic-orders-api"
  decision_owner: "appsec-and-service-owner"
  dataset_revision: "reviewed-fixtures-v1"
  source_revision: "record-commit"
  target_image_digest: "record-if-dast"
  environment: "isolated-staging"
  config_revision: "record-trusted-config"
  candidate:
    technique: "SAST-or-DAST"
    tool_name: "record-tool"
    tool_version: "record-version"
    license_mode: "record-mode"
    rule_or_query_pack: "record-pack-digest"

  preflight:
    approved_scope: false
    credentials_valid: false
    test_data_seeded: false
    side_effects_mocked: false

  actual_execution:
    started: false
    completed: false
    scanner_errors: ["NOT_RUN"]
    loaded_rules: null
    source_modules_reached: []
    api_operations_reached: []
    authenticated_principals: []
    resource_usage: "NOT_MEASURED"
    duration_seconds: null

  findings:
    raw_alerts: null
    confirmed_unique_tp: null
    false_positives: null
    duplicate_alerts: null
    unassessed: null
    false_negatives_in_ground_truth: null

  scoring:
    mandatory_requirements_met: false
    weighted_score: null
    status: "NOT_EVALUATED"

  evidence:
    redacted_raw_report: "NOT_AVAILABLE"
    parser_version: "NOT_RECORDED"
    reviewer: "NOT_ASSIGNED"
    disagreements: []
    limitations: ["no scanner was run in this training example"]
```

Fields intentionally show `false`/`null`/`NOT_RUN`—do not imply tools ran. In real pilots:
- Capture hashes/config digests from trusted sources.
- Retain reports, exit codes, coverage, and errors.
- Keep secrets/PII out of artifacts.
- Reproduce seeds, roles, and target identities.
- Score only once mandatory checks pass verification.

## 29. Evaluation scenario A — Tool flags many SQL injections, all duplicates

A Semgrep config flags 82 alerts across callers of one query builder. CodeQL emits 7 codeflows; reviewers confirm **just 3 root causes** in those paths.

**Accurate measurement:**
- Raw alerts: 82 and 7.
- Unique confirmed root causes: map via oracles and case IDs.
- Affected entrypoints: count separately; may exceed 3.
- Reviewer hours: measure directly.
- False positives: verify individually—never infer `82 − 3` since many alerts may be valid raw TP paths.
- Missed vulnerable cases: check against ground truth.

**Decision:** Do not pick Semgrep or CodeQL from 82 vs. 7; compare **unique confirmed coverage + evidence quality + triage/CI cost**.

## 30. Scenario B — CodeQL finds tough dataflows while builds flake

CodeQL catches an SQLi crossing multiple helper functions missed by current Semgrep rules. Yet 3 of 10 pilot database builds fail due to missing extraction modules.

**Analysis:** Shows **incremental TP value** alongside an **operational reliability gap**. Keep the caught findings, yet never mark partial-DB runs as “0 vulnerabilities.”

**Reasonable choice:** fix build/extraction; run CodeQL full scans on release/nightly first, promoting to a required PR gate only once stable. Re-measure post-fix instead of prematurely rejecting the tool.

## 31. Scenario C — ZAP reports 0 because login failed

ZAP sees only `302 /login` on `/api/orders/**`. The scanner exits cleanly with zero alerts.

**Ground-truth coverage:** private APIs were never tested under a valid principal. The scan **finished what it tried** without completing **required target scope**.

**Decision:** **`AUTH_COVERAGE_GAP`**; fix test accounts/sessions/CSRF and re-measure; never turn “0 alerts” into 100% precision or zero risk.

## 32. Scenario D — Semgrep emits 20 FPs yet tuning cuts noise cleanly

An overly broad SQL matcher flags log strings never hitting a DB. The rule author adds 10 positive fixtures and 10 negative fixtures; post-tuning, FPs drop sharply while every positive control still fires. A held-out set retains detection too.

**Check:** Tuning effort, maintenance cost, false-negative risk, rule versions, reviews, and policy-change approvals.

**Decision:** Score the **tuned production-ready config** higher than out-of-box—never backfill scores onto old data and advertise it as out-of-box performance.

## 33. Scenario E — A “false positive” is actually an environment mismatch

ZAP spots weak HTTP headers on staging; the team argues “production's reverse proxy adds them so it's irrelevant.”

Ask:
- Does the finding describe **staging** or **production**?
- Does staging match production image/proxy configs and risk scope?
- Does runtime evidence prove the production control exists?
- Does the weakness still exist in staging and affect test users/data?
- Are environments consistent?

**Conclusion:** It may be **not applicable per deployment** or **mitigated in production**, yet the rule itself was not wrong. Preserve context without altering the raw alert.

## 34. Scenario F — Fewer alerts purely from diff-only scanning

A new SAST config switches to changed-only, cutting findings by 70%. The team calls it better because “it reports only new bugs.”

**Explanation:** Changed-only scans speed up PR feedback yet have **different scope** from full scans. Report **new/changed coverage** and **full-repo backlog** separately. Never compare full-repo recall against diff-only results.

## 35. Scenario G — Holistic assessment requires combining SAST and DAST

A service exhibits:
- A BOLA bug requiring two-principal verification.
- An unsafe SQL builder in source code.
- A misconfigured session cookie `HttpOnly` from the runtime proxy.
- An outdated library carrying a CVE requiring SCA.
- A new route enabled only by a production feature flag.

Assign techniques:

| Issue | Primary verification method | Supporting tools |
| --- | --- | --- |
| Unsafe SQL builder | Semgrep/CodeQL via rules/dataflow | Targeted DAST if reachable and authorized |
| BOLA | A/B ownership API tests + source review | SAST heuristics and ZAP traffic |
| Runtime cookie | ZAP passive/HTTP/browser | Source config review |
| Library CVE | SCA/SBOM + runtime applicability | SAST/DAST cannot replace inventory |
| Production-only flag | Deployment/config/source review | Staging DAST cannot claim prod flag tested |
| Business workflow logic | Integration/manual state tests | Tool outputs act as secondary signals |

**Takeaway:** Claiming “we picked two SASTs so we don't need DAST” or “ZAP covers all API risks” is baseless if critical risk classes go uncovered.

## 36. Twenty short scenarios for decision practice

| Code | Facts | Classification and next step |
| --- | --- | --- |
| T1 | Semgrep scans 0 files due to ignore config | `NO_COVERAGE`; fix source inventory |
| T2 | CodeQL DB misses auth module | `PARTIAL_COVERAGE`; fix extraction |
| T3 | ZAP spider hits only homepage | Scope gap; add route/API imports and right identities |
| T4 | 100 raw alerts map to one root cause | Dedup TP while retaining raw triage workload |
| T5 | One scanner catches an extra Critical SSRF | Verify TP/impact; reflect in risk-coverage weight |
| T6 | Reviewed FP rule still catches TPs | Refine rule or add narrow exception |
| T7 | Reviewers disagree on verdict | `INCONCLUSIVE`; independent adjudication |
| T8 | Tool flags bug inside test-only code | Real source finding; separate runtime applicability |
| T9 | Scanner times out after emitting findings | Preserve findings alongside incomplete status |
| T10 | SARIF parser errors and emits `[]` | `INVALID_REPORT`, never a security pass |
| T11 | ZAP gets 403 due to missing CSRF token | Authorization untested; fix harness |
| T12 | ZAP gets 403 for A→B2 while A→A1 also 403s | Possible deny-all regression; invalid oracle |
| T13 | CodeQL query pack updated post-benchmark | Version drift; diff and rerun |
| T14 | Semgrep rule severity lowered to keep CI green | Policy governance violation, not remediation |
| T15 | Stale staging image results applied to new PR | Artifact mismatch |
| T16 | SAST full scan takes 30 minutes | Evaluate nightly/release lane instead of rejecting outright |
| T17 | Two tools overlap heavily | Check incremental TP vs. extra cost |
| T18 | Tool requires uploading source against policy | Fails mandatory privacy gate |
| T19 | Active DAST risks data corruption | Do not run active; use sandbox or integration tests |
| T20 | Weighted scores sit 0.05 apart | Sensitivity issue; collect more evidence |

### 36.1. Review questions for each scenario

For each T1–T20, answer:
1. What did the tool **actually check**?
2. Is this a **detection**, **coverage**, **governance**, or **operational** issue?
3. Can TP/FP/FN be calculated yet?
4. What evidence is required to conclude?
5. May this result drive a **release quality gate**?
6. Is there a lower-risk alternative check?

Answers must separate **raw scanner findings**, **verified findings**, and **team decisions**.

## 37. Practice exercise: selecting a workflow for a retail app

Suppose an organization runs:
- Java/Spring Boot API and PostgreSQL.
- Frontend SPA calling REST.
- Auth, orders, exports, and billing modules.
- Sensitive customer data.
- PR workflows capped within an internal time budget.
- Nightly/full release workflows with a larger budget.
- Authorized test staging with mocked email/queues/payments.
- Support/admin-only routes.

### 37.1. Risk scenarios list

| ID | Scenario | Truth | Verification oracle |
| --- | --- | --- | --- |
| S1 | Unsafe SQL data concatenation | Vulnerable | Source→sink review |
| S2 | Parameterized SQL | Safe for this path | Bound parameters |
| S3 | DOM XSS sink | Vulnerable | Context/browser test in lab |
| S4 | Safe DOM text rendering | Safe for this path | `textContent` and behavior |
| S5 | Missing object owner check | Vulnerable | Buyer A/B object access |
| S6 | Proper object owner check | Safe for this path | Positive/negative role tests |
| S7 | Missing cookie flag | Vulnerable | Runtime `Set-Cookie` |
| S8 | Secure session cookie | Safe for this path | Browser/header oracle |
| S9 | Dependency hit by CVE | Vulnerable if applicable | SBOM/image + advisory |
| S10 | Export job leaks cross-tenant data | Vulnerable | Fake queue + data fixture |
| S11 | Broad-looking CORS config enforces allowlist | Negative | Actual runtime headers |
| S12 | Source path behind disabled feature flag | Applicability dependent | Config/deployment evidence |

**Never use this 12-case count to claim all CWEs are covered.** It is a starter set for practicing **how to assign checks**.

### 37.2. Assignment and hypotheses

Learners must:
- Assign each case a primary technique and a complementary technique.
- Identify cases needing API/manual oracles.
- Design positive/negative controls.
- Specify scopes/roles/tenants/feature flags to seed.
- Define metrics and required reports.
- Flag which tests must stay off ZAP active scanning.
- Estimate reviewer budget before benchmarking.

### 37.3. Hypothetical candidate workflows

- **W-A:** Semgrep on PRs + targeted API authorization integration tests.
- **W-B:** Semgrep PR + CodeQL nightly/release + API tests.
- **W-C:** W-B + ZAP passive/targeted checks on isolated staging.

To score W-C, measure **incremental runtime coverage alongside cost/safety**. Never add `CodeQL=30 alerts + ZAP=12 alerts` to award W-C 42 points.

## 38. Workflow for solving a tool-selection task

```mermaid
flowchart TD
    A["Set objectives and risk classes"] --> B["Lock mandatory constraints"]
    B --> C["Build ground truth + held-out"]
    C --> D["Define case matching + metrics"]
    D --> E["Run tools with logged versions/configs"]
    E --> F{"Coverage and scan integrity valid?"}
    F -- "No" --> G["INCOMPLETE; fix harness, never score 0"]
    G --> E
    F -- "Yes" --> H["Independent TP/FP/FN review"]
    H --> I["Triage, runtime, TCO, privacy measurements"]
    I --> J["Weighted matrix + sensitivity"]
    J --> K{"Must-haves met and evidence enough?"}
    K -- "Not yet" --> L["More tests or complementary tools"]
    K -- "Met" --> M["Decision + rollout plan"]
    M --> N["Monitor FP/FN/coverage drift and re-evaluate"]
```

### 38.1. Produce a decision record, not just a leaderboard

A decision record needs:
- System context and risk appetite.
- Options considered and eliminated by must-haves.
- Versions and trial conditions.
- Ground-truth dataset revision and reviewers.
- Detection TP/FP/FN with support counts and limits.
- Source/runtime coverage and scan integrity.
- Incremental unique confirmed issues.
- Triage hours, CI duration, and cost assumptions.
- Privacy/safety/licensing evaluation.
- Weights, scores, and sensitivity analysis.
- **Conditional recommended selection**, owners, and migration plan.
- Remaining technical coverage gaps.
- Next review date and re-evaluation triggers.

### 38.2. Conclusions never to write

- “Semgrep is better because it found more alerts.”
- “ZAP is best because the report had zero bugs.”
- “CodeQL always finds every dataflow issue.”
- “SAST alone is enough, so skip authorization tests.”
- “Zero findings from a tool proves zero vulnerabilities.”
- “Tool A topped the table, so every team must use A.”
- “One FP makes the rule useless; disable all rules.”
- “A clean scan in the lab proves production is safe.”

These statements omit **ground truth, scope, or applicability conditions**.

## 39. Practice solution guide: keep techniques aligned with their jobs

One valid assignment for S1–S12 from Section 37:

| Case | Primary technique | Complementary evidence |
| --- | --- | --- |
| S1 — unsafe SQL | Semgrep/CodeQL rules/dataflow | Source–sink review, parameterization test |
| S2 — parameterized query | Unit/static review | Inspect identifiers/sort inputs separately if present |
| S3 — DOM XSS | Frontend SAST + safe browser test | Context, sink, encoding/DOM behavior |
| S4 — safe DOM text | Source + browser control | Never mark TP when tool stays silent |
| S5 — BOLA | **A/B API authorization oracle** | CodeQL/Semgrep heuristics aid only |
| S6 — owner guard | Integration API tests | Own/other buyer controls, zero side effects |
| S7 — missing cookie flag | **ZAP passive/runtime header check** | Proxy config review |
| S8 — secure cookie | Browser/runtime control | Login/SSO still functions |
| S9 — vulnerable dependency | **SCA/SBOM + applicability** | Build/runtime image, vendor advisories |
| S10 — tenant export leak | Integration + fake queue | DB/worker state and bounded tests |
| S11 — CORS | Browser/runtime policy test | Headers and origin allowlist |
| S12 — disabled feature path | Config/deployment review | Staging DAST cannot claim prod flag tested |

**Why not use ZAP alone for S5?** Automated HTTP scanners lack built-in object-ownership maps; verifying BOLA requires dedicated A/B tests or authorized scripts carrying business oracles. Record the exact detection source.

**Why does S9 need SCA?** Code review may suggest usage, yet you need an artifact component/version inventory paired with advisory conditions—never substitute SAST/DAST alert counts.

**Why is S12 not an FN for staging ZAP?** The feature is enabled only elsewhere; staging ZAP had no chance to observe it, making it an applicability/coverage limit. Combine source/config review with a safe matching test environment if warranted.

### 39.1. Structuring outputs without exaggeration

Each case can record:
- `truth_state` and evidence.
- `technique_expected`.
- `scanner_run_state`.
- `coverage_state`.
- `prediction` or `not_tested`.
- `verification_result`.
- `root_cause_id` and affected entrypoints.
- `safety_notes` and `reviewer`.

On FPs, **keep the raw report** with reason and test case so rule owners can refine. On FNs, record **missed in tested config**—never claiming the engine is incapable in every possible configuration.

## 40. Decision record and rationale template

```yaml
# Internal template to populate post-trial; does not represent real results.
tool_selection_decision:
  title: "SAST/DAST for Java Spring orders API"
  decision_id: "TRAINING-DECISION-001"
  status: "DRAFT_NOT_EVALUATED"
  owners:
    service: "orders-team"
    security: "appsec-team"
    platform: "ci-team"
  purpose:
    - "prevent code-level injection and authorization regressions"
    - "verify runtime headers/session/API behavior in staging"
  candidates:
    - "Semgrep PR plus API tests"
    - "Semgrep PR plus CodeQL full plus API tests"
    - "Semgrep PR plus CodeQL full plus ZAP staging plus API tests"

  evaluation:
    charter_revision: "record-approved-revision"
    dataset_revision: "record-reviewed-cases"
    source_commit: "record-actual-commit"
    staging_image_digest: "record-if-used"
    scanner_versions: "record-each-version"
    tool_config_digests: "record-trusted-config-versions"
    scope: "record-source-modules-and-api-operations"
    sample_size: null
    unresolved_cases: null
    cross_reviewer_agreement: "NOT_MEASURED"

  mandatory:
    authorized_scan_scope: "NOT_VERIFIED"
    data_protection: "NOT_VERIFIED"
    critical_risk_coverage: "NOT_VERIFIED"
    scanner_integrity: "NOT_VERIFIED"
    reproducibility: "NOT_VERIFIED"

  measurements:
    confirmed_tp: null
    confirmed_fp: null
    fn: null
    tn_in_negative_fixtures: null
    uncovered: null
    unique_root_causes: null
    duplicated_alerts: null
    median_ci_time_seconds: null
    ci_failure_rate: null
    reviewer_hours: null
    total_cost_estimate: "NOT_MEASURED"

  scoring:
    weights_revision: "record-approved-before-testing"
    normalized_scores: "NOT_EVALUATED"
    sensitivity_analysis: "NOT_EVALUATED"

  decision:
    chosen_workflow: "NOT_DECIDED"
    justification: "AWAIT_EVIDENCE"
    known_gaps: []
    risk_acceptance: "NONE_ASSUMED"
    rollout_stage: "PILOT_ONLY"
    reevaluate_when:
      - "major language or framework upgrade"
      - "new critical risk class"
      - "rule/query-pack version change"
      - "material false positive/negative trend"
      - "significant CI time or licensing change"
```

`null`/`NOT_VERIFIED` values are deliberate: this template has **no results yet**. Evaluators must never backfill `true` or high scores without evidence.

### 40.1. Example well-founded conclusion

> “Across 25 reviewed cases, workflow B adds three unique confirmed source paths over workflow A while raising CI duration and triage load. ZAP adds two runtime config findings on staging, while BOLA still requires independent A/B regressions. We propose B for nightly and ZAP for release staging; PRs keep fast checks, with limits/exceptions logged in the decision record.”

This is an **illustrative phrasing example**, not real measured results. Replace numbers with live trial data when applying.

### 40.2. Conclusion to avoid

> “Tool A is best because it reported 150 vulnerabilities while Tool B reported only 30.”

This says nothing about true positives, duplicates, false negatives, coverage, safety, cost, or risk.

## 41. Post-selection rollout: buying licenses is not the finish line

Even after choosing a workflow, **roll out incrementally** to avoid noise spikes and fake gates:

1. Agree on rule/query sets and accountable owners.
2. Run **advisory mode** across representative repos.
3. Verify scanner execution integrity and coverage telemetry.
4. Establish a **reviewed baseline** without silently burying new bugs as “existing.”
5. Triage High-impact findings and fix/mitigate/accept properly.
6. Add regression tests for key root causes.
7. Maintain a versioned severity/priority mapping rather than copying raw tool scales.
8. Enable required gates once FP burden and error handling stabilize.
9. Separate PR-fast, nightly-full, and release-staging by scope.
10. Verify cleanup, secret handling, and artifact provenance.
11. Measure post-rollout operations and review effectiveness after one cycle.
12. Adjust via policy-change reviews rather than disabling tools when CI turns red.

### 41.1. Signals requiring re-evaluation

- Codebase shifts from Java to add Go/TypeScript or swaps frameworks.
- New CodeQL/Semgrep query/ruleset releases alter coverage.
- ZAP API inventories or auth flows change.
- New features introduce WebSockets/GraphQL or complex stateful workflows.
- DAST causes unexpected side effects.
- False negatives are confirmed in critical code paths.
- High-impact findings slip past release gates.
- FP/duplicate spikes cause developers to ignore alerts.
- Scanners crash or time out frequently.
- CI costs or licensing terms change.
- Team loses maintainers for custom rules/queries.
- Product exposure or data sensitivity grows.

**Do not re-score on random report jitter**, yet never cling to an outdated choice once context shifts materially.

## 42. End-of-lesson self-check questions

1. Why are Semgrep reporting 100 alerts and CodeQL reporting 20 alerts insufficient to decide which detects better?
2. When is a finding TP? When is it FP rather than `NOT_APPLICABLE`?
3. Why can FNs never be counted solely from emitted scanner alerts?
4. What happens if a tool loads 0 rules or a CodeQL DB misses a module?
5. Why can precision be undefined even when CI reports 0 findings?
6. How do you test a BOLA flaw if the scanner lacks ownership awareness?
7. How do “raw alerts” differ from “unique root causes”?
8. How do you measure incremental verified coverage of Semgrep and CodeQL?
9. Why does passive-only ZAP fail to prove complete API security?
10. Why are held-out cases and independent reviewers necessary?
11. When does a negative case genuinely count as TN?
12. How should unresolved FP/TP disagreements be handled?
13. Should ZAP be penalized against SAST for missing hardcoded secrets?
14. Why include CodeQL build/extraction in end-to-end CI cost?
15. Can a weighted score of 4.2 override a failed mandatory safety gate?
16. If weight shifts flip the winner, what must the decision record state?
17. Why measure scan integrity, scope, errors, and tool versions together?
18. When does a tool fit nightly scans rather than PRs?
19. What must be protected when handling HARs, cookies, and CodeQL/Semgrep reports?
20. What triggers post-rollout re-evaluation?

### Reference answers

1. Alert counts ignore duplicates, FP/FN, and scope.
2. TP violates the oracle; FP misclassifies a safe case; NA does not apply to the target asset/artifact.
3. FNs are real ground-truth flaws omitted from alerts.
4. Mark `INCOMPLETE`/`NO_COVERAGE`; never declare clean.
5. With zero positive predictions, the `TP+FP` denominator is 0.
6. Use A/B test principals, object-ownership oracles, responses, and side-effect checks.
7. One root cause can trigger multiple alert locations.
8. Union/overlap of verified cases—never summing raw alerts.
9. Passive mode misses unvisited routes/roles/states, active checks, and business logic.
10. Prevent overfitting and bias from tool names/severities.
11. A safe case backed by an oracle, validly scanned, raising no false alert.
12. Keep `INCONCLUSIVE` for independent adjudication instead of massaging metrics.
13. No; different techniques and jobs.
14. Because pipelines actually pay that time and compute cost.
15. No; mandatory gate failures must be resolved first.
16. Document sensitivity, uncertainty, and why chosen weights fit priorities.
17. To separate “nothing found” from “did not run.”
18. When deep scanning exceeds PR latency or stability limits.
19. Secrets, PII, source snippets, access controls, retention, and provenance.
20. Shifts in risk classes, codebases, tool configs, FP/FN, costs, or exposure.

## 43. Evidence-based tool selection checklist

### A. Before trials

- [ ] Clearly defined decision and accountable owner.
- [ ] Risk scenarios prioritized by service and data.
- [ ] Separated SAST/DAST/SCA/manual roles.
- [ ] Recorded source commits, target images, and config revisions.
- [ ] Curated positive/negative golden dataset with independent reviews and case IDs.
- [ ] Reserved held-out cases untouched during rule tuning.
- [ ] Defined case/root-cause matching and dedup policies.
- [ ] Set mandatory safety/privacy/governance gates.
- [ ] Pre-approved metrics, weights, and rubrics.
- [ ] Provisioned authorized environment, test accounts, and synthetic data.
- [ ] Defined scan request/time budgets, stop conditions, and cleanup.

### B. During trials

- [ ] Semgrep loads expected rules and scans target files/modules.
- [ ] CodeQL builds/extractions/query packs cover full scope without partial drops.
- [ ] ZAP reaches real handlers with valid identities/sessions.
- [ ] No out-of-scope or side-effecting active DAST ran.
- [ ] Scanner errors/timeouts logged explicitly, never turned into 0 findings.
- [ ] Raw and normalized findings stored separately without losing severity/confidence.
- [ ] Tracked case mappings, duplicates, FP, TP, FN, TN, and inconclusive items.
- [ ] Reviewers applied oracles rather than trusting tool labels as proof.
- [ ] Adjudicated disagreements and versioned ground-truth updates.
- [ ] Measured wall time, build/setup, triage, and resources.
- [ ] Reported all trials rather than cherry-picking fastest successes.
- [ ] Never leaked tokens, cookies, or sensitive source outside policy.

### C. During scoring and deciding

- [ ] Applied must-haves before weighted scores.
- [ ] Every rate lists numerator/denominator, sample size, and limitations.
- [ ] Never mixed raw alerts and root causes in precision ratios.
- [ ] Coverage gaps reported separately rather than dropped.
- [ ] Critical misses reviewed individually.
- [ ] Measured incremental confirmed findings across combined workflows.
- [ ] TCO includes licenses, CI, triage, tuning, maintenance, and governance.
- [ ] Weights untouched after seeing the winner.
- [ ] Performed sensitivity analysis and stated evidence uncertainty.
- [ ] Verified source privacy, credentials, licensing, and scan safety.
- [ ] Decision record states owners, versions, scope, rationale, and selection.
- [ ] Where evidence lacks, called for further piloting rather than declaring a winner.

### D. Post-selection

- [ ] Graduated rollout advisory → required based on measured quality.
- [ ] Assigned rule/query owners, baselines, and expiring exceptions.
- [ ] Built regression cases for critical root causes.
- [ ] Maintained report integrity and source/runtime provenance.
- [ ] Added dedicated auth/role/tenant tests for hard-to-automate business logic.
- [ ] Enforced cleanup across scan success/failure/cancel/timeout.
- [ ] Monitored FP/FN/coverage drift and developer feedback.
- [ ] Set re-evaluation triggers for stack, exposure, or tool changes.
- [ ] Never masked bugs by disabling rules or downgrading severities just to keep CI green.

### Summary

- **Alert counts do not measure protection.** They may reflect noise, duplicates, configurations, or coverage gaps.
- **Verifiable ground truth** and **clear case/root-cause units** underpin valid TP/FP/FN/TN, precision, recall, and F1.
- **Semgrep, CodeQL, and ZAP complement each other** across source, dataflow, and runtime; business authorization requires matching API/manual oracles.
- **Incomplete scans are not negative results.** Check rule/query loading, builds/extraction, session/route reachability, and report integrity before scoring.
- **Choose per use case**, starting with mandatory gates before weighing scores, costs, sensitivity, and uncertainty.
- **Good selections stay continuously measured** across CI/CD, triage, regression suites, and evolving code/risk/tooling.
