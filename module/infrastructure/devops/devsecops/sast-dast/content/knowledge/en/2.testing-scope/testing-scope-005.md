# Connecting CWE, OWASP Top 10, and OWASP ASVS to Testing Scope

In DevSecOps, asking “did we run SAST and DAST?” is not enough to answer “which risks did we test?”. Results from Semgrep, CodeQL, or OWASP ZAP only make sense when you know **what was tested, which security requirements had to be met, which verification techniques were used, and what remained uncovered**.

Three common planning references serve distinct roles:

- **CWE (Common Weakness Enumeration)** describes specific *weakness types* in software design or implementation: for instance, CWE-89 (SQL injection) or CWE-639 (authorization bypass through user-controlled key).
- **OWASP Top 10** groups *priority awareness categories of web security risk*: for example, A05:2025 – Injection and A01:2025 – Broken Access Control.
- **OWASP ASVS (Application Security Verification Standard)** provides *evaluable verification requirements* for web/API applications: for instance, verifying database queries are protected against injection or data is accessible only to authorized principals.

This lesson belongs to the **Testing Scope** chapter of the `DEVSECOPS_SAST_DAST` module. Its goal is to connect those frameworks into a **well-scoped testing checklist**: choosing weaknesses to hunt for, prioritizing risks, defining acceptance criteria, combining SAST–DAST–manual testing, and tracking evidence in CI/CD.

## 1. Distinguishing the Three Perspectives

| Reference Framework | Core Unit | Question Answered | How to Use in Scoping | What NOT to Interpret It As |
|---|---|---|---|---|
| **CWE** – MITRE | Weakness with `CWE-nnn` ID and mechanism description | “What types of flaws could the application have?” | Tag findings, pick rules, and design test cases by root cause | An inventory of every real vulnerability in an app; default severity |
| **OWASP Top 10:2025** | Risk categories `A01:2025`…`A10:2025` | “Which web risk categories need attention?” | Establish priority risk groups and check program-level gaps | A complete test checklist or proof of compliance |
| **OWASP ASVS 5.0.0** | Individual verification requirements with ID and level | “Which specific controls must be proven?” | Define pass/fail criteria, who verifies, evidence, and target level | An automated scanner or certificate generated after scanning |

Keep this relationship in mind:

```mermaid
flowchart TD
  T["Assets, business flows, and risks"] --> O["OWASP Top 10:2025\nRisk categories needing attention"]
  O --> A["ASVS 5.0.0\nRequirements to verify"]
  O --> C["CWE\nRelated weakness types"]
  A --> S["Test scenarios + pass/fail criteria"]
  C --> S
  S --> R["SAST / DAST / manual / SCA / config"]
  R --> E["Evidence, findings, gaps"]
  E --> T
```

Arrows in the diagram represent a **planning workflow**, not an implied mandatory one-to-one mapping across CWE, Top 10, and ASVS. One Top 10 category can encompass many CWEs; one weakness can relate to multiple ASVS requirements; one ASVS requirement may demand more than one verification method.

### 1.1. CWE Is a “Weakness Dictionary,” Not CVE

- `CWE-89` describes the SQL injection weakness type: untrusted input can alter query structure.
- `CWE-639` describes authorization flaws where changing a key/ID lets users access someone else's data.
- **CVE** is an identifier for a specific published vulnerability in a particular product/version; **CWE** describes a flaw pattern that can appear across many products.

A SAST alert tagged `CWE-89` **does not yet prove** SQL injection is exploitable in the running environment. It is a signal to investigate data paths and execution conditions. Similarly, DAST finding nothing **does not prove** the corresponding weakness is absent.

### 1.2. OWASP Top 10 Guides Prioritization

**The version must be explicitly stated.** This lesson uses **OWASP Top 10:2025**, with ten categories:

| Code | Risk Category | Scope-Guiding Question |
|---|---|---|
| A01:2025 | Broken Access Control | Do any endpoints, objects, or functions lack role/ownership access checks? |
| A02:2025 | Security Misconfiguration | Do any configs, auxiliary endpoints, HTTP responses, or deployment layers expose risk? |
| A03:2025 | Software Supply Chain Failures | Are sources, dependencies, build processes, and releases controlled? |
| A04:2025 | Cryptographic Failures | Is sensitive data properly protected in transit, at rest, and during key management? |
| A05:2025 | Injection | Does untrusted input enter SQL, commands, templates, or dangerous execution contexts? |
| A06:2025 | Insecure Design | Do business flows and architecture lack necessary controls by design? |
| A07:2025 | Authentication Failures | Can authentication controls be bypassed or weakened? |
| A08:2025 | Software or Data Integrity Failures | Does the system verify integrity of software, data, and update flows? |
| A09:2025 | Security Logging and Alerting Failures | Are key security events logged and alerted for response? |
| A10:2025 | Mishandling of Exceptional Conditions | Can exceptions, errors, or unexpected states cause information leaks or “fail open” behavior? |

This list is a **web risk awareness framework**, not a substitute for risk assessments tailored to industry, architecture, personal data, business rules, or application type. For instance, multi-tenant services require tenant-isolation scenarios even though “multi-tenant” is not a separate Top 10 line item.

**Be careful with older materials:** A03:2021 was *Injection*, whereas A03:2025 is *Software Supply Chain Failures*. Injection moved to **A05:2025**; Security Misconfiguration moved from A05:2021 to **A02:2025**. SSRF, formerly A10:2021, is placed into A01:2025 under the current taxonomy. When importing older reports, preserve both the code and year rather than comparing just “A03.”

### 1.3. ASVS Turns Risks into Verifiable Requirements

ASVS 5.0.0 (stable release published May 30, 2025) divides verification requirements into **Level 1, Level 2, Level 3** in ascending order of depth and assurance. Select the level based on risk context, application traits, and organizational goals; do not treat tool rule counts as an “ASVS level.”

ASVS IDs have the format `<chapter>.<section>.<requirement>`. When recording them in docs/issues, include the version, for example:

- `v5.0.0-1.2.4`: verify database queries and operations are protected against SQL injection / database injection via parameterized queries, ORMs, or appropriate mechanisms.
- `v5.0.0-8.2.2`: verify only authorized principals can access each specific data object, preventing IDOR/BOLA.
- `v5.0.0-3.3.1`: verify cookies have the `Secure` attribute and follow the cookie name-prefix rules specified by this requirement.
- `v5.0.0-15.2.1`: verify software components do not exceed defined update/remediation timelines.

**Checking only part of a requirement is insufficient to mark the whole requirement as passing.** For example, a cookie with `Secure` whose name violates the rest of `v5.0.0-3.3.1` cannot automatically be marked PASS for the entire requirement.

IDs changed between **ASVS 4.0.3** and **5.0.0**; when upgrading versions, consult the official mapping tables provided by OWASP instead of matching identical section numbers.

## 2. Mapping from Risk to Testing Objectives

Instead of grabbing every catalog to scan indiscriminately, start from **high-value assets and flows**, then build links from weaknesses to verification requirements. The table below is an **illustrative practical mapping**, not an official or exhaustive mapping among the three standards:

| Risk Scenario in Scope | Matching CWE | Top 10:2025 Category | ASVS 5.0.0 Requirement to Define Criteria | Verification Method |
|---|---|---|---|---|
| API concatenates `userId` directly into SQL | `CWE-89` | **A05 Injection** | `v5.0.0-1.2.4` – prevent database injection | SAST dataflow (Semgrep/CodeQL), code review; DAST/staging tests if safe |
| User A changes `orderId` to read user B's order | `CWE-639` | **A01 Broken Access Control** | `v5.0.0-8.2.2` – object-level authorization | DAST/manual with two users owning separate data; authorization code review |
| Session cookie sent over HTTPS lacks `Secure` or violates naming rules | `CWE-614` for missing `Secure` | Related to **A02 Security Misconfiguration** or context-dependent category | `v5.0.0-3.3.1` – cookie attributes and naming | Passive DAST, inspect headers on every cookie-issuing flow, config review |
| Dependency exceeds defined patching SLA | CWE depends on specific flaw; **no single fixed CWE** | **A03 Software Supply Chain Failures** | `v5.0.0-15.2.1` – components meet update timelines | SCA/SBOM, review versions, release sources, and patching workflow |
| Sensitive endpoint lacks server-side permission verification | `CWE-862` – Missing Authorization | **A01 Broken Access Control** | `v5.0.0-8.2.1` – function-level access control | Role-based DAST, authorization unit/integration tests, code review |
| API accepts OS command from client input | `CWE-78` | **A05 Injection** | `v5.0.0-1.2.5` – prevent OS command injection | SAST dataflow, controlled functional tests in isolated environment |

**Three rules for reading the table:**

1. **CWE states “what kind of flaw.”** Pick the most specific ID supported by evidence; do not blindly tag CWE-89 onto a generic SQL error simply because the server returned HTTP 500.
2. **Top 10 states “which risk category.”** Categories are for guidance and aggregation. Assigning a finding to a category can vary by context; always state the version.
3. **ASVS states “what must be verified.”** Reporting PASS requires sufficient evidence for the full requirement text at the chosen level, even when tools emit zero alerts.

Techniques like **SCA**, **secret scanning**, configuration analysis, threat modeling, and manual testing each have distinct roles. SAST/DAST are valuable, yet **cannot by themselves prove the entirety of ASVS or Top 10**.

## 3. Defining “Scope” Before Selecting Rules and Tools

Testing scope is a **reproducible technical contract**: it specifies allowed components, conditions, risks, verification depth, and decision criteria.

### 3.1. Defining Assets and Boundaries

For an ordering application with a frontend, API, database, and authentication service, record at a minimum:

| Scope Component | Information to Record | Consequence if Omitted |
|---|---|---|
| **Assets / code** | Repository, branch/commit, service, languages, packages, generated or ignored code | SAST reports “no bugs” on an overly narrow scope |
| **Running application** | Staging hostname, build ID, API paths, backing services, proxy/WAF config | DAST does not know which version is being tested |
| **Entry points** | UI flows, OpenAPI APIs, uploads, webhooks, background jobs, callbacks | Sensitive features go uncrawled |
| **Identities & privileges** | Guest, user A, user B, admin, tenant A/B; test accounts and synthetic data | Cannot evaluate horizontal/vertical authorization |
| **Data & business logic** | Orders, profiles, files, keys; sensitivity levels and negative scenarios | Wrong prioritization of test cases |
| **Operational constraints** | Authorized targets, request rate, run window, data reset method, prohibited endpoints | Active DAST may cause unwanted load or data changes |
| **Exclusions** | Third-party systems, production, real payment flows, real accounts, untouched data | Unclear authorization boundaries and conclusions |
| **Stop / pass criteria** | ASVS requirements, test cases, evidence, error thresholds, approver | Successful scan execution mistaken for complete testing |

An API with 50 endpoints where ZAP reaches only `/login` is still **insufficient DAST scope**, even if the tool exits cleanly and reports zero issues.

### 3.2. Tying Scope to “Attack Paths” and “Control Paths”

Consider the “view order” workflow:

- **Asset:** order data containing customer information.
- **Entry point:** `GET /api/orders/{orderId}`.
- **Trust boundary:** client supplies `orderId`, server verifies identity and ownership.
- **Risk:** user A reads user B's data.
- **Hypothesized weakness:** `CWE-639`.
- **Priority category:** `A01:2025`.
- **Acceptance requirement:** `v5.0.0-8.2.2`.
- **Evidence:** requests to the same endpoint with two login sessions, responses, and actual privileges of each account; logs/traces as needed.

This turns “authorization testing” into a repeatable scenario rather than an ill-defined checkbox.

## 4. From Risk Catalog to a Trackable Test Matrix

A practical matrix can live in an issue tracker, spreadsheet, or test management file. Each row binds **one specific requirement** to **one defined scope** and verification method:

| Case ID | Asset / Target | Risk & CWE | ASVS | Method | Pass Criteria & Evidence to Store | Status |
|---|---|---|---|---|---|---|
| SC-01 | `POST /api/search`, DB query | A05:2025, CWE-89 | `v5.0.0-1.2.4` | SAST + review + controlled DAST | Input cannot alter SQL structure; parameterized queries; save file/line and test request/response | Not run |
| AC-01 | `GET /api/orders/{id}` | A01:2025, CWE-639 | `v5.0.0-8.2.2` | Manual/API DAST with users A/B | User A views order A; user A cannot view/edit order B; store state and token-redacted test sessions | Not run |
| AC-02 | `POST /api/admin/reports` | A01:2025, CWE-862 | `v5.0.0-8.2.1` | Integration/API test with user/admin | Unprivileged user rejected server-side; valid admin succeeds | Not run |
| CFG-01 | Session cookie responses | A02:2025; CWE-614 if Secure missing | `v5.0.0-3.3.1` | Passive DAST + header review | All in-scope cookie-issuing paths satisfy Secure and cookie naming requirements | Not run |
| SC-02 | Build dependencies | A03:2025; CWE per specific flaw | `v5.0.0-15.2.1` | SCA + patch review | No component exceeds approved SLA; save SBOM/scan and exception decisions | Not run |

Statuses must be clearly defined, for example:

- `NOT_RUN`: not yet executed.
- `PASS`: tested with sufficient evidence meeting the **entire** requirement within this scope.
- `FAIL`: a violation was verified.
- `INCONCLUSIVE`: results insufficient to conclude (missing permissions, network error, bad test data, etc.).
- `N/A`: not applicable; record rationale, approver, and conditions to re-evaluate.

An `N/A` status is valid when the targeted feature/condition **truly does not exist** in the test target; do not mark `N/A` simply because a scanner lacks support or the team ran out of time.

### 4.1. Choosing ASVS Level and Applicability-Based Coverage

ASVS Level 1 is often the starting point for establishing a verification baseline; applications handling high-value transactions or sensitive data may need Level 2/3 depending on risk assessment. The final choice rests on organizational and application security assurance criteria.

A transparent calculation:

```text
Applicable = total ASVS requirements assessed as applicable
Verified   = applicable requirements with sufficient PASS or FAIL evidence
Coverage   = Verified / Applicable * 100%

Example:
40 applicable requirements; PASS 26; FAIL 4; INCONCLUSIVE 5; NOT_RUN 5
Verified = 26 + 4 = 30  =>  Coverage = 30/40 = 75%
Pass rate among verified requirements = 26/30 ≈ 86.7%
```

**Coverage does not equal pass rate.** The example above has **4 FAILs**, even with 75% coverage. Reports must state the ASVS level/version, N/A count, and exclusion reasons. Separate scanner coverage from overall requirement coverage, since several requirements call for design review and manual testing.

## 5. Selecting SAST, DAST, and Complementary Techniques per Scope

| Verification Goal | SAST – Semgrep/CodeQL | DAST – ZAP / Runtime Tests | Necessary Complements |
|---|---|---|---|
| SQL/command injection | Detects string concatenation, source–sink, and missing sanitization | Probes running endpoints in authorized environment, records requests/responses | Code review, unit tests, parameterized query checks |
| Object-level authorization | Can find calls missing permission checks, depending on framework/rules | Uses multiple identities and differently owned data to verify access | Custom business tests; policy and server authorization review |
| Headers / cookies / config | Finds configs in repo if rules support it | Observes headers/cookies on live app and proxies | Ingress, deployment, and environment config reviews |
| Outdated dependencies | Generic SAST rules do not replace dependency inventory | DAST rarely identifies all components reliably | SCA, SBOM, version verification, and patching policy |
| Multi-step business approval flows | May catch some direct bypasses | Automated crawlers struggle to infer business rules | Threat modeling, manual testing, and integration tests |
| Suspicious activity detection | Inspects logging emission points in code | Generates events in test environment and checks output | SIEM/log pipeline, alerting, incident response process |

**Operational principle:** testing methods are chosen by the *type of evidence needed*; do not choose a technique solely because you own a scanner.

### 5.1. What Evidence Does SAST Need?

Example Semgrep/CodeQL SQL injection finding:

```text
Finding: Possible SQL injection
Rule/query: <ID + version>
CWE: CWE-89
Asset: order-api, commit abc1234
Location: src/order/search.js:42
Source: req.query.term
Flow: request -> string concatenation -> database query
Sink: db.query(...)
Review: No parameterization seen in analyzed processing path
Disposition: Needs verification; exploitability not yet confirmed
```

The reviewer must inspect the framework, validation, sanitizers, branch conditions, and reachability of the call path. If it is a false positive, record concrete evidence before adding a local suppression.

### 5.2. What Evidence Does DAST Need?

For authorization testing:

```text
Build: staging-2026.12.07.1
Account A: test-user-a (owner of order 101)
Account B: test-user-b (owner of order 202)
Request A1: GET /api/orders/101 with session A -> 200 (allowed)
Request A2: GET /api/orders/202 with session A -> 403 (denied)
Request B1: GET /api/orders/202 with session B -> 200 (allowed)
Expectation: no order 202 data disclosed to A
Evidence: request/response with Cookie, Authorization, and personal data masked
Limit: verifies only the endpoint and roles listed in the test case
```

The data above is **illustrative only**: in a real system, the status code might be 404 instead of 403 to avoid disclosing object existence. The core criterion is **returning no unauthorized data/action**, along with consistent behavior per policy. An anonymous ZAP baseline scan does not replace this dual-account scenario.

## 6. Two End-to-End Examples Linking CWE → Top 10 → ASVS → CI/CD

### Example A: SQL Injection in Search API

The application takes a query from the request and builds SQL via string concatenation:

```javascript
// Vulnerable example, for learning in an isolated environment only.
app.get("/api/search", async (req, res) => {
  const sql = "SELECT * FROM products WHERE name = '" + req.query.q + "'";
  const rows = await db.query(sql);
  res.json(rows);
});
```

**Scoping:** repository containing the handler; `GET /api/search` endpoint on staging; synthetic product data; do not scan real databases. Risk is mapped to `CWE-89`, category `A05:2025 – Injection`, requirement `v5.0.0-1.2.4`.

**SAST:** create or choose a rule detecting client input concatenated into a SQL execution sink. Semgrep fits fast PR rule checks; CodeQL fits deep dataflow analysis for supported languages/frameworks. If a rule emits no alert, **you cannot yet mark ASVS as PASS**.

**DAST:** deploy staging, constrain endpoints and data; test valid/anomalous inputs with authorization, observing sanitized requests/responses and logs. A lone 500 error is only a clue; never claim confirmed SQL injection without concrete evidence.

**Remediation:** separate data from SQL statements via parameterized queries. Example with a driver supporting `?` placeholders:

```javascript
app.get("/api/search", async (req, res) => {
  const rows = await db.query(
    "SELECT * FROM products WHERE name = ?",
    [req.query.q]
  );
  res.json(rows);
});
```

After fixing, re-run SAST and regression/DAST tests on **the exact new commit and staging deployment**. Store evidence of both the changed code and post-fix behavior; evaluate the ASVS requirement across its full applicable scope.

### Example B: IDOR/BOLA When Fetching Orders

An API `GET /api/orders/{id}` checks only that the user is logged in, then returns the order by `id` without verifying ownership.

**Classification:** `CWE-639` (modifying key/ID to access another user's record) → `A01:2025 – Broken Access Control` → `v5.0.0-8.2.2` (object-level data authorization).

**Test case design:** at least two accounts and two orders belonging to different principals, with cases: owner reads own order (positive), another user reads order (negative), another user modifies/cancels order if the API supports it (negative). If the service is multi-tenant, add cross-tenant cases.

**Verification:** send requests using valid A/B sessions and inspect status, body, and server-side data changes. Even if an unauthorized request returns 200 without leaking content, review policy and the entire response; a 200 status alone is insufficient to conclude IDOR. After fixing server-side authorization checks, add an integration test as a regression gate.

**Pitfall:** SAST may not understand dynamic policies or authorization services living in another layer; unauthenticated DAST struggles to detect it either. Hence, you cannot infer “A01 was fully tested” from a single scan report.

## 7. Integrating the Selected Scope into CI/CD

Place results at meaningful checkpoints:

```mermaid
flowchart LR
    P["Pull request"] --> S["SAST Semgrep/CodeQL\nCode + rules + CWE"]
    S --> B["Build & deploy staging\nBuild ID + environment"]
    B --> D["DAST ZAP baseline\nHTTP evidence"]
    D --> M["Manual / API tests\nRoles + business logic"]
    M --> G["ASVS test matrix\nPASS / FAIL / Gap"]
    G --> R["Review / fix / re-run"]
```

| Timing | Activity | Data to Store | Testing Scope Defined By |
|---|---|---|---|
| PR/commit | Semgrep, CodeQL, secure unit/integration tests | Commit, rule/query version, file/line, CWE, triage decision | Code paths and languages actually scanned |
| After staging deploy | ZAP baseline/passive, security functional tests | URL, build ID, secret-redacted headers and requests/responses, reached endpoints | Configured hosts/paths/scope/context/auth |
| Scheduled or pre-release | Controlled active DAST, role-based API tests | Synthetic accounts, data, rate, results, and verified findings | Authorized endpoints, roles, and actions |
| On build/dependency schedule | SCA/SBOM, source and patch policy review | Component list, versions, exposure level, SLA | Analyzed artifacts and dependency trees |
| Gate/release review | Aggregate ASVS and relevant Top 10 categories | Status matrix, time-bound exceptions, owners, and evidence | Applicable requirements, ASVS level, accepted risks |

CI can export **SARIF** from supporting tools to display findings inline with code, while storing ZAP JSON/HTML reports. Each finding should carry a stable identifier and links to CWE, versioned Top 10 categories, and ASVS requirements **only when the mapping has been verified**. An automated tag does not automatically become proof of compliance.

To prevent noisy gates, teams typically prioritize **new, high-risk, triaged findings**, paired with an exception workflow requiring rationale, owner, and review date. Avoid defaulting to “zero alerts” as the sole security gate.

For ZAP active scans, scan only authorized addresses with accurate auth and boundary settings, rate/time limits, and data restoration plans. Production is not implicitly in scope just because the tool can reach it.

## 8. Handling Findings, False Alerts, and Scope Gaps

When receiving an alert, follow this sequence:

1. **Validate asset and version:** does it belong to the commit/build/host requested for testing?
2. **Read raw evidence:** which data path and code location does SAST show; which request/response did DAST observe?
3. **Assign the most accurate CWE:** if the mechanism is unclear, leave unassigned temporarily instead of guessing from the rule name.
4. **Assign versioned Top 10:** use for risk aggregation, not as a substitute for technical judgment.
5. **Cross-check ASVS:** which requirement does this finding affect, and has the entire requirement been tested?
6. **Triage:** `TRUE_POSITIVE`, `FALSE_POSITIVE`, `INCONCLUSIVE`, or justified risk acceptance; assign owner, evidence, and fix direction.
7. **Re-run on exact scope:** confirm the flaw disappears or the control meets criteria, while checking for side effects of the fix.

**Example SAST false alert:** a rule flags string concatenation near a DB query, yet the actual query uses a parameterized API and the flagged variable never enters SQL syntax. Conclusions must rest on real data flow and analyzer framework awareness, not just the CWE label.

**Example DAST missing context:** the crawler logged in only as a regular user, never reached admin APIs, and reported no authorization errors. This is a **coverage gap**, not a false positive and not a PASS for admin-related requirements.

**Example insufficient evidence:** an anomalous request yields HTTP 500. There is no proof of exposed data or altered SQL syntax. Mark `INCONCLUSIVE` and add safe verification instead of declaring CWE-89.

In reporting, separate at least three axes:

| Axis | Question | Example |
|---|---|---|
| **Coverage** | Which components/requirements were tested? | 30/40 applicable ASVS requirements verified |
| **Quality of evidence** | Is the evidence strong enough to conclude? | Dual user sessions and reconciled responses; not just anonymous crawling |
| **Residual risk** | What risks remain or are accepted? | 2 authorization bugs being fixed, 1 time-bound exception, 5 unverified requirements |

Reporting “Top 10:2025 coverage 10/10” is meaningful only if it lists **specific scenarios, scopes, and verifiable criteria per category**; it cannot be treated as a certification of “OWASP Top 10 compliance.”

## 9. Practice Exercises

**Scenario:** An e-commerce service has login, order, admin, and upload APIs; built with Java/Spring, reverse proxy, and database. The team has Semgrep or CodeQL for code analysis and ZAP for staging.

### Exercise 1 – Build Three Matrix Rows

Create matrix rows for three scenarios:

1. Parameter `q` from the search API is concatenated into a SQL statement.
2. User A swaps `orderId` and receives B's data.
3. The session cookie on staging lacks the `Secure` attribute.

Each row must include **asset, CWE (if applicable), Top 10:2025, ASVS 5.0.0 ID, check method, PASS/FAIL evidence, exclusion conditions, and result owner**.

*Suggested solution:* use `CWE-89 / A05:2025 / v5.0.0-1.2.4`, `CWE-639 / A01:2025 / v5.0.0-8.2.2`, and `CWE-614 / A02:2025 (context-dependent classification) / v5.0.0-3.3.1` respectively. The cookie case must check the **full requirement text**, not just `Secure`.

### Exercise 2 – Evaluate Scanner Conclusions

Given the result: “Semgrep: 1 CWE-89 alert; ZAP baseline: 0 SQL injection alerts; CI job green.” Can you conclude `v5.0.0-1.2.4 = PASS`?

**No.** The SAST alert requires triage; ZAP baseline scans mostly passively and does not thoroughly verify injection. You must inspect the commit, code path, test config, covered endpoints, and query-handling method before concluding. Without sufficient evidence, the status must be `INCONCLUSIVE`, or `NOT_RUN` for untested portions.

### Exercise 3 – Audit Coverage

A team announces: “10/10 Top 10 categories and ASVS Level 2 passed because all jobs are green.” Request the minimum supporting evidence:

- List of applicable ASVS **5.0.0** requirements for the chosen level, N/A items, and justifications.
- Asset/endpoint/role/data matrix, scenarios mapped to Top 10:2025 categories, and actual evidence.
- Manual review / business logic test results alongside SAST/DAST, plus FAIL/INCONCLUSIVE statuses.
- Triage decisions, exceptions, and post-fix re-verification.

Without these artifacts, you can say **the jobs ran successfully**, but there is no basis to claim ASVS Level 2 has been fully satisfied.

## 10. Project Application Checklist

- [ ] Clearly record the **versions** of CWE, OWASP Top 10, and ASVS used (especially Top 10:2025 and ASVS 5.0.0).
- [ ] List assets, commits/builds, environments, endpoints, roles, test data, and out-of-scope systems.
- [ ] Select applicable ASVS requirements by level/risk; establish PASS/FAIL criteria, N/A items, and reviewers.
- [ ] Map priority Top 10 categories to **concrete scenarios** on those assets.
- [ ] Use CWEs specific enough to describe root causes; do not assign IDs before evidence identifies the weakness.
- [ ] Select SAST, DAST, manual review, SCA, and business testing based on **required evidence**.
- [ ] Verify code and endpoint/role coverage; do not treat a “0 alerts” scan as proof of coverage.
- [ ] Store secret-redacted results, triage false positives, and clearly record inconclusive cases.
- [ ] Integrate checks into CI/CD with release gates driven by risk level and verification status.
- [ ] After fixes, re-run against the exact requirement and environment, recording before/after evidence.

**Core takeaway:** CWE names **weakness types**, OWASP Top 10 organizes **risk priorities**, and ASVS defines **verifiable conditions**. Quality testing scope combines these three lenses with assets, identities, environments, methods, and concrete evidence. SAST/DAST scanning is one part of verification, not the entire scope of application security assurance.

## Official References

- [MITRE CWE – Common Weakness Enumeration](https://cwe.mitre.org/) and [CWE-639 – Authorization Bypass Through User-Controlled Key](https://cwe.mitre.org/data/definitions/639.html).
- [OWASP Top 10:2025](https://top10.owasp.org/2025/) and [introduction to changes from the 2021 edition](https://top10.owasp.org/2025/0x00_2025-Introduction/).
- [OWASP ASVS – Stable Release 5.0.0](https://asvs.owasp.org/) and [official ASVS requirement identifiers](https://github.com/OWASP/ASVS).
- [List of ASVS 5.0.0 requirements with IDs and levels](https://github.com/OWASP/ASVS/blob/master/5.0/docs_en/OWASP_Application_Security_Verification_Standard_5.0.0_en.xml).
- [ASVS 4.0.3 ↔ 5.0.0 mapping tables](https://github.com/OWASP/ASVS/tree/master/5.0/mappings).

The mapping examples and test cases in this lesson illustrate how to design testing scope; in real application, always cross-check official requirement versions, system architecture, and authorized testing policies.
