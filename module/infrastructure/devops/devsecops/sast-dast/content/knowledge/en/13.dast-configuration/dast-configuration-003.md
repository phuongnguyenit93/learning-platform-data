# Selecting Test Groups by Technology and Risk

DAST configuration should not start with the question “should we enable all rules?” A Spring Boot REST API, a React SPA, a login portal using session cookies, and a GraphQL service differ in **attack surface, protocol, authentication requirements, risks, and side effects**. Running a single generic policy across all of them can be slow, noisy, unintentionally mutate data, or miss the paths that truly matter.

Within the **DAST Configuration** chapter of the **DEVSECOPS_SAST_DAST** module, this lesson guides **selecting test groups by technology and risk level**, using **OWASP ZAP** as an example. It also connects with **Semgrep** and **CodeQL**: SAST finds patterns or data paths in source code, whereas DAST sends requests to a running application to observe reachable behaviors. Combining both informs test-group selection, safety conditions, false-positive handling, and CI/CD integration.

**Core idea:** select checks based on a **weakness hypothesis** backed by **technology and risk evidence**, not merely a scanner's name or a CWE list.

## Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish **technology identification**, **risk assessment**, **test-group selection**, and **actual coverage verification**.
2. Classify DAST check categories: surface discovery, passive checks, active checks, authenticated testing, and scripted business-logic testing.
3. Build a matrix of **technology × surface × vulnerability class × role × risk level × testing impact**.
4. Choose suitable testing approaches for REST APIs, server-rendered HTML apps, SPAs, GraphQL, WebSockets, uploads/downloads, and backend integrations.
5. Determine when to use passive rule groups, constrained active policies, or dedicated manual/API tests.
6. Configure OWASP ZAP scope, identities, rules/policies, rate limits, and safe stop criteria.
7. Read reports asking **“what was actually tested?”** rather than merely counting alerts.
8. Design test tiers suited to PRs, staging, pre-release, and periodic schedules.

## 1. Four Questions Before Choosing DAST Rules

A valuable scan must answer four questions in order.

| Question | Required data | Example |
| --- | --- | --- |
| **What is the app built with?** | Language, framework, browser/API runtime, protocols, proxies, third-party components | Spring Boot REST + React SPA + PostgreSQL |
| **What surface is reachable?** | Hosts, routes, HTTP methods, operations, roles, tenants, business states | `GET /api/orders/{id}` for buyers |
| **Which weaknesses take priority?** | Threat model, exposure, data sensitivity, impact, SAST findings, incident history | BOLA in a multi-tenant orders API |
| **Which checks are safe and verifiable?** | Passive/active, test data, sessions, rate, oracle, cleanup, operational constraints | A/B scenarios in staging, never touching live payments |

Do not skip the fourth question. A rule supported by a scanner that sends requests capable of **deleting data, sending emails, charging payments, or firing webhooks** is unsuitable for shared environments merely because the weakness risk is rated high.

### 1.1. Three outcome layers to separate

- **Capability:** does the tool support that check/protocol in the installed version and add-ons?
- **Execution:** did the run actually send requests to the right operation/role/state and apply the corresponding rule?
- **Validation:** is there evidence of a violation or evidence matching an expected oracle?

A complete rule-selection table only solves **planning**. Execution logs and triage are required to establish real outcomes.

## 2. Why Does Technology Change Testing Strategy?

Technology shapes the attack surface in multiple ways:

- **Server-rendered HTML:** HTML responses, forms, cookies, redirects, and CSRF play major roles.
- **REST JSON APIs:** methods, path parameters, JSON bodies, bearer tokens, roles, and object IDs matter more than crawling HTML links.
- **Single-Page Applications (SPAs):** many operations appear only after JavaScript executes and UI state transitions occur.
- **GraphQL:** a single URL can serve numerous queries, mutations, fields, and resolvers; URL count does not represent scope.
- **WebSockets:** HTTP handshake and per-message/subscription authorization are two separate layers.
- **Upload/download:** requires checking content, file type, access permissions, and asynchronous processing pipelines.
- **OAuth2/OIDC/BFF:** sessions, tokens, redirects, scopes, audiences, cookies, and object permissions require dedicated modeling.
- **Reverse proxies/API gateways:** runtime header/cookie/routing configs can differ from source code, giving DAST complementary value.
- **Microservices/workers/queues:** a web scanner will not automatically see background consumers or internal calls.

**Never equate technology with vulnerability.** Seeing React does not imply XSS; using PostgreSQL does not imply SQL injection; having `Authorization: Bearer` does not imply the API enforces object ownership properly.

### 2.1. Technology identification requires reliable sources

Prioritize these sources within authorized scope:
1. Architecture documentation, API contracts, and service catalogs from development teams.
2. Relevant build/manifest metadata such as Maven/Gradle, package manifests, or runtime configs.
3. OpenAPI/GraphQL schemas, route inventories, and requests from existing tests.
4. Observing HTTP responses, browser Network tabs, or proxy traffic where permitted.
5. Information about gateways, WAFs, load balancers, feature flags, and deployment variants.

Header hints like `Server` or `X-Powered-By` can be stripped or altered by proxies, so treat them as **clues**, not sole proof of a framework. Never enable rules based on an unverified fingerprint and treat every resulting alert as proof.

### 2.2. Diagram from technology to evidence

```mermaid
flowchart TD
    A["Technology inventory + deployed versions"] --> B["Surface, operation, and role inventory"]
    B --> C["Threat model and risk prioritization"]
    C --> D["Select rules / scan policy"]
    D --> E["Configure ZAP context, auth, API schema"]
    E --> F["Execute checks within authorized scope"]
    F --> G["Verify execution, status, and evidence"]
    G --> H["Triage + regression + coverage gaps"]
```

This diagram is a decision flow, not an automated scan script. Scope confirmation and stop criteria must be established before active checks begin.

## 3. Classifying DAST Test Groups

To choose clearly, group checks by **test behavior** rather than a long list of plugin names.

| Check group | Typical target | Required inputs | Likelihood of side effects |
| --- | --- | --- | --- |
| **Discovery/crawl/API import** | Identify paths, methods, request shapes | Base URL, HTML, OpenAPI/schema, workflows | Possible if crawler triggers actions |
| **Passive HTTP checks** | Cookie flags, headers, response disclosures | Observed traffic | Usually low; traffic itself must remain in scope |
| **Active input validation/injection** | SQL injection, XSS, OS command injection, certain traversals | Viable endpoint/parameter, valid input, response observation | Low to high depending on rule and sink |
| **Authentication/session checks** | Cookies, tokens, logout, session timeout, login privileges | Test accounts, login/refresh flow, CSRF | Can cause lockouts or alter sessions |
| **Authorization/object-level checks** | BOLA/IDOR, admin routes, tenant isolation | Two or more principals, object ownership, policy oracle | Depends on read/write action |
| **Workflow/business-logic checks** | Unauthorized state transitions, out-of-order steps, pricing/vouchers | Test data and state machine | Can be high, especially with payments/webhooks |
| **File handling checks** | Uploads, downloads, path scope, metadata leaks | Synthetic files, storage sandbox, cleanup | Can fill storage or trigger workers |
| **Availability/resource-control checks** | Rate limits, concurrency, load handling | Approved thresholds and resource monitoring | **High**; do not place casually into routine scans |
| **Manual/source-assisted validation** | Verify hypotheses lacking automated oracles | Source code, policies, logs, system owners | Specific to the test case |

Within the same group, individual rules vary in impact. **You cannot infer a rule's safety from its group name alone.** When enabling active checks, examine actual rule behavior, methods, timeouts, and side effects in the deployed scanner version.

## 4. Assessing Risk Before Enabling Checks

### 4.1. Components of risk prioritization

A practical assessment covers:

- **Asset/data value:** does it handle private, financial, credential, or administrative functions?
- **Exposure:** public Internet, behind VPN, internal network, or background-only?
- **User control over inputs:** URL/query/body/header, file upload, redirect, WebSocket message?
- **Exploitation prerequisites:** anonymous, buyer, support, admin, rare object/state conditions?
- **Potential impact:** data leak, data tampering, privilege escalation, system takeover, or disruption?
- **Existing evidence:** Semgrep/CodeQL SAST findings, historical bugs, code or dependency changes, pentest reports?
- **Existing controls:** permission checks, egress filtering, parameterized SQL, output encoding, WAF, or network segmentation—verified by evidence.

**Application risk** and **scan-induced risk** are two independent axes. An endpoint holding sensitive data may warrant deep inspection yet still **must not receive destructive active scans** in a shared environment.

### 4.2. Two-axis matrix: priority and execution safety

| Detection priority | Check impact | Recommended decision |
| --- | --- | --- |
| High | Low | Run early and repeatedly in CI if conditions are stable |
| High | Medium | Run in isolated staging with synthetic accounts/data and explicit bounds |
| High | High | Targeted approved testing in sandbox/clone/maintenance window with monitoring and rollback |
| Medium/low | Low | Include in baseline/periodic runs when cost is reasonable |
| Medium/low | High | Run only with explicit risk justification and strong safeguards |

A check excluded from the **PR pipeline** may still be required in **pre-release plans**. “Do not run in PR” does not mean “ignore the risk.”

### 4.3. Illustrative qualitative rating

| Case | Investigation priority | Reason | Suggested check style |
| --- | --- | --- | --- |
| Order management API taking ID in URL, multi-tenant | High | Ownership boundaries and BOLA risk | A/B/tenant tests + SAST review |
| Admin portal session cookie | High | High-privilege session | Passive cookie checks + session lifecycle tests |
| Public search form with HTML output | Medium/high depending on data and impact | Input reaching HTML sink can cause XSS | Passive + bounded active XSS, review output encoding |
| Upload endpoint triggering document processing | High | Files and workers can be impacted | Isolated small-file tests + pipeline review |
| Static catalog page with no user input | Usually lower, data-dependent | Limited interactive surface | Passive baseline, check headers/cookies if applicable |
| Live payment API with side effects | High asset risk, very high scan risk | Cannot be fuzzed freely | Contract/sandbox tests and business controls |

This is a **guiding matrix**, not a risk score for a specific system. Never assign fixed universal scores to technologies.

## 5. Mapping Technology to Priority Check Groups

The table below helps form a **shortlist**, which must be verified against how the actual application behaves.

| Technology/surface | Priority groups | Conditions for meaningful tests | Often-needed supplemental checks |
| --- | --- | --- | --- |
| Server-rendered HTML + forms | Headers/cookies, session, CSRF, XSS, validation | Forms submitted inside a valid session with tokens | Multi-page flows, uploads, roles |
| REST JSON API | Auth, input validation/injection, BOLA, policy rate controls | OpenAPI/operation list and valid JSON bodies | HTTP methods, data ownership, pagination/export |
| React/Vue/Angular SPA | DOM/client-side sinks, session, API calls | Browser workflows and UI states reaching sinks | JS/TS SAST, context-aware DOM testing |
| GraphQL | Field/object permissions, queries/mutations, input validation | Schema or sample operations, auth context | Avoid counting `/graphql` as one URL |
| WebSocket/SSE | Subscription/message authorization, session expiry | Captured handshake and message flows | Per-tenant/room/channel testing |
| Spring Boot + JPA | Endpoint/method/object authz, API SQL/NoSQL injection, error responses | Correct filter chain, principal, object fixtures | CodeQL/Semgrep tracing controller → repository |
| Node/Express/NestJS API | Validation, auth middleware, injection/templating, object auth | Proper middleware, routes, bodies/schemas | Middleware order review and source SAST |
| File upload/download | File permissions, path control, size/type, metadata | Storage sandbox, fixtures, cleanup | Worker/AV/storage config, async checks |
| Reverse proxy/API gateway | Header/TLS/cookie behavior, routing, CORS | Actual deployment/gateway path | IaC, WAF, and session config review |
| Internal microservices | Service identity, authz, SSRF/egress, dataflow | Harness or authorized internal APIs | SAST, contract/integration tests, service-to-service trust |

**Presence of a technology does not mean every rule in its row must be enabled.** For instance, an app without uploads needs no file tests; read-only GraphQL queries differ from payment-mutating GraphQL mutations.

## 6. Passive Scan: Baseline Check Layer and Limitations

**Passive scanning** analyzes existing traffic without actively crafting attack payloads to fuzz data variants. It fits when checking issues observable in **HTTP responses** and headers, yet sees only operations where the scanner receives traffic.

Useful groups:
- Cookie attributes: `Secure`, `HttpOnly`, `SameSite` appropriate to the cookie's purpose.
- Context-relevant security headers: CSP, cache control, content type, and headers mitigating specific risks.
- Indicators of sensitive information in responses, error messages, and stack traces.
- Certain web configuration indicators or detections observable solely from requests/responses.

### 6.1. Passive does not equal full-application coverage

Example:

```text
App exposes:
  /catalog                (public)
  /login                  (public)
  /api/orders/{id}        (buyer)
  /api/admin/reports      (admin)

ZAP baseline reaches only:
  /catalog
  /login
```

Passive results reflect only observed traffic. They **cannot conclude** whether admin session cookies, order-read permissions, or export responses are safe if those routes were never reached.

### 6.2. Selecting reasonable passive rules

- Enable check groups aligned with the product's HTTP/cookie policies.
- Suppress non-applicable alerts with **contextual justification**, never reflexively deleting generic rules.
- Across routes, note that certain headers may be applied at the gateway rather than the application.
- Do not conflate non-sensitive UI/preference cookies with sensitive session cookies.
- When a serious warning appears, verify it against the actual route and deployment.

A `Set-Cookie` missing `HttpOnly` requires checking whether that cookie carries session/authentication tokens or sensitive data. This is **risk-based triage**, not simple string matching.

## 7. Active Scan: Choosing by Input Type and Consequence

**Active scanning** sends request variants to probe for vulnerabilities. This is the part requiring the strictest selection.

| Active test group | What it checks | Preconditions | Operational risks |
| --- | --- | --- | --- |
| Input/SQL injection | Untrusted data influencing DB queries | Parameterized endpoint, valid data, test env | Can trigger expensive queries or DB impact |
| Reflected/stored XSS | Unsafely rendered input | Data entry path, render location, browser state | Stored tests can persist unwanted content |
| Path traversal/file access | Path/filename escaping intended directory | File-handling endpoint and test directory | Can access files outside dataset if unrestricted |
| Server-side request/redirect behavior | Server making outbound requests or redirects from input | Network sandbox, team-owned test target | Risk of accessing internal/third-party resources |
| Template/command injection | Input affecting template/command interpreters | Isolated lab/staging; side-effect controls | Potentially high; do not enable recklessly |
| Authentication/session checks | Logout, fixation, expired session, access control | Test users, lifetimes, policy-compliant CSRF | Lockouts, rate limits, broken sessions |
| Resource/rate behaviors | Request volume or state limits | Explicitly authorized, load-capped | Can disrupt service availability |

Inspect **the exact rules, parameters, and methods** ZAP enables. Never treat “active scan” as a label guaranteeing discovery of all SQL injection, XSS, SSRF, or business-logic flaws.

### 7.1. Never fuzz “every parameter” without knowing where data flows

API example:

```http
POST /api/orders HTTP/1.1
Host: staging.example.test
Content-Type: application/json
Authorization: Bearer <redacted>

{"productId":"SKU-1","quantity":1}
```

If a scanner automatically mutates `quantity` and `productId` on an order-creation endpoint, it can create numerous records. You must:
- Use a resettable database and synthetic products.
- Cap order creation counts and disable real webhooks/payments.
- Verify permissions and quotas of the test account.
- Avoid putting every POST endpoint into active scan merely because it accepts JSON.
- Clean up data reliably, even if the job fails.

For pricing/promotion logic bugs, mutating characters automatically is insufficient. You need an **oracle** for expected prices and order states.

### 7.2. Distinguishing a scan policy from a test plan

A **scan policy** defines enabled/disabled rules or rule groups and active-scan settings supported by your ZAP version.

A **test plan** must be broader:
- When and in which environment may it run?
- Which APIs/operations, roles, and states are permitted?
- Are POST/PATCH/DELETE allowed?
- Seed data, timeouts, rate limits, cleanup?
- Stop criteria, finding review, and coverage reporting?
- Is manual logic testing required?

Even a good scan policy **cannot** automatically know Bob's ID or conditions on shipped orders.

## 8. Designing ZAP Policies by Risk, Not Rule Severity Alone

ZAP lets you run discovery, passive/active checks, policies, and reports configured per version. Internally, teams can name **test groups** such as:

| Illustrative internal policy name | Goal | Enabled | Constraints |
| --- | --- | --- | --- |
| `baseline-readonly` | Observe public surface and responses | Passive checks, approved safe discovery | No active tests; conclusions apply only to observed traffic |
| `authenticated-api-review` | Check APIs with buyer/specific roles | API discovery, session checks, authz scenarios with oracles | Do not auto-fuzz all write operations |
| `targeted-input-checks` | Probe inputs with injection hypotheses | Suitable active rules, selected routes/parameters | Isolated staging only, with stop conditions |
| `release-risk-review` | Broader pre-release check | Combined verified groups, manual cases | Explicitly approved per target and impact |
| `file-processing-lab` | Check upload/download and workers | Small synthetic files, permission checks | Storage sandbox, reset, and monitoring |
| `auth-lifecycle-checks` | Cookies/sessions/tokens and privileges | Verified sessions, A/B tests, logout | Retry limits, avoid lockouts |

These are **team-chosen names**, not default ZAP policy names. When implementing, map them to actual rule IDs/scan policies/scripts available in your installed scanner version.

### 8.1. Sample profile of a test group

```yaml
# Internal policy pseudocode; NOT executable ZAP YAML.
test_group:
  name: targeted-input-checks
  purpose: "Check input entrypoints of the orders API"
  target:
    environment: staging-isolated
    host_allowlist:
      - staging.example.test
    operation_allowlist:
      - "GET /api/orders/search"
      - "POST /api/orders/validate"
  authentication:
    principal_alias: buyer-a-test
    check_identity_before_scan: true
  enable:
    - approved_input_validation_checks
    - approved_injection_checks_for_selected_parameters
  disable:
    - availability_stress_checks
    - unapproved_state_changing_checks
  safety:
    max_duration_minutes: 20
    request_rate_limit: "set-per-approved-run"
    stop_on_unexpected_side_effect: true
    fixture_reset: required
  reporting:
    include: [rules_enabled, operations_reached, warnings, findings]
    redact_secrets: true
```

Keys such as `operation_allowlist` or `stop_on_unexpected_side_effect` express pipeline/harness design requirements, **not guaranteed ZAP Automation Framework fields**. Operators must translate them into actual tool/CI controls and verify real behavior.

## 9. Technology Example 1: Multi-Tenant Spring Boot REST API

Suppose an e-commerce system uses:
- Spring Boot backend, JPA/Hibernate, and PostgreSQL.
- Order API secured by JWT.
- Buyers A and B in two tenants.
- Search, status update, CSV export, and admin features.
- React SPA frontend.

### 9.1. Surface inventory

| Operation | Resource/logic | Key risks | Test group |
| --- | --- | --- | --- |
| `GET /api/catalog` | Public data | Headers, info disclosure, search input | Passive + suitable input checks |
| `GET /api/orders/{id}` | Personal orders | BOLA/IDOR, data leak | A/B/tenant tests with oracle |
| `GET /api/orders/search` | Order search | SQL injection, tenant filtering, pagination | SAST review + bounded input checks + permission tests |
| `PATCH /api/orders/{id}` | Change status/address | Unauthorized write, mass assignment, workflow | Integration/API negative tests; active only if permitted |
| `GET /api/orders/export` | Bulk export | Tenant data leak, caching, CSV injection in context | Permissions, output checks, synthetic data |
| `GET /api/admin/reports` | Admin reporting | Authorization and sensitive data | Buyer denied/admin allowed, cookie/token scope |
| `POST /api/payments/charge` | Payment integration | High side effects | No active scan on live payments; use sandbox/mocks |
| `POST /api/files/upload` | Upload/file processing | File type/size/storage/worker | Isolated file-processing lab |

### 9.2. Risk-based group selection

1. **Mandatory:** verify JWT bearer audience/scope and buyer A/B/tenant accounts; otherwise authorization cannot be tested.
2. **High priority:** BOLA and broken authorization on `/api/orders/{id}`, export, and PATCH.
3. **Data-driven priority:** injection on search/inputs; Semgrep/CodeQL can point to suspicious sources/sinks.
4. **Passive:** headers, cookies, and disclosures on responses the scanner reaches.
5. **Only when approved:** active checks on write and upload endpoints, with resettable datasets/cleanup.
6. **Never run generic active scans:** live payments or unisolated webhooks.

### 9.3. Role of SAST

For instance, SAST flags `OrderRepository.findById(id)` called from a route accepting an ID. That is a **missing-owner-scope hypothesis**, not standalone proof of a vulnerability. Dynamic scenarios must verify:
- A reads A1: succeeds.
- A reads B2 belonging to B: denied.
- B reads B2: succeeds.
- Buyer calls admin report: denied.
- After a denied PATCH, DB state remains unchanged.

A generic active injection policy does not know this A/B ownership rule.

## 10. Technology Example 2: HTML Application + Cookie Session

Suppose an internal management app uses forms, session cookies, CSRF tokens, and document uploads.

Initial priorities:

- **Cookie/session:** `Secure`, `HttpOnly`, `SameSite`, expiration, logout, and session reuse.
- **Authentication:** login success/failure, session fixation per design, CSRF on state changes.
- **Form input:** output encoding, XSS, and context-appropriate input validation.
- **Upload:** size/type/storage permissions, download paths, and background processing.
- **Roles:** standard user vs. test admin boundaries.
- **Proxy:** cookie flags and redirects may differ between local and TLS-terminated staging.

### 10.1. Why CSRF easily produces misleading scan results

A POST missing a CSRF token can receive `403` **before** the service runs document-creation logic. If a scanner sends POSTs without tokens and concludes the endpoint “has no vulnerabilities,” that is a testing gap.

A proper control pair needs:
- Valid POST from an authorized user, with valid cookie + CSRF token, succeeding per policy.
- Unauthorized POST (wrong object or role) while preserving valid auth/CSRF, rejected by the server.

**Never disable CSRF just to scan more easily.** Fix the test workflow; verify both server authorization and CSRF per application policy.

### 10.2. Do not confuse secondary cookies with auth cookies

A language or theme cookie may not require the same flags as a session cookie. When a passive rule reports “cookie without HttpOnly,” the reviewer must check:
- Which cookie carries authentication?
- Is its value sensitive?
- What is its Domain/Path scope?
- Is it served properly over HTTPS and reverse proxy?
- Does JavaScript legitimately need access to it by design?

Never downgrade a session cookie alert merely because an unrelated UI cookie is non-sensitive.

## 11. Technology Example 3: SPA + Separate API

An SPA may render UI from a single `index.html`, while all critical actions happen via APIs once JS runs.

### 11.1. How to discover

- Use Browser/AJAX discovery if your scanner/version supports it.
- Import OpenAPI for the backend rather than crawling HTML alone.
- Reuse requests from existing integration/e2e tests.
- Record workflows for login, opening modals, switching tabs, changing filters, and submitting forms.
- Verify called APIs in the browser Network tab or proxy traffic **within authorized scope**.

### 11.2. Splitting test groups by layer

| Layer | Check type |
| --- | --- |
| **HTML shell** | Passive response/header/cookie checks |
| **Frontend DOM** | XSS at DOM sinks and UI-rendered data; browser tests |
| **REST/GraphQL backend** | Input, object authorization, token scope, and business APIs |
| **Cross-origin behavior** | CORS per Origin and response headers, distinct from API authorization |
| **Authentication** | Cookies or bearer tokens, refresh, session expiry |
| **SAST code** | Semgrep/CodeQL or suitable rules for JS/TS/backend flows |

Scanning only `/` and seeing “0 alerts” is insufficient. For DOM-based XSS, data must actually reach **browser sinks**; source SAST can pinpoint `innerHTML`, template rendering, or risky URL/HTML APIs.

### 11.3. Understanding cookies, bearer tokens, and CORS accurately

**CORS** governs when browsers allow JavaScript on another origin to read responses; it does not replace server-side authorization checks. If an API returns user B's data to user A's token, a browser blocking an untrusted site from reading it does not eliminate the BOLA defect.

If the SPA uses cookies cross-site, evaluate `SameSite`, `Secure`, and credential sending behavior. If using bearer tokens, verify tokens attach only to authorized hosts/operations and never leak to external domains.

## 12. GraphQL: Don't Count Just One URL

An application may route every request through:

```http
POST /graphql HTTP/1.1
Host: staging.example.test
Content-Type: application/json
Authorization: Bearer <redacted-test-token>

{"query":"query GetOrder($id: ID!) { order(id: $id) { id status } }","variables":{"id":"A1"}}
```

Despite having **one URL path**, the surface can span:
- Multiple queries and mutations.
- Fields returning sensitive data.
- Resolvers fetching by ID.
- DataLoaders/caches keyed by tenant context.
- Permissions per relation, owner, and role.
- Query execution cost, batching, and resource limits.

### 12.1. Appropriate check groups

| Target | Meaningful check | Preconditions |
| --- | --- | --- |
| Object permissions | Buyer A requests B's object via `order(id)` | A/B accounts, fixtures, oracle |
| Field permissions | Low-privilege role queries support-only fields | Defined field-level policy |
| Input validation | Valid and boundary parameters on queries/mutations | Schema and valid variables |
| Query resource control | Complexity/depth limits per policy | Approved limit tests, no DoS |
| Business mutations | Operations with wrong owner/state | Isolated staging and cleanup |
| Information exposure | Inspect error/metadata responses | Release context and schema policy |

ZAP may offer GraphQL support via core or add-ons depending on version, yet never assume every operation/field is tested just because `/graphql` was crawled. For data-mutating inputs, maintain a mutation inventory and data reset mechanisms.

### 12.2. Introspection is not always a standalone defect

Whether GraphQL introspection is enabled/disabled depends on operational needs and policy. Do not blindly flag “introspection available” as a critical vulnerability without considering surface, authorization, data, schema sensitivity, and threat model. A schema helps attackers map structure, whereas missing **authorization at resolvers** is the root defect when private data leaks.

## 13. WebSockets and Non-Pure-HTTP Protocols

An HTTP scan may confirm the WebSocket handshake without checking message-level authorization.

Conceptual example:

```text
HTTP GET /ws (Upgrade)
  → 101 Switching Protocols
  → subscribe: room=tenant-A/order-updates
  → event: order.updated
```

Testing must separate:
- **Connection authorization:** who may open a connection?
- **Subscription authorization:** who may listen to a room/channel/tenant?
- **Message authorization:** who may publish events/actions to a room?
- **Session expiry:** when a token is revoked or expires, does the channel stay open?
- **Cross-tenant leakage:** does tenant A receive tenant B's events?

### 13.1. Conditional testing strategies

- If your installed ZAP/extension supports WebSocket observation, use it within scope to capture traffic and learn the message protocol.
- For authorization, add **scripted tests** with two accounts or an integration harness with clear oracles.
- Never send destructive/broadcast messages in live environments.
- Server-sent events, gRPC, or queue workers may need harnesses/tools beyond traditional web DAST.

A “ZAP scan clean” report on HTTP endpoints **does not cover** untested message-level policies.

## 14. File Handling: A High-Impact Group

Upload/download commonly involves:
- File types, MIME types, sizes, storage quotas.
- Filename and path handling, traversal risks.
- Object/tenant file read permissions.
- Asynchronous processing: extraction, conversion, antivirus, previews.
- Exports to CSV/HTML/PDF and how downstream tools interpret them.
- Temporary files, retention, and post-test cleanup.

### 14.1. Separating read tests from write tests

| Group | Example | Risk |
| --- | --- | --- |
| Download permissions | Alice downloads Bob's attachment | Usually safe to test in a controlled way with synthetic files |
| Content-type / headers | Inspect download responses | Passive if traffic already exists |
| Upload validation | Send small valid/invalid test files per policy | Needs storage sandbox and cleanup |
| Worker/preview | Post-upload file processing | Can consume CPU/storage or touch auxiliary services |
| File deletion | Delete endpoint | Synthetic dataset only, with recovery |

Never use real malware or destructive payloads to “benchmark a scanner” without a dedicated analysis lab and explicit approval. To check file-type policy enforcement, use **small synthetic control files in safe formats**.

### 14.2. Using SAST when DAST falls short

Semgrep/CodeQL can trace client-controlled filenames to filesystem APIs or data entering parsers. DAST/dynamic tests verify runtime behavior on staging. If file workers run asynchronously, HTTP scans lacking a harness to check worker outcomes miss a vital surface.

## 15. Choosing Test Groups from SAST Findings

SAST results are **prioritization signals**, not final verdicts.

### 15.1. Example: CodeQL suspects SQL injection

Suppose a finding reports:

```text
Source: request query parameter "sort"
Propagation: controller -> service -> repository
Sink: dynamic SQL ORDER BY
Rule: potential SQL injection
```

Steps:
1. Read the source at the right revision to confirm input reaches the sink.
2. Check if an allowlist exists for column names/sort directions.
3. Select only the relevant operation/parameter to test rather than active-scanning every route.
4. Use isolated test data without destructive operations.
5. Inspect responses/DB behavior and fix with the proper mechanism.

**Note:** column names in `ORDER BY` generally cannot use value placeholders; the proper fix is selecting from a **constant allowlist**, while data values still use parameterized queries.

### 15.2. Example: Semgrep finds `findById(id)`

`findById` is not inherently a bug. An app may enforce permission checks in the service layer or RLS in the database. Rather than enabling every injection rule, run **A/B/tenant authorization tests** and inspect the code:
- Where does the principal come from?
- Is the ID user-supplied or server-assigned?
- Are queries scoped to owner/tenant?
- Are there permission bypass paths?
- How far is the result serialized?

### 15.3. Example: SAST flags a dangerous DOM sink

If JS code executes `innerHTML = userControlledValue`:
- Identify UI state and requests delivering data to the DOM.
- Choose appropriate browser/DOM-related tests.
- Check context-appropriate output encoding or safe DOM APIs.
- Do not expect a passive header scan on the HTML shell to verify this sink.

### 15.4. Mapping CWEs to test selection

| CWE / weakness class | Suitable DAST checks | Supplements |
| --- | --- | --- |
| **CWE-89** SQL injection | Controlled input tests on relevant routes/parameters | SAST source→sink; parameterization review |
| **CWE-79** XSS | Context-aware browser/render/sink tests | DOM/template SAST and output encoding |
| **CWE-862/863/639** authorization/BOLA | A/B/role/object/tenant tests with oracle | Service/repository/policy review |
| **CWE-918** SSRF | Test URL-accepting endpoints in an isolated network | Egress controls/DNS/redirect review |
| **CWE-22** path traversal | Path tests under a storage sandbox | Filesystem permissions and canonicalization |
| **CWE-532/798** secret handling | DAST helps partially via response/log checks | SAST/secret scanning and credential lifecycle |
| **CWE-601** open redirect | Response/location checks on valid endpoints | Allowlists and redirect policies |
| **CWE-502** unsafe deserialization | Understand parser, content-type, and runtime conditions | SAST, isolated tests, avoid destructive payloads |

A CWE is a **weakness category label**, not severity or priority by itself. The same CWE carries different exposure and impact across two systems.

## 16. Configuring Safe Scan Scope Before Execution

### 16.1. Three scopes not to conflate

1. **Network/host scope:** hosts and domains permitted to receive requests.
2. **Application/route scope:** permitted paths, methods, queries/mutations, API operations, states, and accounts.
3. **Rule/payload scope:** check types and request variants permitted to be generated.

Having `https://staging.example.test` in host scope does not mean every `DELETE`, payment callback, and webhook on that host is approved for active scanning.

### 16.2. Justified allowlists and exclusions

When preparing ZAP Contexts/APIs:
- Include only approved target hosts/paths.
- Exclude production domains and third-party identity providers unless explicitly authorized.
- Exclude unsandboxed payment/webhook/email integrations.
- Restrict write methods or delete routes lacking reset mechanisms.
- Use least-privilege test accounts only.
- Record all exclusions in **coverage gaps**; never hide them to produce a “clean” report.

### 16.3. Operational safeguards

| Control | Goal |
| --- | --- |
| **Rate limit/concurrency cap** | Avoid abnormal load spikes |
| **Timeouts and max duration** | Prevent runaway scans |
| **Request budget** | Cap permitted operations |
| **Health monitor** | Stop on abnormal 5xx, CPU, queue, or DB load spikes |
| **Fixture reset/snapshot** | Restore data after side-effecting tests |
| **Feature/environment isolation** | Never touch live payments/emails/webhooks |
| **Kill switch & on-call owner** | Clear person and mechanism to abort immediately |
| **Secret redaction** | Prevent tokens/cookies/PII from leaking into logs and reports |
| **Auth healthcheck** | Detect when the scanner lost its session |
| **Audit trail** | Tie results to application version and actual tested scope |

Verify that tools and infrastructure **actually enforce** these limits. Writing a line in internal YAML without scripts or policies enforcing it provides no safety guarantee.

## 17. Tool Examples: ZAP Baseline and Scan Levels

### 17.1. Baseline/passive-oriented scan

On authorized staging, an example command:

```bash
zap-baseline.py \
  -t https://staging.example.test \
  -r zap-baseline.html \
  -J zap-baseline.json
```

This command only illustrates generating a baseline report against a target. Verify script names and options against your ZAP distribution/version. A baseline run:
- Can discover some URLs and apply passive checks.
- Does not mean all injection classes were actively tested.
- Does not supply two users/tenants to verify BOLA.
- Does not discover unprovided SPA states or GraphQL operations.
- Cannot draw conclusions on login-redirected or undiscovered routes.

### 17.2. Schema-driven API scan — requires tighter safeguards

Reference command when your distribution includes the **ZAP API scan script**:

```bash
zap-api-scan.py \
  -t https://staging.example.test/openapi.json \
  -f openapi \
  -r zap-api.html \
  -J zap-api.json
```

**Important warning:** depending on script/version and flags, API scan may perform **active checks** after importing the API. Never run this command against systems with write/side-effect operations until scope, methods, accounts, data, and scan policy are controlled.

Before running:
1. Confirm the schema URL and its `servers`/base paths point to the **authorized environment**.
2. Inspect actually imported operations, not just path counts.
3. Determine which requests enabled active rules can emit.
4. Prepare required test data and session/CSRF handling.
5. Limit or exclude destructive operations per policy.
6. Run only with approval and cleanup mechanisms in place.

**Importing a schema is discovery, not verification** that every operation was tested.

### 17.3. Customizing scan policy

For ZAP active rules, depending on version/UI, you can control:
- Which rules are enabled/disabled.
- Attack strength and alert thresholds per mechanism.
- Context scope.
- Ignored URLs/parameters.
- Operational limits and authentication workflows.

**Do not mistake threshold for scan authorization.** It is a rule-evaluation/reporting parameter, not a substitute for host allowlists, approvals, side-effect limits, or safety ownership.

### 17.4. Groups that should be split into separate jobs

A practical design:

```text
Job A: Passive baseline
  Scope: public + safely generated authenticated responses
  Output: header/cookie/disclosure review

Job B: Authenticated API policy tests
  Scope: buyer A/B, read routes, and negative permission cases
  Output: expected/actual role-object matrix

Job C: Targeted active checks
  Scope: specific approved operations/parameters
  Output: findings + request budget + side-effect log

Job D: Business workflow review
  Scope: payment sandbox, order state transitions, export
  Output: policy oracle, integration tests, manual notes
```

Do not merge Jobs A–D into a single unconditioned “Scan all” button and interpret 0 alerts as an application-wide clearance.

## 18. Authentication and State Determine Whether Test Groups Are Valid

### 18.1. A rule is enabled, yet the scanner isn't logged in

Suppose `GET /api/orders/{id}` requires a bearer token. When the scanner sends an anonymous request:

```http
HTTP/1.1 401 Unauthorized
Content-Type: application/json

{"error":"authentication_required"}
```

This proves **anonymous access is blocked** under that condition, **not** that the app checks ownership, injection, or order retrieval logic. Even with active rules enabled, order-handling code may never have executed.

### 18.2. Designing a session healthcheck

For a test buyer:
- Call `GET /api/me` or equivalent endpoint.
- Verify the expected user alias, role, and tenant.
- Check for login redirects or expired tokens.
- Repeat periodically across long scans.
- If the session fails, stop authenticated scenarios and record **inconclusive/coverage gap**.

Never elevate the scanner to admin simply to bypass 401s; doing so destroys the ability to test buyer/tenant boundaries.

### 18.3. Authorization control pairs

| Request | Principal | Expected |
| --- | --- | --- |
| `GET /api/orders/A1` | Test Alice | 200 with authorized data |
| `GET /api/orders/B2` | Test Alice | 403 or 404 per contract; no B2 leak |
| `GET /api/orders/B2` | Test Bob | 200 with authorized data |
| `PATCH /api/orders/B2` | Test Alice | Rejected and DB state unchanged |
| `GET /api/admin/orders` | Test Buyer | Rejected |
| `GET /api/admin/orders` | Test Admin | Per admin policy |

An API test suite can repeat this matrix. ZAP can act as proxy/supporting tool, but **the authorization oracle and data ownership map** must come from the test plan.

## 19. Balancing Coverage with Scanner Performance

Combinations of **route × method × role × object × state × rule** grow rapidly. Good rule selection requires a scoping strategy.

### 19.1. Prioritizing high-impact boundaries

A sound ordering:
1. All **sensitive endpoints** require basic auth and authorization checks.
2. **Untrusted data paths to dangerous sinks** surfaced by SAST receive targeted testing.
3. **Role/tenant boundaries** get A/B tests.
4. **Workflow state transitions** have oracles and prepared data.
5. **New or modified routes** get extra focus without replacing periodic full reviews.
6. Low-impact passive groups can run broadly.
7. High-risk active groups deploy only under approval and sandboxing.

### 19.2. Event-driven test selection matrix

| Event | Priority check group | Reason |
| --- | --- | --- |
| PR changes controller, validation | SAST + unit/API tests; passive if staging exists | Fast feedback on modified code |
| PR changes permissions/tenants | A/B authorization tests, method/route review | One policy line can impact many endpoints |
| Frontend rendering changes | DOM XSS tests on affected workflows | Browser sink surface changed |
| OpenAPI/schema changes | API import and operation coverage check | Scanner could miss new routes |
| OAuth/session changes | Authentication/CSRF/token lifecycle checks | Sessions may break mid-scan |
| Framework/DB driver upgrade | SAST/rule review + runtime smoke/targeted checks | Semantics and data flows may shift |
| Before major release | Full risk-based review + sandboxed targeted active | Covers non-PR areas and cumulative risk |
| Post-BOLA incident | A/B regression across similar endpoint groups | Prevent recurrence on sibling endpoints |

### 19.3. Measuring the right coverage types

Do not only record “scanner checked 90 URLs.” Capture:
- Expected operation inventory vs. imported/discovered count.
- Requests reaching handlers under intended principals.
- Rule groups actually applied per operation.
- State/role/tenant tests executed with oracles.
- Excluded endpoints and rationales.
- Authentication/CSRF failures and parser/schema errors.
- Completion rate, duration, request count, and operational errors.

A report with few alerts because the scanner couldn't enter the API is a **scan quality issue**, not a safety signal.

## 20. Reading Reports: Separating Alerts from Conclusions

### 20.1. Minimum information layers

| Information type | Purpose |
| --- | --- |
| **Scan ID/revision** | Ties report to image digest/commit and environment |
| **Scanner + add-on/rule versions** | Establishes capabilities and comparability |
| **Policy/rule groups enabled** | Shows what the tool was instructed to check |
| **Target scope** | Hosts/routes/methods/roles, exclusions |
| **Authenticated execution** | Confirms requests ran under intended user/tenant |
| **Passive/active status** | Which rules ran and how they terminated |
| **Findings + confidence** | Alert list and evidence |
| **Untested/inconclusive** | What remains unassessable |
| **Side-effect monitoring** | Proof scan stayed within limits or aborted safely |
| **Triage/remediation** | Confirmed, false positive, unknown, and fix guidance |

### 20.2. Sample summary report (illustrative figures)

```yaml
# Self-describing report; NOT a ZAP output schema.
run:
  target: "https://staging.example.test"
  deployment_revision: "example-commit-and-image-digest"
  tool: "OWASP ZAP"
  tool_version: "record-real-version"
  policy: "targeted-input-checks"
  expected_operations: 28
  discovered_operations: 24
  reached_with_expected_identity: 19
  active_check_operations_completed: 7
  tested_business_authorization_cases: 8
  confirmed_findings: 1
  inconclusive_cases: 3
  excluded_operations:
    - "POST /api/payments/charge: live integration not sandboxed"
  scanner_errors:
    - "API auth expired for selected cases"
  credentials_in_report: false
  release_decision: "requires-manual-risk-review"
```

Never mark 28 operations as “PASS” when only 19 were reached under the expected identity. Nor infer risk by dividing finding count by URL count.

### 20.3. False positives from misread context

For example, the scanner flags “SQL injection” due to slow responses while staging is running migrations under heavy load. During triage:
1. Inspect the request/response and rule.
2. Check data, response timing, and system conditions causing noise.
3. Reproduce cleanly in a controlled authorized environment.
4. Cross-check source queries or SAST dataflow.
5. Mark false positive only with evidence, never because “it seems unlikely.”

Conversely, 0 alerts can be a **false negative** if a rule was disabled, an endpoint undiscovered, or a session expired.

## 21. Integrating Test-Group Selection into CI/CD

The goal is avoiding blocking every PR with slow, risky active scans, without relying solely on passive scans either.

### 21.1. Multi-tier pipeline architecture

```mermaid
flowchart TD
    A["Pull request"] --> B["SAST: Semgrep / CodeQL"]
    B --> C["Security unit + API regression"]
    C --> D["Build / deploy isolated staging"]
    D --> E["ZAP passive baseline + API discovery"]
    E --> F["Auth/session healthcheck"]
    F --> G["Targeted groups per risk matrix"]
    G --> H["Active checks if approved"]
    H --> I["Business/manual validation"]
    I --> J["Triage, coverage, remediation"]
    J --> K["Release gate by risk and evidence"]
```

Suggested cadence:
- **PR:** SAST + fast security unit/integration tests targeting changed areas.
- **Each staging deploy:** scoped passive DAST with auth coverage monitoring.
- **Nightly/scheduled:** authenticated API tests and approved active groups.
- **Pre-release:** additional review of sensitive workflows, RLS, exports, sandbox payments, and untested cases.
- **Post-incident:** add regression tests for confirmed defect classes.

Not every step must run on every commit. What matters is **unexecuted parts remain visible in the report with an assigned risk owner**.

### 21.2. Illustrative CI policy

```yaml
# Pipeline design pseudocode, not GitHub Actions/GitLab/ZAP YAML.
security_validation:
  pr:
    required:
      - sast_success_with_expected_scope
      - security_unit_tests
      - authorization_negative_tests
    report_new_findings: true

  staging_baseline:
    prerequisites:
      - approved_target
      - correct_deployment_revision
      - safe_test_accounts_and_data
    tests:
      - passive_http_checks
      - api_operation_inventory
    fail_on:
      - scanner_failed
      - unexpected_target
    report_coverage_gaps: true

  targeted_active:
    require_approval: true
    groups_from_risk_register: true
    allowlist_hosts_and_operations: true
    prohibit_live_payments_and_external_webhooks: true
    enforce_request_budget: true
    stop_on_unexpected_side_effect: true
    cleanup_test_data: true
    scrub_credentials: true

  release:
    require:
      - risk_review_of_confirmed_findings
      - review_of_untested_critical_operations
      - evidence_matches_release_artifact
```

These fields express **control intent**, not runnable ZAP options. Every limit must be implemented via CI, ZAP context/scan policy, test harnesses, and monitoring systems.

### 21.3. When should the pipeline fail/block?

Distinguish:
- **Scanner/configuration failure:** wrong target, auth failure, broken API import, rules failed to load, or timeout before reaching committed scope. This is **analysis incomplete**.
- **Untriaged finding:** suspicious signal requiring verification; not yet confirmed as a real flaw.
- **Confirmed finding:** evidence of a violation on the right build/scope with assessed impact.
- **Conditionally accepted coverage gap:** untested activity with owner, rationale, and remediation plan.
- **Regression security test failure:** a security invariant broke in tests; suitable for blocking merge/release per policy.

Never block solely on “high alert” counts from a misconfigured policy, and never ignore a confirmed BOLA scenario simply because ZAP baseline reported no alerts.

## 22. Scenario Exercises on Selecting Test Groups

### Scenario A — Public product search API

System exposes `GET /api/catalog/search?q=...` querying backend data. No accounts; data is largely public.

**Recommendation:** passive response checks, bounded input validation/injection checks on `q` in staging, inspect behavior and error messages; use SAST to trace input→query paths. A/B user checks are unnecessary if the resource is truly public. Rate/availability limits still apply per approval.

### Scenario B — Multi-tenant orders API

System uses JWT; `GET /api/orders/{id}` returns private data.

**Recommendation:** prioritize A/B and tenant object authorization checks, verify token scope/identity; inspect Java/Spring code with Semgrep/CodeQL; supplement with passive/header checks. Generic injection checks do not replace authorization testing.

### Scenario C — SPA without links to sensitive modals

The scanner spiders the homepage and misses config-changing APIs inside an admin modal.

**Recommendation:** browser workflow or API schema import, admin vs. buyer role tests, inspect DOM sinks and endpoint logic. Flag the modal as uncrawled; do not report the full SPA as safe.

### Scenario D — Cookie + CSRF form

Active scan sends POSTs and gets all `403`s.

**Recommendation:** inspect session/CSRF and positive controls first. If 403 stems from CSRF rejection, backend authorization and validation remain untested; do not disable CSRF to let the scanner proceed.

### Scenario E — GraphQL with only `/graphql`

Dashboard shows one URL scanned and “100% endpoint coverage.”

**Recommendation:** enumerate operations, fields, resolvers, and mutations; test object/field permissions across roles; evaluate inputs and resource limits safely. Never use URL count as the denominator.

### Scenario F — Upload triggers a worker

A file upload spawns a CPU-heavy preview job and writes to object storage.

**Recommendation:** isolate the upload group, use small synthetic files, sandbox storage, cap requests, and clean up. Test workers via an integration harness and download permissions; avoid arbitrary active upload fuzzing.

### Scenario G — Unsandboxed payment API

`POST /payments/charge` still connects to a live payment gateway in staging.

**Recommendation:** do not active-scan this route. Set up sandbox/mocks, contract tests, and authorization/logic checks before probing. Document the excluded route and reason; do not count it as tested.

### Scenario H — Semgrep flags a DOM sink

A page passes potentially user-controlled data to `innerHTML`.

**Recommendation:** prioritize browser/DOM-focused testing along the flow delivering data to the sink; inspect output encoding and code. Passive header checks alone cannot rule out XSS.

### Scenario I — ZAP has 0 alerts while 70% of APIs return 401

The test session expired mid-scan.

**Recommendation:** classify results as incomplete; fix auth/session management, run user healthchecks, and re-scan within the authorized window. Never mint infinite-lifetime tokens just for a green report.

### Scenario J — An active rule yields inconsistent results

The scanner reports high-severity injection on a search API, but reproduction fluctuates due to caching/load.

**Recommendation:** save redacted requests/responses, inspect rule triggers, run controlled baseline comparisons, and inspect code. Neither dismiss as false positive nor confirm an exploit prematurely.

### Scenario K — Overly broad file export permissions

Order listings filter to tenant A, whereas CSV export runs a separate query returning tenant B's data.

**Recommendation:** business authorization test for export, verify record counts/owners, review repository queries. Passive header scans help, yet cannot prove authorization.

### Scenario L — WebSocket handshake succeeds

User A opens a WebSocket, then subscribes to tenant B's topic and receives events.

**Recommendation:** test subscription/message-layer permissions via A/B scripted tests; never infer room authorization from HTTP `101 Switching Protocols`. Cross-check handler code and policy.

## 23. Practice Exercise: Selecting Groups for a Sample Application

Consider a three-part system:

```text
frontend: React SPA
backend: Spring Boot REST API
storage: PostgreSQL + object storage

API:
  GET  /api/catalog
  GET  /api/orders/{id}
  PATCH /api/orders/{id}
  GET  /api/orders/export
  POST /api/files/upload
  GET  /api/files/{id}/download
  POST /api/payments/charge

Roles:
  anonymous
  buyer-a (tenant A)
  buyer-b (tenant B)
  admin-test
```

**Tasks:**
1. Group routes into **public, read-private, write-private, export, upload, payment**.
2. Identify at least one **passive check**, one **controlled active check**, one **negative authorization test**, and one **workflow test**.
3. Set safety boundaries: which route must not be active-scanned without sandboxing?
4. List principals and seed fixtures needed.
5. Write expected/actual outcomes for A reading A1, A reading B2, buyer calling admin, cross-tenant PATCH, and cross-tenant export.
6. Describe how to correlate a Semgrep/CodeQL finding with a DAST scenario.
7. Design a report section for **untested/inconclusive** cases.

Template table for learners to populate with real run data:

| Operation | Risk hypothesis | Check group | Principal/fixture | Impact & controls | Expected | Actual | Conclusion |
| --- | --- | --- | --- | --- | --- | --- | --- |
| GET catalog | Response/input | Passive + selective input | Anonymous | Low, rate cap | Fill in | Not run | Not tested |
| GET order | BOLA | Authz A/B | Alice, Bob, A1, B2 | Read-only | Fill in | Not run | Not tested |
| PATCH order | Write authorization | Negative API test | Alice, B's order | DB reset | Fill in | Not run | Not tested |
| GET export | Cross-tenant leak | Policy oracle | Buyer A/B | Synthetic data | Fill in | Not run | Not tested |
| POST upload | File processing | Sandbox lab | Test user, synthetic file | Storage cleanup | Fill in | Not run | Not tested |
| POST payment | Side effect | Sandbox/contract test | Test payment | **Never touch live** | Fill in | Not run | Excluded |

**Do not fill in “PASS” before execution.** The objective is explaining **why a check group fits, which exact surface it covered, and what limitations remain**.

## 24. Responsible DAST Test Selection Checklist

### Before selecting groups

- [ ] Technology inventory drawn from reliable sources, not headers alone.
- [ ] Deployed build/commit and authorized hosts confirmed.
- [ ] Operations, HTTP methods, roles, tenants, and key business states listed.
- [ ] Security risk priority separated from potential scan-induced impact.
- [ ] SAST rules or findings used to identify risky flows for targeted testing.
- [ ] Scanner/ZAP version, add-ons, and protocol support verified.
- [ ] Synthetic data, test accounts, and permission/workflow oracles prepared.
- [ ] Host/operation allowlists and justified exclusion lists documented.

### When configuring ZAP

- [ ] Discovery, passive, active, and scripted business tests separated.
- [ ] Context/base URL and API schemas point strictly to approved staging.
- [ ] Enabled rules/policies fit technology and risk.
- [ ] Authenticated scans verify identity/role/tenant without falling back to login redirects.
- [ ] For CSRF/sessions, positive controls prove endpoints were actually reached.
- [ ] For GraphQL/WebSockets, coverage measured by operation/message, not URL count.
- [ ] Active checks enforce timeouts, request caps, rate limits, and stop conditions.
- [ ] Risky payment, delete, webhook, and upload routes isolated or excluded.
- [ ] Proxy history, cookies, bearer tokens, and sensitive responses protected/redacted.

### When evaluating results

- [ ] Known which operations were discovered/imported, reached, and actually tested.
- [ ] Known which rule groups ran, which were disabled, and why.
- [ ] False positives, inconclusive cases, coverage gaps, and scanner errors clearly recorded.
- [ ] Never treat “0 alerts” as “0 vulnerabilities.”
- [ ] Confirmed findings receive proper root-cause fixes and regression tests.
- [ ] SAST/DAST results correlated to the exact commit and artifact.
- [ ] Release decisions based on risk and evidence, not a single alert threshold.
- [ ] Test environment cleaned up/restored and credentials revoked as appropriate.

### Key Takeaways

- **Test-group selection** must be driven by **technology, surface, risk, and testing impact**, rather than enabling every scanner rule.
- **Passive scans** excel at indicators within observed traffic, yet cannot prove input validation or object permissions on unvisited routes.
- **Active scans** must be bounded by host, operation, principal, data, and recovery capabilities; high-impact rule groups must never run indiscriminately.
- **REST, SPA, GraphQL, and WebSocket** each require distinct operation/role/state coverage tracking; URL counts are insufficient.
- **BOLA, workflows, and business logic** require explicit oracles, typically from manual or scripted tests; these can be automated once policy is clear.
- **Semgrep/CodeQL guide prioritization**, while **ZAP** tests runtime behavior; both tools can produce false positives and false negatives.
- **A successful scan configuration does not prove full coverage**: retain scope, auth health, executed rules, findings, and untested gaps.
