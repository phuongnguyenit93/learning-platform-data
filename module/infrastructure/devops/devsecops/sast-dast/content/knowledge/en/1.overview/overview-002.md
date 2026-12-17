# The Role of SAST and DAST in DevSecOps and the Secure Software Development Lifecycle

## 1. Why Does DevSecOps Need Both SAST and DAST?

In traditional development workflows, security teams often inspect applications only close to release day. When a vulnerability is discovered, tracing back to source code, redesigning, or redeploying can be costly. **DevSecOps** makes security a continuous part of design, coding, testing, deployment, and operations. Security responsibility is shared across developers, testers, security teams, and platform teams.

The two key techniques are:

- **SAST (Static Application Security Testing)**: analyzes source code, intermediate code, or compiled code without running the application, to find structures and data flows that could lead to vulnerabilities.
- **DAST (Dynamic Application Security Testing)**: tests the **running** application through interfaces such as HTTP/API, observing behavior and responses to find signs of externally reachable vulnerabilities.

For example, an API accepts `userId` from the URL and concatenates that value directly into an SQL statement. SAST can identify the data flow from untrusted input to an unparameterized query right inside a pull request. Once the API runs in a test environment, DAST can interact with the endpoint to inspect how the application handles abnormal inputs. Findings from the two techniques complement each other; **a clean scan with zero alerts does not prove the application is secure**.

After this lesson, learners can explain the timing and observation scope of SAST/DAST, choose techniques by risk type, read and verify findings, handle false positives in a controlled way, and place tools such as **Semgrep, CodeQL, and OWASP ZAP** into CI/CD.

## 2. How Do SAST and DAST Observe the System?

### 2.1. SAST: Looking at Code Structure and Data Flow

A SAST tool can parse syntax and Abstract Syntax Trees (AST), match dangerous patterns, or analyze how data travels from a **source** (such as an HTTP parameter) to a **sensitive usage point** (*sink*, such as an SQL call or command execution). Some tools also examine context, sanitization/validation functions, and interprocedural data flow.

SAST is especially useful for early detection of possibilities like string concatenation in SQL queries, unchecked file operations, insecure cryptographic API usage, or untrusted data flowing to dangerous functions. It pinpoints the **file, line of code, and data path** so developers can fix issues even before a deployment environment exists.

However, static alerts may rely on inaccurate assumptions about data, configuration, or execution paths. They also struggle to see access control flaws that depend on accounts, business rules, and runtime configuration. Actual analysis coverage depends on the language, rules, configuration, and tool capabilities.

### 2.2. DAST: Observing Behavior While the Application Runs

DAST approaches the application like a client or tester: sending authorized requests to endpoints and monitoring status codes, response bodies, cookies, redirects, headers, and error indicators. The tool can discover URLs, test forms, APIs, and certain input handling behaviors. Detectable issues include insecure HTTP configurations, some forms of XSS, input handling flaws, or authentication and session issues when scan scenarios are configured properly.

DAST provides evidence closer to real behavior for **accessible paths**, while also observing the effects of server, reverse proxy, or application-layer configuration. In return, the tool cannot see the whole codebase, typically does not know the exact line of code causing the flaw, and cannot inspect undiscovered endpoints, authenticated flows without a session, or unreached logic branches.

A DAST scan does not automatically verify all **business authorization** rules. For example, to test whether one user can read another user's orders, you need test cases with **two accounts having different permissions**, deterministic test data, and clear expected outcomes.

### 2.3. Direct Comparison

| Criterion | SAST | DAST |
|---|---|---|
| Input target | Source code, bytecode, or supported artifacts | Running application/API, URLs, and test accounts |
| Appropriate timing | During coding, commit, pull request, build | After a working test/staging environment exists |
| Perspective | Inside code: structure, data, function calls | Outside: requests, responses, and actual behavior |
| Strengths | Early feedback, pinpoints fix locations, covers unexecuted code | Confirms manifestations in the runtime environment and deployed configuration |
| Limitations | Can produce false positives; lacks runtime/business context | Depends on discovery capability, accounts, state, and test data |
| Typical outputs | Code location, rule, data propagation path, confidence level | Endpoint, verification request/response, symptoms, and reproduction conditions |
| Example tools | Semgrep, CodeQL | OWASP ZAP |

**Scope note:** SAST and DAST do not fully replace **SCA** (dependency and component analysis), secret scanning, infrastructure configuration reviews, threat modeling, authorized penetration testing, or business-logic authorization testing. Each technique answers a distinct set of questions.

## 3. Placing Both Techniques in the Secure Software Development Lifecycle (SSDLC)

Effective security testing must follow the change stream from requirements definition through operations. SAST aligns with **shift left** (bringing defect detection closer to coding time), while DAST adds the **post-deployment** perspective. Together, the two techniques form a feedback loop for remediation.

| Phase | Security activity | Role of SAST/DAST |
|---|---|---|
| Requirements and design | Identify sensitive data, trust boundaries, threat model, authorization requirements | Use prior scan results to build criteria and test cases |
| Coding | Validate input data, access permissions, queries, and APIs | Run SAST locally or via hooks for fast feedback |
| Pull request | Code review, unit tests, security policy checks | Automated SAST on changes; require verification of blocking-level findings |
| Build and integration testing | Build artifacts, functional tests, generate test data | Deeper SAST on schedule or main branch; prepare application for DAST |
| Staging/preview deploy | Run application with representative config and synthetic data | DAST scans authorized endpoints; prioritize authenticated and API scenarios |
| Release | Review remaining risk, fix evidence, rollback mechanisms | Evaluate triage outcomes and predefined blocking thresholds |
| Operations | Monitor incidents, configuration changes, and attack surface | Scheduled rescans within authorized scope; feed back into development backlog |

```mermaid
flowchart TD
    A[Commit or pull request] --> B[SAST: Semgrep / CodeQL]
    B --> C{Blocking finding?}
    C -- Yes --> D[Triage, fix code, and re-verify]
    D --> A
    C -- No --> E[Build and functional tests]
    E --> F[Deploy staging with test data]
    F --> G[DAST: ZAP and API scenarios]
    G --> H{Verified issue?}
    H -- Yes --> I[Fix flaw, add regression tests]
    I --> A
    H -- No --> J[Review risk and release]
    J --> K[Monitor and scheduled scans]
    K --> A
```

The diagram illustrates a **decision workflow**, meaning not every alert automatically fails a build. Blocking policies must account for severity, confidence, exploitability, affected assets, new versus backlog findings, and verification status.

Roles also need to be clear: **developers** fix code and add regression tests; **QA** builds behavior-driven test cases; **security** assists verification and exception governance; **platform/DevOps** operates scanners, access permissions, report artifacts, and environment isolation.

## 4. Choosing SAST, DAST, or Both?

The starting point is the question to prove: "Is there a dangerous path in code?" or "Does the deployed application actually respond insecurely?" One issue may need both answers.

| Scenario | Preferred technique | Why |
|---|---|---|
| Developer concatenates a request parameter directly into SQL | **SAST first, DAST second** | SAST pinpoints the data-flow location; DAST helps verify the accessible path |
| Web page echoes script from unencoded input | **SAST + DAST** | SAST checks HTML construction; DAST confirms page behavior in real browser/context |
| Missing `HttpOnly`, `Secure` cookie flags or HTTP security headers | **DAST** | Observes configuration and headers of the deployed version |
| User A can view User B's private resource | **Designed dynamic authorization tests**, combined with code review | Requires login sessions, data, and access expectations; generic automated scans can miss it |
| Code passes untrusted input to a command execution function | **SAST first** | Can trace source–sink even on rarely executed branches |
| Detecting libraries with published vulnerabilities | **SCA** | Depends on package lists, versions, and patch status, outside SAST/DAST primary scope |
| Application runs with misconfigured server/proxy | **DAST + configuration review** | Runtime configuration may differ from repository assumptions |

Practical adoption rule: **run SAST early and frequently** on code changes; **run DAST when a runtime environment is ready**; use manual testing or custom-designed test cases for business logic flaws, authorization, and complex stateful flows.

## 5. End-to-End Example: Detecting and Fixing an SQL Injection Risk

Suppose a Node.js/Express service using PostgreSQL has a user lookup endpoint. The code below is **intentionally insecure, for learning only**:

```js
app.get('/users', async (req, res) => {
  const userId = req.query.id;
  const result = await db.query(
    `SELECT id, email FROM users WHERE id = ${userId}`
  );
  res.json(result.rows);
});
```

The suspicious point is that `req.query.id` is untrusted input yet is interpolated directly into **SQL syntax**. A SAST tool with matching rules/data flow can attach an alert to the `db.query(...)` call and show the path from `req.query.id`. The alert still needs inspection: is PostgreSQL actually used, does `db.query` parameterize automatically, or did the data pass through a trusted validator earlier?

One fix is **type validation and query parameterization**:

```js
app.get('/users', async (req, res) => {
  const rawId = req.query.id;
  const userId = Number(rawId);

  if (typeof rawId !== 'string' ||
      !/^[1-9]\d*$/.test(rawId) ||
      !Number.isSafeInteger(userId)) {
    return res.status(400).json({ error: 'Invalid ID' });
  }

  const result = await db.query(
    'SELECT id, email FROM users WHERE id = $1',
    [userId]
  );
  return res.json(result.rows);
});
```

Here, `$1` is the placeholder for the PostgreSQL query library supporting parameters. Parameterization separates data from SQL syntax; type and range validation helps the API reject invalid input. If user information is private, the endpoint still needs **authentication and authorization checks**, even after resolving SQL Injection.

Appropriate verification workflow:

1. Re-run SAST and check whether the corresponding alert cleared and why.
2. Write unit/integration tests for valid IDs, malformed IDs, and unauthorized cases.
3. Deploy to a staging environment with synthetic data, then run DAST within the authorized endpoint scope; observe responses, logs, and tool-generated evidence.
4. If alerts persist, cross-check input data, code context, and runtime configuration before deciding to refine the fix or mark a false positive.

**Do not assume** that SAST will definitely detect the example under every ruleset, or that DAST will definitely confirm it if the application uses authentication, custom handling, or undiscovered endpoints.

## 6. Three Practical Tools: Semgrep, CodeQL, and OWASP ZAP

### 6.1. Semgrep: Fast Static Feedback for Developers

**Semgrep** supports syntax pattern matching and applicable analysis rules on source code. Teams can choose technology-specific rulesets or write custom rules for dangerous coding patterns in the project.

Example run locally in the repository directory, with CLI installed and access to rulesets:

```bash
semgrep scan --config auto --json --output semgrep-report.json .
```

Inspect the JSON records or report UI for fields such as **rule ID, severity, code location, message, evidence, and fix guidance**. `--config auto` selects rules automatically, so the active ruleset can change; in CI, manage or pin configurations so results are reproducible. Using a *baseline* and blocking only new findings agreed upon by the team is a staged rollout approach.

### 6.2. CodeQL: Semantic Queries and Data Flow

**CodeQL** builds a database from code and supports querying for risky patterns, including cases requiring understanding relationships between data sources and sinks. In the GitHub ecosystem, CodeQL integrates with code scanning to display findings by location, data-flow path, and resolution state.

A typical deployment flow is **checkout code → initialize language analysis → build if required by language → run queries → export/upload results**. With GitHub Actions, standard steps belong to `github/codeql-action` (initialize, analyze, and upload results to code scanning per repository config). Choose supported action versions at deployment time, configure languages accurately, and grant necessary permissions for storing reports.

A CodeQL finding can provide multiple data propagation steps to verify the source, transformations, filter conditions, and sink. Never conclude exploitability solely from the rule's severity label.

### 6.3. OWASP ZAP: Viewing the Application from HTTP/API

**OWASP ZAP** tests running web applications/APIs. You can start with **Baseline Scan**, which combines authorized content discovery and passive checks, suited for an initial check on staging. Example on a machine running Docker with access to the test environment:

```bash
docker run --rm \
  -v "$PWD:/zap/wrk/:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py -t https://staging.example.com -r zap-report.html
```

Replace `https://staging.example.com` with a URL **owned by/authorized for the project team**. The sample command creates an HTML report in the current directory. Baseline Scan relies primarily on passive scanning; it is **not equivalent** to thorough active testing and is insufficient to verify authenticated flows without proper session/context and scope configuration.

For APIs, providing an OpenAPI specification and test data improves endpoint discovery. For pages requiring login, configure authentication, test accounts, session handling, and valid test conditions. Perform **active scan** only with scope approval and an isolated environment, since test requests can mutate data, generate load, or impact application state.

When reading ZAP results, pay attention to **URL, parameter, alert type, risk level, confidence level, request/response evidence, and remediation guidance**. A missing response header may be a genuine finding whose impact depends on the environment; a low-confidence alert requires verification before creating a mandatory fix requirement.

## 7. Reading, Verifying, and Handling False Positives

Both "alerts found" and "no alerts" outputs must be placed in context. A *triage* process can be standardized into six steps:

1. **Define scope:** which rule, which commit/artifact version, which file or URL, which environment, and which test accounts and data?
2. **Understand the flaw hypothesis:** which input is considered untrusted, what is the sensitive sink, and what does the HTTP response prove?
3. **Reproduce safely:** use staging, synthetic data, and a recorded application version; compare against logs and functional tests. Send requests only within authorized scope.
4. **Classify:** confirmed vulnerability, *false positive*, insufficient evidence, or time-bound accepted risk. Do not lump all unhandled cases under "false positive."
5. **Remediate and regression test:** fix the root cause, add code-level or HTTP-level tests, and re-run the relevant scanner.
6. **Maintain audit trail:** record owner, evidence, priority, fixed version, and exception rationale.

**SAST false positive example:** the tool infers `userId` can hold an arbitrary string, while a shared validation layer has already converted it to a safe integer before invoking the query. You must truly verify that every path to the sink goes through validation; if any branch bypasses it, the alert may still be valid.

**DAST result needing verification example:** the tool reports a missing security header on an endpoint, but staging's reverse proxy is intentionally configured differently from production. Compare environments, actual headers, and required policies before classifying. Staging differing from production does not automatically make the alert false.

When suppressing or ignoring, **scope it tightly to the specific rule and location**, accompanied by reason, approver, and review period. Never strip out an entire ruleset just to "turn the pipeline green." Likewise, **false negatives** (real vulnerabilities missed by the tool) can still occur and must be compensated by reviews, business-logic testing, and broader scan scope.

## 8. Designing SAST/DAST Checks in CI/CD

A useful pipeline delivers fast feedback to code authors, produces traceable results, and avoids risking systems serving real users.

| Trigger point | Execution | Recommended conditions and outputs |
|---|---|---|
| Every pull request | Semgrep SAST with selected rules, security unit tests | Results attached to commit/PR; block **new, high-priority, policy-verified** findings |
| Push to main branch or scheduled | CodeQL or deep SAST, baseline comparison | Analysis reports, defect traces to resolve, and regression tests |
| Post-staging/preview deploy | ZAP Baseline and scoped HTTP/API tests | Scan only authorized URLs, use test accounts/data, and archive reports |
| Approved staging test schedule | Deep DAST and authentication/authorization scenarios | Rate-limited, clean up data post-scan, assigned remediation owner |
| Before release decision | Aggregate open alerts and remaining risks | Pass/fail criteria, time-bound exceptions, fix evidence |

At the implementation level, a pipeline can consist of the following conceptual steps (each requiring its own execution conditions and environment):

```text
PR                  → checkout → Semgrep / CodeQL → triage new results
main                → build → unit + integration tests → deploy staging
staging ready       → health check → ZAP Baseline → store reports
release gate        → evaluate verified risks → release decision
```

Key operational principles:

- **Separate permissions and environments:** jobs from untrusted pull requests should not receive production secrets; DAST runs against isolated staging/preview with URLs in authorized scope.
- **Maintain a baseline and blocking thresholds:** start by surfacing results, tuning rules, then blocking on agreed severity/risk levels. Do not use raw alert counts as the sole criterion.
- **Ensure reproducibility:** record commit SHA, tool version, rule configuration, scan time, URL/environment, and artifacts such as JSON, SARIF, or HTML depending on the tool.
- **Treat reports as sensitive data:** HTTP responses, stack traces, and data samples can expose internal details. Restrict view permissions, redact secrets, and set sensible retention periods.
- **Set guardrails for DAST:** run only after the app is ready, apply timeouts/rate limits, exclude destructive operations, and avoid active scans on production without explicit approval.
- **Close the feedback loop:** every confirmed finding must have an owner, priority, and proof of fix; add regression tests to prevent recurrence.

Metrics worth tracking include **time from detection to verification**, **remediation time by severity**, **false positive rate**, **number of actionable new findings**, and **endpoint/repository coverage**. A fast pipeline that fails to scan authenticated flows still leaves major gaps.

## 9. Application Scenario

The team is developing an ordering service comprising backend code, frontend, and authenticated APIs. In a pull request, Semgrep reports an SQL query using input parameters; CodeQL shows the data propagation path from the request to the query. Meanwhile, ZAP on staging reports a cookie missing the `Secure` attribute and cannot inspect pages behind login.

A sound approach is:

1. Verify the data path in source code, fix the risky query via parameterization, add tests, and rescan with SAST.
2. Check whether the cookie is set by the application or reverse proxy, compare security requirements with staging's HTTPS setup, and verify the actual response.
3. Configure ZAP with test accounts and valid URL scope; write additional authorization tests for orders across two different accounts.
4. Store reports, retest results, and exception statuses; block release only based on agreed policy and sufficiently reliable evidence.

This scenario shows that SAST helps **find causes in code**, DAST helps **check the running system**, while business scenarios and triage discipline determine conclusion reliability. That coordination is the core role of SAST and DAST in DevSecOps: detect early, verify in the runtime environment, fix the root cause, and continuously control risk throughout the software lifecycle.
