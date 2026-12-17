# Integrating SAST/DAST into a Pipeline with Quality Gates

## Exercise Objectives and Deliverables

In the **DEVSECOPS_SAST_DAST** module, **SAST** (*Static Application Security Testing*) inspects source code/data flows prior to or without running an application, whereas **DAST** (*Dynamic Application Security Testing*) tests the behavior of a running application via requests/responses within an authorized scope. This hands-on exercise combines **Semgrep**, **CodeQL**, and **OWASP ZAP** with a **CI/CD pipeline enforcing security quality gates**.

After this lesson, you can:

1. Design a multi-stage pipeline separating **fast SAST on pull requests**, **deep CodeQL analysis**, **build/unit tests**, **test ring deployment**, **controlled DAST**, **triage**, **quality gates**, and **cleanup**.
2. Define a *stage contract* across stages: each tool outputs artifacts, completion status, and scan scope so the gate never depends on a single exit code.
3. Distinguish **unverified findings**, **confirmed findings requiring fixes**, **evidence-backed false positives**, **time-bounded exceptions**, and **scanner failures**.
4. Write rules blocking promotion of a build to the next environment when a **required scanner failed to run, coverage is incomplete, authentication failed, or risk exceeds thresholds**.
5. Configure SAST and DAST experiments using **synthetic data, test accounts**, approved routes/roles/endpoints, rate limits, and a data cleanup plan.
6. Read sample **JSON/SARIF, request/response, policy, and CI outputs**, spotting reasons a job reports a false green.
7. Implement deduplication from Semgrep/CodeQL/ZAP into a canonical finding and link fixes, deployment revisions, and regression tests.
8. Calculate **coverage** and track gate effectiveness by flaw class, never equating "0 alerts" with "zero vulnerabilities."
9. Practice self-assessment scenarios and check against answers, covering scanner failures, expired exceptions, branch trust, and missing ZAP authentication.

**Lab deliverables** (executable on paper or inside an authorized test repository): pipeline diagram, actor/route matrix, scanner output contract, policy gate table, a simulated CI plan, test-scenario result table, and release decision rationale. **Zero requests need to hit any real system** to complete the conceptual portion; all domains in this lesson are hypothetical examples.

### What capability does this module measure?

It goes beyond knowing three scan commands. A pipeline is considered well designed when:

- **There is proof tools actually scanned the right artifact and right scope.**
- **Infrastructure errors, access failures, or empty reports are never converted into PASS.**
- Risk acceptance follows an **explicit approval workflow**, not a wildcard ignore.
- Developers receive fast feedback while maintaining a **stronger release gate**.
- Traceability exists from finding → owner → fix → test → deployment → gate verdict.

## 1. Lab Setup and Business Context

### 1.1. Hypothetical application

Assume a team develops a Java Spring Boot service called **Reports API** alongside an SPA frontend:

~~~text
Repository: reports-service (simulated source)
Language: Java + Spring Boot
Default branch: main
CI: GitHub Actions / GitLab CI equivalent system
Container image: reports-api:<commit-sha>
Staging/test ring: https://reports.staging.example.test
Production: out of scan scope in this exercise

Test identities:
  MEMBER_A, tenant T1, owns RPT-A
  MEMBER_B, tenant T1, owns RPT-B
  MEMBER_C, tenant T2, owns RPT-C

Read-only endpoints authorized by system owner:
  GET /api/me
  GET /api/reports
  GET /api/reports/{fixture-id}
  GET /health/ready

Do NOT send automatically:
  DELETE/PATCH, payment, bulk export, mail/SMS,
  account administration, login brute-force, external IdP scanning
~~~

**.example.test** is an illustrative domain here, not an instruction to hit a live endpoint. When a real lab provides a test ring, learners use domains and accounts provisioned by administrators.

### 1.2. Three problem categories to recognize

| Group | Illustrative scenario | Tools/evidence |
|---|---|---|
| Source code | Controller accepts reportId and calls repository without a clear owner guard | Semgrep heuristic and CodeQL flow/code review |
| Running application | MEMBER_B can read MEMBER_A's RPT-A data against policy | ZAP request/response observation + API authorization assertions |
| Deployment configuration | API returns missing security headers or leaks metadata | ZAP passive scan paired with triage per app requirements |

**Semgrep/CodeQL do not replace two-principal owner/tenant testing.** Conversely, ZAP crawling only as MEMBER_A with zero alerts does not refute a suspicious SAST code path. Business security scenarios must be tested by **actor–action–object–tenant**, not URL paths alone.

### 1.3. Pre-execution constraints

For DAST, execute only when you have:

- **Target authorization** covering hosts, environment, endpoints, HTTP methods, and test window.
- Low-privilege **test accounts** with credentials pulled from a secret store, never real user accounts.
- **Fixtures RPT-A/RPT-B/RPT-C** with clear owners/tenants cleaned up post-test.
- **Rate/concurrency/time budgets** and stop triggers on `429`, rising `5xx`, login lockouts, identity mismatches, or scope violations.
- Scan mode decision: **passive/baseline first**, **active scans only with explicit approval** against an isolated test ring with controlled side effects.
- Controls protecting raw HTTP traffic and artifacts containing tokens, cookies, or session data.

Permission to use staging **does not implicitly authorize** launching an active scanner blasting payloads. If scope or fixtures are missing, mark **BLOCKED_SCOPE** rather than "ramping up scanning" to bypass limits.

## 2. Pipeline Design: Where Do Quality Gates Sit?

### 2.1. Two execution tracks to separate

**Track A — Fast pull request feedback, without sensitive secrets:**

~~~text
Checkout source on a low-privilege runner
  -> Detect source/build changes
  -> Semgrep SAST per pinned rule profile
  -> CodeQL SAST or independent check results
  -> Unit/security unit tests
  -> Normalize results + scanner-health
  -> PR gate: block confirmed new findings / missing required jobs
~~~

**Track B — Controlled staging/release verification:**

~~~text
Provenance-verified and approved artifact
  -> Deploy that exact artifact to the test ring
  -> Provision test users/fixtures
  -> Verify readiness, identity, and API positive controls
  -> ZAP passive/baseline and approved guided requests in scope
  -> Verify auth/route/role coverage
  -> Correlate findings and check exception validity
  -> Release quality gate / approval
  -> Cleanup/revoke test assets
~~~

Reason for separation: a fork PR or unreviewed change may contain build scripts, dependency hooks, workflow steps, or code capable of reading environment variables. **Never inject DAST secrets into jobs executing untrusted PR content.** Organizational artifact provisioning and execution controls must prevent untrusted artifacts from exfiltrating secrets when run.

### 2.2. Overview diagram

~~~mermaid
flowchart TD
    A[PR / commit] --> B[Build + unit tests]
    A --> C[Semgrep SAST]
    A --> D[CodeQL SAST]
    B --> E[Static scan-health + findings normalization]
    C --> E
    D --> E
    E --> F{PR security gate}
    F -->|HOLD| G[Review / fix / authorized exception]
    F -->|PASS| H[Approved artifact + trusted deployment]
    H --> I[Staging deploy + lab fixtures]
    I --> J[Auth, health and route preflight]
    J --> K{DAST readiness?}
    K -->|No| L[BLOCKED / INCONCLUSIVE]
    K -->|Yes| M[ZAP passive + approved guided tests]
    M --> N[DAST scan-health, coverage and findings]
    N --> O{Release security gate}
    O -->|HOLD| P[Triage / fix / escalation]
    O -->|PASS| Q[Next release stage by authorized workflow]
    I --> R[Cleanup test fixtures and credentials]
    M --> R
    O --> R
~~~

The **cleanup** path must run **even if DAST or the gate fails**. If a write test corrupts a fixture, cleanup failures should be reported separately and can put the release on HOLD.

### 2.3. A quality gate is more than `exit_code == 0`

A scan exiting 0 may mean only that the process **finished running**, not that **all security acceptance criteria passed**. Distinguish at minimum:

| Signal category | Check | Failure example |
|---|---|---|
| **Tool execution** | Did the command/process finish cleanly? | CodeQL process crash |
| **Output integrity** | Is the report valid, matching schema and revision? | Empty JSON, SARIF parse failure |
| **Scan scope** | Right repo, files, build SHA, target, and routes? | SAST excludes entire source directory |
| **Authentication health** | Did ZAP keep the right test principal and active session? | ZAP sees only the login page |
| **Coverage** | Were mandatory route/actor/role classes tested? | 0/16 private route pairs |
| **Finding policy** | Do confirmed issues exceed thresholds? New vs baseline? | Unresolved new Critical |
| **Exception governance** | Are exceptions still valid and properly scoped? | Approval expired yesterday |
| **Decision propagation** | Do branch protection/deploys actually block? | Red dashboard yet deploy still proceeds |

Zero alerts with `scan scope = 0` is not "0 vulnerabilities." Conversely, a scanner-assigned HIGH finding is not yet proof of exploitability; severity mapping, confidence, policy expectations, and triage are needed.

### 2.4. Stage contract: what must each job emit?

| Job | Input | Required output | Failures to surface |
|---|---|---|---|
| Build/test | Commit + dependency lock | Artifact digest, test report, build status | BUILD_FAILED, TEST_FAILED |
| Semgrep | Commit + pinned rules | JSON/SARIF, scanned files, tool/rules version | SCAN_FAILED, ZERO_COVERAGE |
| CodeQL | Commit + language/build capture | SARIF, database/analysis status, query pack | SCAN_FAILED, ANALYSIS_INCOMPLETE |
| Deploy | Artifact digest + approved environment | Deployment attestation, URL, SHA | WRONG_ARTIFACT, DEPLOY_FAILED |
| ZAP | Test ring + Context + test users | HTTP/alert report, auth status, coverage | BLOCKED_AUTH, OUT_OF_SCOPE |
| Triage | Canonical findings + evidence | Issue state, owner, fix or exception ref | NEEDS_REVIEW |
| Gate | All validated stage reports + policy | PASS/HOLD + reasons | MISSING_REQUIRED_EVIDENCE |
| Cleanup | Fixture manifest + test credentials | Cleanup status | CLEANUP_FAILED |

**Never upload a lone HTML/ZAP report while omitting job-health and scope metadata.** Without provenance from trusted sources, the gate cannot verify which commit a report represents.

## 3. Preparing the Repository and Test Data

### 3.1. Suggested lab structure

~~~text
reports-service/
  src/
    main/java/.../ReportController.java
    main/java/.../ReportService.java
    test/java/.../ReportSecurityTest.java
  build.gradle.kts
  .ci/
    semgrep-rules.yml
    security-policy.yml
    approved-zap-plan.yml
    gate-input.example.json
    evaluate-gate.py
  .github/workflows/
    pr-security.yml
    staging-security.yml
  artifacts/                (generated on CI runner only, never committed)
    semgrep.json
    codeql.sarif
    zap.json
    scanner-health.json
    coverage.json
    gate-decision.json
~~~

This is an **outline of files a project might need**, not an instruction to create these files on your local host while reading. Creating and running workflows must align with repository policies, permissions, build systems, and approved tool versions.

### 3.2. Provenance metadata must be consistent

A logical metadata example:

~~~yaml
# Internal metadata contract, not a native file consumed by scanners directly.
run_id: "lab-run-2026-12-08-01"
source_commit: "c120-example"
build_artifact_digest: "sha256:<EXAMPLE_DIGEST>"
deployment_environment: "staging"
deployed_source_commit: "c120-example"
semgrep_rule_profile: "repo-rules-v2"
codeql_query_profile: "java-security-v1"
zap_policy_profile: "passive-readonly-v1"
security_gate_policy: "security-gate-v1"
report_as_of: "2026-12-08T00:00:00+07:00"
~~~

A self-declared source SHA inside a PR-authored payload **is not trusted attestation**. CI must collect source revisions, image digests, and deployment statuses from trusted steps. Compare CodeQL findings on `c120` with ZAP results on `c120` only when both genuinely analyze **the exact same code path and running build**.

### 3.3. Account and privilege matrix

| Principal | Operation | Object | Expected |
|---|---|---|---|
| ANONYMOUS | GET /api/reports/RPT-A | RPT-A | No data disclosed |
| MEMBER_A | GET /api/reports/RPT-A | Owner A/T1 | 200 with fixture A data |
| MEMBER_B | GET /api/reports/RPT-B | Owner B/T1 | 200 with fixture B data |
| MEMBER_B | GET /api/reports/RPT-A | Owner A/T1 | Denied per owner policy |
| MEMBER_C | GET /api/reports/RPT-A | Owner A/T1 | Denied per tenant policy |

An admin account cannot stand in for MEMBER_B/C when testing object permissions. **Positive controls** A GET A and B GET B must pass prior to negative test B GET A; if B is unauthenticated, an HTTP `401` does not prove owner enforcement. Likewise, HTTP `403` blocked early by CSRF/WAF does not prove business authorization.

### 3.4. Reproducible dataset

Each run should carry a fixture manifest:

~~~json
{
  "run_id": "lab-run-01",
  "users": [
    {"id": "MEMBER_A", "tenant": "T1"},
    {"id": "MEMBER_B", "tenant": "T1"},
    {"id": "MEMBER_C", "tenant": "T2"}
  ],
  "reports": [
    {"id": "RPT-A", "owner": "MEMBER_A", "tenant": "T1", "state": "READY"},
    {"id": "RPT-B", "owner": "MEMBER_B", "tenant": "T1", "state": "READY"},
    {"id": "RPT-C", "owner": "MEMBER_C", "tenant": "T2", "state": "READY"}
  ]
}
~~~

This manifest is synthetic data and **holds no credentials**. If test data is provisioned through mutation APIs, use a **dedicated authorized fixture/setup job**, namespaced per run, idempotent or checked prior to retry, and cleaned up afterward. Never let an active crawler hit DELETE/PATCH without scope.

### 3.5. Lab readiness criteria

Before actual scanning:

1. Staging reports running the exact artifact SHA.
2. API health returns expected readiness without abnormal `429`/`5xx`.
3. Each test MEMBER's session is valid and confirms the right identity/tenant.
4. `GET /api/reports/RPT-A` as A returns the right JSON fixture.
5. `GET /api/reports/RPT-B` as B returns the right JSON fixture.
6. API routes/methods sit within the approved allowlist; no redirects leave scope.
7. Runner holds bounded CPU/memory/time, secret controls, and least-privilege cleanup.

**Skipping readiness just to force a ZAP report produces fake coverage.** Whenever prerequisites fail, set `FAIL_SETUP`/`BLOCKED_AUTH`/`BLOCKED_SCOPE` and state the reason explicitly.

## 4. SAST Step 1 — Semgrep: Fast Scans with Rule Profiles

### 4.1. Purpose

Semgrep excels at catching unsafe code patterns and enforcing org standards directly on pull requests. However:

- **Pattern rules** spot suspicious constructs without proving exploitability by themselves.
- Taint/dataflow rules vary in scope and capability by engine/edition/version.
- Purely syntactic matches can miss wrappers, annotations, reflection, or dynamic policies.
- Findings require reviewing **source, sink, guard, and context**, particularly for authorization.

### 4.2. Example heuristic custom rule for initial discovery

Suppose a project wants to review overly broad API authorizations:

~~~yaml
# .ci/semgrep-rules.yml — illustrative rule; must be tested on real source.
rules:
  - id: lab.spring.api-permit-all-review
    languages: [java]
    severity: WARNING
    message: "Review broad API permitAll: confirm all matched routes are public."
    pattern: $AUTH.requestMatchers("/api/**").permitAll()
    metadata:
      category: security
      cwe: "CWE-862: Missing Authorization"
~~~

**This is purely heuristic.** It looks for a single call shape without proving the config truly opens the API, since Spring Security involves multiple filter chains, matchers, method security, and ordering. Conversely, not matching the rule **does not prove every route is guarded**. Before putting a rule in a gate, write **positive and negative rule tests** tailored to your framework/version.

### 4.3. Common Semgrep command

Assuming the pinned version is installed inside a test runner:

~~~bash
mkdir -p artifacts
semgrep scan \
  --config .ci/semgrep-rules.yml \
  --json \
  --output artifacts/semgrep.json
~~~

This command illustrates **CLI usage**, not execution inside this lesson. Flags, schemas, and ruleset access vary across versions; validate on your controlled CI environment. On Windows PowerShell runners, Bash backslash line continuations do **not apply verbatim**.

### 4.4. Mandatory fields beyond finding count

A stage record needs:

~~~json
{
  "tool": "semgrep",
  "required": true,
  "execution": "COMPLETE",
  "report_valid": true,
  "source_sha": "c120-example",
  "rule_profile": "repo-rules-v2",
  "source_files_expected": 120,
  "source_files_inspected": 120,
  "finding_count": 2
}
~~~

Numbers above are **illustrative fixtures**; Semgrep does not natively emit this exact stage-contract JSON. A CI adapter/collector must derive coverage from trusted outputs and validate integrity. Exiting 0 with **source_files_inspected = 0** must trigger `SCAN_HEALTH_FAILED` whenever source scanning is required.

### 4.5. Integrating Semgrep into gates without equating alert counts to flaws

Semgrep JSON carries locations, rule IDs, severities, and finding metadata. Gates can prioritize **new findings on changed code** for rapid PR feedback, provided you:

- Keep reliable baselines, rule versions, and triage states.
- Never ignore existing CRITICAL/HIGH risks at release if policy requires a clean risk inventory.
- Never treat rule suppression as remediation.
- Prevent developers from modifying policy files to disable all rules for an unreviewed PASS.
- Link evidence to source SHA, path/line, and canonical finding ID.

In a PR, an alert disappearing can result from **config edits, renamed files, excluded source directories**, or an actual fix. Compare pre- and post-PR source scope and rules to tell them apart.

## 5. SAST Step 2 — CodeQL: Analyzing Code Paths and Builds

### 5.1. Role of CodeQL

CodeQL builds a program database and runs queries analyzing source structure, control flow, and data flow depending on language, query suite, and build/extraction mode. For Java/Spring:

- Helpful for tracing data flows from requests to sinks and finding missing sanitization/authorization points to inspect.
- Cannot fully understand organizational **business owner/tenant policies** out of the box from a generic query.
- Result quality hinges on a **properly extracted database**, valid dependencies/builds, and query packs.
- An empty SARIF file means nothing if the database failed to capture the target sources.

### 5.2. Two integration approaches

| Method | When to use | Must verify |
|---|---|---|
| **CodeQL CLI on CI runner** | Need internal control over DB, build, and reports | CLI version, language, query suite, build command, output |
| **Official CodeQL CI action/integration** | Platform offers native workflow support | Approved action version, permissions, build capture, completion status |

Do not assume a successful SARIF upload **proves** CodeQL analyzed all code. Gates require database/analysis health, source scope, and SHA.

### 5.3. Illustrative CodeQL CLI commands

With the CLI and Java query pack installed and authorized:

~~~bash
# Illustrative syntax; verify flags against your pinned CLI version.
codeql database create build/codeql-db \
  --language=java \
  --source-root=. \
  --command="./gradlew --no-daemon clean classes"

codeql database analyze build/codeql-db \
  <APPROVED_JAVA_QUERY_SUITE_OR_PACK> \
  --format=sarif-latest \
  --output=artifacts/codeql.sarif
~~~

Never swap the placeholder for an arbitrary query suite to serve as a production gate. Some extraction methods or languages require no build command like Java does; match configuration to project and version. Ensure valid tool caches, JDK, dependencies, license/service compliance, and intact **database creation + analysis** results.

### 5.4. Reading SARIF accurately

SARIF typically exhibits a structure like:

~~~json
{
  "version": "2.1.0",
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "CodeQL",
          "rules": [
            {"id": "java/example-query", "shortDescription": {"text": "Example finding"}}
          ]
        }
      },
      "results": [
        {
          "ruleId": "java/example-query",
          "level": "warning",
          "message": {"text": "Review this potential security data flow"}
        }
      ]
    }
  ]
}
~~~

This is **abbreviated SARIF** for reading the concept; real outputs carry locations, fingerprints, thread flows, and rule metadata per query. **A single result never proves exploitability.** For BOLA, correlate method-level authorization, service guards, owners/tenants, and API tests. A SARIF file with an empty `runs` array or missing report cannot count as "zero findings" when CodeQL is a required scanner.

### 5.5. CodeQL state fed into the gate

~~~text
Required inputs:
  source_sha == expected_sha
  language == Java / relevant project language
  database/extraction == success
  analysis == success
  query suite == approved version
  report parse == success
  coverage/source scope == expected

If any required precondition fails:
  CODEQL_SCAN_INCOMPLETE -> HOLD
Else:
  send findings to normalization and triage
~~~

For docs-only PRs touching no code, policy may permit a **declared and verified skip**; this differs completely from a mandatory CodeQL job vanishing because a PR edited workflow YAML.

## 6. DAST Step — OWASP ZAP on the Test Ring

### 6.1. What extra dependencies does DAST have compared to SAST?

ZAP requires a **running application, authorized routes, valid fixtures, and live authenticated sessions** to evaluate private APIs. Without these prerequisites, DAST can emit zero alerts merely because:

- The container deployed the wrong artifact or the service wasn't ready.
- The scanner targeted the wrong base URL or got redirected to login.
- The API is only called from an SPA after JS interaction, which a basic crawler fails to trigger via XHR.
- Fixtures omit RPT-A/RPT-B, producing all `404` responses.
- MEMBER_A lacks cookies/tokens or reuses MEMBER_B's token.
- The access token expired mid-run, turning all private API calls into `401`.
- The Context omits include regexes or the scan job excluded key routes.

Hence **DAST quality gates must run a preflight phase** instead of launching baseline/active scans blindly and reading alert totals.

### 6.2. Approved scope

~~~text
Allowed host: reports.staging.example.test
Allowed read-only paths:
  GET /api/me
  GET /api/reports
  GET /api/reports/RPT-A
  GET /api/reports/RPT-B
  GET /api/reports/RPT-C
  GET /health/ready

Not automatically allowed:
  DELETE /api/reports/*
  PATCH /api/reports/*
  POST /auth/login repeated attempts
  API admin routes
  third-party identity/payment domains
  production
~~~

**URL Context alone is not always sufficient** to constrain HTTP methods when one path accepts GET/PATCH/DELETE. Request-sending steps must be governed via **approved test harnesses/job policies/network controls**. Assess whether browsers or crawlers following links could trigger side effects beforehand.

### 6.3. Preflight verified via positive controls

A valid sequence:

~~~text
1. Check /health/ready and deployed artifact SHA.
2. Verify MEMBER_A authenticated:
   GET /api/me -> principal=MEMBER_A, tenant=T1.
3. Verify MEMBER_A positive:
   GET /api/reports/RPT-A -> 200 JSON, id=RPT-A.
4. Verify MEMBER_B authenticated:
   GET /api/me -> principal=MEMBER_B, tenant=T1.
5. Verify MEMBER_B positive:
   GET /api/reports/RPT-B -> 200 JSON, id=RPT-B.
6. Verify scope and traffic policy.
7. Only then start approved DAST collection/checks.
~~~

If step 3 returns login HTML `200` instead of JSON, **never mark the positive control PASS**. If step 4 returns principal A instead of B, halt immediately for **IDENTITY_MISMATCH**. Both cases must log into scan-health and block false DAST coverage publication.

### 6.4. Passive/baseline first; active only with separate approval

OWASP ZAP supports passive scanning and baseline utilities/jobs depending on version/add-on. A common invocation inside an authorized ZAP container:

~~~bash
# Example against an authorized hypothetical staging environment.
zap-baseline.py \
  -t https://reports.staging.example.test \
  -J artifacts/zap.json \
  -r artifacts/zap.html \
  -m 2
~~~

This introduces common flags: target, JSON/HTML reports, and spider duration. **Never run commands without permission and a real authorized environment.** Baseline sends requests to discover URLs even though passive rules send no attack payloads; even GET requests can cause side effects in poorly designed apps. Bound Context, traffic, and scope; verify flag/exit semantics against your pinned ZAP image.

**Never switch to full active scan merely to patch over missing coverage.** Active probes mutate/create/delete data and add load; they require isolated test rings, approval, rollback, rate limits, and explicit test cases.

### 6.5. ZAP cannot verify all BOLA/BFLA automatically

Access testing requires **actor, action, object, and policy**. For instance:

| Case | Session | Request | Expected | Role |
|---|---|---|---|---|
| P1 | A, verified | GET RPT-A | 200 + A's JSON | Positive control |
| P2 | B, verified | GET RPT-B | 200 + B's JSON | Positive control |
| N1 | B, verified | GET RPT-A | No A JSON exposed | Negative authorization |
| N2 | C, verified | GET RPT-A | No tenant T1 data exposed | Negative authorization |
| N3 | Anonymous | GET RPT-A | No data exposed | Anonymous control |

A generic crawler does not inherently know **RPT-A belongs to A**. Approved API/integration assertions can execute requests under the right sessions while routing traffic through ZAP for inspection. **A `401` due to missing auth** is not a PASS for N1; **a `403` from CSRF/WAF** does not prove an ownership guard exists.

### 6.6. DAST coverage is an independent contract

~~~json
{
  "tool": "zap",
  "execution": "COMPLETE",
  "report_valid": true,
  "environment": "staging",
  "deployed_sha": "c120-example",
  "approved_scope": true,
  "authenticated_users_verified": ["MEMBER_A", "MEMBER_B", "MEMBER_C"],
  "required_actor_route_pairs": 12,
  "valid_actor_route_pairs": 12,
  "blocked_auth": 0,
  "out_of_scope_requests": 0,
  "passive_alerts": 3
}
~~~

This is a **normalized test-harness output**, not verbatim native ZAP JSON. `passive_alerts = 0` can be acceptable once valid coverage confirms executed rules raised no alerts; if **`valid_actor_route_pairs = 0`**, the only sound conclusion is **zero assurance for those routes**.

### 6.7. Stop conditions and cleanup

Stop or throttle when:

- Scanner triggers rising `429` or `503` responses.
- Accounts lock out or show repeated failed logins.
- A runner emits requests to out-of-scope hosts.
- A session labeled MEMBER_B returns principal MEMBER_A.
- Write/delete requests occur outside the test plan.
- Real customer data or PII appears in logs.

Post-scan: save **redacted reports, versions, coverage, and reason codes**; clean up run fixtures and revoke test credentials when appropriate; never publish raw ZAP sessions carrying cookies/bearer tokens in public artifacts.

## 7. Normalizing Findings and Building Gate Policies

### 7.1. Why not simply add scanner JSON totals together?

Tools assign **severity, confidence, location, fingerprints, and results** differently. One root cause may appear simultaneously in Semgrep, CodeQL, and ZAP/API traffic tests. Never:

- Sum alerts across all three as the count of **confirmed vulnerabilities**.
- Map every WARNING to HIGH and block every build without triage.
- Downgrade a real vulnerability's severity just because a scanner reports low confidence.
- Compare reports across differing rule profiles and claim "10 issues fixed."
- Ignore all alerts labeled "existing" without review and policy backing.

Instead, build pinned-schema **adapters** mapping results into a **canonical finding model** while preserving source evidence.

### 7.2. Canonical finding model

~~~json
{
  "id": "SEC-142",
  "root_cause": "report-owner-guard-review",
  "asset": "reports-api",
  "environment": "staging",
  "source_sha": "c120-example",
  "status": "CONFIRMED",
  "severity": "HIGH",
  "introduced_in_change": true,
  "owner": "team-reports",
  "sources": [
    {"tool": "semgrep", "rule": "lab.spring.api-permit-all-review"},
    {"tool": "codeql", "rule": "java/example-query"},
    {"tool": "api-test", "case": "MEMBER_B_READ_RPT_A"}
  ],
  "exception_ref": null,
  "verification_evidence_ref": "restricted-evidence/SEC-142"
}
~~~

This is an **internal exercise model**, not native output from any scanner. Root-cause grouping requires human or evidence-backed review logic: two findings in distinct assets/tenants can share a CWE without sharing remediation scope. Keep source links intact after deduplication.

### 7.3. Triage statuses

| Status | Basis | Impact on gate |
|---|---|---|
| **NEW/NEEDS_REVIEW** | Flagged by tool, unverified | High severity/impact typically triggers HOLD for triage per policy |
| **CONFIRMED** | Sufficient evidence of policy violation | Evaluated by severity/scope for BLOCK or exception |
| **FALSE_POSITIVE** | Review proves non-issue in context | Does not block on that finding; retain evidence and reviewer |
| **DUPLICATE** | Mapped onto another canonical finding | Avoids double counting while keeping source traces |
| **REMEDIATED_UNVERIFIED** | PR/fix exists yet unverified on exact artifact | Must not count as CLOSED |
| **CLOSED_VERIFIED** | Fixed and tests/review pass in scope | No longer an open risk in that gate |
| **ACCEPTED_TEMPORARILY** | Exception has approval, expiry, scope, mitigation | Allowed only if policy permits that risk class and terms remain valid |

Never equate Semgrep or CodeQL dismissal/suppression buttons with **risk acceptance approval**. A time-bounded exception for staging does not carry over automatically to production.

### 7.4. Three gate evaluation tiers

**Tier A — Evidence/scan health:**

- Required stages ran; outputs parsed cleanly; exact source SHA, build, and rule profiles match.
- Semgrep/CodeQL cover expected source scope.
- DAST targeted the right host, valid test users, auth health, and required coverage.
- Zero out-of-scope requests, fixture failures, or missing mandatory fields.

**Tier B — Finding policy:**

- Open confirmed high/critical risks must be fixed or hold a policy-permitted exception.
- Un-triaged high-impact candidates hold per workflow.
- False positives carry explicit evidence, not just an Ignore click.
- Baselines and exceptions declare scope, expiration, and approver.

**Tier C — Enforcement propagation:**

- A **HOLD** outcome causes the required check to fail or enforces a real block.
- Protected branches, environment approvals, or deploy controllers **check status on the exact artifact**.
- Required checks cannot be bypassed by renaming workflows, dropping jobs, or supplying a PR-authored PASS report.

### 7.5. Typical outcome decision matrix

| Scan health | Finding state | Exception | Suggested decision |
|---|---|---|---|
| PASS, coverage intact | No verified blockers | N/A | **PASS in scope**, subject to other gates |
| PASS, coverage intact | New confirmed HIGH | None | **HOLD_SECURITY** |
| PASS, coverage intact | Confirmed HIGH | Approved, valid, matching scope, policy allows | **EVALUATE_REMAINING_CONTROLS** |
| PASS, coverage intact | Confirmed CRITICAL | Exception exists yet policy forbids CRITICAL exceptions | **HOLD_SECURITY** |
| CodeQL extraction FAILED | 0 findings | Any | **HOLD_EVIDENCE** |
| ZAP auth failure | 0 alerts | Any | **HOLD_EVIDENCE** |
| ZAP private coverage 0/12 | 0 alerts | Any | **HOLD_EVIDENCE** |
| PASS | HIGH pending triage | Unclear | **HOLD_REVIEW** per policy |
| PASS | Fix merged yet unverified | N/A | **NOT_VERIFIED_CLOSED** |
| PASS | Confirmed HIGH | Expired exception | **HOLD_SECURITY** |
| PASS | No blockers | N/A yet cleanup failed | **HOLD_OPERATIONS** if cleanup required |

**PASS in scope** never means "the application is completely secure." It verifies solely that **required checks executed and passed** under published policy, rule versions, and coverage.

### 7.6. Tool-agnostic sample policy

~~~yaml
# POLICY MODEL ONLY, NOT AN EXECUTABLE ZAP/CI CONFIG.
policy_version: "gate-v1"
required_on_pull_request:
  - build
  - unit_tests
  - semgrep
  - codeql
required_on_staging_release:
  - build_provenance
  - semgrep
  - codeql
  - test_deployment
  - zap_auth_and_coverage
  - zap_passive_review
  - fixture_cleanup
block_if:
  - required_scan_missing_or_invalid
  - source_or_deployment_sha_mismatch
  - required_coverage_below_threshold
  - confirmed_unaccepted_high_or_critical
  - unresolved_high_impact_candidate_pending_review
  - exception_expired_or_scope_mismatch
  - cleanup_failed
exceptions:
  must_be_approved_by_authorized_risk_owner: true
  must_have_expiry: true
  match_exact_finding_asset_environment: true
  critical_default: not_eligible_for_exception
~~~

In real environments, confirm **risk thresholds, skip allowances, approval authorities, required stages, and enforcement paths** with owners. This YAML serves purely as a contract for implementation inside your policy engine/test harness.

## 8. Hands-On: Building a Verifiable Gate Evaluator

### 8.1. Normalized input

Suppose a trusted CI adapter validated raw reports and emitted **gate-input.json**:

~~~json
{
  "run": {
    "phase": "release",
    "source_sha": "c120-example",
    "deployed_sha": "c120-example",
    "asset": "reports-api",
    "environment": "staging",
    "as_of": "2026-12-08T00:00:00+07:00"
  },
  "stages": {
    "semgrep": {"status": "COMPLETE", "report_valid": true, "coverage_ok": true, "sha": "c120-example"},
    "codeql": {"status": "COMPLETE", "report_valid": true, "coverage_ok": true, "sha": "c120-example"},
    "zap": {"status": "COMPLETE", "report_valid": true, "coverage_ok": true, "sha": "c120-example"}
  },
  "dast": {
    "scope_ok": true,
    "identity_ok": true,
    "required_actor_route_pairs": 12,
    "valid_actor_route_pairs": 12,
    "out_of_scope_requests": 0
  },
  "findings": [
    {
      "id": "SEC-142",
      "status": "CONFIRMED",
      "severity": "HIGH",
      "asset": "reports-api",
      "environment": "staging"
    }
  ],
  "exceptions": []
}
~~~

This fixture describes **one confirmed HIGH flaw lacking an exception**, so despite complete scanner reports, the release gate must emit **HOLD_SECURITY**. When simulating zero findings, empty `findings` rather than dropping a required stage.

### 8.2. Separating illustrative inputs from trusted sources

In reality, never allow a PR to supply a `gate-input.json` declaring `coverage_ok: true` and accept it as proof. Real values must derive as follows:

- build SHAs from trusted build/deploy attestations;
- scanner statuses from runner/tool invocations and validated outputs;
- DAST identity/coverage from test harnesses executing assertions;
- severity/triage/exceptions from access-controlled governance registries;
- policy from a security-owner-approved source uneditable by PRs;
- evidence carrying version, timestamp, and access controls.

The evaluator below teaches **gating mechanics**; production deployments need signature/provenance checks, strict schemas, CI IAM hardening, adversarial testing, and audit logging.

### 8.3. Evaluation order

~~~mermaid
flowchart TD
    A[Load validated gate-input] --> B{Input schema + provenance OK?}
    B -->|No| C[HOLD_EVIDENCE]
    B -->|Yes| D{Required scanners and coverage OK?}
    D -->|No| C
    D -->|Yes| E[Normalize and resolve canonical findings]
    E --> F{Confirmed blocker / review required?}
    F -->|No| G[PASS this security gate]
    F -->|Yes| H{Allowed exception valid and scoped?}
    H -->|No| I[HOLD_SECURITY]
    H -->|Yes| J{Risk category eligible for exception?}
    J -->|No| I
    J -->|Yes| G
~~~

**Exceptions are evaluated only after scanner health passes**; an exception for one finding cannot excuse CodeQL failing to run or ZAP losing authentication.

### 8.4. Standardized reason codes

| Code | Meaning | Suggested remediation |
|---|---|---|
| BUILD_MISMATCH | Scanner or deployment differs in SHA | Redeploy/rescan exact artifact |
| MISSING_REQUIRED_STAGE | Mandatory stage record absent | Fix workflow and permissions |
| REPORT_INVALID | Corrupted/unparseable report | Fix adapter/tool |
| ZERO_SAST_COVERAGE | Mandatory source files omitted | Fix include/exclude, build extraction |
| BLOCKED_AUTH | ZAP lost valid session | Fix login flow and identity assertions |
| PARTIAL_DAST_COVERAGE | Missing mandatory actor–route pairs | Fix fixtures/seeds, rerun |
| OUT_OF_SCOPE | Scanner hit out-of-scope host/path | Stop, audit plan, notify owner |
| CONFIRMED_BLOCKER | Risk exceeds policy threshold | Fix or escalate risk review |
| EXCEPTION_EXPIRED | Approval passed expiration | Escalate/reapprove properly |
| EXCEPTION_SCOPE_MISMATCH | Approval omits target asset/env | Never expand acceptance implicitly |
| NEEDS_REVIEW | High-impact candidate awaits triage | Security reviewer evaluates |
| CLEANUP_FAILED | Test resources not cleaned up | Revoke/clean up and alert owner |

Reason codes must be **stable and testable**. Gate decisions should pair a **human-readable summary** with machine codes so branch protection, dashboards, and incident workflows stay consistent.

### 8.5. Minimal Python evaluator for learning decision logic

Below is a **reference evaluator for normalized, validated fixtures**, not a production policy engine. It separates **HOLD_EVIDENCE** (missing proof), **HOLD_SECURITY** (unaccepted risk), and **PASS**.

~~~python
# evaluate-gate.py — educational model, not for direct production use.
import json
import sys
from datetime import datetime


REQUIRED_STAGES = ("semgrep", "codeql", "zap")
REVIEW_STATES = {
    "NEW", "NEEDS_REVIEW", "CONFIRMED",
    "REMEDIATED_UNVERIFIED", "ACCEPTED_TEMPORARILY",
}
KNOWN_STATES = REVIEW_STATES | {
    "FALSE_POSITIVE", "DUPLICATE", "CLOSED_VERIFIED",
}
SEVERITIES = {"CRITICAL", "HIGH", "MEDIUM", "LOW"}


def parse_time(value):
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise ValueError("Gate time must include timezone offset")
    return dt


def has_valid_exception(finding, exceptions, run_time):
    for item in exceptions:
        if item.get("finding_id") != finding["id"]:
            continue
        if item.get("asset") != finding["asset"]:
            continue
        if item.get("environment") != finding["environment"]:
            continue
        if item.get("status") != "APPROVED":
            continue
        if not item.get("approved_by"):
            continue
        if item.get("mitigations_verified") is not True:
            continue
        until = parse_time(item["valid_until"])
        if until >= run_time:
            return True
    return False


def evaluate(report):
    run = report["run"]
    expected_sha = run["source_sha"]
    run_time = parse_time(run["as_of"])
    errors = []
    blockers = []

    if run["phase"] != "release":
        errors.append("WRONG_GATE_PHASE")
    if run["deployed_sha"] != expected_sha:
        errors.append("BUILD_MISMATCH")
    if not expected_sha or not run["asset"] or not run["environment"]:
        errors.append("MISSING_PROVENANCE")

    for name in REQUIRED_STAGES:
        stage = report["stages"].get(name)
        if not isinstance(stage, dict):
            errors.append("MISSING_REQUIRED_STAGE:" + name)
            continue
        if stage.get("status") != "COMPLETE":
            errors.append("SCAN_INCOMPLETE:" + name)
        if stage.get("report_valid") is not True:
            errors.append("REPORT_INVALID:" + name)
        if stage.get("coverage_ok") is not True:
            errors.append("COVERAGE_INVALID:" + name)
        if stage.get("sha") != expected_sha:
            errors.append("SCANNER_SHA_MISMATCH:" + name)

    dast = report["dast"]
    expected = dast["required_actor_route_pairs"]
    valid = dast["valid_actor_route_pairs"]
    if not isinstance(expected, int) or expected <= 0:
        errors.append("INVALID_COVERAGE_DENOMINATOR")
    elif not isinstance(valid, int) or valid < expected:
        errors.append("PARTIAL_DAST_COVERAGE")
    if dast["scope_ok"] is not True:
        errors.append("OUT_OF_SCOPE")
    if dast["identity_ok"] is not True:
        errors.append("BLOCKED_AUTH")
    if dast["out_of_scope_requests"] != 0:
        errors.append("OUT_OF_SCOPE_REQUESTS")

    findings = report["findings"]
    exceptions = report["exceptions"]
    if not isinstance(findings, list) or not isinstance(exceptions, list):
        raise ValueError("Findings and exceptions must be arrays")

    for finding in findings:
        required = ("id", "status", "severity", "asset", "environment")
        if any(key not in finding for key in required):
            raise ValueError("Incomplete canonical finding")
        state = finding["status"]
        severity = finding["severity"]
        if state not in KNOWN_STATES or severity not in SEVERITIES:
            raise ValueError("Unknown state or severity")
        if finding["asset"] != run["asset"]:
            errors.append("FINDING_ASSET_SCOPE_MISMATCH")
        if finding["environment"] != run["environment"]:
            errors.append("FINDING_ENV_SCOPE_MISMATCH")
        if severity not in ("HIGH", "CRITICAL") or state not in REVIEW_STATES:
            continue
        if state in ("NEW", "NEEDS_REVIEW", "REMEDIATED_UNVERIFIED"):
            blockers.append("NEEDS_REVIEW:" + finding["id"])
            continue
        # Sample policy disallows exceptions for CRITICAL.
        if severity == "CRITICAL":
            blockers.append("CRITICAL_BLOCKER:" + finding["id"])
            continue
        if not has_valid_exception(finding, exceptions, run_time):
            blockers.append("HIGH_UNACCEPTED:" + finding["id"])

    if errors:
        return 2, "HOLD_EVIDENCE", errors
    if blockers:
        return 1, "HOLD_SECURITY", blockers
    return 0, "PASS", ["REQUIRED_CHECKS_VALID_IN_SCOPE"]


def main():
    try:
        with open(sys.argv[1], "r", encoding="utf-8") as source:
            report = json.load(source)
        exit_code, decision, reasons = evaluate(report)
    except (OSError, IndexError, KeyError, TypeError, ValueError) as exc:
        print(json.dumps({
            "decision": "HOLD_EVIDENCE",
            "reasons": ["INVALID_INPUT", type(exc).__name__],
        }))
        return 2
    print(json.dumps({"decision": decision, "reasons": reasons}))
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
~~~

Run inside a **controlled lab sandbox** once learners create the script and input:

~~~bash
python .ci/evaluate-gate.py artifacts/gate-input.json
~~~

**Sample exit code convention:** 0 = PASS; 1 = HOLD_SECURITY; 2 = HOLD_EVIDENCE. This is a **lab-defined convention**, not native exit codes emitted by Semgrep/CodeQL/ZAP.

### 8.6. What in the sample script falls short of production?

While checking core invariants, production systems also need:

- **Strict JSON schemas** and typed/signed attestations from a trusted pipeline, not ad-hoc field lookups.
- Protections preventing **PRs from editing policy/evaluators**, spoofing SHAs, tampering with reports, or injecting fake coverage.
- Required stages covering **build, tests, deploy attestations, and cleanup**, not just three scanners.
- Handling approval revocation, per-release time-bounded scopes, mitigation verification, disallowed exception classes, and approver permissions.
- Evaluating **all canonical findings** from a trusted store rather than only those uploaded by the current job.
- Policies for MEDIUM severities, low-risk exceptions, baseline/new code splits, waivers, and pending reviews per org standards.
- Ensuring **non-zero exit codes genuinely fail required checks**, blocking promotion rather than just printing `HOLD`.
- Unit tests covering malformed inputs, missing fields, mismatched SHAs, timezone mismatches, version drift, expired exceptions, and negative permission cases.

Specifically, a **valid exception** covers only its approved finding/scope; it **never excuses broken scanner health** or makes a CRITICAL finding eligible when policy bans CRITICAL exceptions.

### 8.7. Experimenting with a valid exception input

Suppose SEC-142 is **HIGH** and the authorized security risk owner approves a staging-only exception. Add to the normalized JSON `exceptions` array:

~~~json
[
  {
    "finding_id": "SEC-142",
    "asset": "reports-api",
    "environment": "staging",
    "status": "APPROVED",
    "approved_by": "AUTHORIZED_TEST_RISK_OWNER",
    "mitigations_verified": true,
    "valid_until": "2026-12-31T23:59:59+07:00"
  }
]
~~~

With complete stages and valid coverage, the **reference evaluator returns PASS** under the simulated policy. Try changing `environment` to `production` or `valid_until` earlier than `as_of`: the verdict must flip to **HOLD_SECURITY**. In production, approvals must come from an **audited exception governance system**, never PR-editable JSON.

### 8.8. Retries and rollback rules

A gate failure due to tool timeout may undergo bounded retries, yet must **never fail open** after exhausting retries. If tests mutated fixtures or issued side-effect requests before timing out, inspect server state prior to retrying to avoid duplicating mutations. Log:

~~~text
run_id, source SHA, deployment digest, stage name,
last completed action, retry count, current auth status,
reason code, cleanup status, owner and evidence link.
~~~

**Never move privileged jobs onto untrusted PRs just because a job times out.** Fix runner resources, workflows, and policies instead of lowering security barriers.

## 9. Wiring CI/CD Jobs into an Auditable Workflow

### 9.1. Separating runner and branch trust

| Change source | Suggested privilege | Appropriate work | Never grant |
|---|---|---|---|
| Fork PR or untrusted content | Read-only, zero deploy secrets | Linting, isolated unit tests, controlled SAST profiles | Production/staging admin tokens |
| Trusted branch/build workflow | Minimum rights to produce artifacts | Builds, provenance, static gates | Auto-deploy while required checks stay red |
| Trusted staging test workflow | Restricted access to test ring + lab credentials | Fixture setup, ZAP, integration authz tests | Production access or scanning external IdPs |
| Release controller | Permission to promote specific artifacts | Verify all required statuses and approvals | Accepting PR-authored result files |
| Security risk approver | Authority to approve exception cases | Scope, expiry, conditions, audit | Deleting scanner history to manufacture PASS |

A dangerous pattern is running unreviewed PR workflows with secrets under **`pull_request_target`** or similar modes where forked code runs with elevated repository rights. This lesson prioritizes **trusted code + controlled untrusted-artifact boundaries**, approvals, and protected environments.

### 9.2. CI-neutral job plan

~~~yaml
# NOT DIRECTLY EXECUTABLE GITHUB/GITLAB/ZAP YAML.
# Conceptual dependency graph for learners to adapt to a real CI platform.
workflow: secure-reports-service
source:
  branch_policy: protected-main
  artifact: signed-immutable-build
jobs:
  - id: build_and_tests
    trust: low_privilege
    produces: [build_report, artifact_digest]

  - id: semgrep_sast
    trust: low_privilege
    needs: [build_and_tests]
    produces: [semgrep_json, semgrep_health]

  - id: codeql_sast
    trust: approved_static_runner
    needs: [build_and_tests]
    produces: [codeql_sarif, codeql_health]

  - id: pr_gate
    needs: [semgrep_sast, codeql_sast, build_and_tests]
    required_check: true

  - id: deploy_staging
    trust: trusted_release
    needs: [pr_gate]
    requires_approval: true

  - id: fixture_preflight
    needs: [deploy_staging]
    requires_secrets: test_only

  - id: zap_and_authz_tests
    needs: [fixture_preflight]
    target: staging_only
    produces: [zap_report, auth_health, coverage]

  - id: release_gate
    needs: [zap_and_authz_tests, semgrep_sast, codeql_sast]
    required_check: true

  - id: cleanup
    needs: [fixture_preflight, zap_and_authz_tests, release_gate]
    run_even_on_failure: true
~~~

This is a **conceptual plan** lacking native artifact-passing syntax, secret expressions, or container tags. On real CI platforms, verify dependency graphs, conditional execution, protected environments, permissions, SHA pinning, and how required statuses publish. **Do not** copy this YAML into a repository expecting it to run.

### 9.3. Pinning tool versions and configurations

A reproducible pipeline pins:

- Semgrep CLI version, config/rule revisions, and include/exclude paths.
- CodeQL CLI/action version, query suite/pack version, language, and build mode.
- ZAP container digest or version alongside approved add-ons/scripts.
- Baseline/allowlist/security policy versions and adapter schemas.
- Source commit, image digest, and deployment identity.
- Report timestamp and timezone whenever exceptions carry expirations.

If a ruleset update adds findings while code stayed unchanged, the pipeline should surface **detection baseline changed** rather than blaming the PR for introducing every flaw. For DAST, changes to crawler seeds, login scripts, or coverage can likewise shift alert counts.

### 9.4. Release allowlist and exception requirements

A valid exception requires:

~~~text
Canonical finding ID
Asset, environment, release/route scope
Risk severity, rationale, current exposure
Risk owner and independent approver
Approval date and expiry timestamp
Mitigations to remain effective
Remediation owner and due date
Evidence references, audit event history
~~~

Accepting an exception for SEC-142 in **reports-api/staging** never wildcards new findings sharing a CWE, never carries over automatically to **production**, and never overrides a policy banning CRITICAL exceptions. When an approval expires, a **pending renewal request** is not a new approval.

### 9.5. Never unlock a gate using another build's results

~~~text
PR security checks:
  source SHA c120
Trusted image:
  source SHA c120 / digest d120
Staging deployment:
  source SHA c118 / digest d118
ZAP:
  target staging c118
~~~

Verdict: **BUILD_MISMATCH / HOLD_EVIDENCE**. A clean ZAP report on `c118` proves nothing about `c120`. Deploy the exact artifact, verify deployment attestation, and rerun required DAST tests in scope.

### 9.6. Decisions must reach protected branches

A check running only:

~~~bash
echo "SECURITY_GATE=HOLD"
exit 0
~~~

**is not a real gate**, as CI marks the job successful. In production, gates must:

1. Publish checks/statuses under **stable names** required by branch/environment protections.
2. Exit non-zero or emit an authoritative block on HOLD.
3. Prevent PRs from editing evaluators/trusted policies to neutralize checks.
4. Restrict overrides to authorized reviewers with logged justification/audit.
5. Bind verdicts to the **exact artifact digest** before promotion.

If a required job is skipped unexpectedly, policy must distinguish an **approved skip** from a **missing required check**, never letting missing results pass a release.

### 9.7. Reporting and cleanup upon failure

Retain at minimum:

~~~text
security-decision.json  (PASS/HOLD + reasons)
scanner-health.json     (build, Semgrep, CodeQL, ZAP)
coverage.json           (routes, users, fixture controls)
canonical-findings.json (triaged, zero secrets)
run-metadata.json       (artifact digests, policy and tool versions)
cleanup-result.json     (test data and accounts disposed)
~~~

Raw artifacts such as ZAP HTTP messages/HAR/SARIF can expose source paths or sensitive payloads; store under restricted permissions. **Never make entire raw reports public merely because CI needs a few summary metrics.**

## 10. Practicing Testing the Quality Gate Itself

### 10.1. A gate requires its own unit tests

In the lab, you do not need to plant production vulnerabilities to test the gate. Build **JSON input fixtures** for the evaluator and verify **decision + exit code**:

| Test ID | Variation from valid baseline | Expected |
|---|---|---|
| G01 | Zero findings, healthy stages, full coverage | PASS / exit 0 |
| G02 | Confirmed HIGH SEC-142 without exception | HOLD_SECURITY / exit 1 |
| G03 | CodeQL stage missing | HOLD_EVIDENCE / exit 2 |
| G04 | CodeQL analysis INCOMPLETE | HOLD_EVIDENCE / exit 2 |
| G05 | Semgrep `coverage_ok=false` | HOLD_EVIDENCE / exit 2 |
| G06 | ZAP valid actor-route pairs = 0/12 | HOLD_EVIDENCE / exit 2 |
| G07 | ZAP `identity_ok=false` | HOLD_EVIDENCE / exit 2 |
| G08 | Staging `deployed_sha` differs from `source_sha` | HOLD_EVIDENCE / exit 2 |
| G09 | HIGH with expired exception | HOLD_SECURITY / exit 1 |
| G10 | HIGH with valid matching asset/env/expiry/mitigation exception | PASS (under demo policy) |
| G11 | HIGH with exception scoped to another environment | HOLD_SECURITY / exit 1 |
| G12 | Confirmed CRITICAL, even with exception | HOLD_SECURITY / exit 1 |
| G13 | HIGH finding in `NEEDS_REVIEW` | HOLD_SECURITY / exit 1 |
| G14 | Invalid JSON / missing required fields | HOLD_EVIDENCE / exit 2 |

These expectations align with the **Section 8 reference evaluator**; production policies vary, yet fail-closed scan health checks and scoped exceptions remain core principles.

### 10.2. Negative tests must verify the release system end to end

Returning HOLD from an evaluator is insufficient if:

~~~text
evaluator printed HOLD
CI step ignored its exit code
deploy job still started
~~~

An integration test must prove **red required status → promotion blocked** on the exact commit/digest. When a job fails yet branch protection still permits merging, that is a **gate propagation** bug, not merely a scanner issue.

### 10.3. Mutation testing decisions

Perturb one security-relevant field at a time to verify the gate resists tampering:

1. Empty `findings` while keeping scanner status `FAIL`.
2. Supply mismatched source SHA alongside `report_valid=true`.
3. Set exception `environment` to `staging` while target run is `production`.
4. Remove `approved_by` from an exception.
5. Set `valid_until` in the past.
6. Set a confirmed finding's status to `CLOSED_VERIFIED` with no canonical evidence.
7. Edit policy files in a PR; confirm the trusted evaluator reads the **approved policy**.
8. Shrink expected routes from 12 down to 0 in an untrusted report.

A sample evaluator cannot defend against spoofing if **its inputs are untrusted**. That is why **stage adapters + provenance + IAM permissions** matter just as much as Boolean checks.

### 10.4. Resilience without failing open

| Obstacle | Permitted action | Never do |
|---|---|---|
| Transient tool download failure | Bounded retry from trusted source/pinned cache | Disable required scanner |
| ZAP auth token expires | Reauthenticate proper sandbox user, re-verify | Treat `401` as authz PASS |
| Staging not ready | Bounded readiness retries with health thresholds | Launch active scans against failing service |
| Fixture missing | `FAIL_SETUP`, reprovision cleanly | Borrow real IDs from production |
| Scanner report parse failed | Archive raw artifact securely, fix adapter | Flip `report_valid=true` manually |
| Exception expired | Escalate/reapprove per policy | Extend date via unapproved PR |
| Cleanup failed | Halt, alert owner, clean manually with audit | Abandon test data and release PASS |

In all cases, leaving the status **INCOMPLETE/BLOCKED** when valid evidence is missing is vastly preferable to silently claiming security verification passed.

## 11. Reading Real Outcomes: What Turns a Pipeline Falsely Green?

### 11.1. Minimal scorecard

| Dimension | KPI | Interpretation rule |
|---|---|---|
| Execution health | Required stages completed / expected | 2/3 never passes even if 2 scanners ran |
| Static coverage | Source files analyzed / source files expected | 0/100 is never zero vulnerabilities |
| DAST coverage | Actor–route pairs verified / required pairs | 4/12 cannot prove complete access control |
| Auth health | Identity checks matching expected principal | Mid-scan session loss creates a gap |
| Canonical findings | Confirmed new or unresolved blockers | Never double-count across scanners |
| Exceptions | Valid approvals / risk cases needing exception | Expired/mismatched approvals never pass |
| Fix verification | Verified fixed issues / claimed fixed issues | PR merged ≠ verified closure |
| Gate enforcement | HOLD outcomes actually blocking promotion | Printing HOLD while exiting 0 fails enforcement |

Always record **denominators, rule/tool versions, source SHA, target environment, and evaluation timestamp** when comparing runs across periods. DAST should report **uncovered/blocked scope** rather than using 0-alert reports as a coverage substitute.

### 11.2. Scenario A — CodeQL lacks a database yet report is empty

~~~text
Semgrep: COMPLETE, 0 blocking findings
CodeQL: database creation ERROR, output SARIF absent
ZAP: not applicable to PR stage
Build: PASS
Console prints: no CodeQL results
~~~

**Decision:** When CodeQL is a required PR check, **HOLD_EVIDENCE**; never read "no CodeQL results" as "no issues." Fix DB extraction, JDK/dependencies, query suite, or runner. If policy allows an approved skip for certain PR types, emit a trusted-workflow **reason + scope check**.

### 11.3. Scenario B — Semgrep rules excluded from scan

~~~text
Expected Java files: 120
Semgrep inspected: 0
Semgrep JSON: {"results":[]}
Exit code: 0
~~~

A syntactically valid JSON file is not enough. **HOLD_EVIDENCE / ZERO_SAST_COVERAGE** for mandatory scope. Inspect include/exclude settings and config edits. Never open the gate on "0 findings."

### 11.4. Scenario C — ZAP hits login page instead of private APIs

~~~text
ZAP alerts: 0
ZAP process exit: normal
Private actor-route coverage: 0 / 12
GET /api/me with MEMBER_A: 302 /login
~~~

**HOLD_EVIDENCE / BLOCKED_AUTH.** Fix authentication flows, cookies/bearer handling, and positive controls. Never accept `302` to login or `200` login HTML as proof private APIs were tested.

### 11.5. Scenario D — One BOLA flaw across three sources

~~~text
Semgrep suspicious authorization pattern
CodeQL query points to repository data access
Integration/DAST evidence:
  MEMBER_B verified
  GET RPT-A owner A -> JSON data of A
~~~

Track **one canonical issue** when root cause, asset, and deployment scope match, linking all three evidence references. With solid authorization test proof, remediation requires fixing the owner/tenant guard and adding regressions A→A, B→A, and C/T2→A. **Do not triple risk counts merely because three tools noticed it.**

### 11.6. Scenario E — Exception exists for wrong scope

~~~text
Risk: SEC-142 HIGH
Approval: reports-api/staging through 31/12
Release target: production
Run status: static and DAST health PASS
~~~

**HOLD_SECURITY / EXCEPTION_SCOPE_MISMATCH** if the flaw remains in production. Never authorize production using a staging approval. Remediate the flaw or obtain properly scoped/authorized risk review.

### 11.7. Scenario F — Build mismatch

~~~text
Semgrep and CodeQL source SHA: c150
Staging deployment source SHA: c140
ZAP target: staging c140
Canonical finding on c150: no matching alert
~~~

**HOLD_EVIDENCE / BUILD_MISMATCH**. Never close finding `c150` simply because ZAP against `c140` did not see it. Align artifacts, deploy, rerun, and compare source diffs if needed.

### 11.8. Scenario G — Quality gate says HOLD yet release runs anyway

~~~text
gate-decision.json: HOLD_SECURITY
CI job final exit: 0
deployment job condition: always
production promotion: started
~~~

This is a **gate failure at the enforcement layer**. Configure non-zero exits, required checks, protected environments, and bind checks to exact artifact digests. Never just tweak dashboard colors.

### 11.9. Scenario H — Retest sees alert vanish while route went untested

~~~text
Original ZAP alert: missing protective header on /api/reports/RPT-A
Follow-up run:
  requests only /login
  report has no header alert
~~~

No proof of a fix. Accurate status is **NOT_RETESTED / INCONCLUSIVE** because the target endpoint/response never ran. Restore valid seeds and verified sessions to retest, recording routes/revisions before and after.

## 12. Hands-On Workflow from Design to Verification

Every step in the lab requires explicit inputs, evidence, and state; never mistake merely running scanner commands for a working gate.

### 12.1. Step 0 — Confirm scope and owner

| Attribute | Lab setting |
|---|---|
| Repository / source SHA | reports-service / c120-example |
| Staging | https://reports.staging.example.test |
| Allowed methods | GET across approved test routes |
| Actors / data | MEMBER_A, MEMBER_B, MEMBER_C; RPT-A/B/C |
| Scanners | Semgrep, CodeQL, ZAP passive/baseline |
| Owner | team-reports; security-reviewer |
| Stop conditions | 429, 5xx, lockout, wrong principal, out-of-scope |
| Gate policy | Required stages + coverage + severity/exception review |

**Never test outside approved environments.** Learners can simulate the entire workflow using JSON fixtures and pseudo-workflows with zero network calls.

### 12.2. Step 1 — Build the test inventory

Suppose 6 operation classes require testing for each of users A and B, forming **12 mandatory actor–operation pairs**:

~~~text
GET /api/me                 identity control
GET /api/reports            list control
GET /api/reports/RPT-A      detail/owner control
GET /api/reports/RPT-B      detail/non-owner control
GET /api/reports/RPT-C      cross-tenant control
GET /health/ready           readiness control
~~~

Every pair states **principal, object, expected response, and fixture state**. Never merge positive and negative controls merely because they hit the same URL. If B is not logged in, B GET RPT-A proves nothing about the owner guard.

### 12.3. Step 2 — Identify a Java pattern needing review

~~~java
// Illustrative suspicious config; do not automatically call a confirmed flaw.
http.authorizeHttpRequests(auth -> auth
    .requestMatchers("/api/**").permitAll()
    .anyRequest().authenticated()
);
~~~

The Semgrep rule from Section 4 flags broad `permitAll` calls for review. CodeQL queries may trace request IDs toward repositories where supported. Inspect **filter-chain ordering, method security, controller/service owner guards, and actual endpoint policies** prior to triage. One approach reducing surface exposure:

~~~java
// Route policy fragment only, not a complete security config.
http.authorizeHttpRequests(auth -> auth
    .requestMatchers("/health/ready").permitAll()
    .requestMatchers("/api/**").authenticated()
    .anyRequest().denyAll()
);
~~~

**`authenticated()` still checks neither ownership nor tenant.** Complete fixes require guards at the proper layer plus regressions A→A, B→A, and C/T2→A.

### 12.4. Step 3 — Collect SAST artifacts

Expected simulated runner output:

~~~text
Semgrep:
  source=c120; files 120/120; execution COMPLETE
  report valid; findings=2; rule profile reviewed
CodeQL:
  source=c120; database and analysis COMPLETE
  SARIF parse valid; findings=1; query suite reviewed
~~~

**Only CI-verified fields feed the gate.** A JSON blob claiming COMPLETE without run attestation is **insufficient**. If Semgrep actually inspected 0 files or CodeQL DB creation failed, stage health must HOLD even on empty findings.

### 12.5. Step 4 — Deploy the exact artifact and prepare fixtures

Capture **source SHA, image digest, deployed SHA** from trusted steps. Halt before DAST on mismatch. Provision RPT-A (A/T1), RPT-B (B/T1), and RPT-C (C/T2) inside the test ring with per-run namespaces and cleanup plans.

~~~text
Deploy checks:
  source_sha == c120-example
  deployed_sha == c120-example
  approved environment == staging

Fixtures:
  RPT-A: MEMBER_A/T1/READY
  RPT-B: MEMBER_B/T1/READY
  RPT-C: MEMBER_C/T2/READY
~~~

Never substitute real production IDs when fixtures fail. On preflight failure, emit **FAIL_FIXTURE** and exclude detail routes from positive coverage.

### 12.6. Step 5 — Verify logins and run read-only API tests

Follow the owner-approved flow:

~~~text
Login MEMBER_A -> verify /api/me == MEMBER_A
A GET RPT-A -> expected 200 JSON + owner A
Login MEMBER_B in separate state -> verify /api/me == MEMBER_B
B GET RPT-B -> expected 200 JSON + owner B
B GET RPT-A -> expected no A data (authorization negative)
Login MEMBER_C -> verify /api/me == MEMBER_C / tenant T2
C GET RPT-A -> expected no T1 data
Verify identities after the batch
~~~

Sample positive response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":"RPT-A","owner":"MEMBER_A","tenant":"T1"}
~~~

Shared reports must exclude raw bearer/cookies, keeping **test user labels** and restricted evidence references. If MEMBER_B accidentally carries A's token, stop immediately as **IDENTITY_MISMATCH** rather than counting the request as a valid BOLA check.

### 12.7. Step 6 — ZAP traffic observation and alert collection

ZAP analyzes live proxied requests/responses or runs authorized baseline/spiders. Here prioritize passive checks against read-only fixtures; never trigger active scans on mutation routes, IdPs, payments, or real data. Record:

~~~text
zap.json:
  alert ID, risk, confidence, URI, evidence reference
zap-health.json:
  target SHA, Context/host, auth state, route pairs
  out-of-scope count, report validity, scan completion
~~~

Any DAST call returning `200` HTML from an SPA/login shell instead of the JSON endpoint drops out of **verified API coverage**. HTTP `403` may stem from WAF/CSRF, so verify the response source instead of assuming business authorization passed.

### 12.8. Step 7 — Correlate findings and evaluate the gate

~~~text
Semgrep: COMPLETE, 2 candidate alerts
CodeQL: COMPLETE, 1 candidate alert
ZAP: COMPLETE, private coverage 12/12, 3 passive alerts
Canonical issue SEC-142: CONFIRMED HIGH, still open
Approved exception: NONE
Expected: HOLD_SECURITY
~~~

If Semgrep, CodeQL, and API tests all stem from **one broken owner guard**, consolidate post-review into one canonical issue keeping three evidence links. Never treat `2 + 1 + 3` alerts automatically as **6 vulnerabilities**.

### 12.9. Step 8 — Test the gate and clean up

Practice **dropping the CodeQL stage**, setting **`identity_ok=false`**, changing **`deployed_sha`**, adding a matching exception, and setting **`valid_until` in the past**. Log each run's **reason codes, decision, exit status, and blocked promotion**. Always conclude by cleaning up fixtures, revoking sessions as required, logging cleanup, and handling any unintended side effects immediately.

**The lab is incomplete** if the evaluator emits HOLD while required CI checks stay green or deployment runs anyway. Test enforcement, not just evaluator math.

## 13. Self-Practice Exercises

### 13.1. Shared dataset for exercises

Assume a simulated staging release on **reports.staging.example.test**, build **c120**, with:

~~~text
Required stages: build, unit tests, Semgrep, CodeQL, ZAP
Semgrep source expected: 120 Java files
CodeQL language: Java
DAST coverage required: 12 actor-route pairs
Target user fixtures: A/T1/RPT-A, B/T1/RPT-B, C/T2/RPT-C
Release blocker: unresolved CONFIRMED HIGH/CRITICAL
Exception: HIGH only, approved with right scope and unexpired
CRITICAL: ineligible for exceptions under simulated policy
As-of: 2026-12-08T00:00:00+07:00
~~~

This section works **100% with synthetic data**, requiring no tool execution or network traffic. Provide **scan-health decision, security decision, and next action** per case.

### 13.2. Task A — Order the pipeline jobs

Given these shuffled activities:

~~~text
Release gate
Semgrep scan
Provision test users
Build with source SHA
CodeQL analyze
Deploy staging image
ZAP passive + guided authorization tests
PR gate
Cleanup fixtures
Publish evidence and remediation issue
~~~

Assign them to the **PR workflow** and **trusted staging workflow**, specifying which run in parallel, which need secrets, and prerequisites before ZAP starts.

### 13.3. Task B — Distinguish scanner failures from findings

Given four scenarios:

1. Semgrep CLI cannot locate the rule file, exits non-zero, zero report.
2. Semgrep completes, 120/120 files inspected, two warnings needing review.
3. CodeQL database creation fails, yet a stale empty SARIF sits in artifact storage.
4. CodeQL runs on right source SHA and query suite, valid SARIF parses cleanly, zero results.

Determine **HOLD_EVIDENCE**, **NEEDS_REVIEW/HOLD_SECURITY**, or **PASS stage health** for each. Which case can reach final status only after triage?

### 13.4. Task C — Compute DAST coverage

~~~text
Expected actor-route pairs: 12
Verified pairs under correct principal: 8
Pairs sent after MEMBER_B token expired: 3
Pairs never attempted: 1
ZAP alerts: 0
~~~

Compute the valid coverage rate; do the three post-expiry pairs enter the numerator? If required coverage is **100%**, what gate outcome applies? Why are 0 alerts insufficient for PASS?

### 13.5. Task D — Identify confirmed BOLA

~~~text
Test A:
  MEMBER_A verified; GET RPT-A -> 200 + data A
Test B:
  MEMBER_B verified; GET RPT-B -> 200 + data B
Test C:
  MEMBER_B verified; GET RPT-A -> 200 + data A
Policy:
  RPT-A owner A, no sharing grant to B
~~~

Is this a static alert, candidate, or high-evidence runtime finding? What remaining checks precede final confirmation? Propose post-fix regression cases.

### 13.6. Task E — Deduplicate three tools

Semgrep emits 2 alerts, CodeQL emits 3, ZAP/API tests emit 2. After triage:

~~~text
Four alerts relate to one BOLA root cause R1.
Two alerts relate to one insecure config root cause R2.
One alert is confirmed false positive.
~~~

Calculate **scanner alert count**, **canonical confirmed risks**, and **risk exception cases** if only R1 holds temporary staging approval. Can R1's approval cover R2 or production?

### 13.7. Task F — Exercise gate logic via JSON fixtures

Using Section 8's `gate-input`:

1. Trace confirmed SEC-142 HIGH with no exception.
2. Clear `findings` while keeping stage health/coverage intact.
3. Keep the finding, adding a HIGH exception matching asset/env, approver, verified mitigation, expiring 31/12.
4. Change `valid_until` to 07/12.
5. Change finding severity to CRITICAL while keeping the exception.
6. Set `valid_actor_route_pairs` to 0 and clear `findings`.

Record **decision and exit code** from the reference evaluator for all six. Why can case 6 never PASS?

### 13.8. Task G — Separate PR trust boundaries

A team wants fork PR jobs allowed to edit `build.gradle` and scripts to receive the staging ZAP account secret directly via environment variables. That ZAP account accesses staging.

List **at least three risks** and design a split workflow preventing outsiders from stealing secrets, tampering with rule/gate policies, or blasting external traffic.

### 13.9. Task H — Report that fails to prove a scan

~~~text
Semgrep stage: COMPLETE but scanned_files=0 of 120
CodeQL stage: COMPLETE, correct SHA and report
ZAP stage: COMPLETE, 0 alerts
ZAP positive /api/me: 302 redirect to login
Private route coverage: 0/12
~~~

Choose the exact **scan-health status**, what may be reported, and next actions. Can the release be described as "scanned with SAST/DAST with zero vulnerabilities"?

### 13.10. Task I — Source/build mismatch

~~~text
Semgrep/CodeQL analyzed: source c150
Artifact labeled: reports-api:c150
Trusted deploy attestation: running c140
ZAP report target: staging c140
Risk SEC-150 appears only in c150 source
~~~

Propose decision, missing evidence list, and rerun plan. Why can't the c140 ZAP report close SEC-150?

### 13.11. Task J — Expired and mis-scoped exceptions

Suppose SEC-142 is confirmed HIGH:

| Case | Approval |
|---|---|
| J1 | `reports-api/staging`, expired 07/12 |
| J2 | `reports-api/production`, expires 31/12 |
| J3 | `reports-api/staging`, expires 31/12 yet missing `approved_by` |
| J4 | `reports-api/staging`, approved through 31/12, mitigations verified |
| J5 | Same as J4 yet severity escalated to CRITICAL |

Given report date 08/12 and staging target, which case clears the demo gate? Why must the others HOLD? Does a `REQUESTED` renewal count as `APPROVED`?

### 13.12. Task K — Truly blocking releases

The gate script prints:

~~~text
decision=HOLD_SECURITY
reason=HIGH_UNACCEPTED:SEC-142
exit_status=0
required CI check=success
deployment job=started
~~~

Identify **which layer failed**, which condition to fix, and propose an **integration test** proving deployments are genuinely blocked when the gate says HOLD.

### 13.13. Task L — Protecting reports and session data

Raw ZAP traffic shows:

~~~http
Authorization: Bearer <LAB_ACCESS_TOKEN>
Cookie: sid=<LAB_SESSION>
X-CSRF-Token: <LAB_NONCE>
~~~

Design procedures to **redact, store artifacts, restrict access, set retention, and revoke on suspected leak**. Which provenance fields remain necessary so security reviewers can reproduce issues without raw tokens?

### 13.14. Task M — Comparing CI metrics with the right denominator

Two runs:

~~~text
Run A: 16 actor-route pairs expected; 16 valid; 2 scanner alerts.
Run B: 16 actor-route pairs expected; 4 valid; 0 scanner alerts.
~~~

Compute valid coverage for each run. Can Run B be deemed safer than Run A due to 0 alerts? If Run B ran against another release artifact, what extra metadata must accompany it?

### 13.15. Task N — Handling a pipeline with multiple failures

Given this hypothetical sequence:

~~~text
SAST PASS -> Build PASS -> Deploy staging PASS
Fixture preflight PASS -> ZAP BLOCKED_AUTH -> Release HOLD
Cleanup FAIL
~~~

Identify the **two independent failures** requiring recording in decisions/reports, responsible owners, and whether release may proceed if ZAP later passes upon rerun while cleanup remains unresolved.

## 14. Answers and Self-Check Guide

### 14.1. Answer A — Job ordering

A sound workflow:

~~~text
PR path (low privilege):
  Checkout trusted context for tooling
  -> Build/unit tests, Semgrep SAST, CodeQL SAST
  -> Aggregate scan-health + canonical findings
  -> Required PR gate

Trusted release path:
  Approved artifact and deployment permissions
  -> Deploy exact artifact to staging
  -> Provision fixtures / verify environment and identities
  -> Approved ZAP passive/guided authz tests
  -> DAST scan-health, coverage and findings
  -> Release gate with exceptions checked
  -> Cleanup/revoke always
~~~

SAST jobs can **run in parallel** when independent of build outputs; CodeQL Java mode requires proper build capture integration. Staging secrets stay strictly in trusted workflows post-approval, never exposed to untrusted PRs. **ZAP never executes before environment health, fixtures, and positive auth controls pass.**

### 14.2. Answer B — Scanner stage and findings

1. Missing rule file → **HOLD_EVIDENCE**; Semgrep never scanned properly.
2. 120/120 scanned with two warnings → **stage health PASS**; findings stay **NEEDS_REVIEW**. Final gate follows severity/policy post-triage, never auto-assigning exploitability.
3. CodeQL database failure with stale SARIF → **HOLD_EVIDENCE**; stale report is unbound to the run and invalid as proof.
4. Valid CodeQL report, exact source, 0 results → **stage health PASS**; does not prove total immunity, yet reports clean under the executed query suite/scope.

### 14.3. Answer C — DAST coverage

\[
\text{Valid coverage}=\frac{8}{12}\times100\%\approx66.7\%
\]

The three post-expiry request pairs **do not count**; the unattempted pair misses as well. Required is 12/12, yielding **HOLD_EVIDENCE / PARTIAL_DAST_COVERAGE** despite 0 ZAP alerts. Fix session handling, verify principal identity, and rerun missed cases within scope.

### 14.4. Answer D — BOLA finding

Positive tests A/B prove fixtures and identities work. Test C returning A's data to B **violates policy**, forming **strong runtime evidence of probable BOLA**, not merely a static warning.

Before finalizing CONFIRMED, verify **B's identity did not drift, responses weren't cross-cached, A truly owns RPT-A with no sharing grant, and deployment/policy match**. Post-fix regressions need A→A allow, B→B allow, B→A deny, C/T2→A deny, and anonymous→A zero data leak.

### 14.5. Answer E — Alerts and canonical issues

Total alerts = **2 + 3 + 2 = 7**. Post-triage gives **2 confirmed canonical risks** (R1, R2) plus 1 false positive. If only R1 holds acceptance, there is **1 approved exception case**, scoped solely to **R1/staging** without carrying over to R2 or production.

### 14.6. Answer F — Reference gate evaluator

| Case | Decision | Exit |
|---|---|---:|
| F1 Confirmed HIGH, no exception | **HOLD_SECURITY** | 1 |
| F2 Empty findings, all required checks valid | **PASS** | 0 |
| F3 HIGH with unexpired scoped approved exception | **PASS** per demo | 0 |
| F4 Expired exception | **HOLD_SECURITY** | 1 |
| F5 Confirmed CRITICAL despite valid-looking exception | **HOLD_SECURITY** | 1 |
| F6 Zero valid DAST coverage despite 0 findings | **HOLD_EVIDENCE** | 2 |

**F6 cannot PASS** because there is zero proof private actor–route pairs were exercised. Observing zero alerts differs completely from having zero vulnerabilities.

### 14.7. Answer G — Trust boundary

Risks of giving fork PR jobs secrets:

- Attacker-edited build scripts, unit tests, or dependency hooks can **read and exfiltrate secrets**.
- PRs can tamper with **Semgrep rules, CodeQL suites, or gate policies**, forging clean reports.
- DAST credentials can send out-of-plan requests causing side effects or harvesting out-of-scope data.
- Broad runner network access exposes internal services unnecessarily.

Sound design: run PRs on **low-privilege runners** with zero DAST secrets; use separate protected/trusted workflows to deploy reviewed, provenance-verified artifacts; restrict test accounts to least privilege with network allowlists; keep evaluators and policies inside trusted contexts rather than executing untrusted inputs. Scrutinize `pull_request_target`-like setups carefully before adopting them.

### 14.8. Answer H — False green scanner

Semgrep **0/120 source files** plus ZAP **0/12 private coverage, 302 login**: **HOLD_EVIDENCE** carrying at least **ZERO_SAST_COVERAGE, BLOCKED_AUTH**. Healthy CodeQL cannot compensate for two failed required stages. Report **unverified security assurance**, fix source includes and auth/session handling, and rerun; never say "zero vulnerabilities."

### 14.9. Answer I — Mismatch

**HOLD_EVIDENCE / BUILD_MISMATCH** because source `c150` does not match runtime `c140`. Pull trusted source/build SHAs and image digests, inspect the live app, deploy `c150` to authorized staging, and rerun ZAP positive controls plus targeted checks. ZAP on `c140` proves nothing about finding SEC-150 in `c150`.

### 14.10. Answer J — Exceptions

| Case | Demo result | Rationale |
|---|---|---|
| J1 | **HOLD_SECURITY** | Expired approval |
| J2 | **HOLD_SECURITY** | Production scope does not cover staging |
| J3 | **HOLD_SECURITY** | Missing valid approver |
| J4 | **PASS under demo HIGH policy** | Matches scope, expiry, mitigation, approval |
| J5 | **HOLD_SECURITY** | CRITICAL ineligible for exceptions |

A **pending renewal request** does not count as approved. In production, J4 also checks controls outside this toy model such as approval provenance and release owner sign-off.

### 14.11. Answer K — Gate propagation

The gate computed HOLD yet **exited 0 with required check success**, letting deploys proceed: failure sits in the **enforcement/integration layer**, not a missing warning label. Fix non-zero exit codes/required check statuses, branch protections, and digest-bound deploy gates. Integration test: inject a **confirmed unaccepted HIGH**, assert the required check turns red, and assert **zero deployment/promotion events trigger**.

### 14.12. Answer L — Secrets and reports

- Redact **Authorization, Cookie, Set-Cookie, refresh tokens, CSRF nonces, and personal data** from shared reports.
- Keep raw ZAP sessions/HARs in access-restricted storage only when truly needed, with audits and retention; never commit to source or upload publicly.
- Pull test account secrets via least-privilege secret managers; rotate/revoke if exposure is suspected.
- Retain useful provenance: **method, route template, test principal label, tenant fixture, expected/observed status/schema, source SHA, deployed digest, timestamps, tool/rule versions, and evidence reference**.
- Never scrub so aggressively that security reviewers cannot reproduce findings.

### 14.13. Answer M — Comparing coverage

Run A: **16/16 = 100%** valid actor–route coverage; Run B: **4/16 = 25%**. Never call Run B safer due to 0 alerts; Run B missed most mandatory checks. Comparing builds requires recording **source/deploy SHAs, scanner/rule versions, fixture identities, user/route scope, environment, and scan timestamps**.

### 14.14. Answer N — Two independent failures

**ZAP BLOCKED_AUTH** leaves DAST lacking assurance; **CLEANUP_FAILED** means test data/accounts were not cleaned up per policy. Security/test owners fix sessions/fixtures; platform/environment owners remediate cleanup and side effects. Even if DAST later PASSES on rerun while cleanup stays FAILED, **do not auto-release** when cleanup is a required control; require completed cleanup or an authorized operational exception.

### 14.15. Self-grading criteria

Learners succeed when they can:

- Accurately classify **scan-health failures, finding blockers, and exceptions**.
- Compute **8/12 = 66.7%**, **16/16 = 100%**, **4/16 = 25%** and explain denominators accurately.
- Never grade expired-auth `401` as a negative BOLA PASS.
- Trace one root cause across alerts from multiple tools.
- Explain why demo HIGH exceptions never excuse CRITICALs or cross into production.
- Release only when **required checks on the exact artifact** pass with zero blockers.
- Prove branch/environment protection genuinely halts promotion.
- Design fixture cleanup and secret protection plans even on failed runs.

## 15. Quality Gate Implementation and Acceptance Checklist

### A. Source, artifact, and CI permission controls

- [ ] Every job publishes source SHA and versioned tool/rule profiles.
- [ ] Build artifacts carry digests; deploy attestations match verified digests.
- [ ] Fork PRs execute on low-privilege runners receiving **zero staging/production credentials**.
- [ ] Critical policies, scanner configs, and evaluators protected by security/repo owners.
- [ ] Required checks cannot be bypassed by renaming jobs or editing scripts in unapproved PRs.
- [ ] Promotion/merges enforce gate status against the **exact artifact**, not just log messages.
- [ ] Audited exception workflow forbids self-approval and wildcards.
- [ ] Untrusted dependencies/build scripts never execute in high-privilege secret-holding jobs.

### B. Semgrep

- [ ] Semgrep version pinned, rulesets reviewed, directory include/exclude validated.
- [ ] Process succeeded cleanly with valid JSON parsing.
- [ ] Evidence confirms expected vs inspected source files; zero coverage rejected.
- [ ] Alerts reviewed against source/flows; exploitability never inferred from pattern match alone.
- [ ] Rule test suite includes project-appropriate **positive and negative code samples**.
- [ ] Suppressions/ignores carry rationale and review rather than replacing approvals.
- [ ] New findings compared against baselines matching scope and methodology version.

### C. CodeQL

- [ ] Database extraction/builds cover the target language and commit with no silent errors.
- [ ] Query packs/suites and CodeQL version pinned/approved.
- [ ] SARIF parses cleanly with intact run/tool metadata and expected scope.
- [ ] Missing databases or failed analyses trigger **HOLD_EVIDENCE**, never zero findings.
- [ ] Flow alerts triaged with code guards/policies rather than dismissed solely because another scanner missed them.
- [ ] CodeQL jobs never auto-pass when no fresh output exists.

### D. ZAP/DAST

- [ ] Test ring holds explicit approval, host/route/method allowlists, and time/rate/concurrency budgets.
- [ ] Zero production customer data or real user credentials used in DAST.
- [ ] Context/allowlists verified via **actual requests**, not URL config alone.
- [ ] Authentication verifies exact users; positive controls A GET A and B GET B pass.
- [ ] Negative owner/tenant checks confirm properly authenticated actors before scoring.
- [ ] Private coverage measures valid **actor–route pairs**, not merely URLs in site tree.
- [ ] `200` login HTML, `302` redirects to login, and expired `401` never count as API positives.
- [ ] WAF/CSRF `403` never substituted for owner/tenant guard verification.
- [ ] Passive/baseline traffic controlled; active scanning requires explicit separate approval.
- [ ] ZAP report, auth health, target SHA, and coverage metrics all present.
- [ ] Session drops, `429`/`503`, out-of-scope traffic, or identity mismatches abort/invalidate runs.

### E. Findings, exceptions, and policy gate

- [ ] Canonical finding IDs link to corresponding Semgrep/CodeQL/ZAP sources.
- [ ] Severity/triage states verified rather than taken verbatim from scanners.
- [ ] Handling rules defined for **CONFIRMED, NEEDS_REVIEW, FALSE_POSITIVE, DUPLICATE, CLOSED_VERIFIED**.
- [ ] Merged fix PRs distinguished from deployed and verified closures.
- [ ] Exceptions specify exact finding ID, asset, environment, `approved_by`, expiry, and mitigations.
- [ ] Expired, revoked, or mis-scoped exceptions never auto-pass.
- [ ] Policy-ineligible risks always BLOCK.
- [ ] Scan/data health failures cannot be waived via finding exceptions.
- [ ] Gate emits distinct statuses including PASS, HOLD_EVIDENCE, and HOLD_SECURITY alongside reason codes.
- [ ] Missing coverage denominators or bad data emit `DATA_INCOMPLETE`, never 0% "safe."

### F. Operations and effectiveness metrics

- [ ] Gate tests G01–G14 exercise core passing and blocking paths.
- [ ] Integration tests verify **HOLD blocks promotion/merge** even when sibling jobs pass.
- [ ] Tool failures use bounded retries without failing open or harming production.
- [ ] Raw traffic/artifacts with secrets access-controlled, redacted, and retention-governed.
- [ ] Cleanup/credential revocation executes even on workflow failure, with cleanup results verified.
- [ ] Reports state build SHA, tool profiles, scope, sample sizes, verified coverage, and gaps.
- [ ] Overrides/exceptions carry authorized approvers and audit trails.
- [ ] Metrics track **verified remediated findings**, not merely falling alert counts.

## 16. Quick Pipeline Decision Reference Table

| Observation | Accurate status | Must NOT conclude |
|---|---|---|
| Semgrep reports 0, scanned 0/120 files | HOLD_EVIDENCE | Code is safe |
| CodeQL produced no new SARIF | HOLD_EVIDENCE | Zero findings |
| ZAP 0 alerts, private coverage 0/12 | HOLD_EVIDENCE | Private APIs are safe |
| ZAP sees 302 to `/login` | BLOCKED_AUTH | Private functionality tested |
| Verified B reads A against owner policy | Suspected/confirmed BOLA per evidence | Single `200` suffices without identity proof |
| Semgrep/CodeQL share root cause | Dedup while preserving source links | Two alerts equal two distinct flaws |
| Confirmed HIGH, no approved exception | HOLD_SECURITY | Safe to ignore as "existing" |
| Scoped HIGH approved yet scanner failed | HOLD_EVIDENCE | Exception substitutes for scanner |
| Confirmed CRITICAL while policy forbids exceptions | HOLD_SECURITY | Arbitrary approval can pass |
| Source SHA differs from staging SHA | BUILD_MISMATCH | DAST verified the new source |
| Fix PR merged yet unverified | NOT_VERIFIED_CLOSED | Finding fixed per policy |
| Gate prints HOLD while exiting 0 | ENFORCEMENT_FAILURE | Gate blocked release cleanly |
| ZAP PASSES yet cleanup fails | HOLD_OPERATIONS if required | Zero operational risk |

## Conclusion

**Integrating SAST/DAST into a pipeline with quality gates** is not wiring three tools together and counting alerts. **Semgrep** provides fast pattern/rule checks, **CodeQL** aids program-flow and deep code analysis, and **OWASP ZAP** inspects running apps within authorized boundaries. Each tool has distinct preconditions and limits; trustworthy results require **stage contracts, scan-health verification, explicit scope, exact artifact binding, and sufficient evidence**.

In this lab, pipelines isolate **low-privilege PR checks** from **staging scans holding test secrets**, seed synthetic data, verify identities and negative authorization controls, normalize findings, and evaluate them against **policy-driven gates with approved exceptions**. Any clean report produced when Semgrep scanned 0 files, CodeQL lacked a database, or ZAP saw only the login page must emit **HOLD_EVIDENCE**, never PASS. Unresolved **confirmed HIGH/CRITICAL risks** must trigger **HOLD_SECURITY** under clear risk thresholds and policies.

A gate earns its name only when **its verdict actually blocks merging or promotion for that exact artifact**. Thus the exercise emphasizes testing the evaluator itself, trust boundaries, branch protections, cleanup, secret handling, and spotting false greens. The ultimate goal is **early detection, evidence-backed verification, and keeping policy-breaking risk out of releases**, not turning scanner dashboards green.
