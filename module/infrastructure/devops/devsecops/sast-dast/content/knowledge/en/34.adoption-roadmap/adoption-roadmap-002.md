# Selecting a Pilot Application with Measurable Success Criteria

An organization decides to bring SAST and DAST into CI/CD. The security team proposes immediately scanning the largest payment system because "where the risk is highest, the impact will be greatest." The operations team objects because that application only exists in production, holds sensitive data, and has a complex deployment chain. Another group suggests picking a product showcase site that is nearly pure static HTML because it can turn the dashboard green in a few hours. **Both choices miss something critical**: a pilot program must be representative enough to yield useful lessons, while also having clear permissions, data, environment isolation, accountable owners, and a reliable way to measure outcomes.

A DevSecOps pilot is not a contest to generate the most alerts. The goal is to verify that **Semgrep, CodeQL, OWASP ZAP, and the finding-handling process can operate reliably across a real development flow**—from source commit to build, deployment, scan execution, triage, remediation, and retesting. If a scanner returns "0 findings" because the application failed to start, ZAP only saw the login page, or CodeQL failed to extract a module, that integration is **not successful**.

This lesson belongs to the **Adoption Roadmap** chapter of the **DEVSECOPS_SAST_DAST** module, aimed at distinguishing SAST from DAST, verifying results, and deploying tools in CI/CD. We will build a **pilot application selection process**, a set of **success criteria with definitions, denominators, baselines, and owners**, and a method for deciding whether to **expand, revise, or stop** after the pilot. All figures and system names in this lesson are hypothetical for planning practice, not evidence from a real enterprise.

> **Safety boundary:** Test only authorized source, applications, accounts, networks, and data. Do not use active DAST to probe production endpoints or download real user data without explicit permission. Intentionally vulnerable positive fixtures belong only in isolated labs; never introduce intentional vulnerabilities into live systems to "test a scanner." If no valid environment exists, mark the project **NOT READY** rather than trying to bypass access controls or WAFs.

## 1. Learning Objectives

Upon completing this lesson, learners will be able to:

1. Explain the difference between a **high-risk application** and an **application suitable for a controlled pilot**.
2. Define **mandatory prerequisites** for eligibility: owner, scope, source/build, staging, synthetic data, test accounts, CI, tool permissions, and cleanup.
3. Use a **weighted scoring rubric** to compare candidates without letting high scores override mandatory safety gates.
4. Select an application representative of at least a few real weaknesses and workflows: source code, build, authenticated API, server-side authorization, or input validation.
5. Create a **pilot charter** documenting objectives, scope, targets, responsibilities, boundaries, and improvement hypotheses.
6. Build a baseline from **valid runs** rather than raw alert counts; distinguish coverage gaps, false positives, false negatives, and unreviewed results.
7. Write **SMART** criteria with metrics, formulas, denominators, thresholds, observation windows, data sources, and owners.
8. Layer **outcome metrics, quality/validity metrics, adoption metrics, and guardrails**, avoiding metric gaming via skipped scans.
9. Design a Semgrep/CodeQL/ZAP pilot in CI/CD across **observe → calibrate → enforce → review** phases with rollback logic.
10. Make **go / revise / pause / stop** decisions based on evidence: detection quality, handling cost, coverage, operations, and residual risk.

**Expected deliverable:** an implementation team can present to the engineering lead, security owner, and operations: *why this application was chosen, exactly which checks are permitted, how success is measured, which measurement data is trustworthy, and what criteria must be met before scaling*.

## 2. What Problem Does a Pilot Solve?

### 2.1. Not "Installing All Three Tools"

Installing Semgrep, creating a CodeQL database, and running ZAP only proves some components **can start**. A successful pilot must verify the full chain:

```mermaid
flowchart TD
    A["Application with owner + approved scope"] --> B["Source revision & build with provenance"]
    B --> C["Valid Semgrep / CodeQL analysis"]
    B --> D["Deploy exact artifact to isolated staging"]
    D --> E["Health + fixture + auth + scope preflight"]
    E --> F["Authorized DAST/HTTP checks with oracle"]
    C --> G["Collect raw evidence + triage"]
    F --> G
    G --> H["Fix root cause or record review decision"]
    H --> I["Retest exact patched build"]
    I --> J["Measure KPIs + expansion decision"]
```

If any link goes unverified, a "green CI" is not enough to prove the organization has DevSecOps capability. Pilot selection must allow the team to **inspect every link**, rather than merely generating a SARIF file or HTML report.

### 2.2. Four Hypotheses to Test

Example pilot hypotheses:

- **Technical:** scanners handle the team's real languages, frameworks, modules, and workflows.
- **Validity:** SAST results have adequate source coverage, and DAST reaches routes/roles/fixtures per the test plan.
- **Actionability:** findings can be verified by reviewers, assigned to owners, and fixed within reasonable timelines.
- **Operational:** build time, runner load, triage cost, and false positives remain acceptable.

A suitable application must be complex enough to test all four hypotheses yet controlled enough that **failure does not create disproportionate risk**.

### 2.3. Pilot Success Differs from Deployment Success

| Question | Example Insufficient Answer | Required Evidence |
| --- | --- | --- |
| Do the tools run? | "Semgrep job succeeded" | Tool/version, files/rules processed, raw result |
| Was the right build analyzed? | "CodeQL SARIF has data" | Commit, extracted modules, query pack, source mapping |
| Was the app scanned? | "ZAP sent 2,000 requests" | Planned cases, origin-reached/auth/fixture validity |
| Are findings useful? | "There are 80 alerts" | Reviewed TP/FP/UNRESOLVED, duplicates, effort |
| Does it improve the workflow? | "Added a quality gate" | Time-to-triage, retest, blocker accuracy, developer adoption |
| Is it safe to scale? | "Didn't break the pipeline today" | p95 CI time, retries/timeouts, evidence ACL, rollback |

### 2.4. Pilot Scope Must Be Narrow Enough to Learn

Do not bundle dozens of repositories and every environment in week one. A feasible scope might be:

- **One service** with a clear repository, build, and team owner.
- **One to two languages/frameworks** to validate query/rule support.
- A few **priority weakness families** per threat model, e.g., SQL injection, object-level authorization, and sensitive output.
- **Read-only API routes** and a few write operations only with dedicated fixtures/approval.
- Several verified **critical regression cases**.
- **One CI workflow** and one staging namespace or equivalent test environment.

A narrow pilot does not mean minimal measurement: you need **depth and evidence quality** on the selected cases.

## 3. Distinguishing "Important" from "Pilot-Suitable" Applications

### 3.1. Critical Applications Are Not Always the First Choice

A core system may contain financial data or operations that forbid state-changing tests. Starting directly there without a sandbox and owner does not prove capability; instead, it risks operational incidents. **This does not mean ignoring core-system risk**: plan to build testing prerequisites for the next phase while selecting a safer pilot first.

### 3.2. Overly Simple Applications Also Skew Conclusions

A static website may be fine for testing linting, baseline security headers, and basic CI plumbing. However, if the goal is **SAST + authenticated DAST + triage + retest**, it lacks the flows needed to measure:

- database/object authorization;
- authenticated API roles/tenants;
- input→sink paths;
- data fixtures and cleanup;
- multi-module build/extraction;
- distinguishing false positives from real bugs.

Piloting on a static site might go green fast, but it **does not represent** the challenges of deploying on business APIs.

### 3.3. Choosing "Representative, Yet Manageable"

A strong candidate typically has:

- A team with **service ownership** willing to resolve findings.
- Existing CI/CD where source and build artifacts can be pinned.
- Staging running the exact artifact with a **synthetic** test dataset.
- Test accounts with roles/tenants, known login flows, or an auth harness.
- Sufficient routing, gateway/WAF, and app logs to explain DAST results.
- A stack adequately supported by Semgrep/CodeQL.
- An API inventory and concrete workflows with business oracles.
- Enough complexity to test code/security behavior without full production dependencies.
- Rollback, data reset, and scan load-limiting mechanisms.

If a prerequisite is missing, log it as a **gap and remediation plan**—do not assume the system is "probably good enough."

## 4. Mandatory Prerequisites Before Allowing a Pilot

### 4.1. Conditions That Cannot Be Offset by High Scores

| Condition (*hard gate*) | Passing Criterion | If Not Met |
| --- | --- | --- |
| Ownership | Authorized app owner, security reviewer, CI/platform owner | **NO-GO** for automated rollout |
| Legal/operational scope | Approved source, host, methods, window, accounts/data | **NO-GO** for out-of-scope scanning |
| Build/provenance | Commit and method to identify running artifact | Prepare before DAST |
| Test environment | Suitable staging/lab, not production-only | **NO-GO active DAST** |
| Data | Synthetic or approved data with lifecycle | No state-writing/deleting tests |
| Identity | Test accounts/roles/tenants and oracles for protected routes | Do not score authenticated DAST |
| Observability | Ability to verify target/fixture/auth and collect raw reports | Do not claim end-to-end assurance |
| Load limits | Rate, concurrency, timeout, stop/health policy | Do not run potentially impactful scans |
| Evidence protection | Access controls, redaction, and retention | Do not share raw reports |
| Response capability | Triage owner, rollback, kill switch, and cleanup | Do not enable broad blocking gates |

**A hard gate is a safety or validity prerequisite**, not a weight in a ranking formula. A highly representative candidate that is production-only with real data still fails eligibility for active scans.

### 4.2. Layered Piloting When Full Prerequisites Are Missing

If staging/auth is not ready yet, but the repository qualifies:

- Start with **SAST shadow/observe** on authorized source.
- Refine build/extraction, code ownership, and the triage workflow.
- Build an isolated runtime lab with synthetic fixtures.
- Add DAST and corresponding quality gates only after approval and preflight pass.

Label this accurately as an **SAST-first pilot scope**; do not claim "full SAST/DAST deployed" while DAST remains NOT_TESTED.

### 4.3. Minimum Authorization Check Document

```yaml
# Example pilot permission manifest; not an automatic permission grant.
pilot_id: "PILOT-ORDERS-01"
application_ref: "orders-api-staging"
owners:
  app: "<authorized-app-owner>"
  security: "<authorized-security-reviewer>"
  platform: "<authorized-ci-platform-owner>"
approved_assets:
  repositories: ["<approved-repo-ref>"]
  environments: ["isolated-staging"]
  test_methods: ["GET", "approved-fixture-PATCH"]
  active_dast: "<explicit-approval-reference-or-NOT_APPROVED>"
data:
  type: "synthetic"
  cleanup_owner: "<owner>"
limits:
  concurrency: "<approved-max>"
  rate: "<approved-rps>"
  timeout: "<approved-duration>"
  stop_on_app_degradation: true
evidence:
  raw_store: "<restricted-reference>"
  retention: "<approved-period>"
```

Placeholders must be replaced with real documentation and approval from a trusted channel. **A PR setting `active_dast: true` does not authorize running active scans.** CI runners must enforce target allowlists and trust boundaries independent of untrusted inputs.

## 5. Candidate Selection Scoring Matrix

### 5.1. Evaluate Mandatory Prerequisites Before Scoring

How to structure a selection meeting:

1. List two to five candidates from actively operating products/workloads.
2. Score each **hard gate** as `PASS`, `FAIL`, or `UNKNOWN` with an evidence ref.
3. Rank for an **end-to-end pilot** only those candidates passing mandatory gates.
4. If a gate is UNKNOWN, assign an owner to verify; **never assume PASS**.
5. Score eligible candidates using weighted criteria.
6. Inspect **representativeness** and risk separately, not just the total score.
7. Record the decision and rationale, including why higher-scoring candidates were not picked.

An application excluded for lacking staging can return to the list once conditions change; "NO-GO right now" is not a judgment on the development team's quality.

### 5.2. Illustrative 100-Point Rubric

| Criterion | Weight | Observation for 0–5 Scoring |
| --- | ---: | --- |
| Engaged owner/sponsor and triage time | 15 | Scheduled commitment, reviewers, and decision authority |
| Build/CI provenance and reproducibility | 15 | Commit, dependency lock, artifact digest, test job |
| Staging control and rollback | 20 | Isolation, exact build deploy, reset, rate/stop policy |
| Telemetry/diagnostics | 15 | Tool logs, gateway/WAF, origin trace, report refs |
| Fixture/identity readiness | 15 | Synthetic data, test users, roles, canary/cleanup |
| Representativeness for future applications | 10 | Language, API, auth, data flow, architecture |
| Actionability and fix/retest capability | 10 | Owner SLA, backlog, verification environment |
| **Total** | **100** | Each criterion scored 0 to 5 |

**Example scale:** 0 = absent, 1 = very weak, 2 = major gaps, 3 = present with some gaps to resolve, 4 = mostly ready, 5 = proven with evidence. The rubric must be **agreed upon beforehand**, without tweaking weights after seeing which candidate you want to win.

### 5.3. Scoring Formula

\[
\mathrm{PilotScore}
=\sum_{i=1}^{7}\frac{s_i}{5}\times w_i,
\quad 0\le s_i\le 5,\quad \sum_i w_i=100.
\]

Scores support **structured discussion**, not permission grants. Lacking staging while scoring 80 across other axes **does not authorize enabling active DAST**.

### 5.4. Three-Candidate Example

Suppose the team evaluates:

- **A – public catalog API:** very clean CI and staging, minimal authenticated business logic.
- **B – orders-api:** Java/Spring, authenticated REST, database, clear ownership; relatively good test readiness.
- **C – payments-core:** critical system, but currently production-only and lacking synthetic test data.

| Criterion (Weight) | A: Catalog | B: Orders | C: Payments |
| --- | ---: | ---: | ---: |
| Sponsor (15) | 5 | 5 | 3 |
| Build/CI (15) | 5 | 4 | 3 |
| Staging/rollback (20) | 5 | 4 | 0 |
| Telemetry (15) | 4 | 4 | 3 |
| Fixtures/test identities (15) | 5 | 4 | 0 |
| Representativeness (10) | 3 | 5 | 5 |
| Remediation/retest (10) | 4 | 4 | 2 |
| **Formula Score** | **91** | **85** | **41** |
| Hard gates for end-to-end | Assumed PASS | Assumed PASS | **FAIL**: no staging/test data |

Verification of math:

```text
A = 15 + 15 + 20 + 12 + 15 + 6 + 8 = 91
B = 15 + 12 + 16 + 12 + 12 + 10 + 8 = 85
C = 9 + 9 + 0 + 9 + 0 + 10 + 4 = 41
```

### 5.5. Why Choose B Even Though A Scored Higher?

If the pilot objective is **authenticated API scanning and object-level authorization**, A is insufficiently representative of roles/tenants/fixtures. The team can set a **minimum representativeness threshold of 4/5** for this objective. Then A (3/5) fails to meet the goal; B (5/5, score 85) fits better. C fails the hard gates.

Minimum representativeness thresholds must be **defined upfront** in the pilot charter. Do not invent new criteria after seeing scores to justify picking B. If the organization is brand new and only aims to test a basic SAST pipeline, A could be a sensible choice for a **preparatory phase**, followed by B for end-to-end testing.

### 5.6. Weight Sensitivity Analysis

If leadership wants to increase weights on risk or representativeness, scores can shift. Therefore:

- Publish the rubric and rationale.
- Test one or two reasonable weight sets **before locking**, checking whether the outcome is stable.
- If two candidates are close in score, prioritize the capability you need to learn and the reliability of measurement data.
- Record **conditions that would trigger revisiting the choice**, e.g., B's staging becomes unavailable or the owner loses bandwidth.
- Do not advertise a score of 91 as "safer than 85": it measures **pilot readiness** under the rubric, not application security posture.

### 5.7. Selecting the Next Wave of Applications Early

A pilot should establish an **expansion path**: from B's Java/Spring REST, the next step might be a similar Node API, then a more complex multi-tenant service; only after building a safe sandbox should payments-core be considered. Document B's **non-representative traits**—such as mobile apps, GraphQL, event-driven workers, or legacy monoliths—so thresholds and scan plans are not copied blindly.

## 6. From "Wanting to Improve" to SMART Hypotheses

### 6.1. SMART Goals Require Units and Timeframes

A goal like "increase security effectiveness" is unmeasurable. A better goal:

> "Within the 8-week pilot on orders-api, after verifying the exact commit and build, achieve at least 27/30 planned DAST target cases with valid business oracles across at least three consecutive release-candidate runs, with zero scope violations or real data in artifacts."

This statement specifies **what** (DAST coverage), **how** (27/30), **where** (orders-api), **when** (8 weeks), **validity** (exact build/oracles), and **guardrails** (scope/data).

Do not use "reduce alert count by 50%" as a primary criterion: it can be achieved by disabling rules or losing source/route coverage.

### 6.2. Every KPI Needs a Metric Contract

Record at minimum:

| Field | Content |
| --- | --- |
| KPI ID/name | E.g., `DAST_VALID_CASE_COVERAGE` |
| Question | Were the mandatory checks actually evaluated? |
| Unit | Case in the frozen target matrix |
| Numerator | Number of cases receiving a valid security check evaluation |
| Denominator | Number of in-scope planned cases per approved plan |
| Filter conditions | Same build, fixture, role/session, scan profile, target/permission |
| Baseline | Pre-pilot observation, with timeframe and n |
| Target | Threshold and evaluation milestone |
| Data source | CI manifest, scanner logs, request/origin evidence |
| Owner | Who owns the metric and acts when it fails |
| Missing-data handling | INCOMPLETE/N/A, never silently turned into 0 or PASS |
| Limitation notes | Representativeness, sampling, version mix |

A metric **without a defined denominator and missing-data policy** is the easiest to game or misinterpret.

### 6.3. Grouping KPIs Causally

```mermaid
flowchart TD
    I["Inputs: scope, team, rules, fixtures, budget"] --> P["Process: build, scan, triage, fix, retest"]
    P --> V["Validity/Coverage: cases actually evaluated"]
    V --> Q["Detection quality: TP/FP/FN on validated corpus"]
    Q --> O["Outcomes: verified fixes, reduced handling time"]
    P --> C["Cost/Guardrails: p95 CI, load, data exposure, permissions"]
    C --> D["Decision: expand / revise / pause"]
    O --> D
```

**Leading indicators** like valid scan rate signal whether the process is poised to work. **Lagging outcomes** like verified fixes reflect cumulative value, though they depend on incoming defect volume, difficulty, and release cadence. Measure both; do not let one axis substitute for everything.

## 7. Baseline: Measuring "Before" Honestly

### 7.1. Fixing the Baseline Window and Sampling Method

Before setting thresholds:

1. Pick a relatively stable baseline window, such as **two to four weeks** or enough runs given actual cadence.
2. Bind each run to **source commit, build digest, tool/rules version, and environment**.
3. Record all **scheduled** runs, including failed, skipped, timed-out, or aborted ones.
4. Define the target matrix and expected modules/source files—never use ZAP-discovered routes as the denominator.
5. Perform planned triage sampling if alert volume is high; keep unreviewed items as unknowns.
6. Store raw/sanitized evidence with provenance and access controls.
7. Note major baseline shifts such as framework upgrades or WAF policy changes.

If valid DAST has never been run, set **baseline = not established** rather than writing "current DAST recall 0%." In that case, the first objective is **establishing proper measurement capability**, not forcing percentages.

### 7.2. Example Baseline for orders-api

Suppose application B is approved and the team gathers an **illustrative** dataset:

| KPI | Example Baseline | Interpretation |
| --- | --- | --- |
| Planned DAST cases | 30 | Route × method × role × fixture × check |
| Valid/evaluated cases | 18/30 (60%) | 12 cases lack valid oracles |
| Scheduled DAST runs | 20 | All runs during measurement window |
| Fully valid runs | 12/20 (60%) | 8 invalid/partial runs kept in denominator |
| Golden SAST positives/negatives | 10/20 | Reviewer-verified benchmark set |
| SAST TP/FN/FP/TN | 7/3/5/15 | Case-level, on valid corpus |
| Precision on corpus | 7/(7+5) = 58.33% | Does not automatically represent production |
| Recall on corpus | 7/(7+3) = 70% | Missed three positive cases |
| PR SAST lane p95 duration | 22 minutes | From n runs and defined period |
| Triage effort | 10 hours/week | Actual logged hours within scope |
| Median confirmed-to-actionable | 5 days | Only cases with valid timestamps |
| Verified-fix median | 14 days | Patch deployed and retested |

**All numbers are hypothetical**, not an actual evaluation of Semgrep, CodeQL, or ZAP. Metrics must be accompanied by **sample size, distribution, and evidence quality** when presented to project owners.

### 7.3. Why Is a "0 Alerts" Baseline Weak?

If the baseline is `ZAP: 0 alerts`, yet the WAF blocks 50% of routes and the auth session expires on the rest, you have no idea how many vulnerabilities the detector could catch. Separate:

```text
Execution status: COMPLETED
Target/build/role/fixture validity: PARTIAL
Security-evaluated coverage: 18/30
Raw alerts: 0
Confirmed findings: none in evaluated subset
Unassessed: 12 planned cases
Conclusion: INCOMPLETE for full required scope
```

A clear baseline of **testability** is genuine progress, even when there are no findings to report.

### 7.4. Never Replace a "Missing Baseline" with 0

For example, CodeQL fails to create a database due to the wrong build mode. In the data model:

```text
codeql_run_status = EXTRACTION_FAILED
required_modules_analyzed = 0 / 4
valid_case_measurement = NOT_AVAILABLE
finding_count = UNKNOWN
```

Writing `finding_count=0` corrupts metrics and incentivizes skipping hard steps. Fix extraction, re-run on the exact commit, and record the true result.

### 7.5. Do Not Compare Timeframes Under Different Conditions

A week with 2 small hotfixes and a week with 20 feature changes will have different alert volumes; a passive-only ZAP run cannot be compared for injection coverage against an active scan. When comparing before and after, try to keep **the same corpus, scan plan, tool/rules version, application scope, and definitions**, or explicitly disclose confounders. Daily metrics without n/denominators are easily over-interpreted.

## 8. Measurable Success Criteria for the Pilot

### 8.1. Example 8-Week Scorecard

After agreeing on the baseline, the team sets illustrative targets:

| Code | Metric | Hypothetical Baseline | End of Week 8 Target | Owner |
| --- | --- | --- | --- | --- |
| K1 | Valid/evaluated DAST target cases | 18/30 (60%) | **≥27/30 (90%)** across at least 3 consecutive runs | App + security |
| K2 | Fully valid DAST runs | 12/20 (60%) | **≥18/20 (90%)** within a 20-scheduled-run window | CI/platform |
| K3 | Golden SAST positive recall | 7/10 (70%) | **≥9/10 (90%)**, no critical case regression | Security tooling |
| K4 | Golden SAST false positives | 5/20 negatives | **≤3/20**, same corpus and rule matching | Security tooling |
| K5 | Median time to actionable conclusion | 5 days | **≤2 days** for verified cohort | Triage owner |
| K6 | Median confirmed-to-verified fix | 14 days | **≤10 days** per defined window/cohort | App owner |
| K7 | Triage effort | 10 hours/week | **≤7 hours/week** for comparable scope | App + security |
| K8 | PR SAST p95 end-to-end duration | 22 minutes | **≤30 minutes** using same measurement | CI/platform |
| K9 | Permissions, data, provenance | 0 assumed incidents | **0 out-of-scope requests, 0 exposed secrets**, complete manifest | Security + privacy |
| K10 | Operational self-sufficiency | No proven runbook | **≥3/4 maintainers** rerun, triage, rollback correctly | Engineering lead |

**KPIs K1 and K2 measure two different things:** K1 measures *case coverage within a run*; K2 measures *valid run rate across scheduled runs*. Do not combine 27/30 and 18/20 as if they share a denominator. If the pilot has fewer than 20 scheduled runs by week 8, report **actual n and uncertainty**; do not fabricate 20 runs to meet the target.

### 8.2. Distinguishing Pilot Targets from Release Acceptance Thresholds

A **pilot target** like 90% coverage does not automatically authorize releasing with the remaining 10% missing. If the three missing targets are critical admin/authorization routes, release policy may require **100% of mandatory critical cases** before a gate can PASS.

Maintain two categories:

- **Improvement targets:** reduce invalid runs, increase recall, lower triage effort.
- **Hard guardrails:** zero scope violations, no dropped mandatory critical checks, no newly introduced confirmed critical FNs, no app damage or secret leaks.

Improvement targets may take multiple cycles; safety guardrails **must never be traded off** to achieve attractive KPI percentages.

### 8.3. Illustrative Pilot Results Scorecard

| Metric | Baseline | Hypothetical Post-Pilot | Target Met? |
| --- | ---: | ---: | --- |
| DAST evaluated coverage | 18/30 | 28/30, 3 consecutive runs | K1 met; check 2 missing cases |
| Fully valid runs / 20 scheduled | 12/20 | 18/20 | K2 met |
| SAST TP/FN on 10 positives | 7/3 | 9/1 | K3 met if no critical regression |
| SAST FP/TN on 20 negatives | 5/15 | 3/17 | K4 met |
| Median actionable time | 5 days | 1.8 days | K5 met if timestamps reliable |
| Median verified-fix time | 14 days | 9 days | K6 met if cohort sufficient |
| Triage effort | 10 hours/week | 6.5 hours/week | Check case mix; likely K7 met |
| PR SAST p95 duration | 22 minutes | 26 minutes | K8 met |
| Scope/secrets incidents | 0 | 0 per logs and review | K9 met within observed scope |
| Maintainers self-sufficient | 0/4 | 3/4 | K10 met |

These numbers are **hypothetical for learning**. Do not declare "overall pilot success" until verifying **whether the two missing targets are critical, whether data reliability is sufficient, and that no hard guardrail was violated**. Passing one KPI does not erase uncertainty in another.

### 8.4. A KPI Must Have Multiple Status Levels

```text
PASS:
  metric measured under valid conditions and met target

BELOW_TARGET:
  valid data, target not yet met

INCOMPLETE:
  required runs/cases/labels missing or invalid

NOT_APPLICABLE:
  not relevant to this architecture, approved with rationale

NEEDS_REVIEW:
  metric available but context/attribution uncertain
```

A self-declared `metrics.pass=true` field in a PR's YAML does not prove a KPI is met; it must be **computed from trusted evidence**. Never use `NOT_APPLICABLE` to hide `NOT_TESTED`.

## 9. How to Calculate Core KPIs

### 9.1. Valid DAST Coverage

First define the *target unit*:

```text
(deployment/build, method, normalized route, API version,
 principal/role/tenant, fixture/workflow state, intended check)
```

\[
\mathrm{ValidCoverage}
=\frac{N_{\mathrm{validSecurityEvaluatedCases}}}
{N_{\mathrm{plannedRequiredCases}}}.
\]

**Do not use HTTP request counts or routes appearing in the ZAP Sites tree as the denominator.** A request to a login page or an imported OpenAPI route does not prove business logic was reached.

### 9.2. Valid Run Rate

\[
\mathrm{ValidRunRate}
=\frac{N_{\mathrm{fullyValidRuns}}}
{N_{\mathrm{scheduledRequiredRuns}}}.
\]

If 20 runs are scheduled, 18 are valid, 1 lacks a fixture, and 1 crashes the scanner, the rate is **18/20 = 90%**, not 18/18 = 100%. Clearly define policy-canceled runs, outages, and voluntary reruns; keep all required scheduled runs in the dataset, not just successful ones.

### 9.3. SAST Precision and Recall on a Labeled Corpus

With a corpus of 10 confirmed positives and 20 confirmed negatives, baseline:

```text
TP=7; FN=3; FP=5; TN=15
Precision=7/(7+5)=58.33%
Recall=7/(7+3)=70%
False-positive rate=5/(5+15)=25%
```

After a hypothetical rulepack change:

```text
TP=9; FN=1; FP=3; TN=17
Precision=9/(9+3)=75%
Recall=9/(9+1)=90%
False-positive rate=3/(3+17)=15%
```

These numbers are only meaningful with **the same corpus version, matching policy, scanner validity, source/engine context, and verified labels**. With only 10 positive cases, a single case shifts recall by **10 percentage points**; report n and each critical case rather than extrapolating accuracy across all of production.

### 9.4. False Positives Are Not All Closed Alerts

A ticket closed because it was fixed **is not an FP**. A ticket closed via an approved exception **is not an FP** either. Distinguish at least:

- **Confirmed vulnerability:** genuine finding requiring remediation or a risk decision.
- **Confirmed false positive:** hypothesis refuted via source/runtime oracle.
- **Accepted risk:** potentially real finding with approval and expiry.
- **Duplicate:** multiple alerts for the same root cause.
- **Unresolved:** needs additional evidence.
- **Invalid scan:** request/source was not validly analyzed.

Reviewing only the 20 easiest alerts and reporting "precision = 80%" reflects **precision on the reviewed subset**, not necessarily the whole queue. Document the sampling method and unexplored backlog.

### 9.5. Time to Actionable Conclusion

Example:

```text
Finding first appears: Mon 09:00
Reviewer confirms root cause and owner: Tue 14:00
Developer receives actionable issue: Tue 15:00
```

If the metric is `time-to-actionable`, define **consistent start and end timestamps**—do not switch from "scanner runtime" to "reviewer handling time" between phases. Report median and p90/p95 as sample size allows; apply business days or calendar days consistently.

### 9.6. Verified Fix Differs from Resolved Ticket

A ticket marked `Done` after a code merge does not prove the vulnerability is fixed at runtime. Track:

```text
Confirmed vulnerability → owner assigned
 → patch merged → artifact digest built
 → deployment observed → regression test re-executed
 → fix verified on intended build
```

If retesting is blocked by WAF/fixtures, the status is **FIX_PENDING_VERIFICATION**, not `VERIFIED`. Fix-time KPIs must include verification wait time if the metric name claims verified fixes; if measuring only "time to merge," name it differently.

### 9.7. Latency and Overhead

Measure p95 for **clearly scoped lanes**:

- PR SAST lint/scan, possibly sharing commits with build.
- CodeQL extraction if an appropriate build mode is needed.
- Nightly/release authenticated DAST lane.
- Review queue processing (not counted as pipeline time).

Do not sum durations of two parallel jobs to estimate the critical path. A 26-minute PR gate may be acceptable against a 22-minute baseline and 30-minute budget, but if it pushes developers to routinely bypass the gate, you have an adoption problem to fix.

### 9.8. Measurable Guardrails

Set appropriate zero-tolerance criteria:

- Zero active DAST requests outside approved scope (verified via egress/trace logs).
- Zero production secrets/PII in shared raw exports.
- Zero new **critical verified positive cases** missed due to rule regressions if gated.
- Zero scanner-induced state changes outside approved fixtures.
- Zero pipeline passes when mandatory evidence is missing.

Zero events over a period **does not guarantee zero risk**; prove logging/telemetry is sufficient to observe such events if they occurred. "0 incidents" without detection mechanisms is weak evidence.

## 10. Drafting the Pilot Charter Before Starting

### 10.1. What Fields Does a One-Page Charter Need?

```yaml
# INTERNAL TEMPLATE, not CI/ZAP/Semgrep configuration.
pilot_id: "PILOT-ORDERS-01"
application: "orders-api"
chapter_goal: "Evaluate SAST and DAST integration for representative API"
scope:
  repository_ref: "<approved-repo>"
  source_revision_policy: "immutable-commit-per-run"
  stage_environment_ref: "<isolated-staging>"
  allowed_routes_ref: "<approved-route-matrix>"
  test_identities: ["alice-lab", "bob-lab"]
  test_data: "synthetic-only"
  excluded_actions: ["payment", "real-user-data", "production-active-scan"]
owners:
  executive_sponsor: "<sponsor>"
  application_owner: "<app-owner>"
  security_owner: "<security-owner>"
  ci_platform_owner: "<platform-owner>"
  test_data_owner: "<fixture-owner>"
timeline: "8 weeks including baseline and decision"
baseline_ref: "<reviewed-baseline>"
kpis:
  evaluated_dast_cases: ">=27/30 for 3 consecutive valid runs"
  valid_run_ratio: ">=18/20 scheduled runs"
  golden_sast_recall: ">=9/10 positive cases"
  max_golden_sast_fp: "<=3/20 negative cases"
guardrails:
  no_scope_violation: true
  no_critical_new_fn: true
  mandatory_critical_cases_evaluated: true
  restrict_raw_evidence: true
decisions:
  checkpoint_week: [2, 4, 6, 8]
  final_approvers: ["<security-owner>", "<app-owner>"]
```

**Note:** this template illustrates how to write a charter; it **does not grant approval or authorize running scanners**. Limits and thresholds must be genuinely agreed upon by owners. A YAML containing a staging path does not prove that environment is isolated, uses synthetic data, or has authorized access.

### 10.2. Explicitly Stating What Is Out of Scope

Example of a bounded pilot:

| In Scope | Out of Scope |
| --- | --- |
| Java/Spring source of orders-api | Frontend and non-orders-api services |
| Reviewed Semgrep/CodeQL rules/query packs | Arbitrary third-party rules |
| Staging order read APIs | Production customer orders |
| Synthetic Alice/Bob and ORDER-A/B | Real users/PII/transactions |
| Passive DAST and approved targeted active checks | Load testing, brute force, broad crawling |
| Security fixes/retests on exact builds | Enterprise-wide compliance claims |

A clearly scoped pilot enables **honest measurement**; throwing everything into scope usually leads to missing owners, missing oracles, and indefensible decisions.

### 10.3. Pilot Exit Criteria Differ from Backlog Completion

You do not need every minor finding fixed within 8 weeks to prove the pipeline works. However, you do need:

- Critical findings triaged, assigned owners, and handled per risk policy.
- Critical regressions gated from release as required.
- Accurate retest capability on patched builds.
- Unknowns/accepted risks listed with approvers, expiry, and rationale.
- Transparent reporting of DAST/SAST validity.

**Failing remediation KPIs** even when the integration runs can still result in a **REVISE** verdict for the pilot, rather than a completed success.

## 11. 8-Week Roadmap: From Preflight to Scaling Decision

### 11.1. Phasing Principles

An illustrative timeline adjustable by team/size:

| Phase | Timeframe | Objective | Exit Evidence |
| --- | --- | --- | --- |
| **0 – Eligibility** | Pre-week 1 | Scope, hard gates, owners, budget, data | Charter and approvals |
| **1 – Baseline** | Weeks 1–2 | Source/CI/staging inventory, current metrics | Baseline manifest, missing gaps |
| **2 – SAST shadow** | Week 3 | Valid Semgrep + CodeQL analysis, no PR blocking yet | Reports, extraction, 1st triage |
| **3 – SAST calibration** | Week 4 | Rulepacks, suppressions, golden corpus | Per-case TP/FP/FN, rollback |
| **4 – DAST preflight** | Week 5 | Test identities, fixtures, WAF/network, API matrix | Owner/negative controls, readiness |
| **5 – DAST observe** | Week 6 | Approved ZAP passive/targeted active, events/evidence | Planned vs valid coverage, raw refs |
| **6 – Gates & coaching** | Week 7 | Staged enforcement, runbooks, maintainer rehearsal | Gate fault tests, owner sign-off |
| **7 – Evaluate & decide** | Week 8 | Scorecard/retro, expand/revise decision | Signed decision record |

Do not force an eight-week schedule by skipping preflight: if week 5 lacks valid test identities/environments, mark DAST **INCOMPLETE** and adjust the plan. A pilot adds value when it **pinpoints exact blockers** and how to fix them.

### 11.2. Weeks 1–2: Inventory and Baseline

Tasks:

1. Verify repository/language/build, application owner, and CI workflows.
2. Record source/build provenance, deployed artifact identity, and environment diagram.
3. Inventory endpoints, methods, API versions, roles, and WAF/CDN/gateway paths.
4. Inventory synthetic fixtures/test identities and reset procedures.
5. Select weakness families and critical regression cases from the threat model.
6. Measure current pipeline duration and review effort.
7. Set up a restricted raw report store and schema manifest.
8. Lock the target matrix/case IDs **before** calculating coverage.

**Output:** a baseline with sufficient references for later comparison. If DAST cannot run yet, report `DAST_BASELINE_NOT_ESTABLISHED` rather than filling in zeros.

### 11.3. Week 3: SAST in Observation Mode

The goal is not to block every PR immediately. The team must understand:

- Which Semgrep rulepacks loaded, and which files and exceptions the parser handled.
- Whether the CodeQL database/extraction covers Java/Spring modules.
- What source/sink context, severity, and confidence findings contain.
- Which findings share duplicate root causes across rules/tools.
- What alert volume reviewers can realistically handle within budget.
- Whether raw JSON/SARIF is stored with proper permissions and versioning.

**Exit:** at least one sufficiently valid run, a triaged subset of cases, and owners/next actions for critical vulnerabilities. Do not use "0 alerts generated" as an exit criterion before verifying source coverage.

### 11.4. Week 4: Calibrating Rules and Triage Workflow

- Use **positive and hard-negative** fixtures for modified rules/queries.
- Record reviewer decisions: TP, FP, accepted risk, duplicate, unknown.
- Add suppressions with rationale, owner, and expiry without deleting raw evidence.
- Inspect per-case regressions, especially dropped critical positives.
- Trial quality gates in **report-only/shadow mode** first.
- Align on owner response times and finding reopening rules.

**Exit:** baseline v1 and the candidate rulepack are both measured on the **same validated corpus**, with no gate reporting PASS when reports are missing.

### 11.5. Week 5: Making DAST Meaningful Before Running Active Scans

This is where teams most often cut corners. Prepare:

```text
Verified deployment image digest D
  → app health/readiness + downstream DB
  → synthetic ORDER-A/B seed committed
  → Alice/Bob test identity with role/tenant canary
  → GET own-order positive controls
  → approved routes/methods/scope
  → network/WAF/origin reachability
  → safe scan profile and stop policy
```

If a WAF blocks the runner, do not bypass policy. Work with the WAF/platform owner to establish an **approved staging-only lane** or adequately protected isolated origin lab. Record the exact APIs not yet tested.

### 11.6. Week 6: DAST Observation and Calibration

A low-risk strategy:

- Start with **passive observation** over valid API traffic.
- Measure route and operation/case coverage using the **planned denominator**, not crawler counts.
- Inspect response status, Content-Type, schema, and origin source.
- Where authorized, run **targeted active checks** on safe fixtures with rate/stop limits.
- Collect raw ZAP reports and request history in a restricted store.
- Link findings to app build, route, role, parameter, and reviewer disposition.
- Verify postflight app health, DB/queue side effects, and cleanup.

**Exit:** a DAST validity/coverage report showing what the scanner actually attempted and what remains missing. DAST may find zero alerts yet still achieve **testing confidence** when conditions are valid.

### 11.7. Week 7: Testing the Quality Gate Itself

Before enforcing, inject several **fault-injection cases in an authorized lab**:

| Failure Injection | Mandatory Gate Outcome |
| --- | --- |
| Broken Semgrep config or empty scan target | INCOMPLETE, never PASS |
| CodeQL database missing a required module | INCOMPLETE |
| Deployment image digest differs from expected build | INCOMPLETE/BLOCK per policy |
| Auth canary receives 200 HTML login | INCOMPLETE |
| Positive fixture GET returns 404 | INCOMPLETE |
| WAF challenges a required route | INCOMPLETE |
| ZAP report JSON missing/corrupted | INCOMPLETE |
| One confirmed critical finding | BLOCK or approved exception |
| Cleanup fails | Operational gate per policy, owner resolves |

Only after the gate handles these failures properly should you consider **enforcing high-confidence conditions**. Do not block PRs over dozens of unreviewed findings or because testers lack access to staging.

### 11.8. Week 8: Evidence-Based Decision

The team presents:

1. KPI scorecard with baseline, observed, target, n, and confidence.
2. Confirmed findings, false positives, unresolved items, duplicates, and accepted risks.
3. Coverage/module/route gaps and invalid runs.
4. Impact on CI latency, cost, flakiness, and triage effort.
5. Fault-injection results and rollback rehearsal.
6. Developer/operator usability assessment.
7. Hard guardrails, incidents, and unresolved approvals.
8. Recommendation to expand, revise/pause, or stop with owner and deadline.

If targets were missed, **concrete lessons and an improvement plan are still valuable**; never paint the scorecard green to call it a success.

## 12. SAST Pilot Work: Semgrep and CodeQL

### 12.1. Dividing Roles Between Tools by Question

| Tool | Role in Pilot | Validity Evidence |
| --- | --- | --- |
| **Semgrep** | Fast pattern/ruleset code checks, PR feedback | Exact source revision, loaded rules, parsed files, errors/exclusions |
| **CodeQL** | Queries and data-flow analysis for supported languages | Database/extraction build, modules, query pack, result validity |
| **Developer tests** | Verify framework semantics and fix regressions | Oracles, unit/integration results, build identity |
| **Reviewer** | Distinguish TP/FP/unknown, risk level | Evidence/source path and owned decision |

No single tool guarantees **every vulnerability** in a codebase is found. SAST is one layer of evidence, complemented by runtime controls and review.

### 12.2. Semgrep Checkpoints

A CLI trial on authorized source, syntax **for illustration**:

```bash
semgrep scan \
  --config ./security/semgrep-rules \
  --json \
  --output semgrep-results.json \
  ./src
```

In a real pipeline, pin/record engine version, rulepack digest, and paths; verify options against your installed version. Do not just read the output file:

- Were there parse errors, missing files, or unintended exclusions?
- Did the ruleset include expected rules?
- Does the JSON output have enough source/context for triage?
- Was dynamic/generated code skipped? Is that within scope?
- Are exceptions hiding alerts without reviewer approval?
- Did an adapter silently turn a tool error into 0 findings?

**The first KPI** is usually *valid SAST source coverage* and findings triaged with evidence, not running as many rules as possible.

### 12.3. CodeQL Checkpoints

For Java/Spring or compiled stacks, CodeQL databases generally depend on how the source is built/captured. The pilot needs:

```text
Source commit C
  → build mode + dependency/toolchain
  → CodeQL database creation/extraction
  → expected modules/source roots validation
  → approved query pack execution
  → SARIF/raw result + diagnostics
  → reviewer triage / case-level matching
```

An empty query SARIF on a database missing modules **is not a true negative**. If code changes after the database build, those results must not be attached as evidence for the new commit.

### 12.4. Selecting Rule/Query Sets by Threat Model

You do not need to enable every rule severity on day one. Prioritize:

- SQL injection and unsafe string construction on critical database paths;
- command/file/process operations if used by the stack;
- output encoding and XSS contexts when HTML/templating exists;
- secret handling across authorized source;
- authorization patterns/risky repository access for review;
- regression cases that previously caused incidents.

**Do not confuse a rule existing with a detector proving every case**: business logic/BOLA requires separate oracles. Start with an appropriate subset, then expand as FP/FN and effort are measured.

### 12.5. Use a Verified Corpus Instead of Alert Counts

To measure ruleset improvements:

```text
Corpus:
  10 confirmed positive cases
  20 confirmed negative/hard-negative cases

Baseline:
  TP=7, FN=3, FP=5, TN=15

Candidate:
  TP=9, FN=1, FP=3, TN=17

Evaluation:
  same corpus + rules matching policy
  no new critical FN
  positive/negative labels independently reviewed
```

Looking only at raw alerts, a rule might drop alerts because of ignored files or suppressions. **Case-level TP/FP/FN/TN** and source validity answer whether the detector actually improved.

### 12.6. Separating Detection from Triage

A finding may be:

1. Detected by both Semgrep and CodeQL (duplicate root cause).
2. A **true vulnerability** in source that is not yet reachable in staging.
3. A **false positive** because a wrapper already enforces permissions.
4. An **unresolved hypothesis** needing source/runtime evidence.
5. An **accepted risk** with approver/expiry, not an FP.

Measure **volume**, **unique root causes**, **case-level detection**, and **triage time** separately. The pilot should not set an "alert reduction" goal that incentivizes deleting rules.

## 13. DAST Pilot Work: OWASP ZAP and API Oracles

### 13.1. DAST Requires a Verifiable Runtime

A valid ZAP scan must verify:

```mermaid
flowchart TD
    A["Approved staging target"] --> B{"Observed build matches?"}
    B -->|"No"| X["TARGET_INVALID"]
    B -->|"Yes"| C{"App + dependencies healthy?"}
    C -->|"No"| Y["ENVIRONMENT_INVALID"]
    C -->|"Yes"| D{"Synthetic fixtures committed?"}
    D -->|"No"| Z["FIXTURE_INVALID"]
    D -->|"Yes"| E{"Test role/session canaries valid?"}
    E -->|"No"| W["AUTH_INVALID"]
    E -->|"Yes"| F{"Approved scope/traffic and origin reachability?"}
    F -->|"No"| V["NETWORK / WAF / SCOPE_INCOMPLETE"]
    F -->|"Yes"| G["Run safe passive/targeted checks"]
    G --> H["Validate per-case responses, findings and cleanup"]
```

Do not treat `ZAP exit code 0` or `HTTP 200` as a *business oracle*. ZAP might just receive a login HTML page or WAF block page and still emit a report with zero alerts.

### 13.2. A DAST Target Matrix for orders-api

| Case | Actor | Method + Route | Fixture | Security Hypothesis |
| --- | --- | --- | --- | --- |
| D-01 | Guest | GET `/api/catalog` | Synthetic catalog | Public baseline + passive checks |
| D-02 | Alice/customer | GET `/api/me` | Test identity Alice | Auth canary |
| D-03 | Bob/customer | GET `/api/me` | Test identity Bob | Auth canary |
| D-04 | Alice/customer | GET `/api/orders/ORDER-A` | Owned ORDER-A | Positive owner control |
| D-05 | Bob/customer | GET `/api/orders/ORDER-B` | Owned ORDER-B | Positive owner control |
| D-06 | Bob/customer | GET `/api/orders/ORDER-A` | Alice owns A | Horizontal authorization |
| D-07 | Alice/customer | GET `/api/orders/ORDER-B` | Bob owns B | Horizontal authorization |
| D-08 | Alice/customer | GET `/api/orders` | A and B exist | List filtering |
| D-09 | Bob/customer | GET `/api/orders` | A and B exist | List filtering |
| D-10 | Test actor | Approved validation route | Safe synthetic input | Input validation under scope |

These are **10 illustrative cases** out of a 30-case plan, not a full API inventory. For object authorization, Bob receiving 403/404 is only meaningful if Alice can read A and Bob can read B. If a WAF blocks all of Bob's requests, **the negative control was not tested**.

### 13.3. Passive and Active DAST Are Not the Same

- **Passive checks** inspect already-captured HTTP messages; they do not prove every route was called.
- **Active checks** generate requests/payloads per scan profile and can mutate state; they require explicit permission and safe test state.
- **Business authorization checks** require principal/object relationships and do not happen automatically just because the ZAP crawler sees an ID.

The pilot should separate **lanes**: fast PR SAST, approved release/nightly passive DAST, and dedicated targeted security regressions. Never run active scanners against production or out-of-scope hosts just to hit a coverage KPI.

### 13.4. Managing WAFs and Identity

If staging sits behind a WAF/SSO:

1. Measure a legitimate canary request through the edge.
2. Correlate WAF events and origin logs to confirm requests reach the app.
3. Do not equate a WAF 403 with a server authorization denial.
4. If the edge blocks the scanner, record **EDGE_BLOCKED/INCOMPLETE**.
5. Work with the WAF owner to set up an **approved isolated staging origin** or narrowly time-boxed policy test with rollback.
6. Do not rotate IPs, spoof fingerprints, or inject client-supplied headers to bypass production controls.

A WAF enforcing its policy may be working properly, yet **application DAST still has a coverage gap**. Both outcomes must be reported separately.

### 13.5. What Makes a Case "Tested"?

Example D-06, Bob reading Alice's ORDER-A:

```text
Scope / build match: PASS
Health / fixture: PASS
Alice GET ORDER-A: 200 JSON owner=Alice
Bob GET ORDER-B: 200 JSON owner=Bob
Bob auth canary: 200 JSON subject=Bob
Bob GET ORDER-A: 403 or 404 per approved contract
No Alice data in response; no unintended side effect
Origin path attribution: VERIFIED

Case security outcome: PASS in this scenario
```

If Bob receives 200 HTML login, mark **AUTH_CONTEXT_INVALID**, not PASS. If Bob receives 200 JSON containing Alice's data, that is likely a **confirmed BOLA** with full evidence. If ORDER-A does not exist, do not treat 404 as an authorization PASS.

### 13.6. Scanner Coverage Differs from Test Coverage

A run with 4,000 HTTP messages that evaluates only 18/30 planned cases may be missing:

- authenticated paths;
- route/method/version combinations;
- fixture state;
- intended active checks;
- data flow/origin reachability;
- authorization relationships.

**The denominator must be approved planned cases.** Do not use request counts or alert counts as security coverage metrics. On the dashboard, report *attempted*, *origin-reached*, *valid*, *security-evaluated*, and *not-tested* separately.

## 14. Designing CI/CD from Pilot to Production Operations

### 14.1. A Verifiable Dependency Flow

```mermaid
flowchart TD
    A["Trusted checkout: source commit C"] --> B["Semgrep source analysis"]
    A --> C["CodeQL database / extraction"]
    A --> D["Build artifact digest D"]
    C --> E["CodeQL queries + validity"]
    D --> F["Deploy D to isolated staging"]
    F --> G["Observed digest + health check"]
    G --> H["Seed fixtures + auth test identities"]
    H --> I["Scope / origin / role / fixture canaries"]
    I --> J{"Preflight valid?"}
    J -->|"No"| K["INCOMPLETE, skip active checks"]
    J -->|"Yes"| L["Approved ZAP / API security regressions"]
    L --> M["Postflight / cleanup"]
    K --> M
    B --> N["Trusted evidence / policy evaluator"]
    E --> N
    M --> N
    N --> O["PASS / WARN / BLOCK / INCOMPLETE"]
```

This is a conceptual structure, not pipeline syntax for a specific CI provider. Parallel branches can be optimized, but DAST must never run **before deployment/fixture/auth preconditions are validated**.

### 14.2. Placing Blocks According to Confidence

| Phase | Trigger | Behavior | Why |
| --- | --- | --- | --- |
| Observe | PR/CI | Report results, do not block on rule noise | Collect baseline/triage |
| Validate | PR/release | Block if scanner config is missing/invalid | Prevent "no scan = green" |
| Targeted enforce | PR/release | Block confirmed critical regressions per policy | High confidence with clear owners |
| Nightly DAST | Schedule/staging | Run approved scope, issue/triage, report validity | Avoid slowing every PR |
| Release-candidate DAST | Release gate | Required critical cases must have evidence | Protect release decisions |
| Expand | New service | Onboard per standard + calibrate per stack | Avoid copying blind thresholds |

Do not immediately turn on "block all high-severity alerts" before false-positive triage and exceptions work. Conversely, running in shadow **must not hide confirmed critical issues**: they still need owners and risk decisions per policy.

### 14.3. Separating Execution, Validity, Findings, and Policy

```text
Execution:
  COMPLETED / FAILED / TIMEOUT / CANCELLED

Validity:
  VALID / PARTIAL / INVALID_BUILD / INVALID_AUTH
  / INVALID_FIXTURE / INVALID_SCOPE / INVALID_ANALYSIS

Findings:
  CONFIRMED / NEEDS_REVIEW / FALSE_POSITIVE
  / ACCEPTED_RISK / DUPLICATE / NOT_TESTED

Policy:
  PASS / WARN / BLOCK / INCOMPLETE
```

A ZAP run with **COMPLETED execution** but **PARTIAL validity** because a WAF blocked a critical route must yield **INCOMPLETE** on the overall security gate for mandatory scope. A missing Semgrep JSON due to a parser crash must likewise never turn into "0 alerts."

### 14.4. Pseudocode for a Trusted Gate

```text
evidence = collect_from_trusted_jobs()
reasons = []

if missing_required_report_or_invalid_schema:
    reasons += ["EVIDENCE_MISSING"]
if source_commit_or_image_digest_mismatch:
    reasons += ["PROVENANCE_MISMATCH"]
if missing_required_sast_modules_or_rules:
    reasons += ["SAST_COVERAGE_INCOMPLETE"]
if invalid_auth_or_fixture_or_origin_preflight:
    reasons += ["DAST_PRECONDITION_INVALID"]
if required_critical_dast_targets_not_evaluated:
    reasons += ["CRITICAL_DAST_COVERAGE_GAP"]
if unapproved_target_or_active_method_detected:
    reasons += ["SCOPE_VIOLATION"]
if confirmed_critical_finding_without_valid_exception:
    reasons += ["CRITICAL_SECURITY_RISK"]
if cleanup_or_resource_reconciliation_failed:
    reasons += ["CLEANUP_INCOMPLETE"]

decision = approved_policy_evaluate_all(reasons, reviewed_findings)
publish(decision, reasons, covered_scope, evidence_references)
```

**Illustrative pseudocode**, not a policy engine. Conditions must be checked **independently and completely**, avoiding `if/else` chains that suppress a serious failure just because another error appeared earlier. Precedence between `BLOCK`, `INCOMPLETE`, and exceptions must be approved by security/release owners. Never allow untrusted PRs to alter labels, targets, thresholds, or approvals to self-pass.

### 14.5. Handling Skipped Upstream Jobs in Gates

Many CI platforms **skip downstream jobs when a dependency fails**. If the gate aggregator job is also skipped, the dashboard might look green due to a missing decision. Design the collector/final job using platform mechanisms to:

- read statuses of required jobs even when FAILED/SKIPPED/CANCELLED;
- record reason codes and exact manifests;
- block release promotion when the gate has not reached a decision;
- test failure injection in staging/lab repos;
- still preserve useful partial findings/diagnostics;
- ensure best-effort cleanup along with TTL watchdogs if a runner is killed.

Do not write "gate still runs on failure" and assume it works; **test real failure cases in the lab**.

### 14.6. Versioning and Provenance Across Jobs

Every raw report should record:

```text
pilot_id
ci_run_id
source_commit
build_artifact_digest
deployed_observed_digest (for DAST)
scanner_name + engine_version
ruleset/querypack/add-on/scanplan digest
corpus/target_matrix_version
scope_approval_reference
start/end timestamps + execution status
raw_report_hash + restricted evidence reference
```

Never pair "latest Semgrep report" from commit C1 with "latest ZAP report" from an image built from C2 to judge release quality. **Integrity and shared provenance** matter more than displaying three tool logos on a dashboard.

### 14.7. CI Permissions and Test Data

- Untrusted PRs must not have production secrets and must not choose scan targets.
- SAST PR jobs need only read access to source and reviewed rules.
- Deployment test jobs use scoped staging credentials, never full cluster-admin.
- Test identities are short-lived, with rotation/revocation per policy.
- ZAP runners are egress-restricted to the approved host/method scope at the infrastructure layer where possible.
- Raw proxy history may contain cookies/Authorization/PII; store it restricted, and feed only sanitized derived summaries to dashboards.
- Fixture cleanup deletes only **run-owned** resources, backed by an orphan ledger and TTL.

A pilot report that leaks tokens or exposes production origins is a **guardrail failure**, regardless of high precision/recall.

## 15. From Findings to Measurable Remediation

### 15.1. A Finding Does Not Automatically Become Actionable Backlog

Workflow:

```mermaid
flowchart TD
    A["Raw finding from Semgrep/CodeQL/ZAP"] --> B["Normalize + link run/case evidence"]
    B --> C{"Sufficient source/runtime context?"}
    C -->|"No"| D["NEEDS_REVIEW / collect evidence"]
    C -->|"Yes"| E{"Reviewer confirms hypothesis?"}
    E -->|"False positive"| F["Record FP + rule feedback"]
    E -->|"Duplicate"| G["Link parent root cause"]
    E -->|"Confirmed"| H["Assess impact + assign owner"]
    E -->|"Unresolved"| D
    H --> I["Fix or approved risk decision"]
    I --> J["Build/deploy fix + regression test"]
    J --> K{"Fix verified on correct build?"}
    K -->|"No"| L["Reopen / pending verification"]
    K -->|"Yes"| M["VERIFIED_FIX + close"]
```

Triage needs minimum evidence:

- file/line/source→sink or method/path/role/fixture;
- root cause hypothesis and counter-evidence;
- source/build/scan config identity;
- reviewer, confidence, impact, owner;
- raw restricted reference and sanitized summary;
- conclusion: TP/FP/duplicate/accepted risk/unknown;
- next action and retest requirement.

### 15.2. Separating Severity from Confidence

A finding with **high potential impact** but weak evidence may warrant early investigation; do not automatically call it confirmed critical. An easily reproducible finding with low impact must still be recorded at its true threat-model severity. Tools can assign initial severity/confidence; **owners/reviewers** must reconcile with business context.

### 15.3. Do Not Set a "Fix All Findings" KPI

Because:

- raw alerts contain false positives, duplicates, and unresolved items;
- severities are uneven;
- some findings have time-bound risk acceptance;
- alert counts can rise when coverage improves;
- mass-closing tickets does not prove remediation.

Instead, use KPIs such as:

```text
Confirmed high-risk findings assigned within approved SLA
Percentage of fixes with verification on deployed artifact
Median/p90 time-to-actionable triage
Median/p90 confirmed-to-verified fix time
Unknown/unreviewed backlog with explicit aging
Critical regressions blocked by trusted gate
```

Specify denominators, cohorts, and time windows. A finding not yet past its due date should not be labeled "fix overdue" simply because it belongs to the pilot pipeline.

### 15.4. KPIs Must Not Incentivize Hiding False Negatives

A rulepack emitting **few FPs** might please reviewers while missing real vulnerabilities. Golden corpora need both positives and hard negatives; measure **recall and precision together**. For BOLA/business logic, supplement with positive/negative authorization regressions because generic scanners cannot infer ownership contracts.

### 15.5. Turning Lessons Learned into Owned Backlog

Example table:

| Pilot Finding | Owner | Action | Completion Evidence |
| --- | --- | --- | --- |
| CodeQL missed module `billing-shared` | Build/platform | Fix extraction + module manifest | Database includes all required roots |
| ZAP hit HTML login | App/test identity | Fix session harness | `/api/me` matches role/tenant |
| WAF blocked staging scanner | WAF/platform | Create approved isolated test lane | Origin canary + WAF policy evidence |
| Semgrep misflagged JDBC bind | Security tooling | Hard negative + rule review | FP case gone, critical recall preserved |
| Findings lacked assignees | Engineering lead | Establish routing/RACI | Measurable assignment SLA |
| Fixes merged without retest | Release owner | Link verified build + tests | Recorded verified-fix state |

**Do not mix infrastructure improvement backlogs with confirmed vulnerabilities** in a way that loses priority. Both categories need accountable owners and review dates.

## 16. Responsibility Assignment and Pilot Costing

### 16.1. Simplified RACI

**R** (Responsible), **A** (Accountable), **C** (Consulted), and **I** (Informed) are used in this illustrative table:

| Activity | App owner | Security | CI/platform | WAF/test-data | Sponsor |
| --- | --- | --- | --- | --- | --- |
| Select service/scope | R | C | C | C | **A** |
| Threat model + critical cases | R | **A** | I | C | I |
| Semgrep/CodeQL rule choice | C | **A/R** | R | I | I |
| Build/deploy provenance | C | C | **A/R** | I | I |
| Test identities/fixture setup | R | C | C | **A/R** | I |
| DAST scope/active approval | C | **A** | C | R/C | I |
| Finding adjudication | R | **A/R** | I | C | I |
| Remediation implementation | **A/R** | C | C | I | I |
| Quality gate implementation | C | **A** | R | C | I |
| Pilot go/no-go | R | R | C | C | **A** |

An organization may assign differently; the principle is **each decision has exactly one accountable owner**, implementers have authority to fix, and evidence reaches the right people. Do not leave "security owns all alerts" when developers understand the service and own code fixes.

### 16.2. Estimating Resources Before Picking a Service

A pilot charter should estimate:

- Engineering hours to integrate runners/rules and adjust builds.
- Security review/triage time for ambiguous findings.
- Platform time to set up staging, networking, secrets, and artifact storage.
- Test-data/identity effort: synthetic fixtures, auth canaries, reset/cleanup.
- CI runner minutes and licensing/tooling costs if applicable.
- Opportunity cost when developers wait on gates or handle false positives.
- Post-pilot maintenance: upgrades, rule tuning, exception reviews, evidence retention.

Do not conclude the program is free just because "Semgrep/ZAP are free." **Real costs usually lie in integration, triage, infrastructure, and operations.**

### 16.3. Measuring Effort Without Distorting Incentives

```text
PilotWeeklyOpsEffort =
  security_triage_hours
  + developer_reproduction_hours
  + CI/tooling_maintenance_hours
  + fixture/environment_recovery_hours
```

This is an **illustrative effort metric**, not currency or an ROI formula. When comparing pre- and post-pilot effort, record work scope and severity mix; if a major incident occurs the next week, rising effort does not automatically mean the scanner performed poorly.

### 16.4. Developer Adoption Is a Key Signal

Measure via operational drills:

- A maintainer can independently run SAST locally/in CI on exact source.
- A maintainer can read evidence/source→sink traces, not just severity labels.
- A maintainer understands false positive vs invalid test vs accepted risk.
- A maintainer can reproduce ZAP's authorized test context and verify positive controls.
- A maintainer knows how to request a valid exception and respects expiry.
- A maintainer knows how to stop a scan, collect logs, and roll back if impact occurs.

"Held a 2-hour workshop" is an **activity metric**; "3/4 maintainers completed a drill" is a more reliable **capability outcome**.

## 17. Post-Pilot Go / Revise / Pause / Stop Decisions

### 17.1. Beyond Binary Pass or Fail

| Decision | When Appropriate | Action |
| --- | --- | --- |
| **GO / EXPAND** | Hard guards met, metrics backed by evidence, maintainers self-sufficient, gaps non-critical | Controlled expansion to similar-stack services |
| **REVISE / EXTEND** | Shows value, but some targets missed or n too low | Fix fixtures, scanner plans, metrics, and measure further |
| **PAUSE** | Missing permissions/staging, unclear scope, data exposure, or telemetry lost | Pause risky parts, resolve prerequisites |
| **STOP / ROLLBACK** | Hard guardrail violated, system impact, secret leak, untrusted gate | Disable/roll back new components, investigate, remediate |

**Do not equate STOP on the pilot with stopping all security work**: confirmed remediations and existing controls must still proceed. STOP here halts unsafe rollouts or scan modes.

### 17.2. GO Criteria Must Simultaneously Have Evidence

Example requirement set:

1. Zero scope/data/privilege incidents within observed scope.
2. Required critical SAST/DAST cases show validity and no-new-FN per policy.
3. K1/K2 coverage and valid-run targets met, or bounded approved exceptions exist.
4. Triage/fix KPIs did not degrade significantly after adjusting for case mix.
5. PR/release latency remains within agreed budget.
6. Tool failures/missing reports produce INCOMPLETE or BLOCK, never PASS.
7. Raw evidence is protected, and retention/cleanup work.
8. Maintainers can operate without relying on a single "hero."
9. Residual backlog/risks have assigned teams.
10. Decision record is signed by authorized owners.

**GO does not mean every vulnerability is fixed or the app is completely secure.** It means **the piloted workflow is reliable enough to expand within similar scope**.

### 17.3. When KPIs Conflict

Scenario:

```text
Golden SAST recall: 70% → 90% (better)
PR SAST p95: 22 → 38 minutes (over budget)
Critical new FN: 0
Developer triage effort: 10 → 12 hours/week
```

Do not pick "PASS" solely because recall rose. The right verdict may be **REVISE**: optimize caching/parallelism legitimately, eliminate duplicates, adjust CI lane placement, or run targeted queries in PRs—while re-verifying recall on the corpus. Never simply disable rules to cut runtime if critical cases are lost.

### 17.4. When Metrics Pass but Evidence Is Missing

Suppose the dashboard shows:

```text
DAST coverage: 30/30 (claimed)
ZAP raw report: exists
Auth canary: missing
Observed deployment digest: unknown
WAF/origin attribution: unknown
```

This is **INCOMPLETE**, not GO. The 30/30 number only holds value when each case is valid on the exact build and route. Fix the metric collector/preflight and re-evaluate.

### 17.5. Sample Decision Record

```yaml
# SAMPLE INTERNAL DECISION RECORD
pilot: "PILOT-ORDERS-01"
decision_date: "<actual-date>"
decision: "GO | REVISE | PAUSE | STOP"
scope_evaluated: "<service-and-test-scope>"
source_build_range: "<verified-builds>"
metrics_ref: "<reviewed-scorecard>"
hard_guardrails_ref: "<guardrail-checks>"
unresolved_risks:
  - "<case-id / reason / owner / due-date>"
open_coverage_gaps:
  - "<target-id / why-not-tested / criticality>"
decision_rationale: "<evidence-grounded-explanation>"
expand_to: "<only-if-approved-next-target>"
rollback_plan_ref: "<approved-runbook>"
approved_by:
  - "<security-owner>"
  - "<engineering-or-release-owner>"
```

This document helps future teams understand why rollout expanded. Never retroactively edit baseline KPIs or delete failed runs to rationalize a decision.

### 17.6. GO Decisions Should Carry Post-Expansion Checks

When expanding:

- keep 1–2 weeks of **shadow mode on new services** to verify assumptions;
- re-test parser/language/extraction and auth/fixture compatibility;
- assign reviewers/owners for critical findings;
- monitor valid-run coverage, false-positive overhead, and p95 runtime;
- define stop/rollback triggers for the new service;
- copy only the **measurement contract structure**, never blindly copy **thresholds and active scan plans**.

## 18. End-to-End Scenario: Selecting orders-api and Defending the Decision

### 18.1. The First Meeting

Three proposals emerge:

- Product wants to start with **payments-core** due to high-risk data.
- Platform wants **catalog API** because its staging/CI are spotless.
- Security wants **orders-api** because it has authentication, a database, BOLA controls, and source flows to measure SAST/DAST.

Instead of voting by gut feeling, they walk through the **approved hard gates and rubric**. Payments-core fails staging/data requirements so it cannot be active-tested yet; catalog scores 91/100 but scores only 3/5 on representativeness for authenticated APIs. Orders-api scores 85/100, 5/5 representativeness, and passes all permission/staging checks, so it is selected.

### 18.2. Remaining Work Even After Picking a Candidate

Selection **does not mean the environment is ready**. The team records:

```text
App owner: team-orders
Security owner: appsec-pilot
Platform owner: dev-platform
Target: isolated orders staging
Roles: Alice/customer, Bob/customer, admin if explicitly approved
Fixtures: synthetic ORDER-A and ORDER-B
Source/build: immutable commit and image digest
WAF: staging policy and owner required
Scan plan: Semgrep/CodeQL + ZAP approved target matrix
Baseline: 2 weeks and all scheduled run outcomes
Critical regression cases: business-auth and data access
```

Owners and names here are hypothetical. In a real organization, record **real team names/channels and authorized approvers**.

### 18.3. Baseline Findings Change the Plan

In week 2, the team observes:

```text
CodeQL:
  Build passed
  Extraction covers 3 of 4 expected Java modules
  Validity: INCOMPLETE

ZAP:
  Process success and report created
  18/30 security cases evaluated
  12 protected cases fail auth or WAF origin-reachability
  Validity: PARTIAL

Semgrep:
  Rules load, files parsed
  14 alerts, 5 awaiting reviewer
  Validity: VALID for declared source scope
```

This is a **useful baseline result**: it pinpoints exact fixes needed in extraction and DAST preflight. Do not claim CodeQL "found zero bugs in the fourth module" or ZAP showed "12 safe cases due to zero alerts."

### 18.4. Weeks 3–4: Quality Is Not Just Fewer Alerts

The team fixes CodeQL extraction, versions the query pack, and adds hard negatives for a Semgrep rule misflagging JDBC parameter binding. The golden corpus is verified by reviewers:

```text
10 positives + 20 negatives
Old: TP=7, FN=3, FP=5, TN=15
New: TP=9, FN=1, FP=3, TN=17
```

The lead does not claim "application vulnerabilities dropped by 40%." They can only state **detector performance improved on this corpus**, with explicit counts and uncertainty. An actual vulnerability is marked FIXED only after patching and testing on a new build.

### 18.5. Weeks 5–6: WAF Blocks the ZAP Canary

In staging, Alice's GET ORDER-A through the scan hostname receives a 200 HTML "browser verification" page instead of JSON. ZAP still finishes and emits 0 alerts.

Under the old habit: "No high alerts → PASS." Under the pilot plan, the correct logic is:

```text
Execution: COMPLETED
Network endpoint: reachable
WAF challenge: observed
Business positive oracle: FAILED
Origin security evaluated: NOT_EVALUATED for affected cases
Final: INCOMPLETE, coordinate WAF/platform owner
```

The team works with the WAF owner to establish an **approved staging test lane**, rather than spoofing traffic to bypass production WAFs. After testing against the true origin/roles and data, they reach 28/30 valid cases; the two remaining cases are categorized and reviewed by criticality.

### 18.6. Week 7: Testing the Quality Gate Itself

In an authorized repo/lab, the team intentionally injects:

- A missing SARIF file.
- A wrong image digest.
- A 200 HTML login response.
- A nonexistent `ORDER-A` fixture.
- A confirmed critical regression test case.

Results:

| Simulated Failure | Expected Result | Observed to Record |
| --- | --- | --- |
| Missing SARIF | INCOMPLETE | Gate does not pass without evidence |
| Wrong image digest | INCOMPLETE/BLOCK | Gate does not check the wrong build |
| HTML login | INCOMPLETE | Auth canary checks schema |
| Missing fixture | INCOMPLETE | No false authz PASS |
| Critical regression | BLOCK | Reviewer/exception workflow triggered |

There is no need to introduce vulnerabilities in production to prove the gate. Any vulnerable fixtures or patterns used must stay **in an isolated, controlled lab with cleanup**.

### 18.7. Week 8: Conditional Decision

If the scorecard meets most targets and the two unevaluated DAST cases are **low-risk optional** routes, owners can consider a **conditional GO** with a backlog, deadline, and monitoring. If those two cases are **critical authorization routes**, hard gates require completion before release; the verdict is **REVISE/INCOMPLETE**, never using 28/30 as an excuse to skip critical checks.

The conclusion must document **what was proven, what remains unproven, and all assumptions**. A quality pilot does not require everything to go smoothly; it requires **data good enough to decide the next step**.

## 19. Anti-Patterns That Create Fake Pilot Success

### 19.1. Picking the "Easiest to Turn Green" App

**Symptom:** service lacks authenticated routes/databases, trivial CI, picked solely for clean reports. **Problem:** fails to validate critical capabilities needed for business apps. **Fix:** make threat-model representativeness a public selection criterion and inspect sample flows upfront.

### 19.2. Picking the "Scariest" App

**Symptom:** production-only payment app lacking synthetic data and rollback, yet active scanning is demanded. **Problem:** lacks authorization and safe testing boundaries. **Fix:** separate source/architecture review phases, invest in a staging sandbox first, then bring it into a DAST pilot.

### 19.3. Using Raw Alert Counts as the Primary Outcome

**Symptom:** goal "cut Semgrep findings by 50%" without a labeled corpus. **Problem:** easily met via exclusions/suppressions while increasing false negatives. **Fix:** report corpus TP/FP/FN/TN, source coverage, triage effort, and verified fixes.

### 19.4. Failing to Freeze Test Scope and Denominators

**Symptom:** measured across 10 endpoints this month, shrunk to 5 next month while claiming higher coverage. **Problem:** selection/denominator drift. **Fix:** version the target matrix, log added/removed cases, and compare only paired scopes or disclose scope changes.

### 19.5. Running ZAP with an Invalid Session

**Symptom:** reports show 200 responses, mostly login HTML, 0 alerts. **Problem:** scanner never reached business flows. **Fix:** auth+fixture positive canaries, response schema/origin attribution, fail-closed gates, and runbooks.

### 19.6. Passing CodeQL Despite Missing Modules

**Symptom:** build succeeds, SARIF is empty, extraction skipped a module due to config. **Problem:** missing evidence treated as zero findings. **Fix:** expected module manifest, extraction validation, and INCOMPLETE status.

### 19.7. Blocking Every Alert Before a Triage Process Exists

**Symptom:** developers hit frequent false positives and try to disable scanners. **Problem:** weakens both adoption and detection capability. **Fix:** shadow mode, reviewer routing, suppression governance, targeted high-confidence gates, and measuring developer effort.

### 19.8. Concentrating All Decisions in One "Hero"

**Symptom:** only one person knows how to refresh tokens, read ZAP Contexts, fix extractors, and approve exceptions. **Problem:** unscalable and breaks when that person is away. **Fix:** runbooks, RACI, rehearsals, maintainer drills, and permission reviews.

### 19.9. Closing Findings When a PR Merges

**Symptom:** ticket marked Done before the patched build deploys or while a WAF masks reproduction. **Problem:** unverified remediation. **Fix:** build digests, deployment proof, owner-tracked regression tests, and `FIX_PENDING_VERIFICATION` state.

### 19.10. Setting Thresholds After Seeing Results

**Symptom:** seeing 80% recall, lowering the target to 78%; seeing 40-minute p95, raising the budget to 45. **Problem:** targets become circular validation. **Fix:** sign off baseline/targets before the pilot; policy changes require change records, rationales, and fresh evaluation.

### 19.11. Filtering Failed Runs Out of Dashboards

**Symptom:** "20/20 scans passed" after filtering out 10 timeouts and 5 fixture failures. **Problem:** artificially inflates the valid-run ratio. **Fix:** denominator is **scheduled required runs**; classify every outcome.

### 19.12. Claiming "Company-Wide Coverage"

**Symptom:** one Java service pilot PASSES, and identical rules/querypacks/DAST plans are copied onto Node, Go, desktop apps, and non-HTTP workers. **Problem:** detector support and test units differ. **Fix:** roll out by application archetype, re-check hard gates per service, calibrate per stack, and justify NOT_APPLICABLE explicitly.

## 20. Pilot Selection and Acceptance Exercises with Answers

All exercises use **hypothetical candidates, figures, and team names**. Explain not only the final verdict, but also **evidence sources, hard gates, and what cannot yet be concluded**. None require scanning real hosts or introducing flaws in live systems.

### Exercise 1 — Candidate Scores 92 Points Without Staging

A payment system scores 92/100 on the rubric with a strong sponsor and willing security team. However, it is production-only with live transactions and has no approved active-scan scope.

**Answer:** **NO-GO for an end-to-end active DAST pilot** despite the high score. Hard gates for authorization, staging, and data cannot be outweighed by scoring weights. You may begin authorized source review/SAST, invest in isolated staging and synthetic data, and re-evaluate later. Never point active scanners at production origins or use live payments just to meet KPIs.

### Exercise 2 — Choosing A or B?

Catalog API A scores 91/100, but its representativeness for authenticated APIs is 3/5. Orders API B scores 85/100, 5/5 representativeness, all hard gates PASS. The charter set a minimum representativeness of 4/5.

**Answer:** choose **B** for authenticated SAST/DAST and object authorization goals. A fails the pre-defined representativeness threshold. If the initial goal were merely a simple PR SAST pilot, A might fit **a different phase**; never change the goal after calculating scores.

### Exercise 3 — Calculating a Candidate Score

A candidate receives 0–5 scores of `4, 5, 3, 4, 5, 4, 3` across weights 15, 15, 20, 15, 15, 10, 10. Compute the total.

**Answer:**

```text
15*(4/5) = 12
15*(5/5) = 15
20*(3/5) = 12
15*(4/5) = 12
15*(5/5) = 15
10*(4/5) = 8
10*(3/5) = 6
TOTAL = 80/100
```

A score of 80 only ranks readiness. You must still verify all **hard gates** and charter representativeness thresholds.

### Exercise 4 — What Does 27/30 Coverage Mean?

ZAP validly evaluated 27/30 planned security cases. The remaining three were blocked by a WAF. A stakeholder says "we proved the app is 90% secure."

**Answer:** valid case coverage = 27/30 = **90% of planned cases**, **not 90% application security**. The three blocked cases are NOT_EVALUATED; if critical, they can force the release gate to INCOMPLETE even though the 90% improvement KPI was met.

### Exercise 5 — Request Count vs. Case Coverage

ZAP sent 4,000 HTTP requests and got 0 high alerts. The target matrix has 40 cases, of which only 12 were verified origin-reached with valid auth/fixtures and completed checks.

**Answer:** valid evaluated coverage = 12/40 = **30%**. The "0 high" report applies only to the evaluated subset under detector coverage; 28 cases remain inconclusive. Do not use 4,000 as the denominator, and do not grant PASS for full scope.

### Exercise 6 — Valid Run Rate

Out of 20 scheduled DAST runs, 17 were valid, 2 lacked test fixtures, and 1 timed out. The team calculates 17/17 "successful" runs.

**Answer:** valid-run rate = 17/20 = **85%**; misses the K2 target of 18/20. The two fixture failures and one timeout stay in the denominator; log reason codes for investigation rather than filtering them out.

### Exercise 7 — Insufficient Data (<20 Runs)

Over eight weeks, the team completed only 13 scheduled runs, with 12 valid. The original target required ≥18/20 within a 20-run window.

**Answer:** report observed **12/13 ≈ 92.31%**, but **the 18/20 target cannot yet be evaluated as defined**; never fabricate seven dummy runs. Propose extending the window or updating policy with a change record and owner approval while stating uncertainty.

### Exercise 8 — SAST Confusion Matrix

On 10 verified positives and 20 verified negatives, a rulepack yields TP=9, FN=1, FP=3, TN=17. Calculate precision, recall, and FPR.

**Answer:** precision = 9/(9+3)=**75%**; recall = 9/(9+1)=**90%**; FPR = 3/(3+17)=**15%**. A 30-case corpus is still small; report raw counts, validity, and per-critical-case outcomes.

### Exercise 9 — No Negative Labels

A benchmark has 12 positive cases and the scanner catches 10. The team claims 0% FPR because they saw no false positives.

**Answer:** recall = 10/12 ≈ **83.33%**. FPR is **undefined** because there are no negative cases. You need labeled hard negatives; never assume 0% FPR or 100% precision.

### Exercise 10 — Alerts Drop After Disabling a Path

Semgrep alerts drop from 80 to 15 after excluding `auth/`. The "reduce alerts" KPI passes.

**Answer:** this may reflect **loss of source coverage and increased FN**, not improvement. Audit exclusions, file manifests, and required critical cases; mark the result INCOMPLETE if a mandatory module is missing, and re-run on full source/ruleset. Never use alert count alone as a quality KPI.

### Exercise 11 — CodeQL Emits a Report While Missing a Module

CodeQL produces an empty SARIF with exit 0, but the database omits one of four required Java modules. A reviewer wants to score cases in the missing module as TN.

**Answer:** **EXTRACTION_INCOMPLETE**; those cases cannot be scored as detector TN/FN because they are **NOT_EVALUATED**. Fix the build/extraction, verify the module manifest, and re-run. Missing source evidence cannot be turned into security assurance.

### Exercise 12 — ZAP Returns 200 HTML Login

Test account Alice calls `GET /api/orders/ORDER-A` through ZAP and gets HTTP 200 with Content-Type HTML and title "Sign in"; Bob gets the same.

**Answer:** **AUTH_CONTEXT_INVALID/INCOMPLETE**. There is no positive business oracle; inspect sessions, redirect chains, roles/tenants, WAF/SSO, and fixtures. Do not mark DAST checks PASS or claim "zero findings" for application security.

### Exercise 13 — Median Triage Drops by Cherry-Picking Easy Cases

The baseline measured 40 cases across all severities. The pilot reviewed only the 8 easiest alerts and reported median triage time dropped from 5 days to 1 day.

**Answer:** **selection bias** prevents comparing the two groups. Document the sampling method, unresolved queue, and per-severity/root-cause mix. Measure on an equivalent cohort or use pre-defined stratified sampling; do not claim the KPI passed from an easy sample.

### Exercise 14 — Ticket Closed Without Retest

A developer merges a patch for a confirmed BOLA and moves the issue to "Done." The patched build has not deployed to staging, and ZAP still hits a WAF challenge.

**Answer:** **FIX_PENDING_VERIFICATION**. Do not count as a verified fix; require build artifact identity, deploying the exact digest, Alice/Bob canaries, and authorized regression checks in a valid environment. Merging a PR does not prove the vulnerability is fixed.

### Exercise 15 — False Positive or Accepted Risk?

A proven true finding is temporarily deferred by the business owner with a compensating control and expiry date. The team marks it as a false positive to lower FP counts.

**Answer:** misclassification. This is an approved **accepted risk**, not an FP. Retain the finding/root cause, approver, scope, expiry, compensating controls, and review date. Never alter ground truth or precision to improve KPIs.

### Exercise 16 — SAST Improves, CI Exceeds Latency Budget

A new rulepack lifts recall from 70% to 90% with zero critical FNs, but PR p95 rises from 22 to 38 minutes against a 30-minute budget.

**Answer:** detection KPIs improved, **operational K8 failed**. Choose REVISE: optimize caching/build modes, split targeted PR vs scheduled deep scans, remove duplicate rules, and re-measure on the same corpus. Do not turn off required critical rules or raise the target after seeing results.

### Exercise 17 — Are Three Consecutive Runs Met?

K1 requires ≥27/30 valid DAST cases **across at least three consecutive runs**. The latest three runs scored 28, 26, and 29, all on the right build.

**Answer:** **K1 not yet met** because the second run hit only 26/30. Investigate the missing cases, re-run per policy, and achieve three consecutive runs meeting the threshold. Do not average (28+26+29)/3≈27.67 to claim a **per-run** requirement passed.

### Exercise 18 — App Owner Wants to Block All High Alerts

In week 1 of SAST shadow mode, 50 alerts fire, with 30 unreviewed. The app owner wants to block every PR with a HIGH severity alert starting tomorrow.

**Answer:** weigh **triage maturity** and false-positive risk. You can enforce **scanner validity, confirmed critical regressions, and high-confidence policies** first; keep measuring FPs/triage backlog and tuning rules/exception workflows with owners. A raw HIGH severity is not always a confirmed vulnerability, though genuine critical findings must never be ignored.

### Exercise 19 — Expanding from a Java API to a Non-HTTP Worker

The Java/Spring REST pilot passes. The team wants to copy the ZAP authenticated HTTP plan directly onto a batch worker that only consumes queue messages.

**Answer:** **not directly representative**. SAST source/data-flow may still apply if the tool supports the stack, but HTTP DAST may be **NOT_APPLICABLE** architecturally—replace it with queue/message integration security tests and runtime controls with oracles. Define a dedicated scope/corpus/KPI for the worker; never log "ZAP PASS = 0 alerts" when no HTTP ingress exists.

### Exercise 20 — Building a Pilot Charter and Final Decision

Select a lab/staging service you are authorized to manage. Complete the form:

```text
Service / stack / repository / app owner:
Business importance and security hypotheses:
Approved scope, environment and test accounts:
Synthetic fixtures, roles/tenants and cleanup ownership:
Build provenance, source commit and deployed artifact:
Hard gates PASS/FAIL/UNKNOWN with evidence:
Seven readiness scores and weighted total:
Required representativeness threshold and rationale:
Semgrep rulepack and source-file validity:
CodeQL extraction/query-pack validity:
ZAP target matrix and auth/fixture/origin canaries:
Baseline period, sample sizes and unknown outcomes:
3 primary KPIs with numerator, denominator and targets:
2 operational KPIs and 2 hard guardrails:
Triage, remediation, retest and exception owners:
CI/CD lanes, gate statuses, rollback and runbook:
Weeks 2/4/6/8 checkpoints and evidence refs:
Final GO/REVISE/PAUSE/STOP decision with rationale:
Next application archetype and revalidation requirements:
```

**Passing criterion:** another reviewer looking at the charter can **recalculate readiness scores, verify KPIs from raw evidence, spot failed preflight gaps, inspect safe scope boundaries, and understand why the decision was made**. Production deployment or real data in scanners is not required for this exercise.

## 21. Team Workshop: Selecting the Candidate and Signing Acceptance Criteria

### 21.1. Reference 90-Minute Agenda

| Segment | Duration | Facilitator | Output |
| --- | ---: | --- | --- |
| Business objectives and threat model | 15 min | Sponsor + security | Three core pilot hypotheses |
| Hard-gate review | 20 min | Platform + data + app owner | PASS/FAIL/UNKNOWN with evidence |
| Weighted candidate scoring | 15 min | Engineering lead | Rubric-based comparison |
| Baseline and metric dictionary | 20 min | Security + CI analyst | K1–K10, denominators, and owners |
| Safety/CI rollout and decision | 15 min | Release/CI owner | Timeline, stop/rollback |
| Commit actions | 5 min | Accountable sponsor | Tasks, owners, deadlines |

Durations are suggestive. For systems with multiple third parties or sensitive data, permission reviews may need a separate meeting; **never rush approvals to fit 90 minutes**.

### 21.2. Questions to Ask When an Owner Says "The App Is Ready"

- Which commit, CI build, and artifact digest will be scanned?
- Is staging running that exact **artifact** or a differently configured build?
- Are valid test accounts and synthetic data available for protected APIs?
- Which positive control proves requests traverse auth/WAF to the business handler?
- Which routes cause side effects? Who can reset them?
- Do security rules/query packs support the actual stack/versions?
- How will the gate handle scanner failures/timeouts?
- How many reviewer hours per week are committed, and who responds to findings?
- If the pilot uncovers a real critical vulnerability, who makes the release decision?
- Which hard gates must be re-verified when expanding to another service?

If an answer is merely "probably yes," record **UNKNOWN** and require the owner to provide evidence before the relevant checkpoint.

### 21.3. Anti-Metric-Gaming Agreement

A kickoff session should align on:

1. The rubric and hard gates are **version-locked** upon candidate selection.
2. KPI denominators rely on **approved scope** and cannot be shrunk unilaterally.
3. Failed/invalid/skipped runs remain visible on dashboards.
4. TP/FP/FN labels come from reviewers/validated corpora, never altered by someone chasing nicer KPIs.
5. A finding is "fixed" only with code/deployment/regression evidence.
6. Exceptions require owners, authority, and expiry; accepted risk is never labeled FP.
7. Out-of-scope items are reported separately, never arbitrarily marked NOT_APPLICABLE.
8. Target changes require rationale, effective date, and authorized approval.

Clear alignment upfront saves considerable debate once dashboards start showing unfavorable numbers.

### 21.4. Auditable Kickoff Outputs

```text
Pilot charter: reviewed + versioned
Candidate list: with hard-gate evidence
Selected application and selection rationale
Threat model & critical regression cases
Baseline plan with sampling window
Metric dictionary with targets, denominator and owner
CI/DAST permission, safety and rollback references
Milestones, owner assignments and risks
Next checkpoint date and acceptance evidence
```

Do not attach raw secrets or logs to meeting minutes; use access-controlled restricted references instead.

## 22. Pilot Checklist: Before, During, and After Execution

### A. Purposeful Application Selection

- [ ] Defined what the pilot aims to learn, beyond just "installing scanners"?
- [ ] Evaluated at least two candidates to weigh trade-offs?
- [ ] Checked hard gates before scoring?
- [ ] Real app/security/platform owners and sponsor committed?
- [ ] Source/host/method/role/data scope approved through a trusted mechanism?
- [ ] No active DAST piloted on production-only apps lacking permission/environments?
- [ ] Application has a reproducible CI build and artifact identity?
- [ ] Suitable staging/lab and rollback exist?
- [ ] Synthetic fixtures and necessary test identities/roles/tenants ready?
- [ ] WAF/gateway/identity owners and telemetry available for investigation?
- [ ] Rubric weights, scales, and evidence published?
- [ ] Representativeness for target weaknesses/workflows verified?
- [ ] Avoided picking an overly easy app just to turn dashboards green?
- [ ] Avoided picking an overly risky app without a sandbox?
- [ ] Excluded candidates have prerequisite improvement plans where needed?

### B. Pilot Charter and Baseline

- [ ] Recorded pilot ID, service, owner, threat model, and SMART goals?
- [ ] Clear **in-scope / out-of-scope** boundaries defined?
- [ ] Source revision/build digest and CI workflow reference recorded?
- [ ] Baseline window, run count, case count, and sampling method documented?
- [ ] Failed/skipped/timeout/invalid runs retained in denominators?
- [ ] Missing baselines marked NOT_ESTABLISHED rather than rounded to 0?
- [ ] Planned target matrix established for SAST/DAST?
- [ ] Metrics specify numerator/denominator/unit/source/owner?
- [ ] Targets locked before running experiments?
- [ ] Hard guardrails and critical no-regression checks defined?
- [ ] Checkpoints, review schedule, and decision owners established?
- [ ] Triage/retest effort and capacity allocated?
- [ ] Version history tracked for corpus/scan plan/rules?

### C. SAST Semgrep/CodeQL

- [ ] Semgrep engine/version and rulepack digest recorded?
- [ ] Rules load and expected source files parse?
- [ ] Parse errors, skipped files, exclusions/suppressions reviewed?
- [ ] CodeQL database matches source commit and language/build mode?
- [ ] Extraction covers expected modules/source roots?
- [ ] Query pack and SARIF/raw results have provenance?
- [ ] CodeQL/Semgrep tool errors never turn into 0 findings?
- [ ] Appropriate positive and hard-negative regression corpus exists?
- [ ] Case-level TP/FP/FN/TN and matching policy aligned?
- [ ] Raw alerts, duplicates, unresolved items, and accepted risks separated?
- [ ] Critical new false negatives reviewed separately from aggregate F1?
- [ ] Reviewers can reproduce and classify findings using evidence?

### D. DAST ZAP and Runtime Validity

- [ ] Staging matches expected and observed artifact digest?
- [ ] App/gateway/database healthy before and after scan?
- [ ] Test fixtures seeded/committed/read-after-write with oracles?
- [ ] Auth canary verifies subject, role, tenant, and JSON schema?
- [ ] Positive own-object controls run before negative authorization checks?
- [ ] Scope/ZAP Context/methods/scan modes bounded?
- [ ] Rate/concurrency/time budget and stop policy configured?
- [ ] Passive and active scan roles separated?
- [ ] WAF/SSO/login challenges detected, never scoring 200 HTML as PASS?
- [ ] Planned vs attempted vs valid/security-evaluated cases measured?
- [ ] EDGE_BLOCKED, AUTH_INVALID, FIXTURE_INVALID, NOT_TESTED categorized?
- [ ] Imported OpenAPI operations not equated with all tested?
- [ ] Requests/responses stored with restricted evidence and sanitized summaries?
- [ ] State-changing tests restricted to cleanable fixtures?
- [ ] On partial scans, valid findings still preserved and triaged?
- [ ] Traffic never leaks to unauthorized IdPs/CDNs/external hosts?

### E. CI/CD Quality Gates and Data Protection

- [ ] Jobs have input/output contracts and run provenance?
- [ ] Gate inspects FAILED/SKIPPED/CANCELLED/TIMEOUT required jobs?
- [ ] Invalid scanner/config/report triggers INCOMPLETE, never auto-PASS?
- [ ] Source/artifact/deployment mismatches blocked?
- [ ] Missing mandatory critical cases not masked by 90% overall coverage?
- [ ] Confirmed critical risks never overridden by raw "0 alerts"?
- [ ] Policy exceptions include owner/approver/expiry and evidence?
- [ ] Untrusted PRs cannot alter scope, approvals, or gates?
- [ ] PR secrets/credentials lack unnecessary production permissions?
- [ ] Raw reports/logs handled to prevent leaking tokens/PII?
- [ ] Rollback, cancellation handlers, TTL cleanup, and orphan owners exist?
- [ ] CI p95/cost and test flakiness monitored?
- [ ] Fault-injection tests run for missing report/auth/fixture/build/critical finding?

### F. Pilot Outcomes and Expansion

- [ ] Scorecard includes baseline, target, observed, n, evidence ref, and status?
- [ ] Falling alert counts not automatically equated with quality improvement?
- [ ] Precision/recall measured on validated corpora within proper scope?
- [ ] Time-to-actionable and verified-fix have consistent timestamps/definitions?
- [ ] Reviewer workload, developer effort, and duplicate overhead measured?
- [ ] Valid-run ratio tracked across scheduled runs?
- [ ] Per-weakness/framework/role/critical coverage tracked where needed?
- [ ] Unknown, invalid, and not-applicable reported separately?
- [ ] Other maintainers can execute runbooks and triage independently?
- [ ] Outstanding findings/accepted risks have owners and plans?
- [ ] GO/REVISE/PAUSE/STOP decision signed by authorized owners?
- [ ] If GO, criteria and rollback prepared for the next service?
- [ ] A passing pilot not extrapolated as company-wide security?
- [ ] Lessons learned saved and onboarding standards updated?

## 23. Conclusion

**Selecting a pilot application with measurable success criteria** determines the quality of a new DevSecOps program. Picking the largest system before securing permissions, sandboxes, and test identities creates operational risk; picking the easiest-to-turn-green website fails to reveal whether the organization can test real business applications. The right approach is **checking hard gates first, scoring readiness/representativeness with a transparent rubric second**, and documenting both the selection rationale and why excluded candidates did not yet qualify.

A solid pilot does not stop at generating reports from Semgrep, CodeQL, and OWASP ZAP. It verifies **the right source, build, and rules/querypacks; the right staging, roles/fixtures, and routes; proper data/evidence contracts; and findings that are reviewed, fixed, and retested on real builds**. Without those conditions, "0 alerts" or "green jobs" are narrow operational signals, not proof of application security.

Success criteria should specify **baselines, targets, timeframes, n, denominators, data sources, and owners**. Measure **validity/coverage, detection quality, triage/remediation time, developer adoption, and CI/CD cost** together, reinforced by hard guardrails on scope, data, and critical regressions. Never let a 90% DAST coverage target hide the remaining 10% if those are critical routes; never cut false positives by disabling rules that catch real weaknesses.

Following a staged path of **observe → calibrate → enforce → evaluate**, the team must make an evidence-based **GO, REVISE, PAUSE, or STOP** decision rather than guessing. Even if a pilot misses targets by exposing missing CodeQL modules, WAF-blocked ZAP runs, or broken auth/fixtures, that remains vital data to repair the workflow. Expand only when **people, tools, and quality gates** operate reliably with clear accountability and rollback.

The core message of this lesson: **a successful pilot is not one with the most green checkmarks, but one that produces high enough quality evidence to decide how to deploy security next.**
