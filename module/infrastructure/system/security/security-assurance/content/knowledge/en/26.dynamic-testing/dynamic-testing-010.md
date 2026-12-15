# DAST evidence in Security Assurance

## 1. Why do DAST results require supporting evidence?

**DAST (Dynamic Application Security Testing)** tests a **running** application by sending requests and observing responses, session flows, browser behavior, and operational states. Tools can detect symptoms of risks such as injection, XSS, misconfigurations, or broken access control. DAST results typically surface as a list of *findings* paired with severities and suspected locations.

In the **SECURITY_SECURITY_ASSURANCE** module, testing aims beyond simply spotting bugs. An assurance program must deliver **well-founded conclusions** that security requirements and controls were evaluated—supporting reviews, audits, release decisions, and remediation tracking throughout development and operations.

Consequently, a dashboard saying "0 Critical" or "scan completed" is only a starting point. Reviewers must know **what was tested, under which conditions, by what method, what was observed, which evidence backs the conclusion, and what went untested**.

After this lesson, learners will be able to:

1. Distinguish raw data, evidence, findings, risk assessments, and assurance conclusions.
2. Design a DAST evidence package with clear provenance, scope, and reproducibility.
3. Substantiate findings with requests/responses, authentication states, logs, and control tests.
4. Link findings to security requirements, triage decisions, remediation actions, and retest results.
5. Protect evidence integrity, confidentiality, and retention lifecycles.
6. Integrate evidence collection and evaluation cleanly into CI/CD pipelines.

## 2. What is DAST evidence, and how far does it prove?

**Collected data** includes HTTP logs, screenshots, HAR traces, DOM snapshots, application logs, scanner reports, and manual test records. Data becomes **useful evidence** only when tied to a concrete control question, trustworthy provenance, execution preconditions, clear interpretation, and bounded conclusions.

Consider three statements that carry very different evidentiary weight:

- "Scanner flagged unauthorized access at `GET /api/orders/731`": **detection signal**.
- "Test account B, which does not own order 731, received order 731's contents in the response; ownership verified via fixtures and logs": **evidence supporting a finding**.
- "All APIs enforce authorization properly": **overbroad claim**, unsupportable from a single endpoint and test run.

### Five questions evidence must answer

| Question | What must be specified |
|---|---|
| **What?** | Which requirement or control, endpoint/flow, and behavior was tested? |
| **Where / when?** | Environment, host, build, commit, config version, and run timestamps |
| **How?** | Tool, version, profile, login privileges, dataset, requests, repro steps |
| **What happened?** | Responses, app state, logs, screenshots, traces, control-test results |
| **So what?** | TP/FP/inconclusive verdict, impact, ownership, handling plan, retest criteria |

Persuasive evidence satisfies four properties:

1. **Relevance:** directly demonstrates the target requirement/control and path under evaluation.
2. **Authenticity:** identifies who or which tool generated the evidence in which environment.
3. **Sufficiency in scope:** includes preconditions, controls, and results needed for interpretation—without omitting trials unfavorable to the hypothesis.
4. **Repeatability:** enables reviewers to understand and, where conditions remain, re-run or corroborate from independent sources.

No scan proves **zero vulnerabilities exist** across an entire system. DAST supplies evidence strictly for the tested components, roles, business states, access paths, and conditions. Concluding "no findings recorded within scanned scope" must always include coverage and observation limits.

### Distinguishing data, findings, and decisions

| Artifact | Example | Role |
|---|---|---|
| **Raw observation** | Request/response, timestamp, status, log ID | Preserves original details for inspection |
| **Finding** | Suspected broken object-level authorization | Frames a hypothesis needing verification |
| **Corroborating evidence** | Account B read A's data; fixtures prove ownership | Confirms or refutes the hypothesis |
| **Risk assessment** | Potential cross-customer order disclosure | Evaluates exploitability and impact |
| **Disposition** | True positive, false positive, inconclusive, accepted risk per workflow | Accountable handling decision |
| **Retest evidence** | Patched build returns `403`/`404` or leaks zero data; regression passes | Verifies remediation within test scope |

Risk acceptance is a **governance decision** for a real risk; it never turns a true positive into a false positive. Likewise, "scanner saw no bugs" does not prove a control operates properly if the scanner never reached the target flow.

## 3. Evidence lifecycle in Security Assurance

Plan evidence collection upfront during test design, then update it through findings, decisions, and fixes.

```mermaid
flowchart TD
    A["Security requirement / threat model / control"] --> B["Design tests: scope, data, roles, criteria"]
    B --> C["Prepare authorized build and environment"]
    C --> D["Run DAST, collect raw evidence and coverage"]
    D --> E["Verify findings with controls, logs, and context"]
    E --> F{"Verdict"}
    F -->|True positive| G["Ticket, owner, risk assessment, and fix"]
    F -->|False positive| H["Rationale, review, scoped exception"]
    F -->|Inconclusive| I["Add preconditions and re-test"]
    I --> E
    G --> J["Retest on new build; verify regressions"]
    H --> K["Evidence package and assurance decision"]
    J --> K
    D --> K
    K --> L["Storage, access control, audit, and monitoring"]
```

Every handoff must link **`test run → artifact → finding → decision → fix commit → retest run`**. When links break, reviewers see a screenshot without knowing which build produced it or whether it predates or postdates the patch.

## 4. Establishing preconditions for valid evidence

### 4.1. Define subjects and security expectations

Start from a verifiable objective. Example:

> **SEC-AUTHZ-07:** users may view only orders owned by their own account, unless explicitly granted support privileges.

This translates into a concrete test case: create two independent accounts A and B; ensure order 731 belongs to A; A accesses it cleanly while B receives neither contents nor actions on that order. This is a **pre-designed security assertion**, not an inference extrapolated from seeing HTTP `200`.

Beyond automated scans, add manual or custom-scripted business tests whenever scanners cannot grasp ownership, roles, or states.

### 4.2. Lock down scope and scan provenance

Every run record should capture:

- **Asset/scope:** approved app, APIs, and hostnames; key endpoints/flows; excluded paths and rationales.
- **Environment:** staging, pre-production, or authorized production; DNS, gateway/WAF, TLS termination, and relevant config versions.
- **Software version:** build ID, commit, container image digest or release, and schema migrations affecting behavior.
- **Tooling:** product, version, ruleset/profile, scan intensity, auth/crawl settings, start/end times.
- **Access context:** test accounts/roles, valid-session verification method, fixtures, privileges, initial data states.
- **Operational conditions:** execution window, rate caps, allowed verbs, incident contacts.

When running behind proxies or WAFs, record which layer generated responses. When scanning staging, document security-relevant differences from production. Evidence from another environment never automatically applies to production.

### 4.3. Capture what the scanner missed

Coverage is more than URL counts. Evaluate across:

| Coverage dimension | Example | Consequence if missed |
|---|---|---|
| Endpoints and methods | `GET /orders/{id}`, `PATCH /orders/{id}` | State-mutating verbs missed |
| Roles and tenants | Guest, user A, user B, admin, other tenants | Authorization unverified |
| Business states | Draft, paid, cancelled orders | State-specific flaws missed |
| Access paths | Web, mobile API, gateway, approved internal routes | Handler variants uncovered |
| Input vectors | Query, JSON body, headers, file uploads | Sources never reach target sinks |
| Authentication | Login, refresh, logout, session timeouts | Post-expiry responses misread |
| Integrations | Webhooks, async jobs, callbacks | HTTP codes miss downstream effects |

Mark every gap explicitly as **untested**, **not applicable**, or **blocked**, with reasons. "Zero findings" and "could not execute test" are entirely different states.

## 5. Collecting raw evidence properly

### 5.1. Artifacts worth preserving

Not every project needs every format. Pick the minimal set sufficient for verification:

| Artifact | Purpose | Notes |
|---|---|---|
| **Scanner report** (JSON, SARIF, HTML...) | Finding list, rules, severities, run metadata | Keep machine-readable files; HTML is for viewing convenience |
| **HTTP requests/responses** | Proves inputs, headers, statuses, bodies, diffs | Mask cookies/tokens and PII; preserve event order |
| **HAR / proxy traces** | Shows request sequences, redirects, timings | Often holds highly sensitive secrets; sanitize before sharing |
| **Screenshots / DOM snapshots** | Confirms browser behavior, XSS, security UX | Bind URL, timestamp, login state; screenshots alone rarely suffice |
| **Backend / gateway / WAF logs** | Correlates request IDs, auth, authZ decisions, errors | Synchronize clocks; never over-infer from sampled/partial logs |
| **Coverage / auth logs** | Proves scanner reached target flows and roles | Log login failures, skipped endpoints, timeouts, rate limits |
| **Test fixtures** | Proves ownership, permissions, and data states | Use synthetic IDs, zero real customer data |
| **Triage / approval records** | Explains TP/FP/inconclusive verdicts and sign-offs | Link documents and tickets rather than bare status toggles |
| **Retest reports** | Confirms post-fix behavior on an explicit build | Match exact test case; note any changed conditions |

**Minimum per finding:** rule/finding ID, asset and endpoint, tool severity/certainty, run ID, repro steps, actual vs. expected outcomes, raw or redacted evidence, triage state, and owner.

### 5.2. Timestamps and correlation IDs

Use consistent timezone-explicit timestamps such as ISO 8601 UTC (`2026-11-28T03:15:30Z`). Record both run timestamps and per-request timestamps if clocks differ across servers. Where supported, inject a **secret-free request/correlation ID** into tests and archive matching server logs.

A screenshot showing HTTP `200` without user identity, build, endpoint, or body context is **insufficient evidence** of privilege escalation. A complete trace carries far greater weight.

### 5.3. Raw vs. shareable artifacts

Maintain two tiers where permitted:

1. **Restricted raw originals:** stored in tightly access-controlled vaults per policy when forensic/technical retention is justified.
2. **Sanitized review copies:** tokens, session cookies, passwords, PII, access keys, and customer payloads masked, while preserving markers, structures, and relationship proofs.

Mask consistently: replacing every ID with the same placeholder hides whether A and B differed; leaving real tokens in HARs introduces new security risks. Use stable labels like `ACCOUNT_A`, `ACCOUNT_B`, and `ORDER_731` to preserve provable relationships.

## 6. Detailed example: authorization flaw evidence in an Orders API

### 6.1. Context and criteria

Assume testing an ordering API in an **authorized staging environment** with pre-seeded fixtures:

| Entity | Verified attribute |
|---|---|
| Account A | Owns order `ORDER_731` |
| Account B | Does not own `ORDER_731`; holds no admin/support privileges |
| Endpoint | `GET /api/orders/731` |
| Control | `SEC-AUTHZ-07`: only owners or authorized roles may view orders |
| Expected | A reads cleanly; B receives zero private order data |

**Step 1 — Positive control:** verify route and fixture function under Account A's valid session.

```http
GET /api/orders/731 HTTP/1.1
Host: staging.example.test
Authorization: Bearer [TOKEN_ACCOUNT_A_REDACTED]
X-Request-ID: dast-run-028-a
Accept: application/json
```

Illustrative response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
X-Request-ID: dast-run-028-a

{"id":731,"ownerAccount":"ACCOUNT_A","total":125000}
```

**Step 2 — Authorization negative control:** use valid session B, keeping order ID, endpoint, and method identical while swapping only identity. This is authorized testing on **synthetic accounts and data**.

```http
GET /api/orders/731 HTTP/1.1
Host: staging.example.test
Authorization: Bearer [TOKEN_ACCOUNT_B_REDACTED]
X-Request-ID: dast-run-028-b
Accept: application/json
```

Illustrative response leaking data unauthorized to B:

```http
HTTP/1.1 200 OK
Content-Type: application/json
X-Request-ID: dast-run-028-b

{"id":731,"ownerAccount":"ACCOUNT_A","total":125000}
```

**Step 3 — Corroboration:** confirm session B had not expired, order 731 genuinely belongs to A, B holds no support role, gateway/backend logs recorded `dast-run-028-b`, and the response was neither mis-keyed cache nor a hardcoded stub. Together, these establish a **true positive for unauthorized object access**, as B read A's order.

**Why are controls mandatory?** HTTP `200` alone could be a login page, empty response, or error message. Proving data exposure requires showing **unauthorized identity + foreign resource + returned protected data**.

### 6.2. Illustrative finding evidence bundle

```yaml
finding_id: DAST-AUTHZ-028
control_id: SEC-AUTHZ-07
run_id: dast-run-028
asset: order-api
environment: staging
build: "commit-example-abc123"
scanner:
  name: "DAST tool used in project"
  version: "version-recorded-by-ci"
  policy_ref: "security-dast-policy-revision"
scenario:
  endpoint: "GET /api/orders/731"
  owner: ACCOUNT_A
  unauthorized_actor: ACCOUNT_B
expected: "ACCOUNT_B does not receive ORDER_731 data"
observed: "ACCOUNT_B receives ORDER_731 data (HTTP 200)"
evidence:
  - "requests/owner-a-redacted.http"
  - "requests/other-b-redacted.http"
  - "logs/correlation-028-redacted.txt"
  - "fixtures/order-731-ownership-redacted.json"
assessment:
  status: true_positive
  rationale: "Unauthorized actor receives another account's order data"
  reviewer: "AppSec reviewer"
  ticket: "SEC-EXAMPLE-107"
```

All filenames and IDs above are **fictional illustrations** guiding evidence organization, not real scan outputs. A single scanner report often lacks ownership provenance, requiring supplemental fixtures and logs.

### 6.3. Post-remediation evidence

Suppose engineering adds service-layer permission checks and regression tests, re-running **the exact A/B pair** on the patched build:

- A still retrieves `ORDER_731`, ruling out false "safety" from broken routes or outages.
- B receives zero order A data—returning `403 Forbidden`, `404 Not Found`, or another contract-defined non-disclosing denial.
- Logs confirm authorization checks ran; CI regression suite passes.
- Full linkage connects original finding → PR/commit → patched build → retest run → reviewer.

Example response for B **post-fix**:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/json
X-Request-ID: dast-retest-043-b

{"error":"forbidden"}
```

**Valid conclusion:** "Defect at `GET /api/orders/731` verified remediated on build `commit-example-def456` per A/B tests and correlated logs." Never extrapolate to "the entire system has zero authorization bugs" from testing one route.

## 7. Other examples: configuration and browser evidence

Not every DAST finding is proven with a JSON response.

### 7.1. Security headers

A scanner flags missing `Content-Security-Policy` on an HTML page. Evaluation requires preserving **URL, method, status, response headers, access path, resource type, and applicable policy**. Headers may be injected by reverse proxies or limited to certain paths; responses might be redirects, static files, or JSON APIs with different requirements.

If the requirement states "all user-facing HTML pages must enforce CSP," check actual in-scope HTML routes including final responses post-redirect. Neither mark the control satisfied from one page nor mechanically fail out-of-scope resources.

### 7.2. Reflected XSS

Seeing an input appear in HTML **does not prove XSS**. Document the render context (HTML text, HTML attribute, JS string, URL), frontend processing, final post-script DOM, and whether an executable sink is reached. Safely entity-encoded text output causes reflection heuristics to false-positive; conversely, clean initial HTML does not prevent client JS from feeding `innerHTML` later.

For browser tests, attach screenshots alongside DOM snapshots or traces bound to exact requests and builds. One standalone screenshot rarely suffices to reproduce conditions.

### 7.3. Asynchronous tests

In webhook, queue, email, or background-job flows, HTTP `202`/`200` on submission proves nothing about whether authorized or unauthorized processing actually ran. Thread correlation IDs across queues, worker logs, and final business states. Disclose limitations whenever downstream visibility is restricted.

## 8. Classifying evidence quality and finding verdicts

Pair vulnerability severity with **evidence confidence**.

| Suggested confidence level | Indicators | Appropriate decision |
|---|---|---|
| **Weak** | Rule name, single status code, or contextless screenshot alone | Hold as suspected; request more evidence |
| **Moderate** | Requests/responses and scan metadata present, yet controls incomplete | Verify further; avoid definitive TP/FP |
| **Strong** | Reproducible steps, controls, fixtures, matching logs/DOM, clear build and scope | Ground for scoped technical verdict |
| **Verified post-fix** | Pre-fix TP record, linked fix commit, and passing retest on new build | Ground for scoped closure |

This is an internal process scale, **not a certification standard or vendor score**. Strong evidence never increases severity; evaluate confidence and severity independently.

### Triage statuses to keep clear

| Status | Condition |
|---|---|
| **True positive** | Defect conditions proven with evidence |
| **False positive** | Evidence proves alert logic misfired within test scope |
| **Inconclusive** | Insufficient data or conflicting test results |
| **Not applicable** | Test or control inapplicable within defined scope |
| **Risk accepted** | Real risk formally accepted with authority and conditions |
| **Remediated / verified** | Fixed and retested on an explicitly identified build |

Whenever scanners fail login, hit `429`s, time out, or abort, mark **`scan incomplete / inconclusive`** stating causes and impacted scope. Never mask operational failures as "0 findings."

## 9. Auditable evidence packages

Standardized packages help reviewers and auditors understand outcomes independently of vendor dashboards.

### 9.1. Recommended structure

```text
dast-evidence/
  manifest.yml
  run-summary.md
  coverage.json
  scan-results.sarif
  findings/
    DAST-AUTHZ-028/
      triage.md
      owner-a-redacted.http
      other-b-redacted.http
      correlation-redacted.txt
      retest-redacted.http
  checksums.sha256
```

Illustrative layout; not every scanner emits SARIF. Substitute native JSON/XML/HTML outputs provided provenance and traceability hold. For large or sensitive datasets, store artifacts in access-controlled vaults and link securely.

### 9.2. Provenance-rich manifest

```yaml
evidence_package_id: DAST-EV-EXAMPLE-2026-11-28-01
service: SECURITY_SECURITY_ASSURANCE
application: example-order-api
environment: staging
started_at: "2026-11-28T03:10:00Z"
ended_at: "2026-11-28T03:22:00Z"
target_build: "commit-example-abc123"
scanner:
  product: "example-dast-scanner"
  version: "example-version"
  config_revision: "policy-example-r6"
scope:
  hosts:
    - "staging.example.test"
  included_roles:
    - "ACCOUNT_A"
    - "ACCOUNT_B"
  excluded_routes:
    - path: "/admin/maintenance"
      reason: "Out of authorized test scope"
execution:
  status: completed_with_findings
  auth_checks: passed_for_test_accounts
  crawl_limitations:
    - "Asynchronous email workflow not covered"
artifacts:
  - path: "scan-results.sarif"
    sha256: "<digest calculated from stored artifact>"
  - path: "coverage.json"
    sha256: "<digest calculated from stored artifact>"
finding_refs:
  - "DAST-AUTHZ-028"
owner: "Security assurance team"
```

All timestamps, versions, IDs, and values here are **synthetic**. In practice, populate directly from real runs and builds—never fabricate template fields to polish records.

### 9.3. Integrity verification

Compute SHA-256 digests on preserved artifacts to detect tampering:

```bash
# Example on systems with sha256sum; run inside the evidence package directory
sha256sum scan-results.sarif coverage.json > checksums.sha256
sha256sum -c checksums.sha256
```

Digests verify **consistency between files and reference checksums**. If an attacker can alter both artifacts and checksum files, hashes alone prove neither origin nor anti-tampering. Store manifests and hashes in append-protected, audited systems or sign digitally per policy. Never commit passwords or signing keys into repos or tickets.

Watch order of operations: redacting a file **after** hashing the original breaks checksum matching. Record clearly which artifact version was hashed and log transformations to prevent false tampering alarms.

## 10. Traceability to security requirements and assurance decisions

DAST adds greatest value when findings connect to requirements, controls, and dispositions rather than sitting as isolated alert lists.

| Security requirement / control | Test case | Evidence | Verdict | Action |
|---|---|---|---|---|
| `SEC-AUTHZ-07`: owner-only order access | A/B access order 731 | Paired requests, fixtures, logs | TP on build abc123 | Fix and retest |
| `SEC-INPUT-03`: inputs cannot alter SQL syntax | Compare inputs and query/response behavior | Traces, controlled timing, allowed logs | Inconclusive if lacking logs/reliable probes | Add deeper tests |
| `SEC-WEB-05`: in-scope HTML pages enforce CSP | Inspect final responses on HTML routes | Response headers, coverage | Pass/fail across tested routes | Update config or document approved exception |

**Sample traceability chain:**

`SEC-AUTHZ-07 → DAST-AUTHZ-028 → evidence run 028 → ticket SEC-EXAMPLE-107 → fix PR → commit def456 → retest run 043 → reviewer approval.`

Evidence packages answer key audit questions:

- Which controls were tested and which lack coverage?
- Which build/environment produced results, and does it match the release?
- Were serious findings verified and handled per policy?
- Are false positives and accepted risks properly separated and approved?
- Do post-fix regressions exist, and what events invalidate current results?

### Scope of conclusions

A single test supports claims strictly for **endpoint + role + build + data + test conditions**. Broader assurance programs synthesize DAST, SAST, SCA, threat modeling, manual testing, config audits, vulnerability management, and risk acceptances—always retaining explicit coverage gaps rather than equating "ran DAST" with "met all security objectives."

## 11. Automating evidence collection in CI/CD

Pipeline integration standardizes scan timing and build binding, yet pipelines must prove scanners **hit the right scope**, logged in properly where needed, and did not skip major app areas.

Illustrative logical flow:

```text
1. Deploy exact target build to authorized test environment
2. Seed fixtures and verify application health
3. Verify test sessions per role; explicitly log auth pass/fail
4. Run scanner with approved policy, scope, and rate caps
5. Export reports, key requests/responses, run status, and coverage
6. Sanitize artifacts; generate manifest and checksums
7. Distinguish scan-failed, incomplete, findings-pending-review, and completed
8. Enforce quality gate per policy and verified finding states
9. Bind package to build/PR/release; archive per retention policy
```

This is a **pseudoworkflow**, not commands for any specific scanner. Handle exit codes and artifacts according to your pinned tool's documentation. Jobs failing from network or auth errors must report the true failure rather than zero alerts.

### Evidence-driven quality gates

Suppose policy states "block releases with unresolved High/Critical findings." Gates must:

1. Confirm the scan met **defined minimum coverage**.
2. Reconcile new, duplicate, and baseline findings to separate legacy from newly introduced flaws.
3. Count findings resolved only with verified fixes/retests or authorized FP/risk-acceptance decisions.
4. Record explicit fail/pending/pass reasons linked to the evidence package.

Never gate solely on "alert count equals 0"—a scanner that failed login emits few alerts while coverage collapses.

## 12. Securing and governing the evidence lifecycle

DAST reports often capture internal paths, tokens, session cookies, payloads, customer data, and topology metadata. Security evidence is itself an asset needing protection.

**Governance principles:**

- **Classification:** define permitted retention types, sensitivity tiers, storage locations, and allowed uses.
- **Minimization:** use synthetic accounts/fixtures and redact secrets before posting into PRs, issues, wikis, or external tools.
- **Access control:** enforce RBAC, separating raw originals from sanitized review copies, auditing reads where needed.
- **Integrity:** apply hashes, versioning, immutable storage, or audit logs tracking creators, reviewers, and approvers.
- **Lifecycle:** enforce retention schedules, reopen conditions, expiry deletion, and legal/incident holds.
- **Repeatability:** retain configs, run IDs, builds, fixtures, and test paths rather than relying on ephemeral vendor dashboards.

**Practical balance:** avoid pasting raw HAR files holding live credentials into every ticket. Extract relevant excerpts and store raw sources in restricted vaults where allowed. When redaction removes details, note which verification checks became impossible so reviewers understand evidence limits.

## 13. Metrics for evaluating evidence quality

Track these across clear reporting windows to improve the program:

| Metric | Interpretation | Misinterpretation risk |
|---|---|---|
| **% runs with complete manifest** | Runs recording scope, build, tool, auth health, timestamps, owner | Complete fields filled with stale/wrong values remain untrustworthy |
| **% findings with reproducible evidence** | Includes requests/responses, preconditions, controls, verdict | Not every finding class is 100% reproducible |
| **% endpoints/roles tested** | Measured against agreed inventory and scope | Counting URLs without roles/states inflates coverage |
| **Median time to triage** | Discovery to technical verdict | Segment by severity and complexity |
| **% remediations linked to fixes** | Fixed findings tied to builds, commits, test cases, results | Passing in a non-representative env may fall short |
| **Inconclusive / incomplete scan count** | Quantifies evaluation blind spots | Shrinking counts via arbitrary closures is fake progress |
| **% exceptions reviewed on time** | FPs and risk acceptances still valid against code/policy | Document triggers that invalidate prior decisions |

Illustrative example: out of 40 verified findings, 32 preserve complete requests, controls, builds, and technical reviews—yielding `32/40 = 80%` **record completeness**. That measures **documentation quality**, not that 80% of the system is secure.

## 14. Hands-on exercise: building a DAST evidence package

**Context:** you support Security Assurance for a test ordering API. A scanner suspects an authorization flaw on `GET /api/orders/{id}` during a test build run.

**Deliverables required:**

1. Write a security requirement and expected outcome for order-access testing.
2. Provision two synthetic accounts/fixtures, proving resource ownership by account A.
3. Execute positive control A and negative control B; capture requests, responses, statuses, correlation IDs, and session states.
4. Bind results to build, environment, scope, scanner version, and scan policy.
5. Create a finding record and reasoned verdict (TP, FP, or inconclusive), listing missing evidence if insufficient.
6. Assume a fix landed: design a retest verifying A keeps valid access while B receives zero data.
7. Assemble a manifest with sanitized artifacts, compute checksums, and specify storage and reviewer access controls.
8. Draft an assurance conclusion bounded strictly to tested scope, listing uncovered areas.

**Artifacts to submit:** one manifest, one finding/triage record, two sanitized request/response pairs, ownership/role proof, one retest record (real or explicitly labeled simulated), and a brief conclusion.

**Grading criteria:**

- End-to-end traceability: `requirement → test case → run → finding → decision → retest`.
- Valid controls included; never inferring flaws solely from HTTP status.
- Clean separation of TP, FP, inconclusive, and accepted risk.
- Explicit build, role, scope, timestamp, tool/ruleset, and uncovered gaps.
- Zero leaked tokens or live customer data in shared artifacts.
- Bounded, verifiable conclusions aligned strictly with evidence.

## 15. Common mistakes

| Mistake | Why it hurts | Remedy |
|---|---|---|
| Using a dashboard screenshot as sole proof | Omits inputs, conditions, builds, and methods | Preserve run metadata and relevant raw evidence |
| Marking "pass" from zero alerts | Scanner may lack login, crawl paths, or hit blocks | Check execution health and coverage independently |
| Focusing solely on URL counts | Misses roles, states, and business flows | Build `endpoint × role × state` matrices |
| Concluding from lone `200`/`403` codes | Status alone proves neither rights nor leaks | Pair controls, bodies/side effects, fixtures, and logs |
| Forgetting run commit/build | Cannot attribute bugs to releases | Bind artifacts to commits and deployments |
| Deleting old findings post-fix | Erases audit trail of flaw and remediation | Keep before/after evidence, triage, and retest links |
| Equating false positive with accepted risk | Confuses two fundamentally different decisions | Separate technical verification from risk approvals |
| Sharing full HARs with credentials | Leaks secrets and user data | Redact shares; store raw originals in restricted vaults |
| Storing hashes beside editable artifacts | Fails tamper detection if both change | Use history-tracked, access-controlled, or signed stores |
| Citing staging evidence for all prod behavior | Auth, WAF, configs, or data differ in prod | Document differences and add policy-aligned prod checks |

## 16. Summary

**DAST evidence** is provenance-rich, contextualized information sufficient to prove or refute a security claim **within tested scope**. It combines raw observations, scan configurations and preconditions, control tests, technical analysis, triage verdicts, remediation outcomes, and traceability.

In a continuous **Security Assurance** program, DAST achieves maximum value by connecting **security objectives → live tests → trustworthy evidence → accountable decisions → remediation → re-verification**. Evidence must maintain integrity, stay protected from disclosure, and report honestly on both **what was tested** and **what went untested**.
