# Terminology and Learning Sequence for Implementing SAST/DAST from Basics to Operations

## 1. Objectives and Big Picture

In DevSecOps, **SAST (Static Application Security Testing)** analyzes source code or intermediate program representations to locate patterns likely to cause vulnerabilities; **DAST (Dynamic Application Security Testing)** interacts with the running application via accessible interfaces, typically HTTP/API, to observe security issues manifesting at runtime. Both techniques offer different perspectives and complement each other throughout the software development lifecycle.

After this lesson, learners can:

1. Accurately explain common terms in a SAST/DAST report, especially severity, confidence, evidence, and false positives.
2. Recognize when to use SAST, DAST, or both for each risk category.
3. Run a basic testing cycle with **Semgrep**, **CodeQL**, and **OWASP ZAP**, then read and verify results.
4. Sequence adoption from local experimentation to controlled CI/CD checks and periodic operations.
5. Define verifiable criteria for alert handling, bug fixing, exceptions, and release blocking.

Crucial starting point: **tool outputs are signals requiring investigation**. An alert does not automatically prove the application is exploitable; a clean scan also does not prove the application has zero vulnerabilities.

## 2. Core Vocabulary

### 2.1. Two Primary Techniques and Related Practices

| Term | Meaning and usage |
| --- | --- |
| **SAST** | Analyzes code, data flow, or syntax without sending attack requests to a live app. Useful for pull request reviews, spotting unsafe API usage, and tracing data paths. |
| **DAST** | Sends requests and analyzes responses/behavior of a running app. Useful for HTTP configs, authentication, sessions, exploitable inputs, and post-deployment risks. |
| **SCA (Software Composition Analysis)** | Checks libraries/dependencies and associated risks, such as versions with CVEs. A distinct check layer, not synonymous with SAST. |
| **Secret scanning** | Detects API keys, passwords, or tokens accidentally committed into code/repositories. Integrates into check workflows but serves a different target than SAST/DAST. |
| **IAST** | Analyzes security from inside execution via sensors/instrumentation; combines aspects of dynamic and internal application data. |
| **Threat modeling** | Analyzes assets, actors, trust boundaries, data flows, and attack scenarios to decide what to test first. |
| **Attack surface** | Set of interfaces that can be interacted with or abused: endpoints, ports, forms, APIs, upload features, admin tasks… |
| **Test scope** | Applications, domains, APIs, accounts, environments, and test types authorized for testing. Especially critical for DAST. |

**Practical comparison**

| Criterion | SAST | DAST |
| --- | --- | --- |
| Target | Source code, syntax/data-flow models | Running application, endpoints, HTTP/API |
| Optimal timing | While coding, PR review, CI build | After deploying to test/staging environment |
| Needs app running? | Usually no; some languages/analyses require a build step or code database | Yes |
| Typical findings | String concatenation into SQL, dangerous function usage, missing permission check on a code path | Missing security headers, poorly configured cookies, information-leaking responses, abnormal endpoint behavior |
| Typical evidence | File, line of code, rule/query, path from source to dangerous point | URL, method, parameter, requests/responses with sensitive data sanitized |
| Key limitations | May lack full runtime context, configuration, or real execution paths | May miss unvisited branches, authenticated logic, code not exposed via interface |
| Scanning risks | Consumes time/CPU, produces many alerts | Can generate load, mutate data, or trigger business behavior depending on scan mode |

Example: SAST can detect an SQL statement concatenated from user input in source code. DAST only catches related behavior if the corresponding endpoint is active, the scanner reaches the right state, and suitable checks run. Conversely, DAST can spot an HTTP response missing security headers in deployment config that inspecting source code alone misses.

### 2.2. How to Read a Finding

| Term | Exact understanding needed |
| --- | --- |
| **Rule / query** | Check rule: code pattern, data-flow constraint, or condition on request/response. Each rule has its own scope and limits. |
| **Finding / alert** | A tool result tied to a specific location and condition; not automatically a confirmed vulnerability. |
| **Evidence** | Trace supporting the conclusion: code snippet, data flow, request/response, test logs, redacted screenshots. |
| **Source / sink** | In taint analysis, source is where untrusted data enters the system; sink is a sensitive operation that can be affected, such as an SQL query or OS command. |
| **Sanitizer / validation** | Step checking, encoding, or transforming data to suit the usage context. Not every sanitization fits every sink. |
| **Reachability** | Whether a code path or feature can actually be invoked in the evaluated operational context. |
| **Severity** | Seriousness assigned by the tool or review team; must also factor in impact, assets, exploitability, and affected scope. |
| **Confidence** | Certainty of the analysis result. High confidence does not equate to high business impact. |
| **True positive (TP)** | A finding verified to be a real issue in the evaluated context. |
| **False positive (FP)** | Tool flagged an issue, yet upon verification the flagged condition does not constitute the described security problem. |
| **False negative (FN)** | A real vulnerability exists, yet the check failed to detect it. Zero alerts can still hide FNs. |
| **CWE / CVE / CVSS** | CWE classifies weakness types; CVE identifies a published vulnerability; CVSS scores severity. A finding in custom-written code does not necessarily have a CVE. |
| **SARIF** | Standard data format for static analysis results, commonly used to aggregate and display alerts in development platforms. |
| **Baseline** | Known result set or initial state used to compare new scans, helping separate legacy security debt from new issues. |
| **Suppression / exception** | Decision to temporarily ignore an alert with rationale, owner, and review deadline; does not equate to fixing a vulnerability. |
| **Quality / security gate** | Automated condition permitting or blocking a pipeline step based on results and agreed policies. |

**Do not equate severity with priority.** A high-severity alert whose endpoint exists only in an isolated test utility may be handled differently from a medium-severity alert on an Internet-facing payment service. When prioritizing, weigh exploit evidence, exposure, affected assets, and existing mitigations.

## 3. Learning Sequence and Adoption Sequence

The learning goal is not running as many tools as possible upfront, but progressing from **understanding results**, **verifying**, **fixing bugs**, and only then **automatically blocking new bugs**.

~~~mermaid
flowchart TD
    A["0. Understand application, risks, and scope"] --> B["1. Basic SAST with Semgrep"]
    B --> C["2. Deep analysis with CodeQL"]
    C --> D["3. DAST on staging with ZAP"]
    D --> E["4. Verify, fix, and rescan"]
    E --> F["5. Integrate into CI/CD by risk"]
    F --> G["6. Operate, measure, and improve"]
    G -->|Feedback to tune rules and scope| B
~~~

| Stage | Required knowledge | Minimum exercise | Exit deliverable to advance |
| --- | --- | --- | --- |
| **0 — Foundations** | HTTP, APIs, auth/session, trust boundaries, OWASP Top 10, basic CWEs | Draw data flows and list endpoints/accounts authorized for testing | List of assets, scope, assumptions, and test environment |
| **1 — Intro SAST** | Rules, pattern matching, code locations, severity/confidence | Run Semgrep on a small repository and open each finding | Report with manual verification conclusions for at least a few alerts |
| **2 — Data-flow SAST** | Source, sink, sanitizer, call paths, query suites | Run CodeQL or read CodeQL results for a supported project | Explain why data reaches a dangerous sink |
| **3 — Basic DAST** | HTTP proxy, spider/crawl, passive/active scanning, sessions | Run ZAP baseline against authorized staging/lab | Confirm traversed endpoints, reports, and observed impacts |
| **4 — Triage and remediation** | TP/FP/FN, priority, fixes, regression tests | Verify a finding, fix it, and rescan | Before/after evidence and rationale for closing or accepting risk |
| **5 — Automation** | CI jobs, artifacts, SARIF, secrets, gates, staging deployment | Add SAST to PRs and DAST after staging deploy | Stable pipeline specifying who acts when a job fails |
| **6 — Operations** | Baseline, time-bound exceptions, ownership, internal SLAs, metrics | Monitor new alerts and periodically review exceptions | Simple dashboard, scan schedule, and clear response workflow |

Semgrep and ZAP can be rolled out in parallel if the team already has strong HTTP fundamentals; the sequence above prioritizes understanding and handling alerts before expanding tool count.

## 4. Stage 0: Preparing the Test Target

Before scanning, answer these questions in a brief document: which repositories are in scope? What languages/frameworks does the app use? Which endpoints are public, and which require login? Is there an isolated staging or lab environment? Which accounts are dedicated to testing? Who receives reports, and who holds authority over exceptions?

Pick a small test application whose source code you control. For DAST, use **staging or a lab with explicit testing authorization**, synthetic data, restore capability, and rate limits. Never run active scans on production by default: payloads can alter state, write data, spike load, or trigger unwanted behavior. Even a baseline scan's crawler sends requests and can hit side-effecting endpoints if the app's design violates HTTP semantics.

A sufficiently clear sample scope covers: staging URL, permitted path/API ranges, dedicated test accounts, scan window, permitted test types, rate limits, and incident contact. This scope is a mandatory input to DAST, not an optional configuration detail.

## 5. Stage 1: Learning SAST with Semgrep

**Semgrep** uses rules to find security-relevant code patterns or data flows. Start with prebuilt rule configurations to practice reading reports, then narrow rules to your actual language, framework, and risk types.

Assuming Semgrep CLI is installed and the repository is the working directory:

~~~bash
semgrep --version
semgrep scan --config auto .
semgrep scan --config auto --json --output semgrep.json .
~~~

Depending on configuration, the **auto** option may fetch rules from the registry and require network access. Results depend on rulesets, tool version, and scanned code; never treat finding counts as a direct measure of security. In CI operations, pin tested Semgrep and ruleset versions so results remain reproducible.

When opening an alert, read in order: **rule → file/line → code snippet → data path → exploit conditions → fix recommendation**. Clearly mark which parts are tool observations and which are conclusions from your verification.

The Node.js snippet below carries an SQL injection risk if query string data is concatenated directly into SQL:

~~~javascript
app.get("/items", async (req, res) => {
  const name = req.query.name;
  const result = await pool.query(
    "SELECT id, name FROM items WHERE name = '" + name + "'"
  );
  res.json(result.rows);
});
~~~

An appropriate rule can flag the string concatenation inside the query. The fix should use a **parameterized query**, for instance with PostgreSQL:

~~~javascript
app.get("/items", async (req, res) => {
  const name = req.query.name;
  const result = await pool.query(
    "SELECT id, name FROM items WHERE name = $1",
    [name]
  );
  res.json(result.rows);
});
~~~

Parameterization addresses the core root cause so data cannot become SQL syntax. Stripping a few characters via regular expressions is rarely a reliable substitute.

**Verification exercise:** find an input-related finding, identify the source and sink, verify the patched code, add regression tests for special inputs, and re-run the rule. If zero findings appear, do not assume the system is safe; check whether rules and target files were actually covered.

## 6. Stage 2: Understanding Deep Analysis with CodeQL

**CodeQL** represents code as a queryable database. Queries can inspect relationships among function calls, types, and flows from source to sink. It is valuable when an issue cannot be expressed purely as a simple string pattern.

Example for a JavaScript/TypeScript project with CodeQL CLI and appropriate query packs installed:

~~~bash
codeql database create codeql-db --language=javascript-typescript --source-root=.
codeql database analyze codeql-db codeql/javascript-queries --format=sarif-latest --output=codeql.sarif
~~~

Other languages have distinct extraction or build requirements; the illustrative commands above are not a copy-paste config for every project. Consult CLI versions, query packs, and build modes suited to your stack.

When reading a security query trace, focus on answering:

1. Where does untrusted data enter? (e.g., HTTP parameter or file upload)
2. Which functions, variables, or modules does it pass through?
3. Are there context-appropriate validations, permission checks, escaping, or parameterization before reaching the sink?
4. Can this path actually execute in the live application?
5. Where should the fix sit to prevent the **root cause** rather than merely making an alert vanish?

Semgrep is often a convenient starting point for clear rules and quick feedback; CodeQL shines when deeper code-relationship analysis is needed. Both still require contextual inspection and correlation against tests/runtime.

## 7. Stage 3: Learning DAST with OWASP ZAP

**OWASP ZAP (Zed Attack Proxy)** can inspect HTTP traffic, discover paths, and run security checks. Distinguish:

- **Passive scan:** analyzes observed requests/responses without actively injecting attack payloads into them.
- **Spider/crawl:** sends requests to discover pages and endpoints. Though not an active attack, it still generates traffic and can affect the app.
- **Active scan:** sends payloads/request mutations to probe for vulnerabilities; use only when authorized and within controlled scope.

With a lab application running on port 3000 on a **Linux machine using Docker host networking**, you can try a baseline scan:

~~~bash
docker run --rm --network host ghcr.io/zaproxy/zaproxy:stable zap-baseline.py -t http://127.0.0.1:3000
~~~

Docker Desktop or other runners have their own host-networking rules; adjust connection methods and URLs to match the application's network. ZAP baseline typically pairs the spider with the passive scanner, offering a safer start than active scanning while still requiring authorized scope.

For websites with login, unauthenticated scans usually cover only public pages. Set up contexts, authentication mechanisms, and test users per ZAP guidance; without that step, reports must explicitly state **post-login flows were not covered**. OpenAPI-based APIs may need API definitions imported to boost endpoint discovery; requests requiring business state still need dedicated checking.

When reading ZAP alerts, check URL, method, parameter, risk level, confidence, and evidence. For instance, a missing header alert on a public page can be verified by inspecting response headers and checking the matching security policy. For SQL injection, a baseline scan is insufficient to conclude exploitability; run appropriate checks in an authorized lab/staging environment and check backend logs or behavior.

**Verification exercise:** record the list of routes ZAP actually reached, separate verified alerts from alerts needing investigation, and explicitly document login state and scan mode. Never write "scanned the entire application" without measuring endpoint/business-flow coverage.

## 8. Stage 4: Triage, False Positives, and Remediation

An alert handling workflow should share the same structure regardless of tool:

1. **Normalize:** record tool, version, rule/query ID, timestamp, commit or deployment version, location/URL, severity, confidence, and evidence.
2. **Verify scope:** is the file part of live code? Is the endpoint reachable? Which roles can call it? Do runtime configs or protections change the conclusion?
3. **Verify root cause:** trace input to sink (SAST) or reproduce behavior on staging (DAST), using test data and test accounts.
4. **Classify:** confirmed TP, FP, duplicate, insufficient data, or real risk temporarily accepted per process.
5. **Remediate:** fix the root cause; add appropriate unit/integration/security regression tests.
6. **Rescan and close:** preserve new result evidence, fix commit, verifier, and closure rationale.

For example, an SQL injection alert can be a **false positive** if the actual query always uses context-appropriate parameterization and the flagged string never becomes executed SQL. However, never treat an alert as FP simply because "a quick test saw no error." Technical reasoning tied to code lines, data path, and runtime conditions is required.

Minimum tracking template for an alert:

| Field | Example |
| --- | --- |
| ID | SEC-2026-014 |
| Source | Semgrep / rule ID / commit |
| Location | File, line of code, or endpoint |
| Conclusion | TP: query string data flows directly into SQL |
| Priority | High because endpoint is public and handles critical data |
| Owner | Service owner |
| Action | Use prepared statement and add integration tests |
| Closure evidence | Fix PR, test results, rescan output |

A valid exception/suppression should include **specific rationale, evidence link, approver, exact scope, and expiration date**. Avoid disabling an entire ruleset just to turn the pipeline green again. If risk must be accepted, treat it as a documented, reviewable decision rather than a false positive.

## 9. Stage 5: Integrating Checks Into CI/CD

An integration roadmap gives teams early feedback while keeping alerts manageable:

~~~mermaid
flowchart LR
    A["Commit / Pull Request"] --> B["SAST: Semgrep, CodeQL"]
    B --> C["Triage new alerts"]
    C --> D["Build and test"]
    D --> E["Deploy staging"]
    E --> F["DAST: ZAP baseline"]
    F --> G{"Actionable results?"}
    G -->|Yes| H["Fix, verify, and rescan"]
    H --> A
    G -->|No| I["Evaluate release gate"]
~~~

**Where to place checks:**

| Pipeline point | Check | Starter policy |
| --- | --- | --- |
| Pre-commit or in IDE | Fast, focused SAST rules | Early feedback for the author |
| Pull request | Semgrep and/or CodeQL with stack-appropriate rules | Prioritize **new alerts** with sufficient confidence; store reports |
| Post-build/staging deploy | ZAP baseline; API or authenticated flow scans once configured | Collect evidence, check coverage; never scan production by default |
| Approved staging scan schedule | Deeper DAST, including active scan if authorized | Rate limits, test data, and clear remediation contact |
| Pre-release | Reconcile open risks, exceptions, and scan results | Gate per organizational risk policy with accountable owner |

Example **minimal GitHub Actions workflow for Semgrep on pull requests**, illustrating executable check steps:

~~~yaml
name: security-sast
on:
  pull_request:
jobs:
  semgrep:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: '3.12'
      - name: Install Semgrep
        run: python -m pip install semgrep
      - name: Scan high-severity matches
        run: semgrep scan --config auto --error --severity ERROR .
~~~

The **--error** flag makes the job return a failure exit code when findings match the scan condition; **--severity ERROR** filters severity per Semgrep's rule classification. This is an illustrative gate, not a replacement for a baseline/triage process. In production adoption, **pin versions** of actions, tools, and tested rulesets, define new-alert policies, handle backlog findings, and retain artifacts per team policy. Never turn on fail-on-all-findings immediately on a repository carrying large untriaged security debt.

With **CodeQL**, add database creation/analyze jobs or use the Git platform's native CodeQL integration to export/display SARIF and track findings per commit. With **ZAP**, add a job after staging deployment succeeds; pass URL, context, and test accounts via safe configuration/secrets, run baseline first, export reports, and expand to active scanning only after confirming scope. Never put credentials, cookies, tokens, or real user data into scan logs and artifacts.

Incremental gate policies should progress through three tiers: **observe** (run, store results), **warn with owner** (triage new alerts within SLAs), then **selective block** (only defined cases by risk, confidence, and absence of valid exceptions). If the tool hits network errors, setup failures, or cannot reach staging, classify that as a **scan failure**; never record it as "zero vulnerabilities."

## 10. Stage 6: Operating Once the Pipeline Runs

Operating SAST/DAST is a continuous feedback loop:

- **Ownership:** every repository/service has an alert recipient and an exception policy owner.
- **Cadence:** SAST runs on code changes; DAST runs after significant staging changes and on a schedule matching system exposure.
- **Coverage:** track languages/repositories covered by SAST, feature paths/authenticated sessions actually traversed by DAST, and unscannable areas.
- **Triage:** measure verified alert rate, false positives, triage time, and overdue findings per internal policy.
- **Remediation:** track time from confirmation to fix/retest, recurring bugs, and remaining accepted security debt.
- **Rule tuning:** reduce noise using framework-matched rules, excluding auto-generated files, tight time-bound suppressions, and testing rules before rollout.
- **Scan safety:** limit log retention, redact sensitive data, control schedules and frequency, and ensure ability to abort scans impacting environments.

Do not take **dropping alert counts** as the sole success metric: counts can drop because bugs were fixed, or because scanners missed endpoints, rules were overly narrowed, or jobs stopped running. Read alert counts alongside coverage, verification quality, and remediation outcomes.

## 11. Combined Practice Exercise: One Path from Code to Application

Use an authorized test application containing at least one endpoint accepting user input:

1. **Define scope.** Record repository, commit, staging/lab URL, target endpoint, and test accounts; ensure data can be reset.
2. **SAST.** Run Semgrep; if supported by your stack, use CodeQL to deeply analyze a path from input to sink. Record exact rule, file/line, and risk hypothesis.
3. **DAST.** Run ZAP baseline against lab/staging; check whether the endpoint was discovered and save sanitized HTTP evidence. If verifying behavior requires active scanning, run it strictly within authorized scope.
4. **Triage.** Compare source-code findings against runtime behavior. Distinguish what is verified, what remains a hypothesis, and which areas lack coverage.
5. **Fix and regression.** Replace unsafe operations with appropriate APIs, add tests, re-run SAST, and re-verify behavior on staging.
6. **Integrate into pipeline.** Enable PR scans, post-deploy reports, and ownership rules; intentionally introduce a finding in a lab branch to observe the gate working.

**Completion criteria:** the learner can present at least one complete finding covering detection source, conditions for risk to occur, verification evidence, resolution, and rescan output. The report must also explicitly state uninspected scope rather than assuming the tool guaranteed full-application security.

## 12. Misconceptions to Avoid and Self-Check Questions

| Misconception | Accurate understanding |
| --- | --- |
| "SAST ran with zero alerts, so the code is safe." | Rules may be missing, language unsupported, analysis path incomplete, or logic flaws present. |
| "DAST finished scanning, so every API was checked." | Scanners only inspect reached routes and states under provided access permissions. |
| "High severity means it must be fixed before everything else." | Priority also depends on verification, exposure, business impact, and mitigations. |
| "A false positive is an alert not yet reproduced." | FP requires evidence explaining why the tool-cited condition does not create a vulnerability in that context. |
| "ZAP baseline scan cannot affect a system." | The spider still sends HTTP requests; active scans carry higher risk and need separate controls. |
| "Stricter gates are always better." | Gates work only when rules, baselines, exception handling, and owners are sufficiently clear. |

Answer these four questions yourself before moving on to advanced lessons:

1. Why might an input → SQL path flagged by SAST not appear in a DAST report?
2. When ZAP sees only the login page, what is missing to evaluate APIs meant for authenticated users?
3. What evidence suffices to close a finding as a false positive, and when must risk acceptance be used instead?
4. If CI reports the scan succeeded yet could not test staging due to a network error, what status is accurate and who needs to act?

**Memory path:** understand scope → use Semgrep to read code alerts → use CodeQL to understand data flows → use ZAP to observe the running app → verify and fix → integrate CI/CD → measure coverage and operate. Each tool contributes one piece of evidence toward the team's security decisions.
