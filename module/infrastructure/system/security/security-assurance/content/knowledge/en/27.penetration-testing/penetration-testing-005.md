# White-box Penetration Testing: Penetration Testing with Internal Knowledge

## 1. Overview and Objectives

**White-box penetration testing** is a testing methodology in which the tester is provided with internal information appropriate to the authorized scope: source code, architectural design, configurations, data flows, authorization rules, test accounts, and sometimes logs or a test environment with server-side observability.

Internal information is used to form **hypotheses about how a security control might be bypassed**, determine where to test, and verify those hypotheses through actual behavior. Reading a suspicious piece of code is not sufficient to conclude that an exploitable vulnerability exists: the tester must also cross-check the deployed version, controls at other layers, execution conditions, and observed evidence.

In the **Penetration testing** chapter of the **SECURITY_SECURITY_ASSURANCE** module, this approach supports the goal of evidence-based assessment showing that a system meets its security objectives—from risk analysis, requirements, and security controls to testing, auditing, remediation, and retesting. Results must be traceable from **requirement → test → evidence → conclusion → remediation → retest**.

After this lesson, learners can:

1. Explain how white-box testing differs from gray-box and black-box testing in terms of information depth and conclusion boundaries.
2. Define scope, rules of engagement (RoE), and readiness prerequisites before testing.
3. Use code, architecture, threat models, and configurations to design targeted tests.
4. Verify an authorization issue using test accounts, data fixtures, and control tests.
5. Document findings with root cause, impact, reproducible evidence, and retest steps.
6. Distinguish when a result is a true positive, false positive, or inconclusive.

## 2. Comparing Black-box, Gray-box, and White-box

The three approaches differ primarily in the **depth of information permitted for use**, rather than one approach always being better than the other two.

| Criterion | Black-box | Gray-box | White-box |
|---|---|---|---|
| Information known to tester | Little or no internal information | Partial, such as test accounts or API spec | Source code, design, configuration, business flows, and logs within scope |
| Approach | Explore from permitted interfaces/entry points | Combine test access with partial system understanding | Build hypotheses from internal details, then verify by runtime testing |
| Strengths | Clear observation of the external attack surface | Effective for role-based and API authorization | Discovers hidden paths, edge branches, root causes, and controls |
| Limitations | May miss deep functionality | Lacks full code or deployment conditions | Prone to bias from trusting design docs; code may differ from running build |
| Example | Testing a public endpoint | User A attempts to access User B's data | Reading service/repository code, finding a missing authorization branch, then testing A/B |

**White-box is not synonymous with SAST.** SAST analyzes code without running the application. White-box pentesting may use SAST and code review for guidance, but it must still verify exploitability conditions or control behavior on an authorized system. Conversely, results from a staging pentest do not automatically prove production posture if the two environments differ.

## 3. Required Information and Access

The system owner should grant **sufficient conditions for verification**, rather than defaulting to full admin privileges or production secrets.

| Information Source | Purpose | Key Considerations |
|---|---|---|
| Source code and dependencies | Trace entry points, sources, sinks, and controls | Pin the commit, branch, and repository scope |
| Architecture diagram / data flow diagram | Understand components and trust boundaries | Reconcile against the actually deployed system |
| Threat model, risk register, and security requirements | Identify assets, risks, and expected behavior | Clarify ambiguous requirements before testing |
| API specification / route inventory | Build endpoint, method, and state coverage | Documentation may omit new routes |
| Role- and tenant-scoped accounts | Create positive/negative authorization controls | Use test accounts with synthetic data |
| Security and deployment configuration | Inspect policies, middleware, gateway, WAF, TLS | Do not leak secrets, tokens, or private keys |
| Scoped logs, traces, and metrics | Correlate execution branches and response causes | Protect PII; use correlation IDs |
| Authorized staging/lab environment | Verify runtime and business workflow scenarios | Document differences compared to production |

For example, when assessing an object-level authorization flaw, a useful information package may consist merely of the code, roles A/B, fixtures with clear ownership, the build version, and request-ID-scoped logs. Having a real admin account without control-group data generally does **not** make results more reliable.

### Distinguishing White-box from Insider Threat

A tester who knows the internal design does **not necessarily** hold employee system privileges. In a risk model, clearly specify what the assumed attacker knows, what accounts they hold, and which entry points they have. When assessing an external actor, do not assume that actor possesses internal credentials merely because the tester was given credentials to understand the control flow.

## 4. Scope, Authorization, and Rules of Engagement

All activities must fall within the scope authorized by the system owner. Having permission to read source code does not imply permission to test arbitrary hosts, accounts, tenants, or integrated services.

An **RoE** document should include:

1. **In-scope assets:** services, hosts, APIs, repositories, environments, builds, and tenants.
2. **Assessment objectives:** security requirements, threat scenarios, priority data, and priority flows.
3. **Permitted activities:** level of automated scanning, account switching, input and authorization checks, test data, logs.
4. **Restricted activities:** data destruction, disruptive load generation, accessing real customer data, testing third-party partners, pivoting out of scope.
5. **Safety conditions:** execution window, traffic limits, state restoration procedures, stop criteria.
6. **Points of contact:** system owner, AppSec, operations, escalation channel for critical findings.
7. **Artifact protection:** storage location, access controls, data redaction requirements, and retention period.
8. **Deliverable criteria:** report format, evidence, approvers, retesting, and conclusion boundaries.

Prefer an **isolated staging environment** with security configurations equivalent to the components under test, synthetic accounts/fixtures, and reversible actions. When production observation is unavoidable, scope, permitted features, and impact limits must be defined separately.

Do not use readable source code or configurations to infer permission to use production tokens. Every credential supporting testing should follow least privilege, be time-bound, and be auditable.

## 5. White-box Process: From Hypothesis to Evidence

A structured process prevents white-box testing from turning into fragmented code reading or unfocused scanner runs.

```mermaid
flowchart TD
    A["Scope, RoE, security objectives"] --> B["Read architecture, code, config, threat model"]
    B --> C["Identify trust boundaries and hypotheses"]
    C --> D["Design tests, fixtures, positive/negative controls"]
    D --> E["Execute in authorized environment"]
    E --> F["Collect responses, state, logs, and traces"]
    F --> G{"Is evidence sufficient to conclude?"}
    G -->|Not yet| H["Add tests or mark inconclusive"]
    H --> F
    G -->|Yes| I["Triage, assess impact, and report"]
    I --> J["Fix issue or authorized risk decision"]
    J --> K["Retest on specific build"]
    K --> L["Store evidence and update assurance"]
```

### Step 1: Select Controls and Assets to Protect

Start from a risk meaningful to the service. For example, "customers must not view another customer's orders" is more concrete than the generic goal "secure access control." Translate that objective into a testable **security assertion**: "User B does not receive order contents belonging to User A when calling any order-read route listed in scope."

Perform the mapping:

| Risk | Security Control / Expected Behavior | Proposed Test |
|---|---|---|
| Cross-tenant data exposure | Every data query must be restricted by permission and tenant | Tenant B user accesses Tenant A's object |
| SQL query altered by input | Input values are bound via parameters | Trace input to DB sink; test with fixtures and appropriate logs |
| Unauthorized access to admin functions | Sensitive functions enforce server-side role checks | Regular user calls listed admin API |
| Invalid business state transitions | Domain invariants are enforced in the service layer | Attempt invalid state transitions on test data |
| Sensitive information in logs | Secrets and PII are not logged against policy | Observe logs using test data and sensitive fields |

### Step 2: Trace Execution Flows in Code

For each critical flow, trace from the **entry point** through control layers to the **side effect**:

```text
HTTP route / message consumer
    ↓
Client- or partner-supplied input
    ↓
Authentication context and tenant/role
    ↓
Authorization / validation / domain policy
    ↓
Service → repository → database / external service
    ↓
Response, event, file, or transaction state
```

Mark key points:

- **Source:** inputs from query/path/body/headers, claims/tokens, messages, filenames, and URLs.
- **Trust boundary:** transition from user input to sensitive operations, between tenants, or between services.
- **Control:** authentication, authorization, validation, parameterization, output encoding, resource limits, and transaction checks.
- **Sink/side effect:** DB queries, state mutations, file access, outbound requests, sending notifications, or writing logs.
- **Divergent branches:** fallbacks, error handlers, asynchronous flows, legacy endpoints, feature flags, missing-data cases.

A `findById(id)` call without an owner check may raise suspicion of BOLA/IDOR, but you must check whether policy is enforced in middleware, controller, service, repository, or database. Then design a test to **verify actual behavior**, rather than labeling it a vulnerability from a single line of code.

### Step 3: Design an Actor × Resource × Operation × State Matrix

| Actor | Resource | Operation | Expected |
|---|---|---|---|
| User A | Order owned by A | Read | Allowed |
| User B | Order owned by A | Read | No data returned |
| User B | Order owned by A | Update | No side effect |
| Guest | Order owned by A | Read | Denied |
| Authorized Support | Order owned by A | Read | Per policy and audited |
| User A | Locked order | Update | Blocked by state check |

Internal knowledge helps select high-risk combinations. However, evidence is only valid when the tester verifies roles, login sessions, ownership, test data, and pre/post states, avoiding confusion caused by mocks or expired sessions.

### Step 4: Execute, Observe, and Correlate

Run tests at the permitted level, recording **expected vs actual**—not just HTTP status codes. When possible, attach a secret-free correlation ID to requests and cross-check processing logs. For asynchronous systems, inspect the final state of workers/queues; HTTP 202 only indicates the request was accepted for processing, not that the task succeeded or failed securely.

### Step 5: Triage and Post-Fix Verification

Clearly classify as **true positive, false positive, or inconclusive**. If a real risk is accepted, record a separate formal approval decision. After remediation, retest on the new build and also verify the legitimate success path to avoid fixing a flaw by breaking functionality.

## 6. Frequently Prioritized Testing Categories

| Category | How Source Code / Context Helps | Evidence to Inspect |
|---|---|---|
| Authentication and session | Locate token issuance, verification, refresh, and revocation | Invalid/expired tokens rejected; sessions handled properly |
| Authorization / BOLA / IDOR | Identify object IDs, owners, tenants, and permission checks | Unauthorized user cannot read/modify object |
| Injection | Trace input to query/template/command sinks | Verify parameterization, input handling, and control-group behavior |
| XSS / output encoding | Follow data to HTML/JS/DOM sinks | Rendering context, DOM runtime, and execution conditions |
| SSRF / outbound requests | Identify input URLs, allowlists, proxy policies | Canaries and endpoints strictly within authorized test infrastructure |
| File upload and path handling | Inspect canonicalization, storage, and access permissions | Test files isolated; no out-of-scope access |
| Business logic | Identify states, invariants, and idempotency | Test behavior on synthetic data; verify final state |
| Config and secrets | Review security headers, policies, service account permissions | Cross-check actual configuration at authorized entry points |
| Async tasks | Trace queues, callbacks, and retries | Correlation IDs, logs, and final processing state |

Tools can assist with reading code, finding patterns, and collecting traces, but pentest conclusions still require technical reasoning tied to context and evidence. A scanner reporting "0 findings" when it failed to enter authenticated flows cannot prove controls passed.

## 7. Java/Spring Example: Code-Informed BOLA Testing

### 7.1. Context and Hypothesis

In an authorized staging environment, two accounts exist:

- `ACCOUNT_A` owns order `ORDER_731`.
- `ACCOUNT_B` does not own that order and holds no support/admin role.
- Security requirement `SEC-AUTHZ-07`: regular users may only read their own orders.
- API under test: `GET /api/orders/{id}`.

The tester is provided with an abridged code snippet:

```java
@RestController
@RequestMapping("/api/orders")
class OrderController {
    private final OrderRepository orderRepository;

    OrderController(OrderRepository orderRepository) {
        this.orderRepository = orderRepository;
    }

    @GetMapping("/{id}")
    OrderDto get(@PathVariable Long id) {
        Order order = orderRepository.findById(id)
            .orElseThrow(() ->
                new ResponseStatusException(HttpStatus.NOT_FOUND));
        return OrderDto.from(order);
    }
}
```

This is **illustrative code with imports and configuration omitted**. The method looks up by ID while the snippet shows no owner check. Hypothesis: if other layers do not enforce policy, B may be able to read A's object. The tester must examine security filters, method-level authorization, service policies, and query logic before selecting tests.

### 7.2. Positive Control: Owner Access

```http
GET /api/orders/731 HTTP/1.1
Host: staging.example.test
Authorization: Bearer [ACCOUNT_A_TOKEN_REDACTED]
X-Request-ID: wb-authz-a-01
```

Illustrative response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
X-Request-ID: wb-authz-a-01

{"id":731,"owner":"ACCOUNT_A","total":125000}
```

This result confirms the route, session, and fixture A are working; if A cannot access it either, B being denied does not prove owner-based authorization.

### 7.3. Negative Control: Another Account Accesses the Resource

Keep the same resource ID, route, and method; substitute B's valid token:

```http
GET /api/orders/731 HTTP/1.1
Host: staging.example.test
Authorization: Bearer [ACCOUNT_B_TOKEN_REDACTED]
X-Request-ID: wb-authz-b-01
```

Suppose the response is:

```http
HTTP/1.1 200 OK
Content-Type: application/json
X-Request-ID: wb-authz-b-01

{"id":731,"owner":"ACCOUNT_A","total":125000}
```

If it is verified that B is an unauthorized user, the order belongs to A, the response is real data from the endpoint, and no valid exception policy applies, this is a **true positive for unauthorized object read**. Also check logs using the request ID to verify the service actually processed the request, avoiding confusion with cached responses or hardcoded mocks.

**Do not conclude from HTTP 200 alone:** the body may be empty, contain an error message, or return a login page. Likewise, do not conclude safety from HTTP 403 alone if the response came from a WAF, wrong endpoint, or expired session.

### 7.4. Root-Cause Tracing and Remediation Direction

In this example, suppose no authorization is confirmed in other layers. The root cause may be querying solely by ID without binding to the principal/owner. One remediation approach:

```java
interface OrderRepository extends JpaRepository<Order, Long> {
    Optional<Order> findByIdAndOwnerId(Long id, Long ownerId);
}

@Service
class OrderService {
    private final OrderRepository orders;

    OrderService(OrderRepository orders) {
        this.orders = orders;
    }

    OrderDto getForOwner(Long orderId, Long authenticatedOwnerId) {
        Order order = orders.findByIdAndOwnerId(
                orderId, authenticatedOwnerId)
            .orElseThrow(() ->
                new ResponseStatusException(HttpStatus.NOT_FOUND));
        return OrderDto.from(order);
    }
}
```

The `authenticatedOwnerId` parameter **must be mapped from the server-side authenticated principal**, never trusting an ID passed by the client in the path, query, or body. For multi-tenant systems, support roles, or delegated access, policy must evaluate tenant, operation, and business conditions as well. Returning 403 or 404 depends on the API contract, provided no unauthorized data is disclosed.

### 7.5. Retest After Fix

| Test | Expected After Fix | Purpose |
|---|---|---|
| A reads ORDER_731 | Succeeds, returns A's data | Does not break legitimate functionality |
| B reads ORDER_731 | Denied, no content disclosed | Verifies owner-based control |
| Guest reads ORDER_731 | Denied | Verifies authentication control |
| B updates A's order, if route is in scope | No state change | Verifies side effects |
| A reads another order of their own | Succeeds per policy | Detects regressions |

Link the initial finding to the ticket/PR, fix commit, retest build, new requests/responses, and logs. Conclude only "remediated for the tested routes, roles, and conditions on build X," avoiding overgeneralization across all API authorization.

## 8. Short Example: Tracing SQL Injection from Source to Runtime

One advantage of white-box testing is knowing where input travels before reaching a sensitive operation. Suppose you read Java code:

```java
String sql = "SELECT id FROM users WHERE email = '" + email + "'";
return jdbcTemplate.queryForList(sql, Long.class);
```

If `email` originates from an HTTP request, string concatenation creates a **SQL injection** hypothesis. The tester must check whether validation, query wrappers, or build conditions affect the execution path; then test the application with benign test inputs, appropriate controls, and logs/query traces where permitted. Destructive deletions or altering production data are unnecessary to verify the flaw.

One remediation is a parameterized query:

```java
return jdbcTemplate.queryForList(
    "SELECT id FROM users WHERE email = ?",
    Long.class,
    email
);
```

Parameterization separates **values** from **query syntax**. For dynamic SQL involving table names, column names, or `ORDER BY`, value bind parameters do not handle identifier selection; a server-managed allowlist is required. After fixing, rerun tests on the new build and verify legitimate flows still return correct results.

**Key takeaway:** source code helps locate potential root causes and propose targeted fixes; runtime results, build verification, control tests, and logs confirm whether the vulnerability exists and whether the fix works.

## 9. Classifying Findings and Assessing Risk

White-box testing exposes more suspicious-looking code branches than interface-level testing. Do not automatically convert every suspicious snippet into a confirmed finding.

| Classification | When Applied | Next Action |
|---|---|---|
| **True positive** | Vulnerability conditions are verified | Assess impact, file ticket, remediate, and retest |
| **False positive** | Evidence shows the alert hypothesis does not hold in scope | Record rationale, review, add narrow suppression if needed |
| **Inconclusive** | Missing test session, logs, reproduction conditions, or conflicting results | Add tests; do not force into TP or FP |
| **Not applicable** | Control/test does not apply to the defined asset/build | Document policy and scope |
| **Accepted risk** | Real risk formally approved by an authorized authority | Retain technical conclusion, record compensating controls and review deadline |
| **Verified fixed** | Fix implemented and retest passed on specific build | Store before/after evidence and regression coverage |

**Severity differs from confidence:** a finding may have high potential impact while evidence remains weak. Conversely, a minor issue may be verified with high certainty. Remediation priority depends on data/operational impact, exploitability within the threat model, required privileges, blast radius, and mitigating controls.

Assumptions must be stated explicitly. For example, if User B must hold a special secondary role to trigger the flaw, that condition affects risk rating. Merely seeing an authorization method exist in code is insufficient to claim protection is enforced across all routes.

### Cases That Must Remain Inconclusive

- Source code was read without verifying whether that code is in the running build.
- Endpoint requires a business state not yet created in test data.
- Requests were blocked by a WAF or rate limiter before reaching the target backend.
- Two independent accounts/tenants were unavailable to test object-level access.
- Scanner failed to log in, crawling failed, logs were insufficient, or responses were non-deterministic.
- A single attempt failed while code, configuration, and runtime signals have not been consistently reconciled.

Do not conclude "the system is secure" from an unsuccessful test attempt. Record missing conditions, untested scope, and steps needed to gather evidence.

## 10. Writing Verifiable White-box Pentest Reports

Reports must be actionable for developers, product owners, AppSec, and auditors. Someone who did not run the test must still understand **where the flaw is, why it matters, how to reproduce it, and what proves the fix works**.

### 10.1. Minimum Information per Finding

| Field | Questions to Answer |
|---|---|
| ID, title, and vulnerability type | What is the finding, and which security control does it relate to? |
| Asset, scope, and build | Which service, endpoint, environment, and code/config version? |
| Hypothesis and code context | Relevant files, functions, data flows, and trust boundaries |
| Preconditions | Accounts, roles, fixture ownership, feature flags, state |
| Test steps | Requests/responses, test data, positive and negative controls |
| Expected vs actual | What behavior does policy require, and what actually happened? |
| Independent evidence | Logs, correlation IDs, traces, screenshots/DOM when helpful |
| Impact and limitations | Affected assets, required privileges, what was not verified |
| Classification and decision | TP/FP/inconclusive, severity, owner, reviewer, exception approvals |
| Remediation and retest | Ticket/PR/commit, new build, before/after results |

### 10.2. Example Finding Record

```yaml
finding_id: PT-WB-AUTHZ-005
title: "Another account can read unauthorized orders"
test_type: white-box-penetration-testing
control: SEC-AUTHZ-07
scope:
  service: order-api
  environment: staging
  build: commit-example-abc123
  endpoint: "GET /api/orders/731"
  requester: ACCOUNT_B
  resource_owner: ACCOUNT_A
code_context:
  file: src/main/java/example/OrderController.java
  method: get
  observation: "Repository lookup by ID is not scoped by owner"
expected: "B does not receive contents of order 731"
observed: "B receives contents of A's order from API"
evidence:
  - redacted/owner-request-response.http
  - redacted/other-user-request-response.http
  - redacted/order-ownership-fixture.json
  - redacted/correlation-logs.txt
triage:
  classification: true_positive
  severity: "assessed per organizational policy"
  reviewer: "AppSec reviewer"
tracking:
  ticket: SEC-EXAMPLE-205
  retest_build: pending
```

The sample above is entirely **fictitious**. Real report values must originate from actual testing, not pre-filled TP status, severity, or logs just to complete the template.

### 10.3. Evidence Traceability

An example traceability chain:

```text
Risk: cross-customer data exposure
  → Requirement: SEC-AUTHZ-07
  → Test case: ACCOUNT_A / ACCOUNT_B accessing ORDER_731
  → White-box hypothesis: query missing owner condition
  → Observation: request, response, fixture, logs
  → Finding: PT-WB-AUTHZ-005
  → Fix ticket / PR / commit
  → Retest: new build, A allowed and B denied
  → Assurance decision: resolved within tested scope
```

Evidence should only be shared after redacting session cookies, access tokens, secrets, PII, and sensitive data. Originals may be stored in an appropriately access-controlled repository per policy, while sanitized copies are provided to reviewers. When redacting IDs, preserve actor/resource relationships using consistent labels such as `ACCOUNT_A`, `ACCOUNT_B`, and `ORDER_731`.

A standalone screenshot or scanner alert carries less value than an evidence bundle containing requests, roles, build, data state, and actual results. If using checksums/hashes, store reference values in tamper-protected storage to detect artifact modification; a hash alone does not prove who created the evidence.

## 11. From White-box Pentesting to CI/CD Controls

Pentest results should be converted into lessons learned and regression tests to prevent recurrence. Follow this sequence:

1. **Create finding:** include risk/control ID, code context, and reproducible test case.
2. **Assign ownership:** identify the fixer, security reviewer, and priority policy.
3. **Fix root cause:** in the BOLA example, place authorization in server/service/query layers and ensure policy covers all paths.
4. **Create automated tests:** positive/negative controls for defined roles and states.
5. **Run in CI:** build, unit/integration tests, SAST, dependency checks, and dynamic jobs appropriate for resources.
6. **Independent retest:** verify the original test case on the new build; check side effects and normal functionality.
7. **Track limitations:** document uncovered routes/roles, valid exceptions, and review schedules.

For example, an automated integration-level authorization check can set up two test principals, fixture an order belonging to A, and assert that B does not receive A's data. Frameworks and principal creation depend on the project; what matters is that the **server determines permissions from the authenticated identity** and tests compare behavior across multiple actors.

White-box pentesting does not replace code review, SAST, SCA, DAST, or configuration checks. These activities inspect different layers and scenarios; the assurance team should combine them around shared requirements and risks.

## 12. Measuring Testing Program Quality

Counting discovered vulnerabilities is insufficient to measure quality. Track **coverage, evidence reliability, and remediation progress** as well.

| Metric | How Measured | Notes |
|---|---|---|
| Control coverage | Prioritized security requirements with tests and evidence / total in scope | State scope and untested controls |
| Role/tenant/state coverage | Executed combinations / agreed risk combinations | Do not just count URLs |
| Evidenced findings | Share of findings with code context, preconditions, requests/responses, triage | Do not turn raw alerts into confirmed findings |
| Time to successful retest | From TP confirmation to passing retest | Separate by severity and blocking reasons |
| Reopen rate | Closed findings rediscovered due to incomplete fixes | Distinguish code regressions from environment differences |
| Accountable exceptions | FPs and accepted risks with owner, rationale, and review expiry | Avoid indefinite suppressions |
| Inconclusive results | Count of inconclusive items due to missing fixtures, sessions, logs, environments | Do not force into TP or FP to polish dashboards |

For example, reporting "12/15 critical security requirements have test evidence on staging build X, while three remain unverified due to missing roles or async flows" helps reviewers understand **remaining gaps** far better than "500 requests executed."

## 13. Coordinating with Security Assurance and Audits

A high-quality white-box pentest answers:

- Which security requirements were tested? Do observed results match expected behavior?
- Which parts of the code/architecture did the hypothesis come from, and was that code verified to be in the deployed build?
- Is there enough information for others to reproduce the test, including actor, permissions, fixtures, and state?
- Are any risks accepted? Who approved them, under what conditions, and until when?
- Which fixes were deployed and retested on which build?
- What remains untested, and how does it affect the overall conclusion?

The conclusion of a single test applies only to the verified **asset + endpoint/flow + actor + build + environment + state**. Making a system-wide assurance decision requires combining multiple tests, controls, and activities such as threat modeling, SAST, SCA, DAST, manual testing, configuration audits, and risk management.

**Example of accurate phrasing:** "Unauthorized order access was remediated on staging build def456 for the tested endpoints and roles; update/delete operations and other tenants still require testing before concluding on overall order authorization."

### When Should White-box Pentesting Be Performed?

Prioritize during significant changes or risks: new system designs, trust boundary changes, adding roles/tenants, partner integrations, authentication/authorization changes, sensitive data processing deployments, post-incident, before major releases, or after critical findings. Periodic pentest schedules should be driven by a risk-based policy; when fixes are made, retesting should cover the exact finding scope and related paths.

## 14. Practice Exercise

**Scenario:** You are on the AppSec team testing a Java/Spring service in staging. You are given source code, regular-role accounts A/B, order fixtures, the build ID, and access to redacted logs.

### Tasks

1. Write a security requirement for order authorization and identify the asset, threat actor, and trust boundary.
2. Trace the controller → service → repository path; locate code points potentially missing authorization.
3. Design a hypothesis, positive control, negative control, and required preconditions.
4. Verify accounts, ownership, and build; execute tests with synthetic data within the RoE.
5. Record HTTP responses, bodies, correlation IDs, code context, expected/actual, and scope.
6. Classify the finding as TP, FP, or inconclusive; write a rationale tied to evidence.
7. Propose a server-side fix ensuring client-supplied owner IDs are not trusted.
8. Design a retest verifying A is allowed, B is denied, and no side effects occur.
9. Establish traceability from requirement to ticket, PR/commit, and retest.

### Submission Worksheet

```markdown
Security requirement / control:
Asset / threat model:
Authorized scope / RoE:
Source commit / deployed build:
Actor roles / resource ownership:
Entry point and trust boundary:
Source code observation:
Hypothesis and preconditions:
Expected behavior:
Positive control:
Negative control:
Observed behavior and evidence references:
Classification and rationale:
Risk severity assumptions:
Remediation proposal:
Retest criteria:
Untested routes / states / roles:
Reviewer:
```

**Completion criteria:** reasoning distinguishes hypotheses from source code from post-test conclusions; includes proper role and ownership controls; protects data/credentials; proves actual differs from expected with verifiable evidence; defines retest conditions; and avoids generalizing results beyond scope.

## 15. Common Pitfalls

| Pitfall | Consequence | How to Avoid |
|---|---|---|
| Having code and assuming permission to scan any host | Unauthorized testing and potential incidents | Finalize RoE by asset, time window, and actions |
| Reading code and treating it as a finished pentest | Runtime, exploitability, and build unverified | Run safe controlled tests where authorized |
| Blindly trusting design docs or annotations | Misses runtime configs, routes, and active policies | Reconcile code against deployed version and traces |
| Testing with only one account | Fails to evaluate horizontal access between users | Use at least A/B and ownership fixtures |
| Treating HTTP 200 as BOLA | Body might be empty or an error page | Inspect body, principal, ownership, and side effects |
| Treating HTTP 403 as completely safe | May be WAF block or request never reached route | Check conditions and logs if permitted |
| Ignoring asynchronous routes | HTTP success does not reflect final side effects | Inspect queues/events and final business state |
| Testing real data or disruptive payloads | Risk of data loss and service disruption | Use lab/staging, synthetic fixtures, load limits |
| Putting real credentials into tickets | Leaks secrets and sensitive data | Redact and store evidence with access controls |
| Fixing code without retesting | Unknown whether flaw is closed or regressed | Retest on new build with positive/negative controls |
| Claiming "no vulnerabilities" with incomplete coverage | Distorts assurance decisions | Explicitly state tested scope and untested areas |

## 16. Summary

**White-box penetration testing** uses knowledge of source code, architecture, configurations, permissions, and data to formulate targeted security hypotheses, then **verifies them via actual behavior** within an authorized scope. Its primary advantage is pinpointing risky paths, understanding why controls fail, and proposing root-cause fixes.

In **Security Assurance**, the value of white-box testing lies in the chain **risk → requirement/control → hypothesis → test case → evidence → decision → remediation → retest**. Every conclusion must be anchored to the tested actor, data, build, environment, and conditions, while disclosing unverified areas. This makes white-box testing a reliable source of evidence for continuous secure development and operations.
