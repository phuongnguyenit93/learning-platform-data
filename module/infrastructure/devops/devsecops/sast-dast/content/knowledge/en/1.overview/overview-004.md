# Comparing White-Box, Black-Box, and Gray-Box Testing

In security testing, the same application can be evaluated from three different perspectives: the tester sees the source code and internal structure (**white-box**), interacts only with external interfaces (**black-box**), or is given partial internal information (**gray-box**). These three approaches answer the question of **what the tester knows about the system and how far their access extends**. They complement one another to uncover vulnerabilities before and after the application runs.

This lesson belongs to the **DEVSECOPS_SAST_DAST** module, focusing on distinguishing **SAST** (Static Application Security Testing) from **DAST** (Dynamic Application Security Testing), choosing methods by risk type, evaluating results, and integrating appropriate checks into CI/CD. After this lesson, you can:

- Distinguish white-box, black-box, and gray-box testing by inputs, level of knowledge, strengths, and limitations.
- Explain why **white-box is not entirely synonymous with SAST** and **black-box is not entirely synonymous with DAST**.
- Design tests for an API from all three perspectives, interpret evidence, and identify false positives.
- Integrate Semgrep, CodeQL, and OWASP ZAP into a security testing workflow with clear scope and exit conditions.

## 1. Understanding "Box" Properly in Software Testing

The "box" is a metaphor for the system under test. The core difference lies in **what the tester knows and uses** when designing tests, rather than simply the tool's name.

### 1.1. White-Box Testing

**White-box** means the tester can inspect the system's internals, such as source code, architecture diagrams, data flows, configurations, permission models, queries, and branching conditions.

For example, when reviewing an API handler, the tester can trace data from user parameters to an SQL query, or notice a branch that fails to verify ownership before returning a document. With this understanding, they write tests targeting the risky branch and pinpoint the root cause directly in code.

**Advantages:** catches implementation flaws early; analyzes data paths and rare branches; results usually come with clear fix locations; easy to integrate during coding and pull requests.

**Limitations:** requires access rights and ability to understand internals; source code does not fully describe live configuration, proxies, infrastructure, operational permissions, or inter-service interactions; may generate alerts for paths unexploitable in practice. Even with source code, testers can still miss business requirements.

Examples of white-box activities: code reading/review, data-flow analysis with CodeQL, scanning code with Semgrep, targeted unit tests based on source branches, inspecting configurations in the repository.

### 1.2. Black-Box Testing

**Black-box** means the tester observes the system through permitted inputs and outputs without relying on source code or internal implementation structure. They send HTTP requests, interact through a browser, and observe responses, session state, and externally exposed behaviors.

For instance, on a login page, the tester tries valid/invalid accounts, expired sessions, or missing cookies, then compares actual behavior against security requirements. With an API, they check whether two different accounts can access each other's resources.

**Advantages:** reflects the behavior of the **running** application; can test systems when source code is not shared; easily spots HTTP misconfigurations, authentication bugs, sensitive information leaked in responses, or discrepancies between design and deployment.

**Limitations:** hard to deduce the exact line of code causing a flaw; scan coverage depends on endpoint discovery and session state; hard to test unreachable branches; typically requires a test environment, sample data, and safeguards against destructive operations. An "error-free" response **does not** prove the source code is secure.

Examples of black-box activities: probing business flows via UI, testing APIs with test accounts, scanning a running app with OWASP ZAP, checking HTTP security headers or session management.

### 1.3. Gray-Box Testing

**Gray-box** sits between the two levels above. The tester knows only **part** of the structure or receives certain special capabilities, such as OpenAPI documentation, accounts with varying roles, component diagrams, simplified data models, or authentication flow details. They still test behavior through live interfaces.

For example, a testing team receives two test accounts (staff and admin), an endpoint list from OpenAPI, and the specification "each customer may only read their own invoices," without the full source code. This information enables targeted authorization tests rather than blind scanning.

**Advantages:** quickly focuses on critical flows; tests role-based authorization, login sessions, and resource relationships well; cross-checks design documentation against actual behavior.

**Limitations:** results are constrained by the portion of information provided; diagrams and docs can be outdated; testers may inadvertently assume the design is accurate and overlook undocumented paths.

> Gray-box is **not** a fixed "50% source code access" ratio. Two testing teams can both call their work gray-box while receiving vastly different access levels; document the exact information provided in the test plan.

## 2. Comparison Table of the Three Approaches

| Criterion | White-box | Black-box | Gray-box |
|---|---|---|---|
| Internal knowledge | High: source code, configuration, architecture | Does not rely on internal information | Partial: API docs, roles, flows, selective structure |
| Primary perspective | How the system is built | External system behavior | External behavior with selective knowledge |
| Typical inputs | Repository, dependencies, configs, data-flow diagrams | URL, UI, HTTP requests/responses | URL, test accounts, OpenAPI, permission model, sometimes partial code |
| Commonly prominent flaws | Insecure data flows, dangerous APIs, secrets in code, unchecked branches | Runtime behavioral flaws, HTTP/TLS config, exposed data, broken access control | Role/object authorization flaws, login and session flows, design-vs-reality drift |
| Ability to pinpoint code lines | Usually good | Usually limited | Depends on shared internal scope |
| Visibility into deployment config | Only what is provided | Good for externally exposed behavior | Better if deployment diagrams are also provided |
| Preparation overhead | Requires code and people who understand the system | Requires running environment, data, test scope | Requires running environment and coordination to supply context |
| Typical blind spots | Runtime environment differs from analyzed code; misjudging exploit paths | Undiscovered endpoints/branches; unknown root cause | Depends on completeness and freshness of context |
| Optimal timing | During coding, code review, pull requests | After deploy to test/staging, pre-release, periodic checks | Integration, business-logic, and authorization testing on test/staging |
| Example tools/activities | Semgrep, CodeQL, source review, unit tests | ZAP probing application, manual HTTP testing | ZAP with accounts and API spec, permission-matrix API testing |

The tools in the table are **application examples**, not rigid boundaries. Someone with source code can still use ZAP for dynamic testing from a white-box viewpoint; someone with only an API spec can perform gray-box testing without running SAST.

## 3. White/Black/Gray-Box Is a Different Axis from SAST/DAST

The two pairs of concepts answer **two different questions**:

- **White-box / black-box / gray-box:** what does the tester **know and have access to**?
- **SAST / DAST:** does the tool or check **analyze static artifacts or interact with a running application**?

**SAST** analyzes source code, compiled code, or static artifacts without running the full application to observe responses. Thus, SAST **typically falls under a white-box perspective**. However, a white-box test can also execute the program, such as unit tests, code-aware fuzzing, instrumentation, or branch-based integration tests. Those are not inherently SAST.

**DAST** sends inputs and observes the application while running, so it is **typically conducted as black-box**. Given additional accounts, API specs, permission models, or source code to target test flows, DAST activities can take on a **gray-box or white-box** nature.

| Scenario | Perspective by access level | Technique |
|---|---|---|
| CodeQL reads source code, tracing data from request to dangerous function | White-box | SAST |
| Semgrep analyzes a commit in a pull request | White-box | SAST |
| ZAP scans a staging URL knowing only the public address | Black-box | DAST |
| ZAP is configured with login, OpenAPI imported, and run with test accounts | Gray-box | DAST |
| Engineer reads code, then sends HTTP requests to verify a suspicious branch | White-box combined with behavioral testing | Code review + DAST/manual testing |
| Unit test calls an authorization function after inspecting implementation details | White-box | Code-level dynamic testing, **not SAST** |

The following diagram illustrates the two independent dimensions:

~~~mermaid
flowchart TB
    A["Level of knowledge / access"]
    A --> W["White-box: sees internals"]
    A --> G["Gray-box: knows partially"]
    A --> B["Black-box: external interface only"]
    C["Testing method"]
    C --> S["SAST: analyzes static code/artifacts"]
    C --> D["DAST: interacts with running application"]
    W -. "commonly uses" .-> S
    B -. "commonly uses" .-> D
    G -. "can use" .-> D
    W -. "can dynamically test" .-> D
~~~

**Rule for choosing rightly:** want to know "does this part have a dangerous data path in code?" → start with SAST/code review. Want to know "does the deployed version actually allow dangerous behavior?" → dynamic testing. Want to assess business impact or permission matrices → supply appropriate context for gray-box testing and verify with multiple accounts.

## 4. End-to-End Example: Invoice Viewing API

Suppose a web service exposes **GET /api/invoices/{id}**. Business requirement: each customer may only view invoices belonging to their account. The system authenticates the request sender, but the developer forgot to verify ownership for the specific invoice.

The following Python snippet simply illustrates the vulnerability:

~~~python
@app.get("/api/invoices/<invoice_id>")
@login_required
def get_invoice(invoice_id):
    invoice = repository.find_invoice(invoice_id)
    if invoice is None:
        abort(404)
    return jsonify(invoice.to_public_dict())
~~~

The **login_required** decorator only checks that the caller is logged in. It **does not verify that the invoice belongs to that user**. If Account A guesses/knows Account B's invoice ID and the API still returns data, that is **Broken Object Level Authorization (BOLA)**, often referred to as IDOR in direct resource access scenarios.

### 4.1. Same Flaw, Three Ways to Find It

**White-box approach:**

1. Read the handler and identify the **invoice_id** input source from the URL.
2. Trace to the **repository.find_invoice(invoice_id)** call and inspect the authentication flow.
3. Spot the missing ownership check or authorization policy before returning data.
4. Write unit/integration tests for the right role, another role, and non-existent resources; then verify the fix by running tests.

SAST can help point out insecure data access patterns if suitable rules exist. However, knowing "which account an invoice must belong to" usually requires business context; **do not assume Semgrep or CodeQL will automatically catch every BOLA case**.

**Black-box approach:**

1. Use two accounts and test invoices the team is authorized to use.
2. Log in as Account A and request A's invoice; record the valid response.
3. Keep A's session but request an invoice ID belonging to B; compare status and response content.
4. If B's private data is returned, save the request/response with **tokens and personal data redacted**, along with the service version.

Even looking solely at HTTP, the test proves the behavioral flaw once the resource, ownership, and response are confirmed. Pure black-box testing can take extra effort to seed data and identify valid resource IDs.

**Gray-box approach:**

1. Obtain the OpenAPI specification, two test accounts with known roles, and the invoice ownership rule.
2. Build a subject–resource matrix: A→invoice A (allow); A→invoice B (deny); B→invoice B (allow).
3. Send corresponding requests on staging using controlled datasets; test role switching, ID changes, and expired sessions as well.
4. Compare actual outcomes against policy and accurately report discrepancies.

In this case, **gray-box is often more efficient than pure black-box** because the tester already knows the ownership policy and how to create test objects; however, do not infer that gray-box is better for every problem.

### 4.2. Fix and Acceptance Criteria

The fix must enforce **server-side authorization** against the logged-in user, not merely hide IDs or check in the user interface:

~~~python
@app.get("/api/invoices/<invoice_id>")
@login_required
def get_invoice(invoice_id):
    invoice = repository.find_invoice(invoice_id)
    if invoice is None:
        abort(404)
    if invoice.customer_id != current_user.customer_id:
        abort(403)  # Can return 404 per policy to avoid leaking existence
    return jsonify(invoice.to_public_dict())
~~~

In a real product, centralize authorization policies at an appropriate layer so all endpoints can reuse and test them; comparing **customer_id** only illustrates a simple case and does not cover delegation, admin access, multi-tenancy, or field-level controls.

A minimal test suite must confirm: A reads A's invoice properly; A cannot read B's invoice; B reads B's invoice properly; unauthenticated callers are rejected; non-existent IDs return the policy-defined response. Returning **403** or **404** depends on security design, but critically **no unauthorized content is returned**. Even if the patch passes SAST, re-run the API tests to verify runtime behavior.

## 5. Choosing an Approach by Vulnerability Category

| Risk to check | Appropriate starting point | Rationale and verification steps |
|---|---|---|
| Injection from input data to SQL/shell | White-box + SAST (Semgrep/CodeQL) | Follow flow from data source to dangerous sink; then verify safely on staging if needed |
| Secrets/tokens committed in repository | White-box, dedicated code/secret scanning | Find strings or configs in code; safely verify whether secret is active, revoke/rotate if exposed |
| Misconfigured HTTP headers, cookie flags, TLS, or server settings | Black-box + DAST/passive check | Must inspect responses from deployed version; do not rely solely on intended config |
| XSS, input handling and output flaws | Combine SAST with DAST | SAST finds unprotected data flows; DAST verifies app execution of input in concrete context |
| BOLA/IDOR, role- or object-based authorization | Gray-box + manual/automated testing | Needs accounts, owned resources, and business expectations; automated scanners easily miss these |
| Flawed discount, payment, or state-transition logic | Gray-box, business-logic testing | Requires business rules and specific states, hard to infer from a vulnerability signature |
| Risks occurring only post-deploy or via reverse proxy | Black-box/gray-box + DAST | Source code may be right while wiring, ingress, proxy, env vars, or runtime middleware differ from expectations |
| Vulnerable third-party components | SCA/dependency scanning combined with runtime verification | A distinct testing layer; running only SAST or DAST does not adequately cover dependencies |

The table lists only **starting points**. Techniques can and usually should be combined: a SAST alert does not prove exploitability, and a DAST scan finding nothing does not confirm the system is safe.

## 6. Where Do Semgrep, CodeQL, and ZAP Fit?

| Tool | Primary role | Observed data | Typical output | Limitations to remember |
|---|---|---|---|---|
| **Semgrep** | SAST, rule-based code scanning and certain forms of data-flow analysis depending on rules/version | Source files in repository | Rule ID, path, line of code, risk description | Results depend on rules, language, and context; does not verify runtime |
| **CodeQL** | SAST based on code database and analysis queries (can include data flow) | Extracted/built code for supported languages | Alert or data path leading to sink | Must configure language, build, and query suite properly; does not replace business testing |
| **OWASP ZAP** | DAST for running web applications/APIs | URL, HTTP requests/responses, sessions, and scan configuration | Endpoint alerts, HTTP evidence, confidence level | Discovery scope and authentication determine coverage; does not automatically infer full authorization logic |

**Distinguishing ZAP modes:**

- **Passive scanning:** inspects and analyzes observed traffic without sending attack payloads to exploit vulnerabilities. Suitable for preliminary checks or baseline runs in pipelines.
- **Spider/crawl:** discovers URLs and flows, which generates requests; watch out for endpoints that mutate data.
- **Active scanning:** proactively sends test payloads and can alter state or generate load; run only when authorized, against agreed environments and scopes.

ZAP baseline is **not equivalent** to a full active scan. Flaws like BOLA must still have dedicated authorization tests with multiple identities and test data.

## 7. Reading, Verifying, and Handling Alerts

Regardless of perspective, a **finding** is a signal to investigate. Never equate "scanner reported an issue" with "confirmed vulnerability," nor equate "scanner reported nothing" with "zero risk."

Workflow for handling each finding:

1. **Define scope:** repository/commit, service, endpoint, environment, accounts, and scanned version.
2. **Read evidence:** Semgrep/CodeQL rules and data paths; ZAP HTTP requests/responses, parameter locations, session conditions, and confidence.
3. **Check trigger conditions:** is the code branch called; does external data reach the dangerous point; do controls already take effect; are test permissions accurate?
4. **Reproduce safely:** prefer unit/integration tests or staging, synthetic data, and test accounts; avoid destructive actions, overload, or scanning beyond authorized scope.
5. **Classify and handle:** confirmed issue (true positive), false positive, insufficient data (needs investigation), or risk acceptance with rationale and expiration; record the owner.
6. **Fix and regression test:** fix the root cause, add appropriate tests, re-run checks; record evidence that unauthorized behavior no longer exists.

### Commonly Confused Situations

- **SAST reports SQL injection even though the query uses safe parameters:** inspect the exact data path and how the query API is called; it may be a false positive or a rule that does not recognize a custom wrapper.
- **SAST does not report BOLA in the invoice example:** this could be a **false negative** or simply a risk category outside the active ruleset; no alert is not grounds to skip testing.
- **ZAP reports missing headers on a test endpoint:** verify which responses actually lack them, impact, whether headers are required by policy, and whether a proxy adds them in production.
- **DAST returns 200 when A calls B's invoice URL:** treat as an authorization flaw only after verifying the returned data actually belongs to B and A lacks permission under policy.
- **DAST returns 403:** proves that specific request was denied; does not prove every combination of endpoint, account, or ID is protected.

A concise report template should include: **finding ID**, timestamp/commit, endpoint or file/line, severity by impact and likelihood, sanitized reproduction steps, expected/actual results, verification status, assignee, and link to fix/tests. Avoid putting real tokens, cookies, customer data, or dangerous live payloads into public artifacts.

## 8. Integrating Checks into CI/CD

A useful pipeline stages checks appropriately. Fast, low-environment-dependency checks should run early; checks requiring a running application happen after deploying a candidate build to test/staging.

~~~mermaid
flowchart LR
    A["Developer / Pull Request"] --> B["Build, unit tests"]
    B --> C["SAST: Semgrep + CodeQL"]
    C --> D{"Meets policy threshold?"}
    D -- "No" --> E["Triage, fix, and rerun"]
    E --> A
    D -- "Yes" --> F["Deploy isolated staging"]
    F --> G["ZAP baseline / passive DAST"]
    G --> H["Gray-box tests: auth + permission matrix"]
    H --> I{"Risk handled?"}
    I -- "No" --> E
    I -- "Yes" --> J["Approve / release"]
~~~

| Timing | Check | Conditions for reliable results |
|---|---|---|
| During coding and pull request | Language-appropriate Semgrep rules, CodeQL code scanning | Scan correct branch/commit; relevant rules; successful build/extraction; review new findings |
| At build/release candidate | Unit/integration tests for validation and authorization | Tests cover risky branches, include negative cases and different resource owners |
| Once staging is deployed | ZAP passive/baseline, cookie/header/session checks | App ready; correct URL; scan only authorized scope; store reports |
| Integration testing or before major releases | Gray-box API tests with role matrix, controlled active scan if permitted | Isolated accounts/data; clear endpoint scope; ops aware of scan timing and limits |

Example calling Semgrep in a CI environment with CLI installed (depending on policy, you may swap curated rulesets for **auto** mode):

~~~bash
semgrep scan --config auto --json --output semgrep-results.json .
~~~

The command writes JSON results for artifact storage. With Semgrep CLI, configure the **job failure threshold** (such as **--error** and severity policy) according to selected rules; never treat any alert count as an absolute release blocker without triage.

With **CodeQL**, configure the code scanning workflow for the languages actually used, pick an appropriate query suite, ensure database creation/build succeeds, and surface alerts in pull request reviews. Action versions, build methods, and permissions to upload code scanning results depend on the current CI/GitHub platform; consult official documentation before locking deployment config.

Example ZAP baseline on a machine running Docker, **after staging is ready**, with **STAGING_URL** pointing to the authorized environment:

~~~bash
docker run --rm \
  -v "$(pwd)":/zap/wrk/:rw \
  -t ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py -t "$STAGING_URL" \
  -r zap-baseline.html -J zap-baseline.json
~~~

This example targets runners using Bash/Linux; volume mount paths need adjustment for other runners. Before running, validate that **STAGING_URL** is set and specifies only permitted hosts/paths. If authenticated pages must be scanned, configure context, authentication, and test accounts per ZAP documentation; protect secrets in the CI secret manager. Never run arbitrary active scans against production.

**Risk-based quality gate design:**

- Block SAST flaws with high confidence and severity above an agreed threshold, especially new findings in changed code; allow an exception process with justification and expiration.
- Separate **tool/scan failures** from "no vulnerabilities found": if the CodeQL database failed to build or ZAP could not reach staging, mark it an **incomplete check**, not PASS.
- Prioritize blocking failing authentication/authorization tests, as those represent verified business behavior.
- Record tool/ruleset versions, scan scope, report artifacts, and triage trails to compare across runs.
- Track **false positives**, **false negatives** caught by supplementary testing, and recurring flaws; refine rules/tests using data rather than just optimizing alert counts.

## 9. Which Box Should You Choose in Each Scenario?

**Scenario A — Pull request modifying an SQL query builder function.** You have source code and need fast feedback before merge: start with **white-box/SAST** (Semgrep, CodeQL) plus unit tests for boundary inputs. If suspicion remains, reproduce safely in a test environment.

**Scenario B — Testing a vendor application with only a test URL.** Choose **black-box/DAST** and assess permitted UI/API behavior; explicitly note limitations since code, config, and all endpoints are unseen.

**Scenario C — Multi-role API with OpenAPI and staff/admin accounts.** Choose **gray-box/targeted DAST** to test role–resource–action pairs; add SAST if the development team has the repository. Especially critical for BOLA, BFLA (Broken Function Level Authorization), and business flow bugs.

**Scenario D — Flaw occurs only after passing through a reverse proxy.** Rely on **DAST against the live deployment** to verify headers, redirects, sessions, and permissions; engineers with source access can investigate further via white-box to locate the root cause.

### Quick Decision Table

| First question | Starting direction |
|---|---|
| Have the repository and want early alerts on PRs? | White-box, SAST, and code-level tests |
| Have only a URL and want to observe live reality? | Black-box, DAST within authorized scope |
| Have accounts, API spec, and permission policies? | Gray-box, role-based behavioral testing |
| Have both code and staging? | Combine SAST + DAST; use internal context to narrow scope and verify |
| Need to evaluate data ownership logic? | Build negative tests with two subjects/resources first; do not rely solely on scanners |

## 10. Self-Check Your Understanding

**Question 1.** You run ZAP against staging after reading source code to identify risky endpoints. Is this SAST or DAST, and which box?

**Answer:** It is still **DAST** because it interacts with a running application; in terms of perspective, the tester holds internal knowledge so the process can be classified as **white-box with dynamic testing**, or gray-box if only partial code/context was provided.

**Question 2.** CodeQL reports no authorization flaws in the invoice API. Can the BOLA ticket be closed?

**Answer:** **No.** You must verify with ownership permission tests. SAST tools may lack queries modeling the exact business policy.

**Question 3.** ZAP baseline on staging shows no critical alerts. Can you conclude the application is safe and skip authorization tests?

**Answer:** **No.** Baseline primarily provides passive checks; role-, object-, and state-based flows require dedicated contextual tests and evidence.

## References

- [Semgrep Documentation](https://semgrep.dev/docs/) — how to run scans, configure rules, and handle findings.
- [CodeQL Documentation](https://codeql.github.com/docs/) — code scanning, queries, and data-flow analysis.
- [OWASP ZAP Documentation](https://www.zaproxy.org/docs/) — baseline scan, context, authentication, passive and active scanning.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — how to design and execute web application security tests.
- [OWASP API Security Top 10](https://owasp.org/API-Security/) — API risks such as Broken Object Level Authorization.

**Takeaway:** "box" describes **the tester's level of knowledge**; SAST/DAST describes **whether analysis is static or dynamic at runtime**. A sound DevSecOps strategy combines them by risk and proves outcomes with tests, data, scan scope, and repeatable evidence.
