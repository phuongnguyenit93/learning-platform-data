# What Are SAST and DAST, and What Problems Do They Solve in Software Development?

## 1. Why Is Security Testing Needed in the Development Lifecycle?

An application can function properly, pass all unit tests, and still contain security vulnerabilities. For example, a user search screen returns accurate results for valid data, yet the way strings are concatenated to build an SQL statement allows input data to alter the query's meaning. Bugs do not necessarily surface in standard functional test cases.

Two different security questions need to be answered:

- **Does the source code contain dangerous implementations?** For example: concatenating untrusted data into an SQL query, using weak cryptographic APIs, skipping TLS certificate verification, or writing sensitive secrets to logs.
- **When the application is actually running, can it be affected in unintended ways?** For example: an endpoint allowing unauthorized resource access, a response leaking sensitive information, missing cookie protection configuration, or input handling causing abnormal behavior.

**SAST (Static Application Security Testing)** addresses the first question by analyzing a representation of the program without needing to run the application. **DAST (Dynamic Application Security Testing)** addresses the second question by interacting with the running application and observing requests and responses. These are two complementary sets of techniques in DevSecOps, not two names for the same check.

In the **DEVSECOPS_SAST_DAST** module, the goal is to understand that difference, choose the right check for each type of risk, read and verify alerts, handle false positives, and integrate checks into CI/CD using tools such as **Semgrep**, **CodeQL**, and **OWASP ZAP**.

### Expected Learning Outcomes

After this lesson, learners can:

1. Explain the inputs, methods, and types of evidence that SAST/DAST produce.
2. Recognize the strengths, blind spots, and execution conditions of each technique.
3. Distinguish between **suspicious findings**, **verified exploitability**, and **impact assessment**.
4. Outline how to combine SAST/DAST in the development and deployment workflow.

## 2. SAST: Inspecting How the Program Is Written

SAST analyzes source code, intermediate code, or program representations to find coding patterns that may introduce insecurity. Typically, this process does not require running the application or sending HTTP requests to a server. Some tools or languages still require a compilation step, database extraction, or dependency resolution to build the analysis model.

### 2.1. What Does SAST Do?

Depending on the tool and rules, SAST can:

- Match **syntax and code patterns**: detect dangerous API calls, insecure configuration settings, or risky string concatenation patterns.
- Analyze **program structure**: Abstract Syntax Trees (AST), control flow, or relationships between function calls.
- Analyze **data flow** (*data flow/taint analysis*): trace data from an untrusted **source** (requests, parameters, uploaded files) to a sensitive **sink** (SQL queries, command execution, HTML rendering), while checking whether appropriate sanitization/controls are present.

Example:

```text
HTTP request parameter email (source)
                |
                v
       request.args["email"]
                |
                v
          f"SELECT ... {email}"
                |
                v
        database.execute(sql) (sink)
```

If an analysis rule recognizes that user data enters an SQL sink through string concatenation without parameterization, the tool may flag an SQL injection risk. **An alert is a hypothesis that requires verification**, because accuracy depends on the rule, data-flow model, and actual context.

### 2.2. What Problems Does SAST Help Solve?

| Problem | Value of SAST |
|---|---|
| Bugs appear as soon as code is written | Can find them early while coding or when creating a pull request. |
| Large codebase, manual review struggles to cover everything | Automatically checks many files against a consistent ruleset. |
| Data passes through multiple functions before reaching a dangerous point | Some data-flow analyzers can show the path between source and sink. |
| Repeated mistakes across multiple modules | Alerts on multiple locations with the same implementation pattern, helping fix by pattern. |
| Wanting to prevent bugs from recurring | Add rules to CI and re-check new changes. |

The standout advantage is **early feedback**, usually with file/line locations for developers to trace the root cause. SAST can also analyze code snippets that have not been executed in a test environment.

### 2.3. Limitations of SAST

SAST does not directly prove that an attack path can be executed from the outside. Results can be wrong or incomplete because:

- The tool does not fully understand the framework, escaping mechanisms, data validated in another function, or configurations that only exist at runtime.
- Code contains a dangerous pattern but is unreachable in the current deployment configuration.
- Rules do not support the language, framework, data-processing variant, or paths across services.
- Bugs lie in environment configuration, actual access controls, proxy systems, or business interactions that isolated source code rarely reflects.

Therefore, **SAST does not find all vulnerabilities, and not every SAST finding is exploitable**.

## 3. DAST: Inspecting the Behavior of a Running Application

DAST tests an application through its accessible interface surface, typically HTTP/HTTPS, APIs, or web browsing flows. The tool sends requests and monitors responses, cookies, headers, redirects, and endpoint behavior to detect signs of insecurity. DAST can be performed without source code, provided a running environment and the necessary access permissions are available.

A DAST testing cycle typically includes:

1. **Scope definition**: URLs, APIs, staging environment, test accounts, allowed roles, and endpoints to exclude.
2. **Surface discovery**: collecting paths via a spider, OpenAPI, UI journeys, URL configuration, or existing requests.
3. **Test traffic generation**: observing normal traffic and, when authorized, sending input variants to test the application's reactions.
4. **Evidence analysis**: comparing requests/responses and login states, recording anomalous indicators or behaviors that violate security policies.
5. **Verification, remediation, and retesting**: determining reproducibility and actual impact, then re-running the test.

### 3.1. Two Common Scanning Modes

**Passive scanning** observes traffic that has already been generated without actively crafting attack payloads for each input point. For example, the scanner may flag a cookie missing protective attributes or a response with inappropriate headers. Discovery/spidering generates HTTP traffic, so "passive" does not mean "sending no requests."

**Active scanning** generates purposeful requests to test how the application reacts to payloads. For example, the tool may mutate URL parameters or request bodies to probe for injection vulnerabilities. This activity can alter data, put heavy load on the server, or trigger unintended business functions. Run it only within an authorized scope with appropriate test data; for staging, use dedicated accounts, rate limits, and data recovery mechanisms when needed.

### 3.2. What Problems Does DAST Help Solve?

| Problem | Value of DAST |
|---|---|
| The application is running, but security configuration is unclear | Directly observes actual cookies, headers, redirects, errors, and the live HTTP surface. |
| Vulnerabilities only surface through runtime behavior | Tests inputs and confirms abnormal behavior at accessible endpoints. |
| No source code available for a web system | Can test from the access interface given proper authorization and scope. |
| Wanting to evaluate the impact of integrated configurations | Tests the application after passing through reverse proxies, middleware, authentication, or deployment configuration. |
| Wanting to confirm a fix after patching | Replays the reproduction request and compares before/after responses under the same test conditions. |

### 3.3. Limitations of DAST

- DAST can only test flows that the tool **can reach**. Without logging in, test data, or API descriptions, many features will not be scanned.
- The absence of abnormal response evidence **does not mean** the application has no vulnerabilities. Endpoints may have been missed, protective mechanisms may mask signals, or payloads may be unsuitable.
- Results usually only point to URLs, parameters, and requests/responses; pinpointing the exact file or function to fix still requires additional investigation.
- Complex access control checks, multi-step flows, and business rules often require manual scenarios or specialized automated tests.

DAST requires a system that is **launched and accessible**, and an application returning HTTP 200 is not sufficient to judge security.

## 4. How Do SAST and DAST Differ?

| Criterion | SAST | DAST |
|---|---|---|
| Observed target | Code or program representation. | Running application via its accessible interface. |
| Minimum inputs | Source/build artifacts and analysis configuration. | URL/endpoint, running environment, and authorized scope. |
| Typical timing | During coding, commit, pull request, build. | After deploying to test/staging environment, before release, or scheduled checks. |
| Primary evidence type | Rule, file, line of code, data path, source, and sink. | Request, response, URL, parameters, authentication state, and reproduction conditions. |
| Analyzing unexecuted paths | Possible, depending on tool capability. | No, if that path cannot be reached. |
| Observing runtime configuration | Limited without environment information. | Better for behaviors observable through the interface. |
| Locating code to fix | Usually more direct. | Usually requires inspecting source code/logs to find the root cause. |
| Risk of impacting runtime data | Sends no payloads to the app; building/scanning still uses machine resources. | Generates traffic; active scanning can cause side effects. |
| Sources of false positives | Broad rules, incomplete data flow, unreachable code. | Unsuitable payloads, protective mechanisms, session and application state. |
| Example tools | Semgrep, CodeQL. | OWASP ZAP. |

The diagram below shows the typical placement of both techniques in producing a software release:

```mermaid
flowchart LR
    A["Developer changes code"] --> B["SAST on commit/PR"]
    B --> C["Build and tests"]
    C --> D["Deploy to staging"]
    D --> E["DAST on running application"]
    E --> F["Triage and bug fixing"]
    F --> G["Release decision"]
    F -. "Code changes" .-> A
```

In practice, SAST can run multiple times (IDE, PR, nightly), and DAST can run after each deployment or on a schedule. The diagram is a sample sequence, not a mandate for a single pipeline.

## 5. For the Same Bug, What Do SAST and DAST See?

Suppose a Python/Flask application allows looking up users by email. The following snippet is solely to illustrate the endpoint handler; the database connection variable is created elsewhere.

```python
from flask import request, jsonify

@app.get("/users")
def find_users():
    email = request.args.get("email", "")
    sql = f"SELECT id, email FROM users WHERE email = '{email}'"
    rows = db.execute(sql).fetchall()
    return jsonify([{"id": row[0], "email": row[1]} for row in rows])
```

The problem lies in the client-supplied `email` value being placed directly into the SQL statement via string interpolation. When the data contains special SQL syntax, it has the potential to alter the query structure. This is an **SQL injection risk**.

### 5.1. The SAST Perspective

An appropriate rule can trace the data path:

```text
request.args.get("email") --> email --> f"...{email}..." --> db.execute(sql)
            source                    string concatenation         sink
```

The output can pinpoint the file and line containing the SQL statement, rule name, severity, and data-flow path. Reviewers check whether parameterization or other data-flow controls exist. The tool does not need to call the endpoint to find this implementation pattern.

### 5.2. The DAST Perspective

After deploying an authorized test version, a DAST scanner can discover the **/users?email=...** route and send test input values. If the application responds abnormally, the scanner raises an alert along with the URL, parameter, and request/response pair. Further verification is still required because SQL error messages, status code differences, or response times **do not by themselves prove** unauthorized data retrieval is possible.

If the route is hidden behind login or unknown to the crawler, DAST may not reach it. Conversely, if the scanner sees a missing configuration header on a reverse proxy, SAST scanning only application code might miss the issue entirely.

### 5.3. Fixing at the Source

The core solution is a **parameterized query**, so the database distinguishes statement structure from input data:

```python
@app.get("/users")
def find_users():
    email = request.args.get("email", "")
    rows = db.execute(
        "SELECT id, email FROM users WHERE email = ?",
        (email,),
    ).fetchall()
    return jsonify([{"id": row[0], "email": row[1]} for row in rows])
```

The example uses **?** according to SQLite driver parameter syntax. Other drivers may use different placeholders; follow the driver/ORM API. Email format validation, access control for listing users, and safe error handling remain separate requirements.

After fixing, re-run the SAST rule and the DAST test request under the same conditions. Both checks increase confidence, but access control review and testing are still required.

## 6. Choosing a Technique by Detection Goal

There is no rule that says "always use SAST" or "DAST is stronger than SAST." Start from the type of evidence you need to collect.

| Scenario | Preferred technique | Rationale and notes |
|---|---|---|
| Detecting user data entering SQL statements or OS commands in a PR | **SAST** | Analyzes data flow and fixes directly in code; test at runtime if exploitability is suspected. |
| Checking whether cookies have appropriate Secure/HttpOnly/SameSite attributes and security headers on staging | **DAST** | Observes actual responses; HTTPS context and functionality dictate which attributes apply. |
| Checking whether a regular account can read another account's data | **Authenticated DAST + access control testing** | Requires two roles/accounts and test data; automated scanning alone easily misses IDOR or logic flaws. |
| Code calling banned cryptographic functions or insecure APIs | **SAST** | Relies on call traces, rules, and version information. |
| Detecting third-party libraries with published CVEs | **SCA (Software Composition Analysis)** | SAST/DAST do not replace dependency and SBOM checks. |
| Checking Kubernetes, Terraform configurations, or committed secrets | **IaC scanning/secret scanning** | Use techniques built for configuration/secrets; combine with other checks. |
| Verifying API endpoint input handling that causes errors on a running build | **DAST**, supplemented by SAST | Requires endpoints, tokens, and schemas/collections to expand coverage. |
| Money transfer logic flaws, operation ordering, or anti-fraud flaws | **Threat modeling, review, and business-logic security tests** | Generic scanners usually do not fully understand domain business rules. |

**Selection principle:** if you need to know *the path and how the code is written*, start with SAST; if you need to know *the real behavior of the system in an environment*, start with DAST. For critical vulnerabilities, use additional appropriate testing to complement perspectives.

## 7. Three Representative Tools: Semgrep, CodeQL, and OWASP ZAP

### 7.1. Semgrep — Rule-Based SAST

Semgrep uses rules to detect code patterns and, with corresponding capabilities, perform data-flow analysis. It is well suited for delivering automated feedback into code reviews and authoring rules for project conventions. Example illustrative commands when Semgrep CLI is installed:

```bash
# Scan a Python project using rulesets in the Semgrep Registry.
semgrep scan --config p/python .

# Export a machine-readable report to store as an artifact.
semgrep scan --config p/python --json --output semgrep-results.json .
```

When reading the report, pay attention to the **rule ID**, severity, file and line, message, related code snippet, and fix suggestion. Rule-assigned severity does not automatically reflect final impact on the system. Pin the CLI version and tested rulesets so results across runs are comparable; public rule access may vary across versions/distributions.

### 7.2. CodeQL — Database- and Query-Based SAST

CodeQL builds a database representation of the program and runs analysis queries, including security queries. This technique is useful when investigating data flows or leveraging language-specific query suites. Example general workflow for a Python project:

```bash
# Create an analysis database from source.
codeql database create codeql-db --language=python --source-root=.

# Run the appropriate query pack and output SARIF for review tools.
codeql database analyze codeql-db codeql/python-queries \
  --format=sarif-latest --output=codeql-results.sarif
```

Some compiled languages require a build process for CodeQL to collect program information. Choose the right query pack/suite, CodeQL version, language, and build environment; you cannot infer "no bugs" simply because the database was created successfully.

### 7.3. OWASP ZAP — DAST for Web Applications and APIs

ZAP operates as an HTTP traffic proxy and analyzer capable of application discovery, passive scanning, and active scanning. For an authorized staging environment, here is an example running **ZAP Baseline Scan** via container on a Unix-compatible shell:

```bash
docker run --rm \
  -v "$PWD:/zap/wrk/:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py -t https://staging.example.test -r zap-report.html
```

The address **staging.example.test** is only a placeholder; replace it with an authorized URL reachable from the container. The HTML report is written to the mounted directory. Baseline Scan primarily uses a spider combined with passive scanning, making it suitable as an initial step to observe many configuration/response issues; it is **not equivalent** to a comprehensive active test. Use API definitions, contexts, and appropriate authentication methods if you want to cover routes requiring login.

For all three tools, commands are a starting point; result quality depends on **rulesets/queries, scope, coverage, versions, and test data**. Never put real secrets in commands, artifacts, or sample requests.

## 8. Reading Results, Verifying, and Handling False Positives

A good scanning system can still produce **false positives** (alerts that do not correspond to a plausible vulnerability in the evaluated context) and **false negatives** (failing to detect a real vulnerability). "Scan succeeded" only indicates that the scan step completed according to configuration, not that every issue was found.

### 8.1. Practical Triage Workflow

1. **Preserve evidence and context.** For SAST: commit SHA, file, line, rule ID, source/sink, and data-flow path if available. For DAST: URL, method, parameters, requests/responses with tokens and sensitive data redacted, test account, timestamp, and environment.
2. **Assess coverage.** Does the rule apply to the right language/framework? Were routes called with the necessary sessions and roles? Did the tool skip critical files/endpoints?
3. **Reproduce safely.** Verify the data path in code or send test requests to authorized staging. Do not use real customer data or payloads that cause unintended changes.
4. **Assess reachability and impact.** Is the endpoint public or internal? What permissions are needed? What data can be exposed/modified? Are there compensating controls at another layer?
5. **Classify.** Confirmed bug, justified false positive, duplicate, insufficient evidence, or approved accepted risk; do not force every finding into a binary true/false label.
6. **Fix the root cause and add regression tests.** Prefer fixing code/configuration properly by design rather than merely masking error messages. Re-run relevant checks.
7. **Record decisions.** For exceptions/suppressions, record the rule, reason, owner, scope, and review expiration date. Avoid disabling an entire rule because of one false positive case.

### 8.2. False Positive Examples

**SAST case:** a rule detects input data concatenated with HTML, yet right at the sink the data is actually processed with an encoder matching the HTML output context. The reviewer must inspect the full path and verify whether the encoder fits the context; only with sufficient evidence that XSS cannot occur should it be marked a false positive or the rule tuned. Seeing a function named "sanitize" alone is not evidence.

**DAST case:** a custom path check rule flags suspected file access because the test URL returns HTTP 200. However, a single-page application may return the same **index.html** page for all non-existent paths without exposing any file contents. The tester must compare the response body, content type, original path, and actual returned data rather than concluding solely from the status code.

### 8.3. Risk-Based Prioritization

Severity assigned by the scanner is an input, not the final decision. Combine **reachability**, **impact**, **exploitability**, **affected data/assets**, **confidence of evidence**, and **active controls**.

For example, an unauthenticated injection flaw in an API holding sensitive data is usually prioritized ahead of a dangerous code pattern in an undeployed experimental feature. Conversely, do not dismiss an issue simply because DAST did not reproduce it in a scan lacking data or access permissions.

## 9. How to Integrate SAST and DAST into CI/CD?

The goal of DevSecOps is to deliver risk information to the right people **early enough to fix**, while testing the behavior of the build before release.

| Pipeline milestone | Appropriate activity | Feedback and outputs |
|---|---|---|
| In IDE/feature branch | Lightweight SAST or selective rules | Recognize flaws right as code is written. |
| Pull request | Semgrep/CodeQL SAST on changed code or full repo | Annotations, SARIF/JSON, and findings list for review. |
| Build/test | Unit tests, integration tests, dependency and config checks | Confirms program works and checks additional risk surfaces. |
| Deploy staging | Launch release candidate and seed test data/accounts | Deterministic environment enabling runtime testing. |
| Post-staging deploy | ZAP baseline DAST; controlled scheduled/targeted active scans | Endpoint/header report, findings requiring verification. |
| Pre-release | Triage findings, retest fixes, and apply blocking policy | Release decision based on risk and approved exceptions. |

A viable policy set can start as follows:

- **SAST in PR:** run validated rules matching the language/framework; surface new findings. Block merge on flaws whose severity and confidence meet team policy, especially verified critical vulnerabilities.
- **DAST post-deploy:** check service health, prepare test accounts and safe data, then run baseline first. If active scanning is needed, use a separate job with controlled scope, execution window, timeout, and rate limits.
- **Reporting:** store artifacts as JSON/SARIF/HTML depending on the tool; link to commit, build, scanner version, and staging URL; restrict access when logs contain sensitive data.
- **Handling results:** distinguish scanner errors (timeout, target unreachable), zero findings, and findings present. Do not allow scan jobs to silently pass when the environment fails; at the same time, avoid blocking all builds solely over untriaged alerts.
- **Maintenance:** update rules/queries and tool versions in a tested manner, manage time-bound exception lists, measure route coverage, and track finding remediation time.

Placing SAST before merge reduces code-fix cost. Placing DAST after a real deployment reveals risks across integrated components. Scan schedules do not replace threat modeling, code review, access control testing, or dependency vulnerability management.

### Example Finding Handling Flow

```mermaid
flowchart TD
    A["Scanner produces finding"] --> B{"Sufficient context and evidence?"}
    B -- "No" --> C["Gather trace, request, config, scope"]
    C --> B
    B -- "Yes" --> D{"Verified as vulnerability?"}
    D -- "Yes" --> E["Assess risk and assign owner to fix"]
    E --> F["Fix bug + regression test"]
    F --> G["Rescan and close finding"]
    D -- "No" --> H["Document rationale, tune rule/scope, or time-bound suppression"]
```

## 10. Guided Practice Exercise for Beginners

You can start with a demo application running locally or in an isolated staging environment, with synthetic data and modifiable source code:

1. **Observe the flaw in code.** Read the concatenated SQL query function in Section 5; identify the source, sink, and processing segment allowing input to affect the query.
2. **Run SAST.** Use Semgrep with an appropriate ruleset or CodeQL with a query pack for the project's language. Open the report to identify file, line, and data path; record findings discovered and what the tool did not prove.
3. **Deploy the test application.** Run the demo version in a disposable/restorable environment; verify the endpoint works with valid input and prepare test accounts if needed.
4. **Run authorized DAST.** Use ZAP Baseline first, adding route/API definitions and authenticated sessions. Observe findings and requests/responses; for active testing, use only the approved demo environment.
5. **Fix and re-evaluate.** Parameterize the SQL query, re-run SAST, replay the saved reproduction requests, and compare behavior. If false positives appear, document clear evidence before tuning rules or creating exceptions.
6. **Define a pipeline gate.** Specify execution milestones, pass/fail criteria, triage owner, and artifact storage location. Test the case where the scanner cannot connect to staging.

Practice output can be a short table:

| Finding | What SAST shows | What DAST shows | Evidence to verify | Action |
|---|---|---|---|---|
| Concatenated SQL query | Suspicious line of code and data flow | Endpoint reaction to test input, if route is covered | SQL-handling code, request/response, and access control | Use parameterized query, add tests. |
| Cookie missing protective config | May show cookie creation code if in scope | Actual Set-Cookie header | HTTPS environment, cookie type, and intended use | Configure appropriate attributes, rescan. |
| Missed endpoint behind login | May see route-handling code, but does not verify runtime authorization | Makes no conclusion if unable to log in/discover route | Test accounts and role matrix | Add authenticated scan and authorization tests. |

## 11. Misconceptions to Avoid

- **"Clean SAST means the application is safe."** Incorrect: rules, scan scope, and analysis models always have blind spots.
- **"DAST requires no understanding of the application."** Incorrect: effective scanning requires knowing endpoints, roles, authentication, business flows, and permissible test data zones.
- **"A High alert is a guaranteed exploitable vulnerability."** Incorrect: you must verify evidence, reachability, and impact in the specific system.
- **"DAST is always safe because it only sends HTTP requests."** Incorrect: especially with active scans, requests can trigger data mutations or consume substantial resources.
- **"SAST and DAST replace every type of security testing."** Incorrect: SCA, secret scanning, IaC scanning, authorization review, threat modeling, and business-logic testing still play distinct roles.

## 12. Summary

**SAST answers "is there any suspicious handling in the code?"; DAST answers "how does the running application behave when interacted with/tested?"** SAST helps find and fix bugs early at the source, while DAST provides real evidence in the deployed environment. Both require appropriate scan scope, sufficient rule/scan coverage, and a result verification workflow.

To adopt effectively, start with high-value SAST rules on pull requests, a ZAP Baseline step after staging deploy, and an owned triage process. Only then expand into deeper data-flow analysis, authenticated scans, controlled active scans, and release-blocking policies based on verified risk. Combining the right technique at the right time helps catch vulnerabilities early in source code **and** verify issues in the live application.
