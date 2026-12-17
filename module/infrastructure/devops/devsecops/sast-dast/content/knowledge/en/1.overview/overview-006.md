# Combining SAST and DAST to Close Detection Gaps

An application can have **zero alerts from a source-code scanning tool** and still expose data at runtime; conversely, a dangerous bug on a rarely accessed code branch may **not appear in a live application scan**. Therefore, in DevSecOps, SAST (Static Application Security Testing) and DAST (Dynamic Application Security Testing) should be used as two complementary sources of evidence.

**Lesson objectives:** After this lesson, you can explain the blind spots of each technique; select checks for each type of risk; correlate results from Semgrep/CodeQL and OWASP ZAP; verify false positives; and design CI/CD checkpoints without missing known vulnerabilities.

> **Core principle:** SAST primarily answers *"Is there a data flow or source-code pattern that could cause a flaw?"*; DAST primarily answers *"Does the running application show signs of vulnerability on the tested paths?"*. Both provide bounded evidence, not a certificate of absolute application security.

## 1. Why Coordinate Both?

### Two Different Perspectives on the Same Application

| Aspect | SAST — static testing | DAST — dynamic testing |
|---|---|---|
| Inputs | Source code, code/data-flow representations; sometimes bytecode | Running application/API, HTTP requests/responses, and actual behavior |
| Optimal phase | During coding, pull request creation, and pre-build | After deploying to an accessible test environment |
| Strengths | Pinpoints files, lines, dangerous data flows; sees unexecuted branches too | Tests real system behavior, runtime configuration, server, and parts of authentication flows |
| Common blind spots | Lacks runtime context, real configuration, access permissions, and business semantics | Observes only reachable parts of the app; struggles to see unexecuted code or untriggered conditions |
| Typical outputs | Rule ID, code location, source → sink, CWE, priority level | URL, parameters, request/response, evidence, confidence, and risk level |
| False positives | A data flow that looks dangerous but is properly bound or sanitized | An abnormal response misinterpreted as a flaw, e.g., a generic error page treated as SQL injection proof |

**Example:** An API concatenates a user parameter into an SQL string. Semgrep or CodeQL can detect the suspicious query construction pattern at a specific line of code. ZAP only has a chance to spot SQL injection symptoms if it scans the right endpoint, holds adequate permissions, and triggers that processing flow. If ZAP reports nothing, the SAST alert still requires analysis; failure to reproduce dynamically does not prove the code is safe.

In the opposite direction, staging may lack a `Secure` cookie flag or return improper HTTP security headers. ZAP observes the live response; a SAST pass analyzing only application code may miss flaws residing in the reverse proxy or deployment configuration.

### Detection Gap Matrix

The assessments below reflect **relative capability**, not a guarantee that every tool ships matching rules.

| Risk | What SAST can contribute | What DAST can contribute | How to close the gap |
|---|---|---|---|
| SQL injection, command injection | Analyzes untrusted data flowing into dangerous queries/commands | Checks abnormal responses or exploitation evidence along live paths | Use SAST's code path to prioritize endpoints; confirm behavior on staging, then fix at source/sink |
| XSS | Finds data sources entering HTML/JavaScript sinks without encoding | Checks certain reflected/stored scenarios within scan scope and browser support | Combine context-aware encoding in code with request/response checks; add front-end tests for DOM XSS |
| Insecure object access (IDOR/BOLA) | May suggest missing permission checks, though does not always grasp business policy | Tests the same resource with two accounts/roles; automated tools often need custom scripts | Write authorization tests against a user–resource matrix instead of relying solely on automated scans |
| Cookies, headers, TLS, reverse proxy config | Useful if relevant configurations fall within analysis scope | Directly observes headers and session attributes in the running environment | Inspect environment configs and re-verify post-deployment |
| Hardcoded secrets or weak cryptography | Can detect in scanned code and configs | Usually cannot see secrets residing only in source | Combine SAST with secret scanning and secret management; DAST cannot substitute |
| Business logic flaws | Usually hard to infer business requirements | Can detect via purpose-built user scenarios | Threat modeling, authorization tests, business-flow tests, and manual review |
| Libraries with CVEs | Occasionally rules detect dangerous usage patterns | May spot some version or behavioral cues, unreliable for enumerating dependencies | Must add SCA/SBOM; SAST + DAST do not adequately cover third-party components |

Do not sum SAST and DAST alert counts and treat that total as "real vulnerabilities." One bug may appear in both reports; one alert may be false; and a major risk category may never have been scanned at all.

## 2. Coordinated Workflow Across the Development Lifecycle

```mermaid
flowchart LR
    A[Developer creates PR] --> B[SAST: Semgrep / CodeQL]
    B --> C[Review results, fix code]
    C --> D[Build and functional tests]
    D --> E[Deploy isolated staging]
    E --> F[DAST: ZAP + authorization tests]
    F --> G[Correlate evidence and prioritize]
    G --> H{Meets security criteria?}
    H -->|No| I[Fix, add tests, rescan]
    I --> B
    H -->|Yes| J[Approve promote / release]
```

1. **When developer creates a PR:** run Semgrep for language/framework-appropriate rules; use CodeQL to trace data flows and deeper bug patterns if the project supports it. Tie results to the commit SHA so you know which version the alerts belong to.
2. **When build succeeds:** deploy the exact artifact intended for release to staging or an ephemeral environment. Prepare synthetic data, accounts with varying roles, API routes, and health checks.
3. **When the app is ready:** run ZAP baseline/passive scan for a fast pass; run scoped active scans and authentication/authorization tests for critical routes in authorized staging. Active scans can alter data; never run them automatically against production.
4. **When reports arrive:** link DAST URLs/endpoints to controllers/handlers, files, and SAST rules. Confirm each finding with real evidence, fix the root cause, then rescan.
5. **Before release:** apply policy to **verified new bugs**, document exceptions with owners and expiration dates; archive reports for traceability.

A practical execution cadence is typically **SAST on every PR**, **fast DAST after staging deploy**, and **deep DAST on schedule or before major releases**. Adjust frequency based on system sensitivity, runtime duration, and test-environment provisioning capability.

## 3. Hands-On Correlation of a Vulnerability Found by Both Sources

Suppose a Node.js service has an endpoint retrieving orders by a client-supplied code:

```javascript
// VULNERABLE EXAMPLE, for learning environments only.
app.get('/api/orders', requireLogin, async (req, res) => {
  const sql = `SELECT * FROM orders WHERE code = '${req.query.code}'`;
  const result = await db.query(sql);
  res.json(result);
});
```

`req.query.code` is an untrusted **source**. `db.query(sql)` is the query-executing **sink**. Interpolating `code` into SQL creates an SQL injection risk. In SAST, Semgrep or CodeQL can flag this if rules and library models recognize the data flow.

When testing staging, ZAP may detect abnormal behavior at `GET /api/orders?code=...`. However, **HTTP 500 or an SQL error message alone is insufficient to conclude exploitable SQL injection**. The triager must inspect evidence, stable reproducibility in an authorized environment, application logs, and its link to the code snippet.

Fix the root cause using parameterized queries:

```javascript
app.get('/api/orders', requireLogin, async (req, res) => {
  // The ? is illustrative; parameter syntax depends on the SQL driver.
  const sql = 'SELECT * FROM orders WHERE code = ?';
  const result = await db.query(sql, [req.query.code]);
  res.json(result);
});
```

After fixing, re-run the SAST rule and the dynamic test that reproduced the flaw. A cleared SAST alert only proves the rule no longer matches within analyzed scope; a passing DAST test only proves the risky behavior no longer reproduces in the tested scenario. To prevent regressions, add regression tests with special inputs and verify returned data strictly matches the order code.

### Case Where DAST Exposes a SAST Blind Spot: IDOR/BOLA

Another route enforces authentication yet lacks ownership verification:

```javascript
// VULNERABLE EXAMPLE: requireLogin only checks login status.
app.get('/api/orders/:id', requireLogin, async (req, res) => {
  const order = await orders.findById(req.params.id);
  if (!order) return res.sendStatus(404);
  res.json(order);
});
```

- Prepare two test accounts A and B; create `orderA` owned by A, and `orderB` owned by B.
- A calls the API to fetch `orderB`. Receiving B's data despite A lacking permission is strong evidence of **Broken Object Level Authorization (BOLA/IDOR)**.
- Generic SAST rules do not necessarily understand ownership in the data model. Conversely, a ZAP scan configured without two login sessions will also easily miss this flaw.

Fix by checking object-level authorization at the business layer or query, e.g., with an illustrative ORM:

```javascript
const order = await orders.findOne({
  where: { id: req.params.id, ownerId: req.user.id }
});
if (!order) return res.sendStatus(404);
```

If the system has roles like `admin`, apply the actual authorization policy instead of a single `ownerId` comparison across all roles. Write integration tests confirming A cannot read/modify B's orders while legitimate permissions still work.

## 4. Reading and Merging Results Without Over-Inferring

Each tool presents evidence differently. During triage, normalize into a record containing at least the following fields:

| Field | Meaning / example |
|---|---|
| `build` / `commit` | Commit SHA and artifact version scanned |
| `source` | `semgrep`, `codeql`, `zap`, `manual-test` |
| `identifier` | Rule ID/CWE; do not treat CWE as the unique ID of a bug |
| `location` | `src/orders.js:42` or `GET /api/orders?code=...` |
| `evidence` | Code flow, snippet, request/response with sensitive data minimized |
| `environment` | Branch, staging URL, config, role used during scan |
| `confidence` / `status` | Confidence, verified/unverified/false positive |
| `owner` / `due date` | Assignee, priority, and due date |

**Reading SAST reports:** With Semgrep, check rule ID, path/line, rule message, and snippet context. With CodeQL, trace the data path from source to sink (if the query provides code flow) and verify whether sanitizers were modeled accurately. Inspect all surrounding logic rather than concluding from the highlighted line alone.

**Reading ZAP reports:** For each alert, inspect URL, parameter, risk, confidence, evidence, and associated request/response. Cross-check authentication state, endpoint config, environment, and test data. Missing security header alerts can usually be verified directly from responses; injection alerts require checking concrete proof and reproducibility.

| Situation after correlation | Action |
|---|---|
| SAST flags and DAST reproduces the same flaw | Prioritize fixing; save both code location and runtime evidence; then regression-test both checks |
| SAST flags, DAST sees nothing | Check whether DAST reached the right route/role/condition; do not auto-mark false positive |
| Only DAST flags | Inspect configuration, code paths, frameworks/third-party libs, or business logic; add rules/tests if needed |
| Both are silent | Conclude only *"not detected within scan scope"*; re-evaluate coverage and supplementary tests |

Do not automatically merge two alerts merely because they share a CWE: two endpoints may have two distinct bugs. Merge only when evidence shows the same **root cause**, same resource/call path, or same remediation change. Merging aids prioritization and progress tracking, but must never erase traceability to original tool results.

### Distinguishing False Positives, Unverified Findings, and Misses

- **False positive:** concrete evidence shows the dangerous condition does not exist, e.g., values are bound via prepared statements; the reviewer must verify the exact driver and data path.
- **Needs verification:** evidence is insufficient, access was missing, or data to reproduce was lacking. This is **not** a false positive.
- **False negative:** a vulnerability exists but the tool missed it, due to unsupported rules, unscanned code branches, missing login, or missing test scenarios.
- **Accepted risk:** a real risk that is time-bound accepted with compensating controls; must never be relabeled as a false positive.

When applying a suppression/waiver, document rationale, evidence, approver, scope, and expiration date. Avoid disabling an entire rule just to turn the pipeline green. For recurring false positives, improve rule models or test fixtures; for misses, add paths, accounts, and test cases.

## 5. Integrating SAST/DAST into CI/CD with Semgrep, CodeQL, and ZAP

### SAST: Check Early and Keep Reports Traceable

Example running Semgrep from the source directory (requires Semgrep installed and access to appropriate rules):

```bash
semgrep scan --config auto --json --output semgrep.json .
```

This command demonstrates generating a JSON report. In real CI, select and pin language/framework-appropriate rulesets, control tool versions, and configure failure behavior by policy rather than assuming all alerts are critical bugs. Depending on setup, use error-reporting flags or a separate report-evaluation step so the pipeline fails on defined thresholds.

With **CodeQL**, the standard flow is determining languages and build steps, creating/analyzing the database with a fitting query suite, then exporting results (commonly via SARIF in CI integrations). Inspect the code flow to find the root cause; do not assume a CodeQL finding duplicates a Semgrep alert merely because they share a CWE.

**Sound PR configuration:** scan changed code against the current baseline, prioritizing high-risk new flaws; surface results in code reviews as report links or annotations; retain scheduled full-repository scans to catch older bugs and impacts of new rules.

### DAST: Scan the Right Deployed App with the Right Permissions

Example using OWASP ZAP Baseline Scan on authorized staging:

```bash
# STAGING_URL points to a ready, isolated staging environment.
docker run --rm \
  -v "$PWD:/zap/wrk/:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py -t "$STAGING_URL" -J zap-report.json -r zap-report.html
```

The command illustrates a Bash/Linux-style shell (such as an Ubuntu runner); mount paths must be adjusted on Windows. Baseline mainly spiders pages and runs passive checks; it **does not replace** active scans or authorization testing. ZAP exit codes can distinguish tool errors, WARN, and FAIL depending on configuration; CI must interpret exit codes/reports per policy rather than treating every non-zero exit code as a verified vulnerability.

To expand DAST coverage, supply OpenAPI/route inventories, configure login contexts and accounts per role, verify tokens/sessions, and enable the spider to reach critical routes. Run active scans, fuzzing, or impactful tests only on **authorized environments**, using synthetic data, rate/scope limits, and guaranteed state recovery. Never print credentials or sensitive-data requests into public logs.

### Suggested Quality Gate Policy

| Checkpoint | Conditions to apply | When issues arise |
|---|---|---|
| Pull request — SAST | No new verified Critical/High flaws; sound rule quality and minimum coverage | Block merge per policy, assign owner, require fix or time-bound waiver |
| Post-staging deploy — fast DAST | Essential endpoints reachable; no new verified severe issues | Block promote and require reproduction/fix |
| Scheduled deep scan | Scoped active scan, multi-role authentication, reports, and regression tests | Open tickets with evidence, prioritize by impact and exploitability |
| Pre-release | Re-review open findings, backlog age, and waiver expirations | Release owner decides based on evidence, recording remaining risk |

A pipeline may record *needs verification* alerts without blocking every change; conversely, a reproduced severe bug must be handled promptly even if the tool rule rated it low. Policy must specify who has authority to verify, who approves exceptions, and remediation SLAs.

### Data and Secrets During Scanning

DAST requests/responses and reports may contain session cookies, tokens, or user data. Use test accounts, mask/strip sensitive data before storing artifacts, set report retention limits, and restrict viewing permissions. Prevent scanners from reaching beyond the approved host/path list. Always record tool/rule versions and commits so before/after results are comparable.

## 6. Mini Exercise: Evidence Mapping

**Context:** The team is preparing to release an ordering API. You have source code, staging with accounts A/B, Semgrep or CodeQL, and ZAP. The goal is to prove the checks complement each other.

1. **Define scope:** record `GET /api/orders`, `GET /api/orders/:id`, roles A/B, login states, commit SHA, and staging URL. Use synthetic data only.
2. **Run SAST:** inspect the code-lookup order route; note rule ID, file/line, source/sink, and rule-matching conditions. If no alert appears, record the exact rules/version and scan scope.
3. **Run DAST:** scan staging with ZAP; record alerts, risk/confidence, endpoints, and evidence. Perform a controlled script/integration test where A accesses an order belonging to B.
4. **Correlate:** group findings by root cause; for each finding decide `confirmed`, `needs verification`, `false positive`, or `accepted risk` (if approved). Never relabel solely to reduce bug counts.
5. **Remediate and regress:** fix the query with parameter binding; add object-level authorization; re-run SAST, ZAP, and cross-account tests. Record before/after results for the same commit or artifact.

Short log template:

| Finding | SAST | DAST / dynamic test | Verification evidence | Action |
|---|---|---|---|---|
| SQL injection risk on `/api/orders` | May show SQL string concatenating `req.query.code` | May observe symptoms at scanned endpoint | Check source → sink flow and reproducibility in staging | Bind parameters, add regression test |
| A reads B's order | Generic rules may miss ownership | Two-account test reveals unauthorized data | Response returns B's data under A's session | Enforce object-level authorization, role-coverage tests |
| Cookie missing `Secure` on HTTPS staging | Unlikely to see reverse proxy config | ZAP observes response header | Live `Set-Cookie` lacks attribute | Update configuration, re-verify |

### Self-Check Questions

1. **DAST reports no SQL injection, yet SAST finds untrusted data entering SQL. Close the alert?** No. Read the code flow, check parameterization, and verify endpoint/role/scan conditions; DAST may not have reached the buggy flow.
2. **Neither SAST nor ZAP reports BOLA. Is the app's authorization secure?** Cannot conclude that. You must test access policies with multiple real test accounts and resources.
3. **Should CI fail on every ZAP WARN?** Not by default. Define thresholds, verify severity, and review concrete cases; maintain a workflow to handle unverified findings.

## 7. Limitations to Remember

- SAST depends on rules, language support, and data-flow analysis capabilities; DAST depends on scanned scope, login state, seed data, and runtime behavior.
- Application security also requires authorization unit/integration tests, design reviews, code reviews, secret scanning, SCA, infrastructure/configuration checks, and risk-based manual testing.
- **Coverage is more useful than alert counts:** track the percentage of critical endpoints tested across roles, verified new bugs, false positive rate post-triage, remediation time, and recurring bugs. Counting endpoints is only a proxy metric and does not fully reflect tested business branches.
- Evidence from both tools is most reliable when tied to **the same artifact version**, a documented environment, and a repeatable reproduction scenario.

When coordinated properly, SAST helps teams find and fix risks right while writing code; DAST tests those assumptions in the running application and uncovers issues that only emerge at runtime. The value of combining them lies in **traceability, verification, and closing detection gaps**, not merely running more tools to check boxes.
