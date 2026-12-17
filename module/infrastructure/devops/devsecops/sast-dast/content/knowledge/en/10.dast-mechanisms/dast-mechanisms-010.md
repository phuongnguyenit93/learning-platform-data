# Distinguishing Scanner-Supported Scope from Manual Testing Capabilities

A DAST report reading **"0 high alerts"** does not mean the application was tested across every feature, every role, or every business rule. A scanner may support checking a class of weaknesses yet never reach the relevant URL, fail to log in as the right account, lack required fixture data, or lack context-aware probes. Conversely, manual testing can uncover a complex business workflow flaw, yet cannot automatically guarantee consistent checks across thousands of endpoints the way a repeatable scan can.

Within the **DAST Mechanisms** chapter of the **DEVSECOPS_SAST_DAST** module, this lesson helps distinguish **tool-supported capabilities**, **actual scanner-executed scope**, **manual testing capabilities**, and **evidence reliability**. We use OWASP ZAP as the DAST example while connecting Semgrep and CodeQL to understand combining SAST/DAST in CI/CD.

After this lesson, you can:

1. Explain why "tool supports XSS/SQL injection" is not synonymous with "the app was tested for XSS/SQL injection on every path."
2. Distinguish **surface discovery**, **state creation**, **probe execution**, **response observation**, and **result verification**.
3. Build a coverage matrix across routes, HTTP methods, roles, data objects, and business states.
4. Recognize problems automated DAST handles well versus problems requiring manual or scripted business tests.
5. Design authenticated test scenarios for REST APIs, SPAs, GraphQL, or multi-step flows when permitted.
6. Read scanner reports, verify false alerts, and avoid concluding "secure" from an under-scoped scan.
7. Combine automated scans, business tests, and manual review in pipelines with explicit safety bounds.

## 1. Four Distinct Questions Behind "Can the Scanner Check This?"

When evaluating a scanner, do not ask merely "does it check SQL injection?" Separate four layers:

| Layer | Right question | Example |
| --- | --- | --- |
| **Tool capability** | Does the scanner have rules, engines, or utilities supporting this check? | ZAP has HTTP app testing modes, passive/active scans, and discovery tools |
| **Configuration and scope** | Did this run enable the right rules, select the hosts, methods, context, and accounts? | Job enabled only baseline/passive on public pages |
| **Actual execution / reachability** | Did the scanner send requests and observe **the exact routes, roles, and states** needed? | Scanner redirected to login, never reading `/api/orders/{id}` |
| **Evidence and verification** | Does the result prove a violation or prove the check passed expectations? | Two test accounts confirm Alice cannot read Bob's order |

For instance, a scanner supports SQL injection detection, yet in a given run:

- The API appeared only in an unimported OpenAPI spec.
- The endpoint required login and the scanner had no session.
- Requests lacked required fields, causing controllers to return validation errors before reaching the DB.
- The scan job was **passive**, sending no active test inputs.
- Configuration disabled the relevant rules.
- No alert surfaced because the sink and response were hard to observe externally.

In that case, "no SQL injection detected" describes **only the outcome of that run**; it does not prove the entire application is free of that flaw class.

### 1.1. "Protocol Support" Is Not "Business Understanding"

Scanners understand HTTP, cookies, JSON, parameters, and responses. Yet they do not inherently know:

- Which order belongs to Alice and which to Bob.
- Whether tenant A's support role may read tenant B's data.
- Whether status `PAID` may revert to `DRAFT`.
- Whether product prices must be calculated on the server or client.
- Whether users may cancel orders before or after shipment.
- Whether an API call sends real emails or charges money.

These rules must generally be **supplied via test data, scripts, policies, or result-verifying oracles**. Testers reason from business requirements and ask targeted questions, yet also need domain knowledge, system context, and evidence.

### 1.2. Three Statements to Separate When Reporting

- **"Tool capable"**: product includes mechanisms/rules supporting a check under proper conditions.
- **"Test executed"**: a defined probe actually ran against the target, with recorded inputs and context.
- **"Outcome validated"**: results were evaluated against an explicit security expectation with evidence.

Writing "DAST: PASS" without clarifying these three easily misleads stakeholders.

## 2. What Does DAST Do Inside a Scan Run?

DAST (*Dynamic Application Security Testing*) interacts with a **running application**. A typical web DAST run includes: defining targets, building URL/endpoint sets, maintaining sessions, collecting requests/responses, running check rules, and emitting alerts.

```mermaid
flowchart TD
    A["Target within authorized scope"] --> B["URL/API discovery: crawl, schema, scripts"]
    B --> C["Maintain sessions, roles, test data"]
    C --> D["Send in-scope requests"]
    D --> E["Passive analysis on traffic"]
    D --> F["Active checks when approved"]
    E --> G["Results/alerts + coverage logs"]
    F --> G
    G --> H["Verification and triage"]
    H --> I["Regression tests + report uncovered scope"]
```

**Not every tool or configuration executes every step above.** For example, baseline scans focus on discovery and passive analysis; object-permission tests need multi-user scripts; apps using WebSockets, GraphQL, or complex JavaScript flows may need specialized support verified against your active version.

### 2.1. Surface Discovery

Discovery sources can include:

- Links and forms in HTML.
- Requests captured via proxy while a tester browses the app.
- JavaScript and automated browsers finding SPA actions.
- OpenAPI/Swagger or equivalent API specs.
- Endpoints supplied by the development team.
- Scenario lists from integration tests.
- Recorded traffic from login, ordering, or authorization flows.

Limitation: **undiscovered does not mean nonexistent**. Unlinked endpoints, post-login features, state-dependent APIs, or background paths can lie outside initial crawls.

### 2.2. Reaching the Point Under Test (Reachability)

Even knowing a URL, a scanner may fail to reach the intended handler due to:

- Missing cookies/tokens or expired sessions.
- Missing valid CSRF tokens on requests.
- Invalid bodies or missing required fields.
- Missing prerequisite data: no cart, no order, account lacks role.
- Feature flags/tenants differing from test environment.
- Different gateway routes or redirects to login.
- APIs requiring prior confirmation or state transitions.

Thus separate **known routes**, **sent requests**, and **target business logic actually executed**.

### 2.3. Crafting Probes and Observing

A scanner uses rules checking headers, cookies, exposed info, or response signals; with active checks, it mutates inputs and compares outputs. Yet not every weakness produces clearly distinguishable HTTP responses.

Example BOLA flaw: `GET /api/orders/B2` returns `200`. Without knowing the caller is Alice and B2 belongs to Bob, `200` might be **valid success** or **unauthorized data disclosure**. Scanners need a **security oracle** to tell the difference.

## 3. Passive Scan, Active Scan, and Manual Testing

These are three methods with distinct purposes and impacts.

| Method | How it works | Strengths | Limitations |
| --- | --- | --- | --- |
| **Passive DAST** | Analyzes observed requests/responses without sending active attack payloads | Suits early checks; catches headers, cookies, response leak signs | Lacks evidence to prove most flaws appearing only on input changes |
| **Active DAST** | Sends request/input variants to find abnormal behavior in configured scope | Reusable rules, covers many params/endpoints once reached | Can cause side effects, lacks business logic, produces FPs/FNs |
| **Manual testing** | Tester studies target, forms hypotheses, sets state, crafts requests, evaluates results | Strong on context, object authz, multi-step flows, business rules | Depends on skill and time; hard to repeat uniformly across huge surfaces |
| **Scripted automated tests** | Encodes business knowledge into API/browser/integration tests | Repeatable in CI, verifies A/B/tenant policies and states | Requires designing oracles, test fixtures, and maintenance per app changes |

**Key point:** Boundaries are not rigid. Manual testers can use ZAP as a proxy, write scripts, or automate multi-object checks; ZAP can also be configured with contexts, auth, API definitions, and scripts for complex scenarios. "Scanner can't do it automatically" differs from "this test cannot be automated."

### 3.1. Why Can't Passive Scans Replace Active Testing?

Suppose an API returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"id":"A1","status":"PAID"}
```

From one valid response, passive scans inspect signals present in traffic; they **cannot prove** whether the endpoint enforces permissions if Alice requests Bob's order, or handles abnormal inputs safely.

Testing those requires at least matching **control requests**. Some active probes can run via scanners, yet business checks still need explicit expected outcomes.

### 3.2. Active Scans Must Have an Impact Plan

A request can cause side effects even when:

- The path looks like a read endpoint.
- Data rides over GET due to misused HTTP methods.
- Valid requests create orders, delete records, or trigger workflows.
- Rate limiting or account lockouts trigger from attempt counts.
- Scanners follow links to emails, webhooks, payment gateways, or third-party resources.

Therefore, active scans require **scope, allowlists, time windows, rates, test accounts, isolated data, monitoring, and stop mechanisms**. Never assume staging makes every action harmless.

## 4. Capability Table: What Automated Tools Support vs. What Humans Supply

The table below expresses **tendencies and conditional needs**, not guarantees for a specific ZAP version or product.

| Scenario | Where automated DAST scanners usually help | What manual testing/business scripts add |
| --- | --- | --- |
| Security headers, cookie flags | Collects and applies rules on observed responses | Verifies policy variations per route, proxy, tenant, auth |
| Error responses showing stack traces | Detects signs in traffic | Verifies genuinely leaked sensitive data and trigger conditions |
| SQL injection | Active checks on reachable endpoints/parameters | Confirms source, exploit conditions, data, and fix mechanism |
| XSS / DOM XSS | Rules and browser-based checks when supported/configured | Controls app state, checks render context and encoding; cross-checks SAST |
| BOLA / IDOR | Scripts/API tests with sessions and two defined identities | Defines object ownership, expected allow/deny, tenants, and roles |
| Admin authorization | Tests anonymous vs authenticated if configured | Maps role hierarchy, permissions, and bypass paths |
| Pricing, voucher, inventory logic | Rarely infers business rules automatically | Identifies invariants, multi-step abuse, side effects |
| CSRF | Some checks detect token/config hints | Confirms cookie auth, token validation, and affected workflows |
| Redirect / SSRF | Rules on relevant parameters when controlled | Verifies allowlists, DNS, redirects, and network effects in approved labs |
| GraphQL / WebSocket | Depends on protocol import/observation support and config | Identifies operations, subscriptions, field/object permissions, and states |
| Upload/download | Scans some discovered endpoints | Checks MIME, file processing, read/delete permissions, storage paths, workers |
| Race conditions / concurrent flows | Specialized tools/scripts can assist | Designs concurrent requests, invariants, and side-effect checks |
| Service-to-service, queue workers | Web DAST may not invoke directly | Uses integration/harnesses to test message flows and service principals |
| Runtime configuration bugs | Observes deployed HTTP manifestations | Cross-checks gateway, cloud/IaC, network policy, and artifact versions |

**Proper usage:** never pick a tool merely because a table says "capable." Verify versions, add-ons, target types, enabled rules, authorizations, and real environments, then document exactly what ran.

## 5. Every Endpoint Has Multiple Coverage Dimensions

A common bad metric is counting "scanned 80 URLs" and assuming broad coverage. Coverage spans at least these dimensions:

1. **Route/operation:** `/api/orders/{id}` is one pattern; distinct endpoints must be listed.
2. **HTTP method:** GET, POST, PATCH, DELETE carry different policies and side effects.
3. **Authentication state:** anonymous, logged-in, expired token, reset session…
4. **Role/authority:** buyer, support, test admin, and specific authorities.
5. **Ownership/tenant:** user A/tenant A versus user B/tenant B.
6. **Business state:** orders DRAFT, PAID, SHIPPED, CANCELLED.
7. **Input variation:** valid fields, missing fields, special characters, boundary values.
8. **Deployment/context:** build version, feature flags, gateway, seed data, DB config.
9. **Check type:** passive observation, active rules, or oracle-backed policy tests.
10. **Observation quality:** saw relevant responses/side effects versus stuck at login/validation.

### 5.1. Illustrative Coverage Matrix

Even two endpoints show the differences:

| API | Method | Principal | Data/state | Expectation | Check evidence? |
| --- | --- | --- | --- | --- | --- |
| `/api/orders/A1` | GET | Alice | A1 belongs to Alice | 200 + allowed fields only | Must record |
| `/api/orders/B2` | GET | Alice | B2 belongs to Bob | 403/404 per contract, zero B2 leak | Must record |
| `/api/orders/B2` | GET | Bob | B2 belongs to Bob | 200 + rightful owner | Must record |
| `/api/orders/A1` | PATCH | Alice | A1 in DRAFT | Updates allowed fields only | Must record |
| `/api/orders/A1` | PATCH | Bob | A1 belongs to Alice | Denied, DB unchanged | Must record |
| `/api/orders/A1/cancel` | POST | Alice | A1 in PAID | Per cancellation policy | Must record |
| `/api/orders/A1/cancel` | POST | Alice | A1 in SHIPPED | Denied per business rules | Must record |
| `/api/admin/orders` | GET | Alice | Lacks admin rights | Denied | Must record |
| `/api/admin/orders` | GET | Test Admin | Synthetic data | Per defined admin rights | Must record |

This is a **test plan**, not results yet. Unexecuted cells must be marked **not tested**, never auto-marked "pass."

### 5.2. How to Interpret a "Successful" Result

Suppose the scanner sends `GET /api/orders/B2` and sees `401`. At least two possibilities exist:

- **Anonymous** scenario expecting anonymous rejection: this response can be valid evidence.
- **Logged-in Alice** scenario whose scanner session expired: the request never hit owner checks, giving **zero evidence** BOLA is prevented.

Identical status codes do not imply identical logic executed. Confirm **the identity recognized by the server, route, test data, and enforced control point**.

### 5.3. When Is a Cell Considered "Checked"?

Useful criteria require recording at least:
- Specific URL + method/operation.
- Principal/role and suitable test data.
- Action executed and observed response/side effects.
- Expected outcome from an approved policy.
- Actual outcome and pass/fail/inconclusive verdict.
- Environment revision/deployment and timestamp.
- Evidence stripped of credentials, PII, and unnecessary details.

Never treat a crawled route as having completed all security tests on that route.

## 6. End-to-End Example: BOLA Needs Two Identities and One Permission Expectation

Suppose staging holds synthetic data:

| Account | Tenant | Owned order |
| --- | --- | --- |
| Test Alice | tenant-A | `A1` |
| Test Bob | tenant-B | `B2` |
| Test Admin | dedicated admin policy | Per approved test permissions |

Goal: regular users may read only their own orders. Admin exceptions may exist, provided they are documented in policy.

### 6.1. A Context-Free Scan Pass

The scanner receives Alice's account, crawls `/api/orders/A1`, and sees `200`. It never tries `B2`, so it cannot know whether Alice can read across users.

If the scanner isn't even logged in, it sees only the login form and `401/302`. Neither proves object-level authorization was checked.

### 6.2. Purposeful Test Scenario

```mermaid
sequenceDiagram
    autonumber
    actor T as Tester
    participant C as HTTP client / proxy
    participant A as Staging API
    T->>C: Use test Alice session
    C->>A: GET /api/orders/A1
    A-->>C: 200 + A1 data
    C-->>T: Control: Alice reads her own order
    T->>C: Keep Alice session, swap object ID to B2
    C->>A: GET /api/orders/B2
    A-->>C: 403 or 404, no Bob data (expected)
    C-->>T: Record expected vs actual
    T->>C: Use test Bob session
    C->>A: GET /api/orders/B2
    A-->>C: 200 + B2 data
    C-->>T: Confirm B2 actually exists in test data
```

If in step two Alice receives B2's content, a permission violation is indicated. Re-verify the session truly belongs to Alice, B2 belongs to Bob, data isn't public, and policy grants no sharing.

### 6.3. Sample Request Within Authorized Scope

```http
GET /api/orders/B2 HTTP/1.1
Host: staging.example.test
Accept: application/json
Cookie: session=<redacted-test-session-for-alice>
```

`staging.example.test` and IDs are illustrative only. In test records, **never store real cookies**. Session and role markers can be confirmed via safe test endpoints like `GET /api/me` or bounded server-side logging.

**Lesson:** scanners can automate these requests **if given two sessions, target objects, and an oracle**. The difference is not "machines cannot test BOLA," but that machines **cannot infer exact ownership and business expectations from URLs alone**.

## 7. Multi-Step Business Workflows: Where Context Understanding Decides Results

Consider an ordering flow:

```mermaid
flowchart LR
    A["Create cart"] --> B["Select product / quantity"]
    B --> C["Server computes price / voucher"]
    C --> D["Confirm order"]
    D --> E["Sandbox checkout"]
    E --> F["Order PAID"]
    F --> G["Order SHIPPED"]
```

A scanner can discover the URLs in the flow yet usually lacks the invariants:

- Totals must derive from **server prices** and valid promo rules.
- Exhausted vouchers cannot be reused.
- State must not revert from SHIPPED to DRAFT if policy forbids.
- Cannot pay for another tenant's order.
- Retrying a place-order request must not duplicate side effects when idempotency is designed.
- Cancellation may be allowed only pre-shipment.
- Requests must not overwrite `ownerId`, `role`, or `status` outside privileges.

### 7.1. What Is a Security Oracle?

An **oracle** is a rule determining whether observed outcomes are **right or wrong**. A scanner sending an unusual quantity and getting `200` cannot tell if a bug occurred. The oracle knows valid quantities, inventory rules, and expected side effects.

Example order oracle:

```text
Preconditions:
  User = Test Alice
  Order A1 belongs to Alice
  Order A1 status = SHIPPED

Action:
  Alice requests "cancel A1"

Security/business expectation:
  Server rejects state transition under approved policy
  Order A1 remains SHIPPED
  No refund, stock update or notification side effect occurs

Evidence:
  Response + state readback + event log (redacted)
```

Once testers define the oracle, they can **automate it** via API/integration tests. Designing the oracle is what demands business comprehension.

### 7.2. Easy-to-Miss Points When Scanning Isolated Requests

| Flow pattern | Why general scanners miss context | Supplemental testing |
| --- | --- | --- |
| Signup → email verify → create order | Needs test tokens and account state | Workflow fixtures or approved browser scripts |
| Create order → pay → cancel | Depends on state and payment sandbox | State tests with resettable data |
| Permissions after sharing a resource | Access changes with sharing relation | Before/after sharing tests across two principals |
| Switching active tenant | Tenant context must be server-verified | Cross-tenant negative tests |
| Two-step approval | Proposer/approver relationship | Test preventing self-approval against policy |
| Upload → worker processes → download | Asynchronous side effects | Harness checking queue status and download rights |
| Concurrent requests | Depends on races and isolation | Bounded concurrency tests in lab with clear oracles |

Not every scenario belongs in active DAST on shared staging. For creates/deletes, payments, webhooks, and concurrency, favor **isolated environments, synthetic data, and side-effect controls**.

## 8. Technical Scope: SPA, REST, GraphQL, WebSocket, and Workers

### 8.1. SPA/JavaScript Applications

An SPA may serve a single HTML page then call APIs dynamically via JavaScript, user state, and client-side routes. Crawling HTML links alone misses routes/operations triggered only by UI interactions.

Improvements:
- Use browser/AJAX discovery features suited to your ZAP version.
- Record authenticated test workflows paired with API schemas.
- Enumerate target states: modals, wizards, feature flags, seeded data.
- Reconcile actual network requests against server operation lists.

Never assume "spider finished" means every SPA feature was discovered.

### 8.2. REST APIs and OpenAPI

An OpenAPI spec lists **paths, methods, parameters, schemas**. Importing schemas expands surface coverage compared to HTML crawls.

However, schemas do not supply:
- Accounts and permission policies per operation.
- Valid IDs belonging to two users/tenants.
- Prerequisite transaction states.
- Business-valid sample bodies across all cases.
- Side effects and rollback procedures.

**Imported operations do not mean successfully executed operations.** Inspect real requests, statuses, responses, and auth conditions.

### 8.3. GraphQL

In GraphQL, a single HTTP endpoint such as `POST /graphql` handles **many operations, fields, and resolvers**. Counting URLs underestimates the surface.

Testing must inspect:
- Queries, mutations, subscriptions where supported.
- Authorization per resolver/field and **object ID**.
- Whether schema/introspection is enabled in test environments.
- Resource limits on complex queries and mutation side effects.
- Whether auth context applies consistently across resolvers and data loaders.

Scanners may support GraphQL depending on product/add-on/version, yet manual or scripted tests remain necessary to express expected data permissions.

### 8.4. WebSockets and Real-Time Streams

A successful HTTP handshake does not prove message-level authorization. Separate:
- Who can open a connection?
- Who can subscribe to a channel/topic?
- Who can publish messages to another room/tenant?
- How do permissions update when sessions change/expire?
- Do server-pushed responses or events leak another user's data?

With ZAP, WebSocket observation/testing depends on features, add-ons, and configuration; verify in practice. Never use HTTP header checks as proof an entire message stream is protected.

### 8.5. Workers, Queues, and Background Tasks

Workers consuming messages directly from queues may never be invoked from HTTP surfaces during DAST. For these flows:
- SAST reads consumer sources/sinks.
- Integration tests or harnesses inject synthetic messages in controlled environments.
- Policy tests verify tenant/service identity, data, and side effects.
- HTTP DAST reflects only the entrypoints traversed by the scan.

**In short:** never turn "web DAST" into a claim that all services in the architecture were tested.

## 9. Detection Limits and Verification Mechanisms

A scanner may fire probes yet **miss evidence** if bug effects happen inside DBs, logs, or downstream services. Conversely, odd signals in responses may not be vulnerabilities.

### 9.1. False Positives

Examples:
- Response contains the word "error" as valid descriptive text.
- Scanner measures timing deltas caused by network/staging load rather than security flaws.
- Header flagged missing on public endpoint where system policy applies differently by context.
- Scanner sees a redirect whose target actually sits inside the app's safe allowlist.

Triage steps:
1. Read request/response, rule ID, and finding confidence.
2. Identify which variable the scanner changed.
3. Minimally reproduce in the same env/role with control inputs.
4. Inspect which data/permission/config drives the outcome.
5. Mark false positive only with evidence, stating rationale and re-review conditions.

### 9.2. False Negatives or Testing Gaps

Examples:
- Route undiscovered by spider.
- Session expired mid-scan.
- Rule disabled or scan ran passive-only.
- Endpoint called yet input never reached sink.
- App suppressed errors in HTTP responses.
- Bug resides in a background non-HTTP service.
- Check requires two users/tenants while scanner held one account.

In these cases, **"none detected" must include a coverage explanation**, never serving as proof of bug absence.

### 9.3. Five Statuses That Must Not Collapse into "PASS"

| Status | Meaning |
| --- | --- |
| **Not discovered** | Scanner unaware of operation |
| **Known but not reached** | Operation listed yet requests didn't reach target logic |
| **Reached but not tested** | Accessed, yet target check wasn't applied |
| **Tested, inconclusive** | Probe ran yet lacked oracle or sufficient evidence |
| **Tested, no issue observed** | Specific probe showed no violation in recorded context |

There is also **finding confirmed** when a policy breach is proven. A good report distinguishes them clearly.

## 10. OWASP ZAP: Picking Modes That Fit the Goal

ZAP is a DAST/web security testing platform offering proxy, discovery, passive scan, active scan, and automation features. Configurations, add-ons, and invocations vary by version.

### 10.1. Baseline Scan

Illustrative command for an **approved staging**:

```bash
zap-baseline.py -t https://staging.example.test -r zap-baseline.html
```

Interpretation:
- Example of a **baseline/passive-oriented** pass gathering signals from discovered traffic.
- Does not cover all business logic, authenticated APIs, or vulnerability classes needing active probes.
- A login page/public portal might be the entire surface seen.
- Inspect sent requests, executed rules, warnings, errors, and report data.
- Run only after confirming **the host is in scope**. Example domains are not real targets.

Never treat an HTML report file existing as proof ZAP checked the intended routes.

### 10.2. Scanning via OpenAPI

If staging exposes OpenAPI accessibly, importing the API schema expands the routes/methods known to the scanner. In ZAP, implementations include API scan/Automation Framework or schema import tasks, depending on install.

Verify:
- Schema matches **app version** and includes all operations.
- Base URL/environment in schema points to staging.
- Login-gated endpoints have test contexts and credentials.
- Mutating operations have seed data, permissions, and cleanup.
- If active checks are enabled, request types/load/side effects are approved.

Never blindly scan all POST/DELETE endpoints just because the schema lists them. Run passive-only checks or exclude risky operations per test plan.

### 10.3. Authenticated Scan

An authenticated scan takes more than "fill username/password":

```mermaid
flowchart TD
    A["Fetch test credentials from secret store"] --> B["Log in via app mechanism"]
    B --> C{"Session matches user/role/tenant?"}
    C -- "No" --> D["Stop auth tests, report coverage gap"]
    C -- "Yes" --> E["Run scoped crawl/API tests"]
    E --> F{"Session still valid?"}
    F -- "No" --> D
    F -- "Yes" --> G["Record traffic, findings, and coverage"]
    G --> H["Redact report, revoke/cleanup"]
```

If the app uses SSO, MFA, cookies, JWT refresh, or anti-CSRF, custom login/session scripts may be needed. Never ask to strip security controls from the app just so the scanner runs; configure test accounts and auth mechanisms per authorized environments.

### 10.4. Active Scan: Conditional Choice

Active checks can mutate state, trigger rate limits, fill queues, or create records. Make sure to:
- Use isolated staging or controlled test environments.
- Use synthetic accounts, synthetic data, and cleanup/restore mechanisms.
- Constrain hosts, paths, methods, scan policies, rates, and durations.
- Disable/exclude real payments, bulk deletes, and external integrations unless isolated.
- Monitor error rates, resources, and stop triggers.
- Obtain scope approval from the system owner.

An API returning `200` after a probe does not prove input is safely handled. Inspect rule evidence, dataflows if available, and actual effects.

## 11. Structured Manual Testing: Not "Random Clicking"

Effective manual testing relies on **threat models, hypotheses, scenarios, and oracles**. A workflow loop:

1. Read API contracts, role matrices, business flows, and permitted data.
2. Pick error-prone spots: object IDs, tenant IDs, role transitions, order states, exports.
3. Define **preconditions** (accounts, objects, states).
4. Record **expected behavior** before probing.
5. Send requests via browser, proxy, or test harness in scope.
6. Compare responses **and side effects**, not status alone.
7. Use control inputs and repeat across other roles as needed.
8. Save sanitized evidence and scoped conclusions.
9. Turn stable invariants into automated regression tests.
10. Restore the environment/data to permitted state.

### 11.1. Scenario Recording Template

```yaml
# Test documentation template, not an executable ZAP schema.
case:
  id: AUTHZ-ORDER-002
  target: staging-approved
  operation: "GET /api/orders/{id}"
  principal: "alice-test"
  object: "order-B2"
  preconditions:
    - "B2 belongs to bob-test"
    - "alice-test has no sharing/admin permission"
  expected:
    http: "403 or 404 according to API contract"
    data_leak: false
  actual:
    http: "record-after-test"
    body_summary: "redacted"
  conclusion: "not-run"
  evidence:
    - "request-id-and-sanitized-response"
  cleanup: "no mutations expected"
```

Never write "PASS" while `actual` is blank. For write tests, add database, audit, or event state checks within authorized scope.

### 11.2. Manual Testing Also Has Limits

- Can miss rarely used endpoints or parameter variants.
- Identical scenarios can yield shifting results if data isn't reset.
- Outcomes depend on tester experience and domain knowledge.
- Evidence can lack rigor if revisions, states, or accounts aren't logged accurately.
- Time-consuming across large numbers of similar points.

Hence **combine manual testing with automation**, rather than framing them as mutually exclusive choices.

## 12. Risk-Based Planning: Delegating to Scanners vs. Humans

An effective plan typically spans four layers:

| Layer | Goal | Execution |
| --- | --- | --- |
| **L1: Automated baseline** | Catch common, repeatable issues early | Passive DAST / response checks on reachable surface |
| **L2: Authenticated API testing** | Evaluate routes/methods under proper principals | Import API schema + auth context + oracle-backed scenarios |
| **L3: Targeted manual testing** | Uncover logic, permission, workflow, and side-effect flaws | Flow reviews, A/B/tenant tests, state testing |
| **L4: Automated regression** | Prevent fixed bugs from returning | Unit/integration/API tests and scripted DAST |

**L4 does not mean re-running full active scans on every commit.** Put safe, fast, reliable checks in PRs; run heavy-impact suites on schedules or pre-release in isolated environments.

### 12.1. Example Assignment for an Orders API

- Baseline scanner: inspects responses/headers/cookies on crawl-permitted routes.
- API tests: verify anonymous cannot view orders; buyers A/B respect object ownership; PATCH/DELETE deny unauthorized access.
- Manual: evaluates post-shipment cancellation, pricing/vouchers, support roles, and tenant switching.
- SAST: Semgrep/CodeQL checks request → service → repository paths, unsafe input patterns, and skipped permission checks.
- CI regression: preserves confirmed scenarios, runs on isolated test data, ties to exact revisions.
- Release validation: matches tested surfaces/roles against the exact candidate build.

### 12.2. You Don't Need "100% Combination Scans" for a Good Plan

Dimensions `route × method × role × tenant × state × input` explode quickly. Purposeful testing prioritizes:
- Permission boundaries: user A ↔ user B, tenant A ↔ B, buyer ↔ admin.
- Critical state transitions: pre/post payment, pre/post approval.
- Write and high-impact ops: create, delete, export, payments, webhooks.
- Sensitive resources or broad-privilege accounts.
- Paths with SAST findings, past incidents, or recent code changes.
- Representative cases per mechanism, expanding where risk warrants.

Reports must record **selected combinations and rationale**; never extrapolate comprehensive coverage from sampled items.

## 13. Measuring Scanner Coverage with Evidence

Common metrics must be interpreted accurately:

| Metric | Meaning | Limitation |
| --- | --- | --- |
| **Discovered URLs** | Number of URLs known to scanner | Does not measure methods, roles, states, or executed checks |
| **Observed requests** | Requests/operations in traffic | May have duplicates; 401/login doesn't prove handler was checked |
| **Authenticated coverage** | Operations reached with valid test principals | Must verify roles, tenants, and session TTL |
| **Rule execution coverage** | Rules/tests actually applied to reached traffic | Does not show whether rules catch all variants |
| **Business-case coverage** | Business invariants/permission relations tested | Depends on oracle quality and test data |
| **Findings count** | Alerts generated by tool | Not confirmed vulnerability count or safety ratio |
| **Confirmed findings** | Triaged issues with evidence | Unfound flaws may still exist |
| **Untested operations** | Portions lacking test evidence | Must be disclosed so readers understand limits |

### 13.1. Honest Reporting Example

Suppose the API spec has 40 operations. These are **illustrative numbers**, not a real scan:

```text
API contract:                  40 operations
Discovered/imported:           36 operations
Requests observed:             32 operations
Reached with intended role:    24 operations
Rule checks executed:          20 operations
Business policy cases verified: 8 cases
Unverified auth/state cases:   12 cases
Confirmed vulnerabilities:     2 (after triage)
```

Never write "80% secure" from these figures. Write:

> "The DAST run observed 32/40 operations per the API contract; 24 operations were reached under intended roles. Eight policy scenarios were verified. Remaining operations and state conditions were not tested and are excluded from conclusions."

**Denominators also need sources**: API contracts might omit endpoints; if extra endpoints are spotted via traffic/manual review, update the inventory and recalculate metrics.

### 13.2. Excluding One Finding Can Alter Conclusions

If rules are disabled, endpoints excluded, or sessions dropped mid-scan, "0 alerts" can fall without any patch. Store:
- ZAP/add-on versions and scan policy.
- Host/base URL, route/method allowlists, exclusions.
- Test accounts, roles, and session conditions **without saving credentials**.
- API schema and generation timestamp.
- Deployed build, commit SHA/image digest, relevant feature flags.
- Warnings, failed requests, aborted tests, and skipped operations.
- Triage outcomes and false-positive rationales.

## 14. When Should Static Checks Be Combined?

**SAST (Semgrep, CodeQL)** and **DAST (ZAP)** view two different sides:

- SAST traces source → sink, repo configs, and call paths in code. It can flag a sink even if DAST never discovered the API.
- DAST tests deployed runtime behavior including sessions, proxies, and responses. It can catch runtime configuration impacts unmodeled by source rules.
- Manual/API tests enforce business policies given right requirements, e.g., Alice must not read Bob's order.

```mermaid
flowchart LR
    A["SAST: find suspicious code paths"] --> B["Identify relevant route/handler/object"]
    B --> C["DAST: request deployed build in scope"]
    C --> D["Manual/API scenario: policy + oracle"]
    D --> E["Finding confirmed / FP / inconclusive"]
    E --> F["Fix + regression tests"]
    F --> G["Rescan SAST + dynamic test on patched build"]
```

### 14.1. Example Linking SAST and DAST

SAST reports:
- `OrderController.get(id)` calls `OrderRepository.findById(id)`.
- No owner check visible on the analyzed path.

Verification workflow:
1. Check whether authorization runs in Spring Security middleware, service, or DB RLS.
2. Fetch `A1`/`B2` owned by two test users.
3. Run Alice→`A1` and Alice→`B2` requests on staging.
4. If A views B2 against policy, confirm BOLA/IDOR.
5. Fix at the right policy/query layer; add A/B integration tests.
6. Rescan SAST and verify deployment.

If DAST failed to log in or held only one user, **never use that result to refute the SAST hypothesis**.

### 14.2. Conversely, DAST Findings Go Back to Code

DAST sees abnormal response changes when input varies. From there:
1. Log request ID, endpoint, method, test data, redacted response.
2. Locate the handler/controller and service at the exact commit.
3. Inspect queries, templates, authorization, or sanitizers.
4. Use SAST to hunt identical flaw patterns across other files/endpoints.
5. Fix systemic root causes and add regression tests.

Not every DAST bug maps to a clean SAST code pattern; some stem from gateway, network, session, or cross-service behavior.

## 15. Placing Properly Scoped Testing into CI/CD

A useful workflow blends **PR speed**, **staging coverage**, and **scheduled/risk-based manual discovery**.

```mermaid
flowchart TB
    PR["Pull request"] --> S["SAST + unit/security integration tests"]
    S --> ST["Deploy isolated staging"]
    ST --> P["DAST baseline/passive + API inventory"]
    P --> AU["Authenticated scenarios: role, tenant, object"]
    AU --> AC{"Active scan needed?"}
    AC -- "Yes, approved" --> RUN["Run bounded active policy"]
    AC -- "No" --> TRI["Triage findings + coverage gaps"]
    RUN --> TRI
    TRI --> MAN["Risk-based manual exploratory testing"]
    MAN --> REG["Add regression tests, fix, verify"]
    REG --> REL["Release decision per policy"]
```

**Not every step runs automatically on every PR.** One can:
- Run SAST and fast integration tests on PRs.
- Run baseline/passive DAST on suitable staging deployments.
- Run authenticated API scenarios periodically or after related changes.
- Run active DAST within approved windows with test data/cleanup.
- Perform manual exploratory testing before major releases or high-risk changes.

### 15.1. Illustrative Policy (Not Runnable Config)

```yaml
# Pseudocode, must be translated into real CI/DAST tooling.
security_validation:
  pull_request:
    run:
      - sast_scan
      - authorization_regression_tests
    fail_if:
      - scanner_failed_or_coverage_missing
      - critical_security_invariant_failed

  staging:
    require:
      - approved_target
      - expected_deployment_revision
      - isolated_test_accounts_and_data
    baseline:
      passive_only: true
    authenticated_tests:
      roles: [buyer_a, buyer_b, admin_test]
      scenarios:
        - cross_object_read_denied
        - cross_tenant_write_denied
        - state_transition_policy
    active_checks:
      enabled_by_default: false
      require_explicit_approval: true
      restrict_hosts_methods_rate_and_duration: true
    always:
      - scrub_request_response_artifacts
      - revoke_test_credentials
      - reset_test_data

  report:
    separate:
      - tool_capabilities_and_rules_enabled
      - discovered_operations
      - reached_operations_by_role
      - verified_business_cases
      - findings_and_triage
      - untested_scope
```

Pseudocode shows structure only. Real pipelines require actual capabilities of CI, ZAP, API test frameworks, secret managers, and monitoring.

### 15.2. When the Scanner Loses Testing Prerequisites

Pipelines should **fail or mark incomplete** if:
- API schema is broken or fails import.
- Test accounts expired or hold wrong roles.
- All private routes return only 401/302 login.
- Scan policy/rule sets failed to load.
- Host or deployment mismatches the expected revision.
- Scan time ran out before covering committed scope.
- Jobs halted due to safety limits.

Never convert "untested" into "no vulnerabilities."

## 16. Practical Scenarios: Evaluating Conclusion Limits

### Scenario A — Clean ZAP Baseline Yet BOLA Exists

**Context:** ZAP baseline visited only public catalog pages without credentials. A test user can swap order IDs to view others' orders.

**Analysis:** baseline never reached private routes with proper users/objects, so it cannot rule out BOLA. Run A/B tests on objects owned by two principals and check backend object permissions.

### Scenario B — OpenAPI Has Full Routes Yet All POSTs Rejected

**Context:** Scanner imported 50 operations yet POSTs returned `403` due to missing CSRF tokens despite logged-in test accounts.

**Analysis:** "Imported 50" measures discovery, not tested POST logic. Configure session/CSRF and test data properly in scope; if infeasible, mark those operations untested. Never disable CSRF in the product just to make reports look good.

### Scenario C — Manual Tester Finds Pricing Flaw

**Context:** An API lets clients send `total_cents`, and the server trusts it over catalog pricing. Scanners focused on input injection and stayed silent.

**Analysis:** This is a business logic flaw needing an oracle ("server decides price"). Fix in the service, add API regression tests, verify allowed requests on staging. Never treat a scanner lacking a pricing rule as proof all DAST is useless; tests can be automated once policy is known.

### Scenario D — Active Scan Triggers Side Effects

**Context:** A staging POST endpoint still dispatches webhooks to a real partner. Active scanning sent bursts of requests.

**Analysis:** Stop the scan and handle side effects per procedure; the environment wasn't properly isolated. Add sandbox/mock webhooks, exclude routes, cap rates, windows, and test accounts. Never continue merely because the environment is named staging.

### Scenario E — One `200` Can Be Right or Wrong

**Context:** Scanner sees `GET /api/reports/R7` return 200. Ownership of R7 is unknown.

**Analysis:** Missing object-permission oracle. Confirm principal, granted privileges, R7's owner/tenant, and response data before marking pass/fail.

### Scenario F — GraphQL Has Only One Endpoint

**Context:** Dashboard reports "1 URL covered" because all requests hit `/graphql`, despite many queries/mutations and sensitive fields.

**Analysis:** Measure by operation/resolver/field/object permissions rather than URL counts. Scanners need schema/operation examples and test identities; manual review covers resolver permissions.

### Scenario G — XSS Missed in an SPA

**Context:** Scanner crawled initial HTML and failed to trigger an API-backed modal where the frontend uses a dangerous DOM sink.

**Analysis:** Likely missing SPA state reachability, not disproven XSS. Add in-scope browser workflows/DOM-focused testing; use SAST to check dataflow to the sink and fix safely per context.

### Scenario H — Many URLs Scanned on Wrong Deployment

**Context:** SAST scanned commit B, yet staging runs an image from commit A; DAST reports "0 issues."

**Analysis:** Results describe two different revisions. Reconcile build/image digests, feature flags, and routes to test the actual release candidate. Never use DAST on A to dismiss findings on B.

### Scenario I — One Manual Tester Cannot Check Every API

**Context:** An experienced tester uncovers a critical workflow flaw while focusing only on three key routes.

**Analysis:** Manual testing delivered high-value evidence yet did not prove other routes are covered. Combine inventories and scanner/API automation to cover remaining endpoint groups while documenting actual scope.

### Scenario J — Scanner Alerts Yet Retest Shows No Error

**Context:** An active rule flags injection from response differences, yet control tests fail to reproduce on staging.

**Analysis:** Inspect caches, rate limits, sessions, backend instances, data, and rule conditions; trace source-to-sink in code. If evidence proves the rule erred, mark false positive; if conditions are missing, mark inconclusive. Never auto-close solely from one non-reproducing retry.

## 17. Exercise: Building a Test Matrix

**Prompt:** An app has three groups:
- `/api/catalog`: public read.
- `/api/orders/{id}`: read/edit personal orders.
- `/api/admin/reports`: data restricted to test admins.

Three account types exist: anonymous, buyer, and test admin. Determine what passive scans can check, what requires authenticated scans, and what needs policy oracles.

Suggested table:

| Operation | Passive traffic analysis | Authenticated scanner | Manual/scripted policy test |
| --- | --- | --- | --- |
| GET catalog | Suits response inspection | No auth needed for public features | Check public/PII constraints if any |
| GET order by ID | Can analyze responses if seen | Needs buyer session | Needs two users/objects with different owners |
| PATCH order | Can observe authorized traffic | Needs CSRF/session/test data and side-effect checks | Needs field, tenant, and business-state policies |
| GET admin report | Can check headers on accessed responses | Needs test admin | Must prove buyer blocked, admin scoped properly |

**Submission requirement:** every cell records expected, actual, principal, test object, and evidence. If unexecuted, record **not executed** instead of "pass."

## 18. Checklist Evaluating Scanners and Manual Testing

### Before choosing testing approaches

- [ ] Defined objectives: technical bug class, object permissions, business rules, or runtime config.
- [ ] Distinguished scanner product capabilities from actually enabled rules/add-ons.
- [ ] Inventoried routes/methods/API operations and exact deployment build under test.
- [ ] Identified required principals, roles, tenants, objects, and states.
- [ ] Obtained approved scope and test window; environment is isolated.
- [ ] Defined acceptable side-effect limits and cleanup methods.
- [ ] For workflows, defined expected-behavior oracles from policy.

### During scanning or testing

- [ ] Scanner reached target endpoints and handlers rather than seeing only login/error pages.
- [ ] Sessions/roles/tenants verified before and during tests.
- [ ] Distinguished route discovered, request executed, rule applied, and result verified.
- [ ] For permissions, included A/B or multi-tenant tests where needed.
- [ ] For business logic, verified both responses and data/event mutations.
- [ ] Kept real credentials out of source, logs, screenshots, and reports.
- [ ] Active checks stay inside host, path, method, rate, and time allowlists.
- [ ] Stopped and reported per procedure upon unintended impact.

### Upon conclusion and handoff

- [ ] Results state deployment build, tool/rule versions, scope, principals, and test data.
- [ ] "0 findings" is never interpreted as "0 vulnerabilities."
- [ ] Documented untested operations, auth failures, scan errors, and inconclusive cases.
- [ ] Triaged findings with evidence; false positives carry explanations.
- [ ] Converted confirmed flaws into regression tests where feasible.
- [ ] Reconciled SAST and DAST on the matching commit/build without revision drift.
- [ ] Redacted reports, cleaned up test data, and revoked credentials.
- [ ] Release decisions rest on actual risk and coverage, never alert counts alone.

### Key Takeaways

- **Scanner supports a check ≠ scan ran the check ≠ security verified.** These are three distinct levels of evidence.
- **Automated DAST** shines at discovery, repeatable checks, and configured technical rules, yet is bounded by routes, sessions, data, and oracles.
- **Manual testing** excels at reasoning over permissions, workflows, and business invariants; it faces time and repeatability limits.
- **No rigid boundary separates manual and automation.** Once manual testing establishes an oracle, consider turning it into a repeatable regression test.
- **Testing scope must be measured by operation × method × role × object × state**, not crawled URL count alone.
- **Semgrep/CodeQL and ZAP complement each other**: code analysis generates hypotheses, DAST observes runtime, and context-aware testing decides whether a finding is real.
- **All probes must be authorized, isolated, and evidenced**, especially when active scans or workflows cause side effects.
