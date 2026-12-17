# Understanding the Complementary Roles of IAST, RASP, and Manual Security Testing

## Lesson Objectives

In DevSecOps, **SAST (Static Application Security Testing)** analyzes source code or intermediate representations without running the application; **DAST (Dynamic Application Security Testing)** interacts with the running application from the outside. These two techniques form a strong foundation yet cannot answer every question: is a dangerous data path actually executed, can the application detect attacks by itself while operating, and does a business flow allow users to bypass permissions in ways automated tools miss?

Three complementary approaches address those gaps:

- **IAST (Interactive Application Security Testing):** gathers security evidence from *inside* the application while tests or real requests execute, typically via instrumentation/agent mechanisms.
- **RASP (Runtime Application Self-Protection):** monitors sensitive behavior *while the application operates*, able to alert or block certain suspicious behaviors according to policy.
- **Manual security testing:** specialists proactively form hypotheses, test scenarios, and evaluate impact using both technical and business context.

After this lesson, learners can explain where IAST, RASP, and manual testing complement SAST/DAST; select techniques by environment, risk type, and coverage; read and verify results; and integrate them into CI/CD without mistaking a detection tool for a vulnerability fix.

## 1. Looking at the Question Each Technique Answers

| Technique | Core question | Observation point | Typical outputs |
| --- | --- | --- | --- |
| **SAST** | Does source code contain structures or data flows with potential vulnerabilities? | Source code, bytecode, or static analysis results | Alerts linked to files, code lines, data flows |
| **DAST** | When sending external requests, what bugs does the running application expose? | HTTP/API interfaces and observable responses | Requests/responses, evidence of abnormal behavior |
| **IAST** | When a flow executes, which sensitive points in the app did data pass through? | Inside the instrumented process or runtime environment | Source → sink flows, stack traces, endpoints, and execution context (product-dependent) |
| **RASP** | At runtime, is there behavior requiring immediate detection or blocking inside the app? | Inside or adjacent to the application's runtime environment | Protection events, alerts, allow/block decisions |
| **Manual** | Can permissions, logic, operation sequences, or business context be abused to cause harm? | Multiple layers: UI, API, source code, design, authorization, workflows | Verified exploitation scenarios, impact, remediation advice |

A helpful distinction is: **SAST finds suspicious spots in code; DAST finds external manifestations; IAST supplies execution context; RASP adds runtime response; manual testers evaluate meaning and abuse potential**. Result sets can overlap, and no single technique guarantees finding every vulnerability.

## 2. IAST: Adding Evidence from Live Execution Flows

### 2.1. How Does IAST Work?

IAST typically uses an agent or instrumentation to observe a running application in a test environment. While API/UI test suites or human testers exercise a business flow, sensors can collect:

1. **Data source (source):** input arriving from HTTP parameters, headers, body, or other untrusted sources.
2. **Transformations:** data passing through processing, validation, normalization, encoding, type binding, etc.
3. **Sensitive usage point (sink):** database queries, OS commands, file access, template renderers, or other dangerous operations.
4. **Context:** API route, stack trace, code snippet, and safety checks observed by the tool.

For example, when a test calls a search API, IAST can see query parameter data entering a concatenated SQL statement. For tools supporting *taint tracking*, source → sink reports help developers isolate root causes faster than a lone abnormal HTTP response.

~~~mermaid
flowchart LR
    T["API/UI tests or manual actions"] --> A["Application running in test environment"]
    A --> I["IAST agent / instrumentation"]
    I --> E["Evidence: source → transform → sink"]
    E --> V["Verify and fix code"]
    V --> T
~~~

**Important condition:** IAST observes only execution paths that are triggered and within the tool's supported scope. If tests never traverse the password reset feature, you cannot assume that feature is safe just because the IAST report has zero findings. Some IAST tools analyze passively; others include active mechanisms. Never assume every tool tracks data, determines exploitability, or blocks requests the same way.

### 2.2. Where Does IAST Complement SAST and DAST?

- **For SAST:** IAST provides live path and runtime condition information during tests, helping prioritize static alerts and locate bugs. However, a SAST alert absent from IAST **does not mean** the alert is false; tests may simply not have triggered that code path.
- **For DAST:** DAST sees only inputs/outputs; IAST can add internal evidence such as which query function the data reached. Conversely, DAST inspects the application's external attack surface and remains useful when agents cannot be installed.
- **For functional tests:** existing integration and end-to-end tests are reused to trigger security flows. Test case quality, test data, role-based accounts, and endpoint coverage directly govern IAST's value.

**When to consider IAST:** the team controls the app and runtime environment; the language/framework ecosystem is supported by the tool; a solid integration/E2E suite exists; extra context is needed to triage SAST or DAST alerts. **When hard to apply:** third-party apps forbidding agents, sparse test coverage, or environments unable to meet agent setup/performance requirements.

### 2.3. Practice Reading an IAST Alert

Suppose an illustrative report contains:

~~~text
Finding: Potential SQL Injection
Entry point: GET /orders?order_id=...
Source: HTTP query parameter "order_id"
Sink: database.execute(...)
Evidence: user-controlled value reaches a dynamically built SQL statement
Observed during: integration test "view_order"
~~~

Read the report in sequence:

1. **Confirm scope:** which endpoint and build ran; which role did the test use; on which environment did the agent collect data?
2. **Trace source → sink:** is untrusted data genuinely concatenated into SQL syntax, or was it properly parameterized before calling the driver?
3. **Reproduce safely in tests:** use authorized test data, observe how the app handles malformed inputs; do not infer exploitability solely from the label "Potential."
4. **Fix the root cause:** use prepared/parameterized queries, verify record-level authorization, and add regression tests.
5. **Re-run:** verify the test path still executes and the alert resolves; cross-check with SAST/DAST if needed.

Note: stack traces, data paths, and test results are **supporting evidence** and do not automatically prove severity or business impact. Verification must tie back to live behavior.

## 3. RASP: Adding Detection and Response While the App Operates

### 3.1. What Does RASP Do?

RASP embeds monitoring and policy enforcement inside or right beside the application's execution context. Depending on product and configuration, it can recognize suspicious interactions at points such as command execution, SQL queries, template processing, or file access; then **log, alert, or block** an operation.

RASP differs from a WAF in observation placement. A **WAF** primarily inspects traffic traversing the network/HTTP layer ahead of the app; **RASP** can understand part of the internal execution context inside the app. RASP's actual protection scope still depends on language, framework, runtime version, instrumentation placement, configuration, and attack techniques; it does not automatically replace a WAF.

~~~mermaid
flowchart LR
    U["Request to application"] --> AP["Application processes"]
    AP --> H["Sensitive execution point"]
    H --> R{"RASP policy"}
    R -->|Allow| OK["Continue processing"]
    R -->|Alert| LOG["Log event and continue, if policy specifies"]
    R -->|Block| B["Deny action or request"]
    LOG --> MON["Monitor / triage"]
    B --> MON
~~~

RASP is valuable as a *defense-in-depth* layer when a system is live and teams need early detection/response against certain dangerous behaviors. Yet **blocking a request does not mean the vulnerability is gone from source code**. Durable remediation remains fixing code, configuration, design, or authorization and deploying tested patches.

### 3.2. What Do RASP Alerts Mean, and Not Mean?

For example, RASP logs an attempt to inject suspicious data into an SQL statement. This event may indicate a **detected attack attempt**, insufficient by itself to conclude a vulnerability is successfully exploitable. Conversely, having zero RASP alerts does not prove the system has no vulnerabilities: the behavior may not have occurred yet or may lie outside tool scope.

When analyzing a RASP event, separate:

- **Event type:** detected, logged, blocked, or merely flagged for investigation?
- **Context:** endpoint, timestamp, build version, requested action, correlation trace; handle personal data in logs per security policy.
- **Impact:** did it disrupt legitimate requests; did blocking break transactions or increase latency?
- **Resolution:** distinguish real attacks, misclassified valid behavior, and policy/config gaps; open a root-cause fix issue if a vulnerability exists.

### 3.3. Deploying RASP Safely

A practical rollout sequence:

1. **Check compatibility** of agent/runtime, CPU/memory overhead, latency, observability, and agent failure behavior.
2. **Start in monitor/detect mode** in test or staging; measure results on real business flows.
3. **Load test and regression test** across login, checkout, file upload, complex queries, batch processing, and error exceptions.
4. **Roll out gradually (canary)**, monitoring denial rates, false alerts, latency, 5xx errors, and customer support feedback.
5. **Enable blocking only for verified policies**, with assigned owners, monitoring channels, and rollback plans; continue evaluating after upgrades.
6. **Prioritize patching the application.** RASP reduces some operational risk during remediation, not an excuse to delay patches indefinitely.

Never automatically mark every RASP alert as a "confirmed vulnerability" or treat blocked request counts as the sole measure of security.

## 4. Manual Security Testing: Understanding Permissions and Business Logic

Tools can check known rules, yet usually fail to grasp "orders belong to the buyer," "branch managers approve only within limits," or "promo codes can be used only once." Manual testers draw on business and design understanding to uncover ways processes can be abused.

Risk categories typically requiring manual reasoning:

- **Object-level authorization (BOLA/IDOR):** a valid user attempts to access another user's resource by swapping IDs.
- **Function-level authorization:** can a read-only role invoke approve, cancel, or export APIs?
- **State logic:** can approval steps be skipped, discount codes reused, invalid state transitions triggered, or prices altered after confirmation?
- **Action chains:** multiple seemingly normal operations combining to escalate privilege or leak data.
- **Design assumptions:** rate limits, execution order, concurrency, and how the app trusts client-supplied data.

Manual testing is not strictly end-of-project pentesting. It also encompasses threat modeling, contextual security code review, exploratory testing, role-based permission testing, and verifying automated alerts. For safety, test strictly within **authorized assets, accounts, environments, and impact boundaries**.

### 4.1. Example: Order Viewing API

Suppose buyers A and B own separate orders. The endpoint looks like:

~~~http
GET /api/orders/481
Authorization: Bearer <token-of-user-A>
~~~

A functional test may only verify that A can view A's order. Manual security testing adds the case where **A tries to view an order belonging to B**, using authorized test data and access rights. The expected outcome is a policy-compliant denial (e.g., consistent HTTP 403 or 404) without returning B's order details. Simultaneously verify that A can still view A's own orders, avoiding mistaking a broken feature for a security fix.

This test requires the tester to understand **data ownership rules**; a DAST scanner seeing only HTTP cannot automatically know the ownership relationship between two accounts. SAST may spot missing ownership filters if rules are coded explicitly; IAST can record the executed query; yet proving BOLA typically demands multi-identity tests and concrete authorization expectations.

### 4.2. Verifiable Manual Testing Process

1. **Define scope and hypothesis:** assets, features, test accounts, expected permissions, and permitted data.
2. **Build a role – action – object matrix:** who can view/edit/delete/approve which resource, in which state?
3. **Test valid and invalid cases:** with at least two identities when testing ownership; record initial conditions and results.
4. **Minimize impact:** use synthetic data; avoid destructive operations, load spikes beyond agreement, or touching real user data.
5. **Write reproducible findings:** preconditions, abbreviated sanitized request/flow, actual versus expected, impact, likely root cause, and remediation.
6. **Retest and automate** where possible, especially authorization flaws, core business flows, and easily recurring regressions.

A manual finding is valuable when others can reproduce it within authorized scope and map it to an explicit business rule.

## 5. One Vulnerability, Five Perspectives

Examine the **intentionally insecure** Python snippet, strictly for analysis in documentation or test environments:

~~~python
def get_order(request, db):
    order_id = request.query["order_id"]
    sql = f"SELECT id, owner_id, total FROM orders WHERE id = '{order_id}'"
    return db.query_one(sql)
~~~

Two independent issues must be examined:

1. Request data is concatenated directly into SQL, creating **SQL injection** risk.
2. The query does not bind the order to the logged-in identity, creating **BOLA/IDOR** risk unless an equivalent authorization layer enforces it elsewhere.

| Technique | What it can detect or support in this example |
| --- | --- |
| **Semgrep/CodeQL (SAST)** | Alerts on SQL built via string interpolation, pointing where to review code; BOLA detection depends on rules and authorization awareness |
| **ZAP or other DAST** | Sends requests to test app and looks for SQL injection symptoms via responses; does not necessarily grasp ownership logic |
| **IAST** | When the endpoint is tested, traces data path from query parameter to SQL operation, providing runtime context |
| **RASP** | At runtime, may log/alert/block certain suspicious SQL operations if agent and policy support it |
| **Manual** | Uses accounts A/B and test orders to verify ownership rules; analyzes both SQL injection risk and privilege bypass |

One direction to fix is parameterized queries **and** ownership checks in the same handler path:

~~~python
def get_order(request, db, current_user):
    order_id = request.query["order_id"]
    sql = """
        SELECT id, owner_id, total
        FROM orders
        WHERE id = ? AND owner_id = ?
    """
    return db.query_one(sql, (order_id, current_user.id))
~~~

This is illustrative code: parameter syntax depends on the driver, and the app must still validate inputs, handle "not found" states, and enforce permissions on other actions. The fix must be paired with tests for **one's own order**, **another account's order**, and **malformed input**. Never use a RASP policy to substitute for these two code changes.

## 6. Choosing Techniques by Risk and Practical Conditions

| Situation | Priority and rationale |
| --- | --- |
| Every pull request changes source code | **SAST (Semgrep/CodeQL) + code review** for early feedback; add security tests based on risk |
| Staging deployment exists and HTTP/API surface needs observation | **DAST (e.g., ZAP)** to test externally within authorized scope |
| Reliable integration/E2E tests exist and an agent can be installed in test env | **IAST** runs alongside tests, adding execution-path evidence and aiding triage |
| Production app faces risks needing a runtime response layer | **RASP** after evaluating compatibility, performance, and false alerts; still maintain a code-fix plan |
| Transfers, refunds, authorization, approvals, multi-step logic | **Threat-model-based manual testing**, then turn reproducible cases into automation |
| Third-party app without source code or unable to attach agents | **DAST + scoped manual testing**; SAST/IAST may be unavailable |
| An automated alert causes debate over severity | **Manual verification**, using SAST code context, DAST behavior, and IAST/RASP evidence if present |

Selection must be grounded in **assets to protect, risk types, technical access, test coverage, and operational cost**. There is no rigid hierarchy like "IAST is better than DAST" or "RASP is better than SAST": they answer different questions.

## 7. Integrating Testing Layers Into CI/CD and Operations

A suitable layout for teams already using Semgrep, CodeQL, and ZAP:

~~~mermaid
flowchart TD
    PR["Pull request"] --> ST["SAST: Semgrep / CodeQL"]
    ST --> T["Build + unit/integration tests"]
    T --> STAGE["Deploy to staging environment"]
    STAGE --> E2E["E2E/API tests with IAST if suitable"]
    STAGE --> D["DAST: ZAP within authorized staging scope"]
    E2E --> TRIAGE["Correlate findings, verify, fix, and retest"]
    D --> TRIAGE
    TRIAGE --> G{"Meets release criteria?"}
    G -->|No| PR
    G -->|Yes| RELEASE["Controlled release"]
    RELEASE --> MON["Operational monitoring; RASP monitor/block per policy"]
    MAN["Manual testing by risk, major changes, periodically"] --> TRIAGE
~~~

**On pull requests:** SAST gives fast feedback on dangerous patterns and statically analyzable data flows. Alerts should tie to ownership, confidence, and suitable blocking rules; failing every build on every low-severity alert causes overload and mass ignoring.

**In staging:** use API/E2E tests to traverse core business paths. If using IAST, install the proper agent version and correlate outputs to builds/tests. Run ZAP in an authorized test environment, defining clear scope, accounts, and impact limits. Test login, authorization, and write operations with dedicated tests, since a single automated scan does not guarantee coverage of these flows.

**Before releasing high-risk changes:** manually test what scanners struggle to understand, especially tenant boundaries, roles, transaction states, and race conditions. Critical findings must be verified, fixed, and retested; exceptions/acceptances must be documented with owner and expiration per organizational policy.

**In production:** monitor security events and, if using RASP, evaluate behavior on live traffic. Blocking decisions directly affect availability; therefore maintain monitoring, performance metrics, false-block handling, and rollback. Do not run impactful active scans against production outside authorized scope.

### 7.1. Tying Results to the Same Release

A useful finding record should include the following fields when provided by tools:

| Field | Purpose |
| --- | --- |
| Repository, commit/build, environment, timestamp | Know exactly which version results belong to |
| Tool/technique type and rule ID | Understand how the alert was generated |
| Code path, endpoint, source/sink, or sanitized request/response | Reproduce and locate root cause |
| Test/role conditions, relevant coverage level | Avoid over-inferring from "zero alerts" |
| Triage status and owner | Track remediation and avoid double counting |
| Issue link, fix, regression tests, and retest evidence | Prove the finding was resolved |

Never push tokens, passwords, cookies, personal data, or sensitive customer content into CI artifacts, IAST logs, or RASP alerts. Evidence data must be minimized and access-controlled.

### 7.2. Triaging and Handling False Positives

A minimal triage workflow:

1. **Deduplicate alerts sharing root cause:** the same code spot/endpoint and defect condition may be surfaced by SAST, DAST, IAST, or testers.
2. **Verify validity:** does the alert match the right build, reachable path, permissions, and configuration? Use execution evidence if available, but never dismiss a SAST alert solely because IAST has not hit that branch.
3. **Distinguish statuses:** *confirmed*, *needs investigation* (insufficient evidence), *false positive* (evidence proves not a vulnerability), *accepted risk* (real risk approved via process), *fixed* (remediated and retested).
4. **Fix root cause, add regression tests**, and set remediation deadlines matching actual impact.
5. **If suppressing a false positive:** tightly scope the suppression, document rationale, assign an owner and review date; avoid disabling an entire rule group when only one finding is false.

Example: SAST flags a user-input variable appearing before an SQL query. The inspector sees the code actually uses a prepared statement and data always passes via binding parameters, so the corresponding alert can be classified as a false positive **once the flow to the sink is verified**. Conversely, seeing no abnormal response in a single DAST scan is insufficient evidence to close a SAST alert on an untested code path.

### 7.3. What to Measure?

Do not count only total alerts or RASP-blocked requests. Also track:

- **Test coverage:** critical API routes, roles, and business flows executed; especially those observed by IAST.
- **Handling capability:** verification time, fix time, percentage of findings retested, recurring bugs.
- **Alert quality:** duplicate count, verified false positive rate, usefulness of evidence.
- **RASP operational impact:** false blocks, latency, introduced errors, event volume, response time, and rollback readiness.
- **Manual testing:** how many permission boundaries and business flows have test matrices, test/issue outcomes, and matching regression tests.

Test coverage does not equal "all-vulnerability coverage"; low alert rates also do not automatically prove an application is secure.

## 8. Misconceptions to Avoid

| Common misconception | Accurate understanding |
| --- | --- |
| "IAST reported no bugs, so all code is safe." | IAST depends on triggered execution paths and tool-supported scope. |
| "IAST replaces SAST or DAST." | IAST adds runtime context; SAST still scans unexecuted code and DAST still inspects from outside. |
| "RASP blocked an attack, so the vulnerability is gone." | RASP is an operational defense layer; root causes in the app must still be fixed. |
| "Every RASP event is an exploited vulnerability." | Distinguish attack probes, blocked attempts, false alerts, and real impact. |
| "Scanners will automatically catch all authorization bugs." | Most permission and business-logic issues need role-based data, permission models, and manual verification. |
| "Zero findings after a scan means zero risk." | Conclusions hold only within tested scope, version, accounts, and flows. |
| "False positive and accepted risk are the same." | False positive is an inaccurate alert after verification; accepted risk is a real risk intentionally accepted. |

## 9. Self-Check Case Studies

**Scenario A.** A Java API runs daily integration tests. The team wants to know whether untrusted input reaches an SQL execution function while tests run. Agent installation is permitted in staging.  
**Suggested choice:** IAST paired with integration tests, alongside SAST to inspect code and DAST to verify external behavior. Ensure tests trigger the relevant APIs.

**Scenario B.** A live system has alerts regarding dangerous input behavior; patching must go through testing workflows. The team wants greater visibility and partial runtime risk reduction during remediation.  
**Suggested choice:** consider RASP in monitor mode first, assess compatibility/performance, and enable controlled blocking only after verification; still prioritize fixing root causes and retesting.

**Scenario C.** A regular user can submit a transaction approval request belonging to another department by changing the transaction ID, yet scanners only see HTTP 200 on standard cases.  
**Suggested choice:** manual testing with a permission matrix and two test accounts; evaluate responses, impact, and regression tests for authorization conditions. SAST/IAST can add context but do not replace verifying business rules.

**Scenario D.** The team receives a SAST alert in a rarely executed function. Neither IAST nor DAST currently detects anything.  
**Suggested action:** inspect the data path and trigger conditions in code, build controlled tests if suitable, then verify. Do not mark false positive merely because the two runtime tools have not hit that function.

## Takeaway

IAST illuminates **data paths and context during test execution**; RASP provides **monitoring and potential reaction while the app runs**; manual testing **verifies abuse potential and business rules**. In a DevSecOps workflow built on SAST and DAST, coordinating these three techniques according to risk, coverage, and testing access yields stronger evidence and layered defense. The ultimate goal remains **accurate detection, verifiable evidence, root-cause fixes, and retesting**.
