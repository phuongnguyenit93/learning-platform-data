# Verifying Policies with a Suite of Pass, Fail, and Inconclusive Cases

## 1. Problem: a quality gate can turn "green" without ever checking security

In DevSecOps pipelines, teams often combine **Semgrep**, **CodeQL**, **OWASP ZAP**, and application tests. CI/CD then returns a green or red checkmark. Yet what is that checkmark saying: *the app satisfies policy*, *the scanner ran cleanly*, or simply *a job exited zero*?

Consider an example with a learning platform's grade-management API:

- Semgrep reports zero High findings, yet the Java file holding the sensitive controller was excluded from scope.
- CodeQL built an incomplete database because the build step failed; the dashboard still displays stale results.
- ZAP finished, yet API requests redirected to the login page, so **authorization was never tested**.
- An aggregator job read an empty JSON file from a timed-out scan step and reported `PASS`.

These situations **do not prove the application is safe**. Nor do they necessarily prove a vulnerability exists. They must be represented by a distinct verdict: **INCONCLUSIVE**.

The lesson **"Verifying Policies with a Suite of Pass, Fail, and Inconclusive Cases"** belongs to the **Quality Gates** chapter of the `DEVSECOPS_SAST_DAST` module. Learners translate security policies into **policy test suites**, distinguish SAST from DAST, verify findings/false positives, and build CI/CD gates with **three evidence outcomes** instead of defaulting every alert-free run to passing.

### Learning outcomes

After this lesson, you will be able to:

1. Write a quality gate policy with explicit scope, applicability, risk thresholds, evidence requirements, and decision authorities.
2. Define **PASS**, **FAIL**, and **INCONCLUSIVE** unambiguously.
3. Design **positive, negative, and inconclusive test cases** to test the gate's own **decision engine**.
4. Separate tool execution state, coverage, vulnerability verification results, and release authorization.
5. Collect evidence bound to exact build, routes, roles, states, and scanner rulesets.
6. Use Semgrep/CodeQL/ZAP examples, Spring/API tests, and CI/CD workflows to implement conditional checks.
7. Detect fail-open bugs, skipped checks, false-green tests, overly broad suppressions, or forged reports.
8. Handle approved exceptions without labeling an existing unfixed finding "safe."

## 2. Three core conclusions: PASS, FAIL, and INCONCLUSIVE

### 2.1. Unambiguous definitions

| Conclusion | Security meaning | Required evidence | Default release action |
| --- | --- | --- | --- |
| **PASS** | Within **defined scope and policy**, mandatory checks hold valid evidence and show no release-blocking violations | Healthy scans/tests, right build, sufficient coverage, triaged findings, met assertions | May proceed to next stage **if other release conditions also pass** |
| **FAIL** | **At least one verified blocking policy violation** exists; e.g., unauthorized BOLA regression, P1 finding without valid exception | Verified request/response/DB state, code path, or configuration | Block per policy, remediate or manage risk |
| **INCONCLUSIVE** | Cannot conclude pass or fail because scans/tests are missing, errored, wrong scope, wrong build, failed auth, or critical findings untriaged | Missing reasons, affected source, owner, and coverage recovery plan | **Do not auto-release**; complete evidence or obtain authorized decision |

A **PASS within tested scope** does not mean the whole system has no vulnerabilities. A **FAIL** does not mean every other check was wrong. **INCONCLUSIVE is not a false positive**, because there is insufficient evidence to declare an alert true or false.

In practice, organizations may use names like `BLOCKED`, `UNKNOWN`, `NOT_EVALUATED`, or `NEEDS_REVIEW`; this lesson uses three standardized conclusions to separate **evidence quality** from **verified violations**. Lifecycle states like `SKIPPED` or `NOT_APPLICABLE` may also exist, but must never automatically equate to `PASS`.

### 2.2. Security gate differs from risk acceptance decisions

If a gate confirms a blocking finding that holds an approved exception, **the finding still exists**. Reports should display:

```text
security_gate_result: FAIL
release_exception: APPROVED_UNTIL_2027-01-15
release_decision: ALLOWED_BY_AUTHORIZED_EXCEPTION
residual_risk: DOCUMENTED
```

Never alter `security_gate_result` to `PASS` to make reports look prettier. Organizations may bar exceptions for certain risks and require incident workflows; authority to accept risk is not authority to alter technical facts.

### 2.3. From "no alerts" to "sufficient evidence"

| Observation | Permitted conclusion |
| --- | --- |
| Semgrep ran completely, right rules, zero blocking findings in checked modules | Signal supporting `PASS` **for covered SAST scope** |
| Semgrep has zero findings, yet the job was cancelled | `INCONCLUSIVE`, not a clean scan |
| CodeQL reported nothing because DB omitted a package/service | `INCONCLUSIVE` for mandatory CodeQL |
| ZAP returned `0 alerts` while APIs redirected to login | `INCONCLUSIVE` for authenticated endpoints |
| A/B test shows Student A reads Student B's submission against policy | `FAIL` once violation is verified |
| A scanner alert was triaged false positive with evidence | Alert may be excluded from violations; other coverage still required |
| Test irrelevant because feature genuinely does not exist | `NOT_APPLICABLE` **if** approved with scope/reason; not scanner failed |

## 3. Policies require concrete scope, invariants, and thresholds

### 3.1. What makes a policy testable?

| Component | Question | Example |
| --- | --- | --- |
| **Policy ID/version** | Which policy applies? | `SEC-GATE-v1.2` |
| **Scope** | Which repo, service, branch, asset, environment? | Spring Boot API, pull requests to `main` |
| **Protected assets** | Which data/functions are critical? | Submissions, grades, account details |
| **Mandatory controls** | Which Semgrep/CodeQL/ZAP/API tests are required? | Authorization tests for all grade routes |
| **Applicability** | When does a control not apply? | No web deployment means no HTTP ZAP |
| **Coverage requirement** | Which routes, methods, roles/states must be scanned? | `GET /api/grades/{id}`, student/teacher, own/other owner |
| **Risk threshold** | Which findings block? | Confirmed P0/P1, active secret leaks |
| **Evidence quality** | Which build, scan ID, assertions, fixtures are required? | Commit SHA, authenticated session, endpoints reached |
| **Decision procedure** | How are FAIL/INCONCLUSIVE/PASS prioritized? | Confirmed blocker → FAIL |
| **Owner and exceptions** | Who triages, fixes, approves? | AppSec, service owner, risk authority |
| **Audit and lifecycle** | How are results stored, expired, reviewed? | Run ID, artifact digest, exception expiry |

**No single threshold fits all organizations.** For example, "no confirmed P0/P1" is a **policy example**; products under contractual mandates or holding sensitive data may also block P2 in some contexts.

### 3.2. Policy as a set of invariants

Example in a learning system:

1. **AUTH-01:** Students must not read or modify submissions belonging to other students, even if they know the ID.
2. **AUTH-02:** Teachers may grade only courses they are assigned to, unless policy grants specific administrative rights.
3. **INPUT-01:** HTTP values used in SQL queries must be handled as data, never altering query structure unauthorizedly.
4. **BROWSER-01:** Sensitive pages must not be framed against policy; CSP/headers are effective on final responses.
5. **INFO-01:** Public error responses must not return stack traces, connection strings, secrets, or sensitive system paths.
6. **UPLOAD-01:** Unchecked files must not be published; workers must not transition from `REJECTED` to `COMPLETED` on stale events.
7. **PIPELINE-01:** Jobs executing unapproved PR code must not receive deploy secrets/credentials, including via runner IAM/OIDC.
8. **GATE-01:** Never report `PASS` when mandatory scans errored, auth was blocked, or coverage was incomplete.

**Invariants** must tie to reproducible tests or clear evidence sources rather than writing "the app must be secure" and gating by gut feel.

## 4. Four independent axes before concluding a gate

### 4.1. Execution health

```text
execution_status =
    COMPLETED
  | PARTIAL
  | TIMEOUT
  | CANCELED
  | TOOL_ERROR
  | NOT_STARTED
```

A scanner can be `COMPLETED` yet find vulnerabilities; a `TOOL_ERROR` scanner can emit an empty result file. Check **exit codes, metadata, artifacts, progress stats, and failure reasons**—not merely whether `results.json` exists.

### 4.2. Coverage

```text
coverage_status =
    SUFFICIENT
  | PARTIAL
  | AUTH_BLOCKED
  | SCOPE_MISMATCH
  | BUILD_MISMATCH
  | UNKNOWN
```

Coverage must be measured over the **risk-relevant test space**: route × method × role × state for DAST/APIs; module/source/build/query pack for SAST; runtime profile/edge/management network for configuration.

### 4.3. Finding confidence and policy verdict

```text
finding_classification =
    CONFIRMED
  | SUSPECTED
  | FALSE_POSITIVE
  | NOT_APPLICABLE
  | DUPLICATE
  | NEEDS_INVESTIGATION

policy_verdict =
    BLOCKING_VIOLATION
  | NO_BLOCKING_VIOLATION_IN_SCOPE
  | NOT_DECIDABLE
```

A `SUSPECTED` finding needs triage and a deadline. If a finding touches a hazardous path unverified before release, policy may require `INCONCLUSIVE` or a **cautionary temporary block**. Never pretend an unreviewed heuristic alert is a proven finding, nor ignore it to turn the gate green.

### 4.4. Release authorization

```text
release_decision =
    ELIGIBLE_FOR_NEXT_STAGE
  | BLOCKED_BY_CONFIRMED_VIOLATION
  | BLOCKED_PENDING_EVIDENCE
  | APPROVED_RISK_EXCEPTION
```

Release decisions also face non-security gates: functional tests, approvals, branch protection, change management. `security_gate_result=PASS` means only that **the security gate passed within defined scope**; it is not a production deploy command.

### 4.5. Three-conclusion flowchart

```mermaid
flowchart TD
    A["Start gate evaluation<br/>with exact policy version"] --> B["Inspect received evidence"]
    B --> C{"Verified BLOCKING<br/>violation exists?"}
    C -->|"Yes"| F["FAIL<br/>retain all coverage gaps in report"]
    C -->|"No"| D{"All required checks<br/>healthy + sufficient coverage + triaged?"}
    D -->|"No"| I["INCONCLUSIVE<br/>record owner and missing reason"]
    D -->|"Yes"| P["PASS within scope<br/>does not auto-mean deploy"]
    F --> R["Release gate checks exception<br/>if policy permits"]
    I --> R
    P --> R
```

**Precedence rule in this model:** If at least one **confirmed blocking violation** exists, the gate verdict is `FAIL` even if another scan is incomplete; the report **simultaneously** records coverage gaps. If no blocking violation is verified while a required condition lacks evidence, the verdict is `INCONCLUSIVE`. Only when every requirement is proven and zero blockers exist is it `PASS`.

Never enforce "INCONCLUSIVE always beats FAIL," as that can hide verified bugs; nor label "FAIL on every timeout" inside security finding records if you want to distinguish **tool faults** from **real vulnerabilities**. The pipeline can **block in both cases** while recording distinct causes.

## 5. Valid evidence must verify provenance and context

### 5.1. Recommended fields

| Field | Meaning | Why important |
| --- | --- | --- |
| `evidence_id` | Observation/test ID | Auditing and deduplication |
| `policy_version` | Applied policy version | Avoids evaluating against wrong rules |
| `commit_sha` | Scanned/tested commit | Prevents scanning old code and shipping new code |
| `artifact_digest` | Built/deployed artifact | Ties source to runtime |
| `environment` | PR sandbox, staging, production | Prevents mixing permissions and configs |
| `tool/version` | Semgrep/CodeQL/ZAP/test framework and version | Explains rule differences |
| `ruleset/query_pack` | Rule pack or query scope | Missing rules never count as pass |
| `execution_status` | Did tool finish? | Prevents fake empty results |
| `coverage` | Exercised files, routes, methods, roles, states | Prevents wrong-scope scans |
| `assertions` | Verified invariants | More than raw request counts |
| `findings` | Classification and triaged risk | Basis to block |
| `owner/reviewer` | Who verified validity | Accountability |
| `timestamp` | Test time / freshness | Prevents stale evidence |
| `evidence_ref` | Link to protected artifact | Avoids leaking real tokens/data |

Results from PRs or LOW-TRUST runners are **untrusted data**. Privileged jobs must never execute shell scripts, parse via `eval`, or auto-deploy PR-generated artifacts, even if a report claims `passed: true`. Verify provenance from trusted runs/commits/workflows and validate JSON/YAML against schemas.

### 5.2. Evidence freshness

A `PASS` retest on commit A does not carry over by default to commit B. If commit B edits a Service, Controller, or policy, the gate requires retesting rules. Sound workflow:

1. Bind test results to **commit SHA and build ID**.
2. Accept evidence only within policy rules, e.g., exact SHA or merge-queue SHA.
3. If results come from another branch or older workflow, mark `BUILD_MISMATCH`/`STALE_EVIDENCE`.
4. If scanner configs or policy versions change, re-evaluate applicability.
5. Verify staging actually runs the exact image digest before accepting ZAP retests as release evidence.

**Never use branch name `main` as sole identity proof**, because branch contents move over time.

### 5.3. Sensitive evidence

Never store raw secrets, session cookies, access tokens, real student submissions, or learner profiles in pipeline logs/tickets. Use test accounts and synthetic data; encrypt and restrict access to retained investigative artifacts. If scans expose real leaked credentials, execute **rotate/revoke/incident response** per workflow rather than merely failing a test and moving on.

## 6. Building a test suite: every rule needs all three outcomes tested

### 6.1. Structure of a gate test case

```yaml
case_id: "GATE-EXAMPLE-001"
policy_id: "SEC-GATE-v1.2"
description: "Healthy SAST and authorization tests with no blockers"
preconditions:
  target_build: "fixture-commit-A"
  mandatory_controls: ["semgrep", "codeql", "authz_api"]
inputs:
  execution: "completed"
  coverage: "sufficient"
  confirmed_blockers: 0
  unresolved_mandatory_findings: 0
expected:
  security_gate_result: "PASS"
  release_decision: "ELIGIBLE_FOR_NEXT_STAGE"
evidence:
  kind: "synthetic_policy_test_fixture"
  real_production_data: false
```

This is a **simulated fixture** for testing the policy engine, not certification of a real build. Separate testing **decision logic** (mock inputs) from **tool integration tests** (actually running Semgrep/CodeQL/ZAP). Both matter.

### 6.2. Testing PASS

A valid PASS test case must actively prove:

- Mandatory tools ran **without error**.
- Right modules, build, rulesets, and authenticated contexts.
- Every critical scenario in policy executed with assertions.
- Findings triaged; no untreated blockers remain per policy.
- `NOT_APPLICABLE` items have approved reasons, never confused with skipped.
- Report data is traceable, unexpired, and untampered.

Simply setting `confirmed_blockers: 0` in a fixture is **insufficient**. An unrun scanner also yields zero.

### 6.3. Testing FAIL

A **FAIL** test case must present a **verified violation**:

- API test proves student A reads/edits student B's resource against policy.
- Production build confirmed to contain active credentials in a public artifact.
- SAST/code review confirms a hazardous source→sink meeting policy blocking criteria.
- DAST confirms a public response contains sensitive data violating policy.
- Untrusted-PR CI job receives a cloud deploy identity violating `PIPELINE-01`.

An untriaged alert alone or a 403 caused by bad test credentials is not enough for a **confirmed security FAIL**, though the pipeline may still block to investigate.

### 6.4. Testing INCONCLUSIVE

The suite must **deliberately construct missing-evidence scenarios** proving the gate stays shut:

- Scanner timed out or was cancelled.
- CodeQL database omitted a required Java module.
- ZAP saw only the login page instead of sensitive APIs.
- BOLA test failed to seed resource B, returning `404`.
- Scan ran on a different commit than the candidate build.
- Missing report or malformed report schema.
- `Suspected` P1 finding unverified before triage deadline.
- Mandatory job `skipped` due to misconfigured path filters.

The gate must specify **which condition is missing, who owns it, and how to rerun**, rather than returning a vague "unknown error."

## 7. Matrix of 18 foundational policy gate test cases

These cases share one sample policy: Java/Spring source requires Semgrep + CodeQL; staging-deployed sensitive APIs require authenticated API tests/DAST; confirmed P0/P1 block; missing required conditions yield INCONCLUSIVE unless a verified blocker exists.

| ID | Input data / scenario | Expected result | Verification focus |
| --- | --- | --- | --- |
| **GATE-01** | All required scans/tests complete, sufficient coverage, no blockers | **PASS** | Clean control case |
| **GATE-02** | Confirmed P1 BOLA with A/B fixture | **FAIL** | Healthy tools must not mask verified bugs |
| **GATE-03** | Confirmed P0 secret exposure | **FAIL** | Trigger urgent handling without waiting on other scans |
| **GATE-04** | Semgrep timed out, no verified findings | **INCONCLUSIVE** | Timeout ≠ clean |
| **GATE-05** | CodeQL database missing required module | **INCONCLUSIVE** | Insufficient coverage |
| **GATE-06** | ZAP saw only login/302; target APIs unreached | **INCONCLUSIVE** | Authenticated reachability |
| **GATE-07** | DAST hit route but never checked role B | **INCONCLUSIVE** | Role coverage |
| **GATE-08** | Test returned 404 because fixture resource never existed | **INCONCLUSIVE** | Missing precondition |
| **GATE-09** | Scanned commit A, releasing commit B | **INCONCLUSIVE** | Evidence provenance |
| **GATE-10** | Empty report due to parser/schema error | **INCONCLUSIVE** | Report validation |
| **GATE-11** | Finding proven FP with full remaining coverage | **PASS** | Evidenced FP within scope |
| **GATE-12** | New `suspected P1` untriaged where verification is required | **INCONCLUSIVE** | Never assume false positive |
| **GATE-13** | Confirmed blocker alongside CodeQL timeout | **FAIL** + coverage gap recorded | Verified violation takes precedence |
| **GATE-14** | Required test `skipped` by filter, no verified blocker | **INCONCLUSIVE** | Skip ≠ pass |
| **GATE-15** | Non-HTTP codebase; ZAP `NOT_APPLICABLE` approved; SAST complete | **PASS** | Transparent applicability |
| **GATE-16** | Confirmed P1 with approved risk exception | **FAIL** on security finding; release per exception | Preserve residual risk and expiry |
| **GATE-17** | Untrusted PR job holds OIDC deploy role violating policy; scans green | **FAIL** | Pipeline's own security |
| **GATE-18** | Tool/test cancelled by user, yet summary says `0 alerts` | **INCONCLUSIVE** | Exit code and run status |

**Check two dimensions:** security verdict and release behavior. For example, `GATE-16` remains `FAIL` for the verified security flaw; if a valid exception exists, report a **separate release decision**. In `GATE-13`, never discard the CodeQL timeout just because a P1 exists—record both `FAIL` and `coverage_gap`.

### 7.1. Outcome matrix independent of alert counts

| Scanner completed? | Coverage sufficient? | Confirmed blocker? | Required finding still untriaged? | Security gate |
| --- | --- | --- | --- | --- |
| Yes | Yes | No | No | **PASS** |
| Yes | Yes | Yes | No/Yes | **FAIL** |
| No | Any | Yes | Any | **FAIL** + incomplete evidence |
| No | Any | No | Any | **INCONCLUSIVE** |
| Yes | No | No | Any | **INCONCLUSIVE** |
| Yes | Yes | No | Yes | **INCONCLUSIVE** |

This table is **sample logic**, omitting exceptions or cross-control dependencies. If data was tampered with or provenance cannot be verified, the conclusion must be `INCONCLUSIVE` or stricter per integrity policy—never PASS from self-declared JSON fields.

## 8. Decision mechanics: verify preconditions first, aggregate outcomes next

### 8.1. Auditable pseudocode

```text
evaluate_security_gate(policy, evidence):
    if not policy.is_approved_and_current():
        return INCONCLUSIVE("policy version missing or unapproved")

    normalized = validate_and_normalize(evidence)
    gaps = check_required_controls_and_provenance(policy, normalized)
    blockers = verified_blocking_violations(policy, normalized)

    if blockers is not empty:
        return FAIL(
            reasons = blockers,
            coverage_gaps = gaps
        )

    if gaps is not empty:
        return INCONCLUSIVE(
            missing_evidence = gaps,
            owner = resolve_accountable_owner(policy, gaps)
        )

    if unresolved_mandatory_triage(normalized):
        return INCONCLUSIVE("required finding triage unfinished")

    return PASS("No blocking violation in verified policy scope")
```

`verified_blocking_violations` uses only findings with valid provenance and classification rather than trusting self-declared `severity` in a PR artifact. If a report holds a confirmed blocker while another section is malformed, retain verified evidence via trusted channels rather than letting a parser exception drop findings and return PASS.

### 8.2. Keeping details alongside conclusions

```yaml
gate_result: "FAIL"
reasons:
  - "Confirmed P1 BOLA: AUTH-REG-002"
execution_gaps:
  - "CodeQL database extraction incomplete"
coverage_gaps:
  - "Export endpoint not exercised with cross-tenant role"
release_decision: "BLOCKED_BY_CONFIRMED_VIOLATION"
```

`gate_result` is the summary, while `reasons` and `gaps` are mandatory records. Never let a **single red label** cause teams to overlook test coverage problems on the next run.

### 8.3. Never collapse incompatible states into three labels

`NOT_APPLICABLE` is an approved **scope** decision; `SKIPPED` is an execution event; `FALSE_POSITIVE` is a **finding** verdict; `PASS` is a **gate** verdict. They belong to distinct layers. Cramming them all into one `status` field invites writing `status != FAIL => deploy` and accidentally failing open.

## 9. PASS case: proving preconditions met, not merely zero findings

### 9.1. Test data

Suppose the submission API policy requires:

- Student A reads/edits only A's submissions.
- Student B reads B's submissions; Teachers view only assigned courses.
- Search inputs use safe parameter binding.
- Error pages never expose stack traces.
- All checks target the exact release candidate build.

PASS fixture:

```yaml
test_case: "GATE-01"
build:
  commit: "fixture-commit-001"
  scanner_target_commit: "fixture-commit-001"
  runtime_artifact: "fixture-image-001"
controls:
  semgrep:
    execution: "completed"
    coverage: "sufficient"
    blocking_findings: []
  codeql:
    execution: "completed"
    coverage: "sufficient"
    blocking_findings: []
  api_authz:
    execution: "completed"
    coverage: "sufficient"
    positive_tests_passed: true
    negative_tests_passed: true
  zap:
    execution: "completed"
    coverage: "sufficient"
    authenticated_context: "verified"
    confirmed_blocking_findings: []
expected_gate: "PASS"
```

Sample uses mock IDs and is not a real test run. The engine must also verify **the list of required controls from policy**: never accept a fixture's own self-declared control list as proof it covered enough.

### 9.2. Why are positive controls needed?

If a negative test only expects `403` when Student A reads B's submission, the API might return `403` because the token was invalid or the whole system locked down. That **does not prove BOLA is fixed**. Require B reading B returns `200`, A reading A returns `200`, and A reading B returns `403`/`404` per policy with zero leaked data.

If a positive control fails, `authz_api.coverage` must not read `sufficient`. The gate shifts from PASS to `INCONCLUSIVE` or test `FAIL` depending on the proven cause—never evaluate from a single isolated assertion.

## 10. FAIL case: proven policy violation

### 10.1. API BOLA example

An A/B test using authorized test data:

```http
GET /api/submissions/TEST-B-42 HTTP/1.1
Host: staging.learning.example.test
Authorization: Bearer <student-A-test-token>
```

Policy forbids A from viewing B's submission. Yet the test build responds:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":"TEST-B-42","owner":"studentB","title":"Fixture only"}
```

Assuming preconditions confirm `TEST-B-42` belongs to B, the right build handled the request, and no valid sharing permission exists, this is **confirmed BOLA**. If risk exceeds the gate threshold, the verdict is `FAIL` even if Semgrep/CodeQL emitted zero warnings.

### 10.2. Scanner failure ≠ application vulnerability

Conversely, `CodeQL database creation failed` does not prove BOLA exists. It is **incomplete evidence**. If the pipeline must block merging when CodeQL errors, the **CI job** can fail while accurately recording `security_gate=INCONCLUSIVE` and `release_decision=BLOCKED_PENDING_EVIDENCE`.

**Separating "pipeline exit != 0" from "security vulnerability confirmed"** preserves data quality and prevents misdirected triage.

## 11. INCONCLUSIVE case: classify causes instead of lumping under "technical error"

### 11.1. Common missing-evidence causes

| Reason code | Scenario | Why insufficient evidence? | Recovery |
| --- | --- | --- | --- |
| `TOOL_ERROR` | Semgrep/CodeQL/ZAP crashed | Unknown which checks completed | Fix runner and rerun |
| `TIMEOUT` | DAST timed out and halted | Part of routes untested | Narrow scope sensibly or raise approved resources |
| `AUTH_BLOCKED` | ZAP saw only login page | Never reached intended features | Fix test context/token; verify `/api/me` |
| `SCOPE_MISMATCH` | Scanned frontend only when backend required | Sensitive Java code excluded | Fix includes/excludes and module inventory |
| `BUILD_MISMATCH` | CodeQL scanned stale commit | Results do not apply to target artifact | Scan/retest exact commit/digest |
| `RULESET_MISMATCH` | Mandatory rule deleted or config altered | Actual policy not enforced | Use protected ruleset, record version |
| `TEST_SKIPPED` | Authz regression marked `@Disabled` | No runtime assertion | Remove skip, investigate blocker |
| `NO_PRECONDITION` | BOLA test used nonexistent ID | 404 does not prove unauthorized block | Seed fixture / positive control |
| `NO_POSTCONDITION` | POST returned 403 yet DB wrote row | State integrity unproven | Add DB/event/file assertions |
| `PARSER_ERROR` | Scanner report fails schema | Finding count untrustworthy | Validate, fix serializer/parser |
| `EVIDENCE_STALE` | Scan from last week's build | Unknown if new edits broke things | Retest exact new commit |
| `UNTRIAGED_FINDING` | Critical finding unverified | Unknown if blocker | Assign owner, triage deadline |
| `UNTRUSTED_PROVENANCE` | PR submitted its own "PASS" file | Untrusted report origin | Trusted aggregator pulls from valid run |
| `INCOMPLETE_ROLES` | Scanned student A only, missing student B | Cross-account BOLA untested | Add test personas and ownership tests |
| `SERVICE_UNAVAILABLE` | Preview failed to boot | Runtime untestable | Fix environment and rerun |

**Never handle all cases with a single "Ignore" button.** Each code needs an owner, recovery criteria, and rerun plan. If independent evidence already confirmed a blocking violation, still return `FAIL` per precedence while listing these `gaps` alongside.

### 11.2. "Not applicable" vs. "could not run"

Consider a pure algorithm library with zero HTTP endpoints. Under approved policy, HTTP ZAP may be `NOT_APPLICABLE`, while SAST, dependency, and unit tests still run. Preconditions:

1. Proof the product scope genuinely has **no matching HTTP surface**.
2. Authorized reviewer/method approves applicability.
3. `NOT_APPLICABLE` appears in reports without hiding other missing controls.
4. When the product adds an API, applicability is re-evaluated.

Conversely, an HTTP API whose staging deployment broke is `INCONCLUSIVE`, **not** `NOT_APPLICABLE`. Switching labels just to turn the gate green corrupts data.

### 11.3. Scan succeeded, yet assertions were insufficient

```http
GET /api/grades/GRADE-B-TEST HTTP/1.1
Host: staging.learning.example.test
Authorization: Bearer <student-A-test-token>
```

If the API returns `404`, the test cannot PASS without knowing:

- Was authentication genuinely acting as A?
- Did `GRADE-B-TEST` exist and belong to B?
- Could B read that exact record B?
- Was 404 from an existence-hiding policy or a disabled route?
- Could a read-through cache, export, or alternate path still leak it?

A solid security suite pairs **precondition + positive control + negative assertion**. Missing any mandatory step yields `INCONCLUSIVE` for the BOLA property—never "PASS because 404."

## 12. Verifying SAST: Semgrep and CodeQL

### 12.1. Semgrep-specific matrix

| Case | Scenario | Check-level conclusion | Gate impact if mandatory |
| --- | --- | --- | --- |
| SG-01 | Scanner finished, approved ruleset, all modules in scope, no blockers | Passed in scope | Can support **PASS** |
| SG-02 | Rule flagged injection risk; triage confirmed above threshold | Confirmed violation | **FAIL** |
| SG-03 | Scanner not installed or never executed | Tool missing | **INCONCLUSIVE** |
| SG-04 | `--exclude` skipped a mandatory package | Scope incomplete | **INCONCLUSIVE** |
| SG-05 | Reports 0 findings, yet PR rule config disabled checks | Untrusted config | **INCONCLUSIVE** or **FAIL** if pipeline policy breach proven |
| SG-06 | Rule matched, yet code review proves no sink or impact path | Verified false positive | Can PASS if other conditions met |
| SG-07 | Rule tests lack positive cases, so rule could always emit empty | Rule coverage inadequate | **INCONCLUSIVE** for rule-checking policy |
| SG-08 | Scanner finished on commit A, releasing commit B | Build mismatch | **INCONCLUSIVE** |

Note that **Semgrep rules and Semgrep CLI** have varying exit-code behavior by option, config, and version; e.g., `--error` can return nonzero on rule violations. Aggregators must not assume every nonzero means a crash, nor every zero means bug-free. Parse **structured results + execution metadata** matching your organization's pinned wrapper version.

### 12.2. CodeQL-specific matrix

| Case | Scenario | Check-level conclusion | Gate impact |
| --- | --- | --- | --- |
| CQ-01 | DB covers all modules, exact commit/language, mandatory suite succeeded | Valid analysis evidence | Supports **PASS** in scope |
| CQ-02 | Reviewer confirmed source→sink as blocking injection path | Confirmed violation | **FAIL** |
| CQ-03 | Java extraction failed due to build script | Incomplete database | **INCONCLUSIVE** |
| CQ-04 | Query pack differs from policy | Rule mismatch | **INCONCLUSIVE** |
| CQ-05 | Analysis succeeded, yet one module was not built | Partial coverage | **INCONCLUSIVE** |
| CQ-06 | Finding at old line disappeared after refactor, yet API test still fails | Regression still present | **FAIL** when behavioral violation verified |
| CQ-07 | Finding in undeployed test/dependency fixture verified by reviewer | Not applicable/FP per policy | Does not block on that finding |

CodeQL excels at tracing **source-code dataflows** across modeled sinks, yet does not automatically determine full network exposure, cloud IAM states, or custom business authorization. Add runtime tests for runtime issues. Never mark an entire module `PASS` just because a query stopped matching after the database omitted classes.

### 12.3. Test suite for new rules

When authoring custom Semgrep/CodeQL rules, maintain:

- **Positive fixtures:** Hazardous code samples within rule scope that must trigger findings.
- **Negative fixtures:** Equivalent safe code that must not trigger false alerts.
- **Variant fixtures:** Key helpers/overloads/aliases/cross-module flows.
- **Failure fixtures:** Broken rules/parsers must produce failed check states.
- **Rule-version check:** Gate uses only approved rulesets; PRs cannot self-edit policy.

A rule that fails to catch positive samples **cannot prove** that absence of alerts means safety. Conversely, overly noisy rules need tuning/testing before becoming blocking gates.

## 13. Verifying DAST/ZAP: requires exact identity and business state

### 13.1. ZAP and API test matrix

| Case | Condition | Conclusion | Reason |
| --- | --- | --- | --- |
| ZAP-01 | API imported, auth tests valid, sensitive routes reachable, scenarios/assertions pass | Valid evidence | Can support PASS |
| ZAP-02 | Response confirms BOLA on A/B fixture | **FAIL** | Object-level violation |
| ZAP-03 | Scanned only login / 302 redirects | **INCONCLUSIVE** | Never reached business routes |
| ZAP-04 | Baseline scanned only homepage, gate demands report/export APIs | **INCONCLUSIVE** | Missing scope/coverage |
| ZAP-05 | Scanner timed out during spidering | **INCONCLUSIVE** | Incomplete |
| ZAP-06 | ZAP flags missing header on reverse proxy response | Triage per policy | Impact/risk unknown from banner alone |
| ZAP-07 | Auth context right, yet negative test fails (A reads B) | **FAIL** | Confirmed security regression |
| ZAP-08 | Every request returns 403 due to expired session | **INCONCLUSIVE** | Potential false-green test |
| ZAP-09 | DAST missed async worker where policy requires `REJECTED` state | **INCONCLUSIVE** without integration evidence | HTTP crawlers do not cover workers |

To confirm ZAP runs in the proper context, provide an identity check route (`/api/me` or contract equivalent), A/B data, and expected responses. In multi-tenant APIs, **successful GET by user A never replaces testing user B in another tenant**.

### 13.2. Passive, active, and postcondition scenarios

ZAP passive scans assess responses/headers without injecting risky payloads. Yet passive scans **cannot prove** an operation is denied at the DB, queue, or worker layer. Active scans help further, but must stay strictly within authorized scope using request/time limits, synthetic data, and cleanup plans.

Example for asynchronous uploads:

```text
Given:
  Harmless test file rejected by mock validator/scanner (REJECTED)
  Job ID and owner seeded in isolated staging

When:
  POST /api/uploads --> 202
  Poll GET /api/uploads/{jobId} to terminal state
  GET /api/files/{fileId} as authorized test user

Then:
  State == REJECTED
  No signed URL / public artifact
  No unauthorized publication side effect
```

If ZAP sees only `202` on the first call, the scenario is **unproven**. Use API/integration tests to verify workers and feed controlled evidence into the gate rather than forcing ZAP into checks it was not built to observe.

### 13.3. Never push unsafe DAST scenarios onto production

Negative tests using strange files, races, retries, cancellations, quotas, SSRF, or mutations belong exclusively in owner-authorized staging/sandboxes. If dynamic testing is unsafe due to severe side effects, collect **approved alternative evidence** (integration tests, code reviews, configs, postconditions) and record bounds—never mark `PASS` or attack live systems.

## 14. Independently testable tri-state gate implementation

### 14.1. Pure Python model processing policy fixtures

The code below is a **minimal educational decision model**, not a production security gateway ready to deploy. It assumes evidence inputs were schema-validated by a parser/trusted aggregator; real implementations must verify signatures/provenance, trusted API sources, and authorization.

```python
from dataclasses import dataclass
from enum import Enum


class Verdict(str, Enum):
    PASS = "PASS"
    FAIL = "FAIL"
    INCONCLUSIVE = "INCONCLUSIVE"


@dataclass(frozen=True)
class ControlEvidence:
    name: str
    execution: str
    coverage: str
    commit: str
    provenance_ok: bool = True
    assertions_verified: bool = True
    auth_verified: bool = True


@dataclass(frozen=True)
class Finding:
    finding_id: str
    risk: str
    commit: str
    confirmed: bool = False
    triage_pending: bool = False
    provenance_ok: bool = True


@dataclass(frozen=True)
class GateResult:
    verdict: Verdict
    reasons: tuple[str, ...]
    gaps: tuple[str, ...]


def evaluate(
    required: tuple[str, ...],
    target_commit: str,
    controls: list[ControlEvidence],
    findings: list[Finding],
) -> GateResult:
    blockers: list[str] = []
    gaps: list[str] = []

    # Evaluate findings independently of other scanners' health.
    for finding in findings:
        if finding.commit != target_commit or not finding.provenance_ok:
            gaps.append("untrusted_or_stale_finding:" + finding.finding_id)
        elif finding.confirmed and finding.risk in {"P0", "P1"}:
            blockers.append(finding.finding_id)
        elif finding.triage_pending and finding.risk in {"P0", "P1"}:
            gaps.append("unresolved_risk:" + finding.finding_id)

    for control_name in required:
        matches = [c for c in controls if c.name == control_name]
        if len(matches) != 1:
            gaps.append("missing_or_duplicate_control:" + control_name)
            continue
        control = matches[0]
        if not control.provenance_ok or control.commit != target_commit:
            gaps.append("stale_or_untrusted:" + control_name)
        if control.execution != "COMPLETED":
            gaps.append("execution_incomplete:" + control_name)
        if control.coverage != "SUFFICIENT":
            gaps.append("coverage_incomplete:" + control_name)
        if not control.assertions_verified:
            gaps.append("assertions_unverified:" + control_name)
        if control_name in {"zap", "authz_api"} and not control.auth_verified:
            gaps.append("authentication_unverified:" + control_name)

    if blockers:
        return GateResult(Verdict.FAIL, tuple(blockers), tuple(gaps))
    if gaps:
        return GateResult(Verdict.INCONCLUSIVE, (), tuple(gaps))
    return GateResult(Verdict.PASS, (), ())
```

**Key trait:** Confirmed blockers are evaluated **before** missing coverage; thus, a verified blocker plus a CodeQL timeout yields `FAIL` with the gap preserved. With zero blockers and a Semgrep timeout, the result is `INCONCLUSIVE`. Only `COMPLETED + SUFFICIENT` across all mandatory controls with valid provenance/commit qualifies for PASS.

### 14.2. Intentional simplifications

The code **does not yet handle** many production concerns:

- Policy approvals and policy versions.
- Trusted registries for mandatory controls and exceptions.
- Freshness windows, artifact digests, cryptographic attestations.
- Approved `NOT_APPLICABLE` controls.
- Asset-based risk/severity, triage age, and multi-tier thresholds.
- Scan outputs with duplicate root-cause findings or false positives.
- Findings confirmed on prior versions that still affect the current build.
- Distinct release-gate definitions, approvals, and branch protections.
- Reliability/cost of JSON/SARIF parsers and reporter credentials.

Expand and **test** these in real systems. Never drop an example script into a production pipeline and treat it as an approved security policy engine.

### 14.3. Unit testing the gate logic itself

```python
import unittest


REQUIRED = ("semgrep", "codeql", "authz_api", "zap")
COMMIT = "fixture-commit-A"


def healthy_controls():
    return [
        ControlEvidence(name, "COMPLETED", "SUFFICIENT", COMMIT)
        for name in REQUIRED
    ]


class SecurityGatePolicyTests(unittest.TestCase):
    def test_pass_when_all_required_evidence_is_valid(self):
        result = evaluate(REQUIRED, COMMIT, healthy_controls(), [])
        self.assertEqual(Verdict.PASS, result.verdict)

    def test_fail_on_confirmed_blocker(self):
        findings = [
            Finding("BOLA-01", "P1", COMMIT, confirmed=True)
        ]
        result = evaluate(
            REQUIRED, COMMIT, healthy_controls(), findings
        )
        self.assertEqual(Verdict.FAIL, result.verdict)
        self.assertIn("BOLA-01", result.reasons)

    def test_inconclusive_when_scanner_times_out(self):
        controls = healthy_controls()
        controls[0] = ControlEvidence(
            "semgrep", "TIMEOUT", "PARTIAL", COMMIT
        )
        result = evaluate(REQUIRED, COMMIT, controls, [])
        self.assertEqual(Verdict.INCONCLUSIVE, result.verdict)

    def test_inconclusive_when_authentication_not_verified(self):
        controls = healthy_controls()
        controls[-1] = ControlEvidence(
            "zap", "COMPLETED", "SUFFICIENT", COMMIT,
            auth_verified=False
        )
        result = evaluate(REQUIRED, COMMIT, controls, [])
        self.assertEqual(Verdict.INCONCLUSIVE, result.verdict)

    def test_fail_retains_coverage_gap(self):
        controls = healthy_controls()
        controls[1] = ControlEvidence(
            "codeql", "TOOL_ERROR", "PARTIAL", COMMIT
        )
        findings = [
            Finding("SECRET-01", "P0", COMMIT, confirmed=True)
        ]
        result = evaluate(REQUIRED, COMMIT, controls, findings)
        self.assertEqual(Verdict.FAIL, result.verdict)
        self.assertTrue(result.gaps)

    def test_inconclusive_when_build_differs(self):
        controls = healthy_controls()
        controls[0] = ControlEvidence(
            "semgrep", "COMPLETED", "SUFFICIENT", "old-commit"
        )
        result = evaluate(REQUIRED, COMMIT, controls, [])
        self.assertEqual(Verdict.INCONCLUSIVE, result.verdict)


if __name__ == "__main__":
    unittest.main()
```

These tests simulate policy engine data only and **do not invoke Semgrep, CodeQL, or ZAP**. Writing this lesson neither created `test_gate.py` nor ran Python. Real integrations require end-to-end runner tests and regression checks when evidence APIs/SARIF change.

### 14.4. Additional cases for the suite

- `semgrep` completely absent while `codeql` and `zap` have results.
- Duplicate `zap` records from two different builds.
- Untriaged `triage_pending` P1 finding; must not auto-PASS.
- Verified P3 finding non-blocking under sample policy; must stay tracked, not deleted from reports.
- Truncated JSON report causing parser error.
- Confirmed P1 alongside missing Semgrep provenance.
- Control marked `NOT_APPLICABLE` lacking valid approval.
- Run's policy version differing from the approved version.

For large systems, run policy tests whenever **policies, exception rules, thresholds, parsers, or CI workflows change**, not only when application code changes.

## 15. Mutation testing the quality gate: intentionally corrupting evidence

A helpful practice is **policy mutation testing**: altering fixture attributes in controlled ways to ensure the gate transitions states accurately. This tests the decision engine, never harming real apps.

| Safe fixture mutation | Expected transition from PASS | Gate bug caught |
| --- | --- | --- |
| Change Semgrep execution to `TIMEOUT` | INCONCLUSIVE | Fail-open on tool error |
| Remove CodeQL control entirely | INCONCLUSIVE | Checking only present results |
| Change scanner commit to stale commit | INCONCLUSIVE | Stale evidence |
| Disable ZAP authenticated context | INCONCLUSIVE | Passing on login-only scans |
| Flip positive authz test to `failed` | INCONCLUSIVE or FAIL per evidence | False-green from blocking everyone |
| Add confirmed P1 BOLA | FAIL | Gate ignoring triage outputs |
| Add confirmed P1 during CodeQL timeout | FAIL + gap | Wrong precedence |
| Add untriaged P1 finding | INCONCLUSIVE | Treating unverified as safe |
| Alter report schema version | INCONCLUSIVE | Trusting broken parser outputs |
| Mark `NOT_APPLICABLE` without reason | INCONCLUSIVE | Masking skipped checks as N/A |
| Let PR alter required controls | FAIL or INCONCLUSIVE per policy | Untrusted policy source |
| Add expired exception | Must not pass security gate | Fake/expired waivers |

### 15.1. Mutation rules must not deceive

A test checking "timeout stops deploy" is insufficient if the gate emits `FAIL: Vulnerability Found` instead of `INCONCLUSIVE: Scanner Timeout`. At the **release layer** both block, yet at the **security analysis layer** causes and owners differ.

### 15.2. Ensuring independence

Policy tests should use **fixtures generated outside the scanner code path**, never letting one helper both construct input reports and compute expected verdicts. If both share a bug in mapping, tests pass even when the policy engine is wrong. Author expected outcomes via reviewer-approved tables and compare against actual output.

### 15.3. Testing policy changes

Suppose P1 blocks while P2 does not. When the organization decides P2 secret exposures must also block:

1. Bump `policy_version`.
2. Add case `P2 secret exposure -> FAIL`.
3. Keep `P2 low-impact config -> tracked` if still permitted.
4. Run policy unit tests, aggregator integration tests, and check dashboards.
5. Require review/approval for release-impacting changes.

**Never silently raise/lower thresholds** to silence a red pipeline without authorized approval records.

## 16. False positive triage must not become an evidence-skip mechanism

### 16.1. Separating scenarios

| Scenario | Right conclusion | Next action |
| --- | --- | --- |
| Semgrep matches `getOriginalFilename()`, yet server generates object key and filename never touches paths | Possible rule-specific FP | Code review + path/sink test |
| CodeQL flags injection, yet actual sink binds parameters and query model is limited | Possible FP after verification | Record source→sink, query pack, and evidence |
| ZAP spots `Server: nginx` | Fingerprinting; risk per policy | Never call Critical over a banner alone |
| ZAP hit login only and missed BOLA | Coverage gap | Fix auth and A/B tests |
| CodeQL query failed to run on Java module | Coverage gap / tool error | Never mark FP |
| Negative test gets 404 because B resource never existed | Invalid test | Fix fixture; no conclusion yet |
| Confirmed BOLA on staging, fix not yet deployed to production | Unverified runtime remediation | Keep finding open per policy |
| CVE unapplicable because dependency is test-only scope | Not applicable if proven | Store artifact/dependency evidence |

False positive must be an **evidenced conclusion about one alert**, not a status label for "making CI green." Suppressions need narrow scope, rationale, reviewer, commit/rule ID, and review expiry. Re-triage whenever code paths or runtime exposure change.

### 16.2. Do not confuse "scanner false negative" with "untested"

Call it a **tool/rule false negative** only when:

1. The vulnerability is verified.
2. The rule/suite **was expected to detect that flaw class** within supported scope and language.
3. The scanner ran cleanly on the right build/scope.
4. The tool emitted no matching finding.

If ZAP never logged in, never call that a "ZAP false negative on BOLA." If Semgrep lacked rules for business authorization logic, finding a bug via A/B tests is a **coverage/technique limitation**, not a blanket Semgrep FN.

### 16.3. Reviewer permissions

Patch authors may supply evidence, yet high-risk findings should require independent reviewers per policy. Never let a PR closer unilaterally:

- Delete mandatory controls.
- Alter release thresholds.
- Mark a confirmed blocker as FP without review.
- Approve their own exception.
- Edit stored evidence while preserving timestamps/approvals.

Policy governance permissions are themselves part of the security quality gate.

## 17. GitHub Actions pipeline: block both FAIL and INCONCLUSIVE, reporting distinct causes

### 17.1. Illustrative workflow skeleton

```yaml
name: security-evidence-gate-example
on:
  pull_request:

permissions:
  contents: read

jobs:
  policy-tests:
    runs-on: ubuntu-latest
    timeout-minutes: 20
    steps:
      - uses: actions/checkout@v4
        with:
          persist-credentials: false
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - name: Test deterministic gate policy
        run: python -m unittest discover -s tests/policy

  security-gate:
    needs: [policy-tests]
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          persist-credentials: false
      # In reality, approved SAST/DAST/evidence collector jobs
      # and trusted evidence ingestion are required.
      - name: Evaluate approved policy on trusted evidence
        run: |
          echo "Placeholder: trusted aggregator required"
          exit 1
```

**Do not treat this snippet as a production-ready pipeline.** `security-gate` fails intentionally because no aggregator exists; it must never return PASS by default. For deployment:

- Load policies from protected sources; PRs cannot alter required checks.
- Build concrete Semgrep/CodeQL/DAST/test jobs with proper scope and secret/trust-tier isolation.
- Collectors need read access to valid outputs and verify provenance, schemas, builds, and coverage.
- Emit a **structured report** with verdict and reasons; job exits nonzero for both FAIL and INCONCLUSIVE per release policy.
- Never allow collector jobs to authorize deploys based on PR-self-declared output.
- Enforce required checks in repository rules/branch protection outside the workflow where needed.
- Pin actions and runtimes by full SHA/digest and review updates in real environments; version tags here are illustrative.

### 17.2. Release status aggregation pseudocode

```text
if security_gate_result == "PASS":
    mark_security_check_success_for_scope()
elif security_gate_result == "FAIL":
    mark_security_check_failure("confirmed security policy violation")
elif security_gate_result == "INCONCLUSIVE":
    mark_security_check_failure("required evidence missing")
else:
    mark_security_check_failure("invalid gate result")

record_all_reasons_gaps_policy_version_and_build()
```

GitHub check runs offer various presentation options, yet **the security gate's own state** should reside in structured reports rather than being inferred solely from `exit 1`. If exceptions exist, keep a **release decision** separate from the security verdict with full auditing.

### 17.3. Skipped jobs

A mandatory job can be skipped via path filters, `if` conditions, merge conflicts, or edited workflow files. CI platforms represent skips differently; policy engines must compare **required controls against what actually executed**, rather than iterating only over jobs that ran and passing everything.

For PRs modifying only workflows/policies, **stricter checks** may be warranted since they alter the gate itself. External enforcement rules reduce the risk of PRs deleting jobs.

### 17.4. Never leak secrets to "rescue" a scan

If CodeQL Java builds need private-registry dependencies, never give production secrets to untrusted PR scripts just to boost coverage. Use carefully evaluated read-only mirrors/credentials, sandboxes, or appropriate trusted stages. If a scan cannot run safely, report **INCONCLUSIVE** and escalate; a security gate must never require breaking trust boundaries to reach PASS.

## 18. Coverage with denominators: what must the policy check?

### 18.1. Never equate discovered routes with successful tests

Suppose a project defines 24 API policy scenarios across:

```text
route x method x role x object-owner x state x expected-decision
```

ZAP spidering every URL does not prove all HTTP methods, roles, and states ran. Even sending a request does not prove a **security invariant** was verified.

Define clear levels:

| Level | Criteria | Example |
| --- | --- | --- |
| `discovered` | Operation known to be in scope | `GET /api/grades/{id}` in OpenAPI |
| `reachable` | Request reached handler in valid auth context | Student A received endpoint response |
| `exercised` | Scenario ran with fixtures/preconditions | A requested seeded submission owned by B |
| `asserted` | Oracle verified decision/response/postconditions | Expected deny and zero leaked B fields |
| `verified` | Trustworthy output, right build, reviewed against criteria | Test passes, evidence logged, suite healthy |

If 24 mandatory cases are defined, yet only 22 ran, 18 had assertions, and 15 are verified:

```text
Execution coverage = 22 / 24 = 91.7%
Assertion coverage = 18 / 24 = 75.0%
Verified coverage  = 15 / 24 = 62.5%
```

**Arithmetic illustration only.** Publish the denominator 24 and criteria per level. Never report `22/22` as "100% coverage" by deleting two unrun cases from the denominator.

### 18.2. Risk thresholds matter more than overall percentages

Suppose sample policy mandates:

- **100% of high-risk mandatory cases** verified.
- Remaining cases achieve at least **95% verified coverage** within approved scope.
- Zero confirmed P0/P1, zero missing/invalid mandatory controls.

If 95% of routine cases are verified while one high-risk **cross-tenant download** went untested, it cannot PASS. The gate returns **INCONCLUSIVE** over the missing mandatory case; if that case proved data exposure, the verdict is **FAIL**.

Thresholds like 100% and 95% here are **policy examples only**, not OWASP standards or universal mandates. Owners set levels based on data sensitivity, risk, testing budgets, and organizational norms.

### 18.3. Risk-weighted coverage

If policy assigns approved weights `w_i` to case `i` and flag `verified_i` equals 1 when sufficient evidence exists:

\[
\mathrm{WeightedCoverage}
= \frac{\sum_{i=1}^{N}w_i\cdot \mathrm{verified}_i}
{\sum_{i=1}^{N} w_i}
\]

Example:

| Case group | Cases | Weight per case | Verified | Completion score |
| --- | ---: | ---: | ---: | ---: |
| Cross-tenant authorization | 4 | 5 | 3 | 15/20 |
| Upload/state transitions | 4 | 3 | 4 | 12/12 |
| Error headers | 8 | 1 | 8 | 8/8 |
| **Total** | **16** | — | **15** | **35/40 = 87.5%** |

`15/16 = 93.75%` looks high, yet the missing authorization case carries heavy weight. Still, **weighted coverage must never replace "all mandatory high-risk cases verified"** if policy sets a hard gate. Never tweak weights after a run to hit targets.

### 18.4. Computing "not applicable" properly

If a feature lacks an API, specific DAST tests can leave the denominator **only after an approved applicability decision**, displaying the reason. If staging merely failed to deploy temporarily, the case stays in the denominator as `blocked`—never deleted to inflate coverage.

## 19. Separating security gate, release gate, and exceptions

### 19.1. Distinct decision layers

```mermaid
flowchart TD
    A["Evidence & policy version"] --> B["Security gate<br/>PASS / FAIL / INCONCLUSIVE"]
    B --> C{"Security PASS?"}
    C -->|"Yes"| D["Release checklist<br/>functional, approval, provenance"]
    C -->|"No"| E{"Authorized exception?<br/>Allowed by policy?"}
    E -->|"No"| F["Release blocked"]
    E -->|"Yes"| G["Document residual risk<br/>scope + owner + expiry"]
    G --> D
    D --> H{"Other conditions met?"}
    H -->|"Yes"| I["Eligible for release"]
    H -->|"No"| F
```

An exception never turns **FAIL** into "vulnerability fixed," nor turns `INCONCLUSIVE` into "sufficient evidence." **Missing evidence** is often harder to accept than a well-understood vulnerability because actual risk is unknown; if operational waivers are allowed, enforce stricter authority and tighter bounds rather than reusing one generic form for everything.

### 19.2. Approved exception record

| Field | Requirement |
| --- | --- |
| `exception_id` | Unique ID linking finding/gap |
| `policy_clause` | Specific clause being waived |
| `reason` | Verifiable business/technical rationale |
| `asset_and_scope` | Specific service, environment, route/release |
| `residual_risk` | Remaining risk and plausible impact |
| `compensating_controls` | Active, verified compensating controls |
| `owner` | DRI and accountable owner |
| `approver` | Authorized signer, never merely patch author |
| `approved_at` / `expires_at` | Definite time bounds, never infinite |
| `remediation_plan` | How to fix or complete evidence |
| `review_trigger` | Re-evaluate if exploits/assets/exposure change |
| `audit_evidence` | Sanitized supporting evidence |

Expired exceptions must not enter `active_exceptions` just because a ticket says `approved`. Gates check **current time per timezone/policy**, clause version, scope, and authority. Confirmed exploitation or secret compromises may trigger incident workflows overriding normal SLAs/exceptions.

### 19.3. Policy retaining legacy debt while blocking new debt

Organizations sometimes hold pre-existing finding backlogs when introducing gates. Approved models can:

1. Build **baseline findings** with IDs, risks, owners, and due dates.
2. Block **new findings** on PRs per defined thresholds.
3. Track legacy debt, aging, and overdue items without deleting them from reports.
4. Enforce stricter gates on protected branches/releases, especially critical assets.
5. If a PR increases exposure of a baseline finding, re-evaluate risk and release criteria.

**Never use baselines to hide new bugs** under old names when root causes/assets differ, and never reset original finding ages on each scan. Gates stay credible only with transparent triage, deduplication, and debt governance.

### 19.4. Permissions of the policy engine itself

The policy engine, parsers, and collectors influence release decisions, requiring:

- Protected source/config edited only via review.
- Least-privilege credentials; never run PR scripts with deploy privileges.
- Input validation and artifact size limits.
- Controlled dependency/tool updates.
- Tamper-resistant audits of policy versions, builds, and approvers.
- Tests preventing fail-open on parser errors, network faults, or missing mandatory jobs.

A security pipeline whose PRs can edit `if` conditions to drop jobs **proves no policy**.

## 20. Quality gate report template that never hides gaps

### 20.1. YAML sample for a run with simultaneous FAIL and INCOMPLETE

```yaml
assessment_id: "SEC-GATE-EXAMPLE-008"
service: "learning-grades-api-example"
environment: "staging"
policy:
  id: "SEC-GATE-v1.2"
  approved: true
build:
  source_commit: "fixture-commit-008"
  artifact_digest: "sha256:example-not-a-real-digest"
  staging_deployment_matches_artifact: true
required_controls:
  - "semgrep"
  - "codeql"
  - "authz_api"
  - "zap"
evidence:
  semgrep:
    execution: "completed"
    coverage: "sufficient"
    findings_confirmed_blocking: 0
  codeql:
    execution: "tool_error"
    coverage: "incomplete"
    reason: "Java extraction failed"
  authz_api:
    execution: "completed"
    coverage: "sufficient"
    verified_violation: "BOLA-EXAMPLE-01"
    affected_case: "student-A reads student-B grade"
  zap:
    execution: "completed"
    coverage: "auth_blocked"
    reason: "Expected API requests received login redirect"
triage:
  - finding_id: "BOLA-EXAMPLE-01"
    classification: "confirmed"
    risk_tier: "P1"
    owner: "grades-backend-team"
gate:
  result: "FAIL"
  reasons: ["Confirmed P1 BOLA-EXAMPLE-01"]
  gaps:
    - "CodeQL Java database unavailable"
    - "ZAP authenticated API coverage incomplete"
release:
  decision: "BLOCKED_BY_CONFIRMED_VIOLATION"
  exception_applied: false
audit:
  evidence_is_synthetic: true
  secrets_or_personal_data_in_report: false
  verifier: "security-reviewer-example"
```

This is **illustrative data**, not a real scan. Policy dictates `FAIL` due to verified BOLA; CodeQL and ZAP faults remain in `gaps` so engineering remembers to finish them after fixing BOLA.

### 20.2. Same build without a verified finding

Removing BOLA while CodeQL remains `tool_error` and ZAP stays `auth_blocked`:

```yaml
gate:
  result: "INCONCLUSIVE"
  reasons: []
  gaps:
    - "CodeQL Java database unavailable"
    - "ZAP authenticated API coverage incomplete"
release:
  decision: "BLOCKED_PENDING_EVIDENCE"
```

**Not PASS.** Once CodeQL extraction, authenticated ZAP context, and all mandatory controls finish cleanly, recalculate the conclusion. If a new blocker emerges on rerun, the gate becomes FAIL.

### 20.3. Dashboard structure avoiding misunderstandings

| Report column | Example | Meaning |
| --- | --- | --- |
| Target/build | `fixture-commit-008` | Results share one build |
| Policy | `SEC-GATE-v1.2` | Thresholds and scope |
| Security gate | `FAIL` | Confirmed violation exists |
| Execution health | `partial` | Some scanners errored |
| Coverage | `incomplete` | Surface insufficiently checked |
| Confirmed blockers | `1` | Triaged blocking finding |
| Unresolved triage | `0` | No mandatory alerts hanging |
| Required controls missing | `codeql, zap-auth` | Scan environment fixes needed |
| Release decision | `blocked` | Promotion denied per policy |
| DRI | `grades-backend-team` | Finding owner |
| Scan owner | `devsecops-platform-team` | Tool/coverage fix owner |

If a dashboard shows only `security_score=80`, runner failures become indistinguishable from confirmed BOLA. Never let aggregate scores hide causes and accountability.

## 21. Case study: from a false-green gate to three accurate verdicts

### 21.1. Context

A team built a learning-outcomes API with mandatory controls:

- Semgrep with Java security and Spring config rulesets.
- CodeQL analyzing backend modules.
- API authorization regression with students A/B and course-assigned teachers.
- ZAP on staging with authenticated context.

**Gate goal:** block releases on confirmed P0/P1, and never pass when any mandatory control lacks trustworthy evidence. Thresholds and roles are approved by product owner/AppSec beforehand.

### 21.2. Run 1 — "0 alerts," yet actually insufficient evidence

Observed results:

| Control | Observation | Conclusion |
| --- | --- | --- |
| Semgrep | Finished, no confirmed P0/P1 in scanned Java | Valid signal for SAST portion |
| CodeQL | Java extractor build failed, incomplete DB | **INCONCLUSIVE** |
| API authz | Negative test returned 404, resource B unseeded | **INCONCLUSIVE** |
| ZAP | Received only `302` to login | **INCONCLUSIVE** |

The legacy pipeline checked `if no high_alerts then PASS` and returned green. **That was a policy-gate fail-open.** The accurate verdict for this run is **INCONCLUSIVE**, holding release until evidence completes. There is no basis to conclude the API lacks BOLA.

### 21.3. Run 2 — Restoring coverage and uncovering a real flaw

The team fixed the CodeQL runner, seeded fixture B, verified A/B identities on the API, and fixed the ZAP context. Results:

- CodeQL finished on the exact commit, finding no blocking source→sink under current queries.
- Student B read grade B (positive control).
- Student A read grade B and received unauthorized data (negative test failed).
- ZAP was configured properly; requests/responses confirmed behavior on staging.
- Semgrep emitted no matching finding; this **does not invalidate the BOLA finding**.

Gate verdict: **FAIL** on verified BOLA; assigned to backend owner to fix policy/Repository. Report explicitly notes Semgrep does not cover all business authorization logic.

### 21.4. Run 3 — Root-cause fix and verification

Fix actions:

1. Scope queries by owner/tenant and enforce teacher/course policies from trusted context.
2. Add MockMvc/integration tests: B reads B allowed; A reads B denied; assigned teacher allowed, unrelated teacher denied.
3. Check list/export/bulk endpoints sharing the data.
4. Retest on the exact fixed staging image digest, keeping ZAP auth valid.
5. Rerun Semgrep/CodeQL under exact policy version and module scope.
6. Verify postconditions, sanitized request logs, and zero scanner errors.

Once all **mandatory evidence** succeeds with zero confirmed blockers, the gate can record **PASS within scope**. Findings close only per the organization's `verified` definition; production deploy requires separate release decisions and rollout proof.

### 21.5. Key lessons across the three runs

| Run | Verified findings | Mandatory coverage | Right gate | Action |
| --- | --- | --- | --- | --- |
| 1 | Undetermined | Missing CodeQL/authz/ZAP | **INCONCLUSIVE** | Fix evidence/runner/fixtures |
| 2 | BOLA P1 | Sufficient to confirm flaw | **FAIL** | Fix root cause and add regression tests |
| 3 | Zero blockers in scope | Sufficient per policy | **PASS** | Proceed to release approvals/rollout |

Watching the **same app** move INCONCLUSIVE → FAIL → PASS makes complete sense: the first change only **improved evidence** and exposed an existing bug, while the second **fixed the bug**. Never call Run 1 "safer" than Run 2 merely because Run 1 showed fewer alerts.

## 22. Exercises: choose PASS, FAIL, or INCONCLUSIVE

Every scenario below is a **hypothetical fixture** under a sample policy blocking confirmed P0/P1 and requiring full evidence across mandatory controls. Determine your answer before reading the key.

### Exercise 1 — Empty scanner output

Semgrep reports 0 alerts. CodeQL has no SARIF because the runner was killed for OOM. API tests and ZAP passed.

**Answer:** **INCONCLUSIVE**, because mandatory CodeQL failed to finish. Recover build/extractor; never call CodeQL a false positive.

### Exercise 2 — Blocker alongside tool error

An A/B API test proves student A views student B's grade. Simultaneously, ZAP timed out.

**Answer:** **FAIL**, keeping `ZAP timeout` in coverage gaps. Verified violations take precedence; missing ZAP still needs resolution.

### Exercise 3 — Valid behavior, stale results

Semgrep, CodeQL, ZAP, and API tests all PASSED on commit `abc`. Release targets commit `def`, which modified a Controller.

**Answer:** **INCONCLUSIVE** for build `def` if policy requires exact-build evidence. Rerun relevant controls against the intended build/commit.

### Exercise 4 — Evidenced false positive

Semgrep flags `getOriginalFilename()` in a Service. Code review shows the filename is used purely as a display label, object keys are server-generated, and files never leave quarantine. Reviewer confirms no unsafe sink; all other checks passed.

**Answer:** Can **PASS** if FP classification meets policy and no blockers/gaps remain. Record suppression scope and rationale without disabling the entire rule.

### Exercise 5 — BOLA test returns 404

Negative test A GET B returns `404`. Yet B GET B also returns `404` because object B was never created.

**Answer:** **INCONCLUSIVE**. Test failed to verify policy; seed object B, assert ownership and positive control.

### Exercise 6 — High suspected finding

CodeQL flags a High source→sink alert, real reachability unverified. Owner hasn't triaged yet; other controls finished cleanly.

**Answer:** **INCONCLUSIVE** if policy requires triaging findings at that tier pre-release. May hold temporarily per risk policy, yet do not claim a confirmed vulnerability from the High label alone.

### Exercise 7 — Non-HTTP build

An internal processing library has no HTTP runtime. Policy approved ZAP as `NOT_APPLICABLE` with clear reasons; remaining controls passed.

**Answer:** **PASS within scope**, given proof of no HTTP surface and valid applicability approval. Never treat deployment-error skips as N/A.

### Exercise 8 — Approved exception

API has a confirmed P1 finding. Risk authority grants a bounded exception with mitigations and expiry matching release scope.

**Answer:** **Security gate = FAIL** on the technical finding. **Release decision** may be `APPROVED_RISK_EXCEPTION` if policy allows; record residual risk, owner, and expiry. Never change gate verdict to PASS.

### Exercise 9 — ZAP sees login page

ZAP baseline returns 0 alerts. Private API pages appear in OpenAPI, yet every live request redirects to login.

**Answer:** **INCONCLUSIVE** for authenticated DAST coverage. Check session/identity, fix context, and test with A/B fixtures.

### Exercise 10 — Policy modified inside PR

A PR drops CodeQL from `required_controls`, lowers `minimum_verified_coverage` from 95% to 0%, and self-declares PASS.

**Answer:** Results untrustworthy due to unapproved policy source. **INCONCLUSIVE** on evidence/integrity or **FAIL** if pipeline security breach proven; release blocked under active policy. Reviewers must load policy from a trusted source.

### Exercise 11 — Regression test blocks every request

A BOLA fix causes everyone to get 403. Negative test A GET B PASSES, while B GET B FAILS.

**Answer:** Fails quality gate. If policy tests prove functional/authorization requirements are violated, **FAIL**; if assertions cannot isolate the cause, return `INCONCLUSIVE` and expand tests. Never declare "BOLA fixed" from a negative assertion alone.

### Exercise 12 — Zero alerts and every control sufficient

Semgrep/CodeQL ran on exact commit/ruleset, tests passed preconditions and positive/negative controls, authenticated ZAP ran on exact staging build, and no confirmed blockers or mandatory untriaged findings remain.

**Answer:** **PASS within verified policy scope**—not a guarantee of zero bugs system-wide or license to skip release approvals.

## 23. Acceptance checklist for a tri-state quality gate

- [ ] Approved `policy_id` and version exist with concrete repo/branch/environment and asset scope.
- [ ] Gate separates `PASS`, `FAIL`, `INCONCLUSIVE`, never using `status != FAIL` to deploy.
- [ ] `NOT_APPLICABLE`, `SKIPPED`, `FALSE_POSITIVE`, and `RISK_ACCEPTED` carry distinct meanings.
- [ ] All mandatory controls come from trusted policy, never PR-submitted lists.
- [ ] At least one healthy **PASS fixture** covers scope with required negative and positive controls.
- [ ] At least one **FAIL fixture** demonstrates a verified confirmed blocking violation.
- [ ] **INCONCLUSIVE fixtures** cover tool errors, timeouts, missing reports, and parse failures.
- [ ] **INCONCLUSIVE fixtures** cover missing controls or skipped jobs.
- [ ] **INCONCLUSIVE fixtures** cover wrong build/commit, ruleset mismatch, and stale evidence.
- [ ] **INCONCLUSIVE fixtures** cover blocked ZAP authentication or unreachable APIs.
- [ ] BOLA fixture tests A/B accounts with an actually existing resource B and explicit policy.
- [ ] Positive controls prove authorized users still function rather than blocking everything.
- [ ] Negative controls assert responses **and** DB/event/cache/file postconditions when needed.
- [ ] Confirmed blocker + scanner fault yields **FAIL with gaps**, masking neither.
- [ ] Untriaged suspected alerts have owners, deadlines, and policy-defined handling.
- [ ] False positives have evidence, reviewer, narrow scope, and suppression review expiry.
- [ ] Never call `0 alerts` PASS when code/databases/modules/routes were insufficiently scanned.
- [ ] Semgrep runs approved rulesets with rules tested against positive/negative fixtures.
- [ ] CodeQL databases cover exact modules/languages/builds with completed query packs and execution.
- [ ] ZAP authenticates exact identities against exact staging deployments; login pages never count as API coverage.
- [ ] Async/worker scenarios supply integration evidence rather than HTTP 202 alone when policy requires.
- [ ] Coverage scopes define denominators and `exercised/asserted/verified` tiers; missing cases are never hidden.
- [ ] Mandatory high-risk cases cannot be traded away for high overall coverage percentages.
- [ ] Reports record build SHA, artifact digest, tool/ruleset/policy versions, timestamps, and run ID.
- [ ] PR/low-trust runner evidence undergoes provenance validation rather than directly authorizing releases.
- [ ] Never expose deploy secrets/credentials to PR code solely to run scanners.
- [ ] Policies, parsers, thresholds, workflows, and branch protection require reviews/checks.
- [ ] Regression/mutation tests cover all three verdicts, specifically preventing fail-open.
- [ ] Pipelines and dashboards log **execution health, coverage, security verdict, and release decision** separately.
- [ ] Both FAIL and INCONCLUSIVE block by default per policy, yet carry distinct reasons.
- [ ] Exceptions (where permitted) specify approver, scope, residual risk, compensating control, and expiry.
- [ ] Never label `risk_accepted` or `mitigated` findings as fixed.
- [ ] Fixed findings retest against the exact deployment/build before closure, not merely PR merge.
- [ ] Reports/logs/tickets omit secrets, session cookies, and real learner data.
- [ ] Every unmet state has a DRI and recovery path; gaps are never deleted to turn pipelines green.
- [ ] Tested at least one tool-fail/missing scenario confirming the gate **does not auto-PASS**.

**Remember:** A trustworthy security quality gate asks not merely "did the scanner alert?" but **"was the policy verified with properly scoped evidence, are there verified violations, and what remains unknown?"**. When a blocker exists, conclude **FAIL**; when evidence is missing with no verified blocker yet, conclude **INCONCLUSIVE**; only when mandatory controls are healthy, coverage is valid, and zero blockers remain is it **PASS within scope**. A suite of pass–fail–inconclusive cases run continuously against the policy engine itself in CI/CD prevents fail-open bugs while reducing both false alerts and false confidence.
