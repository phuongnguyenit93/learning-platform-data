# Comparing SAST and DAST by Inputs, Execution Timing, and Evidence Types

In DevSecOps, **SAST (Static Application Security Testing)** and **DAST (Dynamic Application Security Testing)** answer two complementary questions:

- **SAST:** "Looking at the code and data flow, what *could* create a vulnerability?"
- **DAST:** "When the application actually runs, which behavior or response shows that a security risk *is manifesting*?"

The most important difference does not lie in tool names, but in the **analyzed inputs**, **when they can run**, and **the evidence test results provide**. Understanding these three points helps select the right technique for each risk, read alerts accurately, and integrate Semgrep, CodeQL, and OWASP ZAP usefully into CI/CD.

## 1. Quick Comparison Table

| Aspect | SAST – static analysis | DAST – dynamic testing |
|---|---|---|
| Observed target | Source code, syntax, program structure, data flow; some tools also analyze intermediate code/bytecode | Deployed application, HTTP/API interfaces, network requests and responses, runtime behavior |
| Minimum inputs | Code or artifacts supported by the analyzer; ruleset/queries | Accessible target URL/address and a running application |
| Helpful additional context | Language, framework, build config, internal dependencies, source–sink models | Test accounts, login sessions, API schema/OpenAPI, endpoint list, test data, proxy |
| Needs application running? | Usually **no**; some analyses require a build or code database | **Yes**, because requests must be sent and live responses observed |
| Earliest timing | Once code exists: in IDE, commit, pull request, pre-build/deploy | After the application or preview build is running and reachable |
| Detection method | Code pattern matching, data relationships, dataflow/taint, dangerous API calls | Sending requests, collecting responses; passive or active probing within authorized scope |
| Primary evidence | File/line location, rule, data path from input to sensitive operation | URL, method, request/response, headers, HTTP status, reproducible behavioral differences |
| Strengths | Pinpoints where to fix in code; spots risky paths before deployment | Verifies behavior across running components, including server, middleware, proxy, deployment config |
| Typical limitations | Alerts may be unexploitable due to runtime conditions; hard to see real production config and behavior | Does not directly know the buggy code line; only sees paths reachable under given environment and permissions |
| Representative tools | Semgrep, CodeQL | OWASP ZAP |
| Example output | "Data from `req.query.id` is concatenated into SQL query at `users.js:18`" | "Endpoint `/api/users` responded abnormally after an authorized test request" |

**Do not equate "detection" with "confirmed exploitation."** SAST results usually point to a *potentially* dangerous path. DAST results show an *observed* behavior, yet the strength of proof still depends on test type: missing security headers can be seen directly; an SQL error triggered by malformed input does not by itself prove exploitable SQL injection.

## 2. Inputs of Each Technique

### 2.1. SAST: Needs Code and Program Semantics

Suppose a Node.js application receives a parameter over HTTP and queries a database:

```javascript
// Intentionally vulnerable example, for isolated learning and testing only.
app.get("/api/users/:id", async (req, res) => {
  const sql = "SELECT id, name FROM users WHERE id = " + req.params.id;
  const rows = await db.query(sql);
  res.json(rows);
});
```

A SAST analyzer can examine:

1. **Untrusted data source (source):** `req.params.id` supplied by the client.
2. **Data propagation path (flow):** the value is concatenated to construct `sql`.
3. **Sensitive usage point (sink):** `db.query(sql)` executes the query.
4. **Safeguards:** presence or absence of parameterization, type checks, or proper handling before the sink.

SAST can generate an alert for "SQL injection risk" before the code is ever deployed. The tool can only find this flow if it supports the corresponding language, framework, library, and rules/dataflow analysis; **not every SAST tool automatically understands every data path**.

SAST inputs typically include:

- **Application and relevant internal code:** source files, modules, data-processing functions, and library call sites.
- **Analysis rules/queries:** patterns to search, definitions of untrusted sources, sinks, and sanitizers.
- **Build context when needed:** certain CodeQL runs or compiled-language analyses require building a code database, sometimes requiring a build step. This does **not mean** starting the web service.
- **Scan scope:** directories, branches, ignored files, rule versions, and configuration.

SAST should not be treated as a tool that checks every risk type in a repository. **SCA** focuses on dependencies and known vulnerabilities; **secret scanning** focuses on exposed keys/tokens. They can run in the same pipeline as SAST, but they are distinct test categories.

### 2.2. DAST: Needs an Interactive Target

DAST views the application externally via its running interface. For web/API, typical inputs are:

- **Target address:** e.g., `https://staging.example.test` or an internal test-environment URL.
- **Authorized scope:** hostnames, paths, endpoints, HTTP methods, rate limits, and parts strictly excluded from scanning.
- **Reachability to features:** starting paths, API schema/OpenAPI, navigation, or prepared request collections.
- **Authentication and data:** test accounts per role, valid login sessions, synthetic data safe to create/delete.
- **Environment state:** build version, server/proxy config, test database, feature flags, and scan timestamp.

For example, OWASP ZAP can observe HTTPS responses to spot a missing security header without knowing whether the app is written in Java, Go, or JavaScript. Conversely, if ZAP only visits the login page, it lacks **sufficient data** to conclude that APIs behind login are safe.

DAST typically has two activity levels:

- **Passive scanning:** inspects observed requests/responses, such as headers or cookie attributes; does not intentionally inject attack inputs into the app.
- **Active scanning:** sends targeted test inputs to in-scope endpoints; can generate load, mutate data, or trigger business flows.

Therefore, use authorized test applications and restorable data; run active scans only within agreed scope, accounts, and rate limits.

### 2.3. When Inputs Change, Results Change Too

| Situation | Impact on SAST | Impact on DAST |
|---|---|---|
| Code has rarely executed branches | Still has a chance to detect patterns and data flows in the branch | May miss if crawler/tests never reach that branch |
| Application not yet deployed | Can analyze code | No target available to scan |
| Reverse proxy misconfigures headers | Visible only if relevant config is in scope and rules support it | Can directly observe final headers received by client |
| Endpoint requires admin role | Can view handler code if covered | Cannot observe behavior without a properly privileged login session |
| A rule misses a custom ORM library | May miss or misreport | Can still detect runtime symptoms if endpoint and tests fit |
| Staging differs from production | Analyzes code present in repo; hard to reflect all deployment differences | Only proves behavior of the **scanned environment**, does not automatically represent production |

## 3. Execution Timing in the Development Lifecycle

SAST fits the early feedback loop while developers are still editing code. DAST requires a runnable application, so it typically appears after building and deploying to a test environment.

```mermaid
flowchart LR
    A["Coding / Pull request"] --> B["SAST: Semgrep, CodeQL"]
    B --> C["Build and deploy preview/staging"]
    C --> D["Passive / baseline DAST"]
    D --> E["Controlled active DAST"]
    E --> F["Evaluate findings and release"]
    F --> G["Periodic DAST on authorized environments"]
```

This is a **common** timing diagram, not a mandatory order for every project. For example, a preview build can run DAST right inside a pull request; CodeQL can also run scheduled analyses on the main branch.

| Trigger point | Recommended SAST | Recommended DAST | Rationale |
|---|---|---|---|
| In IDE / pre-commit | Fast rules on edited files | Usually not needed yet | Immediate feedback right at code location |
| Create/update pull request | Scan changes and related flows; deliver alerts to author | Smoke/baseline if a live preview exists | Reduces discovery cost before merge |
| Merge to main branch | Full-scope scan, deep queries where appropriate | Baseline on staging post-deploy | Checks both integrated code and runtime responses |
| Before release | Evaluate open new findings | Scoped active scan on test-ready environment | Verifies execution flows and release configuration |
| Scheduled / post-config change | Rescan when rules, libraries, or code change | Periodic scans on authorized targets, especially after proxy/auth changes | Catches risks arising outside application code changes |

Do not force a lengthy, potentially data-mutating active DAST scan on every commit if the environment cannot sustain the load. Conversely, running SAST only post-release forfeits early-detection benefits. Choose schedules based on application size, test-environment provisioning capability, and scan risk level.

## 4. How Does SAST "Evidence" Differ from DAST?

### 4.1. SAST Evidence: Paths in Code

A valuable SAST finding should help the fixer answer:

- Which rule/query flagged it? Which risk category or CWE does it belong to?
- Exact location: which file, line, function, and code branch?
- Where does untrusted data travel from to reach the sink, and along what path?
- Is there appropriate validation, encoding, parameterization, or access control already?
- What conditions make this path actually reachable at runtime?

Example interpreted record (illustrative, **not raw output of a specific tool**):

```text
Type: SQL injection risk
Location: src/routes/users.js:3
Source: req.params.id (input from URL)
Flow: req.params.id -> string concatenation -> variable sql
Sink: db.query(sql)
Assessment: Query is constructed from client input without parameterization.
Verification status: Runtime behavior not yet verified.
```

The big advantage is a trace pointing directly to the code needing inspection. The limitation is that **a code path alone is insufficient to prove exploitability in the deployed environment**: for instance, there may be a control at another layer, the path may be unreachable, or the analyzer may misunderstand a custom sanitizer.

### 4.2. DAST Evidence: Transactions and Runtime Behavior

A valuable DAST finding should record enough context for reproduction:

- Environment/build version, URL, endpoint, HTTP method, login role used.
- Preconditions before sending the request and controlled test steps.
- Relevant request and response: status, headers, necessary body excerpts, behavioral changes.
- Why the observation indicates risk; repeatability on retest.
- Confidence level and limitations: merely a symptom, or direct verification?

For example, an application returns an HTTPS response missing the `Strict-Transport-Security` header. ZAP can record the request, response, and absent header. This is **direct evidence of the HTTP configuration the client receives at the test point**. However, evaluate intended HSTS policy, hostname type, and proxy layers before assigning priority.

Another example: when sending malformed input to an API, the server returns HTTP 500 with an SQL error. This is a **symptom warranting investigation**; HTTP 500 or syntax errors alone are **insufficient** to conclude confirmed SQL injection. To elevate the conclusion, perform safe, authorized, reproducible verification suited to the environment.

DAST results usually align closer with client experience, yet are harder to attribute directly to a line of code. To find the root cause, remediation teams often correlate access logs, traces, source code, and SAST results.

### 4.3. Reading Evidence Levels with Discipline

| Verification question | Reading SAST results | Reading DAST results |
|---|---|---|
| "What am I seeing?" | Code pattern or potentially buggy flow | Actual request/response or abnormal behavior |
| "Is there a specific fix point?" | Usually has file/line/source/sink | Usually needs further tracing to handler, middleware, proxy |
| "Is exploitability confirmed?" | Usually **no** from the alert alone | **Depends on test**; passive symptom differs from successful verification |
| "How can it be reproduced?" | Checkout same code/rule, trace flow and conditions | Use same build, data, session/permissions, request, and authorized scope |
| "What evidence is missing?" | Reachability, sanitizer, runtime conditions | Code path, uncrawled endpoint scope, permission and environment context |

**Severity**, **confidence**, and **verification status** are three separate things. A rule marked high risk can still be a false positive; a high-confidence alert does not automatically carry high business impact.

## 5. Choosing SAST, DAST, or Both by Risk Type

| Risk to find | Priority | Practical explanation |
|---|---|---|
| Concatenating input into SQL, command, or template | **SAST early**, add DAST | SAST shows source–sink; DAST can verify symptoms at reachable endpoints |
| Reflected/stored XSS | **Combined** | SAST locates unhandled output flows; DAST checks rendering and real browser behavior |
| Missing headers, cookie flags, TLS/redirect config at proxy | **DAST** | Observing final HTTP output is usually clearer than inferring from code |
| Missing access control in an API (IDOR/BOLA) | **DAST with at least two roles**, plus code review/SAST | Must compare behavior across identities and objects; anonymous crawlers usually fall short |
| Sensitive data logged on a code branch | **SAST** and controlled log checks | SAST sees log calls; final behavior also depends on runtime config |
| Hardcoded secret keys | **Secret scanning** is the dedicated technique | Should not be treated as a default strength of DAST or a generic SAST rule |
| Known vulnerabilities in dependencies | **SCA** is the dedicated technique | Checks versions/dependencies; SAST/DAST can assist in assessing exposure |
| Multi-step business logic flaws | Designed business-logic testing, coordinating DAST/manual | Cannot expect scanners to infer every business rule automatically |

A finding absent from SAST or DAST **does not prove the application is secure**. Results are always bounded by the scope of files, rules, endpoints, roles, data, and environment fed to the tools.

## 6. End-to-End Example: From Alert to Fix

Consider the SQL route in Section 2:

**Step 1 – Early SAST detection.** A Semgrep rule or CodeQL query with relevant data-flow support flags string concatenation with `req.params.id` before `db.query`. The reviewer checks whether the path is blocked by data types, validation, or a safe query API. If confirmed that input goes straight into SQL, create a ticket with file/line and fix proposal.

**Step 2 – DAST testing on staging.** After deploying a test build with mock data, ZAP or an authorized tester sends a limited set of requests to `/api/users/:id`, observing errors and response differences. Additional checks may be needed before confirming SQL injection; do not rely solely on a server error code. Record sanitized requests/responses, build version, and test conditions.

**Step 3 – Fix at the root cause.** Use parameterized queries per driver API while validating types and handling errors sensibly. Example for a driver supporting the `?` placeholder:

```javascript
app.get("/api/users/:id", async (req, res) => {
  const id = Number(req.params.id);
  if (!Number.isSafeInteger(id) || id <= 0) {
    return res.status(400).json({ error: "Invalid user ID" });
  }

  const rows = await db.query(
    "SELECT id, name FROM users WHERE id = ?",
    [id]
  );
  res.json(rows);
});
```

The fix illustrates passing **data** separately from the **SQL statement**; exact syntax and return types depend on the DB library. Input validation is an additional control layer, not a replacement for parameterization.

**Step 4 – Two-way verification.** Re-run the SAST rule to confirm the dangerous source–sink flow is gone, then re-run DAST requests/regression tests against the new deployment to ensure the endpoint handles input properly and no longer exhibits errors. Conclusions apply only to the code, configuration, and environment actually tested.

Counter-example: if ZAP detects a missing security header due to ingress configuration, the team may need to fix the reverse proxy or deployment config. Searching JavaScript lines in the route alone will not resolve the root cause.

## 7. Reading and Handling False Positives

### When SAST Flags Falsely

- Verify whether the **source** is truly user-controlled.
- Trace the entire **flow** to determine whether data passes through a sanitizer or safe API the tool failed to understand.
- Check **reachability**: is the code called from a usable flow? Do permission checks or conditions alter the assessment?
- If false positive, document the specific reason, evidence, and exception/rule scope; do not disable an entire rule group over one case.
- If true positive, implement a fix and re-verify with SAST and relevant tests.

### When DAST Reports an Unconfirmed Issue

- Repeat the request under the **exact environment, build, role, and data state**; check if the session expired or redirected.
- Distinguish real application responses from network errors, WAF, proxy, rate limits, or generic error pages.
- Assess whether evidence suffices to infer a vulnerability or is merely a symptom: HTTP 500, timing differences, or missing headers do not always carry the same security meaning.
- If the scanner failed to get past login or missed APIs, improve **coverage** (OpenAPI, authenticated context, navigation flows) instead of concluding there are no bugs.
- Keep requests/responses with **tokens, cookies, personal data, and secrets redacted** before attaching to tickets or CI artifacts.

For both tools, record at least: **finding → evidence assessment → status (true/false/insufficient data) → owner → resolution → rescan result**. Any alert closed as accepted risk requires a rationale and review expiration date.

## 8. Integrating Checks into CI/CD

The goal is to bring SAST close to code changes and DAST close to the behavior of a testable deployment.

### Phase A: Checking Code in Pull Requests

Example running Semgrep from a repository directory with CLI installed:

```bash
mkdir -p reports
semgrep scan --config auto --json --output reports/semgrep.json .
```

The command illustrates static scanning and saving a JSON report. `--config auto` uses Semgrep's automatic rule selection; configure network/rules and define an exit code policy suited to your runner. **Do not fail builds on every finding by default** before the team agrees on a baseline, severity levels, and exception handling.

CodeQL can be used in the corresponding CI platform workflow: initialize language analysis, prepare/build if required, run queries, then export results (often SARIF). CodeQL is especially useful for viewing interprocedural data flows or deep queries; analysis cost and build requirements may exceed those of a quick ruleset.

### Phase B: Scanning the Application After Staging Deploy

Example Linux runner with Docker, where the app sits on Docker network `app-test` under the name `app` and the `reports` directory already exists:

```bash
docker run --rm --network app-test \
  -v "$PWD/reports:/zap/wrk/:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py -t http://app:3000 -J zap-baseline.json
```

This is a **ZAP Baseline Scan** example, primarily using a short spider and passive checks. Replace the URL/network with the exact address reachable by the runner, specify crawl scope, set a max duration, and configure exit-code handling per project policy. The `reports/zap-baseline.json` artifact helps the team inspect evidence after the job. Baseline **is not equivalent to a full active scan** and does not guarantee testing all authenticated APIs.

For auth-required flows, load test contexts/sessions and API definitions as supported by the tool; use mock accounts for each role. Active scans should run on staging or dedicated environments with scope limits, rate limits, and state recovery capability. Never put credentials or sensitive-data requests into public logs.

### Phase C: Triage and Quality Gate

A viable workflow:

1. **PR:** run SAST; show results next to changed code, prioritizing high-confidence new alerts.
2. **Deploy preview/staging:** confirm health check, seed mock data, run scoped DAST baseline.
3. **Scheduled / pre-release:** run active DAST in an authorized environment, supplemented by authenticated API scenarios and authorization tests.
4. **Triage:** deduplicate findings, verify evidence, assign severity/confidence and owner; record justified exceptions.
5. **Gate:** block per agreed policy (e.g., confirmed critical new findings without risk acceptance), track remaining findings via tickets and SLAs.
6. **Post-fix:** re-run properly scoped scans/tests and verify results before closing tickets.

**Do not use "0 alerts" alone as the quality standard.** A green job could mean it only scanned the login page, lacked rules, or lacked permissions to reach critical endpoints. Also track code coverage, endpoints, tested roles, tool stability, and verified findings.

## 9. Self-Assessment Practice

**Scenario A.** A developer pushes a pull request taking `userId` from a request and concatenating it into SQL. No deployment exists yet. Choose **SAST first** to identify the source–sink location; after fixing and deploying a test build, use DAST/regression tests to observe API behavior. SAST evidence should include file/line/flow; DAST evidence needs request/response and app version.

**Scenario B.** A staging HTTPS site lacks the `Strict-Transport-Security` header due to a misconfigured reverse proxy. Choose **DAST** because the final HTTP response is direct evidence. To find where to fix, inspect ingress/proxy configuration; results apply only to the scanned hostname and environment.

**Scenario C.** Two users can access `/api/orders/{id}`; need to verify whether User A can view User B's order. Design **dynamic tests with two distinct user sessions**, mock data, and valid permissions. Code review/SAST can help locate authorization checks, yet anonymous scanning alone will not suffice to prove object-level risk (BOLA/IDOR).

**Self-check:** If a SAST rule warns "SQL injection" and a ZAP baseline scan reports nothing, is there a contradiction? **No.** Baseline mainly uses passive checks; the app might not have deployed that code yet, the URL was not crawled, or no suitable test ran. Examine each tool's scope and evidence quality before concluding.

## 10. Checklist Upon Receiving a Scan Result

- [ ] Confirm **actual inputs**: commit/rules for SAST; URL, build, auth, data, and scope for DAST.
- [ ] Confirm **execution timing**: pre-build, post-deploy, pre-release, or scheduled scan.
- [ ] Read **evidence type**: file/line/flow or HTTP request/response/behavior.
- [ ] Distinguish **signals**, **substantiated findings**, and **verified vulnerabilities**.
- [ ] Reproduce within authorized scope, protect sensitive data, and record triage conclusions.
- [ ] Fix at the proper root layer (application code, auth/authz, config, or infrastructure).
- [ ] Re-run appropriate checks and preserve before/after fix evidence.

SAST helps reveal risks right in the code, while DAST checks the code's effect **together with the running environment**. Using both and properly interpreting their evidence helps DevSecOps teams avoid two mistakes: ignoring substantiated alerts because "no runtime bug was seen," or treating every automated alert as an exploitable vulnerability.
